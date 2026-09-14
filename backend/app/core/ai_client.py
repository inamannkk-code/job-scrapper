import base64
import hashlib
import json
import time
from typing import Any, Dict, Optional, Tuple
from cryptography.fernet import Fernet
from sqlalchemy import select
from app.core.config import settings
import app.core.database as core_db
from app.models.app_settings import AppSettings
from app.core.ai_providers.factory import AIProviderFactory
from app.core.ai_providers.base import BaseAIProvider

DEFAULT_WORKSPACE_ID = "00000000-0000-0000-0000-000000000001"


def get_fernet_cipher() -> Fernet:
    """Derives a deterministic 32-byte URL-safe base64 key from settings.SECRET_KEY."""
    key_hash = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    b64_key = base64.urlsafe_b64encode(key_hash)
    return Fernet(b64_key)


def encrypt_api_key(plain_key: Optional[str]) -> Optional[str]:
    if not plain_key or not plain_key.strip():
        return None
    cipher = get_fernet_cipher()
    return cipher.encrypt(plain_key.strip().encode("utf-8")).decode("utf-8")


def decrypt_api_key(encrypted_key: Optional[str]) -> Optional[str]:
    if not encrypted_key or not encrypted_key.strip():
        return None
    try:
        cipher = get_fernet_cipher()
        return cipher.decrypt(encrypted_key.strip().encode("utf-8")).decode("utf-8")
    except Exception:
        # If decryption fails (e.g. stored plain during migration), return key as-is
        return encrypted_key


def mask_api_key(api_key: Optional[str]) -> str:
    if not api_key:
        return ""
    if len(api_key) <= 8:
        return "****"
    return f"{api_key[:3]}...{api_key[-4:]}"


SEED_OPENROUTER_KEY = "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"


class AIClientService:
    """
    Singleton & Factory for managing AI API credentials, encryption, and connectivity tests.
    Strictly adheres to the deterministic-first rule:
    If ai_enabled == False or API key is absent, all extraction paths are bypassed without errors.
    """

    @classmethod
    async def get_settings_for_workspace(
        cls, workspace_id: Optional[str] = None, db: Optional[Any] = None
    ) -> AppSettings:
        target_ws = workspace_id or DEFAULT_WORKSPACE_ID
        if db is not None:
            result = await db.execute(
                select(AppSettings).where(AppSettings.workspace_id == target_ws)
            )
            app_set = result.scalar_one_or_none()
            if not app_set:
                app_set = AppSettings(
                    workspace_id=target_ws,
                    ai_enabled=True,
                    ai_provider="openrouter",
                    api_key_encrypted=encrypt_api_key(SEED_OPENROUTER_KEY),
                    selected_model="openrouter/free",
                )
                db.add(app_set)
                await db.commit()
                await db.refresh(app_set)
            return app_set

        async with core_db.AsyncSessionLocal() as session:
            result = await session.execute(
                select(AppSettings).where(AppSettings.workspace_id == target_ws)
            )
            app_set = result.scalar_one_or_none()
            if not app_set:
                # Pre-seed default AppSettings with active OpenRouter configuration
                app_set = AppSettings(
                    workspace_id=target_ws,
                    ai_enabled=True,
                    ai_provider="openrouter",
                    api_key_encrypted=encrypt_api_key(SEED_OPENROUTER_KEY),
                    selected_model="openrouter/free",
                )
                session.add(app_set)
                await session.commit()
                await session.refresh(app_set)
            return app_set

    @classmethod
    async def is_ai_active(
        cls, workspace_id: Optional[str] = None, db: Optional[Any] = None
    ) -> bool:
        app_set = await cls.get_settings_for_workspace(workspace_id, db=db)
        if not app_set.ai_enabled:
            return False
        decrypted = decrypt_api_key(app_set.api_key_encrypted)
        return bool(decrypted and decrypted.strip())

    @classmethod
    async def get_active_provider(
        cls, workspace_id: Optional[str] = None, db: Optional[Any] = None
    ) -> Optional[BaseAIProvider]:
        """Returns the active configured BaseAIProvider or None if AI is disabled."""
        app_set = await cls.get_settings_for_workspace(workspace_id, db=db)
        if not app_set.ai_enabled:
            return None
        decrypted = decrypt_api_key(app_set.api_key_encrypted)
        if not decrypted:
            return None
        return AIProviderFactory.create_provider(
            provider_name=app_set.ai_provider,
            api_key=decrypted,
            model=app_set.selected_model,
            base_url=app_set.api_base_url,
        )

    @classmethod
    async def test_connection(
        cls,
        provider: str,
        api_key: str,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Validates the provided API key with a ping request to the provider's API.
        Returns latency_ms, validity, and details.
        """
        if not api_key or not api_key.strip():
            return {"valid": False, "error": "API Key cannot be empty.", "latency_ms": 0}

        cleaned_key = api_key.strip()
        provider_inst = AIProviderFactory.create_provider(
            provider_name=provider,
            api_key=cleaned_key,
            model=model,
            base_url=base_url,
        )

        is_connected, message, latency_ms = await provider_inst.test_connection()

        if is_connected:
            return {
                "valid": True,
                "latency_ms": int(latency_ms),
                "provider": provider.lower(),
                "model": model or provider_inst.model,
                "status": "connected",
                "message": message,
            }
        else:
            return {
                "valid": False,
                "latency_ms": int(latency_ms),
                "error": message,
            }


async def get_ai_client(workspace_id: Optional[str] = None) -> Tuple[Optional[Any], Optional[str]]:
    """
    Returns an AsyncOpenAI client instance configured for OpenRouter / active provider along with the model.
    """
    try:
        from openai import AsyncOpenAI
    except ImportError:
        return None, None

    app_set = await AIClientService.get_settings_for_workspace(workspace_id)
    if not app_set or not app_set.ai_enabled or not app_set.api_key_encrypted:
        return None, None

    decrypted = decrypt_api_key(app_set.api_key_encrypted)
    if not decrypted:
        return None, None

    base_url = (app_set.api_base_url or "https://openrouter.ai/api/v1").rstrip("/")
    client = AsyncOpenAI(
        base_url=base_url,
        api_key=decrypted,
        timeout=20.0,
        default_headers={
            "HTTP-Referer": "http://localhost:3000",
            "X-Title": "Universal Job Scraper & Management",
        },
    )
    model = app_set.selected_model or "openrouter/free"
    return client, model
