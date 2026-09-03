import time
from typing import Optional, Tuple
import httpx
from app.core.ai_providers.base import BaseAIProvider


class OpenAIProvider(BaseAIProvider):
    """
    Direct OpenAI API Client supporting GPT-4o, GPT-4o-mini, and custom endpoints.
    """

    DEFAULT_BASE_URL = "https://api.openai.com/v1"
    DEFAULT_MODEL = "gpt-4o-mini"

    @property
    def provider_name(self) -> str:
        return "openai"

    def _get_base_url(self) -> str:
        return (self.base_url or self.DEFAULT_BASE_URL).rstrip("/")

    def _get_model(self) -> str:
        return self.model or self.DEFAULT_MODEL

    async def test_connection(self) -> Tuple[bool, str, float]:
        if not self.api_key:
            return False, "API key is required for OpenAI", 0.0

        start_time = time.perf_counter()
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(f"{self._get_base_url()}/models", headers=headers)
                latency_ms = round((time.perf_counter() - start_time) * 1000, 1)

                if resp.status_code == 200:
                    return True, f"Connected to OpenAI in {latency_ms}ms", latency_ms
                elif resp.status_code == 401:
                    return False, "Invalid OpenAI API Key (401 Unauthorized)", latency_ms
                else:
                    return False, f"OpenAI returned status {resp.status_code}", latency_ms
        except Exception as e:
            latency_ms = round((time.perf_counter() - start_time) * 1000, 1)
            return False, f"Connection to OpenAI failed: {str(e)}", latency_ms

    async def generate_completion(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        json_mode: bool = True,
        temperature: float = 0.2,
        max_tokens: int = 1500,
    ) -> str:
        if not self.api_key:
            raise ValueError("OpenAI API key is not configured.")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self._get_model(),
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{self._get_base_url()}/chat/completions",
                headers=headers,
                json=payload,
            )
            if resp.status_code != 200:
                raise RuntimeError(f"OpenAI Error ({resp.status_code}): {resp.text}")

            data = resp.json()
            choices = data.get("choices", [])
            if not choices:
                raise RuntimeError("OpenAI returned empty choices.")
            return choices[0].get("message", {}).get("content", "")
