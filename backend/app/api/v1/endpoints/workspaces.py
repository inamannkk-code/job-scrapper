from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.workspace import Workspace

router = APIRouter()


class WorkspaceResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class WorkspaceCreate(BaseModel):
    name: str
    description: Optional[str] = None


@router.get("", response_model=List[WorkspaceResponse])
async def list_workspaces(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Workspace).order_by(Workspace.name.asc()))
    return list(result.scalars().all())


@router.post("", response_model=WorkspaceResponse)
async def create_workspace(payload: WorkspaceCreate, db: AsyncSession = Depends(get_db)):
    ws = Workspace(name=payload.name.strip(), description=payload.description)
    db.add(ws)
    await db.commit()
    await db.refresh(ws)
    return ws


@router.get("/{id}", response_model=WorkspaceResponse)
async def get_workspace(id: str, db: AsyncSession = Depends(get_db)):
    ws = await db.get(Workspace, id)
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return ws
