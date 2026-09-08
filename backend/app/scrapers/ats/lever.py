import re
from typing import Any, List, Optional
import httpx
from bs4 import BeautifulSoup
from app.scrapers.base import BaseScraper, ExtractedJob
from app.scrapers.normalizer import clean_html_to_markdown, normalize_remote_type, normalize_salary


class LeverScraper(BaseScraper):
    """
    Adapter for Lever Job Boards.
    Utilizes official Lever JSON API (api.lever.co/v0/postings/{site}?mode=json).
    """

    def extract_token(self, url: str) -> Optional[str]:
        # Examples: jobs.lever.co/netflix, api.lever.co/v0/postings/spotify
        m = re.search(r'lever\.co/(?:v0/postings/)?([^/?#]+)', url, re.IGNORECASE)
        if m:
            return m.group(1).strip()
        return None

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        token = self.extract_token(url)
        
        if token:
            api_url = f"https://api.lever.co/v0/postings/{token}?mode=json"
            try:
                async with await self.get_http_client() as client:
                    resp = await client.get(api_url)
                    if resp.status_code == 200:
                        postings = resp.json()
                        results = []
                        company_name = token.replace("-", " ").title()
                        
                        for item in postings:
                            title = item.get("text", "").strip()
                            if not title:
                                continue
                            
                            job_id = str(item.get("id", ""))
                            categories = item.get("categories", {})
                            loc = categories.get("location", "")
                            workplace_type = item.get("workplaceType", "")
                            apply_url = item.get("hostedUrl") or item.get("applyUrl") or f"https://jobs.lever.co/{token}/{job_id}"
                            description_html = item.get("descriptionPlain", "") or item.get("description", "")
                            description_md = clean_html_to_markdown(description_html)
                            
                            # Salary information from Lever compensation
                            salary_range = item.get("salaryDescription", "") or item.get("compensation", "")
                            min_sal, max_sal, curr, raw_sal = normalize_salary(f"{salary_range} {description_md}")

                            results.append(ExtractedJob(
                                title=title,
                                company=company_name,
                                location=loc or "Remote",
                                remote_type=normalize_remote_type(f"{workplace_type} {loc} {description_md[:300]}"),
                                employment_type=categories.get("commitment"),
                                salary_min=min_sal,
                                salary_max=max_sal,
                                salary_currency=curr,
                                salary_raw=raw_sal,
                                description_markdown=description_md,
                                apply_url=apply_url,
                                external_job_id=job_id,
                                confidence_score=0.98,
                                extracted_metadata={
                                    "ats": "lever",
                                    "company_token": token,
                                    "team": categories.get("team"),
                                    "department": categories.get("department"),
                                    "created_at": item.get("createdAt"),
                                }
                            ))
                        if results:
                            if job_limit and job_limit > 0:
                                return results[:job_limit]
                            return results
            except Exception:
                pass

        # HTML parsing fallback
        async with await self.get_http_client() as client:
            resp = await client.get(url)
            resp.raise_for_status()
            html = resp.text

        soup = BeautifulSoup(html, "html.parser")
        results = []
        postings = soup.select(".posting")
        company = (token or "Lever Company").title()

        for el in postings:
            title_el = el.select_one("h5[data-qa='posting-name'], .posting-title h5")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            link_el = el.select_one("a.posting-title, a.posting-btn-submit, a")
            apply_url = link_el.get("href", "") if link_el else url
            
            loc_el = el.select_one(".posting-categories .location, .sort-by-location")
            location = loc_el.get_text(strip=True) if loc_el else "Remote"
            
            results.append(ExtractedJob(
                title=title,
                company=company,
                location=location,
                remote_type=normalize_remote_type(location),
                apply_url=apply_url,
                confidence_score=0.88,
                extracted_metadata={"ats": "lever_html"}
            ))

        if job_limit and job_limit > 0:
            return results[:job_limit]
        return results

    async def test_connection(self, url: str) -> bool:
        try:
            jobs = await self.scrape(url)
            return len(jobs) > 0
        except Exception:
            return False
