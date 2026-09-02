import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict
from app.models.scrape_run import ScrapeStatus


class ScrapeRunResponse(BaseModel):
    id: int
    source_id: int
    source_name: Optional[str] = None
    status: ScrapeStatus
    discovered_count: int
    matched_count: int
    new_count: int
    duplicate_count: int
    error_count: int
    error_log: Optional[str] = None
    started_at: datetime.datetime
    finished_at: Optional[datetime.datetime] = None

    model_config = ConfigDict(from_attributes=True)
