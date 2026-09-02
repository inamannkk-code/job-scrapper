import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict


class JobSourceResponse(BaseModel):
    id: int
    job_id: int
    source_id: int
    external_job_id: Optional[str] = None
    source_url: str
    extracted_metadata: Optional[Dict[str, Any]] = None
    detected_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)
