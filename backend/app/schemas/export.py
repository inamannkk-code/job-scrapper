import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict
from app.models.export import ExportFormat, ExportStatus
from app.schemas.job import JobFilterParams


class ExportRequest(BaseModel):
    format: ExportFormat = ExportFormat.XLSX
    scope: str = "all"  # "all", "selected", "folder", "filtered"
    selected_fields: Optional[List[str]] = None
    columns: Optional[List[str]] = None
    filter_criteria: Optional[JobFilterParams] = None
    job_ids: Optional[List[int]] = None
    folder_id: Optional[int] = None


class ExportHistoryResponse(BaseModel):
    id: int
    filename: str
    format: ExportFormat
    status: ExportStatus
    record_count: int
    error_message: Optional[str] = None
    created_at: datetime.datetime
    download_url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
