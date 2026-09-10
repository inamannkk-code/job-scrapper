import asyncio
import json
import logging
import re
from typing import Any, List, Optional, Set
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from app.scrapers.base import BaseScraper, ExtractedJob, get_stealth_headers
from app.scrapers.normalizer import (
    clean_html_to_markdown,
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
    normalize_salary,
)

logger = logging.getLogger(__name__)


class JobLeadsScraper(BaseScraper):
    """
    Dedicated Scraper for JobLeads (www.jobleads.com).
    Bypasses login redirects by routing to public job search hubs (/us/jobs, /search/jobs),
    harvests job permalinks across category/city branches, and extracts full schema.org/JobPosting
    JSON-LD specifications.
    """

    DEFAULT_HUB_URL = "https://www.jobleads.com/us/jobs"

    async def scrape(self, url: str, job_limit: Optional[int] = 100, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        effective_limit = min(job_limit or 100, 100)

        # Normalize incoming URL:
        # Detect regional country prefix (e.g., /in/, /us/, /ca/, /uk/, /de/)
        parsed = urlparse(url)
        path = parsed.path.lower().rstrip("/")
        country_match = re.search(r"^/([a-z]{2})(?:/.*)?$", path)
        country_code = country_match.group(1) if country_match else ""
        country_prefix = f"/{country_code}" if country_code else ""

        if not path or path in ["", "/home", "/external-home"]:
            start_url = f"https://www.jobleads.com{country_prefix}/jobs" if country_prefix else self.DEFAULT_HUB_URL
        else:
            start_url = url

        headers = get_stealth_headers()
        headers["Referer"] = "https://www.jobleads.com/"

        candidate_job_urls: List[str] = []
        visited_hubs: Set[str] = set()

        # Build prioritized hub list (starting with start_url, then target categories or top sectors)
        hubs_to_visit = [start_url]
        target_categories = kwargs.get("target_categories") or []
        cat_keywords = []
        if isinstance(target_categories, list) and target_categories:
            for tc in target_categories:
                tc_clean = re.sub(r"[^a-zA-Z0-9]+", "-", str(tc).strip().lower())
                if tc_clean:
                    cat_keywords.append(tc_clean)

        if not cat_keywords:
            cat_keywords = ["finance", "accounting", "tax", "audit", "software", "engineering", "operations", "banking"]

        for kw in cat_keywords:
            hubs_to_visit.append(f"https://www.jobleads.com{country_prefix}/jobs/q/{kw}")

        # Regional cities
        if country_code == "in":
            for city in ["bengaluru", "mumbai", "delhi", "hyderabad", "pune", "chennai", "gurugram", "noida"]:
                hubs_to_visit.append(f"https://www.jobleads.com{country_prefix}/jobs/l/{city}")
        elif country_code in ["us", ""]:
            for city in ["new-york", "los-angeles", "chicago", "san-francisco", "austin", "seattle"]:
                hubs_to_visit.append(f"https://www.jobleads.com/us/jobs/l/{city}")

        use_curl_cffi = True
        try:
            from curl_cffi.requests import AsyncSession
        except ImportError:
            use_curl_cffi = False

        if use_curl_cffi:
            async with AsyncSession(impersonate="chrome124") as client:
                for hub_url in hubs_to_visit:
                    if len(candidate_job_urls) >= effective_limit:
                        break
                    if hub_url not in visited_hubs:
                        await self.polite_delay()
                        cat_links = await self._harvest_hub(client, hub_url, headers, candidate_job_urls, visited_hubs)
                        for cat_url in cat_links:
                            if len(candidate_job_urls) >= effective_limit:
                                break
                            if cat_url not in visited_hubs:
                                await self.polite_delay()
                                await self._harvest_hub(client, cat_url, headers, candidate_job_urls, visited_hubs)

                logger.info("JobLeads: collected %d job URLs to extract (limit=%d)", len(candidate_job_urls), effective_limit)
                urls_to_scrape = candidate_job_urls[:effective_limit]

                semaphore = asyncio.Semaphore(5)

                async def fetch_job(job_url: str) -> Optional[ExtractedJob]:
                    async with semaphore:
                        try:
                            resp = await client.get(job_url, timeout=15.0)
                            if resp.status_code != 200:
                                return None
                            return self._parse_job_detail(job_url, resp.text)
                        except Exception as e:
                            logger.warning("Error fetching JobLeads detail %s: %s", job_url, e)
                            return None

                tasks = [fetch_job(u) for u in urls_to_scrape]
                results = await asyncio.gather(*tasks, return_exceptions=True)
                jobs: List[ExtractedJob] = [r for r in results if isinstance(r, ExtractedJob)]
                return jobs[:effective_limit]
        else:
            async with await self.get_http_client() as client:
                for hub_url in hubs_to_visit:
                    if len(candidate_job_urls) >= effective_limit:
                        break
                    if hub_url not in visited_hubs:
                        await self.polite_delay()
                        cat_links = await self._harvest_hub(client, hub_url, headers, candidate_job_urls, visited_hubs)
                        for cat_url in cat_links:
                            if len(candidate_job_urls) >= effective_limit:
                                break
                            if cat_url not in visited_hubs:
                                await self.polite_delay()
                                await self._harvest_hub(client, cat_url, headers, candidate_job_urls, visited_hubs)

                urls_to_scrape = candidate_job_urls[:effective_limit]
                semaphore = asyncio.Semaphore(5)

                async def fetch_job(job_url: str) -> Optional[ExtractedJob]:
                    async with semaphore:
                        try:
                            resp = await client.get(job_url, headers=headers, timeout=15.0)
                            if resp.status_code != 200:
                                return None
                            return self._parse_job_detail(job_url, resp.text)
                        except Exception as e:
                            logger.warning("Error fetching JobLeads detail %s: %s", job_url, e)
                            return None

                tasks = [fetch_job(u) for u in urls_to_scrape]
                results = await asyncio.gather(*tasks, return_exceptions=True)
                jobs: List[ExtractedJob] = [r for r in results if isinstance(r, ExtractedJob)]
                return jobs[:effective_limit]

    async def _harvest_hub(
        self, client: Any, hub_url: str, headers: dict, candidate_urls: List[str], visited_hubs: Set[str]
    ) -> List[str]:
        visited_hubs.add(hub_url)
        discovered_cat_links: List[str] = []
        try:
            resp = await client.get(hub_url, headers=headers, timeout=12.0)
            if resp.status_code != 200:
                return discovered_cat_links

            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a["href"].strip()
                full_url = urljoin("https://www.jobleads.com", href)

                # Direct job link: /job/... or /us/job/... or /in/job/...
                if re.search(r"/(?:[a-z]{2}/)?job/[a-zA-Z0-9\-_]+", full_url) and "/jobs/" not in full_url:
                    if full_url not in candidate_urls:
                        candidate_urls.append(full_url)
                # Subcategory / city link: /jobs/l/... or /jobs/q/... or /in/jobs/l/...
                elif re.search(r"/(?:[a-z]{2}/)?jobs/(?:l|q|c)/[a-zA-Z0-9%\-_]+", full_url):
                    if full_url not in visited_hubs and full_url not in discovered_cat_links:
                        discovered_cat_links.append(full_url)

            # Also inspect __NUXT_DATA__ if present for direct job URIs
            nuxt_script = soup.find("script", id="__NUXT_DATA__")
            if nuxt_script and nuxt_script.string:
                try:
                    data = json.loads(nuxt_script.string)
                    if isinstance(data, list):
                        for item in data:
                            if isinstance(item, dict) and "jobLink" in item:
                                jl = item.get("jobLink")
                                if isinstance(jl, str) and "/job/" in jl:
                                    full_j = urljoin("https://www.jobleads.com", jl)
                                    if full_j not in candidate_urls:
                                        candidate_urls.append(full_j)
                except Exception:
                    pass
        except Exception as e:
            logger.warning("Error harvesting JobLeads hub %s: %s", hub_url, e)

        return discovered_cat_links

    def _parse_job_detail(self, job_url: str, html: str) -> Optional[ExtractedJob]:
        soup = BeautifulSoup(html, "html.parser")

        # 1. Try Nuxt 3 embedded state (__NUXT_DATA__)
        nuxt_script = soup.find("script", id="__NUXT_DATA__")
        if nuxt_script and nuxt_script.string:
            try:
                data = json.loads(nuxt_script.string)
                if isinstance(data, list):
                    def resolve(val: Any, depth: int = 0) -> Any:
                        if depth > 4:
                            return val
                        if isinstance(val, int) and 0 <= val < len(data):
                            return resolve(data[val], depth + 1)
                        if isinstance(val, dict):
                            return {k: resolve(v, depth + 1) for k, v in val.items()}
                        if isinstance(val, list):
                            if len(val) == 2 and val[0] in ["Ref", "Reactive", "ShallowReactive"]:
                                return resolve(val[1], depth + 1)
                            return [resolve(x, depth + 1) for x in val]
                        return val

                    for item in data:
                        if isinstance(item, dict) and "job-store" in item:
                            store = resolve(item["job-store"])
                            if isinstance(store, dict) and "job" in store:
                                job_obj = resolve(store["job"])
                                if isinstance(job_obj, dict) and "title" in job_obj:
                                    title = str(job_obj.get("title") or "").strip()
                                    company = str(job_obj.get("company") or "JobLeads Client").strip()
                                    apply_url = str(job_obj.get("sourceUrl") or job_url).strip()
                                    loc_parts = [
                                        str(job_obj.get("location") or "").strip(),
                                        str(job_obj.get("locationRegionShort") or "").strip(),
                                        str(job_obj.get("countryShortCode") or "").strip(),
                                    ]
                                    location_str = ", ".join([p for p in loc_parts if p]) or "United States"
                                    raw_desc = str(job_obj.get("description") or "")
                                    desc = clean_html_to_markdown(raw_desc) if raw_desc else "No description provided."
                                    sal_min = job_obj.get("salaryMin")
                                    sal_max = job_obj.get("salaryMax")
                                    curr = str(job_obj.get("currency") or "USD")

                                    is_remote = str(job_obj.get("isRemote") or "")
                                    remote_type = "REMOTE" if "remote" in is_remote.lower() else ("HYBRID" if "hybrid" in is_remote.lower() else "ON_SITE")

                                    country_norm, state_norm, city_norm = normalize_location(location_str)
                                    c_short = str(job_obj.get("countryShortCode") or "").strip().upper()
                                    if c_short == "IN" or "/in/" in job_url:
                                        final_country = "India"
                                    elif c_short == "CA" or "/ca/" in job_url:
                                        final_country = "Canada"
                                    elif c_short in ["UK", "GB"] or "/uk/" in job_url:
                                        final_country = "United Kingdom"
                                    elif c_short == "US" or "/us/" in job_url:
                                        final_country = "United States"
                                    else:
                                        final_country = country_norm or c_short or "United States"

                                    return ExtractedJob(
                                        title=title,
                                        company=company,
                                        location=location_str,
                                        city=city_norm or str(job_obj.get("location") or "") or None,
                                        state=state_norm or str(job_obj.get("locationRegionShort") or "") or None,
                                        country=final_country,
                                        description_markdown=desc,
                                        apply_url=apply_url,
                                        external_job_id=str(job_obj.get("id") or job_url.split("/")[-1]),
                                        salary_min=float(sal_min) if sal_min else None,
                                        salary_max=float(sal_max) if sal_max else None,
                                        salary_currency=curr,
                                        employment_type=normalize_employment_type("FULL_TIME"),
                                        remote_type=remote_type,
                                        experience_level=normalize_experience_level(title),
                                        confidence_score=0.98,
                                        extracted_metadata={
                                            "archetype": "aggregator",
                                            "source": "JobLeads",
                                            "jobleads_url": job_url,
                                            "source_url": apply_url,
                                            "posted_at": job_obj.get("postedAt"),
                                        },
                                    )
            except Exception as e:
                logger.debug("Nuxt 3 parsing error in JobLeads: %s", e)

        # 2. Try JSON-LD schema.org/JobPosting
        for s in soup.find_all("script", type="application/ld+json"):
            try:
                if not s.string:
                    continue
                data = json.loads(s.string)
                items = data if isinstance(data, list) else [data]
                for item in items:
                    if item.get("@type") == "JobPosting":
                        title = item.get("title")
                        if not title:
                            continue

                        # Hiring Organization / Company
                        org = item.get("hiringOrganization")
                        company = org.get("name") if isinstance(org, dict) else (org or "Confidential / JobLeads")

                        # Location
                        loc = item.get("jobLocation")
                        location_str = None
                        if isinstance(loc, dict):
                            addr = loc.get("address")
                            if isinstance(addr, dict):
                                parts = [
                                    addr.get("addressLocality"),
                                    addr.get("addressRegion"),
                                    addr.get("addressCountry"),
                                ]
                                location_str = ", ".join([p for p in parts if p])
                            elif isinstance(addr, str):
                                location_str = addr
                        elif isinstance(loc, list) and loc:
                            addr = loc[0].get("address") if isinstance(loc[0], dict) else None
                            if isinstance(addr, dict):
                                parts = [
                                    addr.get("addressLocality"),
                                    addr.get("addressRegion"),
                                    addr.get("addressCountry"),
                                ]
                                location_str = ", ".join([p for p in parts if p])

                        # Description
                        raw_desc = item.get("description", "")
                        clean_desc = clean_html_to_markdown(raw_desc) if raw_desc else "No description provided."

                        # Salary
                        salary_info = item.get("baseSalary")
                        salary_min = None
                        salary_max = None
                        salary_currency = "USD"
                        if isinstance(salary_info, dict):
                            salary_currency = salary_info.get("currency", "USD")
                            val = salary_info.get("value")
                            if isinstance(val, dict):
                                salary_min = val.get("minValue")
                                salary_max = val.get("maxValue")
                            elif isinstance(val, (int, float)):
                                salary_min = val

                        # Employment & Remote
                        emp_type = normalize_employment_type(item.get("employmentType"))
                        remote_type = normalize_remote_type(item.get("jobLocationType") or raw_desc)
                        exp_level = normalize_experience_level(raw_desc)

                        # Outbound apply link
                        apply_url = job_url
                        country_norm, state_norm, city_norm = normalize_location(location_str) if location_str else (None, None, None)

                        return ExtractedJob(
                            title=title.strip(),
                            company=company.strip() if company else "JobLeads Client",
                            location=location_str or "United States",
                            country=country_norm or "US",
                            state=state_norm,
                            city=city_norm,
                            description_markdown=clean_desc,
                            apply_url=apply_url,
                            external_job_id=job_url.split("/")[-1],
                            salary_min=float(salary_min) if salary_min else None,
                            salary_max=float(salary_max) if salary_max else None,
                            salary_currency=salary_currency,
                            employment_type=emp_type,
                            remote_type=remote_type,
                            experience_level=exp_level,
                            confidence_score=0.95,
                            extracted_metadata={"archetype": "aggregator", "source": "JobLeads", "original_url": job_url},
                        )
            except Exception:
                continue

        # 2. Fallback to DOM parsing
        h1 = soup.find("h1")
        if not h1:
            return None
        title = h1.get_text(strip=True)
        return ExtractedJob(
            title=title,
            company="JobLeads Client",
            location="Remote / Hybrid",
            description_markdown=clean_html_to_markdown(str(soup.find("main") or soup.find("body"))),
            apply_url=job_url,
            external_job_id=job_url.split("/")[-1],
            confidence_score=0.88,
            extracted_metadata={"archetype": "aggregator", "source": "JobLeads"},
        )

    async def test_connection(self, url: str) -> bool:
        try:
            jobs = await self.scrape(url, job_limit=1)
            return len(jobs) > 0
        except Exception:
            return False

