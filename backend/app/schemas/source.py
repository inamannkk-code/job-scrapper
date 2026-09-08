import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict
from app.models.source import ATSType, HealthStatus, ScheduleType, ScraperType, SourceCurrentStatus


class SourceBase(BaseModel):
    name: str
    custom_name: Optional[str] = None
    url: str
    scraper_type: Optional[ScraperType] = ScraperType.ATS
    ats_type: Optional[ATSType] = ATSType.UNKNOWN
    target_categories: Optional[List[str]] = []
    target_keywords: Optional[Dict[str, Any]] = None
    schedule_type: Optional[ScheduleType] = ScheduleType.NEVER
    is_auto_fetch_enabled: Optional[bool] = False
    schedule_cron: Optional[str] = None
    is_ai_enabled: Optional[bool] = False
    rate_limit_delay_seconds: Optional[float] = 2.0
    job_limit: Optional[int] = None


class SourceCreate(SourceBase):
    pass


class SourceUpdate(BaseModel):
    name: Optional[str] = None
    custom_name: Optional[str] = None
    url: Optional[str] = None
    scraper_type: Optional[ScraperType] = None
    ats_type: Optional[ATSType] = None
    target_categories: Optional[List[str]] = None
    target_keywords: Optional[Dict[str, Any]] = None
    schedule_type: Optional[ScheduleType] = None
    is_auto_fetch_enabled: Optional[bool] = None
    schedule_cron: Optional[str] = None
    is_ai_enabled: Optional[bool] = None
    rate_limit_delay_seconds: Optional[float] = None
    job_limit: Optional[int] = None
    health_status: Optional[HealthStatus] = None
    current_status: Optional[SourceCurrentStatus] = None


class SourceResponse(SourceBase):
    id: int
    health_status: HealthStatus
    current_status: SourceCurrentStatus = SourceCurrentStatus.IDLE
    schedule_type: ScheduleType = ScheduleType.NEVER
    is_auto_fetch_enabled: bool = False
    last_run_at: Optional[datetime.datetime] = None
    created_at: datetime.datetime
    total_jobs: Optional[int] = 0

    model_config = ConfigDict(from_attributes=True)


class ActiveScrapeRun(BaseModel):
    run_id: str
    source_id: int
    source_name: str
    status: str
    elapsed_seconds: int
    pages_scanned: int
    current_job_title: Optional[str] = None
    jobs_discovered: int
    jobs_matching: int
    jobs_new: int
    jobs_duplicate: int
    errors_count: int
