import pytest
from app.scrapers.base import ExtractedJob
from app.services.ai_enricher import AIEnrichmentService


@pytest.mark.asyncio
async def test_ai_off_preserves_deterministic_job_without_network():
    job = ExtractedJob(
        title="Senior Tax Manager",
        company="Deloitte",
        location="Toronto, ON",
        apply_url="https://example.com/jobs/1",
        confidence_score=0.95,
    )

    # When no active provider / AI is off
    enriched = await AIEnrichmentService.enrich_job(
        raw_text="Sample raw text",
        current_job=job,
        workspace_id="00000000-0000-0000-0000-000000000001",
    )

    assert enriched is not None
    assert enriched.title == "Senior Tax Manager"
    assert enriched.company == "Deloitte"
    assert enriched.location == "Toronto, ON"
    assert enriched.apply_url == "https://example.com/jobs/1"


@pytest.mark.asyncio
async def test_ai_failure_fallback_graceful():
    job = ExtractedJob(
        title="Audit Senior",
        company="KPMG",
        location="Vancouver, BC",
        apply_url="https://example.com/jobs/2",
        confidence_score=0.90,
    )

    # Calling with empty raw text / invalid provider response should never throw or return None
    result = await AIEnrichmentService.enrich_job(
        raw_text="",
        current_job=job,
        workspace_id="00000000-0000-0000-0000-000000000001",
    )

    assert result is not None
    assert result.title == "Audit Senior"
    assert result.company == "KPMG"
