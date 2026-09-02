import pytest
from app.scrapers.base import ExtractedJob
from app.services.filter_service import BooleanFilterEngine, JobFilterService


def test_boolean_filter_engine():
    text = "We are seeking a Senior Python Engineer to work with FastAPI and PostgreSQL on distributed systems."

    # Positive tests
    assert BooleanFilterEngine.evaluate("Python AND FastAPI", text) is True
    assert BooleanFilterEngine.evaluate("Python OR Rust", text) is True
    assert BooleanFilterEngine.evaluate("(Python OR Golang) AND PostgreSQL", text) is True
    assert BooleanFilterEngine.evaluate("Python NOT Junior", text) is True

    # Negative tests
    assert BooleanFilterEngine.evaluate("Rust AND Golang", text) is False
    assert BooleanFilterEngine.evaluate("Python AND Junior", text) is False
    assert BooleanFilterEngine.evaluate("NOT Python", text) is False


def test_job_filter_service():
    jobs = [
        ExtractedJob(
            title="Senior Python Backend Developer",
            company="Acme Corp",
            location="Remote",
            remote_type="REMOTE",
            experience_level="SENIOR",
            salary_min=150000,
            salary_max=180000,
            apply_url="https://example.com/1",
        ),
        ExtractedJob(
            title="Junior React Developer",
            company="Startup Inc",
            location="New York, NY",
            remote_type="ONSITE",
            experience_level="ENTRY",
            salary_min=70000,
            salary_max=90000,
            apply_url="https://example.com/2",
        ),
    ]

    # Keyword filter
    filtered = JobFilterService.filter_extracted_jobs(jobs, keyword_query="Python")
    assert len(filtered) == 1
    assert filtered[0].title == "Senior Python Backend Developer"

    # Salary floor filter
    filtered = JobFilterService.filter_extracted_jobs(jobs, min_salary=100000)
    assert len(filtered) == 1
    assert filtered[0].salary_min == 150000

    # Remote filter
    filtered = JobFilterService.filter_extracted_jobs(jobs, allowed_remote_types=["REMOTE"])
    assert len(filtered) == 1
    assert filtered[0].remote_type == "REMOTE"
