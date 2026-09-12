import re
from typing import Optional, Any, List
from urllib.parse import urlparse
from app.scrapers.base import BaseScraper, ExtractedJob
from app.scrapers.normalizer import (
    clean_html_to_markdown,
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
)


class WorkableScraper(BaseScraper):
    """
    Scraper for Workable ATS portals.
    Queries the public JSON API:
    https://apply.workable.com/api/v3/accounts/{company}/jobs
    """

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        parsed = urlparse(url)
        
        match = re.search(r"workable\.com/(?:[a-zA-Z0-9_\-]+/)?([a-zA-Z0-9_\-]+)", url, re.I)
        company_slug = match.group(1) if match else parsed.path.strip("/").split("/")[0]

        if not company_slug or company_slug in ("jobs", "api", "v3"):
            return []

        api_endpoint = f"https://apply.workable.com/api/v3/accounts/{company_slug}/jobs"
        jobs: List[ExtractedJob] = []

        try:
            async with await self.get_http_client() as client:
                resp = await client.post(api_endpoint, json={})
                if resp.status_code != 200:
                    return []

                data = resp.json()
                results = data.get("results", []) or []

                for item in results:
                    title = item.get("title") or "Untitled Position"
                    shortcode = item.get("shortcode") or item.get("id")
                    
                    loc_parts = []
                    if item.get("city"):
                        loc_parts.append(item["city"])
                    if item.get("state"):
                        loc_parts.append(item["state"])
                    if item.get("country"):
                        loc_parts.append(item["country"])
                    loc_str = ", ".join(loc_parts) or "Remote"

                    is_telecommuting = item.get("telecommuting", False)
                    apply_url = f"https://apply.workable.com/{company_slug}/j/{shortcode}/"

                    country_c, state_c, city_c = normalize_location(loc_str)
                    norm_loc = loc_str

                    jobs.append(
                        ExtractedJob(
                            title=title,
                            company=company_slug.title(),
                            location="Remote" if is_telecommuting and not norm_loc else norm_loc,
                            country=country_c,
                            state=state_c,
                            city=city_c,
                            remote_type="REMOTE" if is_telecommuting else normalize_remote_type(title + " " + loc_str),
                            employment_type=normalize_employment_type(item.get("employment_type") or ""),
                            experience_level=normalize_experience_level(item.get("experience") or title),
                            description_markdown=clean_html_to_markdown(item.get("description") or f"### {title}\n\nApply on Workable: {apply_url}"),
                            apply_url=apply_url,
                            external_job_id=str(shortcode),
                            confidence_score=0.99,
                            extracted_metadata={"ats": "workable", "shortcode": shortcode},
                        )
                    )
        except Exception:
            return []

        if job_limit and job_limit > 0:
            return jobs[:job_limit]
        return jobs

    async def test_connection(self, url: str) -> bool:
        jobs = await self.scrape(url)
        return len(jobs) > 0
