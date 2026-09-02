import pytest
from sqlalchemy import select
from app.models.source import Source, ScraperType, ATSType, HealthStatus
from app.scrapers.base import ExtractedJob
from app.scrapers.deduplicator import compute_dedup_hash, upsert_canonical_job


def test_compute_dedup_hash():
    # Same company and title with minor punctuation / case variations produce identical hash
    hash1 = compute_dedup_hash("Stripe, Inc.", "Senior Backend Engineer", "San Francisco, CA")
    hash2 = compute_dedup_hash("stripe", "senior backend engineer", "San Francisco, CA")
    assert hash1 == hash2


@pytest.mark.asyncio
async def test_upsert_canonical_job(db_session):
    source = Source(
        name="Test Board",
        url="https://boards.greenhouse.io/test",
        scraper_type=ScraperType.ATS,
        ats_type=ATSType.GREENHOUSE,
        health_status=HealthStatus.HEALTHY,
    )
    db_session.add(source)
    await db_session.commit()
    await db_session.refresh(source)

    extracted = ExtractedJob(
        title="Staff Data Engineer",
        company="Snowflake",
        location="San Mateo, CA",
        remote_type="HYBRID",
        salary_raw="$200k - $240k",
        apply_url="https://example.com/job/101",
        external_job_id="101",
        confidence_score=0.95,
    )

    # First insert -> is_new = True
    job, is_new = await upsert_canonical_job(db_session, source.id, extracted)
    await db_session.commit()
    assert is_new is True
    assert job.title == "Staff Data Engineer"
    assert job.company == "Snowflake"

    # Second insert with same title/company -> is_new = False
    job2, is_new2 = await upsert_canonical_job(db_session, source.id, extracted)
    await db_session.commit()
    assert is_new2 is False
    assert job2.id == job.id

    # Third insert via URL match even if title text varies slightly
    extracted_variant = ExtractedJob(
        title="Staff Data Engineer (Core)",
        company="Snowflake Inc.",
        location="San Mateo, CA",
        apply_url="https://example.com/job/101", # Same URL
        external_job_id="101",
        confidence_score=0.96,
    )
    job3, is_new3 = await upsert_canonical_job(db_session, source.id, extracted_variant)
    await db_session.commit()
    assert is_new3 is False
    assert job3.id == job.id


@pytest.mark.asyncio
async def test_repeated_scrape_pipeline_deduplication(db_session):
    """Verifies that consecutive scrape runs on the same source produce 0 new jobs and N duplicates."""
    from sqlalchemy import func
    from app.models.job import Job
    from app.scrapers.base import ExtractedJob

    source = Source(
        name="Repetitive Feed",
        url="https://jobs.lever.co/testcompany",
        scraper_type=ScraperType.ATS,
        ats_type=ATSType.LEVER,
        health_status=HealthStatus.HEALTHY,
    )
    db_session.add(source)
    await db_session.commit()
    await db_session.refresh(source)

    mock_batch = [
        ExtractedJob(title=f"Engineer #{i}", company="TestCorp", location="Remote", apply_url=f"https://example.com/{i}", external_job_id=str(i))
        for i in range(1, 6)
    ]

    # --- Run 1 ---
    new_1 = 0
    dup_1 = 0
    for j in mock_batch:
        _, is_new = await upsert_canonical_job(db_session, source.id, j)
        if is_new:
            new_1 += 1
        else:
            dup_1 += 1
    await db_session.commit()

    assert new_1 == 5
    assert dup_1 == 0

    count_res = await db_session.execute(select(func.count(Job.id)))
    assert count_res.scalar() == 5

    # --- Run 2 (Exact same batch re-scraped) ---
    new_2 = 0
    dup_2 = 0
    for j in mock_batch:
        _, is_new = await upsert_canonical_job(db_session, source.id, j)
        if is_new:
            new_2 += 1
        else:
            dup_2 += 1
    await db_session.commit()

    assert new_2 == 0
    assert dup_2 == 5

    # Confirm canonical job count remains exactly 5
    count_res2 = await db_session.execute(select(func.count(Job.id)))
    assert count_res2.scalar() == 5
