import datetime
import io
import openpyxl
import pytest
from bs4 import BeautifulSoup
from sqlalchemy import select
from app.models.category import Category, Subcategory
from app.models.folder import Folder
from app.models.job import ExperienceLevel, Job, JobStatus, RemoteType
from app.models.job_source import JobSource
from app.models.source import ATSType, HealthStatus, ScraperType, Source, SourceCurrentStatus
from app.models.tag import Tag
from app.models.workspace import Workspace
from app.scrapers.base import ExtractedJob
from app.scrapers.deduplicator import compute_dedup_hash, upsert_canonical_job
from app.scrapers.detector import SourceDetector
from app.scrapers.generic.heuristic import GenericHeuristicScraper
from app.services.ai_enricher import AIEnrichmentService
from app.services.export_service import ExportService
from app.services.filter_service import BooleanFilterEngine, JobFilterService


# ==========================================
# 1. SOURCE ACCEPTANCE MATRIX ROUTING TESTS
# ==========================================

@pytest.mark.parametrize(
    "url,expected_ats,expected_strategy",
    [
        (
            "https://recruiting.ultipro.com/PKF1000PKFOD/JobBoard/10d2af85-af4a-4113-a44f-d3b75c23eccb/",
            ATSType.ULTIPRO,
            "ULTIPRO",
        ),
        (
            "https://www.paycomonline.net/v4/ats/web.php/portal/E9A2AA28834E20BD25923E295653B2F6/career-page",
            ATSType.PAYCOM,
            "PAYCOM",
        ),
        (
            "https://qxhrms.darwinbox.com/ms/candidatev2/main/careers/allJobs",
            ATSType.DARWINBOX,
            "DARWINBOX",
        ),
        (
            "https://boards.greenhouse.io/stripe",
            ATSType.GREENHOUSE,
            "GREENHOUSE",
        ),
        (
            "https://jobs.lever.co/spotify",
            ATSType.LEVER,
            "LEVER",
        ),
        (
            "https://jobs.ashbyhq.com/openai",
            ATSType.ASHBY,
            "ASHBY",
        ),
        (
            "https://myworkdayjobs.com/wipro/careers",
            ATSType.WORKDAY,
            "WORKDAY",
        ),
        (
            "https://jobs.smartrecruiters.com/AcmeCorp",
            ATSType.SMARTRECRUITERS,
            "SMARTRECRUITERS",
        ),
        (
            "https://apply.workable.com/spotify/",
            ATSType.WORKABLE,
            "WORKABLE",
        ),
        (
            "https://acme.bamboohr.com/careers/list",
            ATSType.BAMBOOHR,
            "BAMBOOHR",
        ),
    ],
)
def test_acceptance_ats_sources_detection(url, expected_ats, expected_strategy):
    detected = SourceDetector.detect_ats_from_url(url)
    assert detected == expected_ats
    scraper = SourceDetector.get_scraper_for_type(detected)
    assert scraper is not None


# ==========================================
# 2. SINGLE JOB PAGE ACCEPTANCE TEST
# ==========================================

