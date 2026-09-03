import pytest
from app.core.ai_providers import (
    AIProviderFactory,
    OpenRouterProvider,
    OpenAIProvider,
    GeminiProvider,
)
from app.core.ai_client import AIClientService


def test_ai_provider_factory_instantiation():
    openrouter = AIProviderFactory.create_provider("openrouter", api_key="sk-or-test123")
    assert isinstance(openrouter, OpenRouterProvider)
    assert openrouter.provider_name == "openrouter"

    openai = AIProviderFactory.create_provider("openai", api_key="sk-openai-test123")
    assert isinstance(openai, OpenAIProvider)
    assert openai.provider_name == "openai"

    gemini = AIProviderFactory.create_provider("gemini", api_key="AIzaSyTest123")
    assert isinstance(gemini, GeminiProvider)
    assert gemini.provider_name == "gemini"


@pytest.mark.asyncio
async def test_ai_provider_empty_key_test_connection():
    openrouter = AIProviderFactory.create_provider("openrouter", api_key="")
    connected, msg, lat = await openrouter.test_connection()
    assert not connected
    assert "API key is required" in msg

    openai = AIProviderFactory.create_provider("openai", api_key="")
    connected, msg, lat = await openai.test_connection()
    assert not connected
    assert "API key is required" in msg

    gemini = AIProviderFactory.create_provider("gemini", api_key="")
    connected, msg, lat = await gemini.test_connection()
    assert not connected
    assert "API key is required" in msg


@pytest.mark.asyncio
async def test_ai_client_service_test_connection():
    res = await AIClientService.test_connection("openrouter", api_key="")
    assert not res["valid"]
    assert "cannot be empty" in res["error"]
