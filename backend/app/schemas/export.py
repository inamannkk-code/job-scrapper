import datetime
from typing import Any, Dict, List, Literal, Optional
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


class ExportFilterRequest(BaseModel):
    workspace_id: Optional[str] = "00000000-0000-0000-0000-000000000001"
    format: Literal["xlsx", "csv"] = "xlsx"
    source_ids: Optional[List[int]] = None          # Filter by origin website
    hiring_companies: Optional[List[str]] = None     # Filter by hiring company
    categories: Optional[List[str]] = None
    folder_ids: Optional[List[int]] = None
    statuses: Optional[List[str]] = None             # INBOX, SHORTLISTED, etc.
    remote_types: Optional[List[str]] = None
    min_salary: Optional[float] = None
    date_from: Optional[datetime.datetime] = None
    date_to: Optional[datetime.datetime] = None
    selected_job_ids: Optional[List[int]] = None     # Explicit multi-selection
    columns: Optional[List[str]] = None              # User-chosen column list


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
