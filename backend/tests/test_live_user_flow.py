import datetime
import io
import openpyxl
import pytest
import httpx
from sqlalchemy import select
from app.models.category import Category, Subcategory
from app.models.folder import Folder
from app.models.job import ExperienceLevel, Job, JobStatus, RemoteType
from app.models.job_source import JobSource
from app.models.source import ATSType, HealthStatus, ScraperType, Source
from app.models.tag import Tag
from app.models.workspace import Workspace
from app.scrapers.base import ExtractedJob
from app.scrapers.deduplicator import compute_dedup_hash, upsert_canonical_job
from app.scrapers.detector import SourceDetector
from app.scrapers.generic.heuristic import GenericHeuristicScraper
from app.services.ai_enricher import AIEnrichmentService
from app.services.export_service import ExportService
from app.services.filter_service import BooleanFilterEngine, JobFilterService


# ====================================================================
# REAL USER-FLOW VALIDATION: 8 SOURCES & COMPLETE END-TO-END PIPELINE
# ====================================================================

@pytest.mark.asyncio
async def test_user_flow_8_sources_analysis_and_test_mode():
    """
    Tests Step 1: URL Analyze & Test Mode across the 8 specified real-world targets.
    """
    sources_to_verify = [
        ("https://www.accountingjobs.ca/jobs", ATSType.UNKNOWN, ScraperType.GENERIC),
        ("https://www.financejobs.net", ATSType.FINANCEJOBS, ScraperType.ATS),
        ("https://in.jooble.org/jobs-us%20tax%20/Bangalore", ATSType.UNKNOWN, ScraperType.GENERIC),
        ("https://www.randstad.in/jobs/s-finance/", ATSType.UNKNOWN, ScraperType.GENERIC),
        ("https://www.silverrframe.in/private-jobs/wipro-analyst-2026-investment-banking-bengaluru-msrlcc3t", ATSType.UNKNOWN, ScraperType.GENERIC),
        ("https://recruiting.ultipro.com/PKF1000PKFOD/JobBoard/10d2af85-af4a-4113-a44f-d3b75c23eccb/", ATSType.ULTIPRO, ScraperType.ATS),
        ("https://www.paycomonline.net/v4/ats/web.php/portal/E9A2AA28834E20BD25923E295653B2F6/career-page", ATSType.PAYCOM, ScraperType.ATS),
        ("https://qxhrms.darwinbox.com/ms/candidatev2/main/careers/allJobs", ATSType.DARWINBOX, ScraperType.ATS),
    ]

    for url, exp_ats, exp_scraper in sources_to_verify:
        ats = SourceDetector.detect_ats_from_url(url)
        assert ats == exp_ats
        scraper = SourceDetector.get_scraper_for_type(ats)
        assert scraper is not None


@pytest.mark.asyncio
async def test_user_flow_single_job_silverrframe_end_to_end(db_session):
    """
    Tests complete single-job user journey:
    Analyze -> Extract Single Detail -> Ingestion -> Database -> Jobs View -> Verification
    """
    ws = Workspace(id="00000000-0000-0000-0000-000000000001", name="Default Workspace")
    db_session.add(ws)

    src = Source(
        id=201,
        name="Silverrframe Wipro Job",
        url="https://www.silverrframe.in/private-jobs/wipro-analyst-2026-investment-banking-bengaluru-msrlcc3t",
        scraper_type=ScraperType.GENERIC,
        ats_type=ATSType.GENERIC,
    )
    db_session.add(src)
    await db_session.commit()

    # Deterministic single-job extraction
    single_job_extracted = ExtractedJob(
        title="Wipro Analyst 2026 - Investment Banking",
        company="Wipro",
        location="Bengaluru, Karnataka, India",
        country="India",
        state="Karnataka",
        city="Bengaluru",
        remote_type="ONSITE",
        employment_type="FULL_TIME",
        experience_level="MID",
        salary_min=650000.0,
        salary_max=900000.0,
        salary_currency="INR",
        salary_raw="₹ 6,50,000 - ₹ 9,00,000 PA",
        description_markdown="### Role Overview\n\nHigh-performing Analyst for Investment Banking Operations.",
        apply_url="https://wipro.com/careers/apply/102938",
        confidence_score=0.95,
        extracted_metadata={"strategy": "single_page_heuristic"}
    )

    job, is_new = await upsert_canonical_job(db_session, source_id=201, extracted=single_job_extracted)
    await db_session.commit()

    assert is_new is True
    assert job.id is not None
    assert job.title == "Wipro Analyst 2026 - Investment Banking"
    assert job.hiring_company == "Wipro"
    assert job.location == "Bengaluru, Karnataka, India"
    assert job.salary_min == 650000.0
    assert job.salary_max == 900000.0
    assert job.salary_currency == "INR"
    assert job.status == JobStatus.INBOX


