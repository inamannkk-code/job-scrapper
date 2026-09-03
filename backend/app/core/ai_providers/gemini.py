import time
from typing import Optional, Tuple
import httpx
from app.core.ai_providers.base import BaseAIProvider


class GeminiProvider(BaseAIProvider):
    """
    Google Gemini REST Client supporting Gemini 1.5 Flash, Gemini 1.5 Pro, and custom endpoints.
    """

    DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
    DEFAULT_MODEL = "gemini-1.5-flash"

    @property
    def provider_name(self) -> str:
        return "gemini"

    def _get_base_url(self) -> str:
        return (self.base_url or self.DEFAULT_BASE_URL).rstrip("/")

    def _get_model(self) -> str:
        model = self.model or self.DEFAULT_MODEL
        if not model.startswith("models/"):
            return f"models/{model}"
        return model

    async def test_connection(self) -> Tuple[bool, str, float]:
        if not self.api_key:
            return False, "API key is required for Google Gemini", 0.0

        start_time = time.perf_counter()
        url = f"{self._get_base_url()}/models?key={self.api_key}"

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url)
                latency_ms = round((time.perf_counter() - start_time) * 1000, 1)

                if resp.status_code == 200:
                    return True, f"Connected to Google Gemini in {latency_ms}ms", latency_ms
                elif resp.status_code in (400, 403):
                    return False, f"Invalid Gemini API Key or Permissions ({resp.status_code})", latency_ms
                else:
                    return False, f"Gemini returned status {resp.status_code}", latency_ms
        except Exception as e:
            latency_ms = round((time.perf_counter() - start_time) * 1000, 1)
            return False, f"Connection to Gemini failed: {str(e)}", latency_ms

    async def generate_completion(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        json_mode: bool = True,
        temperature: float = 0.2,
        max_tokens: int = 1500,
    ) -> str:
        if not self.api_key:
            raise ValueError("Gemini API key is not configured.")

        url = f"{self._get_base_url()}/{self._get_model()}:generateContent?key={self.api_key}"

        contents = []
        if system_prompt:
            contents.append({"role": "user", "parts": [{"text": f"SYSTEM INSTRUCTIONS:\n{system_prompt}\n\nUSER PROMPT:\n{prompt}"}]})
        else:
            contents.append({"role": "user", "parts": [{"text": prompt}]})

        generation_config = {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        }
        if json_mode:
            generation_config["responseMimeType"] = "application/json"

        payload = {
            "contents": contents,
            "generationConfig": generation_config,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code != 200:
                raise RuntimeError(f"Gemini Error ({resp.status_code}): {resp.text}")

            data = resp.json()
            candidates = data.get("candidates", [])
            if not candidates:
                raise RuntimeError("Gemini returned empty candidates.")
            parts = candidates[0].get("content", {}).get("parts", [])
            if not parts:
                raise RuntimeError("Gemini returned no content parts.")
            return parts[0].get("text", "")
