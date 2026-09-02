import datetime
import math
from typing import Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, distinct, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.core.database import get_db
from app.models.category import Category, Subcategory
from app.models.folder import Folder, job_folders
from app.models.job import ExperienceLevel, Job, JobStatus, RemoteType
from app.models.job_source import JobSource
from app.models.tag import Tag, job_tags
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.job import (
    BulkJobActionRequest,
    JobBulkStatusUpdate,
    JobCreate,
    JobFilterParams,
    JobResponse,
    JobStatusUpdate,
    JobUpdate,
)
from app.services.ai_enricher import AIEnrichmentService

router = APIRouter()


def apply_job_filters(query, filters: JobFilterParams):
    if filters.search and filters.search.strip():
        term = f"%{filters.search.strip()}%"
        query = query.filter(
            or_(
                Job.title.ilike(term),
                Job.company.ilike(term),
                Job.location.ilike(term),
                Job.description_markdown.ilike(term),
            )
        )
    if filters.company:
        query = query.filter(Job.company.ilike(f"%{filters.company}%"))
    if filters.location:
        query = query.filter(Job.location.ilike(f"%{filters.location}%"))
    if filters.remote_type:
        query = query.filter(Job.remote_type == filters.remote_type)
    if filters.status:
        query = query.filter(Job.status == filters.status)
    if filters.experience_level:
        query = query.filter(Job.experience_level == filters.experience_level)
    if filters.category_id:
        query = query.filter(Job.category_id == filters.category_id)
    if filters.subcategory_id:
        query = query.filter(Job.subcategory_id == filters.subcategory_id)
    if filters.folder_id:
        query = query.join(Job.folders).filter(Folder.id == filters.folder_id)
    if filters.tag_name:
        query = query.join(Job.tags).filter(Tag.name.ilike(filters.tag_name))
    if filters.min_salary:
        query = query.filter(
            or_(
                Job.salary_min >= filters.min_salary,
                Job.salary_max >= filters.min_salary,
            )
        )
    if filters.max_salary:
        query = query.filter(
            or_(
                Job.salary_max <= filters.max_salary,
                Job.salary_min <= filters.max_salary,
            )
        )
    if filters.is_ai_enriched is not None:
        query = query.filter(Job.is_ai_enriched == filters.is_ai_enriched)
    if filters.from_date:
        query = query.filter(Job.first_seen_at >= filters.from_date)
    if filters.to_date:
        query = query.filter(Job.first_seen_at <= filters.to_date)

    # Sorting
    sort_column = getattr(Job, filters.sort_by, Job.last_updated_at)
    if filters.sort_order == "asc":
        query = query.order_by(sort_column.asc())
    else:
        query = query.order_by(sort_column.desc())

    return query


