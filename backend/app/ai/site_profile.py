import json
import os
import logging
from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

PROFILES_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../profiles/site_profiles")
)


@dataclass
class ListingProfile:
    card_selector: str
    title_selector: Optional[str] = None
    company_selector: Optional[str] = None
    location_selector: Optional[str] = None
    salary_selector: Optional[str] = None
    detail_action_selector: Optional[str] = None


@dataclass
class PaginationProfile:
    pagination_type: str = "path"  # "path" | "query" | "selector" | "none"
    pattern: Optional[str] = None
    next_selector: Optional[str] = None


@dataclass
class DetailProfile:
    title_selector: Optional[str] = None
    description_selector: Optional[str] = None
    company_selector: Optional[str] = None
    apply_selector: Optional[str] = None


@dataclass
class SiteProfile:
    domain: str
    listing: ListingProfile
    pagination: PaginationProfile = field(default_factory=PaginationProfile)
    detail: DetailProfile = field(default_factory=DetailProfile)
    last_verified: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class SiteProfileManager:
    """
    Manages loading, saving, and checking reusable site selector profiles.
    Saves profiles to disk so deterministic selectors are reused without AI cost.
    """

    @classmethod
    def get_profile(cls, domain: str) -> Optional[SiteProfile]:
        clean_domain = domain.lower().replace("www.", "").strip()
        profile_path = os.path.join(PROFILES_DIR, f"{clean_domain}.json")
        if not os.path.exists(profile_path):
            return None

        try:
            with open(profile_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            listing_data = data.get("listing", {})
            listing = ListingProfile(
                card_selector=listing_data.get("card_selector", ""),
                title_selector=listing_data.get("title_selector"),
                company_selector=listing_data.get("company_selector"),
                location_selector=listing_data.get("location_selector"),
                salary_selector=listing_data.get("salary_selector"),
                detail_action_selector=listing_data.get("detail_action_selector"),
            )

            pag_data = data.get("pagination", {})
            pagination = PaginationProfile(
                pagination_type=pag_data.get("pagination_type", "path"),
                pattern=pag_data.get("pattern"),
                next_selector=pag_data.get("next_selector"),
            )

            det_data = data.get("detail", {})
            detail = DetailProfile(
                title_selector=det_data.get("title_selector"),
                description_selector=det_data.get("description_selector"),
                company_selector=det_data.get("company_selector"),
                apply_selector=det_data.get("apply_selector"),
            )

            return SiteProfile(
                domain=clean_domain,
                listing=listing,
                pagination=pagination,
                detail=detail,
                last_verified=data.get("last_verified"),
                metadata=data.get("metadata", {}),
            )
        except Exception as e:
            logger.error(f"Failed loading site profile for {clean_domain}: {e}")
            return None

    @classmethod
    def save_profile(cls, profile: SiteProfile):
        os.makedirs(PROFILES_DIR, exist_ok=True)
        clean_domain = profile.domain.lower().replace("www.", "").strip()
        profile_path = os.path.join(PROFILES_DIR, f"{clean_domain}.json")
        try:
            data = asdict(profile)
            with open(profile_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            logger.info(f"Saved site profile for {clean_domain} at {profile_path}")
        except Exception as e:
            logger.error(f"Failed saving site profile for {clean_domain}: {e}")