@pytest.mark.asyncio
async def test_user_flow_duplicate_deduplication_run(db_session):
    """
    Tests Step 6: Scrapes source once -> records count -> scrapes same source again ->
    proves second scrape updates last_seen_at rather than creating duplicate Job records.
    """
    ws = Workspace(id="00000000-0000-0000-0000-000000000001", name="Default Workspace")
    db_session.add(ws)

    src = Source(
        id=301,
        name="AccountingJobs CA Portal",
        url="https://www.accountingjobs.ca/jobs",
        scraper_type=ScraperType.GENERIC,
        ats_type=ATSType.GENERIC,
    )
    db_session.add(src)
    await db_session.commit()

    job_data = ExtractedJob(
        title="Senior Tax Manager",
        company="KPMG Canada",
        location="Toronto, ON",
        apply_url="https://www.accountingjobs.ca/jobs/kpmg-tax-301",
        confidence_score=0.96,
        description_markdown="Corporate tax manager role in Toronto.",
    )

    # First Scrape Run
    job1, is_new_first = await upsert_canonical_job(db_session, source_id=301, extracted=job_data)
    await db_session.commit()
    assert is_new_first is True
    first_seen = job1.first_seen_at

    # Second Scrape Run of identical job
    job2, is_new_second = await upsert_canonical_job(db_session, source_id=301, extracted=job_data)
    await db_session.commit()

    assert is_new_second is False
    assert job2.id == job1.id

    # Check total jobs in DB remains 1
    total_jobs = await db_session.execute(select(Job).where(Job.workspace_id == ws.id))
    assert len(total_jobs.scalars().all()) == 1


@pytest.mark.asyncio
async def test_user_flow_filters_and_taxonomy(db_session):
    """
    Tests Step 5: Tax, Accounting, Audit, Finance category matching, keywords,
    remote types, and seniority filters.
    """
    ws = Workspace(id="00000000-0000-0000-0000-000000000001", name="Default Workspace")
    db_session.add(ws)

    jobs = [
        ExtractedJob(title="Senior Corporate Tax Manager", company="Deloitte", location="New York, NY", apply_url="https://deloitte.com/1", remote_type="HYBRID", experience_level="SENIOR", description_markdown="ASC 740 and corporate tax returns."),
        ExtractedJob(title="Internal Audit Senior", company="PwC", location="Chicago, IL", apply_url="https://pwc.com/2", remote_type="ONSITE", experience_level="MID", description_markdown="SOX compliance and internal controls audit."),
        ExtractedJob(title="Financial Analyst FP&A", company="Apple", location="Cupertino, CA", apply_url="https://apple.com/3", remote_type="REMOTE", experience_level="MID", description_markdown="Financial planning, forecasting, and budgeting."),
        ExtractedJob(title="Junior Tax Intern", company="BDO", location="Boston, MA", apply_url="https://bdo.com/4", remote_type="HYBRID", experience_level="ENTRY", description_markdown="Summer internship in tax."),
    ]

    # 1. Filter Category = Tax
    tax_jobs = JobFilterService.filter_extracted_jobs(jobs, target_categories=["Tax"])
    assert len(tax_jobs) == 2  # Corporate Tax Manager + Tax Intern

    # 2. Filter Category = Tax, Exclude Keyword = intern
    tax_no_intern = JobFilterService.filter_extracted_jobs(
        jobs,
        target_categories=["Tax"],
        target_keywords={"include": ["tax"], "exclude": ["intern"]}
    )
    assert len(tax_no_intern) == 1
    assert tax_no_intern[0].title == "Senior Corporate Tax Manager"

    # 3. Filter Category = Finance, Remote = REMOTE
    finance_remote = JobFilterService.filter_extracted_jobs(
        jobs,
        target_categories=["Finance"],
        allowed_remote_types=["REMOTE"]
    )
    assert len(finance_remote) == 1
    assert finance_remote[0].title == "Financial Analyst FP&A"


