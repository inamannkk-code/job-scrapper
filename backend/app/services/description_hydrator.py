import asyncio
import json
import logging
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.job import Job
from app.scrapers.normalizer import (
    clean_extracted_title,
    clean_markdown_description,
    extract_clean_description,
    normalize_location,
    normalize_remote_type,
    normalize_salary,
)

logger = logging.getLogger(__name__)


class DescriptionHydrationService:
    """
    Asynchronous Description Hydration and Detail Enrichment Service.
    Automatically fetches job detail pages (with Chrome TLS impersonation)
    to populate full markdown descriptions, salary details, and employer info
    for jobs captured from search/listing pages.
    """

    @staticmethod
    def _fetch_html_sync(url: str) -> tuple[int, str]:
        """Synchronous fetch using curl_cffi for TLS fingerprint stealth."""
        try:
            from curl_cffi import requests as cffi_requests

            resp = cffi_requests.get(url, impersonate="chrome124", timeout=15)
            return resp.status_code, resp.text
        except Exception as err:
            logger.warning("Description hydration fetch failed for %s: %s", url, err)
            return 0, ""

    @classmethod
    async def fetch_html(cls, url: str) -> tuple[int, str]:
        """Non-blocking HTML fetch in thread executor."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, cls._fetch_html_sync, url)

    @classmethod
    def extract_details_from_html(
        cls, html: str, url: str, job_title: str = ""
    ) -> Dict[str, Any]:
        """
        Parses HTML for:
        1. JSON-LD Schema.org JobPosting description and metadata.
        2. Semantic HTML description containers (.job-description, .prose, article, main).
        3. Hiring company and salary fallback.
        """
        soup = BeautifulSoup(html, "html.parser")
        description_md = ""
        company = None
        salary_raw = None
        location = None

        # 1. Check Schema.org JSON-LD
        for script in soup.find_all("script", type="application/ld+json"):
            if not script.string:
                continue
            try:
                data = json.loads(script.string)
                postings = []
                if isinstance(data, dict):
                    if data.get("@type") == "JobPosting":
                        postings.append(data)
                    elif "@graph" in data and isinstance(data["@graph"], list):
                        postings.extend(
                            [
                                item
                                for item in data["@graph"]
                                if isinstance(item, dict)
                                and item.get("@type") == "JobPosting"
                            ]
                        )
                elif isinstance(data, list):
                    postings.extend(
                        [
                            item
                            for item in data
                            if isinstance(item, dict)
                            and item.get("@type") == "JobPosting"
                        ]
                    )

                for p in postings:
                    raw_title = p.get("title")
                    if raw_title and len(raw_title.strip()) >= 3:
                        job_title = clean_extracted_title(raw_title.strip())

                    raw_desc = p.get("description")
                    if raw_desc and len(raw_desc.strip()) > 50:
                        description_md = clean_markdown_description(
                            raw_desc, title=job_title
                        )

                    hiring_org = p.get("hiringOrganization")
                    if isinstance(hiring_org, dict):
                        org_name = hiring_org.get("name")
                        if (
                            org_name
                            and org_name.strip()
                            and "hidden" not in org_name.lower()
                            and not any(bad in org_name.lower() for bad in ["browse all", "accounting jobs", "job board", "job listings"])
                        ):
                            company = org_name.strip()

                    base_sal = p.get("baseSalary") or p.get("estimatedSalary")
                    if isinstance(base_sal, dict):
                        val = base_sal.get("value")
                        curr = base_sal.get("currency", "USD")
                        if isinstance(val, dict):
                            sal_min = val.get("minValue")
                            sal_max = val.get("maxValue")
                            if sal_min and sal_max:
                                salary_raw = f"{curr} {sal_min} - {sal_max}"
                            elif sal_min or sal_max:
                                salary_raw = f"{curr} {sal_min or sal_max}"
                        elif val:
                            salary_raw = f"{curr} {val}"

                    if description_md:
                        break
            except Exception:
                pass
            if description_md:
                break

        # 2. Semantic HTML Description Fallback
        if not description_md:
            description_md = extract_clean_description(soup, title=job_title)

        # 3. Targeted container fallback if extract_clean_description returned empty
        if not description_md or len(description_md.strip()) < 50:
            containers = [
                soup.find("div", class_=lambda c: c and "prose" in c),
                soup.find(
                    "div",
                    class_=lambda c: c
                    and any(
                        k in c
                        for k in [
                            "job-description",
                            "jobdescription",
                            "job-details",
                            "description",
                        ]
                    ),
                ),
                soup.find(id=lambda i: i and "job-description" in i),
                soup.find("article"),
                soup.find("main"),
            ]
            for c in containers:
                if c:
                    md = clean_markdown_description(c.get_text("\n"), title=job_title)
                    if len(md.strip()) > 50:
                        description_md = md
                        break

        # Filter out site titles from company fallback
        if company and any(bad in company.lower() for bad in ["browse all", "accounting jobs", "job board", "job listings"]):
            company = None

        return {
            "title": job_title if job_title else None,
            "description_markdown": description_md.strip() if description_md else None,
            "company": company,
            "salary_raw": salary_raw,
            "location": location,
        }

    @classmethod
    async def hydrate_single_job(
        cls, job_id: int, db: Optional[AsyncSession] = None
    ) -> bool:
        """Hydrates a single job with description and details from its URL."""
        owns_session = False
        if db is None:
            session_ctx = AsyncSessionLocal()
            owns_session = True
            session = await session_ctx.__aenter__()
        else:
            session = db

        try:
            res = await session.execute(select(Job).where(Job.id == job_id))
            job = res.scalar_one_or_none()
            if not job:
                return False

            # Check if job already has a substantial description
            if job.description_markdown and len(job.description_markdown.strip()) > 100:
                return False

            # Resolve target URL
            target_url = job.apply_url or ""
            if not target_url and job.extracted_metadata:
                target_url = job.extracted_metadata.get("job_url", "")

            parsed = urlparse(target_url)
            if not parsed.scheme or not parsed.netloc:
                return False

            status, html = await cls.fetch_html(target_url)
            if status != 200 or not html:
                return False

            extracted = cls.extract_details_from_html(
                html, target_url, job_title=job.title
            )
            updated = False

            if extracted.get("title") and (
                len(job.title) > 60
                or "today" in job.title.lower()
                or "remote" in job.title.lower()
                or "full time" in job.title.lower()
            ):
                job.title = extracted["title"]
                updated = True

            if extracted["description_markdown"]:
                job.description_markdown = extracted["description_markdown"]
                updated = True

            if extracted["company"] and (
                not job.company
                or job.company in ["Unknown", "Company Name Hidden", "Company"]
            ):
                job.company = extracted["company"]
                job.hiring_company = extracted["company"]
                updated = True

            if extracted["salary_raw"] and not job.salary_raw:
                sal_min, sal_max, curr, cleaned = normalize_salary(
                    extracted["salary_raw"]
                )
                job.salary_raw = cleaned or extracted["salary_raw"]
                job.salary_min = sal_min
                job.salary_max = sal_max
                job.salary_currency = curr
                updated = True

            if updated:
                await session.commit()
                logger.info(
                    "Hydrated job %s ('%s'): desc len=%s",
                    job.id,
                    job.title,
                    len(job.description_markdown or ""),
                )
                return True

            return False

        except Exception as err:
            logger.warning("Error hydrating job %s: %s", job_id, err)
            if owns_session:
                await session.rollback()
            return False
        finally:
            if owns_session:
                await session_ctx.__aexit__(None, None, None)

    @classmethod
    async def hydrate_jobs_background(
        cls, job_ids: List[int], concurrency: int = 5
    ) -> int:
        """Background worker to hydrate a list of newly ingested or existing jobs."""
        if not job_ids:
            return 0

        logger.info(
            "Starting background description hydration for %s jobs", len(job_ids)
        )
        sem = asyncio.Semaphore(concurrency)
        hydrated_count = 0

        async def _worker(jid: int):
            nonlocal hydrated_count
            async with sem:
                await asyncio.sleep(0.3)
                ok = await cls.hydrate_single_job(jid)
                if ok:
                    hydrated_count += 1

        tasks = [_worker(jid) for jid in job_ids]
        await asyncio.gather(*tasks, return_exceptions=True)
        logger.info(
            "Completed background description hydration: %s/%s jobs hydrated",
            hydrated_count,
            len(job_ids),
        )
        return hydrated_count