def test_silverrframe_single_job_page_extraction():
    """
    Tests single job page detection and extraction for:
    https://www.silverrframe.in/private-jobs/wipro-analyst-2026-investment-banking-bengaluru-msrlcc3t
    """
    html_fixture = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Wipro Analyst 2026 - Investment Banking Bengaluru | Silverrframe</title>
        <meta property="og:title" content="Wipro Analyst 2026 - Investment Banking Bengaluru" />
        <meta property="og:site_name" content="Silverrframe Jobs" />
    </head>
    <body>
        <article class="job-detail">
            <h1 class="job-title">Wipro Analyst 2026 - Investment Banking</h1>
            <div class="company-name">Company: Wipro</div>
            <div class="job-location">Location: Bengaluru, Karnataka, India</div>
            <div class="job-salary">Salary: ₹ 6,50,000 - ₹ 9,00,000 PA</div>
            <div class="job-description">
                <h3>Role Overview</h3>
                <p>We are seeking a high-performing Analyst for our Investment Banking Operations team in Bengaluru. Requires strong analytical, Excel, and financial reconciliation skills.</p>
                <p>Minimum qualifications: Bachelor's in Finance, Commerce, or related discipline.</p>
            </div>
            <a href="https://wipro.com/careers/apply/102938" class="btn-apply">Apply on Company Site</a>
        </article>
    </body>
    </html>
    """
    soup = BeautifulSoup(html_fixture, "html.parser")
    scraper = GenericHeuristicScraper()
    job = scraper._extract_single_job_from_page(
        soup=soup,
        url="https://www.silverrframe.in/private-jobs/wipro-analyst-2026-investment-banking-bengaluru-msrlcc3t",
        default_company="Silverrframe"
    )

    assert job is not None
    assert "Wipro Analyst" in job.title
    assert "Wipro" in job.company
    assert "Bengaluru" in job.location
    assert job.country == "India"
    assert job.apply_url == "https://wipro.com/careers/apply/102938"
    assert "Role Overview" in job.description_markdown
    assert job.confidence_score >= 0.90


# ==========================================
# 3. DUPLICATE & MULTI-SOURCE LINKING TEST
# ==========================================

@pytest.mark.asyncio
async def test_duplicate_multi_source_linking(db_session):
    """Verifies that the same job from multiple sources maps to 1 canonical Job with multiple JobSource records."""
    ws = Workspace(id="00000000-0000-0000-0000-000000000001", name="Default Workspace")
    db_session.add(ws)

    src1 = Source(id=101, name="Source A (Primary)", url="https://source-a.com/jobs", scraper_type=ScraperType.GENERIC, ats_type=ATSType.GENERIC)
    src2 = Source(id=102, name="Source B (Aggregator)", url="https://source-b.com/jobs", scraper_type=ScraperType.GENERIC, ats_type=ATSType.GENERIC)
    db_session.add_all([src1, src2])
    await db_session.commit()

    job_data_1 = ExtractedJob(
        title="Senior Corporate Tax Manager",
        company="PwC",
        location="Toronto, ON",
        apply_url="https://pwc.com/careers/tax-101",
        confidence_score=0.95,
        description_markdown="Initial brief description",
    )

    # First scrape from Source A
    job1, is_new1 = await upsert_canonical_job(db_session, source_id=101, extracted=job_data_1)
    await db_session.commit()
    assert is_new1 is True
    assert job1.id is not None

    # Second scrape of identical job from Source B (with richer description)
    job_data_2 = ExtractedJob(
        title="Senior Corporate Tax Manager",
        company="PwC Inc.",
        location="Toronto, ON",
        apply_url="https://source-b.com/redirect/pwc-tax-101",
        confidence_score=0.98,
        description_markdown="Updated comprehensive job description with salary and benefits.",
    )

    job2, is_new2 = await upsert_canonical_job(db_session, source_id=102, extracted=job_data_2)
    await db_session.commit()

    assert is_new2 is False
    assert job2.id == job1.id  # Same canonical job!

    # Check that job_sources has entries for both sources
    js_stmt = select(JobSource).where(JobSource.job_id == job1.id)
    js_res = await db_session.execute(js_stmt)
    job_sources = js_res.scalars().all()
    assert len(job_sources) == 2


# ==========================================
# 4. FILTER ENGINE ACCEPTANCE TEST
# ==========================================

def test_filter_engine_boolean_and_keyword_rules():
    job_tax = ExtractedJob(
        title="Senior Tax Manager",
        company="EY",
        location="New York, NY",
        apply_url="https://example.com/1",
        description_markdown="Corporate tax and ASC 740 provision specialist."
    )
    job_intern = ExtractedJob(
        title="Junior Tax Intern",
        company="PwC",
        location="Chicago, IL",
        apply_url="https://example.com/2",
        description_markdown="Summer internship in tax."
    )
    job_audit = ExtractedJob(
        title="Audit Senior Associate",
        company="Deloitte",
        location="Boston, MA",
        apply_url="https://example.com/3",
        description_markdown="Audit and assurance senior."
    )

    # Category filter
    filtered_tax = JobFilterService.filter_extracted_jobs([job_tax, job_intern, job_audit], target_categories=["Tax"])
    assert len(filtered_tax) == 2

    # Include/Exclude keywords
    filtered_no_intern = JobFilterService.filter_extracted_jobs(
        [job_tax, job_intern, job_audit],
        target_keywords={"include": ["tax"], "exclude": ["intern"]}
    )
    assert len(filtered_no_intern) == 1
    assert filtered_no_intern[0].title == "Senior Tax Manager"

    # Boolean query
    assert BooleanFilterEngine.evaluate("(Tax OR Audit) NOT Intern", "Senior Tax Manager EY") is True
    assert BooleanFilterEngine.evaluate("(Tax OR Audit) NOT Intern", "Junior Tax Intern PwC") is False


# ==========================================
# 5. COMPLETE JOB LIFECYCLE ACCEPTANCE TEST
# ==========================================

@pytest.mark.asyncio
async def test_complete_job_lifecycle_trash_restore_delete(db_session):
    ws = Workspace(id="00000000-0000-0000-0000-000000000001", name="Default Workspace")
    db_session.add(ws)

    job = Job(
        workspace_id=ws.id,
        title="Transfer Pricing Specialist",
        company="EY",
        hiring_company="EY",
        apply_url="https://ey.com/jobs/tp-1",
        status=JobStatus.INBOX,
        dedup_hash="dedup_ey_tp_1",
    )
    db_session.add(job)
    await db_session.commit()
    await db_session.refresh(job)

    # 1. Mark Viewed
    job.status = JobStatus.VIEWED
    await db_session.commit()
    assert job.status == JobStatus.VIEWED

    # 2. Favorite
    job.status = JobStatus.FAVORITE
    await db_session.commit()
    assert job.status == JobStatus.FAVORITE

    # 3. Soft Delete to Trash
    job.status = JobStatus.TRASH
    await db_session.commit()
    assert job.status == JobStatus.TRASH

    # 4. Restore from Trash back to Inbox
    job.status = JobStatus.INBOX
    await db_session.commit()
    assert job.status == JobStatus.INBOX

    # 5. Permanent Delete
    await db_session.delete(job)
    await db_session.commit()
    assert await db_session.get(Job, job.id) is None


# ==========================================
# 6. EXCEL (.XLSX) & CSV INTEGRITY TEST
# ==========================================

@pytest.mark.asyncio
async def test_excel_export_structure_and_formatting(db_session, tmp_path):
    ws = Workspace(id="00000000-0000-0000-0000-000000000001", name="Default Workspace")
    db_session.add(ws)

    job = Job(
        workspace_id=ws.id,
        title="International Tax Director",
        company="KPMG",
        hiring_company="KPMG",
        source_name_cached="Direct Web",
        source_url="https://kpmg.com/careers",
        location="New York, NY",
        remote_type=RemoteType.HYBRID,
        experience_level=ExperienceLevel.EXECUTIVE,
        salary_min=180000.0,
        salary_max=240000.0,
        salary_currency="USD",
        apply_url="https://kpmg.com/apply/tax-dir",
        status=JobStatus.SHORTLISTED,
        dedup_hash="dedup_kpmg_dir_1",
        first_seen_at=datetime.datetime.now(datetime.timezone.utc),
    )
    db_session.add(job)
    await db_session.commit()
    await db_session.refresh(job)

    excel_path = str(tmp_path / "test_jobs.xlsx")
    out_file = ExportService.generate_excel([job], output_path=excel_path)
    assert out_file == excel_path

    # Verify openpyxl can load the generated workbook without corruption
    wb = openpyxl.load_workbook(excel_path)
    sheet = wb.active
    assert sheet.title == "Jobs Export"
    assert sheet.freeze_panes == "A2"  # Top row frozen

    # Header check
    headers = [cell.value for cell in sheet[1]]
    assert "Job Title" in headers
    assert "Scraped From Portal" in headers
    assert "Origin Source URL" in headers
    assert "Apply Link" in headers

    # Data row check
    row2 = [cell.value for cell in sheet[2]]
    assert "International Tax Director" in row2
    assert "KPMG" in row2
