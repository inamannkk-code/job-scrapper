import asyncio
import re
from typing import Any, List, Optional
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from app.scrapers.base import (
    BaseScraper,
    DEFAULT_USER_AGENT,
    DEFAULT_VIEWPORT,
    ExtractedJob,
    PLAYWRIGHT_LAUNCH_ARGS,
    get_stealth_headers,
)
from app.scrapers.normalizer import (
    clean_html_to_markdown,
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
    normalize_salary,
)


class HashSpaScraper(BaseScraper):
    """
    Scraper for Client-Side Hash-Routed SPAs (e.g. Kassen.ca/job-results#).
    Uses hash-navigation awareness and dynamic selector hydration (.job-result-item, .job-row, .card).
    """

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        parsed = urlparse(url)
        base_host = f"{parsed.scheme}://{parsed.netloc}"
        default_company = parsed.netloc.replace("www.", "").split(".")[0].title()

        jobs: List[ExtractedJob] = []

        # Try Playwright hash hydration first
        html = await self._scrape_with_playwright_hash(url)

        # Fallback to fast HTTP if Playwright is unavailable
        if not html:
            try:
                async with await self.get_http_client() as client:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        html = resp.text
            except Exception:
                pass

        if not html:
            return []

        soup = BeautifulSoup(html, "html.parser")
        return self._extract_jobs_from_dom(soup, url, base_host, default_company, job_limit=job_limit)

    async def _scrape_with_playwright_hash(self, url: str) -> Optional[str]:
        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=True,
                    args=PLAYWRIGHT_LAUNCH_ARGS,
                )
                context = await browser.new_context(
                    viewport=DEFAULT_VIEWPORT,
                    user_agent=DEFAULT_USER_AGENT,
                )
                page = await context.new_page()
                
                # Navigate to the hash route
                await page.goto(url, wait_until="networkidle", timeout=25000)

                # Wait for SPA card selectors to hydrate
                try:
                    await page.wait_for_selector(
                        ".job-result-item, .job-row, .card, .job-item, tr[data-job], a[href*='job']",
                        timeout=8000
                    )
                except Exception:
                    pass

                # Extra short pause for animation/rendering
                await asyncio.sleep(1.5)

                content = await page.content()
                await browser.close()
                return content
        except Exception:
            return None

    def _extract_jobs_from_dom(
        self, soup: BeautifulSoup, page_url: str, base_host: str, default_company: str, job_limit: Optional[int] = None
    ) -> List[ExtractedJob]:
        jobs: List[ExtractedJob] = []

        # Target card selectors common in hash SPAs
        cards = soup.select(
            ".resultsContainer, .job-result-item, .job-row, .card, .job-item, .posting, li[class*='job']"
        )
        if not cards:
            cards = soup.select("a[href*='job-details'], a[href*='job'], a[href*='career'], a[href*='position']")

        seen_urls = set()

        for card in cards:
            title_el = card.select_one(".jobResultTitle, h2, h3, h4, .job-title, .title, .position-title")
            if not title_el and card.name == "a":
                title_el = card
            elif not title_el:
                title_el = card.select_one("a")

            if not title_el:
                continue

            title = title_el.get_text(strip=True)
            if not title or len(title) < 3 or title.lower() in ["jobs", "share job", "apply now", "read more", "login", "register"]:
                continue

            # Link - prioritize real job permalinks and avoid mailto:
            real_link = card.find("a", href=lambda h: h and not h.startswith("mailto:") and any(k in h for k in ["/job-details/", "/job/", "/jobs/", "/position/"]))
            if not real_link:
                real_link = card if (card.name == "a" and not (card.get("href", "").startswith("mailto:"))) else card.select_one("a[href]:not([href^='mailto:'])")
            
            href = real_link.get("href", "") if real_link else ""
            apply_url = urljoin(page_url, href) if href else page_url

            if apply_url in seen_urls:
                continue
            seen_urls.add(apply_url)

            # Company
            comp_el = card.select_one(".company, .employer, .org, span[class*='company']")
            company = comp_el.get_text(strip=True) if comp_el else default_company

            # Location
            card_text = card.get_text(separator=" | ", strip=True)
            loc_el = card.select_one(".location, .city, span[class*='location']")
            loc_str = loc_el.get_text(strip=True) if loc_el else ""
            if not loc_str:
                # Extract location from card text like "... | Tillsonburg, Ontario | ..."
                loc_match = re.search(r"\|\s*([A-Za-z\s]+,\s*(?:Ontario|British Columbia|Alberta|Quebec|ON|BC|AB|QC|[A-Z]{2}))\s*\|", card_text)
                loc_str = loc_match.group(1).strip() if loc_match else "Remote"

            country, state, city = normalize_location(loc_str)

            # Salary
            sal_el = card.select_one(".salary, .compensation, .pay, span[class*='salary']")
            sal_str = sal_el.get_text(strip=True) if sal_el else ""
            if not sal_str:
                sal_match = re.search(r"(\$[0-9,]+(?:\s*-\s*\$[0-9,]+)?)", card_text)
                sal_str = sal_match.group(1) if sal_match else ""

            sal_min, sal_max, curr, sal_raw = normalize_salary(sal_str)

            desc_md = f"### {title}\n\n**Company:** {company}\n**Location:** {loc_str}\n"
            if sal_raw:
                desc_md += f"**Compensation:** {sal_raw}\n"
            desc_md += f"\n**Job Details & Overview:**\n{card_text}\n\nApply directly at {apply_url}"

            jobs.append(
                ExtractedJob(
                    title=title,
                    company=company,
                    location=loc_str,
                    country=country,
                    state=state,
                    city=city,
                    remote_type=normalize_remote_type(f"{title} {card_text}"),
                    employment_type=normalize_employment_type(card_text),
                    experience_level=normalize_experience_level(title),
                    salary_min=sal_min,
                    salary_max=sal_max,
                    salary_currency=curr,
                    salary_raw=sal_raw,
                    description_markdown=desc_md,
                    apply_url=apply_url,
                    confidence_score=0.92,
                    extracted_metadata={"source_framework": "hash_spa"},
                )
            )

        if job_limit and job_limit > 0:
            return jobs[:job_limit]
        return jobs

    async def test_connection(self, url: str) -> bool:
        jobs = await self.scrape(url)
        return len(jobs) > 0
