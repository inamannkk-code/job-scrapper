from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional


class DetailReferenceType(str, Enum):
    HREF = "href"
    DATA_HREF = "data-href"
    DATA_URL = "data-url"
    DATA_JOB_ID = "data-job-id"
    JSON_LD = "json-ld"
    ONCLICK = "onclick"
    BUTTON = "button"
    MODAL = "modal"
    API = "api"
    DIRECT_URL = "direct-url"


@dataclass
class DetailReference:
    """Represents a pointer or action to access the full job detail page/modal."""
    ref_type: DetailReferenceType
    value: str
    card_selector: Optional[str] = None
    button_text: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class JobCandidate:
    """
    Intermediate listing candidate discovered during listing-page traversal.
    Decouples initial discovery from full detail-page extraction.
    """
    title: Optional[str]
    listing_url: str
    source: str
    company: Optional[str] = None
    location: Optional[str] = None
    salary: Optional[str] = None
    detail_reference: Optional[DetailReference] = None
    raw_text: Optional[str] = None
    expected_total_count: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
