import os
import tempfile
import pytest
from app.models.job import Job, JobStatus, RemoteType, ExperienceLevel
from app.services.export_service import ExportService


def test_export_service_excel_and_csv():
    job1 = Job(
        id=1,
        title="Principal Software Engineer",
        company="Databricks",
        location="San Francisco, CA",
        remote_type=RemoteType.REMOTE,
        experience_level=ExperienceLevel.LEAD,
        salary_min=220000.0,
        salary_max=280000.0,
        salary_currency="USD",
        apply_url="https://example.com/apply/1",
        status=JobStatus.FAVORITE,
        dedup_hash="dummyhash1",
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        excel_path = os.path.join(tmpdir, "test_jobs.xlsx")
        csv_path = os.path.join(tmpdir, "test_jobs.csv")

        # Test Excel generation
        res_excel = ExportService.generate_excel([job1], excel_path)
        assert os.path.exists(res_excel)
        assert os.path.getsize(res_excel) > 0

        # Test CSV generation
        res_csv = ExportService.generate_csv([job1], csv_path)
        assert os.path.exists(res_csv)
        assert os.path.getsize(res_csv) > 0

        with open(res_csv, "r", encoding="utf-8-sig") as f:
            content = f.read()
            assert "Principal Software Engineer" in content
            assert "Databricks" in content
