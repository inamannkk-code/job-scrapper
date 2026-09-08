import re
from typing import Any, List, Optional
import httpx
from bs4 import BeautifulSoup
from app.scrapers.base import BaseScraper, ExtractedJob
from app.scrapers.normalizer import clean_html_to_markdown, normalize_remote_type, normalize_salary


class AshbyScraper(BaseScraper):
    """
    Adapter for Ashby Job Boards.
    Utilizes Ashby Public Posting API (api.ashbyhq.com/posting-api/job-board/{board_name}).
    """

    def extract_token(self, url: str) -> Optional[str]:
        # Examples: jobs.ashbyhq.com/linear, jobs.ashbyhq.com/ramp
        m = re.search(r'ashbyhq\.com/(?:posting-api/job-board/)?([^/?#]+)', url, re.IGNORECASE)
        if m:
            return m.group(1).strip()
        return None

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        token = self.extract_token(url)
        
        if token:
            api_url = f"https://api.ashbyhq.com/posting-api/job-board/{token}"
            try:
                async with await self.get_http_client() as client:
                    resp = await client.get(api_url)
                    if resp.status_code == 200:
                        data = resp.json()
                        job_list = data.get("jobs", [])
                        results = []
                        company_name = (data.get("organizationName") or token.replace("-", " ")).title()
                        
                        for item in job_list:
                            title = item.get("title", "").strip()
                            if not title:
                                continue
                            
                            job_id = str(item.get("id", ""))
                            loc = item.get("locationName", "") or item.get("location", "")
                            is_remote = item.get("isRemote", False)
                            apply_url = item.get("jobUrl") or item.get("applyUrl") or f"https://jobs.ashbyhq.com/{token}/{job_id}"
                            description_html = item.get("descriptionHtml", "") or item.get("descriptionPlain", "")
                            description_md = clean_html_to_markdown(description_html)
                            
                            # Compensation details
                            comp = item.get("compensation", {})
                            min_sal = comp.get("compensationTierSummary", {}).get("min") if isinstance(comp, dict) else None
                            max_sal = comp.get("compensationTierSummary", {}).get("max") if isinstance(comp, dict) else None
                            
                            if min_sal is None or max_sal is None:
                                p_min, p_max, p_curr, raw_comp = normalize_salary(description_md)
                                min_sal = min_sal or p_min
                                max_sal = max_sal or p_max
                                curr = p_curr
                                raw_sal = raw_comp
                            else:
                                curr = comp.get("currency", "USD") if isinstance(comp, dict) else "USD"
                                raw_sal = f"{min_sal} - {max_sal} {curr}"

                            remote_str = "REMOTE" if is_remote else normalize_remote_type(loc + " " + description_md[:300])

                            results.append(ExtractedJob(
                                title=title,
                                company=company_name,
                                location=loc or ("Remote" if is_remote else "Unknown"),
                                remote_type=remote_str,
                                employment_type=item.get("employmentType"),
                                salary_min=min_sal,
                                salary_max=max_sal,
                                salary_currency=curr,
                                salary_raw=raw_sal,
                                description_markdown=description_md,
                                apply_url=apply_url,
                                external_job_id=job_id,
                                confidence_score=0.98,
                                extracted_metadata={
                                    "ats": "ashby",
                                    "company_token": token,
                                    "department": item.get("departmentName"),
                                    "team": item.get("teamName"),
                                    "published_at": item.get("publishedAt"),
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
        company = (token or "Ashby Company").title()

        job_links = soup.select("a[href*='/jobs/'], a[href*='ashbyhq.com']")
        for link in job_links:
            title = link.get_text(strip=True)
            if not title or len(title) < 3 or "ashby" in title.lower():
                continue
            apply_url = link.get("href", "")
            if apply_url and not apply_url.startswith("http"):
                apply_url = f"https://jobs.ashbyhq.com{apply_url}"
            
            results.append(ExtractedJob(
                title=title,
                company=company,
                location="Remote",
                remote_type="REMOTE",
                apply_url=apply_url,
                confidence_score=0.85,
                extracted_metadata={"ats": "ashby_html"}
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
