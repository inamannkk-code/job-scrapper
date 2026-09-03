import csv
import io
import os
from datetime import datetime
from typing import Any, Dict, List, Optional
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models.job import Job, JobStatus
from app.models.folder import job_folders
from app.schemas.export import ExportFilterRequest


class ExportService:
    """
    Generates high-fidelity .xlsx and .csv exports from canonical Job records
    with strict Scraped From Portal attribution, clickable Origin Source URL,
    Hiring Company separation, dark navy headers (#1E293B), color badges, and apply links.
    """

    STATUS_COLORS = {
        "SHORTLISTED": "FEF3C7",   # Gold/Amber light
        "APPLIED": "E0F2FE",       # Blue light
        "INBOX": "F1F5F9",         # Slate light
        "IN_REVIEW": "F3E8FF",     # Purple light
        "ARCHIVED": "F4F4F5",      # Zinc light
        "NOT_RELEVANT": "E2E8F0",  # Slate mid
        "TRASH": "FEE2E2",         # Rose light
        # Legacy aliases
        "FAVORITE": "FEF3C7",
        "VIEWED": "F3E8FF",
        "UNVIEWED": "F1F5F9",
    }

    STATUS_FONT_COLORS = {
        "SHORTLISTED": "B45309",   # Gold dark
        "APPLIED": "0369A1",       # Blue dark
        "INBOX": "475569",         # Slate dark
        "IN_REVIEW": "6B21A8",     # Purple dark
        "ARCHIVED": "3F3F46",      # Zinc dark
        "NOT_RELEVANT": "64748B",  # Slate mid dark
        "TRASH": "B91C1C",         # Rose dark
        # Legacy aliases
        "FAVORITE": "B45309",
        "VIEWED": "6B21A8",
        "UNVIEWED": "475569",
    }

    DEFAULT_COLUMNS = [
        ("ID", "id"),
        ("Job Title", "title"),
        ("Hiring Company", "hiring_company"),
        ("Scraped From Portal", "source_name"),
        ("Origin Source URL", "source_url"),
        ("Location", "location"),
        ("Remote Type", "remote_type"),
        ("Min Salary", "salary_min"),
        ("Max Salary", "salary_max"),
        ("Currency", "salary_currency"),
        ("Experience", "experience_level"),
        ("Status", "status"),
        ("Category", "category_name"),
        ("Folders", "folders_str"),
        ("Tags", "tags_str"),
        ("Apply Link", "apply_url"),
        ("First Seen", "first_seen_at"),
    ]

    @classmethod
    def _extract_job_data(cls, job: Job) -> Dict[str, Any]:
        category_name = ""
        if "category" in job.__dict__ and job.category:
            category_name = job.category.name
            if "subcategory" in job.__dict__ and job.subcategory:
                category_name = f"{category_name} -> {job.subcategory.name}"

        folders_str = ""
        if "folders" in job.__dict__ and job.folders:
            folders_str = " | ".join([f.name for f in job.folders if hasattr(f, "name")])

        tags_str = ""
        if "tags" in job.__dict__ and job.tags:
            tags_str = " | ".join([t.name for t in job.tags if hasattr(t, "name")])

        first_seen = job.first_seen_at.strftime("%Y-%m-%d %H:%M") if job.first_seen_at else ""

        hiring_comp = job.hiring_company or job.company
        source_name = job.source_name_cached or ("source" in job.__dict__ and job.source and job.source.name) or "Direct Web"
        source_url = job.source_url or ("source" in job.__dict__ and job.source and job.source.url) or ""

        return {
            "id": job.id,
            "title": job.title,
            "hiring_company": hiring_comp,
            "company": hiring_comp,
            "source_name": source_name,
            "source_name_cached": source_name,
            "scraped_from_portal": source_name,
            "source_url": source_url,
            "origin_source_url": source_url,
            "location": job.location or "Remote",
            "remote_type": str(job.remote_type.value) if hasattr(job.remote_type, "value") else str(job.remote_type),
            "salary_min": job.salary_min,
            "salary_max": job.salary_max,
            "salary_currency": job.salary_currency or "USD",
            "experience_level": str(job.experience_level.value) if hasattr(job.experience_level, "value") else str(job.experience_level),
            "status": str(job.status.value) if hasattr(job.status, "value") else str(job.status),
            "category_name": category_name,
            "folders_str": folders_str,
            "tags_str": tags_str,
            "apply_url": job.apply_url,
            "first_seen_at": first_seen,
        }

    @classmethod
    async def query_jobs_for_export(cls, db: AsyncSession, req: ExportFilterRequest) -> List[Job]:
        query = select(Job).options(
            selectinload(Job.category),
            selectinload(Job.subcategory),
            selectinload(Job.folders),
            selectinload(Job.tags),
            selectinload(Job.source),
        )

        if req.workspace_id:
            query = query.where(Job.workspace_id == req.workspace_id)

        if req.selected_job_ids:
            query = query.where(Job.id.in_(req.selected_job_ids))
            result = await db.execute(query)
            return list(result.scalars().unique().all())

        if req.source_ids:
            query = query.where(Job.source_id.in_(req.source_ids))

        if req.hiring_companies:
            query = query.where(Job.hiring_company.in_(req.hiring_companies))

        if req.statuses:
            status_enums = [getattr(JobStatus, s.upper(), None) for s in req.statuses if hasattr(JobStatus, s.upper())]
            if status_enums:
                query = query.where(Job.status.in_(status_enums))

        if req.remote_types:
            query = query.where(Job.remote_type.in_(req.remote_types))

        if req.min_salary:
            query = query.where(Job.salary_min >= req.min_salary)

        if req.folder_ids:
            query = query.join(job_folders, job_folders.c.job_id == Job.id).where(job_folders.c.folder_id.in_(req.folder_ids))

        if req.date_from:
            query = query.where(Job.first_seen_at >= req.date_from)

        if req.date_to:
            query = query.where(Job.first_seen_at <= req.date_to)

        result = await db.execute(query.order_by(Job.first_seen_at.desc()))
        return list(result.scalars().unique().all())

    @classmethod
    def generate_excel(cls, jobs: List[Job], output_path: str, selected_fields: Optional[List[str]] = None) -> str:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Jobs Export"
        ws.views.sheetView[0].showGridLines = True

        columns = cls.DEFAULT_COLUMNS
        if selected_fields and len(selected_fields) > 0:
            columns = [col for col in cls.DEFAULT_COLUMNS if col[1] in selected_fields or col[0].lower() in [s.lower() for s in selected_fields]]

        # Header Styles: Dark navy fill (#1E293B), bold white text, frozen top row
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
        header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
        thin_border = Border(
            left=Side(style="thin", color="CBD5E1"),
            right=Side(style="thin", color="CBD5E1"),
            top=Side(style="thin", color="CBD5E1"),
            bottom=Side(style="thin", color="CBD5E1"),
        )

        for col_idx, (header_label, _) in enumerate(columns, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header_label)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
            cell.border = thin_border
        
        ws.row_dimensions[1].height = 28
        ws.freeze_panes = "A2"  # Freeze top row

        even_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
        odd_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        cell_font = Font(name="Calibri", size=10)
        link_font = Font(name="Calibri", size=10, color="0284C7", underline="single")

        for row_idx, job in enumerate(jobs, start=2):
            data = cls._extract_job_data(job)
            row_fill = odd_fill if row_idx % 2 == 1 else even_fill
            ws.row_dimensions[row_idx].height = 22

            for col_idx, (_, field_key) in enumerate(columns, start=1):
                cell_value = data.get(field_key)
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.fill = row_fill
                cell.border = thin_border
                cell.font = cell_font
                cell.alignment = Alignment(vertical="center")

                # Field-specific formatting
                if field_key in ["salary_min", "salary_max"]:
                    if cell_value is not None:
                        cell.value = float(cell_value)
                        cell.number_format = "$#,##0"
                        cell.alignment = Alignment(horizontal="right", vertical="center")
                    else:
                        cell.value = "-"
                        cell.alignment = Alignment(horizontal="center", vertical="center")

                elif field_key in ["source_url", "origin_source_url"]:
                    if cell_value:
                        cell.value = "Source Link"
                        cell.hyperlink = str(cell_value)
                        cell.font = link_font
                        cell.alignment = Alignment(horizontal="center", vertical="center")
                    else:
                        cell.value = "-"
                        cell.alignment = Alignment(horizontal="center", vertical="center")

                elif field_key == "apply_url":
                    if cell_value:
                        cell.value = "Direct Apply"
                        cell.hyperlink = str(cell_value)
                        cell.font = link_font
                        cell.alignment = Alignment(horizontal="center", vertical="center")
                    else:
                        cell.value = "-"
                        cell.alignment = Alignment(horizontal="center", vertical="center")

                elif field_key == "status":
                    status_str = str(cell_value)
                    cell.value = status_str
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                    bg_color = cls.STATUS_COLORS.get(status_str, "F1F5F9")
                    fg_color = cls.STATUS_FONT_COLORS.get(status_str, "475569")
                    cell.fill = PatternFill(start_color=bg_color, end_color=bg_color, fill_type="solid")
                    cell.font = Font(name="Calibri", size=10, bold=True, color=fg_color)

                else:
                    cell.value = cell_value or ""

        # Auto-adjust Column Widths
        for col_idx, (_, field_key) in enumerate(columns, start=1):
            col_letter = get_column_letter(col_idx)
            max_len = 12
            for cell in ws[col_letter]:
                if cell.value:
                    max_len = max(max_len, min(len(str(cell.value)), 45))
            ws.column_dimensions[col_letter].width = max_len + 3

        wb.save(output_path)
        return output_path

    @classmethod
    def generate_csv(cls, jobs: List[Job], output_path: str, selected_fields: Optional[List[str]] = None) -> str:
        columns = cls.DEFAULT_COLUMNS
        if selected_fields and len(selected_fields) > 0:
            columns = [col for col in cls.DEFAULT_COLUMNS if col[1] in selected_fields or col[0].lower() in [s.lower() for s in selected_fields]]

        with open(output_path, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([col[0] for col in columns])
            for job in jobs:
                data = cls._extract_job_data(job)
                row = [data.get(col[1], "") for col in columns]
                writer.writerow(row)

        return output_path
