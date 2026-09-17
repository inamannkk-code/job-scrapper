import datetime
import math
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import delete, distinct, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.core.database import get_db
from app.models.category import Category, Subcategory
from app.models.folder import Folder, job_folders
from app.models.job import ExperienceLevel, Job, JobStatus, RemoteType
from app.models.job_source import JobSource
from app.models.source import Source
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
    if filters.workspace_id:
        query = query.filter(Job.workspace_id == filters.workspace_id)
    if filters.source_id:
        query = query.filter(
            or_(
                Job.source_id == filters.source_id,
                Job.id.in_(select(JobSource.job_id).where(JobSource.source_id == filters.source_id)),
            )
        )
    if filters.hiring_company:
        query = query.filter(
            or_(
                Job.hiring_company.ilike(f"%{filters.hiring_company}%"),
                Job.company.ilike(f"%{filters.hiring_company}%"),
            )
        )
    elif filters.company:
        query = query.filter(
            or_(
                Job.hiring_company.ilike(f"%{filters.company}%"),
                Job.company.ilike(f"%{filters.company}%"),
            )
        )

    if filters.search and filters.search.strip():
        term = f"%{filters.search.strip()}%"
        query = query.filter(
            or_(
                Job.title.ilike(term),
                Job.hiring_company.ilike(term),
                Job.company.ilike(term),
                Job.source_name_cached.ilike(term),
                Job.location.ilike(term),
                Job.description_markdown.ilike(term),
                Job.category.has(Category.name.ilike(term)),
                Job.subcategory.has(Subcategory.name.ilike(term)),
                Job.tags.any(Tag.name.ilike(term)),
            )
        )
    if filters.location:
        query = query.filter(Job.location.ilike(f"%{filters.location}%"))
    if filters.remote_type:
        query = query.filter(Job.remote_type == filters.remote_type)
    if filters.status and str(filters.status).upper() != "ALL":
        status_val = str(filters.status.value if hasattr(filters.status, "value") else filters.status).upper()
        if status_val == "INBOX":
            query = query.filter(Job.status.in_([JobStatus.INBOX, JobStatus.UNVIEWED]))
        elif status_val == "SHORTLISTED":
            query = query.filter(Job.status.in_([JobStatus.SHORTLISTED, JobStatus.FAVORITE]))
        elif status_val == "IN_REVIEW":
            query = query.filter(Job.status.in_([JobStatus.IN_REVIEW, JobStatus.VIEWED]))
        elif status_val == "APPLIED":
            query = query.filter(Job.status == JobStatus.APPLIED)
        elif status_val == "NOT_RELEVANT":
            query = query.filter(Job.status.in_([JobStatus.NOT_RELEVANT, JobStatus.ARCHIVED]))
        elif status_val == "TRASH":
            query = query.filter(Job.status == JobStatus.TRASH)
        elif hasattr(JobStatus, status_val):
            query = query.filter(Job.status == getattr(JobStatus, status_val))
        else:
            query = query.filter(Job.status == status_val)
    elif not filters.status or str(filters.status).upper() == "ALL":
        query = query.filter(Job.status != JobStatus.TRASH)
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

    return query


