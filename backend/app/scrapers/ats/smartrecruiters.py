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


class SmartRecruitersScraper(BaseScraper):
    """
    Scraper for SmartRecruiters ATS portals.
    Queries the official public postings API:
    https://api.smartrecruiters.com/v1/companies/{company}/postings
    """

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        parsed = urlparse(url)
        
        match = re.search(r"smartrecruiters\.com/(?:[a-zA-Z0-9_\-]+/)?([a-zA-Z0-9_\-]+)", url, re.I)
        company_slug = match.group(1) if match else parsed.path.strip("/").split("/")[0]

        if not company_slug:
            return []

        api_endpoint = f"https://api.smartrecruiters.com/v1/companies/{company_slug}/postings"
        jobs: List[ExtractedJob] = []

        try:
            async with await self.get_http_client() as client:
                resp = await client.get(api_endpoint)
                if resp.status_code != 200:
                    return []

                data = resp.json()
                postings = data.get("content", []) or []

                for item in postings:
                    title = item.get("name") or "Untitled Position"
                    job_id = item.get("id")
                    comp_info = item.get("company", {})
                    company_name = comp_info.get("name") or company_slug.title()
                    
                    loc_info = item.get("location", {})
                    city = loc_info.get("city") or ""
                    region = loc_info.get("region") or ""
                    country = loc_info.get("country") or ""
                    loc_str = f"{city}, {region} {country}".strip(", ")

                    is_remote = loc_info.get("remote", False)
                    apply_url = f"https://jobs.smartrecruiters.com/{company_slug}/{job_id}"

                    country_c, state_c, city_c = normalize_location(loc_str)
                    norm_loc = loc_str

                    jobs.append(
                        ExtractedJob(
                            title=title,
                            company=company_name,
                            location="Remote" if is_remote and not norm_loc else norm_loc,
                            country=country_c,
                            state=state_c,
                            city=city_c,
                            remote_type="REMOTE" if is_remote else normalize_remote_type(title + " " + loc_str),
                            employment_type=normalize_employment_type(item.get("typeOfEmployment", {}).get("label") or ""),
                            experience_level=normalize_experience_level(item.get("experienceLevel", {}).get("label") or title),
                            description_markdown=f"### {title}\n\nApply on SmartRecruiters portal: {apply_url}",
                            apply_url=apply_url,
                            external_job_id=str(job_id),
                            confidence_score=0.99,
                            extracted_metadata={"ats": "smartrecruiters", "posting_id": job_id},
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