@router.get("", response_model=PaginatedResponse[JobResponse])
async def list_jobs(
    search: Optional[str] = None,
    company: Optional[str] = None,
    location: Optional[str] = None,
    remote_type: Optional[RemoteType] = None,
    status: Optional[JobStatus] = None,
    experience_level: Optional[ExperienceLevel] = None,
    category_id: Optional[int] = None,
    subcategory_id: Optional[int] = None,
    folder_id: Optional[int] = None,
    tag_name: Optional[str] = None,
    min_salary: Optional[float] = None,
    max_salary: Optional[float] = None,
    is_ai_enriched: Optional[bool] = None,
    sort_by: str = "last_updated_at",
    sort_order: str = "desc",
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> Any:
    filters = JobFilterParams(
        search=search,
        company=company,
        location=location,
        remote_type=remote_type,
        status=status,
        experience_level=experience_level,
        category_id=category_id,
        subcategory_id=subcategory_id,
        folder_id=folder_id,
        tag_name=tag_name,
        min_salary=min_salary,
        max_salary=max_salary,
        is_ai_enriched=is_ai_enriched,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )

    base_query = select(Job).options(
        selectinload(Job.category),
        selectinload(Job.subcategory),
        selectinload(Job.folders),
        selectinload(Job.tags),
        selectinload(Job.job_sources),
    )

    filtered_query = apply_job_filters(base_query, filters)

    # Count total
    count_query = select(func.count(distinct(Job.id)))
    count_filtered = apply_job_filters(count_query, filters)
    total_res = await db.execute(count_filtered)
    total = total_res.scalar() or 0

    # Paginate
    paginated_query = filtered_query.offset((page - 1) * page_size).limit(page_size)
    results = await db.execute(paginated_query)
    jobs = results.scalars().unique().all()

    total_pages = math.ceil(total / page_size) if total > 0 else 0

    return PaginatedResponse(
        items=[JobResponse.model_validate(j) for j in jobs],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.patch("/bulk/status", response_model=MessageResponse)
async def bulk_update_job_status(
    req: JobBulkStatusUpdate,
    db: AsyncSession = Depends(get_db),
) -> Any:
    if not req.job_ids:
        return MessageResponse(message="No jobs selected.")

    stmt = select(Job).where(Job.id.in_(req.job_ids))
    res = await db.execute(stmt)
    jobs = res.scalars().all()

    now = datetime.datetime.now(datetime.timezone.utc)
    for j in jobs:
        j.status = req.status
        j.last_updated_at = now

    await db.commit()
    return MessageResponse(message=f"Updated status to {req.status.value} for {len(jobs)} jobs.")


@router.patch("/{job_id}/status", response_model=JobResponse)
async def update_single_job_status(
    job_id: int,
    req: JobStatusUpdate,
    db: AsyncSession = Depends(get_db),
) -> Any:
    query = (
        select(Job)
        .where(Job.id == job_id)
        .options(
            selectinload(Job.category),
            selectinload(Job.subcategory),
            selectinload(Job.folders),
            selectinload(Job.tags),
            selectinload(Job.job_sources),
        )
    )
    res = await db.execute(query)
    job = res.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    job.status = req.status
    job.last_updated_at = datetime.datetime.now(datetime.timezone.utc)
    await db.commit()
    await db.refresh(job)
    return job


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(job_id: int, db: AsyncSession = Depends(get_db)) -> Any:
    query = (
        select(Job)
        .where(Job.id == job_id)
        .options(
            selectinload(Job.category),
            selectinload(Job.subcategory),
            selectinload(Job.folders),
            selectinload(Job.tags),
            selectinload(Job.job_sources),
        )
    )
    res = await db.execute(query)
    job = res.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.patch("/{job_id}", response_model=JobResponse)
async def update_job(
    job_id: int,
    job_in: JobUpdate,
    db: AsyncSession = Depends(get_db)
) -> Any:
    query = (
        select(Job)
        .where(Job.id == job_id)
        .options(
            selectinload(Job.category),
            selectinload(Job.subcategory),
            selectinload(Job.folders),
            selectinload(Job.tags),
            selectinload(Job.job_sources),
        )
    )
    res = await db.execute(query)
    job = res.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    update_data = job_in.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        setattr(job, field, val)

    job.last_updated_at = datetime.datetime.now(datetime.timezone.utc)
    await db.commit()
    await db.refresh(job)
    return job


@router.delete("/{job_id}", response_model=MessageResponse)
async def hard_delete_job(job_id: int, db: AsyncSession = Depends(get_db)) -> Any:
    job = await db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    await db.delete(job)
    await db.commit()
    return MessageResponse(message="Job deleted successfully.")


@router.post("/bulk", response_model=MessageResponse)
async def bulk_job_actions(
    req: BulkJobActionRequest,
    db: AsyncSession = Depends(get_db)
) -> Any:
    if not req.job_ids:
        return MessageResponse(message="No jobs selected.")

    now = datetime.datetime.now(datetime.timezone.utc)

    if req.action == "mark_viewed":
        stmt = select(Job).where(Job.id.in_(req.job_ids))
        res = await db.execute(stmt)
        for j in res.scalars().all():
            j.status = JobStatus.VIEWED
            j.last_updated_at = now
    elif req.action == "mark_unviewed":
        stmt = select(Job).where(Job.id.in_(req.job_ids))
        res = await db.execute(stmt)
        for j in res.scalars().all():
            j.status = JobStatus.UNVIEWED
            j.last_updated_at = now
    elif req.action == "mark_not_relevant":
        stmt = select(Job).where(Job.id.in_(req.job_ids))
        res = await db.execute(stmt)
        for j in res.scalars().all():
            j.status = JobStatus.NOT_RELEVANT
            j.last_updated_at = now
    elif req.action == "favorite":
        stmt = select(Job).where(Job.id.in_(req.job_ids))
        res = await db.execute(stmt)
        for j in res.scalars().all():
            j.status = JobStatus.FAVORITE
            j.last_updated_at = now
    elif req.action == "unfavorite":
        stmt = select(Job).where(Job.id.in_(req.job_ids))
        res = await db.execute(stmt)
        for j in res.scalars().all():
            j.status = JobStatus.UNVIEWED
            j.last_updated_at = now
    elif req.action == "move_to_trash":
        stmt = select(Job).where(Job.id.in_(req.job_ids))
        res = await db.execute(stmt)
        for j in res.scalars().all():
            j.status = JobStatus.TRASH
            j.last_updated_at = now
    elif req.action == "restore_from_trash":
        stmt = select(Job).where(Job.id.in_(req.job_ids))
        res = await db.execute(stmt)
        for j in res.scalars().all():
            j.status = JobStatus.UNVIEWED
            j.last_updated_at = now
    elif req.action == "hard_delete":
        stmt = delete(Job).where(Job.id.in_(req.job_ids))
        await db.execute(stmt)
    elif req.action == "add_folder" and req.folder_id:
        folder = await db.get(Folder, req.folder_id)
        if not folder:
            raise HTTPException(status_code=404, detail="Folder not found")
        for j_id in req.job_ids:
            exists = await db.execute(
                select(job_folders).where(
                    job_folders.c.job_id == j_id,
                    job_folders.c.folder_id == req.folder_id
                )
            )
            if not exists.first():
                await db.execute(
                    job_folders.insert().values(job_id=j_id, folder_id=req.folder_id, added_at=now)
                )

    await db.commit()
    return MessageResponse(message=f"Action '{req.action}' executed successfully on {len(req.job_ids)} jobs.")


@router.post("/{job_id}/enrich", response_model=JobResponse)
async def enrich_single_job(job_id: int, db: AsyncSession = Depends(get_db)) -> Any:
    query = (
        select(Job)
        .where(Job.id == job_id)
        .options(
            selectinload(Job.category),
            selectinload(Job.subcategory),
            selectinload(Job.folders),
            selectinload(Job.tags),
            selectinload(Job.job_sources),
        )
    )
    res = await db.execute(query)
    job = res.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    text_to_enrich = f"{job.title} at {job.company}\n\n{job.description_markdown or ''}"
    enriched_job = await AIEnrichmentService.enrich_job(raw_text=text_to_enrich)

    if enriched_job:
        job.title = enriched_job.title
        job.company = enriched_job.company
        if enriched_job.location:
            job.location = enriched_job.location
        if enriched_job.salary_min:
            job.salary_min = enriched_job.salary_min
            job.salary_max = enriched_job.salary_max
            job.salary_currency = enriched_job.salary_currency
            job.salary_raw = enriched_job.salary_raw
        if enriched_job.remote_type and enriched_job.remote_type in RemoteType.__members__:
            job.remote_type = RemoteType[enriched_job.remote_type]
        if enriched_job.experience_level and enriched_job.experience_level in ExperienceLevel.__members__:
            job.experience_level = ExperienceLevel[enriched_job.experience_level]
        job.is_ai_enriched = True
        job.confidence_score = 0.99
        job.last_updated_at = datetime.datetime.now(datetime.timezone.utc)
        await db.commit()
        await db.refresh(job)

    return job
