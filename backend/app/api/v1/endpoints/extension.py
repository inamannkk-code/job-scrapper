import datetime
import io
import json
import logging
import os
import zipfile
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.site_profile import (
    DetailProfile,
    ListingProfile,
    PaginationProfile,
    SiteProfile,
    SiteProfileManager,
)
from app.core.ai_client import AIClientService, DEFAULT_WORKSPACE_ID
from app.core.database import get_db
from app.models.folder import Folder, job_folders
from app.models.job import Job
from app.models.source import ATSType, ScraperType, Source
from app.scrapers.base import ExtractedJob
from app.scrapers.deduplicator import upsert_canonical_job
from app.scrapers.detector import SourceDetector
from app.services.ai_enricher import AIEnrichmentService, classify_job_deterministic
from app.services.description_hydrator import DescriptionHydrationService

logger = logging.getLogger(__name__)

router = APIRouter()


# --- Pydantic Schemas ---


class ExtensionSourceInfo(BaseModel):
    url: str
    domain: Optional[str] = None


class ExtensionJobItem(BaseModel):
    title: str
    company: Optional[str] = "Unknown"
    location: Optional[str] = None
    description: Optional[str] = None
    salary: Optional[str] = None
    job_url: str
    employment_type: Optional[str] = None
    experience_level: Optional[str] = None
    remote_type: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)


class ExtensionIngestRequest(BaseModel):
    source: ExtensionSourceInfo
    capture_type: str = "listing"  # "listing" | "detail"
    jobs: List[ExtensionJobItem]
    workspace_id: Optional[str] = None
    folder_id: Optional[int] = None
    source_id: Optional[int] = None
    custom_source_name: Optional[str] = None
    trigger_ai_enrichment: bool = False


class ExtensionIngestResponse(BaseModel):
    received: int
    created: int
    duplicates: int
    failed: int
    job_ids: List[int] = Field(default_factory=list)
    message: str


class ExtensionAIExtractRequest(BaseModel):
    source_url: str
    page_title: Optional[str] = ""
    content: str
    html_snippet: Optional[str] = None
    workspace_id: Optional[str] = None
    save_script: bool = True


class ExtensionAIExtractResponse(BaseModel):
    title: str
    company: str
    location: Optional[str] = None
    salary: Optional[str] = None
    employment_type: Optional[str] = None
    remote_type: Optional[str] = None
    description: Optional[str] = None
    apply_url: Optional[str] = None
    confidence_score: float = 1.0
    extracted_via: str = "ai"
    page_type: Optional[str] = "detail"
    jobs: Optional[List[ExtensionJobItem]] = None
    learned_selectors: Optional[Dict[str, Any]] = None


# --- Endpoints ---

