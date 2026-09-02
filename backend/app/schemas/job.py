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
    status: Optional[JobStatus] = JobStatus.UNVIEWED
    is_ai_enriched: Optional[bool] = False
    confidence_score: Optional[float] = 1.0


class JobCreate(JobBase):
    dedup_hash: Optional[str] = None


class JobUpdate(BaseModel):
    title: Optional[str] = None
    company: Optional[str] = None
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
    action: str  # "mark_viewed", "mark_unviewed", "mark_not_relevant", "favorite", "unfavorite", "move_to_trash", "restore_from_trash", "hard_delete", "add_folder", "remove_folder"
    folder_id: Optional[int] = None


class JobFilterParams(BaseModel):
    search: Optional[str] = None
    company: Optional[str] = None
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
    sort_by: Optional[str] = "last_updated_at"  # "first_seen_at", "last_updated_at", "salary_max", "company", "title"
    sort_order: Optional[str] = "desc"  # "asc", "desc"
    page: int = 1
    page_size: int = 25
