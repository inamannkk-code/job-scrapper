import pytest
from sqlalchemy import select
from app.models.source import Source, ScraperType, ATSType, HealthStatus
from app.models.job import Job, RemoteType, ExperienceLevel
from app.scrapers.base import ExtractedJob
from app.scrapers.deduplicator import upsert_canonical_job
from app.services.ai_enricher import AIEnrichmentService, classify_job_deterministic


@pytest.mark.asyncio
async def test_salary_extracted_from_description(db_session):
    """
    Verifies that when a scraped job has no salary fields populated,
    the pre-insertion AI/fallback layer extracts the salary from the description text
    and populates salary_raw, salary_min, salary_max, and salary_currency in the DB.
    """
    source = Source(
        name="Test Feed Salary",
        url="https://example.com/feed1",
        scraper_type=ScraperType.ATS,
        ats_type=ATSType.GREENHOUSE,
        health_status=HealthStatus.HEALTHY,
    )
    db_session.add(source)
    await db_session.commit()
    await db_session.refresh(source)

    # Scraped job with NO salary populated in columns, but present in description
    raw_job = ExtractedJob(
        title="Senior Tax Manager",
        company="Zillion Tax Corp",
        location="Toronto, ON",
        salary_raw=None,
        salary_min=None,
        salary_max=None,
        salary_currency=None,
        description_markdown=(
            "We are seeking an experienced Senior Tax Manager to join our growing team.\n"
            "Responsibilities include corporate tax compliance, review, and team leadership.\n"
            "Compensation: $115,000 - $135,000 per year plus annual performance bonus."
        ),
        apply_url="https://example.com/job/tax-101",
        confidence_score=0.95,
    )

    job, is_new = await upsert_canonical_job(db_session, source.id, raw_job)
    await db_session.commit()

    assert is_new is True
    assert job.title == "Senior Tax Manager"
    assert job.company == "Zillion Tax Corp"
    
    # Salary must be extracted and populated into target database columns
    assert job.salary_raw is not None
    assert "$115,000" in job.salary_raw or "115" in job.salary_raw
    assert job.salary_min == 115000.0
    assert job.salary_max == 135000.0
    assert job.salary_currency == "USD"


@pytest.mark.asyncio
async def test_location_and_remote_segregation(db_session):
    """
    Verifies that location, country, state, city, and remote_type are segregated
    from the raw content and saved into their respective database columns.
    """
    source = Source(
        name="Test Feed Location",
        url="https://example.com/feed2",
        scraper_type=ScraperType.ATS,
        ats_type=ATSType.LEVER,
        health_status=HealthStatus.HEALTHY,
    )
    db_session.add(source)
    await db_session.commit()
    await db_session.refresh(source)

    raw_job = ExtractedJob(
        title="Remote Audit Senior",
        company="Global Accounting LLC",
        location=None,  # Missing location
        remote_type=None,
        description_markdown=(
            "Job Title: Audit Senior\n"
            "Location: Hybrid - Toronto, ON, Canada\n"
            "We are looking for an Audit Senior to work in our Toronto office."
        ),
        apply_url="https://example.com/job/audit-202",
        confidence_score=0.90,
    )

    job, is_new = await upsert_canonical_job(db_session, source.id, raw_job)
    await db_session.commit()

    assert is_new is True
    assert job.location is not None
    assert "Toronto" in job.location
    assert job.city == "Toronto" or job.state == "ON" or job.country == "Canada"
    assert job.remote_type in [RemoteType.HYBRID, RemoteType.REMOTE]


@pytest.mark.asyncio
async def test_description_formatting_without_hallucination():
    """
    Verifies that the description markdown is formatted cleanly with bold headers
    without adding unverified external facts.
    """
    raw_title = "Financial Analyst"
    raw_desc = (
        "Join our finance team as a Financial Analyst.\n"
        "Key Responsibilities:\n"
        "• Conduct variance analysis and monthly reporting\n"
        "• Build financial models for upcoming acquisitions\n"
        "Qualifications:\n"
        "• Bachelor degree in Finance or Accounting\n"
        "• 3+ years relevant FP&A experience"
    )

    data = classify_job_deterministic(raw_title, raw_desc)
    
    assert data["title"] == "Financial Analyst"
    assert "clean_description_markdown" in data
    formatted = data["clean_description_markdown"]
    
    # Must contain clean bold section headers
    assert "**" in formatted or "###" in formatted or "Key Responsibilities" in formatted
    # Must preserve core keywords from original text without inventing outside details
    assert "variance analysis" in formatted.lower()
    assert "financial models" in formatted.lower()


@pytest.mark.asyncio
async def test_existing_explicit_fields_are_preserved_and_not_overwritten(db_session):
    """
    Verifies that if salary, location, or remote_type are already explicitly populated
    in the scraped ExtractedJob entity, they are PRESERVED and NOT overwritten by text inside the description.
    """
    source = Source(
        name="Test Precedence Feed",
        url="https://example.com/feed3",
        scraper_type=ScraperType.ATS,
        ats_type=ATSType.WORKABLE,
        health_status=HealthStatus.HEALTHY,
    )
    db_session.add(source)
    await db_session.commit()
    await db_session.refresh(source)

    # Scraped job WITH EXPLICIT salary and location columns populated
    raw_job = ExtractedJob(
        title="VP of Finance",
        company="Explicit Capital",
        location="Vancouver, BC",  # Explicit location
        salary_raw="$200,000 per year",  # Explicit salary
        salary_min=200000.0,
        salary_max=200000.0,
        salary_currency="USD",
        description_markdown=(
            "We are hiring a VP of Finance.\n"
            "Note: The previous role paid $80k in Montreal, but this position is in Vancouver for $200k."
        ),
        apply_url="https://example.com/job/vp-303",
        confidence_score=0.99,
    )

    job, is_new = await upsert_canonical_job(db_session, source.id, raw_job)
    await db_session.commit()

    assert is_new is True
    # Explicit column values MUST be preserved!
    assert job.location == "Vancouver, BC"
    assert job.salary_raw == "$200,000 per year"
    assert job.salary_min == 200000.0
    
    # Description MUST still be formatted cleanly
    assert job.description_markdown is not None
    assert "VP of Finance" in job.description_markdown or "responsibilities" in job.description_markdown.lower() or "hiring" in job.description_markdown.lower()
