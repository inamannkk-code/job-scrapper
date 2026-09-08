import re
from typing import Optional, Any, List
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from app.scrapers.base import BaseScraper, ExtractedJob
from app.scrapers.normalizer import (
    clean_html_to_markdown,
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
)


class PaycomScraper(BaseScraper):
    """
    Scraper for Paycom ATS career portals.
    Handles portal URLs: https://www.paycomonline.net/v4/ats/web.php/portal/{PORTAL_ID}/career-page
    """

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        parsed = urlparse(url)
        base_host = f"{parsed.scheme}://{parsed.netloc}"

        match = re.search(r"/portal/([A-Za-z0-9]+)", url)
        portal_id = match.group(1) if match else ""

        jobs: List[ExtractedJob] = []

        try:
            async with await self.get_http_client() as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    return []

                soup = BeautifulSoup(resp.text, "html.parser")
                company_title = "Paycom Employer"
                header_el = soup.find("h1") or soup.find(class_=re.compile(r"company|client-name", re.I))
                if header_el:
                    company_title = header_el.get_text(strip=True)

                # Find job listing cards/rows
                job_rows = soup.find_all(class_=re.compile(r"job-item|job-listing|JobListing|job_listing|career-item", re.I))
                if not job_rows:
                    job_rows = soup.find_all("tr", class_=re.compile(r"job|listing", re.I))
                if not job_rows:
                    job_rows = soup.find_all("a", href=re.compile(r"/job-details/|/job/|jobDetails", re.I))

                for item in job_rows:
                    link_el = item if item.name == "a" else item.find("a")
                    if not link_el:
                        continue

                    title = link_el.get_text(strip=True)
                    href = link_el.get("href", "")
                    apply_url = href if href.startswith("http") else f"{base_host}{href}"

                    loc_el = item.find(class_=re.compile(r"location|city|state", re.I))
                    loc_text = loc_el.get_text(strip=True) if loc_el else "Remote"

                    norm_loc, country, state, city = normalize_location(loc_text)

                    jobs.append(
                        ExtractedJob(
                            title=title,
                            company=company_title,
                            location=norm_loc,
                            country=country,
                            state=state,
                            city=city,
                            remote_type=normalize_remote_type(title + " " + loc_text),
                            employment_type=normalize_employment_type(title),
                            experience_level=normalize_experience_level(title),
                            description_markdown=f"### {title}\n\nApply via Paycom ATS portal.",
                            apply_url=apply_url,
                            confidence_score=0.95,
                            extracted_metadata={"ats": "paycom", "portal_id": portal_id},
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
