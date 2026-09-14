import logging
import re
from typing import Optional, Dict, Any, List
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup, Tag
from app.core.job_candidate import JobCandidate, DetailReference, DetailReferenceType

logger = logging.getLogger(__name__)

ACTION_TEXT_PATTERNS = [
    re.compile(r"details\s*/\s*apply", re.I),
    re.compile(r"view\s+details?", re.I),
    re.compile(r"view\s+job", re.I),
    re.compile(r"read\s+more", re.I),
    re.compile(r"job\s+details?", re.I),
    re.compile(r"more\s+details?", re.I),
    re.compile(r"see\s+job", re.I),
    re.compile(r"apply\s+now", re.I),
    re.compile(r"apply", re.I),
]

ONCLICK_URL_PATTERN = re.compile(
    r"(?:window\.location(?:\.href)?|location\.href|window\.open)\s*=\s*['\"]([^'\"]+)['\"]|"
    r"(?:window\.open)\(\s*['\"]([^'\"]+)['\"]",
    re.I,
)


class UniversalDetailResolver:
    """
    Universal DetailResolver that determines the exact detail page URL or action
    for any JobCandidate across diverse portal structures.
    """

    @classmethod
    def resolve_from_element(cls, elem: Tag, base_url: str) -> Optional[str]:
        """
        Scans a candidate DOM card element to extract the most accurate detail URL.
        Priority:
        1. Action link matching keywords (Details/Apply, View details, etc.)
        2. Direct href attribute on elem itself
        3. data-href / data-url / data-job-url
        4. Anchor with job-like path (/job/, /jobs/, /vacancy/, .asp, etc.)
        5. data-job-id / data-id
        6. onclick navigation script
        """
        # 1. Action links/buttons inside element
        for a in elem.find_all(["a", "button", "span", "div"]):
            text = a.get_text(" ", strip=True)
            if any(p.search(text) for p in ACTION_TEXT_PATTERNS):
                href = a.get("href") or a.get("data-href") or a.get("data-url")
                if href and not href.startswith(("#", "javascript:")):
                    return urljoin(base_url, href)

                # Check onclick
                onclick = a.get("onclick", "")
                m = ONCLICK_URL_PATTERN.search(onclick)
                if m:
                    target = m.group(1) or m.group(2)
                    if target:
                        return urljoin(base_url, target)

        # 2. Check elem's own href/data attributes
        href = elem.get("href")
        if href and not href.startswith(("#", "javascript:")):
            return urljoin(base_url, href)

        for attr in ["data-href", "data-url", "data-job-url", "data-target"]:
            val = elem.get(attr)
            if val and not val.startswith(("#", "javascript:")):
                return urljoin(base_url, val)

        # 3. Look for anchors with typical job URLs
        for a in elem.find_all("a", href=True):
            raw_href = a["href"].strip()
            if not raw_href or raw_href.startswith(("#", "javascript:")):
                continue

            parsed = urlparse(raw_href)
            path_lower = parsed.path.lower()

            if any(seg in path_lower for seg in ["/job/", "/jobs/", "/vacancy/", "/vacancies/", "/position/", "/career/", "/careers/"]):
                # Avoid generic category hub paths
                if path_lower not in ["/jobs", "/jobs/", "/careers", "/careers/"]:
                    return urljoin(base_url, raw_href)

            if raw_href.endswith(".asp") or raw_href.endswith(".html"):
                return urljoin(base_url, raw_href)

        # 4. Check data-job-id on element or its children
        job_id = elem.get("data-job-id") or elem.get("data-id") or elem.get("data-jobid")
        if not job_id:
            child_with_id = elem.find(attrs={"data-job-id": True}) or elem.find(attrs={"data-id": True})
            if child_with_id:
                job_id = child_with_id.get("data-job-id") or child_with_id.get("data-id")

        if job_id:
            parsed_base = urlparse(base_url)
            # Default convention
            return f"{parsed_base.scheme}://{parsed_base.netloc}/job/{job_id}"

        # 5. Check onclick on the root card element
        onclick = elem.get("onclick", "")
        if onclick:
            m = ONCLICK_URL_PATTERN.search(onclick)
            if m:
                target = m.group(1) or m.group(2)
                if target:
                    return urljoin(base_url, target)

        return None

    @classmethod
    def resolve_candidate_url(cls, candidate: JobCandidate) -> Optional[str]:
        """
        Resolves a JobCandidate to an absolute detail page URL.
        """
        # If candidate already has an explicit valid detail reference URL
        if candidate.detail_reference:
            ref = candidate.detail_reference
            if ref.ref_type in (
                DetailReferenceType.HREF,
                DetailReferenceType.DATA_HREF,
                DetailReferenceType.DATA_URL,
                DetailReferenceType.DIRECT_URL,
            ):
                return urljoin(candidate.listing_url, ref.value)

            if ref.ref_type == DetailReferenceType.DATA_JOB_ID:
                parsed = urlparse(candidate.listing_url)
                return f"{parsed.scheme}://{parsed.netloc}/job/{ref.value}"

            if ref.ref_type == DetailReferenceType.ONCLICK:
                m = ONCLICK_URL_PATTERN.search(ref.value)
                if m:
                    target = m.group(1) or m.group(2)
                    if target:
                        return urljoin(candidate.listing_url, target)

        # If raw HTML snippet exists, parse and extract
        if candidate.raw_text and ("<" in candidate.raw_text and ">" in candidate.raw_text):
            try:
                soup = BeautifulSoup(candidate.raw_text, "html.parser")
                resolved = cls.resolve_from_element(soup, candidate.listing_url)
                if resolved:
                    return resolved
            except Exception as e:
                logger.debug(f"Failed parsing raw_text for candidate detail URL: {e}")

        return None
