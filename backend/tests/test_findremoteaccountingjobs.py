import pytest
from app.scrapers.findremoteaccountingjobs import (
    FindRemoteAccountingJobsScraper,
    is_probable_job_url,
    find_jobposting_jsonld,
    detect_protection,
)


def test_is_probable_job_url():
    assert is_probable_job_url("https://findremoteaccountingjobs.com/jobs/senior-accountant-gb7avc61") is True
    assert is_probable_job_url("https://findremoteaccountingjobs.com/jobs/remote") is False
    assert is_probable_job_url("https://findremoteaccountingjobs.com/pricing") is False
    assert is_probable_job_url("https://findremoteaccountingjobs.com/subscribe") is False
    assert is_probable_job_url("https://findremoteaccountingjobs.com/jobs") is False
    # Verify category taxonomy URLs are correctly rejected
    assert is_probable_job_url("https://findremoteaccountingjobs.com/remote-staff-accountant-jobs") is False
    assert is_probable_job_url("https://findremoteaccountingjobs.com/remote-accountant-jobs") is False
    assert is_probable_job_url("https://findremoteaccountingjobs.com/remote-finance-jobs") is False


def test_extract_next_page():
    scraper = FindRemoteAccountingJobsScraper()

    # 1. From root URL to jobs catalog
    root_html = """
    <html><body>
      <a href="/jobs">Browse All Remote Accounting Jobs</a>
      <a href="/jobs/experienced-tax-preparer-123">Tax Preparer</a>
    </body></html>
    """
    next_from_root = scraper.extract_next_page(root_html, "https://findremoteaccountingjobs.com/")
    assert next_from_root == "https://findremoteaccountingjobs.com/jobs"

    # 2. From page 1 catalog to page 2
    catalog_html = """
    <html><body>
      <a href="?page=2">Next</a>
      <a href="?page=2">2</a>
      <a href="?page=3">3</a>
    </body></html>
    """
    next_from_p1 = scraper.extract_next_page(catalog_html, "https://findremoteaccountingjobs.com/jobs")
    assert next_from_p1 == "https://findremoteaccountingjobs.com/jobs?page=2"

    # 3. From page 2 to page 3
    p2_html = """
    <html><body>
      <a href="?page=1">Prev</a>
      <a href="?page=3">Next</a>
      <a href="?page=1">1</a>
      <a href="?page=3">3</a>
    </body></html>
    """
    next_from_p2 = scraper.extract_next_page(p2_html, "https://findremoteaccountingjobs.com/jobs?page=2")
    assert next_from_p2 == "https://findremoteaccountingjobs.com/jobs?page=3"


def test_find_jobposting_jsonld():
    data = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "name": "Careers"},
            {
                "@type": "JobPosting",
                "title": "Remote Tax Associate",
                "hiringOrganization": {"name": "Apex CPA"},
                "jobLocation": {"address": {"addressLocality": "Remote, USA"}},
                "description": "<p>Looking for a Tax Associate with CPA certification.</p>",
            },
        ],
    }
    found = find_jobposting_jsonld(data)
    assert found is not None
    assert found["title"] == "Remote Tax Associate"
    assert found["hiringOrganization"]["name"] == "Apex CPA"


def test_detect_protection():
    assert detect_protection("<html><body>Normal HTML</body></html>") == "none"
    assert detect_protection("<html><title>Just a moment...</title></html>") == "cloudflare_turnstile"


def test_extract_job_from_html():
    scraper = FindRemoteAccountingJobsScraper()
    html = """
    <html>
      <head>
        <script type="application/ld+json">
        {
          "@context": "https://schema.org",
          "@type": "JobPosting",
          "title": "Remote Senior Bookkeeper",
          "description": "<p>Responsible for reconciling accounts and managing payroll.</p>",
          "hiringOrganization": {"@type": "Organization", "name": "Summit Accounting"},
          "jobLocation": {"address": {"addressLocality": "Remote, US"}},
          "baseSalary": {"value": {"value": "65000", "currency": "USD"}}
        }
        </script>
      </head>
      <body>
        <h1>Remote Senior Bookkeeper</h1>
      </body>
    </html>
    """
    job = scraper.extract_job_from_html(html, "https://findremoteaccountingjobs.com/jobs/senior-bookkeeper")
    assert job is not None
    assert job.title == "Remote Senior Bookkeeper"
    assert job.company == "Summit Accounting"
    assert job.location == "Remote"
    assert "reconciling accounts" in job.description_markdown
    assert job.apply_url == "https://findremoteaccountingjobs.com/jobs/senior-bookkeeper"
