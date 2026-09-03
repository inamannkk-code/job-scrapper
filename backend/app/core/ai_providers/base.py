from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Tuple


class BaseAIProvider(ABC):
    """
    Abstract interface for AI Providers (OpenRouter, OpenAI, Gemini).
    Encapsulates completion generation and live connectivity testing.
    """

    def __init__(self, api_key: str, model: Optional[str] = None, base_url: Optional[str] = None):
        self.api_key = api_key.strip() if api_key else ""
        self.model = model
        self.base_url = base_url

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Returns the canonical name of the provider."""
        pass

    @abstractmethod
    async def test_connection(self) -> Tuple[bool, str, float]:
        """
        Pings the AI API with a lightweight health query.
        Returns (is_connected, message, latency_ms).
        """
        pass

    @abstractmethod
    async def generate_completion(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        json_mode: bool = True,
        temperature: float = 0.2,
        max_tokens: int = 1500,
    ) -> str:
        """Generates a text/JSON completion string from the model."""
        pass
