import pytest
from app.core.ai_client import AIClientService, decrypt_api_key, encrypt_api_key, mask_api_key
from app.models.app_settings import AppSettings
from app.models.workspace import Workspace


@pytest.mark.asyncio
async def test_workspace_model_creation(db_session):
    ws = Workspace(name="Canadian Accounting Portals", description="Portals for CA/CPA jobs")
    db_session.add(ws)
    await db_session.commit()
    await db_session.refresh(ws)

    assert ws.id is not None
    assert ws.name == "Canadian Accounting Portals"


@pytest.mark.asyncio
async def test_api_key_encryption_and_masking():
    raw_key = "AIzaSyTestApiKey1234567890"
    encrypted = encrypt_api_key(raw_key)
    assert encrypted != raw_key
    assert len(encrypted) > 20

    decrypted = decrypt_api_key(encrypted)
    assert decrypted == raw_key

    masked = mask_api_key(raw_key)
    assert masked.startswith("AIz...")
    assert masked.endswith("7890")


@pytest.mark.asyncio
async def test_ai_client_master_toggle(db_session):
    # Test connection validation ping
    ping_res = await AIClientService.test_connection(
        provider="gemini",
        api_key="invalid_test_key_ping",
        model="gemini-1.5-flash",
    )
    # Should cleanly return valid=False with error message without raising an unhandled exception
    assert ping_res["valid"] is False
    assert "error" in ping_res
