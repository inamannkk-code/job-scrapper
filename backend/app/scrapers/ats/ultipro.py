import re
from typing import Any, List, Optional
from urllib.parse import urlparse
import httpx
from app.scrapers.base import BaseScraper, ExtractedJob
from app.scrapers.normalizer import (
    clean_html_to_markdown,
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
    normalize_salary,
)


class UltiProScraper(BaseScraper):
    """
    Scraper for UKG / UltiPro recruiting portals.
    Queries the public Opportunities REST search endpoint:
    https://recruiting.ultipro.com/{ClientCode}/JobBoard/{BoardId}/JobBoardView/LoadSearchResults
    """

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        parsed = urlparse(url)
        path_parts = [p for p in parsed.path.split("/") if p]

        # Expected format: /{ClientCode}/JobBoard/{BoardId}/...
        client_code = path_parts[0] if len(path_parts) > 0 else ""
        board_id = path_parts[2] if len(path_parts) > 2 else ""

        if not client_code or not board_id:
            return []

        base_host = f"{parsed.scheme}://{parsed.netloc}"
        search_endpoint = f"{base_host}/{client_code}/JobBoard/{board_id}/JobBoardView/LoadSearchResults"

        payload = {
            "opportunitySearch": {
                "Top": 100,
                "Skip": 0,
                "Query": "",
                "OrderBy": [{"Value": "PostedDate", "Ascending": False}],
                "Filters": []
            },
            "matchCriteria": {"PreferredJobs": [], "Educations": [], "LicenseAndCertifications": [], "Skills": [], "Languages": []}
        }

        jobs: List[ExtractedJob] = []

        try:
            async with await self.get_http_client() as client:
                resp = await client.post(
                    search_endpoint,
                    json=payload,
                    headers={"Content-Type": "application/json; charset=utf-8"}
                )

                if resp.status_code != 200:
                    return []

                data = resp.json()
                opportunities = data.get("opportunities", []) or []

                for item in opportunities:
                    title = item.get("Title") or "Untitled Position"
                    opp_id = item.get("Id") or item.get("RequisitionNumber")
                    posted_date = item.get("PostedDate")
                    
                    loc_items = item.get("Locations", []) or []
                    loc_str = "Remote"
                    if loc_items:
                        addr = loc_items[0].get("Address", {})
                        city = addr.get("City") or ""
                        state = addr.get("State", {}).get("Code") if isinstance(addr.get("State"), dict) else addr.get("State") or ""
                        country = addr.get("Country", {}).get("Code") if isinstance(addr.get("Country"), dict) else addr.get("Country") or ""
                        loc_str = f"{city}, {state} {country}".strip(", ")
                    
                    apply_link = f"{base_host}/{client_code}/JobBoard/{board_id}/OpportunityDetail?opportunityId={opp_id}"

                    desc_html = item.get("Description") or item.get("BriefDescription") or ""
                    desc_md = clean_html_to_markdown(desc_html) if desc_html else f"### {title}\n\nApply via UKG UltiPro portal."

                    norm_loc, country_c, state_c, city_c = normalize_location(loc_str)

                    jobs.append(
                        ExtractedJob(
                            title=title,
                            company=client_code.title(),
                            location=norm_loc,
                            country=country_c,
                            state=state_c,
                            city=city_c,
                            remote_type=normalize_remote_type(title + " " + loc_str),
                            employment_type=normalize_employment_type(item.get("FullTimePTPDescription") or ""),
                            experience_level=normalize_experience_level(title),
                            description_markdown=desc_md,
                            apply_url=apply_link,
                            external_job_id=str(opp_id),
                            confidence_score=0.98,
                            extracted_metadata={"ats": "ultipro", "board_id": board_id, "posted_date": posted_date},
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
