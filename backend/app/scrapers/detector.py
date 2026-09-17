import asyncio
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
import httpx
from bs4 import BeautifulSoup
from app.core.security import validate_safe_url
from app.models.source import ATSType, ScraperType
from app.scrapers.base import BaseScraper, ExtractedJob, get_stealth_headers
from app.scrapers.ats.greenhouse import GreenhouseScraper
from app.scrapers.ats.lever import LeverScraper
from app.scrapers.ats.ashby import AshbyScraper
from app.scrapers.ats.workday import WorkdayScraper
from app.scrapers.ats.ultipro import UltiProScraper
from app.scrapers.ats.paycom import PaycomScraper
from app.scrapers.ats.darwinbox import DarwinboxScraper
from app.scrapers.ats.smartrecruiters import SmartRecruitersScraper
from app.scrapers.ats.workable import WorkableScraper
from app.scrapers.ats.bamboohr import BambooHRScraper
from app.scrapers.ats.eazerecruit import EazeRecruitScraper
from app.scrapers.spa.nextjs import NextJsScraper
from app.scrapers.spa.hash_spa import HashSpaScraper
from app.scrapers.aggregators.aggregator import AggregatorScraper
from app.scrapers.aggregators.jobleads import JobLeadsScraper
from app.scrapers.aggregators.financejobs import FinanceJobsScraper
from app.scrapers.generic.heuristic import GenericHeuristicScraper


class ScraperStrategy:
    ULTIPRO = "ultipro"
    DARWINBOX = "darwinbox"
    PAYCOM = "paycom"
    EAZERECRUIT = "eazerecruit"
    NEXTJS = "nextjs"
    HASH_SPA = "hash_spa"
    AGGREGATOR = "aggregator"
    JOBLEADS = "jobleads"
    FINANCEJOBS = "financejobs"
    SINGLE_PAGE = "single_page"
    GENERIC = "generic"


def detect_strategy(url: str, html_content: str = "") -> str:
    """
    Detects the optimal scraper strategy archetype based on URL signatures and optional DOM content:
    1. Enterprise ATS Suites (UltiPro, Darwinbox, Paycom, EazeRecruit)
    2. Next.js Embedded State (ycombinator.com/jobs, __NEXT_DATA__)
    3. Hash-routed SPAs (kassen.ca, hash fragments)
    4. Aggregators & Staffing Portals (Jooble, Randstad, JobLeads)
    5. Single Job Notice (/private-jobs/, /job-details/, /opening/)
    6. Generic / CMS
    """
    domain = urlparse(url).netloc.lower()
    path = urlparse(url).path.lower()

    # 1. Enterprise ATS Signatures
    if "recruiting.ultipro.com" in domain or "ultipro.com" in domain:
        return ScraperStrategy.ULTIPRO
    if "darwinbox.com" in domain:
        return ScraperStrategy.DARWINBOX
    if "paycomonline.net" in domain or "paycom.com" in domain:
        return ScraperStrategy.PAYCOM
    if "eazerecruit.com" in domain:
        return ScraperStrategy.EAZERECRUIT

    # 2. Next.js Embedded State
    if "__NEXT_DATA__" in html_content or "ycombinator.com" in domain or "workatastartup.com" in domain:
        return ScraperStrategy.NEXTJS

    # 3. Hash-routed SPAs
    if "#" in url or "kassen.ca" in domain:
        return ScraperStrategy.HASH_SPA

    # 4. Aggregators & Specialized Portals
    if any(agg in domain for agg in ["jooble.org", "randstad.", "jobleads.com", "financejobs.net"]):
        return ScraperStrategy.AGGREGATOR

    # 5. Single Job Notice
    if re.search(r"/(?:private-jobs|job-details|opening|vacancy)/[a-zA-Z0-9\-_]+", path):
        return ScraperStrategy.SINGLE_PAGE

    return ScraperStrategy.GENERIC


# Regex for matching individual job permalinks
GENERIC_JOB_LINK_PATTERN = re.compile(
    r"/(?:job|jobs|career|careers|position|positions|opening|openings|vacancy|vacancies)/[a-zA-Z0-9\-_]+/?$",
    re.IGNORECASE
)

