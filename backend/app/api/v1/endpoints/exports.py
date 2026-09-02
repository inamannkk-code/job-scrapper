import datetime
import os
from typing import Any, List
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.core.database import get_db
from app.models.export import ExportFormat, ExportHistory, ExportStatus
from app.models.folder import job_folders
from app.models.job import Job
from app.schemas.export import ExportFilterRequest, ExportHistoryResponse, ExportRequest
from app.services.export_service import ExportService
from app.api.v1.endpoints.jobs import apply_job_filters

router = APIRouter()

EXPORTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../exports_storage"))
os.makedirs(EXPORTS_DIR, exist_ok=True)


@router.post("/generate")
async def generate_granular_export(
    req: ExportFilterRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Direct multi-filtered export generation.
    Filters by workspace, origin websites, hiring companies, categories, folders, statuses, and date range.
    Returns the file stream directly for instant download.
    """
    jobs = await ExportService.query_jobs_for_export(db, req)

    now_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = "xlsx" if req.format == "xlsx" else "csv"
    filename = f"jobs_export_{now_str}.{ext}"
    file_path = os.path.join(EXPORTS_DIR, filename)

    try:
        if req.format == "xlsx":
            ExportService.generate_excel(jobs, file_path, req.columns)
            media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            ExportService.generate_csv(jobs, file_path, req.columns)
            media_type = "text/csv"

        # Record in history
        format_enum = ExportFormat.XLSX if req.format == "xlsx" else ExportFormat.CSV
        export_record = ExportHistory(
            filename=filename,
            file_path=file_path,
            format=format_enum,
            status=ExportStatus.COMPLETED,
            record_count=len(jobs),
        )
        db.add(export_record)
        await db.commit()

        return FileResponse(
            path=file_path,
            filename=filename,
            media_type=media_type,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Export generation failed: {str(e)}")


@router.post("", response_model=ExportHistoryResponse)
async def create_export(
    req: ExportRequest,
    db: AsyncSession = Depends(get_db)
) -> Any:
    # Fetch targeted jobs
    query = select(Job).options(
        selectinload(Job.category),
        selectinload(Job.subcategory),
        selectinload(Job.folders),
        selectinload(Job.tags),
        selectinload(Job.source),
    )

    if req.scope == "selected" and req.job_ids:
        query = query.where(Job.id.in_(req.job_ids))
    elif req.scope == "folder" and req.folder_id:
        query = query.join(job_folders, job_folders.c.job_id == Job.id).where(job_folders.c.folder_id == req.folder_id)
    elif req.job_ids:
        query = query.where(Job.id.in_(req.job_ids))
    elif req.filter_criteria:
        query = apply_job_filters(query, req.filter_criteria)

    result = await db.execute(query)
    jobs = result.scalars().unique().all()

    now_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = "xlsx" if req.format == ExportFormat.XLSX else "csv"
    filename = f"jobs_export_{now_str}.{ext}"
    file_path = os.path.join(EXPORTS_DIR, filename)

    fields_to_export = req.columns or req.selected_fields

    try:
        if req.format == ExportFormat.XLSX:
            ExportService.generate_excel(list(jobs), file_path, fields_to_export)
        else:
            ExportService.generate_csv(list(jobs), file_path, fields_to_export)

        export_record = ExportHistory(
            filename=filename,
            file_path=file_path,
            format=req.format,
            status=ExportStatus.COMPLETED,
            record_count=len(jobs),
        )
        db.add(export_record)
        await db.commit()
        await db.refresh(export_record)

        resp = ExportHistoryResponse.model_validate(export_record)
        resp.download_url = f"/api/v1/exports/{export_record.id}/download"
        return resp

    except Exception as e:
        export_record = ExportHistory(
            filename=filename,
            file_path=file_path,
            format=req.format,
            status=ExportStatus.FAILED,
            record_count=len(jobs),
            error_message=str(e),
        )
        db.add(export_record)
        await db.commit()
        raise HTTPException(status_code=500, detail=f"Export failed: {str(e)}")


@router.get("/history", response_model=List[ExportHistoryResponse])
async def list_export_history(db: AsyncSession = Depends(get_db)) -> Any:
    stmt = select(ExportHistory).order_by(ExportHistory.created_at.desc()).limit(50)
    result = await db.execute(stmt)
    records = result.scalars().all()

    items = []
    for r in records:
        resp = ExportHistoryResponse.model_validate(r)
        resp.download_url = f"/api/v1/exports/{r.id}/download"
        items.append(resp)
    return items


@router.get("/{export_id}/download")
async def download_export(export_id: int, db: AsyncSession = Depends(get_db)):
    record = await db.get(ExportHistory, export_id)
    if not record or not os.path.exists(record.file_path):
        raise HTTPException(status_code=404, detail="Export file not found")

    media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if record.format == ExportFormat.XLSX else "text/csv"
    return FileResponse(
        path=record.file_path,
        filename=record.filename,
        media_type=media_type,
    )
