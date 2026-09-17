import asyncio
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import distinct, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.telemetry import TelemetryTracker
from app.models.job import Job, JobStatus
from app.models.job_source import JobSource
from app.models.source import HealthStatus, ScheduleType, Source, SourceCurrentStatus
from app.schemas.analyzer import AnalyzeUrlRequest, AnalyzeUrlResponse, SampleExtractedJob
from app.schemas.common import MessageResponse
from app.schemas.source import ActiveScrapeRun, SourceCreate, SourceResponse, SourceUpdate
from app.scrapers.detector import SourceDetector
from app.workers.tasks import _async_run_source_scrape

router = APIRouter()

SCHEDULE_CRON_MAP = {
    ScheduleType.NEVER: None,
    ScheduleType.EVERY_6_HOURS: "0 */6 * * *",
    ScheduleType.EVERY_12_HOURS: "0 */12 * * *",
    ScheduleType.DAILY: "0 0 * * *",
    ScheduleType.WEEKLY: "0 0 * * 0",
}


@router.post("/analyze", response_model=AnalyzeUrlResponse)
async def analyze_source_url(req: AnalyzeUrlRequest) -> Any:
    """
    Analyzes a target URL, detects ATS signatures (Greenhouse, Lever, Ashby, Workday)
    or JSON-LD JobPosting schema, extracts sample jobs, and computes confidence score.
    """
    try:
        scraper_type, ats_type, strategy, sample_jobs_raw, confidence, page_title, diagnostics, warning_reason = await SourceDetector.analyze_url(
            url=req.url,
            is_ai_enabled=req.is_ai_enabled
        )

        samples = [
            SampleExtractedJob(
                title=j.title,
                company=j.company,
                location=j.location,
                remote_type=j.remote_type,
                salary_raw=j.salary_raw,
                apply_url=j.apply_url,
                confidence_score=j.confidence_score,
            )
            for j in sample_jobs_raw[:10]  # Return top 10 preview items
        ]

        return AnalyzeUrlResponse(
            url=req.url,
            scraper_type=scraper_type,
            ats_type=ats_type,
            detected_strategy=strategy,
            is_supported_ats=scraper_type.value == "ATS",
            page_title=page_title,
            discovered_jobs_count=len(sample_jobs_raw),
            sample_jobs=samples,
            confidence_score=confidence,
            metadata={"sample_count": len(samples)},
            warning_reason=warning_reason,
            diagnostic_details=diagnostics,
        )
    except Exception as e:
        err_str = str(e)
        status_code = 400
        category = "GENERAL"
        explanation = err_str
        suggestion = "Please verify the URL format and ensure the target website is online."

        if "timeout" in err_str.lower():
            category = "TIMEOUT"
            explanation = "The connection timed out while inspecting the website. The server may be unusually slow, under heavy load, or blocking automated requests."
            suggestion = "Try opening the link in your browser or paste a direct category/search subpage."
        elif "ssrf" in err_str.lower() or "private" in err_str.lower():
            category = "SSRF_BLOCKED"
            explanation = "Security policy prevented accessing private, localhost, or reserved IP addresses."
            suggestion = "Please enter a valid public website URL."
        elif "cloudflare" in err_str.lower() or "turnstile" in err_str.lower():
            category = "CLOUDFLARE_TURNSTILE"
            explanation = "Target website is protected by Cloudflare Bot Management / Turnstile captcha challenge."
            suggestion = "Headless scrapers cannot solve interactive Turnstile captchas on this domain. Try the employer's direct ATS link."

        raise HTTPException(
            status_code=status_code,
            detail={
                "message": f"Failed to analyze URL: {err_str}",
                "category": category,
                "explanation": explanation,
                "suggestion": suggestion,
                "url": req.url,
            }
        )


@router.post("/test-extraction", response_model=AnalyzeUrlResponse)
async def test_extraction(req: AnalyzeUrlRequest) -> Any:
    """
    Test Mode: Runs in-memory extraction of target URL without saving to database.
    Returns preview sample jobs, detected strategy, and calculated extraction quality score.
    """
    return await analyze_source_url(req)


@router.get("/active-runs", response_model=List[Dict[str, Any]])
async def get_active_scrape_runs() -> Any:
    """Returns currently active scraping tasks with real-time timers and telemetry counters."""
    return await TelemetryTracker.list_active_runs()


