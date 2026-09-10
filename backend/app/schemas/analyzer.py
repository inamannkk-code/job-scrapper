from typing import Any, Dict, List, Optional
from pydantic import BaseModel
from app.models.source import ATSType, ScraperType


class SampleExtractedJob(BaseModel):
    title: str
    company: str
    location: Optional[str] = None
    remote_type: Optional[str] = None
    salary_raw: Optional[str] = None
    apply_url: str
    confidence_score: float = 1.0


class AnalyzeUrlRequest(BaseModel):
    url: str
    is_ai_enabled: bool = False


class AnalyzeUrlResponse(BaseModel):
    url: str
    scraper_type: ScraperType
    ats_type: ATSType
    detected_strategy: str
    is_supported_ats: bool
    page_title: Optional[str] = None
    discovered_jobs_count: int
    sample_jobs: List[SampleExtractedJob] = []
    confidence_score: float
    metadata: Dict[str, Any] = {}
    warning_reason: Optional[str] = None
    diagnostic_details: Optional[Dict[str, Any]] = None
