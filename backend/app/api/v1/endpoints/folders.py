import datetime
from typing import Any, List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.core.database import get_db
from app.models.folder import Folder, job_folders
from app.models.job import Job
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.folder import FolderAssignRequest, FolderCreate, FolderResponse, FolderUpdate
from app.schemas.job import JobResponse

router = APIRouter()


@router.get("", response_model=List[FolderResponse])
async def list_folders(db: AsyncSession = Depends(get_db)) -> Any:
    stmt = (
        select(Folder, func.count(job_folders.c.job_id).label("job_count"))
        .outerjoin(job_folders, job_folders.c.folder_id == Folder.id)
        .group_by(Folder.id)
        .order_by(Folder.name.asc())
    )
    result = await db.execute(stmt)
    rows = result.all()

    items = []
    for folder, count in rows:
        resp = FolderResponse.model_validate(folder)
        resp.job_count = count
        items.append(resp)
    return items


@router.post("", response_model=FolderResponse)
async def create_folder(folder_in: FolderCreate, db: AsyncSession = Depends(get_db)) -> Any:
    existing = await db.execute(select(Folder).where(Folder.name == folder_in.name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Folder name already exists.")

    now = datetime.datetime.now(datetime.timezone.utc)
    folder = Folder(
        name=folder_in.name,
        color=folder_in.color or "#3B82F6",
        description=folder_in.description,
        created_at=now,
        updated_at=now,
    )
    db.add(folder)
    await db.commit()
    await db.refresh(folder)
    resp = FolderResponse.model_validate(folder)
    resp.job_count = 0
    return resp


@router.get("/{folder_id}", response_model=FolderResponse)
async def get_folder(folder_id: int, db: AsyncSession = Depends(get_db)) -> Any:
    stmt = (
        select(Folder, func.count(job_folders.c.job_id).label("job_count"))
        .outerjoin(job_folders, job_folders.c.folder_id == Folder.id)
        .where(Folder.id == folder_id)
        .group_by(Folder.id)
    )
    res = await db.execute(stmt)
    row = res.first()
    if not row:
        raise HTTPException(status_code=404, detail="Folder not found")
    folder, count = row
    resp = FolderResponse.model_validate(folder)
    resp.job_count = count
    return resp


@router.patch("/{folder_id}", response_model=FolderResponse)
@router.put("/{folder_id}", response_model=FolderResponse)
async def update_folder(
    folder_id: int,
    folder_in: FolderUpdate,
    db: AsyncSession = Depends(get_db)
) -> Any:
    folder = await db.get(Folder, folder_id)
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")

    update_data = folder_in.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        setattr(folder, field, val)

    folder.updated_at = datetime.datetime.now(datetime.timezone.utc)
    await db.commit()
    await db.refresh(folder)
    
    # Get job count
    cnt_res = await db.execute(
        select(func.count(job_folders.c.job_id)).where(job_folders.c.folder_id == folder.id)
    )
    resp = FolderResponse.model_validate(folder)
    resp.job_count = cnt_res.scalar() or 0
    return resp


@router.delete("/{folder_id}", response_model=MessageResponse)
async def delete_folder(folder_id: int, db: AsyncSession = Depends(get_db)) -> Any:
    folder = await db.get(Folder, folder_id)
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")
    await db.delete(folder)
    await db.commit()
    return MessageResponse(message="Folder deleted successfully.")


@router.get("/{folder_id}/jobs", response_model=PaginatedResponse[JobResponse])
async def get_folder_jobs(
    folder_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> Any:
    folder = await db.get(Folder, folder_id)
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")

    stmt = (
        select(Job)
        .join(job_folders, job_folders.c.job_id == Job.id)
        .where(job_folders.c.folder_id == folder_id)
        .options(
            selectinload(Job.source),
            selectinload(Job.category),
            selectinload(Job.subcategory),
            selectinload(Job.folders),
            selectinload(Job.tags),
            selectinload(Job.job_sources).selectinload(JobSource.source),
        )
        .order_by(Job.last_updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await db.execute(stmt)
    jobs = result.scalars().all()

    count_stmt = (
        select(func.count(Job.id))
        .join(job_folders, job_folders.c.job_id == Job.id)
        .where(job_folders.c.folder_id == folder_id)
    )
    total_count = (await db.execute(count_stmt)).scalar() or 0

    return PaginatedResponse(
        items=[JobResponse.model_validate(j) for j in jobs],
        total=total_count,
        page=page,
        page_size=page_size,
        total_pages=(total_count + page_size - 1) // page_size if page_size > 0 else 1,
    )


@router.post("/{folder_id}/jobs/assign", response_model=MessageResponse)
async def assign_jobs_to_folder(
    folder_id: int,
    req: FolderAssignRequest,
    db: AsyncSession = Depends(get_db),
) -> Any:
    folder = await db.get(Folder, folder_id)
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")

    now = datetime.datetime.now(datetime.timezone.utc)
    added_count = 0
    for jid in req.job_ids:
        # Check if already assigned
        chk = await db.execute(
            select(job_folders).where(
                job_folders.c.job_id == jid,
                job_folders.c.folder_id == folder_id,
            )
        )
        if not chk.first():
            await db.execute(
                insert(job_folders).values(
                    job_id=jid,
                    folder_id=folder_id,
                    added_at=now,
                )
            )
            added_count += 1

    await db.commit()
    return MessageResponse(message=f"Successfully assigned {added_count} jobs to folder '{folder.name}'.")
