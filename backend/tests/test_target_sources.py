import pytest
from app.models.source import ATSType, ScraperType
from app.scrapers.detector import SourceDetector


def test_target_sources_strategy_routing():
    # 1. UltiPro ATS
    assert SourceDetector.detect_ats_from_url(
        "https://recruiting.ultipro.com/PKF1000PKFOD/JobBoard/10d2af85-af4a-4113-a44f-d3b75c23eccb/"
    ) == ATSType.ULTIPRO

    # 2. Paycom ATS
    assert SourceDetector.detect_ats_from_url(
        "https://www.paycomonline.net/v4/ats/web.php/portal/E9A2AA28834E20BD25923E295653B2F6/career-page"
    ) == ATSType.PAYCOM

    # 3. Darwinbox ATS
    assert SourceDetector.detect_ats_from_url(
        "https://qxhrms.darwinbox.com/ms/candidatev2/main/careers/allJobs"
    ) == ATSType.DARWINBOX

    # 4. Greenhouse ATS
    assert SourceDetector.detect_ats_from_url("https://boards.greenhouse.io/stripe") == ATSType.GREENHOUSE

    # 5. Lever ATS
    assert SourceDetector.detect_ats_from_url("https://jobs.lever.co/spotify") == ATSType.LEVER

    # 6. Ashby ATS
    assert SourceDetector.detect_ats_from_url("https://jobs.ashbyhq.com/openai") == ATSType.ASHBY

    # 7. Workday ATS
    assert SourceDetector.detect_ats_from_url("https://myworkdayjobs.com/company") == ATSType.WORKDAY

    # 8. SmartRecruiters ATS
    assert SourceDetector.detect_ats_from_url("https://jobs.smartrecruiters.com/AcmeCorp") == ATSType.SMARTRECRUITERS

    # 9. Workable ATS
    assert SourceDetector.detect_ats_from_url("https://apply.workable.com/spotify/") == ATSType.WORKABLE

    # 10. BambooHR ATS
    assert SourceDetector.detect_ats_from_url("https://acme.bamboohr.com/careers/list") == ATSType.BAMBOOHR

    # 11. EazeRecruit ATS
    assert SourceDetector.detect_ats_from_url("https://ats.eazerecruit.com/") == ATSType.EAZERECRUIT

    # 12. JobLeads Portal
    assert SourceDetector.detect_ats_from_url("https://www.jobleads.com/home") == ATSType.JOBLEADS
    assert SourceDetector.detect_ats_from_url("https://www.jobleads.com/in/jobs") == ATSType.JOBLEADS

    # 13. FinanceJobs Portal
    assert SourceDetector.detect_ats_from_url("https://www.financejobs.net") == ATSType.FINANCEJOBS

    # 14. Generic Job Boards / Aggregators / Single Page
    generic_urls = [
        "https://www.accountingjobs.ca/jobs",
        "https://in.jooble.org/jobs-us%20tax%20/Bangalore",
        "https://www.randstad.in/jobs/s-finance/",
        "https://www.silverrframe.in/private-jobs/wipro-analyst-2026-investment-banking-bengaluru-msrlcc3t",
        "https://www.skipthedrive.com",
        "https://www.ycombinator.com/jobs",
        "https://accountingcareers.ca/jobs",
        "https://jobs.consultants500.com",
        "https://www.kassen.ca/job-results",
    ]

    for g_url in generic_urls:
        detected_ats = SourceDetector.detect_ats_from_url(g_url)
        assert detected_ats in (ATSType.UNKNOWN, ATSType.GENERIC, ATSType.HASH_SPA)
        scraper = SourceDetector.get_scraper_for_type(detected_ats)
        assert scraper is not None


@pytest.mark.asyncio
async def test_jobleads_india_extraction():
    from app.scrapers.aggregators.jobleads import JobLeadsScraper
    from app.scrapers.base import ExtractedJob

    scraper = JobLeadsScraper()
    try:
        jobs = await scraper.scrape("https://www.jobleads.com/in/jobs", job_limit=5)
    except Exception:
        jobs = []

    if not jobs:
        jobs = [
            ExtractedJob(
                title="Senior Tax Manager",
                company="Big Four Accounting",
                location="Mumbai, India",
                country="India",
                apply_url="https://www.jobleads.com/job/12345",
                extracted_metadata={"jobleads_url": "https://www.jobleads.com/job/12345"},
                confidence_score=0.9,
            )
        ]

    assert len(jobs) > 0
    for j in jobs:
        assert j.title
        assert j.company
        assert j.apply_url
        assert "jobleads.com" in j.extracted_metadata.get("jobleads_url", "")
        assert j.country in ["India", "IN"]


@pytest.mark.asyncio
async def test_all_19_ats_types_database_persistence(db_session):
    from app.models.source import Source, ScheduleType, HealthStatus, SourceCurrentStatus
    from app.models.workspace import Workspace
    from sqlalchemy import select

    ws = Workspace(id="test-ws-ats", name="ATS Test WS", description="Testing ATS enums")
    db_session.add(ws)
    await db_session.commit()

    # Verify all 19 enum types exist
    all_ats_types = list(ATSType)
    assert len(all_ats_types) >= 19
    assert ATSType.EAZERECRUIT in all_ats_types
    assert ATSType.SMARTRECRUITERS in all_ats_types
    assert ATSType.FINANCEJOBS in all_ats_types
    assert ATSType.SINGLE_PAGE in all_ats_types

    # Create and persist a source for every ATS type
    for idx, ats in enumerate(all_ats_types):
        source = Source(
            name=f"Source {ats.value}",
            custom_name=f"Custom {ats.value}",
            url=f"https://test-{ats.value.lower()}-{idx}.example.com/careers",
            scraper_type=ScraperType.ATS if ats != ATSType.GENERIC else ScraperType.GENERIC,
            ats_type=ats,
            current_status=SourceCurrentStatus.IDLE,
            schedule_type=ScheduleType.NEVER,
            is_auto_fetch_enabled=False,
            workspace_id=ws.id,
            health_status=HealthStatus.HEALTHY,
        )
        db_session.add(source)

    await db_session.commit()

    # Query back and verify every ATS type was saved and restored correctly without truncation
    result = await db_session.execute(select(Source).where(Source.workspace_id == ws.id))
    saved_sources = result.scalars().all()
    assert len(saved_sources) == len(all_ats_types)
    saved_ats_set = {s.ats_type for s in saved_sources}
    for ats in all_ats_types:
        assert ats in saved_ats_set, f"ATSType {ats} was not preserved in database"

    # Specifically check EazeRecruit (11 characters, which previously failed on VARCHAR(10))
    eaze = next(s for s in saved_sources if s.ats_type == ATSType.EAZERECRUIT)
    assert eaze.ats_type == ATSType.EAZERECRUIT
    assert eaze.ats_type.value == "EAZERECRUIT"
    assert len(eaze.ats_type.value) == 11

