import asyncio
import re
from typing import Any, List, Optional
from urllib.parse import parse_qs, urlencode, urljoin, urlparse, urlunparse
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

TRACKING_PARAMS = {
    "gad_campaignid",
    "gad_source",
    "gclid",
    "utm_content",
    "utm_medium",
    "utm_source",
    "utm_campaign",
    "utm_term",
    "fbclid",
    "_ga",
    "mc_eid",
    "ref",
}


def sanitize_job_url(url: str) -> str:
    """Strips ad-tech and tracking query parameters from target job URLs."""
    if not url:
        return ""
    try:
        parsed = urlparse(url)
        query_params = parse_qs(parsed.query, keep_blank_values=True)
        filtered_params = {k: v for k, v in query_params.items() if k.lower() not in TRACKING_PARAMS}
        new_query = urlencode(filtered_params, doseq=True)
        return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, parsed.fragment))
    except Exception:
        return url


class AggregatorScraper(BaseScraper):
    """
    Scraper for Staffing Agencies & Job Aggregators (e.g. Jooble, Randstad, JobLeads).
    Sanitizes ad-tech tracking parameters and extracts structured job cards with stealth browser handling.
    """

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        clean_url = sanitize_job_url(url)
        parsed = urlparse(clean_url)

        # Delegate to specialized high-fidelity engines when applicable
        if "jobleads.com" in parsed.netloc.lower():
            from app.scrapers.aggregators.jobleads import JobLeadsScraper
            return await JobLeadsScraper(rate_limit_delay=self.rate_limit_delay).scrape(url, job_limit=job_limit, **kwargs)

        if "financejobs.net" in parsed.netloc.lower():
            from app.scrapers.aggregators.financejobs import FinanceJobsScraper
            return await FinanceJobsScraper(rate_limit_delay=self.rate_limit_delay).scrape(url, job_limit=job_limit, **kwargs)

        await self.polite_delay()
        base_host = f"{parsed.scheme}://{parsed.netloc}"
        aggregator_name = parsed.netloc.replace("www.", "").split(".")[0].title()

        html = ""

        # Step 1: Try stealth HTTP client first
        try:
            async with await self.get_http_client() as client:
                resp = await client.get(clean_url)
                if resp.status_code == 200:
                    html = resp.text
        except Exception:
            pass

        # Step 2: If blocked or zero cards, use stealth Playwright context
        soup = BeautifulSoup(html, "html.parser") if html else None
        if not soup or len(soup.select("article, .job-item, .card, a[href*='job']")) < 2:
            pw_html = await self._scrape_stealth_playwright(clean_url)
            if pw_html:
                html = pw_html
                soup = BeautifulSoup(html, "html.parser")

        if not soup:
            return []

        return self._extract_aggregator_cards(soup, clean_url, base_host, aggregator_name, job_limit=job_limit)

    async def _scrape_stealth_playwright(self, url: str) -> Optional[str]:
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
                    locale="en-US",
                )
                page = await context.new_page()

                # Remove navigator.webdriver flag
                await page.add_init_script("delete Object.getPrototypeOf(navigator).webdriver")

                await page.goto(url, wait_until="domcontentloaded", timeout=25000)
                await asyncio.sleep(2.0)

                content = await page.content()
                await browser.close()
                return content
        except Exception:
            return None

    def _extract_aggregator_cards(
        self, soup: BeautifulSoup, page_url: str, base_host: str, aggregator_name: str, job_limit: Optional[int] = None
    ) -> List[ExtractedJob]:
        jobs: List[ExtractedJob] = []

        # Aggregator card selectors (Jooble, Randstad, JobLeads, etc.)
        cards = soup.select(
            'article[data-test-name*="jobCard"], article[class*="job"], .cards__item, .job-item, .job_card, div[data-job-id]'
        )
        if not cards:
            cards = soup.select(".card, tr.job-row, li[class*='job']")

        for card in cards:
            title_el = card.select_one('h2, h3, h4, a[data-test-name*="jobTitle"], .job-title, .title')
            if not title_el:
                title_el = card.select_one("a")

            if not title_el:
                continue

            title = title_el.get_text(strip=True)
            if not title or len(title) < 3 or "login" in title.lower():
                continue

            # Target URL
            link_el = card if card.name == "a" else card.select_one("a[href]")
            href = link_el.get("href", "") if link_el else ""
            raw_apply_url = urljoin(page_url, href) if href else page_url
            apply_url = sanitize_job_url(raw_apply_url)

            # Company / Client
            comp_el = card.select_one('.company, .employer, span[data-test-name*="company"], .company-name')
            company = comp_el.get_text(strip=True) if comp_el else aggregator_name

            # Location
            loc_el = card.select_one('.location, .city, span[data-test-name*="location"], .job-location')
            loc_str = loc_el.get_text(strip=True) if loc_el else "Remote"
            country, state, city = normalize_location(loc_str)

            # Salary
            sal_el = card.select_one('.salary, .compensation, .pay, span[data-test-name*="salary"]')
            sal_str = sal_el.get_text(strip=True) if sal_el else ""
            sal_min, sal_max, curr, sal_raw = normalize_salary(sal_str)

            # Description snippet
            snippet_el = card.select_one('.description, .snippet, .summary, p')
            desc = snippet_el.get_text(strip=True) if snippet_el else f"### {title}\n\nApply via {aggregator_name}."

            jobs.append(
                ExtractedJob(
                    title=title,
                    company=company,
                    location=loc_str,
                    country=country,
                    state=state,
                    city=city,
                    remote_type=normalize_remote_type(f"{title} {loc_str}"),
                    employment_type=normalize_employment_type("Full Time"),
                    experience_level=normalize_experience_level(title),
                    salary_min=sal_min,
                    salary_max=sal_max,
                    salary_currency=curr,
                    salary_raw=sal_raw,
                    description_markdown=clean_html_to_markdown(desc),
                    apply_url=apply_url,
                    confidence_score=0.92,
                    extracted_metadata={"archetype": "aggregator", "source": aggregator_name},
                )
            )

        if job_limit and job_limit > 0:
            return jobs[:job_limit]
        return jobs

    async def test_connection(self, url: str) -> bool:
        jobs = await self.scrape(url)
        return len(jobs) > 0
