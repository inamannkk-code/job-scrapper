import datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.ai_client import DEFAULT_WORKSPACE_ID
from app.core.database import get_db
from app.models.smart_rule import SmartRule

router = APIRouter()


class SmartRuleResponse(BaseModel):
    id: str
    workspace_id: str
    name: str
    is_active: bool
    priority: int
    condition_group: Dict[str, Any]
    actions: Dict[str, Any]
    created_at: datetime.datetime
    updated_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)


class SmartRuleCreate(BaseModel):
    workspace_id: Optional[str] = DEFAULT_WORKSPACE_ID
    name: str
    is_active: bool = True
    priority: int = 1
    condition_group: Dict[str, Any]
    actions: Dict[str, Any]


class SmartRuleUpdate(BaseModel):
    name: Optional[str] = None
    is_active: Optional[bool] = None
    priority: Optional[int] = None
    condition_group: Optional[Dict[str, Any]] = None
    actions: Optional[Dict[str, Any]] = None


@router.get("", response_model=List[SmartRuleResponse])
async def list_smart_rules(
    workspace_id: Optional[str] = DEFAULT_WORKSPACE_ID,
    db: AsyncSession = Depends(get_db)
):
    target_ws = workspace_id or DEFAULT_WORKSPACE_ID
    result = await db.execute(
        select(SmartRule)
        .where(SmartRule.workspace_id == target_ws)
        .order_by(SmartRule.priority.asc())
    )
    return list(result.scalars().all())


@router.post("", response_model=SmartRuleResponse)
async def create_smart_rule(
    payload: SmartRuleCreate,
    db: AsyncSession = Depends(get_db)
):
    rule = SmartRule(
        workspace_id=payload.workspace_id or DEFAULT_WORKSPACE_ID,
        name=payload.name.strip(),
        is_active=payload.is_active,
        priority=payload.priority,
        condition_group=payload.condition_group,
        actions=payload.actions,
    )
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return rule


@router.put("/{id}", response_model=SmartRuleResponse)
async def update_smart_rule(
    id: str,
    payload: SmartRuleUpdate,
    db: AsyncSession = Depends(get_db)
):
    rule = await db.get(SmartRule, id)
    if not rule:
        raise HTTPException(status_code=404, detail="Smart rule not found")

    if payload.name is not None:
        rule.name = payload.name.strip()
    if payload.is_active is not None:
        rule.is_active = payload.is_active
    if payload.priority is not None:
        rule.priority = payload.priority
    if payload.condition_group is not None:
        rule.condition_group = payload.condition_group
    if payload.actions is not None:
        rule.actions = payload.actions

    await db.commit()
    await db.refresh(rule)
    return rule


@router.delete("/{id}")
async def delete_smart_rule(
    id: str,
    db: AsyncSession = Depends(get_db)
):
    rule = await db.get(SmartRule, id)
    if not rule:
        raise HTTPException(status_code=404, detail="Smart rule not found")
    await db.delete(rule)
    await db.commit()
    return {"message": "Smart rule deleted successfully"}
