import json
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from app.scrapers.base import BaseScraper, ExtractedJob
from app.scrapers.normalizer import (
    clean_html_to_markdown,
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
    normalize_salary,
)


class NextJsScraper(BaseScraper):
    """
    High-Performance Zero-DOM Scraper for Next.js Hydrated Portals (e.g. Y Combinator Jobs, Workatastartup).
    Extracts embedded state from <script id="__NEXT_DATA__"> JSON tags without requiring headless browsers.
    """

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        parsed = urlparse(url)
        base_host = f"{parsed.scheme}://{parsed.netloc}"
        default_company = parsed.netloc.replace("www.", "").split(".")[0].title()

        jobs: List[ExtractedJob] = []

        try:
            async with await self.get_http_client() as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    return []

                html = resp.text
                soup = BeautifulSoup(html, "html.parser")
                next_data_tag = soup.find("script", id="__NEXT_DATA__")

                if not next_data_tag or not next_data_tag.string:
                    return []

                data = json.loads(next_data_tag.string)
                page_props = data.get("props", {}).get("pageProps", {})

                # Check multiple Next.js state patterns (e.g. Y Combinator, WorkAtAStartup, Next job boards)
                jobs = self._extract_jobs_from_next_props(page_props, base_host, default_company, url)

        except Exception:
            return []

        if job_limit and job_limit > 0:
            return jobs[:job_limit]
        return jobs

    def _extract_jobs_from_next_props(
        self, page_props: dict, base_host: str, default_company: str, page_url: str
    ) -> List[ExtractedJob]:
        jobs: List[ExtractedJob] = []

        # Pattern 1: Direct list in props.jobs or props.jobListings
        direct_jobs = page_props.get("jobs") or page_props.get("jobListings") or page_props.get("results")
        if isinstance(direct_jobs, list):
            for item in direct_jobs:
                if isinstance(item, dict):
                    job = self._parse_single_job_dict(item, base_host, default_company, page_url)
                    if job:
                        jobs.append(job)

        # Pattern 2: Nested companies list with company.jobs (e.g. YC jobs page)
        companies = page_props.get("companies") or page_props.get("companyList")
        if isinstance(companies, list):
            for comp in companies:
                if isinstance(comp, dict):
                    c_name = comp.get("name") or comp.get("company_name") or default_company
                    c_jobs = comp.get("jobs") or comp.get("job_postings") or []
                    if isinstance(c_jobs, list):
                        for j in c_jobs:
                            if isinstance(j, dict):
                                job = self._parse_single_job_dict(j, base_host, c_name, page_url)
                                if job:
                                    jobs.append(job)

        return jobs

    def _parse_single_job_dict(
        self, item: dict, base_host: str, default_company: str, page_url: str
    ) -> Optional[ExtractedJob]:
        title = item.get("title") or item.get("role") or item.get("job_title") or item.get("name")
        if not title:
            return None

        company = item.get("company_name") or item.get("company") or default_company
        if isinstance(company, dict):
            company = company.get("name") or default_company

        job_id = str(item.get("id") or item.get("job_id") or item.get("slug") or "")
        slug = item.get("slug") or job_id
        
        # URL construction
        apply_url = item.get("apply_url") or item.get("url")
        if not apply_url:
            if slug:
                apply_url = urljoin(base_host, f"/jobs/{slug}")
            else:
                apply_url = page_url

        # Location & Remote
        loc = item.get("location") or item.get("locations")
        if isinstance(loc, list):
            loc = ", ".join([str(l.get("name") if isinstance(l, dict) else l) for l in loc if l])
        elif isinstance(loc, dict):
            loc = loc.get("name") or loc.get("city") or "Remote"
        loc_str = str(loc) if loc else "Remote"

        is_remote = item.get("remote") or item.get("is_remote") or False
        if is_remote and "remote" not in loc_str.lower():
            loc_str = f"Remote, {loc_str}".strip(", ")

        country, state, city = normalize_location(loc_str)

        # Compensation & Salary
        sal_min = item.get("min_salary") or item.get("salary_min")
        sal_max = item.get("max_salary") or item.get("salary_max")
        curr = item.get("currency") or "USD"
        equity = item.get("equity") or item.get("equity_range")

        sal_raw = None
        if sal_min or sal_max:
            sal_raw = f"${sal_min:,.0f} - ${sal_max:,.0f}" if sal_min and sal_max else f"${sal_min or sal_max:,.0f}"
            if equity:
                sal_raw += f" | {equity} Equity"

        desc = item.get("description") or item.get("summary") or item.get("role_description") or f"### {title}\n\nApply at {company}."

        return ExtractedJob(
            title=title,
            company=company,
            location=loc_str,
            country=country,
            state=state,
            city=city,
            remote_type=normalize_remote_type(f"{title} {loc_str}"),
            employment_type=normalize_employment_type(item.get("job_type") or item.get("employment_type") or "Full Time"),
            experience_level=normalize_experience_level(f"{title} {item.get('experience_level', '')}"),
            salary_min=float(sal_min) if sal_min else None,
            salary_max=float(sal_max) if sal_max else None,
            salary_currency=curr,
            salary_raw=sal_raw,
            description_markdown=clean_html_to_markdown(desc),
            apply_url=apply_url,
            external_job_id=job_id or None,
            confidence_score=0.98,
            extracted_metadata={"source_framework": "nextjs", "company": company, "slug": slug},
        )

    async def test_connection(self, url: str) -> bool:
        jobs = await self.scrape(url)
        return len(jobs) > 0
