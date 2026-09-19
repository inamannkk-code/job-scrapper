import datetime
import hashlib
import re
from typing import Optional, Tuple
from urllib.parse import urljoin
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.category import Category
from app.models.job import ExperienceLevel, Job, JobStatus, RemoteType
from app.models.job_source import JobSource
from app.models.source import Source
from app.models.tag import Tag, job_tags
from app.scrapers.base import ExtractedJob
from app.scrapers.normalizer import (
    clean_extracted_title,
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
    normalize_salary,
)
from app.services.ai_enricher import AIEnrichmentService, classify_job_deterministic
from app.services.smart_router import SmartRouterService


def compute_dedup_hash(company: str, title: str, location: Optional[str]) -> str:
    """
    Computes a deterministic SHA256 deduplication signature hash based on:
    normalized(company) + "|" + normalized(title) + "|" + normalized(location)
    """
    def clean_company(val: Optional[str]) -> str:
        if not val:
            return ""
        s = val.lower()
        # Remove common corporate legal suffixes to unify company entities
        s = re.sub(r'\b(inc|incorporated|llc|corp|corporation|ltd|limited|co|company)\b', '', s)
        return re.sub(r'[^a-z0-9]', '', s)

    def clean_str(val: Optional[str]) -> str:
        if not val:
            return ""
        return re.sub(r'[^a-z0-9]', '', val.lower())

    norm_company = clean_company(company)
    norm_title = clean_str(title)
    norm_location = clean_str(location)

    payload = f"{norm_company}|{norm_title}|{norm_location}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


