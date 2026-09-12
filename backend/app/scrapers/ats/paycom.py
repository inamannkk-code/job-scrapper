import asyncio
import logging
import re
from typing import Optional, Any, List
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from app.scrapers.base import BaseScraper, ExtractedJob, PLAYWRIGHT_LAUNCH_ARGS, DEFAULT_USER_AGENT
from app.scrapers.normalizer import (
    clean_html_to_markdown,
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
)

logger = logging.getLogger(__name__)


class PaycomScraper(BaseScraper):
    """
    Scraper for Paycom ATS career portals.
    Handles portal URLs: https://www.paycomonline.net/v4/ats/web.php/portal/{PORTAL_ID}/career-page
    Uses Playwright network response interception to capture structured jobs and descriptions.
    """

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        max_jobs = job_limit if job_limit and job_limit > 0 else 25

        match = re.search(r"/portal/([A-Za-z0-9]+)", url)
        portal_id = match.group(1) if match else ""

        jobs: List[ExtractedJob] = []
        captured_previews: List[dict] = []
        company_name = "Paycom Employer"

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True, args=PLAYWRIGHT_LAUNCH_ARGS)
                context = await browser.new_context(user_agent=DEFAULT_USER_AGENT)
                page = await context.new_page()

                async def on_response(response):
                    nonlocal company_name
                    try:
                        resp_url = response.url
                        if "company-name" in resp_url:
                            data = await response.json()
                            if data.get("companyName"):
                                company_name = data["companyName"]
                        elif "job-posting-previews/search" in resp_url:
                            data = await response.json()
                            previews = data.get("jobPostingPreviews", [])
                            if previews:
                                for item in previews:
                                    if item not in captured_previews:
                                        captured_previews.append(item)
                    except Exception:
                        pass

                page.on("response", on_response)
                await page.goto(url, wait_until="networkidle", timeout=35000)
                await page.wait_for_timeout(2000)

                # Paginate if more jobs needed
                attempts = 0
                while len(captured_previews) < max_jobs and attempts < 4:
                    attempts += 1
                    next_btn = await page.query_selector("button:has-text('Next'), [aria-label*='Next' i], li.next a, button.next")
                    if next_btn and await next_btn.is_visible():
                        await next_btn.click()
                        await page.wait_for_timeout(2500)
                    else:
                        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        await page.wait_for_timeout(2000)

                await browser.close()

            # Format captured jobs into ExtractedJob objects
            for item in captured_previews:
                title = item.get("jobTitle") or "Untitled Position"
                job_id = item.get("jobId")
                loc_str = item.get("locations") or "Remote"
                desc_raw = item.get("description") or ""
                desc_md = clean_html_to_markdown(desc_raw) if desc_raw else f"### {title}\n\nApply via Paycom ATS portal."
                pos_type = item.get("positionType") or ""
                remote_type = item.get("remoteType") or ""
                country, state, city = normalize_location(loc_str)
                apply_url = f"{url}#jobId={job_id}" if job_id else url

                jobs.append(
                    ExtractedJob(
                        title=title,
                        company=company_name,
                        location=loc_str,
                        country=country,
                        state=state,
                        city=city,
                        remote_type=normalize_remote_type(f"{remote_type} {title} {loc_str}"),
                        employment_type=normalize_employment_type(pos_type),
                        experience_level=normalize_experience_level(f"{title} {pos_type}"),
                        description_markdown=desc_md,
                        apply_url=apply_url,
                        external_job_id=str(job_id) if job_id else None,
                        confidence_score=0.98,
                        extracted_metadata={"ats": "paycom", "portal_id": portal_id, "position_type": pos_type},
                    )
                )
        except Exception as e:
            logger.warning(f"Paycom scraping error for {url}: {e}")
            return []

        if job_limit and job_limit > 0:
            return jobs[:job_limit]
        return jobs

    async def test_connection(self, url: str) -> bool:
        jobs = await self.scrape(url, job_limit=1)
        return len(jobs) > 0
