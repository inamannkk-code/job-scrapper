import asyncio
import json
import random
import re
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urljoin, urlparse
import httpx
from bs4 import BeautifulSoup
from app.scrapers.base import BaseScraper, ExtractedJob, get_stealth_headers
from app.scrapers.normalizer import (
    clean_html_to_markdown,
    normalize_remote_type,
    normalize_salary,
    normalize_location,
    normalize_experience_level,
    normalize_employment_type,
)

# Regex matching singular and plural job permalinks
GENERIC_JOB_LINK_PATTERN = re.compile(
    r"/(?:job|jobs|career|careers|position|positions|opening|openings|vacancy|vacancies)/[a-zA-Z0-9\-_]+/?$",
    re.IGNORECASE
)


class GenericHeuristicScraper(BaseScraper):
    """
    Deterministic Generic Scraper with Two-Stage Ingestion Strategy:
    Stage 1: Multi-Page Listing Discovery (HTTP + Playwright dynamic fallback for JS/infinite-scroll).
    Stage 2: High-Fidelity Detail & Card Parsing (Parallel concurrency for company, location, salary, apply link).
    """

    async def scrape(self, url: str) -> List[ExtractedJob]:
        await self.polite_delay()
        
        parsed_url = urlparse(url)
        base_domain = f"{parsed_url.scheme}://{parsed_url.netloc}"
        default_company = parsed_url.netloc.replace("www.", "").split(".")[0].title()

        # Step 1: Fast HTTP listing discovery & pagination
        html_content = ""
        try:
            async with await self.get_http_client() as client:
                resp = await client.get(url)
                if resp.status_code == 200:
                    html_content = resp.text
        except Exception:
            pass

        soup = BeautifulSoup(html_content, "html.parser") if html_content else None

        # Check for JSON-LD JobPosting first (e.g., Google Jobs / standard Schema.org)
        if soup:
            json_ld_jobs = self._extract_json_ld(soup, url, default_company)
            if json_ld_jobs:
                return json_ld_jobs

            microdata_jobs = self._extract_microdata(soup, url, default_company)
            if microdata_jobs:
                return microdata_jobs

        # Stage 1: Two-Stage Job Link Discovery across listing and pagination
        discovered_urls, sample_cards = await self._discover_listing_urls_and_cards(url, html_content)

        # If zero or very few jobs found and page might be dynamic JS, run Playwright with dynamic scrolling
        if len(discovered_urls) < 3:
            playwright_html = await self._scrape_with_playwright(url)
            if playwright_html:
                pw_soup = BeautifulSoup(playwright_html, "html.parser")
                pw_urls, pw_cards = self._extract_links_and_cards_from_soup(pw_soup, url, base_domain)
                for u in pw_urls:
                    if u not in discovered_urls:
                        discovered_urls.append(u)
                sample_cards.update(pw_cards)

        if not discovered_urls:
            # Fallback to single page DOM heuristics
            if soup:
                return self._extract_dom_heuristics(soup, url, base_domain, default_company)
            return []

        # Stage 2: High-Fidelity Parallel Detail & Metadata Extraction
        return await self._parse_all_job_details(discovered_urls, sample_cards, base_domain, default_company)

    async def _discover_listing_urls_and_cards(self, start_url: str, initial_html: str) -> tuple[List[str], Dict[str, Dict[str, Any]]]:
        """Discovers all job detail links and card metadata across pagination pages."""
        discovered_urls: List[str] = []
        cards_map: Dict[str, Dict[str, Any]] = {}
        visited_pages: Set[str] = set()
        to_visit: List[str] = [start_url]
        parsed_start = urlparse(start_url)
        base_domain = f"{parsed_start.scheme}://{parsed_start.netloc}"

        headers = get_stealth_headers()

        async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=15.0) as client:
            while to_visit and len(visited_pages) < 5:  # Traverse up to 5 pagination pages
                curr_url = to_visit.pop(0)
                if curr_url in visited_pages:
                    continue
                visited_pages.add(curr_url)

                if curr_url == start_url and initial_html:
                    html = initial_html
                else:
                    try:
                        resp = await client.get(curr_url)
                        if resp.status_code != 200:
                            continue
                        html = resp.text
                    except Exception:
                        continue

                soup = BeautifulSoup(html, "html.parser")
                page_urls, page_cards = self._extract_links_and_cards_from_soup(soup, curr_url, base_domain)

                for u in page_urls:
                    if u not in discovered_urls:
                        discovered_urls.append(u)
                cards_map.update(page_cards)

                # Discover next pagination links
                for a in soup.find_all("a", href=True):
                    href = a["href"].strip()
                    if not href or href == "#" or href.startswith("javascript:"):
                        continue
                    full_href = urljoin(curr_url, href)
                    if full_href not in visited_pages and full_href not in to_visit:
                        if re.search(r'/page/\d+|[?&]paged?=\d+', full_href, re.I) or a.find_parent(class_=re.compile(r'pagination|page-numbers', re.I)):
                            if urlparse(full_href).netloc == parsed_start.netloc:
                                to_visit.append(full_href)

        return discovered_urls, cards_map

    def _extract_links_and_cards_from_soup(self, soup: BeautifulSoup, page_url: str, base_domain: str) -> tuple[List[str], Dict[str, Dict[str, Any]]]:
        """Extracts unique job detail URLs and card metadata from soup."""
        urls: List[str] = []
        cards_map: Dict[str, Dict[str, Any]] = {}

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
                card = a.find_parent("div", class_=re.compile(r"job[-_]card|job[-_]item|job[-_]listing", re.I))
                if not card:
                    card = a.find_parent(["div", "article", "li", "tr"])

                if card and full_url not in cards_map:
                    card_lines = [t.strip() for t in card.stripped_strings if t.strip()]
                    title_el = card.find(["h2", "h3", "h4", "strong"])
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
        default_company: str
    ) -> List[ExtractedJob]:
        """Fetches and parses job detail pages with parallel concurrency."""
        sem = asyncio.Semaphore(5)  # Concurrency limit of 5 parallel detail fetches
        headers = get_stealth_headers()

        async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=15.0) as client:
            tasks = [
                self._fetch_single_job_detail(client, url, cards_map.get(url, {}), sem, default_company)
                for url in detail_urls[:60]  # Cap at 60 positions per scrape run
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
            except Exception:
                pass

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

            # Fallback to card lines if company is still default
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
                for a in soup.find_all("a", href=True):
                    a_txt = a.get_text(strip=True).lower()
                    a_href = a["href"].strip()
                    if (any(k in a_txt for k in ["apply", "submit application", "apply on company site", "apply now"]) or "linkedin.com/jobs" in a_href or "indeed.com" in a_href) and a_href != "#" and not a_href.startswith("javascript:"):
                        apply_url = a_href
                        break

            # 6. Description Markdown
            desc_md = ""
            if soup:
                desc_el = soup.find(class_=re.compile(r"job[-_]description|description|entry[-_]content|job[-_]overview|job[-_]details|zsg[-_]job", re.I)) or soup.find("article") or soup.find("main")
                desc_md = clean_html_to_markdown(str(desc_el)) if desc_el else clean_html_to_markdown(raw_html)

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
        scripts = soup.find_all("script", type="application/ld+json")
        
        for script in scripts:
            if not script.string:
                continue
            try:
                data = json.loads(script.string)
            except Exception:
                continue

            items = [data] if isinstance(data, dict) else (data if isinstance(data, list) else [])
            for item in items:
                if not isinstance(item, dict):
                    continue
                
                if "@graph" in item and isinstance(item["@graph"], list):
                    items.extend(item["@graph"])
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
                    apply_url = item.get("url") or item.get("directApplyUrl") or url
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
            apply_url = urljoin(url, link_el["href"]) if link_el else url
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

            if not title or len(title) < 4:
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
        title_el = soup.select_one("h1.job-title, h1.job_title, h1.entry-title, h1.title, h1, .job-title, .job_title")
        if title_el:
            title = title_el.get_text(strip=True)
        if not title:
            og_title = soup.find("meta", property="og:title") or soup.find("meta", attrs={"name": "twitter:title"})
            if og_title and og_title.get("content"):
                title = str(og_title["content"]).strip()

        if not title or len(title) < 3 or any(b in title.lower() for b in ["careers", "search jobs", "404", "not found", "home", "privacy policy"]):
            return None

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

        location = "Remote"
        for el in soup.find_all(["li", "div", "p", "span"]):
            txt = el.get_text(strip=True)
            if re.match(r"^location\s*[:\-]?\s*", txt, re.I):
                cleaned = re.sub(r"^location\s*[:\-]?\s*", "", txt, flags=re.I).strip()
                if cleaned and len(cleaned) < 70:
                    location = cleaned
                    break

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
        for a in soup.find_all("a", href=True):
            a_txt = a.get_text(strip=True).lower()
            a_href = a["href"].strip()
            if any(k in a_txt for k in ["apply", "submit application", "apply now"]) and a_href != "#" and not a_href.startswith("javascript:"):
                apply_url = urljoin(url, a_href)
                break

        desc_el = soup.find(class_=re.compile(r"job[-_]description|description|entry[-_]content|job[-_]overview|job[-_]details", re.I)) or soup.find("article") or soup.find("main")
        desc_md = clean_html_to_markdown(str(desc_el)) if desc_el else clean_html_to_markdown(str(soup.body))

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
            remote_type=normalize_remote_type(f"{title} {location}"),
            employment_type=normalize_employment_type(title),
            experience_level=normalize_experience_level(title),
            salary_min=sal_min,
            salary_max=sal_max,
            salary_currency=sal_curr,
            salary_raw=salary_raw,
            description_markdown=desc_md,
            apply_url=apply_url,
            confidence_score=0.92,
            extracted_metadata={"strategy": "single_page_heuristic"}
        )

    async def handle_infinite_scroll(self, page, max_scrolls: int = 30, settle_timeout_ms: int = 1500):
        """
        Autonomous incremental infinite scroll:
        Scrolls down incrementally by 1000px, verifying scrollHeight growth.
        Terminates if height remains unchanged across 3 consecutive retries with jitter delay.
        """
        no_change_count = 0
        last_height = await page.evaluate("() => document.body.scrollHeight")

        for _ in range(max_scrolls):
            # Incremental 1000px scroll
            await page.evaluate("() => window.scrollBy(0, 1000)")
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

    async def _scrape_with_playwright(self, url: str) -> str:
        """
        Production-grade Playwright crawler with:
        1. Network Response Interception (Catches hidden JSON endpoints containing job listings).
        2. Interactive 'Load More' Trigger Loop (up to 25 clicks).
        3. Autonomous Incremental Infinite Scroll (1000px increments with 3-retry jitter).
        """
        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=True,
                    args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"]
                )
                context = await browser.new_context(
                    user_agent=random.choice([
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
                        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
                    ]),
                    viewport={"width": 1440, "height": 900},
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

                await asyncio.sleep(1.5)
                # 1. Expand content via Load More clicks
                await self.handle_load_more_clicks(page, max_clicks=25)
                # 2. Expand content via incremental infinite scroll
                await self.handle_infinite_scroll(page, max_scrolls=30, settle_timeout_ms=1200)

                content = await page.content()
                await browser.close()
                return content
        except Exception:
            return ""

    async def test_connection(self, url: str) -> bool:
        try:
            jobs = await self.scrape(url)
            return len(jobs) > 0
        except Exception:
            return False