async def upsert_canonical_job(
    db: AsyncSession,
    source_id: int,
    extracted: ExtractedJob,
) -> Tuple[Job, bool]:
    """
    Strict Multi-Layer Deduplication Engine with Workspace & Source Attribution:
    
    Layer 1: Check JobSource table by source_url or external_job_id.
    Layer 2: Check Job table by deterministic dedup_hash.
    
    If Match Found (Duplicate / Re-discovered):
      - Update last_updated_at timestamp on canonical Job.
      - Enrich missing metadata (description, compensation) if confidence is higher.
      - Add or update the link in job_sources.
      - Return (job, is_new=False).
      
    If Not Found:
      - Normalize salary, remote status, location, experience.
      - Create canonical Job record with hiring_company, source attribution, and workspace_id.
      - Apply Smart Ingestion Rules (auto-routing).
      - Return (job, is_new=True).
    """
    now = datetime.datetime.now(datetime.timezone.utc)

    # Fetch Source for attribution and workspace isolation
    source_res = await db.execute(select(Source).where(Source.id == source_id))
    source = source_res.scalar_one_or_none()
    workspace_id = source.workspace_id if source else "00000000-0000-0000-0000-000000000001"
    source_name_cached = (source.custom_name or source.name) if source else None
    source_url = source.url if source else None

    # Pre-insertion AI Enrichment & Column Segregation via OpenRouter
    try:
        enriched_extracted = await AIEnrichmentService.enrich_job(
            raw_text=extracted.description_markdown or "",
            current_job=extracted,
            workspace_id=workspace_id,
            db=db,
        )
        if enriched_extracted:
            extracted = enriched_extracted
    except Exception:
        pass  # Safe fallback to raw extracted data if AI service is disabled or unreachable

    # Compute deterministic deduplication hash from enriched/segregated entity
    dedup_hash = compute_dedup_hash(extracted.company, extracted.title, extracted.location)

    existing_job: Optional[Job] = None

    raw_apply = extracted.apply_url.strip() if extracted.apply_url else ""
    if raw_apply and not (raw_apply.startswith("http://") or raw_apply.startswith("https://")):
        canonical_apply_url = urljoin(source_url or "", raw_apply)
    elif not raw_apply and source_url:
        canonical_apply_url = source_url
    else:
        canonical_apply_url = raw_apply

    # Layer 1: Check by direct source URL or external job ID
    source_match_conditions = [JobSource.source_url == canonical_apply_url]
    if extracted.external_job_id and extracted.external_job_id.strip():
        source_match_conditions.append(JobSource.external_job_id == extracted.external_job_id.strip())

    js_match_stmt = (
        select(JobSource)
        .where(or_(*source_match_conditions))
        .limit(1)
    )
    js_match_res = await db.execute(js_match_stmt)
    existing_js_match = js_match_res.scalar_one_or_none()

    if existing_js_match:
        existing_job = await db.get(Job, existing_js_match.job_id)

    # Layer 2: Check by canonical deduplication hash if not already matched
    if not existing_job:
        hash_query = select(Job).where(Job.dedup_hash == dedup_hash)
        hash_result = await db.execute(hash_query)
        existing_job = hash_result.scalar_one_or_none()

    # --- Case A: Duplicate Position Found ---
    if existing_job:
        existing_job.last_updated_at = now

        # Restore from TRASH if re-discovered on live portal
        if existing_job.status == JobStatus.TRASH:
            existing_job.status = JobStatus.INBOX

        # Update attribution if missing
        if not existing_job.source_id:
            existing_job.source_id = source_id
            existing_job.source_name_cached = source_name_cached
            existing_job.source_url = source_url

        if not existing_job.hiring_company:
            existing_job.hiring_company = extracted.company

        # Enrich description and compensation if missing or higher confidence
        if extracted.description_markdown and (not existing_job.description_markdown or extracted.confidence_score >= existing_job.confidence_score):
            existing_job.description_markdown = extracted.description_markdown
        
        if extracted.salary_raw and not existing_job.salary_raw:
            existing_job.salary_min = extracted.salary_min
            existing_job.salary_max = extracted.salary_max
            existing_job.salary_currency = extracted.salary_currency
            existing_job.salary_raw = extracted.salary_raw

        # Add or update JobSource linkage
        js_query = select(JobSource).where(
            JobSource.job_id == existing_job.id,
            JobSource.source_id == source_id,
        )
        js_result = await db.execute(js_query)
        existing_source_link = js_result.scalar_one_or_none()

        if existing_source_link:
            existing_source_link.detected_at = now
            existing_source_link.source_url = extracted.apply_url
            existing_source_link.extracted_metadata = extracted.extracted_metadata
        else:
            new_source_link = JobSource(
                job_id=existing_job.id,
                source_id=source_id,
                external_job_id=extracted.external_job_id,
                source_url=canonical_apply_url,
                extracted_metadata=extracted.extracted_metadata,
                detected_at=now,
            )
            db.add(new_source_link)

        # Update category / tags if missing
        if not existing_job.category_id:
            cat_name = extracted.extracted_metadata.get("primary_category")
            tags_list = extracted.extracted_metadata.get("semantic_tags") or []
            if not cat_name:
                det = classify_job_deterministic(existing_job.title, existing_job.description_markdown)
                cat_name = det.get("primary_category")
                tags_list = list(set(tags_list + (det.get("semantic_tags") or [])))
            await _assign_category_and_tags(db, workspace_id, existing_job, cat_name, tags_list)

        return existing_job, False

    # --- Case B: Brand New Position ---
    country, state, city = normalize_location(extracted.location)
    remote_type_enum = getattr(RemoteType, normalize_remote_type(extracted.remote_type or extracted.location), RemoteType.UNKNOWN)
    exp_level_str = extracted.experience_level or normalize_experience_level(extracted.title, extracted.description_markdown)
    exp_level_enum = getattr(ExperienceLevel, str(exp_level_str).upper(), ExperienceLevel.UNKNOWN)

    sal_min = extracted.salary_min
    sal_max = extracted.salary_max
    sal_curr = extracted.salary_currency or "USD"
    sal_raw = extracted.salary_raw
    if sal_raw and (sal_min is None or sal_max is None):
        parsed_min, parsed_max, parsed_curr, _ = normalize_salary(sal_raw)
        sal_min = sal_min or parsed_min
        sal_max = sal_max or parsed_max
        sal_curr = sal_curr or parsed_curr

    is_ai = bool(extracted.extracted_metadata.get("ai_enriched", False))
    clean_title = clean_extracted_title(extracted.title)

    new_job = Job(
        workspace_id=workspace_id,
        title=clean_title,
        hiring_company=extracted.company,
        company=extracted.company,
        source_id=source_id,
        source_name_cached=source_name_cached,
        source_url=source_url,
        location=extracted.location,
        country=extracted.country or country,
        state=extracted.state or state,
        city=extracted.city or city,
        remote_type=remote_type_enum,
        employment_type=normalize_employment_type(extracted.employment_type),
        experience_level=exp_level_enum,
        salary_min=sal_min,
        salary_max=sal_max,
        salary_currency=sal_curr,
        salary_raw=sal_raw,
        description_markdown=extracted.description_markdown,
        apply_url=canonical_apply_url,
        status=JobStatus.INBOX,
        is_ai_enriched=is_ai,
        confidence_score=extracted.confidence_score,
        dedup_hash=dedup_hash,
        first_seen_at=now,
        last_updated_at=now,
    )
    db.add(new_job)
    await db.flush()  # Populate new_job.id

    # Automatically classify category and semantic tags
    cat_name = extracted.extracted_metadata.get("primary_category")
    tags_list = extracted.extracted_metadata.get("semantic_tags") or []
    if not cat_name:
        det = classify_job_deterministic(new_job.title, new_job.description_markdown)
        cat_name = det.get("primary_category")
        tags_list = list(set(tags_list + (det.get("semantic_tags") or [])))
    await _assign_category_and_tags(db, workspace_id, new_job, cat_name, tags_list)

    new_js = JobSource(
        job_id=new_job.id,
        source_id=source_id,
        external_job_id=extracted.external_job_id,
        source_url=extracted.apply_url,
        extracted_metadata=extracted.extracted_metadata,
        detected_at=now,
    )
    db.add(new_js)

    # Post-scraper hook: Smart Ingestion Auto-Routing
    try:
        await SmartRouterService.evaluate_and_route_job(
            db=db,
            workspace_id=workspace_id,
            job_id=new_job.id,
            job_data={
                "title": new_job.title,
                "hiring_company": new_job.hiring_company,
                "company": new_job.company,
                "source_id": new_job.source_id,
                "location": new_job.location,
                "salary_min": new_job.salary_min,
                "remote_type": new_job.remote_type.value if hasattr(new_job.remote_type, "value") else str(new_job.remote_type),
            },
        )
    except Exception:
        pass

    return new_job, True


