from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.core.config import settings
from app.services.ai_enricher import AIEnrichmentService

router = APIRouter()


class AISettingsResponse(BaseModel):
    is_available: bool
    active_provider: str
    gemini_configured: bool
    gemini_model: str
    openai_configured: bool
    openai_model: str


class AISettingsUpdateRequest(BaseModel):
    provider: Optional[str] = None  # "gemini" or "openai"
    gemini_api_key: Optional[str] = None
    gemini_model: Optional[str] = None
    openai_api_key: Optional[str] = None
    openai_model: Optional[str] = None


@router.get("/ai", response_model=AISettingsResponse)
def get_ai_settings():
    return AISettingsResponse(
        is_available=AIEnrichmentService.is_available(),
        active_provider=AIEnrichmentService.get_active_provider(),
        gemini_configured=bool(settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip()),
        gemini_model=settings.GEMINI_MODEL,
        openai_configured=bool(settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.strip()),
        openai_model=settings.OPENAI_MODEL,
    )


@router.post("/ai", response_model=AISettingsResponse)
def update_ai_settings(payload: AISettingsUpdateRequest):
    if payload.provider:
        settings.AI_PROVIDER = payload.provider.lower()
    if payload.gemini_api_key is not None:
        settings.GEMINI_API_KEY = payload.gemini_api_key.strip() or None
    if payload.gemini_model:
        settings.GEMINI_MODEL = payload.gemini_model.strip()
    if payload.openai_api_key is not None:
        settings.OPENAI_API_KEY = payload.openai_api_key.strip() or None
    if payload.openai_model:
        settings.OPENAI_MODEL = payload.openai_model.strip()

    return get_ai_settings()
