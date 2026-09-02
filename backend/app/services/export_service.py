import csv
import io
import os
from datetime import datetime
from typing import Any, Dict, List, Optional
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from app.models.job import Job


class ExportService:
    """
    Generates high-fidelity .xlsx and .csv exports from canonical Job records.
    """

    STATUS_COLORS = {
        "FAVORITE": "FEF3C7",       # Amber light
        "VIEWED": "E0F2FE",         # Sky light
        "UNVIEWED": "F1F5F9",       # Slate light
        "NOT_RELEVANT": "E2E8F0",   # Slate mid
        "TRASH": "FEE2E2",          # Rose light
    }

    STATUS_FONT_COLORS = {
        "FAVORITE": "B45309",       # Amber dark
        "VIEWED": "0369A1",         # Sky dark
        "UNVIEWED": "475569",       # Slate dark
        "NOT_RELEVANT": "64748B",   # Slate mid dark
        "TRASH": "B91C1C",          # Rose dark
    }

    DEFAULT_COLUMNS = [
        ("ID", "id"),
        ("Title", "title"),
        ("Company", "company"),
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
        category_name = job.category.name if job.category else ""
        if job.subcategory:
            category_name = f"{category_name} -> {job.subcategory.name}" if category_name else job.subcategory.name

        folders_str = " | ".join([f.name for f in job.folders]) if job.folders else ""
        tags_str = " | ".join([t.name for t in job.tags]) if job.tags else ""
        first_seen = job.first_seen_at.strftime("%Y-%m-%d %H:%M") if job.first_seen_at else ""

        return {
            "id": job.id,
            "title": job.title,
            "company": job.company,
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
    def generate_excel(cls, jobs: List[Job], output_path: str, selected_fields: Optional[List[str]] = None) -> str:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Jobs Export"
        ws.views.sheetView[0].showGridLines = True

        columns = cls.DEFAULT_COLUMNS
        if selected_fields and len(selected_fields) > 0:
            columns = [col for col in cls.DEFAULT_COLUMNS if col[1] in selected_fields or col[0].lower() in [s.lower() for s in selected_fields]]

        # Header Styles
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")  # Dark slate
        header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
        thin_border = Border(
            left=Side(style="thin", color="CBD5E1"),
            right=Side(style="thin", color="CBD5E1"),
            top=Side(style="thin", color="CBD5E1"),
            bottom=Side(style="thin", color="CBD5E1"),
        )

        # Write Headers
        for col_idx, (header_label, _) in enumerate(columns, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header_label)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
            cell.border = thin_border
        
        ws.row_dimensions[1].height = 28
        ws.freeze_panes = "A2"  # Freeze top row

        # Row Data Styling
        even_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
        odd_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        cell_font = Font(name="Calibri", size=10)
        link_font = Font(name="Calibri", size=10, color="2563EB", underline="single")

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

                elif field_key == "apply_url":
                    if cell_value:
                        cell.value = "Apply Here"
                        cell.hyperlink = cell_value
                        cell.font = link_font
                        cell.alignment = Alignment(horizontal="center", vertical="center")
                    else:
                        cell.value = "-"
                        cell.alignment = Alignment(horizontal="center", vertical="center")

                elif field_key == "status":
                    status_str = str(cell_value)
                    cell.value = status_str
                    bg_color = cls.STATUS_COLORS.get(status_str, "F1F5F9")
                    fg_color = cls.STATUS_FONT_COLORS.get(status_str, "475569")
                    cell.fill = PatternFill(start_color=bg_color, end_color=bg_color, fill_type="solid")
                    cell.font = Font(name="Calibri", size=10, bold=True, color=fg_color)
                    cell.alignment = Alignment(horizontal="center", vertical="center")

                elif field_key in ["id", "remote_type", "salary_currency", "experience_level", "first_seen_at"]:
                    cell.value = str(cell_value) if cell_value is not None else ""
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.value = str(cell_value) if cell_value is not None else ""

        # Auto-fit Column Widths
        for col_idx, (header_label, field_key) in enumerate(columns, start=1):
            col_letter = get_column_letter(col_idx)
            max_len = len(header_label)
            for row_idx in range(2, len(jobs) + 2):
                val = ws.cell(row=row_idx, column=col_idx).value
                if val is not None:
                    max_len = max(max_len, len(str(val)))
            ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 45)

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        wb.save(output_path)
        return output_path

    @classmethod
    def generate_csv(cls, jobs: List[Job], output_path: str, selected_fields: Optional[List[str]] = None) -> str:
        columns = cls.DEFAULT_COLUMNS
        if selected_fields and len(selected_fields) > 0:
            columns = [col for col in cls.DEFAULT_COLUMNS if col[1] in selected_fields or col[0].lower() in [s.lower() for s in selected_fields]]

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        with open(output_path, "w", newline="", encoding="utf-8") as csvfile:
            writer = csv.writer(csvfile, quoting=csv.QUOTE_MINIMAL)
            # Header
            writer.writerow([col[0] for col in columns])
            # Rows
            for job in jobs:
                data = cls._extract_job_data(job)
                row = [data.get(col[1], "") for col in columns]
                writer.writerow(row)

        return output_path
