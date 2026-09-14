from dataclasses import dataclass, field
from typing import Optional, Dict, Any
from app.scrapers.base import ExtractedJob


@dataclass
class QualityScore:
    has_title: bool = False
    has_company: bool = False
    has_location: bool = False
    has_salary: bool = False
    has_description: bool = False
    has_apply_url: bool = False
    has_posted_date: bool = False
    score: int = 0
    max_score: int = 7
    needs_detail: bool = False
    needs_ai_fallback: bool = False
    is_valid: bool = False
    reasons: list[str] = field(default_factory=list)


def evaluate_job_quality(job: ExtractedJob) -> QualityScore:
    """
    Evaluates the completeness and quality of an ExtractedJob.
    Identifies if detail-page resolution or AI fallback is warranted.
    """
    qs = QualityScore()
    
    # Title evaluation
    if job.title and len(job.title.strip()) >= 3 and job.title.strip().lower() != "untitled role":
        qs.has_title = True
        qs.score += 1
    else:
        qs.reasons.append("Missing or invalid job title")

    # Company evaluation
    if job.company and len(job.company.strip()) >= 2 and job.company.strip().lower() != "unknown":
        qs.has_company = True
        qs.score += 1
    else:
        qs.reasons.append("Missing company name")

    # Location
    if job.location and len(job.location.strip()) >= 2:
        qs.has_location = True
        qs.score += 1

    # Salary
    if job.salary_raw and len(job.salary_raw.strip()) >= 2:
        qs.has_salary = True
        qs.score += 1

    # Description (critical field)
    desc = (job.description_markdown or "").strip()
    if len(desc) >= 80:
        qs.has_description = True
        qs.score += 1
    else:
        qs.reasons.append("Short or missing description (less than 80 chars)")

    # Apply URL
    if job.apply_url and job.apply_url.startswith(("http://", "https://")):
        qs.has_apply_url = True
        qs.score += 1
    else:
        qs.reasons.append("Missing or non-http apply URL")

    # Posted date
    posted = job.extracted_metadata.get("posted_at") or job.extracted_metadata.get("date_posted") if job.extracted_metadata else None
    if posted:
        qs.has_posted_date = True
        qs.score += 1

    # Validity rules
    # Must have at least a title and either a valid apply_url or description
    qs.is_valid = qs.has_title and (qs.has_apply_url or qs.has_description)

    # Needs detail page resolution if description or apply URL is missing
    if not qs.has_description or not qs.has_apply_url:
        qs.needs_detail = True

    # Needs AI fallback if score is incomplete but basic card data is present
    if qs.is_valid and (not qs.has_description or not qs.has_company):
        qs.needs_ai_fallback = True

    return qs


@dataclass
class ScrapeDiagnostics:
    source_name: str
    http_status: int = 200
    pages_discovered: int = 1
    pages_scraped: int = 1
    candidates_found: int = 0
    detail_urls_found: int = 0
    details_fetched: int = 0
    jobs_valid: int = 0
    duplicates: int = 0
    ai_used: str = "NO"
    expected_count: Optional[int] = None
    result_status: str = "SUCCESS"  # "SUCCESS" | "PARTIAL" | "SUSPICIOUS_UNDEREXTRACTION" | "FAILED"

    def compute_status(self) -> str:
        if self.expected_count and self.expected_count > 1 and self.candidates_found <= 1:
            self.result_status = "SUSPICIOUS_UNDEREXTRACTION"
        elif self.jobs_valid == 0:
            self.result_status = "FAILED"
        elif self.candidates_found > 0 and self.jobs_valid < self.candidates_found:
            self.result_status = "PARTIAL"
        else:
            self.result_status = "SUCCESS"
        return self.result_status

    def format_report(self) -> str:
        self.compute_status()
        return (
            f"SOURCE: {self.source_name}\n\n"
            f"HTTP status:       {self.http_status}\n"
            f"Pages discovered:  {self.pages_discovered}\n"
            f"Pages scraped:     {self.pages_scraped}\n"
            f"Candidates found:  {self.candidates_found}\n"
            f"Detail URLs found: {self.detail_urls_found}\n"
            f"Details fetched:   {self.details_fetched}\n"
            f"Jobs valid:        {self.jobs_valid}\n"
            f"Duplicates:        {self.duplicates}\n"
            f"AI used:           {self.ai_used}\n\n"
            f"RESULT: {self.result_status}"
        )