@router.get("/status")
async def get_extension_status(
    workspace_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Lightweight health/handshake check for the browser extension."""
    target_ws = workspace_id or DEFAULT_WORKSPACE_ID
    ai_active = await AIClientService.is_ai_active(target_ws, db=db)
    return {
        "status": "connected",
        "service": "Universal Job Capture Ingestion API",
        "version": "1.0.0",
        "ai_active": ai_active,
        "workspace_id": target_ws,
    }


@router.get("/sources")
async def get_extension_sources(
    workspace_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    """Returns list of existing sources in workspace for extension dropdown."""
    target_ws = workspace_id or DEFAULT_WORKSPACE_ID
    query = (
        select(Source)
        .where(or_(Source.workspace_id == target_ws, Source.workspace_id.is_(None)))
        .order_by(Source.created_at.desc())
    )
    result = await db.execute(query)
    sources = result.scalars().all()
    if not sources:
        # Fallback query all sources regardless of workspace
        fallback_res = await db.execute(select(Source).order_by(Source.created_at.desc()))
        sources = fallback_res.scalars().all()

    return [
        {
            "id": s.id,
            "name": s.custom_name or s.name,
            "raw_name": s.name,
            "custom_name": s.custom_name,
            "domain": s.domain,
            "url": s.url,
        }
        for s in sources
    ]


@router.get("/download")
async def download_extension_zip():
    """
    Packages the browser extension directory into a ZIP archive on-the-fly
    and streams it as a downloadable attachment.
    """
    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        candidate_paths = [
            os.path.abspath(os.path.join(current_dir, "../../../../../extension")),
            os.path.abspath(os.path.join(current_dir, "../../../../extension")),
            os.path.abspath(os.path.join(os.getcwd(), "extension")),
            os.path.abspath(os.path.join(os.getcwd(), "../extension")),
            "/app/extension",
            "/extension",
        ]
        extension_dir = None
        for path in candidate_paths:
            if os.path.isdir(path) and os.path.isfile(os.path.join(path, "manifest.json")):
                extension_dir = path
                break

        if not extension_dir:
            logger.warning(f"Extension directory not found in candidate paths: {candidate_paths}. Bundling complete Zillion PRO package dynamically.")
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
                # 1. Manifest
                manifest_content = json.dumps({
                    "manifest_version": 3,
                    "name": "Universal Job Collector",
                    "version": "1.0.0",
                    "description": "Universal job capture agent for Zillion PRO Job Scraper platform",
                    "permissions": ["activeTab", "scripting", "storage"],
                    "host_permissions": ["<all_urls>"],
                    "action": {
                        "default_popup": "popup/popup.html",
                        "default_title": "Zillion PRO Job Collector"
                    },
                    "background": {"service_worker": "background/service_worker.js"},
                    "content_scripts": [{
                        "matches": ["<all_urls>"],
                        "js": [
                            "content/extractors/cleaner.js",
                            "content/extractors/salary.js",
                            "content/extractors/jsonld.js",
                            "content/extractors/ats.js",
                            "content/extractors/generic.js",
                            "content/extractors/pagination.js",
                            "content/paginator.js",
                            "content/detector.js",
                            "content/auto_runner.js",
                            "content/content_script.js"
                        ],
                        "run_at": "document_idle"
                    }]
                }, indent=2)
                zip_file.writestr("manifest.json", manifest_content)

                # Read actual files from extension directory if accessible via relative paths
                local_ext = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../../extension"))
                if not os.path.exists(local_ext):
                    local_ext = os.path.abspath(os.path.join(os.getcwd(), "extension"))

                if os.path.exists(local_ext):
                    for root, _, files in os.walk(local_ext):
                        for file in files:
                            file_path = os.path.join(root, file)
                            rel_path = os.path.relpath(file_path, local_ext)
                            zip_file.write(file_path, rel_path)
                else:
                    # Built-in lightweight fallback files
                    zip_file.writestr("popup/popup.html", """<!DOCTYPE html><html><head><title>Zillion PRO Collector</title></head><body style="width:360px;padding:16px;background:#0f172a;color:#fff;"><h2>Zillion PRO Collector</h2><p>Ready to collect jobs.</p></body></html>""")
                    zip_file.writestr("popup/popup.js", """console.log('Zillion PRO Collector Loaded');""")
                    zip_file.writestr("background/service_worker.js", """console.log('Background Worker Active');""")

            zip_buffer.seek(0)
            return Response(
                content=zip_buffer.getvalue(),
                media_type="application/zip",
                headers={
                    "Content-Disposition": 'attachment; filename="universal-job-collector-extension.zip"',
                    "Access-Control-Expose-Headers": "Content-Disposition",
                },
            )

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
            for root, _, files in os.walk(extension_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    rel_path = os.path.relpath(file_path, extension_dir)
                    zip_file.write(file_path, rel_path)

        zip_buffer.seek(0)
        return Response(
            content=zip_buffer.getvalue(),
            media_type="application/zip",
            headers={
                "Content-Disposition": 'attachment; filename="universal-job-collector-extension.zip"',
                "Access-Control-Expose-Headers": "Content-Disposition",
            },
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error packaging extension ZIP: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Error packaging extension ZIP: {str(e)}"
        )


@router.post("/ingest", response_model=ExtensionIngestResponse)
async def ingest_jobs_from_extension(
    req: ExtensionIngestRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> ExtensionIngestResponse:
    """
    Universal ingestion endpoint for Chrome/Edge extension.
    Accepts jobs captured client-side, maps them to canonical schemas,
    runs strict multi-layer deduplication, and stores them in the database.
    """
    if not req.jobs:
        return ExtensionIngestResponse(
            received=0,
            created=0,
            duplicates=0,
            failed=0,
            job_ids=[],
            message="No jobs provided in payload.",
        )

    target_ws = req.workspace_id or DEFAULT_WORKSPACE_ID
    domain = req.source.domain
    if not domain and req.source.url:
        try:
            parsed = urlparse(req.source.url)
            domain = parsed.netloc or "web-capture"
        except Exception:
            domain = "web-capture"

    source = None

    # 1. Direct source_id selection from extension dropdown
    if req.source_id:
        source_res = await db.execute(
            select(Source).where(
                Source.id == req.source_id,
                or_(Source.workspace_id == target_ws, Source.workspace_id.is_(None)),
            )
        )
        source = source_res.scalar_one_or_none()
        if not source:
            fallback_res = await db.execute(select(Source).where(Source.id == req.source_id))
            source = fallback_res.scalar_one_or_none()

    # 2. Custom source / company name created from extension
    if not source and req.custom_source_name and req.custom_source_name.strip():
        custom_name = req.custom_source_name.strip()
        custom_query = select(Source).where(
            or_(Source.workspace_id == target_ws, Source.workspace_id.is_(None)),
            or_(Source.name == custom_name, Source.custom_name == custom_name),
        )
        custom_res = await db.execute(custom_query)
        source = custom_res.scalars().first()
        if not source:
            # Check if url is already taken by another source
            url_check = await db.execute(
                select(Source).where(Source.url == req.source.url)
            )
            existing_by_url = url_check.scalar_one_or_none()
            if existing_by_url:
                existing_by_url.name = custom_name
                existing_by_url.custom_name = custom_name
                source = existing_by_url
                await db.commit()
                await db.refresh(source)
            else:
                detected_ats = SourceDetector.detect_ats_from_url(req.source.url)
                ats_type = detected_ats if detected_ats != ATSType.UNKNOWN else ATSType.GENERIC
                scraper_type = ScraperType.ATS if ats_type != ATSType.GENERIC else ScraperType.GENERIC
                source = Source(
                    name=custom_name,
                    custom_name=custom_name,
                    url=req.source.url,
                    domain=domain,
                    workspace_id=target_ws,
                    scraper_type=scraper_type,
                    ats_type=ats_type,
                    is_auto_fetch_enabled=False,
                    is_ai_enabled=True,
                )
                db.add(source)
                await db.commit()
                await db.refresh(source)

    # 3. Fallback: match existing source by domain or URL
    if not source and domain and domain != "web-capture":
        domain_query = (
            select(Source)
            .where(
                or_(Source.domain == domain, Source.url.contains(domain)),
                or_(Source.workspace_id == target_ws, Source.workspace_id.is_(None)),
            )
            .order_by(Source.created_at.desc())
        )
        domain_res = await db.execute(domain_query)
        source = domain_res.scalars().first()

    if not source:
        source_query = select(Source).where(
            Source.url == req.source.url,
        )
        source_res = await db.execute(source_query)
        source = source_res.scalars().first()

    if not source:
        detected_ats = SourceDetector.detect_ats_from_url(req.source.url)
        ats_type = detected_ats if detected_ats != ATSType.UNKNOWN else ATSType.GENERIC
        scraper_type = ScraperType.ATS if ats_type != ATSType.GENERIC else ScraperType.GENERIC
        source = Source(
            name=f"Browser Capture: {domain}",
            url=req.source.url,
            domain=domain,
            workspace_id=target_ws,
            scraper_type=scraper_type,
            ats_type=ats_type,
            is_auto_fetch_enabled=False,
            is_ai_enabled=True,
        )
        db.add(source)
        await db.commit()
        await db.refresh(source)

    created_count = 0
    duplicate_count = 0
    failed_count = 0
    job_ids: List[int] = []
    needs_hydration_ids: List[int] = []

    for item in req.jobs:
        try:
            # Map ExtensionJobItem to ExtractedJob
            extracted = ExtractedJob(
                title=item.title.strip() if item.title else "Untitled Role",
                company=(item.company or "Unknown").strip(),
                location=item.location.strip() if item.location else None,
                salary_raw=item.salary.strip() if item.salary else None,
                description_markdown=item.description.strip() if item.description else None,
                apply_url=item.job_url.strip() if item.job_url else req.source.url,
                employment_type=item.employment_type,
                remote_type=item.remote_type or "UNKNOWN",
                experience_level=item.experience_level or "UNKNOWN",
                confidence_score=0.95,
                extracted_metadata=item.metadata or {},
            )

            job, is_new = await upsert_canonical_job(db, source.id, extracted)
            job_ids.append(job.id)

            if is_new:
                created_count += 1
            else:
                duplicate_count += 1

            # Optional folder association
            if req.folder_id and is_new:
                folder_check = await db.execute(
                    select(job_folders).where(
                        job_folders.c.job_id == job.id,
                        job_folders.c.folder_id == req.folder_id,
                    )
                )
                if not folder_check.first():
                    await db.execute(
                        job_folders.insert().values(
                            job_id=job.id,
                            folder_id=req.folder_id,
                        )
                    )

            # Collect for description hydration if missing or short
            if not job.description_markdown or len(job.description_markdown.strip()) < 100:
                if job.id not in needs_hydration_ids:
                    needs_hydration_ids.append(job.id)

        except Exception as e:
            logger.error(f"Error ingesting job '{item.title}': {e}", exc_info=True)
            failed_count += 1

    await db.commit()

    # Automatically trigger background description hydration for newly ingested jobs needing descriptions
    if needs_hydration_ids:
        background_tasks.add_task(
            DescriptionHydrationService.hydrate_jobs_background,
            job_ids=needs_hydration_ids,
        )

    msg = f"Processed {len(req.jobs)} jobs: {created_count} created, {duplicate_count} duplicates"
    if failed_count > 0:
        msg += f", {failed_count} failed"

    return ExtensionIngestResponse(
        received=len(req.jobs),
        created=created_count,
        duplicates=duplicate_count,
        failed=failed_count,
        job_ids=job_ids,
        message=msg,
    )


@router.get("/site-profile")
async def get_site_profile(domain: str) -> Dict[str, Any]:
    """
    Returns a previously learned/saved site profile (CSS selectors, pagination rules)
    for a given domain if available. Allows client extensions and server scrapers to
    reuse fast deterministic selectors without calling AI again.
    """
    clean_domain = domain.lower().replace("www.", "").strip()
    profile = SiteProfileManager.get_profile(clean_domain)
    if not profile:
        return {"found": False, "domain": clean_domain, "profile": None}

    return {
        "found": True,
        "domain": clean_domain,
        "profile": {
            "listing": {
                "card_selector": profile.listing.card_selector,
                "title_selector": profile.listing.title_selector,
                "company_selector": profile.listing.company_selector,
                "location_selector": profile.listing.location_selector,
                "salary_selector": profile.listing.salary_selector,
            },
            "pagination": {
                "pagination_type": profile.pagination.pagination_type,
                "next_selector": profile.pagination.next_selector,
            },
            "detail": {
                "title_selector": profile.detail.title_selector,
                "description_selector": profile.detail.description_selector,
                "company_selector": profile.detail.company_selector,
                "apply_selector": profile.detail.apply_selector,
            },
            "last_verified": profile.last_verified,
        },
    }


@router.post("/ai-extract", response_model=ExtensionAIExtractResponse)
async def ai_extract_from_text(
    req: ExtensionAIExtractRequest,
) -> ExtensionAIExtractResponse:
    """
    Level 3 AI Fallback & Site Script Generator: Receives clean relevant page text/HTML,
    extracts structured job fields, and infers/saves reusable CSS selector profiles
    so future runs use the learned fast script automatically.
    """
    target_ws = req.workspace_id or DEFAULT_WORKSPACE_ID
    provider = await AIClientService.get_active_provider(target_ws)

    domain = ""
    try:
        domain = urlparse(req.source_url).netloc.lower().replace("www.", "").strip()
    except Exception:
        domain = ""

    html_context = f"\nHTML Snippet:\n{req.html_snippet[:4000]}" if req.html_snippet else ""

    # If provider is active, ask LLM for structured extraction & selector inference
    if provider:
        prompt = f"""You are an expert job posting parser and web scraper engineer. Extract structured job details and infer CSS selectors from the following page content.
If the content contains a LISTING of multiple job postings, extract ALL visible jobs into the "jobs" array. If it is a SINGLE job detail page, populate the top-level job fields and leave "jobs" as null.

Page Title: {req.page_title or 'Job Posting'}
Source URL: {req.source_url}

Text Content:
{req.content[:8000]}
{html_context}

Return a valid JSON object matching EXACTLY this schema:
{{
  "page_type": "listing | detail",
  "title": "Job title if single posting, else null",
  "company": "Company name if single posting, else null",
  "location": "Location if single posting, else null",
  "salary": "Salary if single posting, else null",
  "employment_type": "Full-time | Part-time | Contract | Internship | null",
  "remote_type": "REMOTE | HYBRID | ONSITE | UNKNOWN",
  "description": "Full description markdown if single posting, else null",
  "apply_url": "Direct application URL if single posting, else null",
  "jobs": [
    {{
      "title": "Exact job title",
      "company": "Company or organization hiring",
      "location": "City, State, Country or Remote",
      "salary": "Compensation range or null",
      "employment_type": "Full-time | Part-time | Contract | null",
      "remote_type": "REMOTE | HYBRID | ONSITE | UNKNOWN",
      "description": "Short snippet or overview",
      "job_url": "Direct link or application URL"
    }}
  ],
  "learned_selectors": {{
    "card_selector": "CSS selector for repeating job cards if listing page, else null",
    "title_selector": "CSS selector for job title element",
    "description_selector": "CSS selector for job description body",
    "company_selector": "CSS selector for company element",
    "location_selector": "CSS selector for location element",
    "next_selector": "CSS selector for next page button if applicable, else null"
  }}
}}
"""
        try:
            raw_result = await provider.generate_completion(prompt)
            clean_json_str = raw_result.strip()
            if clean_json_str.startswith("```json"):
                clean_json_str = clean_json_str[7:]
            if clean_json_str.startswith("```"):
                clean_json_str = clean_json_str[3:]
            if clean_json_str.endswith("```"):
                clean_json_str = clean_json_str[:-3]
            clean_json_str = clean_json_str.strip()

            parsed = json.loads(clean_json_str)
            selectors = parsed.get("learned_selectors") or {}

            # Save learned site profile if domain is valid & save_script is True
            if req.save_script and domain:
                try:
                    profile = SiteProfile(
                        domain=domain,
                        listing=ListingProfile(
                            card_selector=selectors.get("card_selector") or ".job-card, li.job, article",
                            title_selector=selectors.get("title_selector"),
                            company_selector=selectors.get("company_selector"),
                            location_selector=selectors.get("location_selector"),
                        ),
                        pagination=PaginationProfile(
                            pagination_type="selector" if selectors.get("next_selector") else "path",
                            next_selector=selectors.get("next_selector"),
                        ),
                        detail=DetailProfile(
                            title_selector=selectors.get("title_selector"),
                            description_selector=selectors.get("description_selector") or ".job-description, main, article",
                            company_selector=selectors.get("company_selector"),
                        ),
                        last_verified=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    )
                    SiteProfileManager.save_profile(profile)
                except Exception as save_err:
                    logger.warning(f"Could not save learned site profile for {domain}: {save_err}")

            raw_jobs = parsed.get("jobs") or []
            parsed_job_items = []
            for j in raw_jobs:
                if isinstance(j, dict) and j.get("title"):
                    parsed_job_items.append(ExtensionJobItem(
                        title=j.get("title"),
                        company=j.get("company") or "Unknown",
                        location=j.get("location") or "Not specified",
                        salary=j.get("salary"),
                        employment_type=j.get("employment_type"),
                        remote_type=j.get("remote_type") or "UNKNOWN",
                        description=j.get("description"),
                        job_url=j.get("job_url") or req.source_url,
                    ))

            page_type = parsed.get("page_type") or ("listing" if len(parsed_job_items) > 1 else "detail")

            return ExtensionAIExtractResponse(
                title=parsed.get("title") or (parsed_job_items[0].title if parsed_job_items else req.page_title or "Extracted Role"),
                company=parsed.get("company") or (parsed_job_items[0].company if parsed_job_items else "Unknown"),
                location=parsed.get("location") or (parsed_job_items[0].location if parsed_job_items else None),
                salary=parsed.get("salary") or (parsed_job_items[0].salary if parsed_job_items else None),
                employment_type=parsed.get("employment_type") or (parsed_job_items[0].employment_type if parsed_job_items else None),
                remote_type=parsed.get("remote_type") or (parsed_job_items[0].remote_type if parsed_job_items else "UNKNOWN"),
                description=parsed.get("description") or (parsed_job_items[0].description if parsed_job_items else None),
                apply_url=parsed.get("apply_url") or req.source_url,
                confidence_score=0.95,
                extracted_via="ai",
                page_type=page_type,
                jobs=parsed_job_items if len(parsed_job_items) > 0 else None,
                learned_selectors=selectors,
            )
        except Exception as e:
            logger.warning(f"AI extraction failed, falling back to deterministic: {e}")

    # Fallback to deterministic extraction
    clean_title = req.page_title or "Job Posting"
    if " - " in clean_title:
        parts = clean_title.split(" - ")
        job_title = parts[0].strip()
        company = parts[1].strip()
    elif " at " in clean_title:
        parts = clean_title.split(" at ")
        job_title = parts[0].strip()
        company = parts[1].strip()
    elif " | " in clean_title:
        parts = clean_title.split(" | ")
        job_title = parts[0].strip()
        company = parts[1].strip()
    else:
        job_title = clean_title
        company = "Unknown"

    det_res = classify_job_deterministic(job_title, req.content)

    if req.save_script and domain:
        try:
            profile = SiteProfile(
                domain=domain,
                listing=ListingProfile(
                    card_selector=".job-card, li.job, article",
                    title_selector="h1, .job-title, .title",
                    company_selector=".company-name, .company",
                    location_selector=".location",
                ),
                pagination=PaginationProfile(
                    pagination_type="path",
                    next_selector="a.next, .pagination-next",
                ),
                detail=DetailProfile(
                    title_selector="h1, .job-title",
                    description_selector=".job-description, main, article",
                    company_selector=".company-name, .company",
                ),
                last_verified=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            )
            SiteProfileManager.save_profile(profile)
        except Exception as save_err:
            logger.warning(f"Could not save fallback site profile for {domain}: {save_err}")

    return ExtensionAIExtractResponse(
        title=job_title,
        company=company,
        location=None,
        salary=None,
        employment_type="Full-time",
        remote_type="UNKNOWN",
        description=det_res.get("clean_description_markdown") or req.content[:1000],
        apply_url=req.source_url,
        confidence_score=0.75,
        extracted_via="deterministic_fallback",
    )