@router.get("", response_model=PaginatedResponse[JobResponse])
async def list_jobs(
    workspace_id: Optional[str] = Query(None),
    source_id: Optional[int] = Query(None),
    company: Optional[str] = Query(None),
    hiring_company: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    location: Optional[str] = Query(None),
    remote_type: Optional[RemoteType] = Query(None),
    status: Optional[str] = Query(None),
    experience_level: Optional[ExperienceLevel] = Query(None),
    category_id: Optional[int] = Query(None),
    subcategory_id: Optional[int] = Query(None),
    folder_id: Optional[int] = Query(None),
    tag_name: Optional[str] = Query(None),
    min_salary: Optional[float] = Query(None),
    max_salary: Optional[float] = Query(None),
    is_ai_enriched: Optional[bool] = Query(None),
    from_date: Optional[datetime.datetime] = Query(None),
    to_date: Optional[datetime.datetime] = Query(None),
    sort_by: str = Query("last_updated_at"),
    sort_order: str = Query("desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> Any:
    filters = JobFilterParams(
        workspace_id=workspace_id,
        source_id=source_id,
        company=company,
        hiring_company=hiring_company,
        search=search,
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
        from_date=from_date,
        to_date=to_date,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )

    base_query = select(Job).options(
        selectinload(Job.source),
        selectinload(Job.category),
        selectinload(Job.subcategory),
        selectinload(Job.folders),
        selectinload(Job.tags),
        selectinload(Job.job_sources).selectinload(JobSource.source),
    )
    filtered_query = apply_job_filters(base_query, filters)

    count_query = select(func.count()).select_from(apply_job_filters(select(Job), filters).subquery())
    total_count_res = await db.execute(count_query)
    total_count = total_count_res.scalar() or 0

    sort_column = getattr(Job, filters.sort_by, Job.last_updated_at)
    if filters.sort_order.lower() == "asc":
        filtered_query = filtered_query.order_by(sort_column.asc())
    else:
        filtered_query = filtered_query.order_by(sort_column.desc())

    offset = (filters.page - 1) * filters.page_size
    paginated_query = filtered_query.offset(offset).limit(filters.page_size)

    result = await db.execute(paginated_query)
    jobs = result.scalars().unique().all()

    total_pages = math.ceil(total_count / filters.page_size) if filters.page_size > 0 else 1

    return PaginatedResponse(
        items=list(jobs),
        total=total_count,
        page=filters.page,
        page_size=filters.page_size,
        total_pages=total_pages,
    )


@router.get("/status-counts")
async def get_job_status_counts(
    workspace_id: Optional[str] = Query(None),
    source_id: Optional[int] = Query(None),
    company: Optional[str] = Query(None),
    hiring_company: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    location: Optional[str] = Query(None),
    remote_type: Optional[RemoteType] = Query(None),
    category_id: Optional[int] = Query(None),
    subcategory_id: Optional[int] = Query(None),
    folder_id: Optional[int] = Query(None),
    tag_name: Optional[str] = Query(None),
    min_salary: Optional[float] = Query(None),
    max_salary: Optional[float] = Query(None),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, int]:
    """Returns counts for all standard status tabs (ALL, INBOX, SHORTLISTED, IN_REVIEW, APPLIED, NOT_RELEVANT, TRASH)."""
    base_query = select(Job.status, func.count(Job.id))

    if workspace_id:
        base_query = base_query.filter(Job.workspace_id == workspace_id)
    if source_id:
        base_query = base_query.filter(
            or_(
                Job.source_id == source_id,
                Job.id.in_(select(JobSource.job_id).where(JobSource.source_id == source_id)),
            )
        )
    if hiring_company:
        base_query = base_query.filter(
            or_(
                Job.hiring_company.ilike(f"%{hiring_company}%"),
                Job.company.ilike(f"%{hiring_company}%"),
            )
        )
    elif company:
        base_query = base_query.filter(
            or_(
                Job.hiring_company.ilike(f"%{company}%"),
                Job.company.ilike(f"%{company}%"),
            )
        )
    if search and search.strip():
        term = f"%{search.strip()}%"
        base_query = base_query.filter(
            or_(
                Job.title.ilike(term),
                Job.hiring_company.ilike(term),
                Job.company.ilike(term),
                Job.source_name_cached.ilike(term),
                Job.location.ilike(term),
                Job.description_markdown.ilike(term),
                Job.category.has(Category.name.ilike(term)),
                Job.subcategory.has(Subcategory.name.ilike(term)),
                Job.tags.any(Tag.name.ilike(term)),
            )
        )
    if location:
        base_query = base_query.filter(Job.location.ilike(f"%{location}%"))
    if remote_type:
        base_query = base_query.filter(Job.remote_type == remote_type)
    if category_id:
        base_query = base_query.filter(Job.category_id == category_id)
    if subcategory_id:
        base_query = base_query.filter(Job.subcategory_id == subcategory_id)
    if folder_id:
        base_query = base_query.join(Job.folders).filter(Folder.id == folder_id)
    if tag_name:
        base_query = base_query.join(Job.tags).filter(Tag.name.ilike(tag_name))
    if min_salary:
        base_query = base_query.filter(
            or_(
                Job.salary_min >= min_salary,
                Job.salary_max >= min_salary,
            )
        )
    if max_salary:
        base_query = base_query.filter(
            or_(
                Job.salary_max <= max_salary,
                Job.salary_min <= max_salary,
            )
        )

    base_query = base_query.group_by(Job.status)
    res = await db.execute(base_query)
    raw_counts = {str(st.value if hasattr(st, "value") else st).upper(): cnt for st, cnt in res.all()}

    inbox_cnt = raw_counts.get("INBOX", 0) + raw_counts.get("UNVIEWED", 0)
    shortlisted_cnt = raw_counts.get("SHORTLISTED", 0) + raw_counts.get("FAVORITE", 0)
    in_review_cnt = raw_counts.get("IN_REVIEW", 0) + raw_counts.get("VIEWED", 0)
    applied_cnt = raw_counts.get("APPLIED", 0)
    not_relevant_cnt = raw_counts.get("NOT_RELEVANT", 0) + raw_counts.get("ARCHIVED", 0)
    trash_cnt = raw_counts.get("TRASH", 0)
    all_cnt = sum(cnt for st, cnt in raw_counts.items() if st != "TRASH")

    return {
        "ALL": all_cnt,
        "INBOX": inbox_cnt,
        "SHORTLISTED": shortlisted_cnt,
        "IN_REVIEW": in_review_cnt,
        "APPLIED": applied_cnt,
        "NOT_RELEVANT": not_relevant_cnt,
        "TRASH": trash_cnt,
    }


@router.get("/filters/companies")
async def get_filter_companies(
    workspace_id: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    """Returns unique hiring companies with their active job counts for quick-select combobox."""
    query = (
        select(
            func.coalesce(Job.hiring_company, Job.company).label("company_name"),
            func.count(Job.id).label("job_count")
        )
        .group_by("company_name")
        .order_by(func.count(Job.id).desc())
    )
    if workspace_id and isinstance(workspace_id, str):
        query = query.where(Job.workspace_id == workspace_id)

    result = await db.execute(query)
    rows = result.all()
    return [{"company": r[0], "count": r[1]} for r in rows if r[0]]


@router.get("/filters/sources")
async def get_filter_sources(
    workspace_id: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    """Returns all origin scraping websites with active job counts."""
    subq = (
        select(
            Job.source_id,
            func.count(distinct(Job.id)).label("job_count")
        )
        .where(Job.status != JobStatus.TRASH)
        .group_by(Job.source_id)
        .subquery()
    )
    query = (
        select(
            Source.id,
            Source.name,
            Source.custom_name,
            Source.domain,
            Source.favicon_url,
            func.coalesce(subq.c.job_count, 0).label("job_count")
        )
        .outerjoin(subq, subq.c.source_id == Source.id)
        .order_by(func.coalesce(subq.c.job_count, 0).desc(), Source.created_at.desc())
    )
    if workspace_id and isinstance(workspace_id, str):
        query = query.where(Source.workspace_id == workspace_id)

    result = await db.execute(query)
    rows = result.all()
    return [
        {
            "source_id": r[0],
            "name": r[2] or r[1],
            "custom_name": r[2],
            "original_name": r[1],
            "domain": r[3],
            "favicon_url": r[4],
            "job_count": r[5],
        }
        for r in rows
    ]


@router.get("/{id}", response_model=JobResponse)
async def get_job(id: int, db: AsyncSession = Depends(get_db)) -> Any:
    query = (
        select(Job)
        .options(
            selectinload(Job.source),
            selectinload(Job.category),
            selectinload(Job.subcategory),
            selectinload(Job.folders),
            selectinload(Job.tags),
            selectinload(Job.job_sources).selectinload(JobSource.source),
        )
        .where(Job.id == id)
    )
    result = await db.execute(query)
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.patch("/{id}/status", response_model=JobResponse)
async def update_job_status_fast(
    id: int,
    payload: Dict[str, str],
    db: AsyncSession = Depends(get_db)
) -> Any:
    """Fast status transition for Kanban drag-and-drop."""
    job = await db.get(Job, id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    new_status_str = payload.get("status", "").upper()
    if not hasattr(JobStatus, new_status_str):
        raise HTTPException(status_code=400, detail=f"Invalid status: {new_status_str}")

    job.status = getattr(JobStatus, new_status_str)
    job.last_updated_at = datetime.datetime.now(datetime.timezone.utc)
    await db.commit()
    await db.refresh(job)
    return await get_job(id, db)


@router.put("/{id}", response_model=JobResponse)
async def update_job(id: int, payload: JobUpdate, db: AsyncSession = Depends(get_db)) -> Any:
    job = await db.get(Job, id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(job, field, value)

    job.last_updated_at = datetime.datetime.now(datetime.timezone.utc)
    await db.commit()
    await db.refresh(job)
    return await get_job(id, db)


@router.delete("/{id}", response_model=MessageResponse)
async def delete_job(
    id: int,
    permanent: bool = Query(False),
    db: AsyncSession = Depends(get_db)
) -> Any:
    """
    Deletes a job. If permanent=True or already in TRASH, hard-deletes from DB.
    Otherwise moves to TRASH.
    """
    job = await db.get(Job, id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if permanent or job.status == JobStatus.TRASH:
        await db.delete(job)
        await db.commit()
        return MessageResponse(message=f"Job #{id} permanently deleted.")
    else:
        job.status = JobStatus.TRASH
        job.last_updated_at = datetime.datetime.now(datetime.timezone.utc)
        await db.commit()
        return MessageResponse(message=f"Job #{id} moved to Trash.")


@router.post("/{id}/restore", response_model=JobResponse)
async def restore_job_from_trash(id: int, db: AsyncSession = Depends(get_db)) -> Any:
    """Restores a job from TRASH back to INBOX."""
    job = await db.get(Job, id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    job.status = JobStatus.INBOX
    job.last_updated_at = datetime.datetime.now(datetime.timezone.utc)
    await db.commit()
    await db.refresh(job)
    return await get_job(id, db)


@router.post("/bulk/status", response_model=MessageResponse)
async def bulk_update_status(
    payload: JobBulkStatusUpdate, db: AsyncSession = Depends(get_db)
) -> Any:
    now = datetime.datetime.now(datetime.timezone.utc)
    query = select(Job).where(Job.id.in_(payload.job_ids))
    result = await db.execute(query)
    jobs = result.scalars().all()

    for j in jobs:
        j.status = payload.status
        j.last_updated_at = now

    await db.commit()
    return MessageResponse(
        message=f"Successfully updated status to '{payload.status.value}' for {len(jobs)} jobs."
    )


@router.post("/bulk", response_model=MessageResponse)
@router.post("/bulk/actions", response_model=MessageResponse)
async def bulk_actions(
    payload: BulkJobActionRequest, db: AsyncSession = Depends(get_db)
) -> Any:
    now = datetime.datetime.now(datetime.timezone.utc)
    query = select(Job).options(selectinload(Job.folders)).where(Job.id.in_(payload.job_ids))
    result = await db.execute(query)
    jobs = result.scalars().all()

    action = payload.action.lower()

    if action in ["mark_viewed", "in_review"]:
        for j in jobs:
            j.status = JobStatus.IN_REVIEW
            j.last_updated_at = now
    elif action in ["mark_unviewed", "inbox"]:
        for j in jobs:
            j.status = JobStatus.INBOX
            j.last_updated_at = now
    elif action == "shortlist":
        for j in jobs:
            j.status = JobStatus.SHORTLISTED
            j.last_updated_at = now
    elif action == "favorite":
        for j in jobs:
            j.status = JobStatus.FAVORITE
            j.last_updated_at = now
    elif action == "unfavorite":
        for j in jobs:
            j.status = JobStatus.INBOX
            j.last_updated_at = now
    elif action == "applied":
        for j in jobs:
            j.status = JobStatus.APPLIED
            j.last_updated_at = now
    elif action == "mark_not_relevant":
        for j in jobs:
            j.status = JobStatus.NOT_RELEVANT
            j.last_updated_at = now
    elif action == "move_to_trash":
        for j in jobs:
            j.status = JobStatus.TRASH
            j.last_updated_at = now
    elif action == "restore_from_trash":
        for j in jobs:
            j.status = JobStatus.INBOX
            j.last_updated_at = now
    elif action == "hard_delete":
        del_query = delete(Job).where(Job.id.in_(payload.job_ids))
        await db.execute(del_query)
        await db.commit()
        return MessageResponse(message=f"Permanently deleted {len(payload.job_ids)} jobs.")
    elif action == "add_folder" and payload.folder_id:
        folder = await db.get(Folder, payload.folder_id)
        if not folder:
            raise HTTPException(status_code=404, detail="Folder not found")
        for j in jobs:
            if folder not in j.folders:
                j.folders.append(folder)
    elif action == "remove_folder" and payload.folder_id:
        folder = await db.get(Folder, payload.folder_id)
        if not folder:
            raise HTTPException(status_code=404, detail="Folder not found")
        for j in jobs:
            if folder in j.folders:
                j.folders.remove(folder)
    elif action in ["enrich", "ai_enrich"]:
        return await bulk_enrich_jobs(payload=payload, db=db)
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported bulk action: {payload.action}")

    await db.commit()
    return MessageResponse(message=f"Successfully applied action '{payload.action}' to {len(jobs)} jobs.")


@router.post("/bulk/enrich", response_model=MessageResponse)
async def bulk_enrich_jobs(payload: BulkJobActionRequest, db: AsyncSession = Depends(get_db)) -> Any:
    """Batch-enriches multiple jobs with OpenRouter AI for clean Markdown and accurate taxonomy."""
    query = select(Job).where(Job.id.in_(payload.job_ids))
    result = await db.execute(query)
    jobs = result.scalars().all()

    from app.scrapers.deduplicator import _assign_category_and_tags
    now = datetime.datetime.now(datetime.timezone.utc)
    enriched_count = 0

    for j in jobs:
        try:
            ai_data = await AIEnrichmentService.enrich_job_with_ai(
                raw_title=j.title,
                raw_content=j.description_markdown or j.title,
                workspace_id=j.workspace_id,
            )
            if ai_data:
                if ai_data.get("clean_description_markdown"):
                    j.description_markdown = ai_data["clean_description_markdown"]
                if ai_data.get("primary_category"):
                    await _assign_category_and_tags(
                        db=db,
                        workspace_id=j.workspace_id,
                        job=j,
                        primary_category=ai_data.get("primary_category"),
                        semantic_tags=ai_data.get("semantic_tags", []),
                    )
                j.is_ai_enriched = True
                j.last_updated_at = now
                enriched_count += 1
        except Exception:
            continue

    await db.commit()
    return MessageResponse(message=f"Successfully enriched {enriched_count} of {len(jobs)} jobs with AI.")


@router.post("/{id}/enrich", response_model=JobResponse)
async def enrich_single_job(id: int, db: AsyncSession = Depends(get_db)) -> Any:
    """Enriches and rewrites a job's description into clean, professional Markdown using AI."""
    job = await db.get(Job, id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    content_to_enrich = job.description_markdown or ""
    # If the job description is short (< 80 chars) and an apply_url exists, attempt hydration first
    if len(content_to_enrich.strip()) < 80 and job.apply_url:
        from app.services.description_hydrator import DescriptionHydrationService
        try:
            status, html = await DescriptionHydrationService.fetch_html(job.apply_url)
            if status == 200 and html:
                details = DescriptionHydrationService.extract_details_from_html(html, job.apply_url, job.title)
                if details.get("description_markdown") and len(details["description_markdown"].strip()) > len(content_to_enrich.strip()):
                    content_to_enrich = details["description_markdown"]
                    job.description_markdown = content_to_enrich
        except Exception:
            pass

    from app.scrapers.deduplicator import _assign_category_and_tags
    ai_data = await AIEnrichmentService.enrich_job_with_ai(
        raw_title=job.title,
        raw_content=content_to_enrich or job.title,
        workspace_id=job.workspace_id,
    )
    if ai_data:
        if ai_data.get("clean_description_markdown"):
            job.description_markdown = ai_data["clean_description_markdown"]
        if ai_data.get("primary_category"):
            await _assign_category_and_tags(
                db=db,
                workspace_id=job.workspace_id,
                job=job,
                primary_category=ai_data.get("primary_category"),
                semantic_tags=ai_data.get("semantic_tags", []),
            )
        if ai_data.get("hiring_company") and (not job.company or job.company in ["Unknown", "Company Name Hidden", "Company"]):
            job.company = ai_data["hiring_company"]
            job.hiring_company = ai_data["hiring_company"]
        job.is_ai_enriched = True
        job.last_updated_at = datetime.datetime.now(datetime.timezone.utc)
        await db.commit()
        await db.refresh(job)

    return await get_job(id, db)


@router.post("/{id}/hydrate-description", response_model=JobResponse)
async def hydrate_job_description(id: int, db: AsyncSession = Depends(get_db)) -> Any:
    """Fetches and populates the complete markdown description from the job's permalink."""
    from app.services.description_hydrator import DescriptionHydrationService
    job = await db.get(Job, id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    await DescriptionHydrationService.hydrate_single_job(id, db=db)
    await db.refresh(job)
    return await get_job(id, db)


@router.post("/hydrate-missing", response_model=MessageResponse)
async def hydrate_missing_descriptions(
    background_tasks: BackgroundTasks,
    workspace_id: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> Any:
    """Dispatches background hydration for all jobs currently missing a description."""
    from app.services.description_hydrator import DescriptionHydrationService
    target_ws = workspace_id or "default"
    stmt = (
        select(Job.id)
        .where(
            Job.workspace_id == target_ws,
            or_(
                Job.description_markdown.is_(None),
                func.length(Job.description_markdown) < 50,
            ),
        )
        .limit(limit)
    )
    result = await db.execute(stmt)
    job_ids = list(result.scalars().all())
    if not job_ids:
        return MessageResponse(message="No jobs missing descriptions found.")

    background_tasks.add_task(
        DescriptionHydrationService.hydrate_jobs_background,
        job_ids=job_ids,
    )
    return MessageResponse(
        message=f"Queued {len(job_ids)} jobs for background description hydration."
    )


