import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict


class SubcategoryBase(BaseModel):
    name: str
    description: Optional[str] = None


class SubcategoryCreate(SubcategoryBase):
    category_id: int


class SubcategoryResponse(SubcategoryBase):
    id: int
    category_id: int
    created_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)


class CategoryBase(BaseModel):
    name: str
    description: Optional[str] = None


class CategoryCreate(CategoryBase):
    pass


class CategorySimpleResponse(CategoryBase):
    id: int
    created_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)


class CategoryResponse(CategoryBase):
    id: int
    created_at: datetime.datetime
    subcategories: List[SubcategoryResponse] = []

    model_config = ConfigDict(from_attributes=True)
