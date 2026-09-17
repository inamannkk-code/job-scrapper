import asyncio
import hashlib
import json
import logging
import re
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from app.scrapers.base import BaseScraper, ExtractedJob
from app.scrapers.normalizer import (
    clean_extracted_title,
    clean_html_to_markdown,
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
)

logger = logging.getLogger(__name__)

BLOCKED_EXACT_PATHS = {
    "/",
    "/jobs",
    "/about",
    "/contact",
    "/privacy",
    "/terms",
    "/login",
    "/signin",
    "/register",
    "/signup",
    "/subscribe",
    "/pricing",
    "/post-a-job",
    "/hire",
}

PAYWALL_KEYWORDS = [
    "/subscribe",
    "/membership",
    "/pricing",
    "/checkout",
    "/cart",
    "/billing",
    "/upgrade",
    "/plans",
    "/login",
    "/signin",
    "/register",
    "/signup",
    "/account",
    "/auth",
]


def is_probable_job_url(url: str, text: str = "") -> bool:
    """Intelligently identifies if a link points to a single job posting rather than a category or utility page."""
    parsed = urlparse(url)
    path = parsed.path.rstrip("/").lower()

    if not path or path in BLOCKED_EXACT_PATHS:
        return False

    if any(pw in path for pw in PAYWALL_KEYWORDS):
        return False

    # Block category taxonomy paths (e.g. /remote-accountant-jobs, /category/tax)
    if path.endswith("-jobs") or any(cat in path for cat in ["/remote-", "/category/", "/tag/", "/browse-"]):
        return False

    segments = [s for s in path.split("/") if s]
    if len(segments) == 2 and segments[0] == "jobs":
        slug = segments[1]
        if slug in ["remote", "contract", "full-time", "part-time", "all", "search"] or slug.endswith("-jobs"):
            return False
        return True

    job_signals = ["/job/", "/jobs/", "/position/", "/career/", "/careers/"]
    if any(x in path for x in job_signals) and len(segments) >= 2 and not path.endswith("-jobs"):
        return True

    return False


def find_jobposting_jsonld(data: Any) -> Optional[Dict[str, Any]]:
    """Traverses JSON-LD data recursively to locate Schema.org JobPosting dictionaries."""
    if isinstance(data, dict):
        item_type = data.get("@type", "")
        if item_type == "JobPosting" or (isinstance(item_type, list) and "JobPosting" in item_type):
            return data
        if "@graph" in data and isinstance(data["@graph"], list):
            for item in data["@graph"]:
                found = find_jobposting_jsonld(item)
                if found:
                    return found
    elif isinstance(data, list):
        for item in data:
            found = find_jobposting_jsonld(item)
            if found:
                return found
    return None


def detect_protection(html: str, status_code: int = 200) -> str:
    """Identifies Cloudflare or Turnstile challenge interstitials."""
    if not html:
        return "none"
    html_lower = html.lower()
    if "<title>just a moment..." in html_lower or "<title>attention required!" in html_lower or "<title>verify you are human" in html_lower:
        return "cloudflare_turnstile"
    if 'id="challenge-form"' in html_lower or 'action="/?__cf_chl_' in html_lower or 'id="cf-please-wait"' in html_lower or 'id="challenge-running"' in html_lower:
        return "cloudflare_turnstile"
    if status_code in (403, 503) and ("challenges.cloudflare.com" in html_lower or "turnstile" in html_lower or "cf-ray" in html_lower):
        return "cloudflare_turnstile"
    return "none"


