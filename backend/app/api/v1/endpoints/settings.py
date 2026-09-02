from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.ai_client import (
    AIClientService,
    DEFAULT_WORKSPACE_ID,
    decrypt_api_key,
    encrypt_api_key,
    mask_api_key,
)
from app.core.database import get_db
from app.models.app_settings import AppSettings

router = APIRouter()


class SystemSettingsResponse(BaseModel):
    workspace_id: str
    ai_enabled: bool
    ai_provider: str
    api_key_masked: str
    api_base_url: Optional[str] = None
    selected_model: str
    monthly_spend_limit_usd: float
    current_month_spend_usd: float
    is_connected: bool


class SystemSettingsUpdateRequest(BaseModel):
    workspace_id: Optional[str] = DEFAULT_WORKSPACE_ID
    ai_enabled: Optional[bool] = None
    ai_provider: Optional[str] = None
    api_key: Optional[str] = None
    api_base_url: Optional[str] = None
    selected_model: Optional[str] = None
    monthly_spend_limit_usd: Optional[float] = None


class TestConnectionRequest(BaseModel):
    provider: str
    api_key: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None
    workspace_id: Optional[str] = DEFAULT_WORKSPACE_ID


@router.get("", response_model=SystemSettingsResponse)
@router.get("/ai", response_model=SystemSettingsResponse)
async def get_settings(
    workspace_id: Optional[str] = DEFAULT_WORKSPACE_ID,
    db: AsyncSession = Depends(get_db)
) -> Any:
    target_ws = workspace_id or DEFAULT_WORKSPACE_ID
    result = await db.execute(select(AppSettings).where(AppSettings.workspace_id == target_ws))
    app_set = result.scalar_one_or_none()

    if not app_set:
        app_set = await AIClientService.get_settings_for_workspace(target_ws)

    decrypted_key = decrypt_api_key(app_set.api_key_encrypted)
    is_connected = bool(app_set.ai_enabled and decrypted_key and decrypted_key.strip())

    return SystemSettingsResponse(
        workspace_id=app_set.workspace_id or DEFAULT_WORKSPACE_ID,
        ai_enabled=app_set.ai_enabled,
        ai_provider=app_set.ai_provider,
        api_key_masked=mask_api_key(decrypted_key),
        api_base_url=app_set.api_base_url,
        selected_model=app_set.selected_model,
        monthly_spend_limit_usd=app_set.monthly_spend_limit_usd,
        current_month_spend_usd=app_set.current_month_spend_usd,
        is_connected=is_connected,
    )


@router.put("", response_model=SystemSettingsResponse)
@router.post("", response_model=SystemSettingsResponse)
@router.post("/ai", response_model=SystemSettingsResponse)
async def update_settings(
    payload: SystemSettingsUpdateRequest,
    db: AsyncSession = Depends(get_db)
) -> Any:
    target_ws = payload.workspace_id or DEFAULT_WORKSPACE_ID
    result = await db.execute(select(AppSettings).where(AppSettings.workspace_id == target_ws))
    app_set = result.scalar_one_or_none()

    if not app_set:
        app_set = AppSettings(workspace_id=target_ws)
        db.add(app_set)

    if payload.ai_enabled is not None:
        app_set.ai_enabled = payload.ai_enabled

    if payload.ai_provider:
        app_set.ai_provider = payload.ai_provider.lower().strip()

    if payload.api_key is not None:
        cleaned = payload.api_key.strip()
        if cleaned:
            app_set.api_key_encrypted = encrypt_api_key(cleaned)
        elif payload.api_key == "":
            app_set.api_key_encrypted = None

    if payload.api_base_url is not None:
        app_set.api_base_url = payload.api_base_url.strip() or None

    if payload.selected_model:
        app_set.selected_model = payload.selected_model.strip()

    if payload.monthly_spend_limit_usd is not None:
        app_set.monthly_spend_limit_usd = payload.monthly_spend_limit_usd

    await db.commit()
    await db.refresh(app_set)

    decrypted_key = decrypt_api_key(app_set.api_key_encrypted)
    is_connected = bool(app_set.ai_enabled and decrypted_key and decrypted_key.strip())

    return SystemSettingsResponse(
        workspace_id=app_set.workspace_id or DEFAULT_WORKSPACE_ID,
        ai_enabled=app_set.ai_enabled,
        ai_provider=app_set.ai_provider,
        api_key_masked=mask_api_key(decrypted_key),
        api_base_url=app_set.api_base_url,
        selected_model=app_set.selected_model,
        monthly_spend_limit_usd=app_set.monthly_spend_limit_usd,
        current_month_spend_usd=app_set.current_month_spend_usd,
        is_connected=is_connected,
    )


@router.post("/test-connection")
@router.post("/test-api")
async def test_api_connection(
    payload: TestConnectionRequest,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    api_key_to_test = payload.api_key

    # If no key passed in body, try to use currently saved key
    if not api_key_to_test:
        target_ws = payload.workspace_id or DEFAULT_WORKSPACE_ID
        result = await db.execute(select(AppSettings).where(AppSettings.workspace_id == target_ws))
        app_set = result.scalar_one_or_none()
        if app_set and app_set.api_key_encrypted:
            api_key_to_test = decrypt_api_key(app_set.api_key_encrypted)

    if not api_key_to_test:
        return {"valid": False, "error": "No API Key provided or found in settings.", "latency_ms": 0}

    return await AIClientService.test_connection(
        provider=payload.provider,
        api_key=api_key_to_test,
        model=payload.model,
        base_url=payload.base_url,
    )
