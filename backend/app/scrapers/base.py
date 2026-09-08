import abc
import asyncio
import random
from typing import Any, Dict, List, Optional
import httpx
from pydantic import BaseModel, Field


class ExtractedJob(BaseModel):
    title: str
    company: str
    location: Optional[str] = None
    country: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    remote_type: Optional[str] = "UNKNOWN"
    employment_type: Optional[str] = None
    experience_level: Optional[str] = "UNKNOWN"
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_currency: Optional[str] = "USD"
    salary_raw: Optional[str] = None
    description_markdown: Optional[str] = None
    apply_url: str
    external_job_id: Optional[str] = None
    confidence_score: float = 1.0
    extracted_metadata: Dict[str, Any] = Field(default_factory=dict)


PLAYWRIGHT_LAUNCH_ARGS = [
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-dev-shm-usage",
    "--disable-blink-features=AutomationControlled",
    "--disable-gpu",
]

DEFAULT_VIEWPORT = {"width": 1920, "height": 1080}
DEFAULT_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"

USER_AGENTS = [
    DEFAULT_USER_AGENT,
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:129.0) Gecko/20100101 Firefox/129.0",
]


def get_stealth_headers() -> Dict[str, str]:
    ua = random.choice(USER_AGENTS)
    return {
        "User-Agent": ua,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,application/json,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Sec-Ch-Ua": '"Chromium";v="128", "Not;A=Brand";v="24", "Google Chrome";v="128"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Windows"',
    }


class BaseScraper(abc.ABC):
    def __init__(self, rate_limit_delay: float = 2.0):
        self.rate_limit_delay = rate_limit_delay

    async def get_http_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            headers=get_stealth_headers(),
            follow_redirects=True,
            timeout=30.0,
            http2=True,
        )

    async def polite_delay(self):
        """Applies jittered delay (e.g. 2s - 5s) to ensure respectful scraping."""
        jitter = random.uniform(self.rate_limit_delay, self.rate_limit_delay + 2.5)
        await asyncio.sleep(jitter)

    @abc.abstractmethod
    async def scrape(self, url: str, job_limit: Optional[int] = None) -> List[ExtractedJob]:
        """Scrapes jobs from the target URL."""
        pass

    @abc.abstractmethod
    async def test_connection(self, url: str) -> bool:
        """Tests if the scraper can successfully access and parse the target."""
        pass
