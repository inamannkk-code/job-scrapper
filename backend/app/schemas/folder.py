import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict


class FolderBase(BaseModel):
    name: str
    color: Optional[str] = "#3B82F6"
    description: Optional[str] = None


class FolderCreate(FolderBase):
    pass


class FolderUpdate(BaseModel):
    name: Optional[str] = None
    color: Optional[str] = None
    description: Optional[str] = None


class FolderResponse(FolderBase):
    id: int
    created_at: datetime.datetime
    updated_at: Optional[datetime.datetime] = None
    job_count: Optional[int] = 0

    model_config = ConfigDict(from_attributes=True)


class FolderAssignRequest(BaseModel):
    job_ids: List[int]
    folder_id: Optional[int] = None