@router.get("/runs/{run_id}/live-progress", response_model=Optional[Dict[str, Any]])
async def get_run_live_progress(run_id: str) -> Any:
    """Retrieves real-time progress state for a specific scraping execution."""
    data = await TelemetryTracker.get_progress(run_id)
    if not data:
        return {
            "run_id": run_id,
            "status": "COMPLETED",
            "elapsed_seconds": 0,
            "pages_scanned": 1,
            "current_job_title": "Finished",
            "jobs_discovered": 0,
            "jobs_matching": 0,
            "jobs_new": 0,
            "jobs_duplicate": 0,
            "errors_count": 0,
        }
    return data


@router.get("", response_model=List[SourceResponse])
async def list_sources(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
) -> Any:
    try:
        subq = (
            select(
                Job.source_id,
                func.count(distinct(Job.id)).label("cnt")
            )
            .where(Job.status != JobStatus.TRASH)
            .group_by(Job.source_id)
            .subquery()
        )
        stmt = (
            select(Source, func.coalesce(subq.c.cnt, 0).label("job_count"))
            .outerjoin(subq, subq.c.source_id == Source.id)
            .order_by(Source.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await db.execute(stmt)
        rows = result.all()

        response_items = []
        for source, count in rows:
            resp = SourceResponse.model_validate(source)
            resp.total_jobs = count
            response_items.append(resp)
        return response_items
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to retrieve sources from database: {str(e)}")



@router.post("", response_model=SourceResponse)
async def create_source(
    source_in: SourceCreate,
    db: AsyncSession = Depends(get_db),
) -> Any:
    try:
        schedule_type = source_in.schedule_type or ScheduleType.NEVER
        if schedule_type == ScheduleType.NEVER:
            is_auto_fetch = False
            schedule_cron = None
        else:
            is_auto_fetch = True if source_in.is_auto_fetch_enabled is not False else False
            schedule_cron = source_in.schedule_cron or SCHEDULE_CRON_MAP.get(schedule_type)

        # Check if URL already exists; if so, update parameters and return existing source
        stmt = select(Source).where(Source.url == source_in.url)
        res = await db.execute(stmt)
        existing = res.scalar_one_or_none()
        if existing:
            existing.name = source_in.name
            existing.custom_name = source_in.custom_name or source_in.name
            existing.target_categories = source_in.target_categories or []
            existing.target_keywords = source_in.target_keywords or {}
            existing.schedule_type = schedule_type
            existing.is_auto_fetch_enabled = is_auto_fetch
            existing.schedule_cron = schedule_cron
            existing.is_ai_enabled = source_in.is_ai_enabled
            if source_in.job_limit is not None:
                existing.job_limit = source_in.job_limit
            if source_in.ats_type:
                existing.ats_type = source_in.ats_type
            if source_in.scraper_type:
                existing.scraper_type = source_in.scraper_type
            await db.commit()
            await db.refresh(existing)

            job_cnt_stmt = select(func.count(JobSource.id)).where(JobSource.source_id == existing.id)
            count = (await db.execute(job_cnt_stmt)).scalar() or 0
            resp = SourceResponse.model_validate(existing)
            resp.total_jobs = count
            return resp

        source = Source(
            name=source_in.name,
            custom_name=source_in.custom_name or source_in.name,
            url=source_in.url,
            scraper_type=source_in.scraper_type,
            ats_type=source_in.ats_type,
            target_categories=source_in.target_categories or [],
            target_keywords=source_in.target_keywords or {},
            schedule_type=schedule_type,
            is_auto_fetch_enabled=is_auto_fetch,
            schedule_cron=schedule_cron,
            is_ai_enabled=source_in.is_ai_enabled,
            rate_limit_delay_seconds=source_in.rate_limit_delay_seconds or 2.0,
            job_limit=source_in.job_limit,
            health_status=HealthStatus.HEALTHY,
            current_status=SourceCurrentStatus.IDLE,
        )
        db.add(source)
        await db.commit()
        await db.refresh(source)
        resp = SourceResponse.model_validate(source)
        resp.total_jobs = 0
        return resp
    except Exception as e:
        await db.rollback()
        err_str = str(e)
        category = "DATABASE"
        explanation = err_str
        suggestion = "Please verify the source parameters."
        if "StringDataRightTruncationError" in err_str or "value too long for type" in err_str:
            explanation = "PostgreSQL column length constraint exceeded (e.g. legacy VARCHAR(10) on ATS type or Enum). The database requires expanded column lengths."
            suggestion = "Please run 'alembic upgrade head' or pull latest git code on Azure so column lengths are expanded to VARCHAR(64)."
        elif "unique constraint" in err_str.lower() or "duplicate key" in err_str.lower():
            category = "DUPLICATE"
            explanation = f"A source with URL '{source_in.url}' already exists in your workspace."
            suggestion = "Edit the existing source or delete it before adding again."

        raise HTTPException(
            status_code=500,
            detail={
                "message": f"Failed to create or update source: {err_str}",
                "category": category,
                "explanation": explanation,
                "suggestion": suggestion,
            }
        )


@router.get("/{source_id}", response_model=SourceResponse)
async def get_source(
    source_id: int,
    db: AsyncSession = Depends(get_db),
) -> Any:
    subq = (
        select(
            func.count(distinct(Job.id))
        )
        .where(Job.source_id == source_id, Job.status != JobStatus.TRASH)
    )
    cnt_res = await db.execute(subq)
    count = cnt_res.scalar() or 0

    source = await db.get(Source, source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Source not found.")
    resp = SourceResponse.model_validate(source)
    resp.total_jobs = count
    return resp



@router.patch("/{source_id}", response_model=SourceResponse)
async def update_source(
    source_id: int,
    source_in: SourceUpdate,
    db: AsyncSession = Depends(get_db),
) -> Any:
    source = await db.get(Source, source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Source not found.")

    update_data = source_in.model_dump(exclude_unset=True)
    if "schedule_type" in update_data:
        st = update_data["schedule_type"]
        if st == ScheduleType.NEVER or st == "NEVER":
            update_data["is_auto_fetch_enabled"] = False
            update_data["schedule_cron"] = None
        else:
            update_data["is_auto_fetch_enabled"] = True
            if "schedule_cron" not in update_data or not update_data["schedule_cron"]:
                update_data["schedule_cron"] = SCHEDULE_CRON_MAP.get(st, "0 0 * * *")
    elif "is_auto_fetch_enabled" in update_data and not update_data["is_auto_fetch_enabled"]:
        update_data["schedule_type"] = ScheduleType.NEVER
        update_data["schedule_cron"] = None

    for field, val in update_data.items():
        setattr(source, field, val)

    if "custom_name" in update_data or "name" in update_data:
        new_source_name = source.custom_name or source.name
        await db.execute(
            update(Job)
            .where(Job.source_id == source.id)
            .values(source_name_cached=new_source_name)
        )

    await db.commit()
    await db.refresh(source)
    return SourceResponse.model_validate(source)


@router.delete("/{source_id}", response_model=MessageResponse)
async def delete_source(
    source_id: int,
    db: AsyncSession = Depends(get_db),
) -> Any:
    source = await db.get(Source, source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Source not found.")

    await db.delete(source)
    await db.commit()
    return MessageResponse(message=f"Source '{source.name}' successfully deleted.")


@router.post("/{source_id}/run")
async def trigger_source_scrape(
    source_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> Any:
    source = await db.get(Source, source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Source not found.")

    import datetime
    now = datetime.datetime.now(datetime.timezone.utc)
    source.current_status = SourceCurrentStatus.RUNNING
    source.last_run_at = now
    await db.commit()
    await db.refresh(source)

    # Execute directly or in background task
    async def _run_job():
        await _async_run_source_scrape(source_id=source_id)

    background_tasks.add_task(_run_job)
    return {
        "status": "queued",
        "message": f"Scrape job triggered for source '{source.custom_name or source.name}'.",
        "source_id": source.id,
        "last_run_at": source.last_run_at.isoformat() if source.last_run_at else None,
    }


@router.post("/{source_id}/stop")
async def stop_source_scrape(
    source_id: int,
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Sends a cancellation request to pause or stop a currently running scrape."""
    source = await db.get(Source, source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Source not found.")

    # Register in-memory cancellation flag
    TelemetryTracker.request_stop(source_id)

    # Immediately mark source as PAUSED in database
    source.current_status = SourceCurrentStatus.PAUSED
    await db.commit()
    await db.refresh(source)

    return {
        "status": "stopping",
        "message": f"Stop request sent for source '{source.custom_name or source.name}'. Current status set to PAUSED.",
        "source_id": source.id,
    }


