import asyncio
import datetime
import time
import traceback
from typing import Any, Dict, List, Optional
from croniter import croniter
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.core.telemetry import TelemetryTracker
from app.models.export import ExportFormat, ExportHistory, ExportStatus
from app.models.job import Job
from app.models.scrape_run import ScrapeRun, ScrapeStatus
from app.models.source import HealthStatus, Source, SourceCurrentStatus
from app.scrapers.base import ExtractedJob
from app.scrapers.deduplicator import upsert_canonical_job
from app.scrapers.detector import SourceDetector
from app.services.ai_enricher import AIEnrichmentService
from app.services.export_service import ExportService
from app.services.filter_service import JobFilterService
from app.workers.celery_app import celery_app


def run_async(coro):
    """Helper to run async coroutines inside Celery synchronous workers."""
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)


@celery_app.task(name="app.workers.tasks.run_source_scrape_task", bind=True, max_retries=3)
def run_source_scrape_task(
    self,
    source_id: int,
    keyword_query: Optional[str] = None,
    allowed_remote_types: Optional[List[str]] = None,
    min_salary: Optional[float] = None,
    required_experience_levels: Optional[List[str]] = None,
):
    """
    Executes a complete scraping run for a specific Source ID.
    Performs detection, extraction, optional AI fallback, filtering, deduplication, and metrics logging.
    """
    return run_async(
        _async_run_source_scrape(
            source_id=source_id,
            keyword_query=keyword_query,
            allowed_remote_types=allowed_remote_types,
            min_salary=min_salary,
            required_experience_levels=required_experience_levels,
        )
    )


