import pytest
from app.scrapers.findremoteaccountingjobs import (
    FindRemoteAccountingJobsScraper,
    is_probable_job_url,
    find_jobposting_jsonld,
    detect_protection,
)


def test_is_probable_job_url():
    assert is_probable_job_url("https://findremoteaccountingjobs.com/jobs/senior-accountant") is True
    assert is_probable_job_url("https://findremoteaccountingjobs.com/jobs/remote") is False
    assert is_probable_job_url("https://findremoteaccountingjobs.com/pricing") is False
    assert is_probable_job_url("https://findremoteaccountingjobs.com/subscribe") is False
    assert is_probable_job_url("https://findremoteaccountingjobs.com/jobs") is False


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
