import json
import re
from typing import List, Optional, Tuple
import httpx
from bs4 import BeautifulSoup
from app.scrapers.base import BaseScraper, ExtractedJob
from app.scrapers.normalizer import clean_html_to_markdown, normalize_remote_type, normalize_salary


class WorkdayScraper(BaseScraper):
    """
    Adapter for Workday Career Sites (*.myworkdayjobs.com).
    Extracts jobs via Workday CXS internal REST API endpoint or structured DOM parsing.
    """

    def parse_workday_url(self, url: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        # Format: https://{host}.myworkdayjobs.com/en-US/{career_site} or similar
        # E.g. https://target.myworkdayjobs.com/en-US/targetcareers
        match = re.search(r'https?://([^.]+)\.myworkdayjobs\.com/(?:[a-zA-Z-]+/)?([^/?#]+)', url)
        if match:
            tenant = match.group(1)
            site = match.group(2)
            host = f"{tenant}.myworkdayjobs.com"
            return host, tenant, site
        return None, None, None

    async def scrape(self, url: str) -> List[ExtractedJob]:
        await self.polite_delay()
        host, tenant, site = self.parse_workday_url(url)
        results = []

        if host and tenant and site:
            # Call Workday CXS jobs API
            cxs_url = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
            payload = {
                "appliedFacets": {},
                "limit": 50,
                "offset": 0,
                "searchText": ""
            }
            try:
                async with await self.get_http_client() as client:
                    resp = await client.post(
                        cxs_url,
                        json=payload,
                        headers={
                            "Accept": "application/json",
                            "Content-Type": "application/json",
                        }
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        job_postings = data.get("jobPostings", [])
                        company_name = tenant.replace("-", " ").title()
                        
                        for item in job_postings:
                            title = item.get("title", "").strip()
                            if not title:
                                continue
                            
                            external_path = item.get("externalPath", "")
                            job_url = f"https://{host}/en-US/{site}{external_path}"
                            job_id = item.get("bulletFields", [None])[0] or external_path.split("/")[-1]
                            loc = item.get("locationsText", "") or "Unknown"
                            time_type = item.get("timeType", "")
                            
                            results.append(ExtractedJob(
                                title=title,
                                company=company_name,
                                location=loc,
                                remote_type=normalize_remote_type(loc),
                                employment_type=time_type,
                                apply_url=job_url,
                                external_job_id=str(job_id),
                                confidence_score=0.95,
                                extracted_metadata={
                                    "ats": "workday_cxs",
                                    "tenant": tenant,
                                    "site": site,
                                    "posted_on": item.get("postedOn"),
                                }
                            ))
                        if results:
                            return results
            except Exception:
                pass

        # HTML parsing fallback
        async with await self.get_http_client() as client:
            resp = await client.get(url)
            html = resp.text

        soup = BeautifulSoup(html, "html.parser")
        job_items = soup.select("[data-automation-id='jobResults'] li, ul[role='list'] li, div.css-1q2dra3")
        company = tenant.title() if tenant else "Workday Company"

        for item in job_items:
            title_el = item.select_one("a[data-automation-id='jobTitle'], h3 a, a")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            apply_url = title_el.get("href", "")
            if apply_url and not apply_url.startswith("http"):
                apply_url = f"https://{host}{apply_url}" if host else url
            
            loc_el = item.select_one("[data-automation-id='locations'], span.css-129m7dg")
            location = loc_el.get_text(strip=True) if loc_el else "Unknown"

            results.append(ExtractedJob(
                title=title,
                company=company,
                location=location,
                remote_type=normalize_remote_type(location),
                apply_url=apply_url or url,
                confidence_score=0.85,
                extracted_metadata={"ats": "workday_html"}
            ))

        return results

    async def test_connection(self, url: str) -> bool:
        try:
            jobs = await self.scrape(url)
            return len(jobs) > 0
        except Exception:
            return False
