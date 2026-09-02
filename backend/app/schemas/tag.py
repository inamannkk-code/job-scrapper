import datetime
from pydantic import BaseModel, ConfigDict


class TagBase(BaseModel):
    name: str


class TagCreate(TagBase):
    pass


class TagResponse(TagBase):
    id: int
    created_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)


class JobTagAssignRequest(BaseModel):
    job_ids: list[int]
    tag_names: list[str]
