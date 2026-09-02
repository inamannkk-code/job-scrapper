import base64
import hashlib
import json
import time
from typing import Any, Dict, Optional, Tuple
from cryptography.fernet import Fernet
import httpx
from sqlalchemy import select
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.app_settings import AppSettings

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


class AIClientService:
    """
    Singleton & Factory for managing AI API credentials, encryption, and connectivity tests.
    Strictly adheres to the deterministic-first rule:
    If ai_enabled == False or API key is absent, all extraction paths are bypassed without errors.
    """

    @classmethod
    async def get_settings_for_workspace(
        cls, workspace_id: Optional[str] = None
    ) -> AppSettings:
        target_ws = workspace_id or DEFAULT_WORKSPACE_ID
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(AppSettings).where(AppSettings.workspace_id == target_ws)
            )
            app_set = result.scalar_one_or_none()
            if not app_set:
                # Fallback to global defaults or environment
                app_set = AppSettings(
                    workspace_id=target_ws,
                    ai_enabled=False,
                    ai_provider=settings.AI_PROVIDER,
                    api_key_encrypted=encrypt_api_key(
                        settings.GEMINI_API_KEY
                        if settings.AI_PROVIDER == "gemini"
                        else settings.OPENAI_API_KEY
                    ),
                    selected_model=settings.GEMINI_MODEL
                    if settings.AI_PROVIDER == "gemini"
                    else settings.OPENAI_MODEL,
                    monthly_spend_limit_usd=25.0,
                    current_month_spend_usd=0.0,
                )
                db.add(app_set)
                await db.commit()
                await db.refresh(app_set)
            return app_set

    @classmethod
    async def is_ai_active(cls, workspace_id: Optional[str] = None) -> bool:
        app_set = await cls.get_settings_for_workspace(workspace_id)
        if not app_set.ai_enabled:
            return False
        decrypted = decrypt_api_key(app_set.api_key_encrypted)
        return bool(decrypted and decrypted.strip())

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
        provider = provider.lower()
        start = time.time()

        try:
            if provider == "gemini":
                chosen_model = model or "gemini-1.5-flash"
                endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{chosen_model}?key={cleaned_key}"
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(endpoint)
                    latency = int((time.time() - start) * 1000)
                    if resp.status_code == 200:
                        return {
                            "valid": True,
                            "latency_ms": latency,
                            "provider": "gemini",
                            "model": chosen_model,
                            "status": "connected",
                        }
                    else:
                        error_detail = resp.json().get("error", {}).get("message", resp.text)
                        return {
                            "valid": False,
                            "latency_ms": latency,
                            "error": f"Gemini Error ({resp.status_code}): {error_detail}",
                        }

            elif provider in ["openai", "openrouter", "custom"]:
                chosen_model = model or ("gpt-4o-mini" if provider == "openai" else "google/gemini-flash-1.5")
                url = base_url.rstrip("/") if base_url else (
                    "https://openrouter.ai/api/v1" if provider == "openrouter" else "https://api.openai.com/v1"
                )
                endpoint = f"{url}/models"
                headers = {"Authorization": f"Bearer {cleaned_key}"}

                async with httpx.AsyncClient(headers=headers, timeout=10.0) as client:
                    resp = await client.get(endpoint)
                    latency = int((time.time() - start) * 1000)
                    if resp.status_code == 200:
                        return {
                            "valid": True,
                            "latency_ms": latency,
                            "provider": provider,
                            "model": chosen_model,
                            "status": "connected",
                        }
                    else:
                        error_detail = resp.text
                        try:
                            error_detail = resp.json().get("error", {}).get("message", resp.text)
                        except Exception:
                            pass
                        return {
                            "valid": False,
                            "latency_ms": latency,
                            "error": f"{provider.capitalize()} Error ({resp.status_code}): {error_detail}",
                        }
            else:
                return {"valid": False, "error": f"Unsupported provider: {provider}", "latency_ms": 0}

        except Exception as e:
            latency = int((time.time() - start) * 1000)
            return {"valid": False, "error": str(e), "latency_ms": latency}
