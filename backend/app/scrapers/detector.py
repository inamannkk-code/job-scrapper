import re
from typing import Tuple, List, Optional
from urllib.parse import urlparse
import httpx
from bs4 import BeautifulSoup
from app.models.source import ATSType, ScraperType
from app.scrapers.base import BaseScraper, ExtractedJob, get_stealth_headers
from app.scrapers.ats.greenhouse import GreenhouseScraper
from app.scrapers.ats.lever import LeverScraper
from app.scrapers.ats.ashby import AshbyScraper
from app.scrapers.ats.workday import WorkdayScraper
from app.scrapers.generic.heuristic import GenericHeuristicScraper


# Regex for matching individual job permalinks (singular /job/, /jobs/, /career/, /position/, etc.)
GENERIC_JOB_LINK_PATTERN = re.compile(
    r"/(?:job|jobs|career|careers|position|positions|opening|openings|vacancy|vacancies)/[a-zA-Z0-9\-_]+/?$",
    re.IGNORECASE
)

# Regex for detecting WordPress / CMS Job Portals
WP_JOB_SIGNATURES = re.compile(
    r'job[-_]listing|job[-_]card|job[-_]item|wp[-_]job[-_]manager|job_manager|job_post|career[-_]item',
    re.IGNORECASE
)


class SourceDetector:
    """
    Analyzes URLs and page DOM to detect ATS signatures, WordPress / CMS Job Portals,
    Schema.org configurations, and returns the appropriate scraper instance along with confidence metrics.
    """

    @classmethod
    def detect_ats_from_url(cls, url: str) -> ATSType:
        url_lower = url.lower()
        if "greenhouse.io" in url_lower or "boards.greenhouse" in url_lower or "job-boards.greenhouse" in url_lower:
            return ATSType.GREENHOUSE
        elif "lever.co" in url_lower or "jobs.lever" in url_lower:
            return ATSType.LEVER
        elif "ashbyhq.com" in url_lower or "jobs.ashby" in url_lower:
            return ATSType.ASHBY
        elif "myworkdayjobs.com" in url_lower:
            return ATSType.WORKDAY
        return ATSType.UNKNOWN

    @classmethod
    def get_scraper_for_type(cls, ats_type: ATSType, rate_limit_delay: float = 2.0) -> BaseScraper:
        if ats_type == ATSType.GREENHOUSE:
            return GreenhouseScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.LEVER:
            return LeverScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.ASHBY:
            return AshbyScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.WORKDAY:
            return WorkdayScraper(rate_limit_delay=rate_limit_delay)
        else:
            return GenericHeuristicScraper(rate_limit_delay=rate_limit_delay)

    @classmethod
    async def analyze_url(cls, url: str, is_ai_enabled: bool = False) -> Tuple[ScraperType, ATSType, str, List[ExtractedJob], float, Optional[str]]:
        """
        Performs deep inspection of target URL, detects ATS signatures, WordPress job boards or JSON-LD,
        runs sample extraction, and calculates confidence score.
        """
        ats_type = cls.detect_ats_from_url(url)
        detected_strategy = "URL Domain Signature"
        page_title = None

        if ats_type == ATSType.UNKNOWN:
            # Inspect HTML body for embedded ATS iframes, scripts, WordPress themes, or JSON-LD
            try:
                async with httpx.AsyncClient(headers=get_stealth_headers(), follow_redirects=True, timeout=15.0) as client:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        html = resp.text
                        soup = BeautifulSoup(html, "html.parser")
                        title_el = soup.find("title")
                        if title_el:
                            page_title = title_el.get_text(strip=True)

                        # Check for embedded Greenhouse iframe or script
                        if re.search(r'greenhouse\.io|grnh\.se', html, re.I):
                            ats_type = ATSType.GREENHOUSE
                            detected_strategy = "Embedded Greenhouse Script / Iframe"
                        # Check for Lever iframe or script
                        elif re.search(r'lever\.co|jobs\.lever', html, re.I):
                            ats_type = ATSType.LEVER
                            detected_strategy = "Embedded Lever Widget"
                        # Check for Ashby script
                        elif re.search(r'ashbyhq\.com', html, re.I):
                            ats_type = ATSType.ASHBY
                            detected_strategy = "Embedded Ashby Script"
                        # Check for JSON-LD JobPosting
                        elif soup.find("script", type="application/ld+json", string=re.compile(r'JobPosting', re.I)):
                            ats_type = ATSType.GENERIC
                            detected_strategy = "Embedded Schema.org (JSON-LD JobPosting)"
                        # Check for WordPress Job Manager / WP custom themes
                        elif soup.find(class_=WP_JOB_SIGNATURES) or soup.find("article", class_=re.compile(r'job', re.I)):
                            ats_type = ATSType.GENERIC
                            detected_strategy = "WordPress / Custom CMS Job Board"
                        else:
                            ats_type = ATSType.GENERIC
                            detected_strategy = "Adaptive DOM / CSS Heuristic"
            except Exception:
                ats_type = ATSType.GENERIC
                detected_strategy = "Generic Fallback (Connection Error)"

        scraper_type = ScraperType.ATS if ats_type in [ATSType.GREENHOUSE, ATSType.LEVER, ATSType.ASHBY, ATSType.WORKDAY] else ScraperType.GENERIC
        scraper = cls.get_scraper_for_type(ats_type)
        
        extracted_jobs: List[ExtractedJob] = []
        try:
            extracted_jobs = await scraper.scrape(url)
        except Exception:
            # Fallback to generic scraper if ATS adapter failed
            if ats_type != ATSType.GENERIC:
                generic_scraper = GenericHeuristicScraper()
                try:
                    extracted_jobs = await generic_scraper.scrape(url)
                    detected_strategy += " (Fallback to DOM Heuristic)"
                except Exception:
                    extracted_jobs = []

        confidence = 0.95 if scraper_type == ScraperType.ATS else (0.90 if "JSON-LD" in detected_strategy or "WordPress" in detected_strategy else 0.80)
        if not extracted_jobs:
            confidence = 0.10

        return scraper_type, ats_type, detected_strategy, extracted_jobs, confidence, page_title
