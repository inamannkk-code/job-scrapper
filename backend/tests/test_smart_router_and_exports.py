import os
import pytest
import openpyxl
from app.models.job import Job, JobStatus, RemoteType
from app.models.source import Source, ScraperType, ATSType
from app.models.workspace import Workspace
from app.schemas.export import ExportFilterRequest
from app.services.export_service import ExportService
from app.services.smart_router import SmartRouterService


@pytest.mark.asyncio
async def test_smart_router_condition_matching():
    job_data = {
        "title": "Senior Tax Accountant",
        "hiring_company": "Sony Pictures Entertainment",
        "company": "Sony Pictures Entertainment",
        "location": "Toronto, ON, Canada",
        "salary_min": 85000.0,
        "remote_type": "REMOTE",
    }

    group_and = {
        "combinator": "AND",
        "rules": [
            {"field": "title", "operator": "contains", "value": "Accountant"},
            {"field": "salary_min", "operator": "greater_than", "value": 70000},
            {"field": "remote_type", "operator": "equals", "value": "REMOTE"},
        ]
    }
    assert SmartRouterService._match_condition_group(group_and, job_data) is True

    group_not_match = {
        "combinator": "AND",
        "rules": [
            {"field": "title", "operator": "contains", "value": "Dentist"}
        ]
    }
    assert SmartRouterService._match_condition_group(group_not_match, job_data) is False


@pytest.mark.asyncio
async def test_export_service_granular_styling(db_session, tmp_path):
    ws = Workspace(id="00000000-0000-0000-0000-000000000001", name="Default Workspace")
    db_session.add(ws)

    source = Source(
        id=101,
        name="Zillion Solutions",
        custom_name="Zillion Solutions Canada",
        url="https://zillionsolutionsgroup.ca/career/all-jobs/",
        workspace_id=ws.id,
        scraper_type=ScraperType.GENERIC,
        ats_type=ATSType.GENERIC,
    )
    db_session.add(source)

    job1 = Job(
        workspace_id=ws.id,
        title="Assistant Accountant",
        hiring_company="Sony Pictures",
        company="Sony Pictures",
        source_id=source.id,
        source_name_cached=source.custom_name,
        source_url=source.url,
        location="London, UK",
        apply_url="https://www.linkedin.com/jobs/view/123",
        status=JobStatus.SHORTLISTED,
        salary_min=65000.0,
        salary_max=75000.0,
        salary_currency="CAD",
        dedup_hash="hash_test_job_1",
    )
    job2 = Job(
        workspace_id=ws.id,
        title="Junior Developer",
        hiring_company="TechCorp",
        company="TechCorp",
        source_id=source.id,
        source_name_cached=source.custom_name,
        source_url=source.url,
        location="Remote",
        apply_url="https://example.com/apply/2",
        status=JobStatus.INBOX,
        dedup_hash="hash_test_job_2",
    )
    db_session.add_all([job1, job2])
    await db_session.commit()

    # Query with filter request
    req = ExportFilterRequest(
        workspace_id=ws.id,
        statuses=["SHORTLISTED"],
        format="xlsx",
    )
    queried_jobs = await ExportService.query_jobs_for_export(db_session, req)
    assert len(queried_jobs) == 1
    assert queried_jobs[0].title == "Assistant Accountant"

    # Verify Excel styling
    out_file = str(tmp_path / "test_export.xlsx")
    ExportService.generate_excel(queried_jobs, out_file)
    assert os.path.exists(out_file)

    wb = openpyxl.load_workbook(out_file)
    sheet = wb.active

    # Check navy header fill
    header_fill_color = sheet.cell(row=1, column=1).fill.start_color.rgb
    assert "1E293B" in str(header_fill_color).upper()

    # Check separate columns for Hiring Company, Scraped From Portal, and Origin Source URL
    headers = [cell.value for cell in sheet[1]]
    assert "Hiring Company" in headers
    assert "Scraped From Portal" in headers
    assert "Origin Source URL" in headers

    # Check status badge formatting on row 2
    status_col_idx = headers.index("Status") + 1
    status_cell = sheet.cell(row=2, column=status_col_idx)
    assert status_cell.value == "SHORTLISTED"
    assert "FEF3C7" in str(status_cell.fill.start_color.rgb).upper()

    # Check hyperlink in Apply Link
    apply_col_idx = headers.index("Apply Link") + 1
    apply_cell = sheet.cell(row=2, column=apply_col_idx)
    assert apply_cell.hyperlink is not None
