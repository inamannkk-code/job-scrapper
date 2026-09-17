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
from app.models.source import ATSType, HealthStatus, ScheduleType, Source, SourceCurrentStatus
from app.core.ai_client import AIClientService
from app.scrapers.base import ExtractedJob
from app.scrapers.deduplicator import upsert_canonical_job
from app.scrapers.detector import SourceDetector
from app.scrapers.normalizer import clean_markdown_description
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
        
        # Update source status to RUNNING and sync last_run_at immediately
        source.current_status = SourceCurrentStatus.RUNNING
        source.last_run_at = now
        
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

        TelemetryTracker.clear_stop(source.id)
        TelemetryTracker.clear_stop(str(scrape_run.id))

        try:
            ats_val = source.ats_type.value if hasattr(source.ats_type, "value") else str(source.ats_type)
            if "jobleads.com" in source.url.lower() or ats_val == "JOBLEADS" or source.ats_type == ATSType.JOBLEADS:
                from app.scrapers.aggregators.jobleads import JobLeadsScraper
                scraper = JobLeadsScraper(rate_limit_delay=source.rate_limit_delay_seconds)
            elif "financejobs.net" in source.url.lower() or ats_val == "FINANCEJOBS" or source.ats_type == ATSType.FINANCEJOBS:
                from app.scrapers.aggregators.financejobs import FinanceJobsScraper
                scraper = FinanceJobsScraper(rate_limit_delay=source.rate_limit_delay_seconds)
            elif "accaglobal.com" in source.url.lower() or ats_val == "ACCA" or source.ats_type == ATSType.ACCA:
                from app.scrapers.aggregators.acca import AccaGlobalScraper
                scraper = AccaGlobalScraper(rate_limit_delay=source.rate_limit_delay_seconds)
            elif "findremoteaccountingjobs.com" in source.url.lower() or ats_val == "FIND_REMOTE_ACCOUNTING_JOBS" or source.ats_type == ATSType.FIND_REMOTE_ACCOUNTING_JOBS:
                from app.scrapers.findremoteaccountingjobs import FindRemoteAccountingJobsScraper
                scraper = FindRemoteAccountingJobsScraper(rate_limit_delay=source.rate_limit_delay_seconds)
            else:
                scraper = SourceDetector.get_scraper_for_type(
                    source.ats_type,
                    rate_limit_delay=source.rate_limit_delay_seconds
                )
            
            # Extract configured job limit (if any)
            job_limit = getattr(source, "job_limit", None)
            if not job_limit and isinstance(source.target_keywords, dict):
                job_limit = source.target_keywords.get("job_limit") or source.target_keywords.get("max_jobs")

            try:
                extracted_raw: List[ExtractedJob] = await scraper.scrape(
                    source.url,
                    job_limit=job_limit,
                    source_id=source.id,
                    target_categories=source.target_categories,
                    target_keywords=source.target_keywords,
                )
            except TypeError:
                try:
                    extracted_raw: List[ExtractedJob] = await scraper.scrape(source.url, job_limit=job_limit, source_id=source.id)
                except TypeError:
                    try:
                        extracted_raw: List[ExtractedJob] = await scraper.scrape(source.url, job_limit=job_limit)
                    except TypeError:
                        extracted_raw: List[ExtractedJob] = await scraper.scrape(source.url)

            if job_limit and isinstance(job_limit, int) and job_limit > 0:
                extracted_raw = extracted_raw[:job_limit]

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

            # AI enrichment and professional Markdown description formatting
            final_extracted: List[ExtractedJob] = []
            ai_active = bool(source.is_ai_enabled or await AIClientService.is_ai_active(source.workspace_id))
            if ai_active and not (TelemetryTracker.is_stopped(source.id) or TelemetryTracker.is_stopped(str(scrape_run.id))):
                sem = asyncio.Semaphore(3)
                async def _enrich_item(item: ExtractedJob) -> ExtractedJob:
                    if TelemetryTracker.is_stopped(source.id) or TelemetryTracker.is_stopped(str(scrape_run.id)):
                        item.description_markdown = clean_markdown_description(item.description_markdown or "", title=item.title)
                        return item
                    async with sem:
                        try:
                            enriched = await AIEnrichmentService.enrich_job(
                                raw_text=item.description_markdown or item.title,
                                current_job=item,
                                workspace_id=source.workspace_id,
                            )
                            return enriched or item
                        except Exception:
                            item.description_markdown = clean_markdown_description(item.description_markdown or "", title=item.title)
                            return item

                enrich_tasks = [_enrich_item(item) for item in extracted_raw]
                final_extracted = list(await asyncio.gather(*enrich_tasks))
            else:
                for item in extracted_raw:
                    clean_desc = clean_markdown_description(item.description_markdown or "", title=item.title)
                    item.description_markdown = clean_desc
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
            was_stopped = False
            for idx, job_item in enumerate(filtered_jobs, start=1):
                if TelemetryTracker.is_stopped(source.id) or TelemetryTracker.is_stopped(str(scrape_run.id)):
                    was_stopped = True
                    break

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
            scrape_run.finished_at = datetime.datetime.now(datetime.timezone.utc)

            if was_stopped:
                scrape_run.status = ScrapeStatus.COMPLETED
                source.current_status = SourceCurrentStatus.PAUSED
                await TelemetryTracker.update_progress(
                    run_id=str(scrape_run.id),
                    source_id=source.id,
                    source_name=source_display_name,
                    status="PAUSED",
                    elapsed_seconds=int(time.time() - start_time),
                    pages_scanned=1,
                    current_job_title="Scrape paused by user",
                    jobs_discovered=len(extracted_raw),
                    jobs_matching=len(filtered_jobs),
                    jobs_new=new_count,
                    jobs_duplicate=dup_count,
                )
            else:
                scrape_run.status = ScrapeStatus.COMPLETED
                source.current_status = SourceCurrentStatus.IDLE
                # Update Source status and health
                if len(extracted_raw) == 0:
                    if "accountingjobs.ca" in source.url.lower() or "cloudflare" in str(source.url).lower():
                        source.health_status = HealthStatus.WARNING
                        scrape_run.error_log = "Blocked by Cloudflare Bot Management / Turnstile (403 Forbidden). Automated crawler could not solve interactive captcha."
                    else:
                        source.health_status = HealthStatus.HEALTHY
                else:
                    source.health_status = HealthStatus.HEALTHY

            source.last_run_at = scrape_run.finished_at
            await db.commit()

            # Final progress update
            final_status = "PAUSED" if was_stopped else "COMPLETED"
            await TelemetryTracker.update_progress(
                run_id=str(scrape_run.id),
                source_id=source.id,
                source_name=source_display_name,
                status=final_status,
                elapsed_seconds=int(time.time() - start_time),
                pages_scanned=1,
                current_job_title=f"{final_status} ({new_count} new, {dup_count} updated)",
                jobs_discovered=len(extracted_raw),
                jobs_matching=len(filtered_jobs),
                jobs_new=new_count,
                jobs_duplicate=dup_count,
            )
            return {
                "status": final_status.lower(),
                "run_id": scrape_run.id,
                "discovered": len(extracted_raw),
                "matched": len(filtered_jobs),
                "new": new_count,
                "duplicate": dup_count,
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


@celery_app.task(name="app.workers.tasks.check_and_trigger_scheduled_scrapes")
def check_and_trigger_scheduled_scrapes():
    """
    Celery Beat periodic task:
    Inspects sources where is_auto_fetch_enabled is True and schedule_type != NEVER,
    evaluates cron intervals against last_run_at, and queues run_source_scrape_task.
    """
    return run_async(_async_check_and_trigger_scheduled_scrapes())


async def _async_check_and_trigger_scheduled_scrapes(db_session: Optional[Any] = None) -> Dict[str, Any]:
    now = datetime.datetime.now(datetime.timezone.utc)
    triggered: List[int] = []

    async def _process(db):
        stmt = select(Source).where(
            Source.is_auto_fetch_enabled.is_(True),
            Source.schedule_type != ScheduleType.NEVER,
            Source.health_status != HealthStatus.PAUSED,
            Source.current_status != SourceCurrentStatus.RUNNING,
            Source.schedule_cron.isnot(None),
        )
        res = await db.execute(stmt)
        sources = res.scalars().all()

        for src in sources:
            if not src.schedule_cron:
                continue
            try:
                base_time = src.last_run_at or (now - datetime.timedelta(days=1))
                if base_time.tzinfo is None:
                    base_time = base_time.replace(tzinfo=datetime.timezone.utc)

                cron = croniter(src.schedule_cron, base_time)
                next_run = cron.get_next(datetime.datetime)
                if next_run.tzinfo is None:
                    next_run = next_run.replace(tzinfo=datetime.timezone.utc)

                if next_run <= now:
                    src.current_status = SourceCurrentStatus.QUEUED
                    db.add(src)
                    run_source_scrape_task.delay(source_id=src.id)
                    triggered.append(src.id)
            except Exception as e:
                print(f"Error evaluating schedule for source {src.id}: {e}")

        if triggered:
            await db.commit()

    if db_session is not None:
        await _process(db_session)
    else:
        async with AsyncSessionLocal() as db:
            await _process(db)

    return {"triggered_count": len(triggered), "source_ids": triggered}
