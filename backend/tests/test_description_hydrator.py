import pytest
from app.services.description_hydrator import DescriptionHydrationService


def test_extract_details_from_html_jsonld():
    html = """
    <html>
      <head>
        <script type="application/ld+json">
        {
          "@context": "https://schema.org",
          "@type": "JobPosting",
          "title": "Remote Senior Auditor",
          "description": "<p>Lead internal audit engagements, evaluate controls, and draft findings.</p>",
          "hiringOrganization": {"name": "Grant Thornton LLP"},
          "baseSalary": {
            "currency": "USD",
            "value": {"minValue": 90000, "maxValue": 130000}
          }
        }
        </script>
      </head>
      <body>
        <h1>Remote Senior Auditor</h1>
      </body>
    </html>
    """
    details = DescriptionHydrationService.extract_details_from_html(
        html, "https://example.com/job/1", job_title="Remote Senior Auditor"
    )
    assert details["description_markdown"] is not None
    assert "internal audit engagements" in details["description_markdown"]
    assert details["company"] == "Grant Thornton LLP"
    assert "90000" in details["salary_raw"]


def test_extract_details_from_html_semantic_container():
    html = """
    <html>
      <body>
        <h1>Finance Analyst</h1>
        <div class="prose max-w-none">
          <h2>About the Role</h2>
          <p>We are seeking a Finance Analyst to assist with quarterly budgeting and financial modeling.</p>
          <h2>Requirements</h2>
          <ul>
            <li>3+ years in corporate finance or FP&A</li>
            <li>Proficiency in Excel and SQL</li>
          </ul>
        </div>
      </body>
    </html>
    """
    details = DescriptionHydrationService.extract_details_from_html(
        html, "https://example.com/job/2", job_title="Finance Analyst"
    )
    assert details["description_markdown"] is not None
    assert "quarterly budgeting" in details["description_markdown"]
    assert "Proficiency in Excel" in details["description_markdown"]
