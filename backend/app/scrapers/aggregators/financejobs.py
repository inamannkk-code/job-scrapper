import asyncio
import json
import logging
import re
from typing import Any, List, Optional, Set
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.scrapers.base import BaseScraper, ExtractedJob, get_stealth_headers
from app.scrapers.normalizer import (
    clean_html_to_markdown,
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
)

logger = logging.getLogger(__name__)


class FinanceJobsScraper(BaseScraper):
    """
    Dedicated Scraper for FinanceJobs (financejobs.net & jobs.financejobs.net).
    Bypasses static blog homepages by querying the live search controller API
    (/c/@search_results/controller/includes/search_jobs.cfm?page={p}&ajaxRequest=1)
    and extracts complete structured @graph -> JobPosting specifications.
    """

    BASE_HOST = "https://jobs.financejobs.net"
    SEARCH_ENDPOINT = "https://jobs.financejobs.net/c/@search_results/controller/includes/search_jobs.cfm"

    async def scrape(self, url: str, job_limit: Optional[int] = 100, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        effective_limit = min(job_limit or 100, 100)

        headers = get_stealth_headers()
        headers["X-Requested-With"] = "XMLHttpRequest"
        headers["Referer"] = "https://jobs.financejobs.net/jobs/"

        candidate_job_urls: List[str] = []
        page = 1
        max_pages = 8  # 25 jobs per page * 8 = up to 200 candidates

        async with await self.get_http_client() as client:
            while len(candidate_job_urls) < effective_limit and page <= max_pages:
                try:
                    query_url = f"{self.SEARCH_ENDPOINT}?page={page}&ajaxRequest=1"
                    resp = await client.get(query_url, headers=headers, timeout=12.0)
                    if resp.status_code != 200:
                        break

                    data = resp.json()
                    search_results_html = data.get("search_results", "")
                    if not search_results_html:
                        break

                    soup = BeautifulSoup(search_results_html, "html.parser")
                    page_links = 0
                    for a in soup.find_all("a", href=True):
                        href = a["href"].strip()
                        if "/job/" in href and not any(x in href for x in ["/search/", "/alerts/", "/bookmark"]):
                            full_url = urljoin(self.BASE_HOST, href)
                            if full_url not in candidate_job_urls:
                                candidate_job_urls.append(full_url)
                                page_links += 1

                    if page_links == 0:
                        break

                    page += 1
                    await self.polite_delay()
                except Exception as e:
                    logger.warning("Error querying FinanceJobs search API page %d: %s", page, e)
                    break

            logger.info("FinanceJobs: collected %d job URLs to extract (limit=%d)", len(candidate_job_urls), effective_limit)
            urls_to_scrape = candidate_job_urls[:effective_limit]

            # Concurrently fetch job detail pages
            semaphore = asyncio.Semaphore(5)

            async def fetch_job(job_url: str) -> Optional[ExtractedJob]:
                async with semaphore:
                    try:
                        detail_headers = get_stealth_headers()
                        detail_headers["Referer"] = "https://jobs.financejobs.net/jobs/"
                        resp = await client.get(job_url, headers=detail_headers, timeout=12.0)
                        if resp.status_code != 200:
                            return None
                        return self._parse_job_detail(job_url, resp.text)
                    except Exception as e:
                        logger.warning("Error fetching FinanceJobs detail %s: %s", job_url, e)
                        return None

            tasks = [fetch_job(u) for u in urls_to_scrape]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            jobs: List[ExtractedJob] = []
            for res in results:
                if isinstance(res, ExtractedJob):
                    jobs.append(res)

            return jobs[:effective_limit]

    def _parse_job_detail(self, job_url: str, html: str) -> Optional[ExtractedJob]:
        soup = BeautifulSoup(html, "html.parser")

        # 1. Parse JSON-LD @graph JobPosting
        for s in soup.find_all("script", type="application/ld+json"):
            try:
                if not s.string:
                    continue
                data = json.loads(s.string)
                graph_items = data.get("@graph", [data]) if isinstance(data, dict) else (data if isinstance(data, list) else [])
                for item in graph_items:
                    if item.get("@type") == "JobPosting":
                        title = item.get("title")
                        if not title:
                            continue

                        # Organization / Company
                        org = item.get("hiringOrganization")
                        company = "FinanceJobs Client"
                        if isinstance(org, dict):
                            company = org.get("name") or company
                        elif isinstance(org, str):
                            company = org

                        # Location
                        loc = item.get("jobLocation")
                        location_str = "United States"
                        if isinstance(loc, list) and loc:
                            addr = loc[0].get("address") if isinstance(loc[0], dict) else None
                            if isinstance(addr, dict):
                                parts = [
                                    addr.get("addressLocality"),
                                    addr.get("addressRegion"),
                                    addr.get("addressCountry"),
                                ]
                                location_str = ", ".join([p for p in parts if p and p.strip()])
                        elif isinstance(loc, dict):
                            addr = loc.get("address")
                            if isinstance(addr, dict):
                                parts = [
                                    addr.get("addressLocality"),
                                    addr.get("addressRegion"),
                                    addr.get("addressCountry"),
                                ]
                                location_str = ", ".join([p for p in parts if p and p.strip()])
                            elif isinstance(addr, str):
                                location_str = addr

                        # Description
                        raw_desc = item.get("description", "")
                        clean_desc = clean_html_to_markdown(raw_desc) if raw_desc else "No description provided."

                        # Employment & Remote
                        emp_type = normalize_employment_type(item.get("employmentType"))
                        remote_type = normalize_remote_type(raw_desc)
                        exp_level = normalize_experience_level(raw_desc)

                        # Match job ID
                        job_id_match = re.search(r"/(\d{6,12})/?", job_url)
                        source_id = job_id_match.group(1) if job_id_match else job_url.split("/")[-2]

                        country_norm, state_norm, city_norm = normalize_location(location_str) if location_str else (None, None, None)

                        return ExtractedJob(
                            title=title.strip(),
                            company=company.strip(),
                            location=location_str or "United States",
                            country=country_norm or "US",
                            state=state_norm,
                            city=city_norm,
                            description_markdown=clean_desc,
                            apply_url=job_url,
                            external_job_id=source_id,
                            employment_type=emp_type,
                            remote_type=remote_type,
                            experience_level=exp_level,
                            confidence_score=0.95,
                            extracted_metadata={"archetype": "aggregator", "source": "FinanceJobs", "date_posted": item.get("datePosted")},
                        )
            except Exception:
                continue

        # 2. Fallback to DOM elements
        title_el = soup.select_one(".bti-jd-title, h1, .job-title")
        if not title_el:
            return None

        title = title_el.get_text(strip=True)
        desc_el = soup.select_one(".job-description, .bti-ui-job-detail-container, main")
        desc = clean_html_to_markdown(str(desc_el)) if desc_el else "Job details available on site."

        return ExtractedJob(
            title=title,
            company="FinanceJobs Client",
            location="United States",
            description_markdown=desc,
            apply_url=job_url,
            external_job_id=job_url.split("/")[-2],
            confidence_score=0.88,
            extracted_metadata={"archetype": "aggregator", "source": "FinanceJobs"},
        )

    async def test_connection(self, url: str) -> bool:
        try:
            jobs = await self.scrape(url, job_limit=1)
            return len(jobs) > 0
        except Exception:
            return False

