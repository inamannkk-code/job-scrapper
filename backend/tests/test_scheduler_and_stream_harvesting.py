import datetime
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from app.models.source import HealthStatus, ScheduleType, Source, SourceCurrentStatus
from app.scrapers.generic.heuristic import GenericHeuristicScraper
from app.workers.tasks import _async_check_and_trigger_scheduled_scrapes


@pytest.mark.asyncio
async def test_source_default_schedule_never(client):
    """Verifies that new sources default to NEVER (Manual Only) schedule."""
    create_resp = await client.post(
        "/api/v1/sources",
        json={
            "name": "Manual Career Board",
            "url": "https://example.com/careers/manual",
            "scraper_type": "GENERIC",
        },
    )
    assert create_resp.status_code == 200
    data = create_resp.json()
    assert data["schedule_type"] == "NEVER"
    assert data["is_auto_fetch_enabled"] is False
    assert data["schedule_cron"] is None
    source_id = data["id"]

    # Patch to EVERY_6_HOURS
    patch_resp = await client.patch(
        f"/api/v1/sources/{source_id}",
        json={"schedule_type": "EVERY_6_HOURS"},
    )
    assert patch_resp.status_code == 200
    updated_data = patch_resp.json()
    assert updated_data["schedule_type"] == "EVERY_6_HOURS"
    assert updated_data["is_auto_fetch_enabled"] is True
    assert updated_data["schedule_cron"] == "0 */6 * * *"

    # Patch back to NEVER
    patch_resp2 = await client.patch(
        f"/api/v1/sources/{source_id}",
        json={"schedule_type": "NEVER"},
    )
    assert patch_resp2.status_code == 200
    updated_data2 = patch_resp2.json()
    assert updated_data2["schedule_type"] == "NEVER"
    assert updated_data2["is_auto_fetch_enabled"] is False
    assert updated_data2["schedule_cron"] is None

    # Clean up
    await client.delete(f"/api/v1/sources/{source_id}")


@pytest.mark.asyncio
async def test_check_and_trigger_scheduled_scrapes(db_session):
    """Verifies Celery Beat scheduled task logic ignores NEVER and triggers due sources."""
    now = datetime.datetime.now(datetime.timezone.utc)
    one_day_ago = now - datetime.timedelta(days=1)

    # 1. Manual Only source (NEVER)
    src_manual = Source(
        name="Manual Source",
        url="https://example.com/manual-test",
        schedule_type=ScheduleType.NEVER,
        is_auto_fetch_enabled=False,
        schedule_cron=None,
        last_run_at=one_day_ago,
    )

    # 2. Due automated source (DAILY, last run 1 day ago)
    src_due = Source(
        name="Due Source",
        url="https://example.com/due-test",
        schedule_type=ScheduleType.DAILY,
        is_auto_fetch_enabled=True,
        schedule_cron="0 0 * * *",
        last_run_at=one_day_ago,
    )

    # 3. Not due automated source (DAILY, last run 5 minutes ago)
    src_recent = Source(
        name="Recent Source",
        url="https://example.com/recent-test",
        schedule_type=ScheduleType.DAILY,
        is_auto_fetch_enabled=True,
        schedule_cron="0 0 * * *",
        last_run_at=now - datetime.timedelta(minutes=5),
    )

    # 4. Paused source
    src_paused = Source(
        name="Paused Source",
        url="https://example.com/paused-test",
        schedule_type=ScheduleType.DAILY,
        is_auto_fetch_enabled=True,
        schedule_cron="0 0 * * *",
        health_status=HealthStatus.PAUSED,
        last_run_at=one_day_ago,
    )

    db_session.add_all([src_manual, src_due, src_recent, src_paused])
    await db_session.commit()
    await db_session.refresh(src_due)
    await db_session.refresh(src_manual)

    with patch("app.workers.tasks.run_source_scrape_task.delay") as mock_delay:
        result = await _async_check_and_trigger_scheduled_scrapes(db_session=db_session)
        assert src_due.id in result["source_ids"]
        assert src_manual.id not in result["source_ids"]
        assert src_recent.id not in result["source_ids"]
        assert src_paused.id not in result["source_ids"]
        mock_delay.assert_called_once_with(source_id=src_due.id)


@pytest.mark.asyncio
async def test_generic_scraper_stream_harvesting_mock():
    """Verifies that handle_infinite_scroll streams DOM snapshots across scroll cycles."""
    scraper = GenericHeuristicScraper()

    mock_page = AsyncMock()
    async def fake_evaluate(expr):
        if "scrollHeight" in expr:
            return 2000
        return None

    mock_page.evaluate = AsyncMock(side_effect=fake_evaluate)
    
    card_html = """
    <html>
        <body>
            <div class="job-card">
                <h2><a href="/jobs/financial-controller">Financial Controller</a></h2>
                <div class="location">Toronto, ON</div>
            </div>
        </body>
    </html>
    """
    mock_page.content = AsyncMock(return_value=card_html)

    urls, cards = await scraper.handle_infinite_scroll(
        page=mock_page,
        base_domain="https://example.com",
        page_url="https://example.com/careers",
        max_scrolls=3,
        settle_timeout_ms=10,
    )

    assert len(urls) == 1
    assert "https://example.com/jobs/financial-controller" in urls
    assert "https://example.com/jobs/financial-controller" in cards
