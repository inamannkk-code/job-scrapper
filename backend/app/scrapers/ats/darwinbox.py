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


class DarwinboxScraper(BaseScraper):
    """
    Scraper for Darwinbox Enterprise HRMS career portals:
    e.g. https://{company}.darwinbox.com/ms/candidatev2/main/careers/allJobs
    Queries internal candidate API endpoints or public card DOM.
    """

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        parsed = urlparse(url)
        base_host = f"{parsed.scheme}://{parsed.netloc}"
        company_subdomain = parsed.netloc.split(".")[0].title()

        api_endpoint = f"{base_host}/ms/candidatev2/main/careers/allJobs"

        jobs: List[ExtractedJob] = []

        try:
            async with await self.get_http_client() as client:
                resp = await client.get(
                    api_endpoint,
                    headers={"Accept": "application/json, text/plain, */*"}
                )

                if resp.status_code == 200:
                    try:
                        data = resp.json()
                        job_list = data.get("data", {}).get("jobs", []) or data.get("jobs", [])
                        if isinstance(job_list, list):
                            for item in job_list:
                                title = item.get("job_title") or item.get("title") or "Untitled Position"
                                job_id = item.get("job_id") or item.get("id") or ""
                                loc = item.get("location_name") or item.get("location") or "Remote"
                                exp = item.get("experience") or ""
                                apply_link = f"{base_host}/ms/candidatev2/main/careers/jobDetails?job_id={job_id}" if job_id else url

                                country, state, city = normalize_location(loc)
                                norm_loc = loc

                                jobs.append(
                                    ExtractedJob(
                                        title=title,
                                        company=company_subdomain,
                                        location=norm_loc,
                                        country=country,
                                        state=state,
                                        city=city,
                                        remote_type=normalize_remote_type(title + " " + loc),
                                        employment_type=normalize_employment_type(item.get("employment_type") or ""),
                                        experience_level=normalize_experience_level(f"{title} {exp}"),
                                        description_markdown=clean_html_to_markdown(item.get("job_description") or f"### {title}\n\nApply on Darwinbox portal."),
                                        apply_url=apply_link,
                                        external_job_id=str(job_id),
                                        confidence_score=0.98,
                                        extracted_metadata={"ats": "darwinbox", "job_id": job_id},
                                    )
                                )
                    except Exception:
                        pass
        except Exception:
            return []

        if job_limit and job_limit > 0:
            return jobs[:job_limit]
        return jobs

    async def test_connection(self, url: str) -> bool:
        jobs = await self.scrape(url)
        return len(jobs) > 0
