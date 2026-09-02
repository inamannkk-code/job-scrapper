import pytest
from app.models.job import Job, JobStatus, RemoteType, ExperienceLevel


@pytest.mark.asyncio
async def test_health_endpoint(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


@pytest.mark.asyncio
async def test_sources_api_crud(client):
    # Create Source
    create_resp = await client.post(
        "/api/v1/sources",
        json={
            "name": "Stripe Careers",
            "url": "https://boards.greenhouse.io/stripe",
            "scraper_type": "ATS",
            "ats_type": "GREENHOUSE",
            "schedule_cron": "0 */4 * * *",
        },
    )
    assert create_resp.status_code == 200
    data = create_resp.json()
    assert data["name"] == "Stripe Careers"
    source_id = data["id"]

    # List Sources
    list_resp = await client.get("/api/v1/sources")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) >= 1

    # Delete Source
    del_resp = await client.delete(f"/api/v1/sources/{source_id}")
    assert del_resp.status_code == 200


@pytest.mark.asyncio
async def test_jobs_api_and_bulk_actions(client, db_session):
    job = Job(
        title="Senior Python Architect",
        company="Anthropic",
        location="San Francisco, CA",
        remote_type=RemoteType.REMOTE,
        experience_level=ExperienceLevel.LEAD,
        salary_min=240000.0,
        salary_max=320000.0,
        apply_url="https://anthropic.com/careers/1",
        status=JobStatus.UNVIEWED,
        dedup_hash="anthropic_python_sf",
    )
    db_session.add(job)
    await db_session.commit()
    await db_session.refresh(job)

    # List Jobs
    list_resp = await client.get("/api/v1/jobs?search=Python")
    assert list_resp.status_code == 200
    items = list_resp.json()["items"]
    assert len(items) == 1
    assert items[0]["title"] == "Senior Python Architect"

    # Bulk Action: Favorite
    bulk_resp = await client.post(
        "/api/v1/jobs/bulk",
        json={"job_ids": [job.id], "action": "favorite"},
    )
    assert bulk_resp.status_code == 200

    # Verify updated status
    get_resp = await client.get(f"/api/v1/jobs/{job.id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["status"] == "FAVORITE"


@pytest.mark.asyncio
async def test_dashboard_metrics(client, db_session):
    resp = await client.get("/api/v1/dashboard/metrics")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_jobs" in data
    assert "new_today" in data
    assert "health_breakdown" in data
