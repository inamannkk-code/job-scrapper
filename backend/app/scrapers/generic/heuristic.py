import asyncio
import json
import logging
import random
import re
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urljoin, urlparse
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)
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
    normalize_remote_type,
    normalize_salary,
    normalize_location,
    normalize_experience_level,
    normalize_employment_type,
    parse_workplace_and_location,
)

# Regex matching singular and plural job permalinks (single and multi-segment)
GENERIC_JOB_LINK_PATTERN = re.compile(
    r"/(?:job|jobs|career|careers|position|positions|opening|openings|vacancy|vacancies)/[a-zA-Z0-9\-_]+(?:/[a-zA-Z0-9\-_.]+)?/?$",
    re.IGNORECASE
)


class GenericHeuristicScraper(BaseScraper):
    """
    Deterministic Generic Scraper with Two-Stage Ingestion Strategy:
    Stage 1: Multi-Page Listing Discovery (HTTP + Playwright dynamic fallback for JS/infinite-scroll).
    Stage 2: High-Fidelity Detail & Card Parsing (Parallel concurrency for company, location, salary, apply link).
    """

    async def scrape(self, url: str, job_limit: Optional[int] = None) -> List[ExtractedJob]:
        parsed_url = urlparse(url)
        domain = parsed_url.netloc.lower()

        # Route specialized aggregators to their dedicated high-fidelity engines
        if "jobleads.com" in domain:
            from app.scrapers.aggregators.jobleads import JobLeadsScraper
            return await JobLeadsScraper(rate_limit_delay=self.rate_limit_delay).scrape(url, job_limit=job_limit)

        if "financejobs.net" in domain:
            from app.scrapers.aggregators.financejobs import FinanceJobsScraper
            return await FinanceJobsScraper(rate_limit_delay=self.rate_limit_delay).scrape(url, job_limit=job_limit)

        await self.polite_delay()
        base_domain = f"{parsed_url.scheme}://{parsed_url.netloc}"
        default_company = parsed_url.netloc.replace("www.", "").split(".")[0].title()

        # Step 1: Fast HTTP fetch
        html_content = ""
        try:
            async with await self.get_http_client() as client:
                resp = await client.get(url)
                if resp.status_code == 200:
                    html_content = resp.text
                elif resp.status_code in (403, 503):
                    try:
                        from curl_cffi import requests as cffi_requests
                        c_resp = cffi_requests.get(url, impersonate="chrome124", timeout=15)
                        if c_resp.status_code == 200:
                            html_content = c_resp.text
                    except Exception:
                        pass
        except Exception:
            try:
                from curl_cffi import requests as cffi_requests
                c_resp = cffi_requests.get(url, impersonate="chrome124", timeout=15)
                if c_resp.status_code == 200:
                    html_content = c_resp.text
            except Exception:
                pass

        soup = BeautifulSoup(html_content, "html.parser") if html_content else None

        # Hierarchy 1: Direct Single-Posting Job Page Fast-Path (e.g. Silverrframe, individual vacancy notices)
        if soup and any(k in parsed_url.path.lower() for k in ["/private-jobs/", "/job-details/", "/opening/", "/vacancy/", "/job/"]):
            single_job = self._extract_single_job_from_page(soup, url, default_company)
            if single_job:
                return [single_job]

        # Hierarchy 2: Schema.org JSON-LD & Microdata (Google Jobs / standard JobPosting)
        if soup:
            json_ld_jobs = self._extract_json_ld(soup, url, default_company)
            if json_ld_jobs:
                return json_ld_jobs[:job_limit] if job_limit else json_ld_jobs

            microdata_jobs = self._extract_microdata(soup, url, default_company)
            if microdata_jobs:
                return microdata_jobs[:job_limit] if job_limit else microdata_jobs

        # Hierarchy 3: CMS REST API Probe (e.g. WP Job Manager / WordPress endpoints)
        cms_jobs = await self._probe_cms_rest_endpoints(url, base_domain, default_company)
        if cms_jobs:
            return cms_jobs[:job_limit] if job_limit else cms_jobs

        # Hierarchy 4: RSS / Atom XML Job Feeds Probe
        rss_jobs = await self._probe_rss_feeds(url, base_domain, default_company)
        if rss_jobs:
            return rss_jobs[:job_limit] if job_limit else rss_jobs

        # Hierarchy 5: Two-Stage Job Link Discovery across listing and pagination
        discovered_urls, sample_cards = await self._discover_listing_urls_and_cards(url, html_content, job_limit=job_limit)

        # Hierarchy 6: Dynamic JS / Infinite-scroll Playwright fallback
        if len(discovered_urls) < 3 or (job_limit and len(discovered_urls) < job_limit):
            pw_urls, pw_cards, playwright_html = await self._scrape_with_playwright(url, job_limit=job_limit)
            for u in pw_urls:
                if u not in discovered_urls:
                    discovered_urls.append(u)
            sample_cards.update(pw_cards)
            if playwright_html:
                pw_soup = BeautifulSoup(playwright_html, "html.parser")
                more_urls, more_cards = self._extract_links_and_cards_from_soup(pw_soup, url, base_domain)
                for u in more_urls:
                    if u not in discovered_urls:
                        discovered_urls.append(u)
                sample_cards.update(more_cards)

        if not discovered_urls:
            # Fallback to single page or card DOM heuristics
            if soup:
                single_job = self._extract_single_job_from_page(soup, url, default_company)
                if single_job:
                    return [single_job]
                dom_jobs = self._extract_dom_heuristics(soup, url, base_domain, default_company)
                return dom_jobs[:job_limit] if job_limit else dom_jobs
            return []

        # Hierarchy 7: High-Fidelity Parallel Detail & Metadata Extraction
        return await self._parse_all_job_details(discovered_urls, sample_cards, base_domain, default_company, job_limit=job_limit)

    async def _discover_listing_urls_and_cards(self, start_url: str, initial_html: str, job_limit: Optional[int] = None) -> tuple[List[str], Dict[str, Dict[str, Any]]]:
        """Discovers all job detail links and card metadata across pagination pages."""
        discovered_urls: List[str] = []
        cards_map: Dict[str, Dict[str, Any]] = {}
        visited_pages: Set[str] = set()
        to_visit: List[str] = [start_url]
        parsed_start = urlparse(start_url)
        base_domain = f"{parsed_start.scheme}://{parsed_start.netloc}"

        headers = get_stealth_headers()

        async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=15.0) as client:
            max_pages = 5 if not job_limit or job_limit <= 50 else min(30, (job_limit // 10) + 5)
            while to_visit and len(visited_pages) < max_pages:  # Traverse pagination pages
                curr_url = to_visit.pop(0)
                if curr_url in visited_pages:
                    continue
                visited_pages.add(curr_url)

                if curr_url == start_url and initial_html:
                    html = initial_html
                else:
                    try:
                        resp = await client.get(curr_url)
                        if resp.status_code == 200:
                            html = resp.text
                        else:
                            try:
                                from curl_cffi import requests as cffi_requests
                                c_resp = cffi_requests.get(curr_url, impersonate="chrome124", timeout=15)
                                if c_resp.status_code == 200:
                                    html = c_resp.text
                                else:
                                    continue
                            except Exception:
                                continue
                    except Exception:
                        try:
                            from curl_cffi import requests as cffi_requests
                            c_resp = cffi_requests.get(curr_url, impersonate="chrome124", timeout=15)
                            if c_resp.status_code == 200:
                                html = c_resp.text
                            else:
                                continue
                        except Exception:
                            continue

                soup = BeautifulSoup(html, "html.parser")
                page_urls, page_cards = self._extract_links_and_cards_from_soup(soup, curr_url, base_domain)

                for u in page_urls:
                    if u not in discovered_urls:
                        discovered_urls.append(u)
                cards_map.update(page_cards)

                if job_limit and len(discovered_urls) >= job_limit:
                    break

                # Discover next pagination links
                for a in soup.find_all("a", href=True):
                    href = a["href"].strip()
                    if not href or href == "#" or href.startswith("javascript:"):
                        continue
                    full_href = urljoin(curr_url, href)
                    if full_href not in visited_pages and full_href not in to_visit:
                        a_text = a.get_text().strip().lower()
                        if re.search(r'/page[-/]\d+|[?&](?:page|paged|p|offset)=\d+', full_href, re.I) or a.find_parent(class_=re.compile(r'pagination|page-numbers', re.I)) or any(w == a_text or w in a_text for w in ["next", "next >", ">>", "next page"]):
                            if urlparse(full_href).netloc == parsed_start.netloc:
                                to_visit.append(full_href)

                # If very few jobs found on start page, also check for category portals (e.g. /job-category/...)
                if len(discovered_urls) < 3:
                    for a in soup.find_all("a", href=True):
                        href = a["href"].strip()
                        if not href or href == "#" or href.startswith("javascript:"):
                            continue
                        full_href = urljoin(curr_url, href)
                        if full_href not in visited_pages and full_href not in to_visit:
                            if any(c in full_href.lower() for c in ["/job-category/", "/jobs-category/", "/category/"]):
                                if urlparse(full_href).netloc == parsed_start.netloc:
                                    to_visit.append(full_href)

        return (discovered_urls[:job_limit] if job_limit else discovered_urls), cards_map

    def _extract_links_and_cards_from_soup(self, soup: BeautifulSoup, page_url: str, base_domain: str) -> tuple[List[str], Dict[str, Dict[str, Any]]]:
        """Extracts unique job detail URLs and card metadata from soup."""
        urls: List[str] = []
        cards_map: Dict[str, Dict[str, Any]] = {}

        # 1. Check for Schema.org ItemList (e.g. AccountingCareers, Job portals)
        for s in soup.find_all("script", type="application/ld+json"):
            if not s.string or "ItemList" not in s.string:
                continue
            try:
                data = json.loads(s.string)
                items = [data] if isinstance(data, dict) else (data if isinstance(data, list) else [])
                for item in items:
                    if isinstance(item, dict) and item.get("@type") == "ItemList":
                        for list_el in item.get("itemListElement", []):
                            if isinstance(list_el, dict):
                                el_url = list_el.get("url")
                                el_name = list_el.get("name")
                                if el_url:
                                    full_el_url = urljoin(page_url, el_url)
                                    if full_el_url not in urls:
                                        urls.append(full_el_url)
                                        cards_map[full_el_url] = {
                                            "raw_title": el_name,
                                            "card_lines": [el_name] if el_name else []
                                        }
            except Exception:
                pass

        # 2. Universal DetailResolver on repeating card structures
        from app.core.detail_resolver import UniversalDetailResolver
        for card in soup.find_all(["div", "article", "li"], class_=re.compile(r"job|card|listing|item|vacancy|result", re.I)):
            resolved_url = UniversalDetailResolver.resolve_from_element(card, page_url)
            if resolved_url and resolved_url not in urls:
                path = urlparse(resolved_url).path
                if path.rstrip("/") not in ["/job", "/jobs", "/career", "/careers", "/openings", "/positions"]:
                    urls.append(resolved_url)
                    if resolved_url not in cards_map:
                        card_lines = [t.strip() for t in card.stripped_strings if t.strip()]
                        title_el = card.find(["h1", "h2", "h3", "h4", "strong", ".job-title", ".title"])
                        raw_title = title_el.get_text(strip=True) if title_el else ""
                        if not raw_title or any(b in raw_title.lower() for b in ["view job", "apply", "apply now", "details"]):
                            for line in card_lines:
                                if len(line) > 5 and not any(k in line.lower() for k in ["updated", "applicants", "view job", "full time", "part time", "less than", "year"]):
                                    raw_title = line
                                    break
                        cards_map[resolved_url] = {
                            "raw_title": raw_title,
                            "card_lines": card_lines
                        }

        # 3. Direct anchor links matching permalink patterns
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href or href == "#" or href.startswith("javascript:"):
                continue

            full_url = urljoin(page_url, href)
            path = urlparse(full_url).path

            if GENERIC_JOB_LINK_PATTERN.search(path):
                if path.rstrip("/") in ["/job", "/jobs", "/career", "/careers", "/openings", "/positions"]:
                    continue

                if full_url not in urls:
                    urls.append(full_url)

                # Look for parent card container
                card = a.find_parent("div", class_=re.compile(r"job[-_]card|job[-_]item|job[-_]listing|job[-_]result|card", re.I))
                if not card:
                    card = a.find_parent(["div", "article", "li", "tr"])

                if card and full_url not in cards_map:
                    card_lines = [t.strip() for t in card.stripped_strings if t.strip()]
                    title_el = card.find(["h1", "h2", "h3", "h4", "strong", ".job-title", ".title"])
                    raw_title = title_el.get_text(strip=True) if title_el else ""
                    if not raw_title or any(b in raw_title.lower() for b in ["view job", "apply", "apply now"]):
                        for line in card_lines:
                            if len(line) > 5 and not any(k in line.lower() for k in ["updated", "applicants", "view job", "full time", "part time", "less than", "year"]):
                                raw_title = line
                                break
                    cards_map[full_url] = {
                        "raw_title": raw_title,
                        "card_lines": card_lines
                    }

        return urls, cards_map

    async def _parse_all_job_details(
        self,
        detail_urls: List[str],
        cards_map: Dict[str, Dict[str, Any]],
        base_domain: str,
        default_company: str,
        job_limit: Optional[int] = None,
    ) -> List[ExtractedJob]:
        """Fetches and parses job detail pages with parallel concurrency."""
        sem = asyncio.Semaphore(5)  # Concurrency limit of 5 parallel detail fetches
        headers = get_stealth_headers()

        target_urls = detail_urls[:job_limit] if job_limit else detail_urls

        async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=15.0) as client:
            tasks = [
                self._fetch_single_job_detail(client, url, cards_map.get(url, {}), sem, default_company)
                for url in target_urls
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        extracted: List[ExtractedJob] = []
        for r in results:
            if isinstance(r, ExtractedJob):
                extracted.append(r)

        return extracted

    async def _fetch_single_job_detail(
        self,
        client: httpx.AsyncClient,
        detail_url: str,
        card_info: Dict[str, Any],
        sem: asyncio.Semaphore,
        default_company: str
    ) -> Optional[ExtractedJob]:
        """Parses a single job detail page and combines it with card metadata."""
        async with sem:
            soup = None
            raw_html = ""
            try:
                resp = await client.get(detail_url)
                if resp.status_code == 200:
                    raw_html = resp.text
                    soup = BeautifulSoup(raw_html, "html.parser")
                else:
                    try:
                        from curl_cffi import requests as cffi_requests
                        c_resp = cffi_requests.get(detail_url, impersonate="chrome124", timeout=15)
                        if c_resp.status_code == 200:
                            raw_html = c_resp.text
                            soup = BeautifulSoup(raw_html, "html.parser")
                    except Exception:
                        pass
            except Exception:
                try:
                    from curl_cffi import requests as cffi_requests
                    c_resp = cffi_requests.get(detail_url, impersonate="chrome124", timeout=15)
                    if c_resp.status_code == 200:
                        raw_html = c_resp.text
                        soup = BeautifulSoup(raw_html, "html.parser")
                except Exception:
                    pass

            if soup:
                # 0. Check for Schema.org / JSON-LD / RSC JobPosting first
                json_ld_jobs = self._extract_json_ld(soup, detail_url, default_company)
                if json_ld_jobs and len(json_ld_jobs[0].description_markdown or "") > 80:
                    return json_ld_jobs[0]

            # 1. Job Title
            title = ""
            if soup:
                title_el = soup.select_one("h1.zsg-job-title, h1.job-title, h1.job_title, h1, .job-title, .job_title, .entry-title")
                if title_el:
                    title = title_el.get_text(strip=True)

            if not title or any(b in title.lower() for b in ["view job", "apply", "apply now", "careers", "jobs", "overview", "share this"]):
                card_title = card_info.get("raw_title", "")
                if card_title and not any(b in card_title.lower() for b in ["view job", "apply", "apply now"]):
                    title = card_title
                else:
                    slug = urlparse(detail_url).path.strip("/").split("/")[-1]
                    title = slug.replace("-", " ").title()

            if not title or len(title) < 2:
                return None

            # 2. Company Detection
            company = default_company
            if soup:
                for el in soup.find_all(["li", "div", "p", "span"]):
                    txt = el.get_text(strip=True)
                    if re.match(r"^company\s*[:\-]?\s*", txt, re.I):
                        cleaned = re.sub(r"^company\s*[:\-]?\s*", "", txt, flags=re.I).strip()
                        if cleaned and len(cleaned) < 70 and not any(skip in cleaned.lower() for skip in ["phone", "culture", "laptop", "benefits", "overview", "provided"]):
                            company = cleaned
                            break

            # Fallback to card lines or WP meta if company is still default
            if company == default_company:
                if soup:
                    for cf in soup.find_all(class_=re.compile(r"custom_fields_display|company[-_]name|job[-_]company", re.I)):
                        cf_txt = cf.get_text(strip=True)
                        if cf_txt and len(cf_txt) < 60 and not any(k in cf_txt.lower() for k in ["remote", "contract", "full time", "part time", "2024", "2025", "2026", "permanent"]):
                            company = cf_txt
                            break
                if company == default_company and card_info.get("card_lines"):
                    for line in card_info["card_lines"]:
                        if len(line) > 3 and line != title and not any(skip in line.lower() for skip in ["updated", "applicants", "view job", "full time", "less than", "year", "month"]):
                            company = line
                            break

            # 3. Location Detection
            location = "Remote"
            if soup:
                for el in soup.find_all(["li", "div", "p", "span"]):
                    txt = el.get_text(strip=True)
                    if re.match(r"^location\s*[:\-]?\s*", txt, re.I):
                        cleaned = re.sub(r"^location\s*[:\-]?\s*", "", txt, flags=re.I).strip()
                        if cleaned and len(cleaned) < 70:
                            location = cleaned
                            break
                if location == "Remote":
                    for cf in soup.find_all(class_=re.compile(r"custom_fields_display|job[-_]location", re.I)):
                        cf_txt = cf.get_text(strip=True)
                        if any(k in cf_txt.lower() for k in ["worldwide", "united states", "canada", "onsite", "hybrid", "remote"]):
                            location = cf_txt
                            break

            # 4. Salary Extraction
            salary_raw = None
            if soup:
                for el in soup.find_all(["li", "div", "p", "span"]):
                    txt = el.get_text(strip=True)
                    if re.match(r"^(salary|compensation|pay|rate)\s*[:\-]?\s*", txt, re.I):
                        cleaned = re.sub(r"^(salary|compensation|pay|rate)\s*[:\-]?\s*", "", txt, flags=re.I).strip()
                        if cleaned and len(cleaned) < 70 and any(sym in cleaned for sym in ["$", "€", "£", "₹", "CAD", "USD", "INR", "GBP", "EUR", "k", "K", "yr", "hr"]):
                            salary_raw = cleaned
                            break

            sal_min, sal_max, sal_curr, _ = normalize_salary(salary_raw)

            # 5. Direct Apply URL Detection
            apply_url = detail_url
            if soup:
                ats_domains = [
                    "greenhouse.io", "lever.co", "myworkdayjobs.com", "ashbyhq.com",
                    "smartrecruiters.com", "workable.com", "bamboohr.com", "paycomonline.net",
                    "ultipro.com", "icims.com", "taleo.net", "jobvite.com", "recruitee.com"
                ]
                PAYWALL_KEYWORDS = [
                    "/subscribe", "/membership", "/pricing", "/checkout", "/cart",
                    "/billing", "/upgrade", "/plans", "/login", "/signin", "/register",
                    "/signup", "/account", "/auth"
                ]

                # 5a. Prioritize direct outbound links to ATS platforms
                for a in soup.find_all("a", href=True):
                    a_href = a["href"].strip()
                    if any(ats in a_href.lower() for ats in ats_domains) and a_href.startswith("http"):
                        apply_url = a_href
                        break

                # 5b. Search for "Apply" button or job application links
                if apply_url == detail_url:
                    for a in soup.find_all("a", href=True):
                        a_txt = a.get_text(strip=True).lower()
                        a_href = a["href"].strip()
                        if not a_href or a_href == "#" or a_href.startswith("javascript:"):
                            continue
                        if any(pw in a_href.lower() for pw in PAYWALL_KEYWORDS):
                            continue
                        if (any(k in a_txt for k in ["apply on company site", "apply now", "apply here", "submit application", "apply"]) or "linkedin.com/jobs" in a_href or "indeed.com" in a_href):
                            full_apply = urljoin(detail_url, a_href)
                            if full_apply.startswith("http://") or full_apply.startswith("https://"):
                                apply_url = full_apply
                                break

            # Ensure apply_url is strictly absolute
            if not apply_url.startswith("http://") and not apply_url.startswith("https://"):
                apply_url = urljoin(detail_url, apply_url)

            # 6. Description Markdown
            desc_md = ""
            if soup:
                desc_el = None
                candidates = [
                    soup.find("article"),
                    soup.find(class_=re.compile(r"job[-_]description|entry[-_]content|post[-_]content|job[-_]details|job[-_]overview|zsg[-_]job", re.I)),
                    soup.find("main")
                ]
                for c in candidates:
                    if c and len(c.get_text(strip=True)) > 80:
                        desc_el = c
                        break
                
                if not desc_el:
                    cand = soup.find(class_=re.compile(r"description", re.I))
                    if cand and not any(b in " ".join(cand.get("class", [])).lower() for b in ["site-description", "header-description"]):
                        desc_el = cand

                desc_md = clean_html_to_markdown(str(desc_el)) if desc_el else clean_html_to_markdown(raw_html)

            # If description is short or missing, check if Next.js RSC payload is available
            if len(desc_md) < 150:
                rsc_text = raw_html
                if "self.__next_f" in raw_html or "accountingcareers.ca" in detail_url:
                    try:
                        rsc_resp = await client.get(detail_url, headers={"RSC": "1"})
                        if rsc_resp.status_code == 200:
                            rsc_text = rsc_resp.text
                    except Exception:
                        pass
                
                # Check for RSC description paragraphs
                desc_chunks = []
                for line in rsc_text.split("\n"):
                    if re.match(r'^\w+:[Tt][0-9a-f]+,<p>', line):
                        html_part = re.sub(r'^\w+:[Tt][0-9a-f]+,', '', line)
                        desc_chunks.append(html_part)
                    elif "<p><strong>About" in line or "<p>You'll own" in line or "<p>Responsibilities:" in line:
                        desc_chunks.append(line)

                if desc_chunks:
                    rsc_desc_md = clean_html_to_markdown("\n".join(desc_chunks))
                    if len(rsc_desc_md) > len(desc_md):
                        desc_md = rsc_desc_md
                
                # Also check title and company if still default or slug
                m_title = re.search(r'\"children\":\"(.*?)\s+at\s+(.*?)\"', rsc_text)
                if m_title:
                    title = m_title.group(1).strip()
                    company = m_title.group(2).strip()

                m_loc = re.search(r'Location[:\s]*([A-Za-z\s,]+)', rsc_text, re.I) or re.search(r'\"Location\":\s*\"(.*?)\"', rsc_text) or re.search(r'join our ([A-Za-z\s]+) team', rsc_text, re.I)
                if m_loc and location == "Remote":
                    cand_loc = m_loc.group(1).strip().strip(",")
                    if len(cand_loc) < 60 and not any(k in cand_loc.lower() for k in ["hiring", "apply", "contract"]):
                        location = cand_loc
                
                sal_match = re.search(r'(?:Pay|Salary|Compensation)[:\s]*([^\n<"\'\]]+)', rsc_text, re.I) or re.search(r'((?:CA\$|\$)\s*\d{2,3}(?:,\d{3})+(?:\s*-\s*(?:CA\$|\$)?\s*\d{2,3}(?:,\d{3})+)?(?:\s*(?:CAD|USD))?)', rsc_text)
                if sal_match and not salary_raw:
                    cand_sal = sal_match.group(1).strip()
                    if any(k in cand_sal for k in ["$", "€", "£", "₹", "CAD", "USD"]):
                        salary_raw = cand_sal
                        sal_min, sal_max, sal_curr, _ = normalize_salary(salary_raw)

            country, state, city = normalize_location(location)

            return ExtractedJob(
                title=title,
                company=company,
                location=location,
                country=country,
                state=state,
                city=city,
                remote_type=normalize_remote_type(f"{location} {title} {desc_md[:200]}"),
                employment_type=normalize_employment_type(f"{title} {desc_md[:200]}"),
                experience_level=normalize_experience_level(title, desc_md[:300]),
                salary_min=sal_min,
                salary_max=sal_max,
                salary_currency=sal_curr,
                salary_raw=salary_raw,
                description_markdown=desc_md,
                apply_url=apply_url,
                confidence_score=0.88,
                extracted_metadata={"strategy": "two_stage_wordpress_cms_heuristic", "source_permalink": detail_url}
            )

    def _extract_json_ld(self, soup: BeautifulSoup, url: str, default_company: str) -> List[ExtractedJob]:
        results = []
        raw_items = []

        # 1. Standard application/ld+json
        scripts = soup.find_all("script", type="application/ld+json")
        for script in scripts:
            if not script.string:
                continue
            try:
                data = json.loads(script.string)
                if isinstance(data, dict):
                    raw_items.append(data)
                elif isinstance(data, list):
                    raw_items.extend(data)
            except Exception:
                continue

        # 2. Next.js App Router RSC chunks and inline script payloads
        for script in soup.find_all("script"):
            raw_text = script.string or script.text or ""
            if not raw_text or "JobPosting" not in raw_text:
                continue
            if "self.__next_f" in raw_text:
                for match in re.finditer(r'self\.__next_f\.push\(\[\d+,\s*"(.*?)"\]\)', raw_text, re.DOTALL):
                    try:
                        decoded_str = json.loads(f'"{match.group(1)}"')
                        data = json.loads(decoded_str)
                        if isinstance(data, dict):
                            raw_items.append(data)
                        elif isinstance(data, list):
                            raw_items.extend(data)
                    except Exception:
                        pass

        items = []
        for d in raw_items:
            if isinstance(d, dict):
                if "@graph" in d and isinstance(d["@graph"], list):
                    items.extend([x for x in d["@graph"] if isinstance(x, dict)])
                else:
                    items.append(d)

        for item in items:
            if not isinstance(item, dict):
                continue
            
            item_type = item.get("@type", "")
            if item_type == "JobPosting" or (isinstance(item_type, list) and "JobPosting" in item_type):
                title = item.get("title") or item.get("name", "")
                if not title:
                    continue
                
                hiring_org = item.get("hiringOrganization", {})
                company = hiring_org.get("name", default_company) if isinstance(hiring_org, dict) else default_company
                
                loc_val = ""
                job_loc = item.get("jobLocation", {})
                if isinstance(job_loc, dict):
                    addr = job_loc.get("address", {})
                    if isinstance(addr, dict):
                        loc_parts = [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")]
                        loc_val = ", ".join([str(p) for p in loc_parts if p])
                    elif isinstance(addr, str):
                        loc_val = addr
                elif isinstance(job_loc, list) and job_loc:
                    first_loc = job_loc[0]
                    if isinstance(first_loc, dict):
                        addr = first_loc.get("address", {})
                        if isinstance(addr, dict):
                            loc_parts = [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")]
                            loc_val = ", ".join([str(p) for p in loc_parts if p])

                base_sal = item.get("baseSalary", {})
                min_sal = None
                max_sal = None
                sal_curr = "USD"
                sal_raw = None
                if isinstance(base_sal, dict):
                    sal_curr = base_sal.get("currency", "USD")
                    val = base_sal.get("value", {})
                    if isinstance(val, dict):
                        min_sal = val.get("minValue") or val.get("value")
                        max_sal = val.get("maxValue") or val.get("value")
                        sal_raw = f"{min_sal} - {max_sal} {sal_curr}" if min_sal and max_sal else str(val)

                desc_html = item.get("description", "")
                desc_md = clean_html_to_markdown(desc_html)
                raw_apply = item.get("url") or item.get("directApplyUrl") or url
                if raw_apply:
                    raw_apply_str = str(raw_apply).strip()
                    if any(pw in raw_apply_str.lower() for pw in ["/subscribe", "/membership", "/pricing", "/login", "/signup", "/checkout"]):
                        apply_url = url
                    else:
                        apply_url = urljoin(url, raw_apply_str)
                else:
                    apply_url = url
                country, state, city = normalize_location(loc_val)

                results.append(ExtractedJob(
                    title=str(title).strip(),
                    company=str(company).strip(),
                    location=loc_val or "Remote",
                    country=country,
                    state=state,
                    city=city,
                    remote_type=normalize_remote_type(f"{item.get('jobLocationType', '')} {loc_val}"),
                    employment_type=item.get("employmentType"),
                    salary_min=float(min_sal) if min_sal else None,
                    salary_max=float(max_sal) if max_sal else None,
                    salary_currency=sal_curr,
                    salary_raw=sal_raw,
                    description_markdown=desc_md,
                    apply_url=apply_url,
                    external_job_id=str(item.get("identifier", {}).get("value", "") if isinstance(item.get("identifier"), dict) else item.get("identifier", "")),
                    confidence_score=0.95,
                    extracted_metadata={"strategy": "json_ld_schema_org"}
                ))

        return results

    def _extract_microdata(self, soup: BeautifulSoup, url: str, default_company: str) -> List[ExtractedJob]:
        results = []
        postings = soup.find_all(attrs={"itemtype": re.compile(r'schema\.org/JobPosting', re.I)})
        
        for p in postings:
            title_el = p.find(attrs={"itemprop": "title"}) or p.find(attrs={"itemprop": "name"})
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            
            org_el = p.find(attrs={"itemprop": "hiringOrganization"})
            company = org_el.get_text(strip=True) if org_el else default_company
            
            loc_el = p.find(attrs={"itemprop": "jobLocation"})
            location = loc_el.get_text(strip=True) if loc_el else "Unknown"
            
            desc_el = p.find(attrs={"itemprop": "description"})
            desc_md = clean_html_to_markdown(str(desc_el)) if desc_el else ""

            link_el = p.find("a", href=True)
            raw_href = link_el["href"].strip() if link_el else ""
            if raw_href and not any(pw in raw_href.lower() for pw in ["/subscribe", "/membership", "/pricing", "/login"]):
                apply_url = urljoin(url, raw_href)
            else:
                apply_url = url
            country, state, city = normalize_location(location)

            results.append(ExtractedJob(
                title=title,
                company=company,
                location=location,
                country=country,
                state=state,
                city=city,
                remote_type=normalize_remote_type(location),
                description_markdown=desc_md,
                apply_url=apply_url,
                confidence_score=0.90,
                extracted_metadata={"strategy": "html_microdata"}
            ))

        return results

    def _extract_dom_heuristics(self, soup: BeautifulSoup, url: str, base_domain: str, default_company: str) -> List[ExtractedJob]:
        results = []
        link_candidates = soup.select(
            "a[href*='/jobs/'], a[href*='/job/'], a[href*='/careers/'], a[href*='/position/'], a[href*='/openings/']"
        )
        
        seen_urls = set()
        for link in link_candidates:
            href = link.get("href", "").strip()
            if not href or href == "#" or href.startswith("javascript:"):
                continue
            
            full_url = urljoin(url, href)
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)

            title = link.get_text(strip=True)
            if len(title) < 4 or title.lower() in ["apply now", "learn more", "view job", "careers", "jobs", "apply"]:
                parent = link.find_parent(["div", "li", "tr", "article"])
                if parent:
                    h_tag = parent.find(["h2", "h3", "h4", "h5", "strong"])
                    if h_tag:
                        title = h_tag.get_text(strip=True)

            title = clean_extracted_title(title)
            if not title or len(title) < 4 or title.lower() == "untitled position":
                continue

            parent = link.find_parent(["li", "div", "tr", "article"])
            location = "Unknown"
            if parent:
                loc_match = parent.find(class_=re.compile(r'location|city|country|remote', re.I))
                if loc_match:
                    location = loc_match.get_text(strip=True)

            country, state, city = normalize_location(location)

            results.append(ExtractedJob(
                title=title,
                company=default_company,
                location=location,
                country=country,
                state=state,
                city=city,
                remote_type=normalize_remote_type(location),
                apply_url=full_url,
                confidence_score=0.75,
                extracted_metadata={"strategy": "adaptive_dom_heuristic"}
            ))

        if not results:
            single = self._extract_single_job_from_page(soup, url, default_company)
            if single:
                results.append(single)

        return results[:200]

    def _extract_single_job_from_page(self, soup: BeautifulSoup, url: str, default_company: str) -> Optional[ExtractedJob]:
        """Extracts job attributes if the current page is directly a single job posting detail page."""
        title = ""
        title_el = soup.select_one("h1.job-title, h1.job_title, h1.entry-title, h1.title, h1, h2, .job-title, .job_title, h4")
        if title_el:
            title = title_el.get_text(separator=" ", strip=True)
        if not title:
            og_title = soup.find("meta", property="og:title") or soup.find("meta", attrs={"name": "twitter:title"})
            if og_title and og_title.get("content"):
                title = str(og_title["content"]).strip()

        title = clean_extracted_title(title)

        if not title or len(title) < 3 or any(b in title.lower() for b in ["careers", "search jobs", "404", "not found", "home", "privacy policy", "untitled position"]):
            return None

        body_text = soup.get_text("\n") if soup else ""
        arrangement, location = parse_workplace_and_location(body_text)

        company = ""
        comp_el = soup.find(class_=re.compile(r"company[-_]name|hiring[-_]company|employer[-_]name", re.I))
        if comp_el:
            txt = comp_el.get_text(strip=True)
            company = re.sub(r"^company\s*[:\-]?\s*", "", txt, flags=re.I).strip()

        if not company:
            for el in soup.find_all(["li", "div", "p", "span"]):
                txt = el.get_text(strip=True)
                if re.match(r"^company\s*[:\-]?\s*", txt, re.I):
                    cleaned = re.sub(r"^company\s*[:\-]?\s*", "", txt, flags=re.I).strip()
                    if cleaned and len(cleaned) < 70 and not any(skip in cleaned.lower() for skip in ["phone", "culture", "laptop", "benefits", "overview", "provided"]):
                        company = cleaned
                        break

        if not company:
            og_site = soup.find("meta", property="og:site_name")
            if og_site and og_site.get("content"):
                company = str(og_site["content"]).strip()

        if not company:
            company = default_company

        salary_raw = None
        for el in soup.find_all(["li", "div", "p", "span"]):
            txt = el.get_text(strip=True)
            if re.match(r"^(salary|compensation|pay|rate)\s*[:\-]?\s*", txt, re.I):
                cleaned = re.sub(r"^(salary|compensation|pay|rate)\s*[:\-]?\s*", "", txt, flags=re.I).strip()
                if cleaned and len(cleaned) < 70 and any(sym in cleaned for sym in ["$", "€", "£", "₹", "CAD", "USD", "INR", "GBP", "EUR", "k", "K", "yr", "hr"]):
                    salary_raw = cleaned
                    break

        sal_min, sal_max, sal_curr, _ = normalize_salary(salary_raw)

        apply_url = url
        PAYWALL_KEYWORDS = ["/subscribe", "/membership", "/pricing", "/checkout", "/cart", "/billing", "/login", "/signin", "/register", "/signup"]
        for a in soup.find_all("a", href=True):
            a_txt = a.get_text(strip=True).lower()
            a_href = a["href"].strip()
            if not a_href or a_href == "#" or a_href.startswith("javascript:"):
                continue
            if any(pw in a_href.lower() for pw in PAYWALL_KEYWORDS):
                continue
            if any(k in a_txt for k in ["apply on company site", "apply now", "submit application", "apply"]) and a_href != "#" and not a_href.startswith("javascript:"):
                cand = urljoin(url, a_href)
                if cand.startswith("http://") or cand.startswith("https://"):
                    apply_url = cand
                    break

        desc_md = extract_clean_description(soup)
        if len(desc_md) < 50:
            return None

        country, state, city = normalize_location(location)

        return ExtractedJob(
            title=title,
            company=company,
            location=location,
            country=country,
            state=state,
            city=city,
            remote_type=arrangement,
            employment_type=normalize_employment_type(desc_md),
            experience_level=normalize_experience_level(f"{title} {desc_md[:500]}"),
            salary_min=sal_min,
            salary_max=sal_max,
            salary_currency=sal_curr,
            salary_raw=salary_raw,
            description_markdown=desc_md,
            apply_url=apply_url,
            confidence_score=0.92,
            extracted_metadata={"strategy": "single_page_detail", "workplace": arrangement}
        )

    async def _probe_cms_rest_endpoints(self, start_url: str, base_domain: str, default_company: str) -> List[ExtractedJob]:
        """Probes common WordPress and CMS REST endpoints for structured job arrays."""
        endpoints = [
            f"{base_domain}/wp-json/wp/v2/job-listings",
            f"{base_domain}/wp-json/wp/v2/jobs",
        ]
        headers = get_stealth_headers()

        async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=10.0) as client:
            for ep in endpoints:
                try:
                    resp = await client.get(ep)
                    if resp.status_code == 200:
                        data = resp.json()
                        if isinstance(data, list) and data:
                            jobs: List[ExtractedJob] = []
                            for item in data[:50]:
                                if not isinstance(item, dict):
                                    continue
                                raw_title = item.get("title", {})
                                title_str = raw_title.get("rendered") if isinstance(raw_title, dict) else str(raw_title)
                                soup_t = BeautifulSoup(title_str or "", "html.parser")
                                title = soup_t.get_text(strip=True)
                                if not title or len(title) < 3:
                                    continue

                                link = item.get("link") or start_url
                                raw_content = item.get("content", {})
                                content_str = raw_content.get("rendered") if isinstance(raw_content, dict) else str(raw_content or "")
                                desc_md = clean_html_to_markdown(content_str) if content_str else f"### {title}\n\nApply at {default_company}."

                                country, state, city = normalize_location("Remote")

                                jobs.append(
                                    ExtractedJob(
                                        title=title,
                                        company=default_company,
                                        location="Remote",
                                        country=country,
                                        state=state,
                                        city=city,
                                        remote_type=normalize_remote_type(title),
                                        employment_type=normalize_employment_type(title),
                                        experience_level=normalize_experience_level(title),
                                        description_markdown=desc_md,
                                        apply_url=link,
                                        confidence_score=0.96,
                                        extracted_metadata={"cms": "wordpress_rest"},
                                    )
                                )
                            if jobs:
                                return jobs
                except Exception:
                    continue
        return []

    async def _probe_rss_feeds(self, start_url: str, base_domain: str, default_company: str) -> List[ExtractedJob]:
        """Probes RSS/Atom feeds for job postings."""
        feed_urls = [
            f"{base_domain}/jobs/feed/",
            f"{base_domain}/feed/job-listings/",
            f"{base_domain}/feed/?post_type=job_listing",
        ]
        headers = get_stealth_headers()

        async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=10.0) as client:
            for feed_url in feed_urls:
                try:
                    resp = await client.get(feed_url)
                    if resp.status_code == 200 and ("<rss" in resp.text.lower() or "<feed" in resp.text.lower()):
                        soup = BeautifulSoup(resp.text, "xml" if "xml" in resp.headers.get("content-type", "") else "html.parser")
                        items = soup.find_all("item") or soup.find_all("entry")
                        if items:
                            jobs: List[ExtractedJob] = []
                            for item in items[:50]:
                                title_tag = item.find("title")
                                if not title_tag:
                                    continue
                                title = title_tag.get_text(strip=True)
                                if not title or len(title) < 3:
                                    continue

                                link_tag = item.find("link")
                                link = link_tag.get_text(strip=True) if link_tag else start_url
                                if not link and link_tag and link_tag.get("href"):
                                    link = link_tag["href"]

                                desc_tag = item.find("description") or item.find("content")
                                desc_text = desc_tag.get_text(strip=True) if desc_tag else f"### {title}\n\nApply at {default_company}."

                                country, state, city = normalize_location("Remote")

                                jobs.append(
                                    ExtractedJob(
                                        title=title,
                                        company=default_company,
                                        location="Remote",
                                        country=country,
                                        state=state,
                                        city=city,
                                        remote_type=normalize_remote_type(title),
                                        employment_type=normalize_employment_type(title),
                                        experience_level=normalize_experience_level(title),
                                        description_markdown=clean_html_to_markdown(desc_text),
                                        apply_url=link,
                                        confidence_score=0.95,
                                        extracted_metadata={"cms": "rss_feed"},
                                    )
                                )
                            if jobs:
                                return jobs
                except Exception:
                    continue
        return []

    async def dismiss_cookie_overlays(self, page):
        """Dismisses GDPR/Cookie consent overlays that intercept click interactions."""
        overlay_selectors = [
            "#onetrust-accept-btn-handler",
            "button#accept-cookie",
            "button#accept-cookies",
            "button:has-text('Accept all')",
            "button:has-text('Accept All')",
            "button:has-text('Accept Cookies')",
            "button:has-text('Accept cookies')",
            "button:has-text('Accept')",
            "button:has-text('I Agree')",
            "button:has-text('I agree')",
            "button:has-text('Allow all')",
            "button:has-text('Allow All')",
            "button:has-text('Got it')",
            "button:has-text('OK')",
            ".cookie-consent-accept",
            ".cc-btn.cc-allow",
        ]
        for sel in overlay_selectors:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=500):
                    await btn.click(timeout=1000)
                    await asyncio.sleep(0.3)
                    break
            except Exception:
                pass

    async def handle_infinite_scroll(self, page, base_domain: str, page_url: str, max_scrolls: int = 30, settle_timeout_ms: int = 1500, job_limit: Optional[int] = None) -> tuple[List[str], Dict[str, Dict[str, Any]]]:
        """
        Autonomous incremental infinite scroll with multi-container support and cumulative stream harvesting:
        1. Streams DOM snapshot at each step to prevent virtual list recycling loss.
        2. Scrolls down window and internal scrollable containers by 1000px.
        3. Terminates if height remains unchanged across 3 consecutive retries with jitter delay or if job_limit reached.
        """
        harvested_urls: List[str] = []
        harvested_cards: Dict[str, Dict[str, Any]] = {}
        no_change_count = 0
        last_height = await page.evaluate("() => document.body.scrollHeight")

        for _ in range(max_scrolls):
            # Harvest current visible items before recycling
            try:
                curr_content = await page.content()
                soup = BeautifulSoup(curr_content, "html.parser")
                step_urls, step_cards = self._extract_links_and_cards_from_soup(soup, page_url, base_domain)
                for u in step_urls:
                    if u not in harvested_urls:
                        harvested_urls.append(u)
                harvested_cards.update(step_cards)
            except Exception:
                pass

            if job_limit and len(harvested_urls) >= job_limit:
                break

            # Incremental 1000px scroll for window and scrollable inner containers
            await page.evaluate("""() => {
                window.scrollBy(0, 1000);
                const scrollables = Array.from(document.querySelectorAll('div, section, main, ul, article')).filter(el => {
                    const style = window.getComputedStyle(el);
                    return (style.overflowY === 'auto' || style.overflowY === 'scroll') && el.scrollHeight > el.clientHeight;
                });
                for (const el of scrollables) {
                    el.scrollBy(0, 1000);
                }
            }""")

            jitter = random.uniform(settle_timeout_ms / 1000.0, (settle_timeout_ms + 1000) / 1000.0)
            await asyncio.sleep(jitter)

            new_height = await page.evaluate("() => document.body.scrollHeight")
            if new_height <= last_height:
                no_change_count += 1
                if no_change_count >= 3:
                    # Final scroll to bottom check
                    await page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
                    await asyncio.sleep(1.5)
                    final_height = await page.evaluate("() => document.body.scrollHeight")
                    if final_height <= last_height:
                        break
                    last_height = final_height
                    no_change_count = 0
            else:
                no_change_count = 0
                last_height = new_height

        return (harvested_urls[:job_limit] if job_limit else harvested_urls), harvested_cards

    async def handle_load_more_clicks(self, page, max_clicks: int = 25):
        """
        Interactive 'Load More' loop:
        Scans the DOM for buttons or links matching common pagination/expansion patterns.
        Repeatedly clicks the trigger, waiting for DOM mutations or network idle before checking for new cards.
        Breaks after max iterations (25 clicks) or when the element disappears/disables.
        """
        load_more_selectors = [
            'button:has-text("Load More")',
            'button:has-text("Load more")',
            'button:has-text("Show More")',
            'button:has-text("Show more")',
            'button:has-text("View More Jobs")',
            'button:has-text("View More")',
            'button:has-text("See More")',
            'button:has-text("See more jobs")',
            '[data-testid*="load-more"]',
            '[aria-label*="load more" i]',
            'button[class*="load-more" i]',
            'a[class*="load-more" i]',
            'a.next-page',
            '.pagination-next',
            'a[rel="next"]',
        ]

        clicks = 0
        while clicks < max_clicks:
            clicked_any = False
            for sel in load_more_selectors:
                try:
                    button = page.locator(sel).first
                    if await button.is_visible() and await button.is_enabled():
                        await button.scroll_into_view_if_needed()
                        await asyncio.sleep(0.6)
                        await button.click()
                        clicked_any = True
                        clicks += 1
                        # Wait for DOM mutation or network idle
                        try:
                            await page.wait_for_load_state("networkidle", timeout=3000)
                        except Exception:
                            await asyncio.sleep(random.uniform(1.2, 2.2))
                        break
                except Exception:
                    continue

            if not clicked_any:
                break

    async def _scrape_with_playwright(self, url: str, job_limit: Optional[int] = None) -> tuple[List[str], Dict[str, Dict[str, Any]], str]:
        """
        Production-grade Playwright crawler with:
        1. Cookie / Modal dismissal.
        2. Network Response Interception (Catches hidden JSON endpoints containing job listings).
        3. Interactive 'Load More' Trigger Loop (up to 25 clicks).
        4. Autonomous Incremental Infinite Scroll with cumulative stream harvesting.
        """
        parsed_url = urlparse(url)
        base_domain = f"{parsed_url.scheme}://{parsed_url.netloc}"
        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=True,
                    args=PLAYWRIGHT_LAUNCH_ARGS,
                )
                context = await browser.new_context(
                    user_agent=DEFAULT_USER_AGENT,
                    viewport=DEFAULT_VIEWPORT,
                )
                page = await context.new_page()

                # Network Interception & Hidden API Detection
                intercepted_json_bodies: List[str] = []

                async def on_response(response):
                    try:
                        ct = response.headers.get("content-type", "")
                        if "application/json" in ct.lower():
                            r_url = response.url.lower()
                            if any(k in r_url for k in ["job", "career", "position", "opening", "vacancy", "search", "list", "query"]):
                                body = await response.text()
                                if len(body) > 100:
                                    intercepted_json_bodies.append(body)
                    except Exception:
                        pass

                page.on("response", on_response)

                try:
                    await page.goto(url, wait_until="domcontentloaded", timeout=28000)
                    try:
                        await page.wait_for_selector('a[href*="/job/"], a[href*="/jobs/"], .job-card, .job_card, article', timeout=7000)
                    except Exception:
                        pass
                except Exception:
                    pass

                await asyncio.sleep(1.0)
                await self.dismiss_cookie_overlays(page)

                # Check for Cloudflare Turnstile / Bot Challenge
                try:
                    page_title = await page.title()
                    if "Just a moment..." in page_title or "cloudflare" in page_title.lower():
                        logger.info("Cloudflare Turnstile challenge detected on %s. Attempting frame interaction...", url)
                        for frame in page.frames:
                            if "challenges.cloudflare.com" in frame.url or "turnstile" in frame.url:
                                try:
                                    checkbox = frame.locator("input[type='checkbox']").first
                                    if await checkbox.is_visible(timeout=2000):
                                        await checkbox.click()
                                        await asyncio.sleep(3.0)
                                    else:
                                        await frame.locator("body").click(position={"x": 30, "y": 30})
                                        await asyncio.sleep(3.0)
                                except Exception:
                                    pass
                except Exception:
                    pass

                # If still stuck on Cloudflare challenge screen, exit immediately without wasting time scrolling
                try:
                    current_title = await page.title()
                    if "Just a moment..." in current_title or "cloudflare" in current_title.lower():
                        content = await page.content()
                        await browser.close()
                        return [], {}, content
                except Exception:
                    pass

                # 1. Expand content via Load More clicks
                await self.handle_load_more_clicks(page, max_clicks=25)
                # 2. Expand content via incremental infinite scroll with cumulative harvesting
                max_scrolls = 30 if not job_limit or job_limit > 100 else max(5, (job_limit // 10) + 3)
                stream_urls, stream_cards = await self.handle_infinite_scroll(page, base_domain, url, max_scrolls=max_scrolls, settle_timeout_ms=1200, job_limit=job_limit)

                content = await page.content()
                await browser.close()
                return stream_urls, stream_cards, content
        except Exception:
            return [], {}, ""

    async def test_connection(self, url: str) -> bool:
        try:
            jobs = await self.scrape(url)
            return len(jobs) > 0
        except Exception:
            return False