async def _assign_category_and_tags(
    db: AsyncSession,
    workspace_id: str,
    job: Job,
    primary_category: Optional[str],
    semantic_tags: list[str],
):
    """Helper to assign and link Category and Tag records for a Job."""
    if primary_category and primary_category.strip():
        cat_name = primary_category.strip()
        cat_stmt = select(Category).where(
            Category.workspace_id == workspace_id,
            Category.name.ilike(cat_name)
        ).limit(1)
        cat_res = await db.execute(cat_stmt)
        cat = cat_res.scalar_one_or_none()
        if not cat:
            cat = Category(
                workspace_id=workspace_id,
                name=cat_name,
                description=f"Auto-classified category for {cat_name}",
            )
            db.add(cat)
            await db.flush()
        job.category_id = cat.id

    if semantic_tags and job.id:
        for tag_str in semantic_tags:
            tag_name = tag_str.strip()
            if not tag_name:
                continue
            tag_stmt = select(Tag).where(
                Tag.name.ilike(tag_name)
            ).limit(1)
            tag_res = await db.execute(tag_stmt)
            tag = tag_res.scalar_one_or_none()
            if not tag:
                tag = Tag(
                    name=tag_name,
                )
                db.add(tag)
                await db.flush()
            
            check_link = await db.execute(
                select(job_tags.c.tag_id).where(
                    job_tags.c.job_id == job.id,
                    job_tags.c.tag_id == tag.id,
                )
            )
            if not check_link.first():
                await db.execute(
                    job_tags.insert().values(
                        job_id=job.id,
                        tag_id=tag.id,
                    )
                )
