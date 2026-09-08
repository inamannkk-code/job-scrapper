import re
from typing import Any, List, Optional
import httpx
from bs4 import BeautifulSoup
from app.scrapers.base import BaseScraper, ExtractedJob
from app.scrapers.normalizer import clean_html_to_markdown, normalize_remote_type, normalize_salary


class GreenhouseScraper(BaseScraper):
    """
    Adapter for Greenhouse Job Boards.
    Utilizes official Greenhouse REST API (boards-api.greenhouse.io) when token is present,
    or parses Greenhouse HTML boards.
    """

    def extract_token(self, url: str) -> Optional[str]:
        # Examples: boards.greenhouse.io/stripe, job-boards.greenhouse.io/figma, boards.greenhouse.io/embed/job_board?for=stripe
        m = re.search(r'greenhouse\.io/(?:embed/job_board\?for=)?([^/?#]+)', url, re.IGNORECASE)
        if m:
            token = m.group(1).replace('embed/job_board?for=', '')
            return token.strip()
        # Path token fallback e.g. /stripe/jobs
        parts = [p for p in url.split('/') if p and not p.startswith('http') and 'greenhouse' not in p]
        if parts:
            return parts[0]
        return None

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        token = self.extract_token(url)
        
        if token:
            # Try official Greenhouse JSON API first
            api_url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
            try:
                async with await self.get_http_client() as client:
                    resp = await client.get(api_url)
                    if resp.status_code == 200:
                        data = resp.json()
                        jobs_list = data.get("jobs", [])
                        results = []
                        company_name = token.replace("-", " ").title()
                        
                        for item in jobs_list:
                            title = item.get("title", "").strip()
                            if not title:
                                continue
                            
                            job_id = str(item.get("id", ""))
                            loc = item.get("location", {}).get("name", "") if isinstance(item.get("location"), dict) else str(item.get("location") or "")
                            apply_url = item.get("absolute_url") or f"https://boards.greenhouse.io/{token}/jobs/{job_id}"
                            content_html = item.get("content", "")
                            description_md = clean_html_to_markdown(content_html)
                            
                            # Parse salary if present in metadata or description
                            min_sal, max_sal, curr, raw_sal = normalize_salary(description_md)
                            
                            results.append(ExtractedJob(
                                title=title,
                                company=company_name,
                                location=loc or "Remote",
                                remote_type=normalize_remote_type(loc + " " + description_md[:500]),
                                salary_min=min_sal,
                                salary_max=max_sal,
                                salary_currency=curr,
                                salary_raw=raw_sal,
                                description_markdown=description_md,
                                apply_url=apply_url,
                                external_job_id=job_id,
                                confidence_score=0.98,
                                extracted_metadata={
                                    "ats": "greenhouse",
                                    "board_token": token,
                                    "departments": item.get("departments", []),
                                    "offices": item.get("offices", []),
                                    "updated_at": item.get("updated_at"),
                                }
                            ))
                        if results:
                            if job_limit and job_limit > 0:
                                return results[:job_limit]
                            return results
            except Exception:
                pass  # Fallback to HTML scraping

        # HTML parsing fallback
        async with await self.get_http_client() as client:
            resp = await client.get(url)
            resp.raise_for_status()
            html = resp.text

        soup = BeautifulSoup(html, "html.parser")
        results = []
        company_header = soup.find("h1") or soup.find("meta", property="og:title")
        company = company_header.get_text(strip=True) if company_header else (token or "Greenhouse Company").title()

        job_elements = soup.select(".opening, [data-department], .job-board-opening, div[class*='job-post']")
        for el in job_elements:
            link = el.find("a")
            if not link:
                continue
            title = link.get_text(strip=True)
            apply_url = link.get("href", "")
            if apply_url and not apply_url.startswith("http"):
                apply_url = f"https://boards.greenhouse.io{apply_url}"
            
            loc_el = el.select_one(".location, span[class*='location']")
            location = loc_el.get_text(strip=True) if loc_el else "Remote"
            
            results.append(ExtractedJob(
                title=title,
                company=company,
                location=location,
                remote_type=normalize_remote_type(location),
                apply_url=apply_url or url,
                confidence_score=0.88,
                extracted_metadata={"ats": "greenhouse_html"}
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
