from typing import Optional
from app.core.ai_providers.base import BaseAIProvider
from app.core.ai_providers.openrouter import OpenRouterProvider
from app.core.ai_providers.openai import OpenAIProvider
from app.core.ai_providers.gemini import GeminiProvider


class AIProviderFactory:
    """
    Factory creating concrete AI provider instances based on provider identifier.
    Supported: 'openrouter', 'openai', 'gemini'.
    """

    @classmethod
    def create_provider(
        cls,
        provider_name: str,
        api_key: str,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> BaseAIProvider:
        name = (provider_name or "openrouter").lower().strip()

        if name in ("openrouter", "open_router"):
            return OpenRouterProvider(api_key=api_key, model=model, base_url=base_url)
        elif name == "openai":
            return OpenAIProvider(api_key=api_key, model=model, base_url=base_url)
        elif name in ("gemini", "google"):
            return GeminiProvider(api_key=api_key, model=model, base_url=base_url)
        else:
            # Default to OpenRouter as universal gateway
            return OpenRouterProvider(api_key=api_key, model=model, base_url=base_url)
