import asyncio
import logging
import re
from typing import Any, Dict, List, Optional
from bs4 import BeautifulSoup
from curl_cffi import requests as cffi_requests

from app.core.telemetry import TelemetryTracker
from app.scrapers.base import BaseScraper, ExtractedJob
from app.scrapers.normalizer import (
    clean_html_to_markdown,
    clean_markdown_description,
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
    normalize_salary,
)

logger = logging.getLogger(__name__)


class AccaGlobalScraper(BaseScraper):
    """
    Dedicated High-Fidelity Scraper for ACCA Careers (jobs.accaglobal.com).
    Directly consumes the official Madgex OpenSearch/Atom-RSS syndication feed
    (https://jobs.accaglobal.com/jobsrss/?page={page}&countrycode=GB), bypassing
    Cloudflare/bot protection on standard HTML browse pages, and harvesting 
    up to thousands of live positions across paginated feeds.
    """

    RSS_ENDPOINT = "https://jobs.accaglobal.com/jobsrss/"

    async def scrape(
        self,
        url: str,
        job_limit: Optional[int] = 100,
        source_id: Optional[int] = None,
        **kwargs: Any,
    ) -> List[ExtractedJob]:
        await self.polite_delay()
        effective_limit = job_limit if job_limit and job_limit > 0 else 100

        extracted_jobs: List[ExtractedJob] = []
        page = 1
        max_pages = (effective_limit // 20) + 5  # 20 jobs per RSS page
        seen_urls = set()

        headers = {
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-GB,en;q=0.9,en-US;q=0.8",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        }

        while len(extracted_jobs) < effective_limit and page <= max_pages:
            # Check if user requested pause / stop
            if source_id and TelemetryTracker.is_stopped(source_id):
                logger.info(f"AccaGlobalScraper: scrape stopped by user for source {source_id}")
                break

            feed_url = f"{self.RSS_ENDPOINT}?page={page}&countrycode=GB"
            try:
                resp = await asyncio.to_thread(
                    cffi_requests.get,
                    feed_url,
                    headers=headers,
                    impersonate="chrome124",
                    timeout=15,
                )

                if resp.status_code != 200:
                    logger.warning(f"AccaGlobalScraper: Page {page} returned status {resp.status_code}")
                    break

                soup = BeautifulSoup(resp.text, "xml")
                items = soup.find_all("item")
                if not items:
                    logger.info(f"AccaGlobalScraper: No items returned on page {page}. Reached end of feed.")
                    break

                for item in items:
                    if len(extracted_jobs) >= effective_limit:
                        break

                    job = self._parse_rss_item(item)
                    if job and job.apply_url not in seen_urls:
                        seen_urls.add(job.apply_url)
                        extracted_jobs.append(job)

                page += 1
                await asyncio.sleep(self.rate_limit_delay)

            except Exception as e:
                logger.error(f"AccaGlobalScraper: error on page {page}: {e}")
                break

        logger.info(f"AccaGlobalScraper: Successfully collected {len(extracted_jobs)} jobs across {page - 1} pages.")
        return extracted_jobs

    def _parse_rss_item(self, item) -> Optional[ExtractedJob]:
        title_raw = item.title.text.strip() if item.title else ""
        link_raw = item.link.text.strip() if item.link else ""
        desc_raw = item.description.text.strip() if item.description else ""

        if not title_raw or not link_raw:
            return None

        # Clean tracking params from apply/detail URL
        apply_url = link_raw.split("?")[0].strip()

        # Extract Company and Title
        company = "ACCA Careers Recruiter"
        title = title_raw
        if ": " in title_raw:
            parts = title_raw.split(": ", 1)
            candidate_comp = parts[0].strip()
            candidate_title = parts[1].strip()
            if len(candidate_comp) >= 2 and len(candidate_title) >= 3:
                company = candidate_comp
                title = candidate_title

        # Parse Description Lines:
        lines = [l.strip() for l in desc_raw.split("\n") if l.strip()]

        salary_raw = None
        location = "Remote"
        description_body_lines = []

        if lines:
            first_line = lines[0].rstrip(":")
            if any(sym in first_line for sym in ["$", "€", "£", "RM", "S$", "Competitive", "salary", "Salary", "per month", "per annum", "per year", "negotiable", "DOE", "k", "K"]):
                salary_raw = first_line

            start_body_idx = 1 if salary_raw else 0
            if len(lines) > start_body_idx and lines[start_body_idx].endswith(":"):
                cand = lines[start_body_idx].rstrip(":").strip()
                if cand and cand != salary_raw:
                    company = cand
                    start_body_idx += 1

            if len(lines) > start_body_idx + 1:
                cand_loc = lines[-1].rstrip(".")
                if len(cand_loc) < 70 and not any(k in cand_loc.lower() for k in ["apply", "opportunity", "responsibilities", "requirements", "team", "experience", "role"]):
                    location = cand_loc
                    end_body_idx = len(lines) - 1
                else:
                    end_body_idx = len(lines)
            else:
                end_body_idx = len(lines)

            description_body_lines = lines[start_body_idx:end_body_idx]

        desc_content = "\n\n".join(description_body_lines) if description_body_lines else desc_raw
        clean_desc = clean_markdown_description(desc_content, title=title)

        sal_min, sal_max, sal_curr, _ = normalize_salary(salary_raw)
        country, state, city = normalize_location(location)

        return ExtractedJob(
            title=title,
            company=company,
            location=location,
            country=country,
            state=state,
            city=city,
            remote_type=normalize_remote_type(f"{title} {location} {clean_desc[:200]}"),
            employment_type=normalize_employment_type(f"{title} {clean_desc[:200]}"),
            experience_level=normalize_experience_level(title, clean_desc[:300]),
            salary_min=sal_min,
            salary_max=sal_max,
            salary_currency=sal_curr,
            salary_raw=salary_raw,
            description_markdown=clean_desc,
            apply_url=apply_url,
            confidence_score=0.95,
            extracted_metadata={"source": "acca_rss_opensearch", "feed_guid": item.guid.text if item.guid else None},
        )

    async def test_connection(self, url: str) -> bool:
        try:
            jobs = await self.scrape(url, job_limit=1)
            return len(jobs) > 0
        except Exception:
            return False

