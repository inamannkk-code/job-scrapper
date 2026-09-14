import json
import logging
import re
from typing import Optional, Dict, Any
from bs4 import BeautifulSoup
from app.ai.openrouter_client import generate_openrouter_completion
from app.ai.site_profile import SiteProfile, ListingProfile, PaginationProfile, DetailProfile, SiteProfileManager

logger = logging.getLogger(__name__)


async def clean_description_with_ai(raw_text: str) -> str:
    """
    Cleans messy descriptions into high-quality Markdown while strictly
    preserving genuine job details and removing ads, navigation, and boilerplate.
    """
    if not raw_text or len(raw_text.strip()) < 50:
        return raw_text

    system_prompt = (
        "You are an expert job description parser. "
        "Remove navigation, advertisements, cookie notices, social sharing, similar jobs, and duplicate boilerplate. "
        "Preserve headings, responsibilities, requirements, qualifications, benefits, salary, and application instructions. "
        "Format cleanly in GitHub Flavored Markdown. "
        "Do not invent or add information that is not in the source text."
    )

    prompt = f"Clean this job posting into structured Markdown:\n\n{raw_text[:8000]}"

    cleaned = await generate_openrouter_completion(
        prompt=prompt,
        system_prompt=system_prompt,
        json_mode=False,
        temperature=0.1,
        max_tokens=2000,
    )
    return cleaned.strip() if cleaned else raw_text


async def extract_missing_fields_with_ai(content: str) -> Dict[str, Any]:
    """
    Level 3 Fallback: Extracts structured fields when quality score is incomplete.
    Strictly instructs the LLM not to hallucinate.
    """
    system_prompt = (
        "You are a strict data extraction system. "
        "Extract only information explicitly present in the supplied job posting text. "
        "Do not guess. Do not invent missing information. "
        "Return null for any field that is not clearly stated."
    )

    prompt = f"""Extract job details from this text and return a JSON object:
{content[:7000]}

Expected JSON format:
{{
  "title": "string or null",
  "company": "string or null",
  "location": "string or null",
  "salary": "string or null",
  "employment_type": "string or null",
  "posted_date": "string or null",
  "closing_date": "string or null",
  "description": "string or null",
  "requirements": [],
  "benefits": [],
  "apply_url": "string or null"
}}"""

    res = await generate_openrouter_completion(
        prompt=prompt,
        system_prompt=system_prompt,
        json_mode=True,
        temperature=0.1,
    )
    if not res:
        return {}

    try:
        data = json.loads(res)
        return data if isinstance(data, dict) else {}
    except Exception as e:
        logger.warning(f"Failed parsing AI extracted JSON: {e}")
        return {}


async def discover_selectors_with_ai(sample_html: str, domain: str) -> Optional[SiteProfile]:
    """
    Analyzes an unknown HTML page structure using OpenRouter, discovers CSS selectors
    for job cards, title, company, location, detail action, and pagination, validates them,
    and caches a reusable SiteProfile.
    """
    if not sample_html or len(sample_html.strip()) < 100:
        return None

    soup = BeautifulSoup(sample_html, "html.parser")
    # Strip heavy script, style, svg to keep payload lightweight and cheap
    for s in soup(["script", "style", "svg", "path", "head", "noscript"]):
        s.decompose()

    body_snippet = str(soup.body)[:10000] if soup.body else sample_html[:10000]

    system_prompt = (
        "You are an expert web scraping engineer. "
        "Identify the repeating job listing card CSS selectors, title, company, location, "
        "and detail action / pagination from the provided HTML."
    )

    prompt = f"""Analyze this HTML from domain '{domain}' and discover the CSS selectors.
Return a valid JSON object matching this schema:
{{
  "card_selector": "CSS selector matching each repeating job card (e.g. .job-card, article.job, li.vacancy)",
  "title_selector": "CSS selector for job title relative to card (or absolute)",
  "company_selector": "CSS selector for company relative to card",
  "location_selector": "CSS selector for location relative to card",
  "salary_selector": "CSS selector for salary relative to card if present",
  "detail_action_selector": "CSS selector for the 'View details' / 'Apply' link or button",
  "pagination_selector": "CSS selector for next page link or button"
}}

HTML Snippet:
{body_snippet}"""

    res = await generate_openrouter_completion(
        prompt=prompt,
        system_prompt=system_prompt,
        json_mode=True,
        temperature=0.1,
    )
    if not res:
        return None

    try:
        selectors = json.loads(res)
        card_sel = selectors.get("card_selector")
        if not card_sel:
            return None

        # Validate that the card selector actually matches elements in the HTML
        cards = soup.select(card_sel)
        if not cards:
            logger.warning(f"AI discovered card selector '{card_sel}' yielded 0 elements on {domain}")
            return None

        logger.info(f"AI discovered valid selector '{card_sel}' ({len(cards)} matches) on {domain}")

        profile = SiteProfile(
            domain=domain,
            listing=ListingProfile(
                card_selector=card_sel,
                title_selector=selectors.get("title_selector"),
                company_selector=selectors.get("company_selector"),
                location_selector=selectors.get("location_selector"),
                salary_selector=selectors.get("salary_selector"),
                detail_action_selector=selectors.get("detail_action_selector"),
            ),
            pagination=PaginationProfile(
                next_selector=selectors.get("pagination_selector")
            ),
        )

        # Save profile for all subsequent deterministic scrapes
        SiteProfileManager.save_profile(profile)
        return profile
    except Exception as e:
        logger.error(f"Error in discover_selectors_with_ai for {domain}: {e}")
        return None
