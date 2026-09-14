import pytest
from bs4 import BeautifulSoup
from app.core.job_candidate import JobCandidate, DetailReference, DetailReferenceType
from app.core.detail_resolver import UniversalDetailResolver
from app.core.extraction_quality import evaluate_job_quality, ScrapeDiagnostics
from app.scrapers.base import ExtractedJob


def test_detail_resolver_action_text():
    html = """
    <div class="job-card">
        <h3>Senior Accountant</h3>
        <p>London, UK</p>
        <a href="/jobs/12345/details.asp">Details/Apply</a>
    </div>
    """
    soup = BeautifulSoup(html, "html.parser")
    card = soup.find("div", class_="job-card")
    url = UniversalDetailResolver.resolve_from_element(card, "https://www.etaxjobs.com/browse-jobs/")
    assert url == "https://www.etaxjobs.com/jobs/12345/details.asp"


def test_detail_resolver_view_details():
    html = """
    <li class="vacancy-item">
        <h2>Audit Senior</h2>
        <a href="/job/98765/audit-senior/">View details</a>
    </li>
    """
    soup = BeautifulSoup(html, "html.parser")
    card = soup.find("li", class_="vacancy-item")
    url = UniversalDetailResolver.resolve_from_element(card, "https://jobs.accaglobal.com/jobs/")
    assert url == "https://jobs.accaglobal.com/job/98765/audit-senior/"


def test_detail_resolver_data_attributes():
    html = """
    <div class="card" data-job-id="55443">
        <span>Finance Manager</span>
    </div>
    """
    soup = BeautifulSoup(html, "html.parser")
    card = soup.find("div", class_="card")
    url = UniversalDetailResolver.resolve_from_element(card, "https://careers.example.com/search")
    assert url == "https://careers.example.com/job/55443"


def test_detail_resolver_candidate():
    cand = JobCandidate(
        title="Tax Director",
        listing_url="https://example.com/jobs",
        source="example",
        detail_reference=DetailReference(
            ref_type=DetailReferenceType.HREF,
            value="/jobs/tax-director-101",
        )
    )
    url = UniversalDetailResolver.resolve_candidate_url(cand)
    assert url == "https://example.com/jobs/tax-director-101"


def test_extraction_quality_scoring():
    good_job = ExtractedJob(
        title="Senior Tax Manager",
        company="Global Accounting Ltd",
        location="Manchester, UK",
        salary_raw="£75,000 - £85,000",
        description_markdown="Comprehensive tax compliance and advisory role for multinational clients. " * 3,
        apply_url="https://example.com/jobs/apply/123",
    )
    qs = evaluate_job_quality(good_job)
    assert qs.is_valid is True
    assert qs.has_title is True
    assert qs.has_company is True
    assert qs.has_description is True
    assert qs.has_apply_url is True
    assert qs.needs_detail is False

    incomplete_job = ExtractedJob(
        title="Accountant",
        company="Unknown",
        location=None,
        description_markdown="",
        apply_url="",
    )
    qs_bad = evaluate_job_quality(incomplete_job)
    assert qs_bad.needs_detail is True


def test_scrape_diagnostics_under_extraction():
    diag = ScrapeDiagnostics(
        source_name="eTaxJobs",
        expected_count=650,
        candidates_found=1,
        jobs_valid=1,
    )
    status = diag.compute_status()
    assert status == "SUSPICIOUS_UNDEREXTRACTION"
    report = diag.format_report()
    assert "SUSPICIOUS_UNDEREXTRACTION" in report
