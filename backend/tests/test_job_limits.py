import pytest
from app.models.source import ATSType, ScraperType
from app.schemas.source import SourceCreate
from app.scrapers.generic.heuristic import GenericHeuristicScraper


@pytest.mark.asyncio
async def test_heuristic_scraper_job_limit():
    scraper = GenericHeuristicScraper(rate_limit_delay=0.0)
    mock_urls = [f"https://example.com/job/{i}" for i in range(20)]
    mock_cards = {u: {"raw_title": f"Job {i}", "card_lines": []} for i, u in enumerate(mock_urls)}
    
    limited_results = await scraper._parse_all_job_details(
        detail_urls=mock_urls,
        cards_map=mock_cards,
        base_domain="https://example.com",
        default_company="Example Inc",
        job_limit=5,
    )
    assert len(limited_results) <= 5


def test_source_create_schema_job_limit():
    source_in = SourceCreate(
        name="Accounting Jobs Canada",
        url="https://www.accountingjobs.ca/jobs",
        scraper_type=ScraperType.GENERIC,
        ats_type=ATSType.GENERIC,
        job_limit=50,
        target_keywords={"job_limit": 50},
    )
    assert source_in.job_limit == 50
    assert source_in.target_keywords["job_limit"] == 50
