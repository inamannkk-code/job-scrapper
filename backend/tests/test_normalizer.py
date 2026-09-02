import pytest
from app.scrapers.normalizer import (
    clean_html_to_markdown,
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
    normalize_salary,
)


def test_clean_html_to_markdown():
    html = "<h1>Senior Backend Engineer</h1><p>We are hiring! Click <a href='https://example.com'>here</a>.</p><script>alert('test')</script>"
    md = clean_html_to_markdown(html)
    assert "# Senior Backend Engineer" in md
    assert "We are hiring!" in md
    assert "alert" not in md  # Script stripped


def test_normalize_remote_type():
    assert normalize_remote_type("Remote - US") == "REMOTE"
    assert normalize_remote_type("Hybrid in San Francisco, CA") == "HYBRID"
    assert normalize_remote_type("Onsite New York") == "ONSITE"
    assert normalize_remote_type("") == "UNKNOWN"


def test_normalize_employment_type():
    assert normalize_employment_type("Full-Time Employee") == "FULL_TIME"
    assert normalize_employment_type("Part-time") == "PART_TIME"
    assert normalize_employment_type("Contractor / 6 months") == "CONTRACT"
    assert normalize_employment_type("Summer Internship") == "INTERNSHIP"


def test_normalize_experience_level():
    assert normalize_experience_level("Senior Python Engineer") == "SENIOR"
    assert normalize_experience_level("Junior Frontend Developer") == "ENTRY"
    assert normalize_experience_level("Staff Distributed Systems Architect") == "LEAD"
    assert normalize_experience_level("VP of Engineering") == "EXECUTIVE"


def test_normalize_location():
    country, state, city = normalize_location("San Francisco, CA, USA")
    assert city == "San Francisco"
    assert state == "California"
    assert country == "United States"

    country, state, city = normalize_location("London, United Kingdom")
    assert city == "London"
    assert country == "United Kingdom"


def test_normalize_salary():
    min_sal, max_sal, curr, raw = normalize_salary("$140,000 - $185,000 USD")
    assert min_sal == 140000.0
    assert max_sal == 185000.0
    assert curr == "USD"

    # Hourly rate annualized
    min_sal, max_sal, curr, raw = normalize_salary("$60 / hr")
    assert min_sal == 60 * 2080  # 124800