# Regex for detecting WordPress / CMS Job Portals
WP_JOB_SIGNATURES = re.compile(
    r'job[-_]listing|job[-_]card|job[-_]item|wp[-_]job[-_]manager|job_manager|job_post|career[-_]item',
    re.IGNORECASE
)


class SourceDetector:
    """
    Universal Detector and Strategy Dispatcher:
    Analyzes URLs and DOM signatures across 5 architectural archetypes (Enterprise ATS,
    Next.js / Hash SPAs, CMS & Niche Boards, Staffing Aggregators, and Single Job Postings).
    """

    @classmethod
    def detect_ats_from_url(cls, url: str) -> ATSType:
        url_lower = url.lower()
        if "greenhouse.io" in url_lower or "boards.greenhouse" in url_lower or "job-boards.greenhouse" in url_lower:
            return ATSType.GREENHOUSE
        elif "lever.co" in url_lower or "jobs.lever" in url_lower:
            return ATSType.LEVER
        elif "ashbyhq.com" in url_lower or "jobs.ashby" in url_lower:
            return ATSType.ASHBY
        elif "myworkdayjobs.com" in url_lower:
            return ATSType.WORKDAY
        elif "ultipro.com" in url_lower or "recruiting.ultipro" in url_lower:
            return ATSType.ULTIPRO
        elif "paycomonline.net" in url_lower or "paycom.com" in url_lower:
            return ATSType.PAYCOM
        elif "darwinbox.com" in url_lower:
            return ATSType.DARWINBOX
        elif "smartrecruiters.com" in url_lower:
            return ATSType.SMARTRECRUITERS
        elif "workable.com" in url_lower:
            return ATSType.WORKABLE
        elif "bamboohr.com" in url_lower:
            return ATSType.BAMBOOHR
        elif "eazerecruit.com" in url_lower:
            return ATSType.EAZERECRUIT
        elif "jobleads.com" in url_lower:
            return ATSType.JOBLEADS
        elif "financejobs.net" in url_lower:
            return ATSType.FINANCEJOBS
        elif "findremoteaccountingjobs.com" in url_lower:
            return ATSType.FIND_REMOTE_ACCOUNTING_JOBS
        elif "accaglobal.com" in url_lower:
            return ATSType.ACCA
        elif "kassen.ca" in url_lower or "#" in url_lower:
            return ATSType.HASH_SPA
        return ATSType.UNKNOWN

    @classmethod
    def get_scraper_for_type(cls, ats_type: ATSType, rate_limit_delay: float = 2.0) -> BaseScraper:
        if ats_type == ATSType.GREENHOUSE:
            return GreenhouseScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.LEVER:
            return LeverScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.ASHBY:
            return AshbyScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.WORKDAY:
            return WorkdayScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.ULTIPRO:
            return UltiProScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.PAYCOM:
            return PaycomScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.DARWINBOX:
            return DarwinboxScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.SMARTRECRUITERS:
            return SmartRecruitersScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.WORKABLE:
            return WorkableScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.BAMBOOHR:
            return BambooHRScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.EAZERECRUIT:
            return EazeRecruitScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.FIND_REMOTE_ACCOUNTING_JOBS:
            from app.scrapers.findremoteaccountingjobs import FindRemoteAccountingJobsScraper
            return FindRemoteAccountingJobsScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.ACCA:
            from app.scrapers.aggregators.acca import AccaGlobalScraper
            return AccaGlobalScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.NEXTJS:
            return NextJsScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.HASH_SPA:
            return HashSpaScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.AGGREGATOR:
            return AggregatorScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.JOBLEADS:
            return JobLeadsScraper(rate_limit_delay=rate_limit_delay)
        elif ats_type == ATSType.FINANCEJOBS:
            return FinanceJobsScraper(rate_limit_delay=rate_limit_delay)
        else:
            return GenericHeuristicScraper(rate_limit_delay=rate_limit_delay)

    @classmethod
    async def analyze_url(
        cls, url: str, is_ai_enabled: bool = False
    ) -> Tuple[ScraperType, ATSType, str, List[ExtractedJob], float, Optional[str], Optional[Dict[str, Any]], Optional[str]]:
        """
        Validates target against SSRF, performs deep inspection, detects strategy archetype or JSON-LD,
        executes sample extraction, and computes confidence score with root-cause error diagnostics.
        """
        # SSRF Security Validation
        safe_url = validate_safe_url(url)

        ats_type = cls.detect_ats_from_url(safe_url)
        strategy = detect_strategy(safe_url)
        detected_strategy = f"URL Domain Signature ({strategy.upper()})"
        page_title = None
        warning_reason: Optional[str] = None
        diagnostic_details: Optional[Dict[str, Any]] = None

        if ats_type == ATSType.UNKNOWN:
            try:
                async with httpx.AsyncClient(headers=get_stealth_headers(), follow_redirects=True, timeout=6.0) as client:
                    resp = await client.get(safe_url)
                    html = resp.text if resp.status_code in [200, 403] else ""
                    soup = BeautifulSoup(html, "html.parser") if html else None
                    title_el = soup.find("title") if soup else None
                    if title_el:
                        page_title = title_el.get_text(strip=True)

                    # If blocked or forbidden, attempt TLS bypass via curl_cffi Chrome impersonation
                    if resp.status_code in [403, 503] or not html:
                        try:
                            from curl_cffi import requests as cffi_requests
                            c_resp = cffi_requests.get(safe_url, impersonate="chrome124", timeout=10)
                            if c_resp.status_code == 200:
                                html = c_resp.text
                                soup = BeautifulSoup(html, "html.parser")
                                title_el = soup.find("title")
                                if title_el:
                                    page_title = title_el.get_text(strip=True)
                        except Exception:
                            pass

                    # Determine if target is genuinely an active Cloudflare challenge interstitial
                    title_lower = page_title.lower() if page_title else ""
                    is_cf_challenge = False
                    if resp.status_code in [403, 503] or any(t in title_lower for t in ["just a moment...", "attention required!"]):
                        if html and any(marker in html for marker in ["challenges.cloudflare.com", "ray-id", "cf-challenge", "cf-turnstile", "Performing security verification", "Verify you are human"]):
                            is_cf_challenge = True

                    # If initial request was challenged, attempt curl_cffi bypass if not already tried
                    if is_cf_challenge:
                        try:
                            from curl_cffi import requests as cffi_requests
                            c_resp = cffi_requests.get(safe_url, impersonate="chrome124", timeout=12)
                            if c_resp.status_code == 200:
                                c_soup = BeautifulSoup(c_resp.text, "html.parser")
                                c_title = c_soup.find("title")
                                c_title_txt = c_title.get_text(strip=True) if c_title else ""
                                if not any(t in c_title_txt.lower() for t in ["just a moment...", "attention required"]):
                                    html = c_resp.text
                                    soup = c_soup
                                    if c_title:
                                        page_title = c_title_txt
                                    is_cf_challenge = False
                        except Exception:
                            pass

                    # Confirmed active Cloudflare Turnstile / Managed Challenge block
                    if is_cf_challenge:
                        detected_strategy = "Cloudflare Protected (Managed Challenge)"
                        ats_type = ATSType.GENERIC
                        domain_name = urlparse(safe_url).netloc.replace("www.", "")
                        page_title = f"{domain_name.title()} (Cloudflare Protected)"
                        warning_reason = "Protected by Cloudflare Turnstile / Bot Management interactive human verification."
                        diagnostic_details = {
                            "is_blocked": True,
                            "block_type": "CLOUDFLARE_TURNSTILE",
                            "status_code": resp.status_code,
                            "domain": domain_name,
                            "explanation": f"The target website ({domain_name}) protects its job catalog with Cloudflare Bot Management (Turnstile Captcha). Automated web crawlers receive an interactive verification interstitial ('Just a moment...') which prevents automated extraction.",
                            "suggestion": "Automated headless scraping is blocked by Cloudflare's interactive captcha. To scrape positions from employers on this site, try looking up the employer's direct ATS career portal (e.g. Greenhouse, Lever, Workday) or using alternative job platforms (e.g. JobLeads, LinkedIn).",
                        }
                    elif soup:
                        # Detect embedded widgets or framework signatures
                        if re.search(r'greenhouse\.io|grnh\.se', html, re.I):
                            ats_type = ATSType.GREENHOUSE
                            detected_strategy = "Embedded Greenhouse Script / Iframe"
                        elif re.search(r'lever\.co|jobs\.lever', html, re.I):
                            ats_type = ATSType.LEVER
                            detected_strategy = "Embedded Lever Widget"
                        elif re.search(r'ashbyhq\.com', html, re.I):
                            ats_type = ATSType.ASHBY
                            detected_strategy = "Embedded Ashby Script"
                        elif re.search(r'smartrecruiters\.com', html, re.I):
                            ats_type = ATSType.SMARTRECRUITERS
                            detected_strategy = "Embedded SmartRecruiters Script"
                        elif re.search(r'workable\.com', html, re.I):
                            ats_type = ATSType.WORKABLE
                            detected_strategy = "Embedded Workable Widget"
                        elif re.search(r'bamboohr\.com', html, re.I):
                            ats_type = ATSType.BAMBOOHR
                            detected_strategy = "Embedded BambooHR Board"
                        elif "__NEXT_DATA__" in html:
                            ats_type = ATSType.NEXTJS
                            detected_strategy = "Next.js Embedded State (__NEXT_DATA__)"
                        elif soup.find("script", type="application/ld+json", string=re.compile(r'JobPosting', re.I)):
                            ats_type = ATSType.GENERIC
                            detected_strategy = "Embedded Schema.org (JSON-LD JobPosting)"
                        elif soup.find(class_=WP_JOB_SIGNATURES) or soup.find("article", class_=re.compile(r'job', re.I)):
                            ats_type = ATSType.GENERIC
                            detected_strategy = "WordPress / Custom CMS Job Board"
                        else:
                            ats_type = ATSType.GENERIC
                            detected_strategy = "Adaptive DOM / CSS Heuristic"
                    else:
                        ats_type = ATSType.GENERIC
                        detected_strategy = "Adaptive DOM / CSS Heuristic"
            except Exception as probe_err:
                ats_type = ATSType.GENERIC
                detected_strategy = "Generic Fallback (Connection Error)"
                err_str = str(probe_err)
                if "timeout" in err_str.lower():
                    diagnostic_details = {
                        "is_blocked": False,
                        "block_type": "TIMEOUT",
                        "explanation": f"Connection probe timed out connecting to {urlparse(safe_url).netloc}. The server took longer than 6 seconds to respond.",
                        "suggestion": "Check if the website is accessible in your browser. The host may be experiencing downtime or rate limiting.",
                    }

        known_ats_list = [
            ATSType.GREENHOUSE,
            ATSType.LEVER,
            ATSType.ASHBY,
            ATSType.WORKDAY,
            ATSType.ULTIPRO,
            ATSType.PAYCOM,
            ATSType.DARWINBOX,
            ATSType.SMARTRECRUITERS,
            ATSType.WORKABLE,
            ATSType.BAMBOOHR,
            ATSType.EAZERECRUIT,
            ATSType.NEXTJS,
            ATSType.HASH_SPA,
            ATSType.AGGREGATOR,
            ATSType.JOBLEADS,
            ATSType.FINANCEJOBS,
            ATSType.FIND_REMOTE_ACCOUNTING_JOBS,
            ATSType.ACCA,
        ]

        if "jobleads.com" in safe_url.lower() or ats_type == ATSType.JOBLEADS:
            ats_type = ATSType.JOBLEADS
            scraper_type = ScraperType.ATS
            scraper = JobLeadsScraper()
            detected_strategy = "JobLeads Directory / Nuxt 3 Engine"
        elif "financejobs.net" in safe_url.lower() or ats_type == ATSType.FINANCEJOBS:
            ats_type = ATSType.FINANCEJOBS
            scraper_type = ScraperType.ATS
            scraper = FinanceJobsScraper()
            detected_strategy = "FinanceJobs Network Search API"
        elif "findremoteaccountingjobs.com" in safe_url.lower() or ats_type == ATSType.FIND_REMOTE_ACCOUNTING_JOBS:
            ats_type = ATSType.FIND_REMOTE_ACCOUNTING_JOBS
            scraper_type = ScraperType.ATS
            from app.scrapers.findremoteaccountingjobs import FindRemoteAccountingJobsScraper
            scraper = FindRemoteAccountingJobsScraper()
            detected_strategy = "FindRemoteAccountingJobs Dedicated Adapter"
            page_title = "Find Remote Accounting Jobs"
        elif "accaglobal.com" in safe_url.lower() or ats_type == ATSType.ACCA:
            ats_type = ATSType.ACCA
            scraper_type = ScraperType.ATS
            from app.scrapers.aggregators.acca import AccaGlobalScraper
            scraper = AccaGlobalScraper()
            detected_strategy = "ACCA Careers Madgex OpenSearch Syndication"
            page_title = "ACCA Global Careers"
        else:
            scraper_type = ScraperType.ATS if ats_type in known_ats_list else ScraperType.GENERIC
            scraper = cls.get_scraper_for_type(ats_type)
        
        extracted_jobs: List[ExtractedJob] = []

        # If already identified as blocked by Cloudflare, skip the 25s slow Playwright timeout
        is_blocked = diagnostic_details and diagnostic_details.get("is_blocked", False)
        if not is_blocked:
            try:
                try:
                    extracted_jobs = await asyncio.wait_for(scraper.scrape(safe_url, job_limit=5), timeout=25.0)
                except TypeError:
                    extracted_jobs = await asyncio.wait_for(scraper.scrape(safe_url), timeout=25.0)
            except Exception:
                if ats_type != ATSType.GENERIC:
                    generic_scraper = GenericHeuristicScraper()
                    try:
                        extracted_jobs = await asyncio.wait_for(generic_scraper.scrape(safe_url, job_limit=5), timeout=25.0)
                    except Exception:
                        extracted_jobs = []
                else:
                    extracted_jobs = []

        if not page_title:
            if "jobleads.com" in safe_url.lower() or ats_type == ATSType.JOBLEADS:
                country_m = re.search(r"^https?://[^/]+/([a-z]{2})", safe_url.lower())
                c_label = f" ({country_m.group(1).upper()})" if country_m else ""
                page_title = f"JobLeads Portal{c_label}"
            elif "financejobs.net" in safe_url.lower() or ats_type == ATSType.FINANCEJOBS:
                page_title = "FinanceJobs Network"
            elif ats_type != ATSType.UNKNOWN:
                netloc = urlparse(safe_url).netloc.replace("www.", "").split(".")[0].title()
                page_title = f"{netloc} ({ats_type.value})"

        if extracted_jobs:
            confidence = 0.98 if scraper_type == ScraperType.ATS else (0.92 if "JSON-LD" in detected_strategy or "WordPress" in detected_strategy else 0.88)
            for j in extracted_jobs:
                if j.apply_url and not (j.apply_url.startswith("http://") or j.apply_url.startswith("https://")):
                    j.apply_url = urljoin(safe_url, j.apply_url)
        else:
            confidence = 0.50 if is_blocked else (0.90 if scraper_type == ScraperType.ATS else 0.85)
            if not diagnostic_details:
                domain_name = urlparse(safe_url).netloc
                diagnostic_details = {
                    "is_blocked": False,
                    "block_type": "EMPTY_CATALOG",
                    "explanation": f"The analyzer connected to {domain_name}, but did not find structured job cards or recognized ATS schemas on this specific URL.",
                    "suggestion": "If this is a general homepage or directory, try providing a direct link to the '/jobs', '/careers', or search results page."
                }

        return scraper_type, ats_type, detected_strategy, extracted_jobs, confidence, page_title, diagnostic_details, warning_reason
