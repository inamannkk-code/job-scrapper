from typing import Any, List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.core.database import get_db
from app.models.category import Category, Subcategory
from app.schemas.category import (
    CategoryCreate,
    CategoryResponse,
    SubcategoryCreate,
    SubcategoryResponse,
)
from app.schemas.common import MessageResponse

router = APIRouter()


@router.get("", response_model=List[CategoryResponse])
async def list_categories(db: AsyncSession = Depends(get_db)) -> Any:
    stmt = select(Category).options(selectinload(Category.subcategories)).order_by(Category.name.asc())
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("", response_model=CategoryResponse)
async def create_category(cat_in: CategoryCreate, db: AsyncSession = Depends(get_db)) -> Any:
    existing = await db.execute(select(Category).where(Category.name == cat_in.name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Category already exists.")

    cat = Category(name=cat_in.name, description=cat_in.description)
    db.add(cat)
    await db.commit()
    await db.refresh(cat)
    return cat


@router.post("/subcategories", response_model=SubcategoryResponse)
async def create_subcategory(sub_in: SubcategoryCreate, db: AsyncSession = Depends(get_db)) -> Any:
    category = await db.get(Category, sub_in.category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Parent category not found.")

    sub = Subcategory(
        category_id=sub_in.category_id,
        name=sub_in.name,
        description=sub_in.description,
    )
    db.add(sub)
    await db.commit()
    await db.refresh(sub)
    return sub


@router.delete("/{category_id}", response_model=MessageResponse)
async def delete_category(category_id: int, db: AsyncSession = Depends(get_db)) -> Any:
    cat = await db.get(Category, category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found.")
    await db.delete(cat)
    await db.commit()
    return MessageResponse(message="Category and its subcategories deleted.")
