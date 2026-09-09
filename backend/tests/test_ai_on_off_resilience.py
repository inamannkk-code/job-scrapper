import pytest
from app.scrapers.base import ExtractedJob
from app.services.ai_enricher import AIEnrichmentService


@pytest.mark.asyncio
async def test_ai_off_preserves_deterministic_job_without_network(monkeypatch):
    from app.models.app_settings import AppSettings
    from app.core.ai_client import AIClientService

    mock_settings = AppSettings(
        workspace_id="00000000-0000-0000-0000-000000000001",
        ai_enabled=False,
    )

    async def mock_get_settings(*args, **kwargs):
        return mock_settings

    monkeypatch.setattr(AIClientService, "get_settings_for_workspace", mock_get_settings)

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
async def test_ai_failure_fallback_graceful(monkeypatch):
    async def mock_enrich_fail(*args, **kwargs):
        raise RuntimeError("Simulated upstream AI provider failure")

    monkeypatch.setattr("app.services.ai_enricher.enrich_job_with_ai", mock_enrich_fail)

    job = ExtractedJob(
        title="Audit Senior",
        company="KPMG",
        location="Vancouver, BC",
        apply_url="https://example.com/jobs/2",
        confidence_score=0.90,
    )

    # Calling with simulated upstream failure should never throw or return None
    result = await AIEnrichmentService.enrich_job(
        raw_text="",
        current_job=job,
        workspace_id="00000000-0000-0000-0000-000000000001",
    )

    assert result is not None
    assert result.title == "Audit Senior"
    assert result.company == "KPMG"
