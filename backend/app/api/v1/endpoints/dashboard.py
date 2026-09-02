import datetime
from typing import Any, Dict, List
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.core.database import get_db
from app.models.job import Job, JobStatus, RemoteType
from app.models.scrape_run import ScrapeRun, ScrapeStatus
from app.models.source import HealthStatus, Source
from app.schemas.scrape_run import ScrapeRunResponse

router = APIRouter()


@router.get("/metrics")
async def get_dashboard_metrics(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    now = datetime.datetime.now(datetime.timezone.utc)
    today_start = datetime.datetime(now.year, now.month, now.day, tzinfo=datetime.timezone.utc)

    # Total Jobs
    total_jobs_res = await db.execute(select(func.count(Job.id)))
    total_jobs = total_jobs_res.scalar() or 0

    # New Jobs Today
    new_today_res = await db.execute(select(func.count(Job.id)).where(Job.first_seen_at >= today_start))
    new_today = new_today_res.scalar() or 0

    # Favorites
    favorites_res = await db.execute(select(func.count(Job.id)).where(Job.status == JobStatus.FAVORITE))
    favorites_count = favorites_res.scalar() or 0

    # Total Sources
    total_sources_res = await db.execute(select(func.count(Source.id)))
    total_sources = total_sources_res.scalar() or 0

    # Source Health Breakdown
    health_stmt = select(Source.health_status, func.count(Source.id)).group_by(Source.health_status)
    health_res = await db.execute(health_stmt)
    health_breakdown = {status.value if hasattr(status, "value") else str(status): count for status, count in health_res.all()}

    # Remote Type Breakdown
    remote_stmt = select(Job.remote_type, func.count(Job.id)).group_by(Job.remote_type)
    remote_res = await db.execute(remote_stmt)
    remote_breakdown = {rt.value if hasattr(rt, "value") else str(rt): count for rt, count in remote_res.all()}

    # Status Breakdown
    status_stmt = select(Job.status, func.count(Job.id)).group_by(Job.status)
    status_res = await db.execute(status_stmt)
    status_breakdown = {st.value if hasattr(st, "value") else str(st): count for st, count in status_res.all()}

    # Top Companies
    top_comp_stmt = select(Job.company, func.count(Job.id).label("count")).group_by(Job.company).order_by(func.count(Job.id).desc()).limit(5)
    top_comp_res = await db.execute(top_comp_stmt)
    top_companies = [{"company": row[0], "count": row[1]} for row in top_comp_res.all()]

    return {
        "total_jobs": total_jobs,
        "new_today": new_today,
        "favorites_count": favorites_count,
        "total_sources": total_sources,
        "health_breakdown": health_breakdown,
        "remote_breakdown": remote_breakdown,
        "status_breakdown": status_breakdown,
        "top_companies": top_companies,
    }


@router.get("/recent-runs", response_model=List[ScrapeRunResponse])
async def get_recent_scrape_runs(db: AsyncSession = Depends(get_db)) -> Any:
    stmt = (
        select(ScrapeRun)
        .options(selectinload(ScrapeRun.source))
        .order_by(ScrapeRun.started_at.desc())
        .limit(20)
    )
    result = await db.execute(stmt)
    runs = result.scalars().all()

    items = []
    for r in runs:
        resp = ScrapeRunResponse.model_validate(r)
        resp.source_name = r.source.name if r.source else "Unknown"
        items.append(resp)
    return items