async def _async_run_source_scrape(
    source_id: int,
    keyword_query: Optional[str] = None,
    allowed_remote_types: Optional[List[str]] = None,
    min_salary: Optional[float] = None,
    required_experience_levels: Optional[List[str]] = None,
) -> Dict[str, Any]:
    async with AsyncSessionLocal() as db:
        source_query = select(Source).where(Source.id == source_id)
        source_res = await db.execute(source_query)
        source = source_res.scalar_one_or_none()

        if not source:
            return {"status": "error", "message": f"Source {source_id} not found"}

        start_time = time.time()
        now = datetime.datetime.now(datetime.timezone.utc)
        
        # Update source status to RUNNING
        source.current_status = SourceCurrentStatus.RUNNING
        
        scrape_run = ScrapeRun(
            source_id=source_id,
            status=ScrapeStatus.RUNNING,
            discovered_count=0,
            matched_count=0,
            new_count=0,
            duplicate_count=0,
            error_count=0,
            started_at=now,
        )
        db.add(scrape_run)
        await db.commit()
        await db.refresh(scrape_run)

        # Initial progress event
        source_display_name = source.custom_name or source.name
        await TelemetryTracker.update_progress(
            run_id=str(scrape_run.id),
            source_id=source.id,
            source_name=source_display_name,
            status="RUNNING",
            elapsed_seconds=0,
            pages_scanned=1,
            current_job_title=f"Scanning {source.url}...",
            jobs_discovered=0,
            jobs_matching=0,
            jobs_new=0,
            jobs_duplicate=0,
        )

        try:
            scraper = SourceDetector.get_scraper_for_type(
                source.ats_type,
                rate_limit_delay=source.rate_limit_delay_seconds
            )
            
            extracted_raw: List[ExtractedJob] = await scraper.scrape(source.url)
            scrape_run.discovered_count = len(extracted_raw)

            await TelemetryTracker.update_progress(
                run_id=str(scrape_run.id),
                source_id=source.id,
                source_name=source_display_name,
                status="RUNNING",
                elapsed_seconds=int(time.time() - start_time),
                pages_scanned=1,
                current_job_title="Applying Pre-filters & AI enrichment...",
                jobs_discovered=len(extracted_raw),
                jobs_matching=0,
                jobs_new=0,
                jobs_duplicate=0,
            )

            # Optional AI enrichment if enabled and confidence is ambiguous
            final_extracted: List[ExtractedJob] = []
            for item in extracted_raw:
                if source.is_ai_enabled and item.confidence_score < 0.70:
                    enriched = await AIEnrichmentService.enrich_job(
                        raw_text=item.description_markdown or item.title,
                        current_job=item
                    )
                    final_extracted.append(enriched or item)
                else:
                    final_extracted.append(item)

            # Pre-filter jobs based on target_categories, target_keywords, and rules
            filtered_jobs = JobFilterService.filter_extracted_jobs(
                jobs=final_extracted,
                keyword_query=keyword_query,
                target_categories=source.target_categories,
                target_keywords=source.target_keywords,
                allowed_remote_types=allowed_remote_types,
                min_salary=min_salary,
                required_experience_levels=required_experience_levels,
            )
            scrape_run.matched_count = len(filtered_jobs)

            # Deduplication & DB Upsert with real-time ticker
            new_count = 0
            dup_count = 0
            for idx, job_item in enumerate(filtered_jobs, start=1):
                try:
                    await TelemetryTracker.update_progress(
                        run_id=str(scrape_run.id),
                        source_id=source.id,
                        source_name=source_display_name,
                        status="RUNNING",
                        elapsed_seconds=int(time.time() - start_time),
                        pages_scanned=1,
                        current_job_title=f"Processing ({idx}/{len(filtered_jobs)}): {job_item.title} ({job_item.company})",
                        jobs_discovered=len(extracted_raw),
                        jobs_matching=len(filtered_jobs),
                        jobs_new=new_count,
                        jobs_duplicate=dup_count,
                    )
                    _, is_new = await upsert_canonical_job(db, source.id, job_item)
                    if is_new:
                        new_count += 1
                    else:
                        dup_count += 1
                except Exception:
                    scrape_run.error_count += 1

            scrape_run.new_count = new_count
            scrape_run.duplicate_count = dup_count
            scrape_run.status = ScrapeStatus.COMPLETED
            scrape_run.finished_at = datetime.datetime.now(datetime.timezone.utc)

            # Update Source status back to IDLE
            source.health_status = HealthStatus.HEALTHY
            source.current_status = SourceCurrentStatus.IDLE
            source.last_run_at = scrape_run.finished_at
            
            await db.commit()

            # Final progress update
            await TelemetryTracker.update_progress(
                run_id=str(scrape_run.id),
                source_id=source.id,
                source_name=source_display_name,
                status="COMPLETED",
                elapsed_seconds=int(time.time() - start_time),
                pages_scanned=1,
                current_job_title="Completed",
                jobs_discovered=scrape_run.discovered_count,
                jobs_matching=scrape_run.matched_count,
                jobs_new=new_count,
                jobs_duplicate=dup_count,
            )

            return {
                "status": "success",
                "run_id": scrape_run.id,
                "discovered": scrape_run.discovered_count,
                "matched": scrape_run.matched_count,
                "new": scrape_run.new_count,
                "duplicates": scrape_run.duplicate_count,
            }

        except Exception as exc:
            error_msg = f"{str(exc)}\n{traceback.format_exc()}"
            scrape_run.status = ScrapeStatus.FAILED
            scrape_run.error_count += 1
            scrape_run.error_log = error_msg
            scrape_run.finished_at = datetime.datetime.now(datetime.timezone.utc)

            source.current_status = SourceCurrentStatus.ERROR
            if "429" in str(exc) or "rate" in str(exc).lower():
                source.health_status = HealthStatus.WARNING
            else:
                source.health_status = HealthStatus.ERROR

            await db.commit()

            await TelemetryTracker.update_progress(
                run_id=str(scrape_run.id),
                source_id=source.id,
                source_name=source_display_name,
                status="ERROR",
                elapsed_seconds=int(time.time() - start_time),
                pages_scanned=1,
                current_job_title=f"Error: {str(exc)[:60]}",
                jobs_discovered=scrape_run.discovered_count,
                jobs_matching=scrape_run.matched_count,
                jobs_new=scrape_run.new_count,
                jobs_duplicate=scrape_run.duplicate_count,
                errors_count=scrape_run.error_count,
            )

            return {"status": "error", "error": str(exc)}
