import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict
from app.models.job import JobStatus, RemoteType, ExperienceLevel
from app.schemas.category import CategoryResponse, CategorySimpleResponse, SubcategoryResponse
from app.schemas.folder import FolderResponse
from app.schemas.tag import TagResponse
from app.schemas.job_source import JobSourceResponse


class JobBase(BaseModel):
    title: str
    company: str
    hiring_company: Optional[str] = None
    workspace_id: Optional[str] = "00000000-0000-0000-0000-000000000001"
    source_id: Optional[int] = None
    source_name: Optional[str] = None
    source_name_cached: Optional[str] = None
    source_url: Optional[str] = None
    location: Optional[str] = None
    country: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    remote_type: Optional[RemoteType] = RemoteType.UNKNOWN
    employment_type: Optional[str] = None
    experience_level: Optional[ExperienceLevel] = ExperienceLevel.UNKNOWN
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_currency: Optional[str] = "USD"
    salary_raw: Optional[str] = None
    category_id: Optional[int] = None
    subcategory_id: Optional[int] = None
    description_markdown: Optional[str] = None
    apply_url: str
    status: Optional[JobStatus] = JobStatus.INBOX
    is_ai_enriched: Optional[bool] = False
    confidence_score: Optional[float] = 1.0


class JobCreate(JobBase):
    dedup_hash: Optional[str] = None


class JobUpdate(BaseModel):
    title: Optional[str] = None
    company: Optional[str] = None
    hiring_company: Optional[str] = None
    location: Optional[str] = None
    country: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    remote_type: Optional[RemoteType] = None
    employment_type: Optional[str] = None
    experience_level: Optional[ExperienceLevel] = None
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_currency: Optional[str] = None
    salary_raw: Optional[str] = None
    category_id: Optional[int] = None
    subcategory_id: Optional[int] = None
    description_markdown: Optional[str] = None
    apply_url: Optional[str] = None
    status: Optional[JobStatus] = None
    is_ai_enriched: Optional[bool] = None
    confidence_score: Optional[float] = None


class JobResponse(JobBase):
    id: int
    dedup_hash: str
    first_seen_at: datetime.datetime
    last_updated_at: datetime.datetime
    category: Optional[CategorySimpleResponse] = None
    subcategory: Optional[SubcategoryResponse] = None
    folders: List[FolderResponse] = []
    tags: List[TagResponse] = []
    job_sources: List[JobSourceResponse] = []

    model_config = ConfigDict(from_attributes=True)


class JobStatusUpdate(BaseModel):
    status: JobStatus


class JobBulkStatusUpdate(BaseModel):
    job_ids: List[int]
    status: JobStatus


class BulkJobActionRequest(BaseModel):
    job_ids: List[int]
    action: str
    folder_id: Optional[int] = None


class JobFilterParams(BaseModel):
    workspace_id: Optional[str] = None
    source_id: Optional[int] = None
    company: Optional[str] = None
    hiring_company: Optional[str] = None
    search: Optional[str] = None
    location: Optional[str] = None
    remote_type: Optional[RemoteType] = None
    status: Optional[JobStatus] = None
    experience_level: Optional[ExperienceLevel] = None
    category_id: Optional[int] = None
    subcategory_id: Optional[int] = None
    folder_id: Optional[int] = None
    tag_name: Optional[str] = None
    min_salary: Optional[float] = None
    max_salary: Optional[float] = None
    is_ai_enriched: Optional[bool] = None
    from_date: Optional[datetime.datetime] = None
    to_date: Optional[datetime.datetime] = None
    sort_by: Optional[str] = "last_updated_at"
    sort_order: Optional[str] = "desc"
    page: int = 1
    page_size: int = 25