class FindRemoteAccountingJobsScraper(BaseScraper):
    """
    Dedicated Production Scraper for FindRemoteAccountingJobs.com:
    1. TLS Fingerprint Impersonation via curl_cffi to prevent datacenter IP 403 blocks.
    2. Multi-page pagination discovery without requiring rigid class selectors.
    3. Concurrency-limited (Semaphore 5) parallel job detail fetching.
    4. 3-Layer extraction fallback (JSON-LD JobPosting -> Semantic HTML -> DOM Heuristics).
    5. Clean Markdown description preservation, salary normalization, and paywall filtering.
    """

    def _fetch_html_sync(self, url: str) -> tuple[int, str]:
        """Synchronous HTTP fetch with Chrome 124 TLS cipher impersonation."""
        try:
            from curl_cffi import requests as cffi_requests
            resp = cffi_requests.get(url, impersonate="chrome124", timeout=15)
            return resp.status_code, resp.text
        except Exception as err:
            logger.warning("cffi_requests failed for %s: %s", url, err)
            return 0, ""

    async def _fetch_html(self, url: str) -> tuple[int, str]:
        """Runs curl_cffi fetch in thread pool to avoid blocking the asyncio event loop."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._fetch_html_sync, url)

    def extract_listing_urls(self, html: str, base_url: str) -> List[str]:
        """Collects candidate job permalinks from a listing page."""
        soup = BeautifulSoup(html, "html.parser")
        urls: List[str] = []

        # 1. Check Schema.org ItemList if embedded
        for script in soup.find_all("script", type="application/ld+json"):
            if not script.string or "ItemList" not in script.string:
                continue
            try:
                data = json.loads(script.string)
                items = data.get("itemListElement", []) if isinstance(data, dict) else []
                for it in items:
                    u = it.get("url")
                    if u:
                        full_u = urljoin(base_url, u)
                        if is_probable_job_url(full_u) and full_u not in urls:
                            urls.append(full_u)
            except Exception:
                pass

        # 2. Semantic anchor traversal (agnostic of specific container classes)
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            txt = a.get_text(" ", strip=True)
            full_href = urljoin(base_url, href)
            if is_probable_job_url(full_href, txt) and full_href not in urls:
                urls.append(full_href)

        return urls

    def extract_next_page(self, html: str, current_url: str) -> Optional[str]:
        """Locates the next pagination URL."""
        soup = BeautifulSoup(html, "html.parser")
        parsed = urlparse(current_url)

        # If on root domain or landing page, discover catalog link
        if parsed.path.rstrip("/") in ["", "/"]:
            for a in soup.find_all("a", href=True):
                h = a["href"].strip().lower()
                txt = a.get_text(" ", strip=True).lower()
                if h in ["/jobs", "/jobs/", "/browse-jobs", "/all-jobs"] or "browse all" in txt:
                    return urljoin(current_url, a["href"].strip())

        # Determine current page number
        curr_m = re.search(r'[?&]page=(\d+)', current_url)
        curr_p = int(curr_m.group(1)) if curr_m else 1

        # Priority 1: Check Next Page text or icon
        for a in soup.find_all("a", href=True):
            txt = a.get_text(" ", strip=True).lower()
            href = a["href"].strip()
            if txt in {"next", "next page", "›", "→", "next »"} or re.search(r'^\s*next\s*$', txt, re.I):
                return urljoin(current_url, href)

        # Priority 2: Check ?page=curr_p + 1 or numbered links
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            txt = a.get_text(" ", strip=True)
            if "?page=" in href or "&page=" in href:
                m = re.search(r'[?&]page=(\d+)', href)
                if m and int(m.group(1)) == curr_p + 1:
                    return urljoin(current_url, href)
            if txt.isdigit() and int(txt) == curr_p + 1:
                return urljoin(current_url, href)

        return None

    def extract_job_from_html(self, html: str, url: str, default_company: str = "Company Name Hidden") -> Optional[ExtractedJob]:
        """Extracts complete structured job fields from a detail page HTML."""
        soup = BeautifulSoup(html, "html.parser")
        structured = None

        # 1. Schema.org JSON-LD Extraction
        for script in soup.find_all("script", type="application/ld+json"):
            if not script.string or "JobPosting" not in script.string:
                continue
            try:
                data = json.loads(script.string)
                structured = find_jobposting_jsonld(data)
                if structured:
                    break
            except Exception:
                pass

        title = ""
        company = default_company
        location = "Remote"
        description_raw = ""
        salary_min = None
        salary_max = None
        salary_curr = "USD"
        salary_raw = None
        emp_type = None

        if structured:
            title = structured.get("title") or ""
            hiring_org = structured.get("hiringOrganization", {})
            if isinstance(hiring_org, dict) and hiring_org.get("name"):
                company = hiring_org.get("name")
            elif isinstance(hiring_org, str) and hiring_org:
                company = hiring_org

            # Location from JSON-LD
            loc_req = structured.get("applicantLocationRequirements", {})
            if isinstance(loc_req, dict) and loc_req.get("name"):
                location = loc_req.get("name")
            elif structured.get("jobLocationType") == "TELECOMMUTE":
                location = "Remote"

            # Salary from JSON-LD
            base_sal = structured.get("baseSalary", {})
            if isinstance(base_sal, dict):
                salary_curr = base_sal.get("currency", "USD")
                val = base_sal.get("value", {})
                if isinstance(val, dict):
                    salary_min = float(val.get("minValue")) if val.get("minValue") is not None else None
                    salary_max = float(val.get("maxValue")) if val.get("maxValue") is not None else None
                    unit = val.get("unitText", "")
                    if salary_min and salary_max:
                        salary_raw = f"${salary_min:g} - ${salary_max:g} {salary_curr}" + (f" per {unit.lower()}" if unit else "")

            description_raw = structured.get("description") or ""
            emp_type = structured.get("employmentType")

        # 2. Semantic DOM Fallbacks
        if not title:
            h1 = soup.find("h1")
            title = h1.get_text(" ", strip=True) if h1 else ""
        if not title:
            og_t = soup.find("meta", property="og:title")
            title = og_t.get("content", "").strip() if og_t else ""

        title = clean_extracted_title(title)
        if not title or len(title) < 3:
            return None

        if not description_raw or len(description_raw) < 80:
            candidates = [
                soup.find("article"),
                soup.find("main"),
                soup.find(class_=re.compile(r"job[-_]description|entry[-_]content|post[-_]content|job[-_]body", re.I)),
            ]
            for c in candidates:
                if c and len(c.get_text(strip=True)) > 80:
                    description_raw = str(c)
                    break

        desc_md = clean_html_to_markdown(description_raw) if description_raw else f"### {title}\n\nRemote accounting position."

        # Company Fallback
        if company == default_company:
            for el in soup.find_all(["li", "div", "p", "span"]):
                txt = el.get_text(strip=True)
                if re.match(r"^company\s*[:\-]?\s*", txt, re.I):
                    cleaned = re.sub(r"^company\s*[:\-]?\s*", "", txt, flags=re.I).strip()
                    if cleaned and len(cleaned) < 70 and not any(k in cleaned.lower() for k in ["overview", "culture", "benefits"]):
                        company = cleaned
                        break

        # Apply URL Resolution
        apply_url = url
        # Check for direct outbound ATS links
        ats_domains = [
            "greenhouse.io", "lever.co", "myworkdayjobs.com", "ashbyhq.com",
            "smartrecruiters.com", "workable.com", "bamboohr.com", "paycomonline.net",
            "ultipro.com", "icims.com", "taleo.net", "jobvite.com"
        ]
        for a in soup.find_all("a", href=True):
            a_href = a["href"].strip()
            if any(ats in a_href.lower() for ats in ats_domains) and a_href.startswith("http"):
                apply_url = a_href
                break

        # Fallback to internal apply buttons (excluding subscription paywalls)
        if apply_url == url:
            for a in soup.find_all("a", href=True):
                a_txt = a.get_text(strip=True).lower()
                a_href = a["href"].strip()
                if not a_href or a_href == "#" or a_href.startswith("javascript:"):
                    continue
                if any(pw in a_href.lower() for pw in PAYWALL_KEYWORDS):
                    continue
                if any(k in a_txt for k in ["apply on company site", "apply now", "submit application", "apply"]):
                    full_a = urljoin(url, a_href)
                    if full_a.startswith("http://") or full_a.startswith("https://"):
                        apply_url = full_a
                        break

        country, state, city = normalize_location(location)

        return ExtractedJob(
            title=title,
            company=company,
            location=location,
            country=country,
            state=state,
            city=city,
            remote_type=normalize_remote_type(location),
            employment_type=normalize_employment_type(emp_type or desc_md),
            experience_level=normalize_experience_level(f"{title} {desc_md[:500]}"),
            salary_min=salary_min,
            salary_max=salary_max,
            salary_currency=salary_curr,
            salary_raw=salary_raw,
            description_markdown=desc_md,
            apply_url=apply_url,
            confidence_score=0.98,
            extracted_metadata={
                "source": "findremoteaccountingjobs",
                "job_url": url,
                "scrape_method": "dedicated_adapter",
                "extraction_version": "1",
            },
        )

    async def scrape(self, url: str, job_limit: Optional[int] = None, source_id: Optional[int] = None, **kwargs: Any) -> List[ExtractedJob]:
        """Main scraping entry point with multi-page traversal, cancellation tracking, and semaphore detail parsing."""
        await self.polite_delay()

        parsed = urlparse(url)
        # Normalize start URL to catalog endpoint
        if parsed.path.rstrip("/") in ["", "/"]:
            start_url = f"{parsed.scheme}://{parsed.netloc}/jobs"
        else:
            start_url = url

        discovered_urls: List[str] = []
        current_url: Optional[str] = start_url
        max_pages = max(1, (job_limit // 20) + 2) if job_limit else 50
        visited_pages: Set[str] = set()

        from app.core.telemetry import TelemetryTracker

        page_num = 0
        while current_url and page_num < max_pages:
            if source_id and TelemetryTracker.is_stopped(source_id):
                logger.info("Scrape cancelled by user for source_id=%s", source_id)
                break

            if current_url in visited_pages:
                break
            visited_pages.add(current_url)
            page_num += 1

            status, html = await self._fetch_html(current_url)
            if status != 200 or not html:
                break

            # Cloudflare / Turnstile protection check
            prot = detect_protection(html, status)
            if prot != "none":
                logger.warning("Protection detected on %s: %s", current_url, prot)
                break

            page_job_urls = self.extract_listing_urls(html, current_url)
            for u in page_job_urls:
                if u not in discovered_urls:
                    discovered_urls.append(u)

            if source_id:
                await TelemetryTracker.update_progress(
                    run_id=kwargs.get("run_id") or str(source_id),
                    source_id=source_id,
                    source_name="Find Remote Accounting Jobs",
                    status="RUNNING",
                    elapsed_seconds=0,
                    pages_scanned=page_num,
                    current_job_title=f"Discovered {len(discovered_urls)} positions on page {page_num}...",
                    jobs_discovered=len(discovered_urls),
                    jobs_matching=0,
                    jobs_new=0,
                    jobs_duplicate=0,
                )

            if job_limit and len(discovered_urls) >= job_limit:
                break

            next_url = self.extract_next_page(html, current_url)
            # Fallback if on catalog without explicit next link: increment page query
            if not next_url and "/jobs" in current_url and len(page_job_urls) > 0:
                curr_m = re.search(r'[?&]page=(\d+)', current_url)
                curr_p = int(curr_m.group(1)) if curr_m else 1
                base_clean = current_url.split("?")[0]
                next_url = f"{base_clean}?page={curr_p + 1}"

            current_url = next_url

        target_urls = discovered_urls[:job_limit] if job_limit else discovered_urls

        # Parallel Concurrency-Limited Detail Extraction
        sem = asyncio.Semaphore(5)

        async def _fetch_one(detail_url: str) -> Optional[ExtractedJob]:
            if source_id and TelemetryTracker.is_stopped(source_id):
                return None
            async with sem:
                st, d_html = await self._fetch_html(detail_url)
                if st == 200 and d_html:
                    return self.extract_job_from_html(d_html, detail_url)
                return None

        tasks = [_fetch_one(u) for u in target_urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        extracted: List[ExtractedJob] = []
        seen_fingerprints: Set[str] = set()

        for r in results:
            if isinstance(r, ExtractedJob) and r:
                fp = hashlib.sha256(f"{r.company}|{r.title}|{r.location}|{r.apply_url}".lower().encode()).hexdigest()
                if fp not in seen_fingerprints:
                    seen_fingerprints.add(fp)
                    extracted.append(r)

        return extracted

    async def test_connection(self, url: str) -> bool:
        status, html = await self._fetch_html(url)
        return status == 200 and len(html) > 500
