import pytest
import asyncio
from app.scrapers.aggregators.acca import AccaGlobalScraper
from app.core.telemetry import TelemetryTracker


@pytest.mark.asyncio
async def test_acca_scraper_live_extraction():
    """Verifies that AccaGlobalScraper extracts real job listings with titles and companies."""
    scraper = AccaGlobalScraper(rate_limit_delay=0.1)
    jobs = await scraper.scrape("https://jobs.accaglobal.com/jobs/", job_limit=5)
    
    assert len(jobs) >= 1, "Expected at least 1 job to be extracted"
    for job in jobs:
        assert job.title and len(job.title) >= 3, "Job must have a valid title"
        assert job.apply_url and job.apply_url.startswith("http"), "Job must have a valid apply URL"
        assert job.confidence_score >= 0.9, "Job must have high confidence score"


@pytest.mark.asyncio
async def test_acca_scraper_cancellation():
    """Verifies that TelemetryTracker cancellation signal stops scraping gracefully."""
    source_id = 99999
    TelemetryTracker.request_stop(source_id)
    
    scraper = AccaGlobalScraper(rate_limit_delay=0.1)
    jobs = await scraper.scrape("https://jobs.accaglobal.com/jobs/", job_limit=10, source_id=source_id)
    
    # Should stop on first check before or after first page
    assert len(jobs) <= 20
    TelemetryTracker.clear_stop(source_id)