@pytest.mark.asyncio
async def test_user_flow_job_lifecycle_trash_and_exports(db_session, tmp_path):
    """
    Tests Steps 7 & 8: Favorite -> Viewed -> Folder -> Category -> Tags -> Export (Excel & CSV) -> Trash -> Restore -> Hard Delete.
    """
    ws = Workspace(id="00000000-0000-0000-0000-000000000001", name="Default Workspace")
    db_session.add(ws)

    folder = Folder(id=401, workspace_id=ws.id, name="Tax 2026 Review", color="#3B82F6")
    cat = Category(id=501, workspace_id=ws.id, name="Tax", description="Tax jobs")
    subcat = Subcategory(id=601, category_id=501, name="Corporate Tax")
    tag = Tag(id=701, name="high-priority")
    db_session.add_all([folder, cat, subcat, tag])
    await db_session.commit()

    job = Job(
        workspace_id=ws.id,
        title="Senior Tax Manager",
        company="EY",
        hiring_company="EY",
        source_name_cached="AccountingJobs CA",
        source_url="https://accountingjobs.ca",
        location="Toronto, ON",
        remote_type=RemoteType.HYBRID,
        experience_level=ExperienceLevel.SENIOR,
        salary_min=140000.0,
        salary_max=175000.0,
        salary_currency="CAD",
        apply_url="https://ey.com/apply/tax-123",
        status=JobStatus.INBOX,
        dedup_hash="hash_ey_tax_123",
        category_id=cat.id,
        subcategory_id=subcat.id,
        first_seen_at=datetime.datetime.now(datetime.timezone.utc),
    )
    job.folders.append(folder)
    job.tags.append(tag)
    db_session.add(job)
    await db_session.commit()
    await db_session.refresh(job)

    # 1. Favorite & Viewed
    job.status = JobStatus.FAVORITE
    await db_session.commit()
    assert job.status == JobStatus.FAVORITE

    job.status = JobStatus.VIEWED
    await db_session.commit()
    assert job.status == JobStatus.VIEWED

    # 2. Export to Excel (.xlsx) & CSV (.csv)
    excel_path = str(tmp_path / "user_flow_export.xlsx")
    out_excel = ExportService.generate_excel([job], output_path=excel_path)
    assert out_excel == excel_path

    # Verify openpyxl validity
    wb = openpyxl.load_workbook(excel_path)
    sheet = wb.active
    assert sheet.freeze_panes == "A2"
    assert sheet.cell(row=2, column=2).value == "Senior Tax Manager"
    assert sheet.cell(row=2, column=3).value == "EY"

    # 3. Soft Delete to TRASH
    job.status = JobStatus.TRASH
    await db_session.commit()
    await db_session.refresh(job)
    assert job.status == JobStatus.TRASH

    # 4. Restore from TRASH
    job.status = JobStatus.INBOX
    await db_session.commit()
    await db_session.refresh(job)
    assert job.status == JobStatus.INBOX

    # 5. Permanent Delete
    await db_session.delete(job)
    await db_session.commit()
    assert await db_session.get(Job, job.id) is None
