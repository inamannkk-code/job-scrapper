import asyncio
import re
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
import httpx
from app.scrapers.base import (
    BaseScraper,
    DEFAULT_USER_AGENT,
    DEFAULT_VIEWPORT,
    ExtractedJob,
    PLAYWRIGHT_LAUNCH_ARGS,
    get_stealth_headers,
)
from app.scrapers.normalizer import (
    clean_extracted_title,
    clean_html_to_markdown,
    extract_clean_description,
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
    normalize_salary,
    parse_workplace_and_location,
)


class EazeRecruitScraper(BaseScraper):
    """
    Scraper for EazeRecruit & Enterprise ATS platforms:
    Stage 1: Dynamic Playwright Harvester that handles client hydration and redirects.
    Stage 2: High-Fidelity Deep Detail Extractor parsing Job Code, Working Shift,
             Experience, Timing, Salary, Skills, and Apply Actions.
    """

    CANDIDATE_PATHS = [
        "/",
        "/jobs",
        "/job-list",
        "/careers",
        "/portal",
        "/openings",
        "/api/jobs",
    ]

    async def scrape(self, url: str, job_limit: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        await self.polite_delay()
        parsed = urlparse(url)
        base_host = f"{parsed.scheme}://{parsed.netloc}"
        company_name = parsed.netloc.split(".")[0].title()

        # Step 1: Discover job listing links via Playwright with stealth parameters
        discovered_urls, card_summaries = await self._discover_jobs_playwright(url, base_host)

        # Step 2: If Playwright found zero links, fallback to HTTP probe across candidate paths
        if not discovered_urls:
            discovered_urls, card_summaries = await self._discover_jobs_http(url, base_host)

        if not discovered_urls:
            return []

        # Step 3: Deep detail extraction across all discovered unique job positions
        sem = asyncio.Semaphore(5)
        headers = get_stealth_headers()
        max_jobs = job_limit if (job_limit and job_limit > 0) else 500
        async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=15.0) as client:
            tasks = [
                self._fetch_and_parse_detail(client, j_url, card_summaries.get(j_url, {}), sem, base_host, company_name)
                for j_url in discovered_urls[:max_jobs]
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        extracted_jobs: List[ExtractedJob] = []
        for r in results:
            if isinstance(r, ExtractedJob):
                extracted_jobs.append(r)

        return extracted_jobs

    async def _discover_jobs_playwright(self, start_url: str, base_host: str) -> tuple[List[str], Dict[str, Dict[str, Any]]]:
        """Uses Playwright to render JavaScript, dismiss cookie overlays, and harvest job cards across all pages."""
        discovered_urls: List[str] = []
        card_summaries: Dict[str, Dict[str, Any]] = {}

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

                # Target root and candidate URLs
                target_urls = [start_url]
                if start_url.rstrip("/") != base_host.rstrip("/"):
                    target_urls.append(base_host + "/")
                target_urls.extend([urljoin(base_host, path) for path in ["/jobs", "/job-list"]])

                for target in target_urls:
                    try:
                        await page.goto(target, wait_until="networkidle", timeout=25000)
                    except Exception:
                        try:
                            await page.goto(target, wait_until="domcontentloaded", timeout=20000)
                        except Exception:
                            continue

                    # Dismiss any cookie / modal overlay
                    try:
                        accept_btn = page.locator("button:has-text('Accept'), button:has-text('OK'), .cookie-consent-accept").first
                        if await accept_btn.count() and await accept_btn.is_visible():
                            await accept_btn.click()
                    except Exception:
                        pass

                    # Paginate through all available pages
                    for page_num in range(1, 35):
                        try:
                            content = await page.content()
                            soup = BeautifulSoup(content, "html.parser")
                            urls, summaries = self._extract_links_from_soup(soup, page.url, base_host)
                            
                            new_count = 0
                            for u in urls:
                                if u not in discovered_urls:
                                    discovered_urls.append(u)
                                    new_count += 1
                            card_summaries.update(summaries)

                            # Find and click next page
                            next_btn = page.locator('.pagination a.page-link[aria-label="Next"], .pagination li.next a, a.page-link:has-text("»"), a.page-link:has-text(">")').first
                            if not await next_btn.count() or not await next_btn.is_visible():
                                next_btn = page.locator(f'.pagination a.page-link:has-text("{page_num + 1}")').first
                            
                            if await next_btn.count() and await next_btn.is_visible() and not await next_btn.is_disabled():
                                await next_btn.click()
                                await asyncio.sleep(1.2)
                            else:
                                break
                        except Exception:
                            break

                    if len(discovered_urls) >= 5:
                        break

                await browser.close()
        except Exception:
            pass

        return discovered_urls, card_summaries

    def _extract_links_from_soup(
        self, soup: BeautifulSoup, current_url: str, base_host: str
    ) -> tuple[List[str], Dict[str, Dict[str, Any]]]:
        """Extracts job links and basic card metadata from parsed HTML soup."""
        discovered_urls: List[str] = []
        card_summaries: Dict[str, Dict[str, Any]] = {}

        # 1. Look for job cards, table rows, and listing items
        elements = soup.select(
            "table tbody tr, .job-listing, .job-item, .job-card, .career-item, div[data-job-id], .card, article"
        )
        for el in elements:
            link_el = el.select_one(
                "a[href*='/job/'], a[href*='/jobs/'], a[href*='/career/'], a[href*='/position/'], a[href]"
            )
            if not link_el or not link_el.get("href"):
                continue
            href = link_el["href"].strip()
            if not href or href == "#" or href.startswith("javascript:"):
                continue
            full_job_url = urljoin(current_url, href)

            title_el = el.select_one("h2, h3, h4, .job-title, .title, a") or link_el
            title = title_el.get_text(strip=True) if title_el else ""

            loc_el = el.select_one(".location, .job-location, .city, td:nth-child(2), td:nth-child(3)")
            loc = loc_el.get_text(strip=True) if loc_el else "Remote"

            if full_job_url not in discovered_urls and len(title) > 2 and "login" not in title.lower():
                discovered_urls.append(full_job_url)
                card_summaries[full_job_url] = {"title": title, "location": loc}

        # 2. Look for explicit matching anchor links across the entire DOM
        for a in soup.select("a[href*='/job/'], a[href*='/jobs/'], a[href*='/career/'], a[href*='/openings/']"):
            href = a.get("href", "").strip()
            if not href or href == "#" or href.startswith("javascript:"):
                continue
            full_job_url = urljoin(current_url, href)
            parsed_j = urlparse(full_job_url)
            path = parsed_j.path.rstrip("/")
            if re.search(r"/(?:job|jobs|career|careers|position|positions)/[a-zA-Z0-9\-_]+(?:/\d+)?$", path, re.IGNORECASE):
                if full_job_url not in discovered_urls and "login" not in path.lower() and "admin" not in path.lower():
                    title = a.get_text(strip=True) or "Job Opening"
                    discovered_urls.append(full_job_url)
                    if full_job_url not in card_summaries:
                        card_summaries[full_job_url] = {"title": title, "location": "Remote"}

        return discovered_urls, card_summaries

    async def _discover_jobs_http(
        self, start_url: str, base_host: str
    ) -> tuple[List[str], Dict[str, Dict[str, Any]]]:
        """Probes standard candidate paths over HTTP when Playwright is unavailable or returns empty."""
        headers = get_stealth_headers()
        discovered_urls: List[str] = []
        card_summaries: Dict[str, Dict[str, Any]] = {}

        candidate_urls = [start_url]
        for path in self.CANDIDATE_PATHS:
            c_url = urljoin(base_host, path)
            if c_url not in candidate_urls:
                candidate_urls.append(c_url)

        async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=12.0) as client:
            for target in candidate_urls:
                try:
                    resp = await client.get(target)
                    if resp.status_code == 200:
                        soup = BeautifulSoup(resp.text, "html.parser")
                        urls, summaries = self._extract_links_from_soup(soup, str(resp.url), base_host)
                        for u in urls:
                            if u not in discovered_urls:
                                discovered_urls.append(u)
                        card_summaries.update(summaries)
                        if len(discovered_urls) >= 3:
                            break
                except Exception:
                    continue

        return discovered_urls, card_summaries

    async def _fetch_and_parse_detail(
        self,
        client: httpx.AsyncClient,
        detail_url: str,
        summary: Dict[str, Any],
        sem: asyncio.Semaphore,
        base_host: str,
        default_company: str,
    ) -> Optional[ExtractedJob]:
        async with sem:
            soup = None
            raw_html = ""
            try:
                resp = await client.get(detail_url)
                if resp.status_code == 200:
                    raw_html = resp.text
                    soup = BeautifulSoup(raw_html, "html.parser")
            except Exception:
                pass

            title = summary.get("title", "").strip()
            if soup:
                # Check for high-priority headings
                for heading in soup.select("h1, h2, h3, h4, .job-title, .title"):
                    h_txt = heading.get_text(strip=True)
                    if h_txt and len(h_txt) > 3 and not any(k in h_txt.lower() for k in ["job detail", "apply", "login", "eazerecruit", "home", "search"]):
                        title = h_txt
                        break
                # Fallback to page title tag
                if (not title or len(title) < 3) and soup.title and soup.title.string:
                    raw_title = soup.title.string.strip()
                    clean_t = re.split(r"\s*[-|–—]\s*", raw_title)[0].strip()
                    if len(clean_t) > 3 and not any(k in clean_t.lower() for k in ["login", "eazerecruit", "jobs"]):
                        title = clean_t

            # Fallback to URL path slug if still empty or purely numeric
            if not title or len(title) < 2 or title.isdigit() or "login" in title.lower():
                parts = [
                    p for p in urlparse(detail_url).path.strip("/").split("/")
                    if p and not p.isdigit() and p.lower() not in ["job", "jobs", "career", "careers", "position", "positions"]
                ]
                if parts:
                    title = parts[-1].replace("-", " ").title()

            # Clean title
            title = clean_extracted_title(title)

            full_text = soup.get_text("\n") if soup else ""

            # Workplace & Location parsing
            remote_type_str, parsed_loc = parse_workplace_and_location(full_text)
            location = parsed_loc if parsed_loc and parsed_loc != "India" else (summary.get("location") or parsed_loc or "Mumbai, India")

            # Regex field extraction
            job_code_match = re.search(r"Code\s*:\s*([A-Za-z0-9_\-]+)", full_text, re.I)
            external_job_id = job_code_match.group(1).strip() if job_code_match else None

            exp_match = re.search(r"Experience\s*:\s*([^\n]+)", full_text, re.I)
            exp_raw = exp_match.group(1).strip() if exp_match else ""

            shift_match = re.search(r"(?:Working\s+Shift|Shift)\s*:\s*([^\n]+)", full_text, re.I)
            shift_raw = shift_match.group(1).strip() if shift_match else ""
            if shift_raw:
                if "remote" in shift_raw.lower() and "onsite" not in shift_raw.lower() and "on-site" not in shift_raw.lower():
                    remote_type_str = "REMOTE"
                elif "hybrid" in shift_raw.lower():
                    remote_type_str = "HYBRID"
                elif "onsite" in shift_raw.lower() or "on-site" in shift_raw.lower():
                    remote_type_str = "ONSITE"

            timing_match = re.search(r"Timing\s*:\s*([^\n]+)", full_text, re.I)
            timing_raw = timing_match.group(1).strip() if timing_match else ""

            salary_match = re.search(r"Salary\s*:\s*([^\n]+)", full_text, re.I)
            salary_raw = salary_match.group(1).strip() if salary_match else None

            skills_match = re.search(r"Skills\s*:\s*([^\n]+)", full_text, re.I)
            skills_raw = skills_match.group(1).strip() if skills_match else ""

            # Apply URL & Action detection
            apply_url = detail_url
            if soup:
                form = soup.select_one("form[action*='apply'], form#application-form")
                if form and form.get("action"):
                    apply_url = urljoin(detail_url, form["action"])
                else:
                    for a in soup.select("a[href*='apply'], a.btn-apply, a.btn, a"):
                        href = a.get("href", "").strip()
                        text = a.get_text(strip=True).lower()
                        if "apply" in text or "apply" in href.lower():
                            if href and href != "#" and not href.startswith("javascript:"):
                                apply_url = urljoin(detail_url, href)
                                break

            # Description Markdown strictly scoped
            desc_md = extract_clean_description(soup) if soup else ""
            if not desc_md or len(desc_md) < 20:
                desc_md = f"### {title}\n\n**Location:** {location}\n**Experience:** {exp_raw}\n**Shift:** {shift_raw}\n\nApply directly on {default_company} career portal."

            country, state, city = normalize_location(location)
            sal_min, sal_max, curr, sal_cleaned = normalize_salary(salary_raw)

            return ExtractedJob(
                title=title,
                company=default_company,
                location=location,
                country=country,
                state=state,
                city=city,
                remote_type=remote_type_str,
                employment_type=normalize_employment_type(f"{shift_raw} {timing_raw}"),
                experience_level=normalize_experience_level(f"{title} {exp_raw}"),
                salary_min=sal_min,
                salary_max=sal_max,
                salary_currency=curr,
                salary_raw=sal_cleaned,
                description_markdown=desc_md,
                apply_url=apply_url,
                external_job_id=external_job_id,
                confidence_score=0.96,
                extracted_metadata={
                    "ats": "eazerecruit",
                    "job_code": external_job_id,
                    "shift": shift_raw,
                    "timing": timing_raw,
                    "skills": [s.strip() for s in skills_raw.split(",") if s.strip()] if skills_raw else [],
                },
            )

    def _parse_json_job(self, item: dict, base_host: str, default_company: str) -> Optional[ExtractedJob]:
        title = item.get("title") or item.get("job_title") or item.get("position")
        if not title:
            return None

        job_id = str(item.get("id") or item.get("job_id") or item.get("req_id") or item.get("code") or "")
        loc = item.get("location") or item.get("city") or "Remote"
        dept = item.get("department") or ""
        desc = item.get("description") or item.get("job_description") or f"### {title}\n\nApply via EazeRecruit portal."
        apply_url = item.get("apply_url") or item.get("url") or (f"{base_host}/jobs/{job_id}" if job_id else base_host)

        country, state, city = normalize_location(loc)
        sal_min, sal_max, curr, sal_raw = normalize_salary(item.get("salary") or "")

        return ExtractedJob(
            title=title,
            company=item.get("company") or default_company,
            location=loc,
            country=country,
            state=state,
            city=city,
            remote_type=normalize_remote_type(f"{title} {loc}"),
            employment_type=normalize_employment_type(item.get("employment_type") or item.get("type") or ""),
            experience_level=normalize_experience_level(f"{title} {item.get('experience', '')}"),
            salary_min=sal_min,
            salary_max=sal_max,
            salary_currency=curr,
            salary_raw=sal_raw,
            description_markdown=clean_html_to_markdown(desc),
            apply_url=apply_url,
            external_job_id=job_id or None,
            confidence_score=0.95,
            extracted_metadata={"ats": "eazerecruit", "department": dept},
        )

    def _parse_dom_jobs(self, soup: BeautifulSoup, page_url: str, base_host: str, default_company: str) -> List[ExtractedJob]:
        jobs: List[ExtractedJob] = []
        cards = soup.select(".job-card, .job-item, .job-listing, .career-item, tr.job-row, div[data-job-id]")
        if not cards:
            cards = soup.select("a[href*='/jobs/'], a[href*='/careers/'], a[href*='/position/'], a[href*='/job/']")

        for card in cards:
            title_el = card.select_one("h2, h3, h4, .job-title, .title, a") if card.name != "a" else card
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            if not title or len(title) < 3 or "login" in title.lower():
                continue

            link_el = card if card.name == "a" else card.select_one("a[href]")
            href = link_el.get("href", "") if link_el else ""
            apply_url = urljoin(page_url, href) if href else page_url

            loc_el = card.select_one(".location, .job-location, .city, span[class*='location']")
            loc_str = loc_el.get_text(strip=True) if loc_el else "Remote"

            country, state, city = normalize_location(loc_str)

            jobs.append(
                ExtractedJob(
                    title=title,
                    company=default_company,
                    location=loc_str,
                    country=country,
                    state=state,
                    city=city,
                    remote_type=normalize_remote_type(f"{title} {loc_str}"),
                    employment_type=normalize_employment_type("Full Time"),
                    experience_level=normalize_experience_level(title),
                    description_markdown=f"### {title}\n\nApply via EazeRecruit portal.",
                    apply_url=apply_url,
                    confidence_score=0.90,
                    extracted_metadata={"ats": "eazerecruit"},
                )
            )

        return jobs

    async def test_connection(self, url: str) -> bool:
        jobs = await self.scrape(url)
        return len(jobs) > 0
