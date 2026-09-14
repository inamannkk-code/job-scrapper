import os
import time
import logging
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
import httpx
from app.core.ai_client import SEED_OPENROUTER_KEY

logger = logging.getLogger(__name__)

MAX_AI_RETRIES = 2


@dataclass
class KeyState:
    api_key: str
    requests_count: int = 0
    errors_count: int = 0
    rate_limited_until: float = 0.0
    last_used: float = 0.0


class OpenRouterKeyManager:
    """
    Manages multiple OpenRouter API keys with automatic failover,
    cooldown tracking, usage metrics, and a hard limit on AI retries.
    """
    _instance: Optional["OpenRouterKeyManager"] = None

    def __init__(self):
        self.keys: List[KeyState] = []
        self._load_keys()

    @classmethod
    def get_instance(cls) -> "OpenRouterKeyManager":
        if cls._instance is None:
            cls._instance = OpenRouterKeyManager()
        return cls._instance

    def _load_keys(self):
        found_keys: List[str] = []
        # Check numbered env vars first
        for idx in range(1, 10):
            k = os.getenv(f"OPENROUTER_API_KEY_{idx}")
            if k and k.strip():
                found_keys.append(k.strip())

        # Check standard env var
        default_k = os.getenv("OPENROUTER_API_KEY")
        if default_k and default_k.strip() and default_k.strip() not in found_keys:
            found_keys.append(default_k.strip())

        # Fallback to seed key
        if not found_keys:
            found_keys.append(SEED_OPENROUTER_KEY)

        self.keys = [KeyState(api_key=k) for k in found_keys]
        logger.info(f"OpenRouterKeyManager initialized with {len(self.keys)} keys.")

    def get_available_key(self) -> Optional[KeyState]:
        now = time.time()
        for ks in self.keys:
            if ks.rate_limited_until <= now:
                return ks
        # If all rate limited, return the one with earliest cooldown expiry
        if self.keys:
            return min(self.keys, key=lambda k: k.rate_limited_until)
        return None

    def record_success(self, key_state: KeyState):
        key_state.requests_count += 1
        key_state.last_used = time.time()

    def record_failure(self, key_state: KeyState, is_rate_limit: bool = False):
        key_state.errors_count += 1
        key_state.last_used = time.time()
        if is_rate_limit:
            # 60 second cooldown for 429 rate limits
            key_state.rate_limited_until = time.time() + 60.0
            logger.warning(f"OpenRouter key ...{key_state.api_key[-6:]} rate limited; cooling down for 60s.")


async def generate_openrouter_completion(
    prompt: str,
    system_prompt: Optional[str] = None,
    json_mode: bool = True,
    model: str = "openrouter/free",
    temperature: float = 0.2,
    max_tokens: int = 1500,
) -> Optional[str]:
    """
    Executes an AI completion through OpenRouter with multi-key failover and 2-retry hard limit.
    Never raises an uncaught exception—returns None on complete failure.
    """
    manager = OpenRouterKeyManager.get_instance()
    
    for attempt in range(MAX_AI_RETRIES):
        key_state = manager.get_available_key()
        if not key_state:
            logger.warning("No OpenRouter API keys available.")
            return None

        headers = {
            "Authorization": f"Bearer {key_state.api_key}",
            "HTTP-Referer": "https://universaljobscraper.local",
            "X-Title": "Universal Job Scraper Platform",
            "Content-Type": "application/json",
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers=headers,
                    json=payload,
                )
                if resp.status_code == 200:
                    manager.record_success(key_state)
                    data = resp.json()
                    choices = data.get("choices", [])
                    if choices:
                        return choices[0].get("message", {}).get("content", "")
                    return None
                elif resp.status_code == 429:
                    manager.record_failure(key_state, is_rate_limit=True)
                    continue
                else:
                    manager.record_failure(key_state, is_rate_limit=False)
                    logger.warning(f"OpenRouter attempt {attempt + 1} failed ({resp.status_code}): {resp.text[:120]}")
        except Exception as e:
            manager.record_failure(key_state, is_rate_limit=False)
            logger.warning(f"OpenRouter network exception on attempt {attempt + 1}: {e}")

    logger.error(f"OpenRouter failed after {MAX_AI_RETRIES} attempts.")
    return None
