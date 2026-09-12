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


class BambooHRScraper(BaseScraper):
    """
    Scraper for BambooHR public job boards.
    e.g. https://{subdomain}.bamboohr.com/careers/list or /jobs
    """

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        parsed = urlparse(url)
        subdomain = parsed.netloc.split(".")[0]

        if not subdomain or subdomain in ("www", "app", "api"):
            return []

        api_endpoint = f"https://{subdomain}.bamboohr.com/careers/list"
        jobs: List[ExtractedJob] = []

        try:
            async with await self.get_http_client() as client:
                resp = await client.get(
                    api_endpoint,
                    headers={"Accept": "application/json"}
                )

                if resp.status_code == 200:
                    data = resp.json()
                    job_list = data.get("result", []) or data.get("jobs", []) or []

                    for item in job_list:
                        title = item.get("jobOpeningName") or item.get("title") or "Untitled Position"
                        job_id = item.get("id")
                        
                        loc_info = item.get("location", {})
                        city = loc_info.get("city") if isinstance(loc_info, dict) else ""
                        state = loc_info.get("state") if isinstance(loc_info, dict) else ""
                        country = loc_info.get("country") if isinstance(loc_info, dict) else ""
                        loc_str = f"{city}, {state} {country}".strip(", ") or "Remote"

                        is_remote = bool(item.get("isRemote") or item.get("locationType") == "remote")
                        apply_url = f"https://{subdomain}.bamboohr.com/careers/{job_id}"

                        country_c, state_c, city_c = normalize_location(loc_str)
                        norm_loc = loc_str

                        jobs.append(
                            ExtractedJob(
                                title=title,
                                company=subdomain.title(),
                                location="Remote" if is_remote and not norm_loc else norm_loc,
                                country=country_c,
                                state=state_c,
                                city=city_c,
                                remote_type="REMOTE" if is_remote else normalize_remote_type(title + " " + loc_str),
                                employment_type=normalize_employment_type(item.get("employmentType") or ""),
                                experience_level=normalize_experience_level(title),
                                description_markdown=f"### {title}\n\nApply on BambooHR portal: {apply_url}",
                                apply_url=apply_url,
                                external_job_id=str(job_id),
                                confidence_score=0.99,
                                extracted_metadata={"ats": "bamboohr", "job_id": job_id},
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
