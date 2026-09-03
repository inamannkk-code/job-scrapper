import json
import re
from typing import Optional, Dict, Any
from app.core.ai_client import AIClientService
from app.scrapers.base import ExtractedJob


class AIEnrichmentService:
    """
    Provider-Agnostic AI Enrichment & Fallback Parsing Layer.
    Delegates to the active configured provider (OpenRouter, OpenAI, Gemini) via AIClientService.
    Strictly opt-in: operates only when an API key is configured and AI is enabled.
    """

    @classmethod
    async def enrich_job(
        cls,
        raw_text: str,
        current_job: Optional[ExtractedJob] = None,
        workspace_id: Optional[str] = None
    ) -> Optional[ExtractedJob]:
        provider = await AIClientService.get_active_provider(workspace_id)
        if not provider:
            return current_job

        prompt = (
            "You are an expert HR and recruitment data extraction engine. "
            "Extract structured information from this job posting text into a valid JSON object with the following keys:\n"
            "- title: string\n"
            "- company: string\n"
            "- location: string\n"
            "- remote_type: 'REMOTE' | 'HYBRID' | 'ONSITE' | 'UNKNOWN'\n"
            "- employment_type: string\n"
            "- experience_level: 'ENTRY' | 'MID' | 'SENIOR' | 'LEAD' | 'EXECUTIVE' | 'UNKNOWN'\n"
            "- salary_min: number or null\n"
            "- salary_max: number or null\n"
            "- salary_currency: string (e.g. 'CAD', 'USD', 'INR', 'GBP', 'EUR')\n"
            "- summary_markdown: string\n\n"
            f"Job Posting Text:\n{raw_text[:5000]}\n\n"
            "Output ONLY valid JSON:"
        )

        system_prompt = (
            "You are a recruitment structured data extraction assistant. "
            "Return only valid JSON adhering strictly to the requested schema."
        )

        try:
            raw_json = await provider.generate_completion(
                prompt=prompt,
                system_prompt=system_prompt,
                json_mode=True,
                temperature=0.1,
            )
            if not raw_json or not raw_json.strip():
                return current_job

            clean_json_str = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_json.strip(), flags=re.MULTILINE)
            data = json.loads(clean_json_str)

            title = data.get("title") or (current_job.title if current_job else "Untitled Position")
            company = data.get("company") or (current_job.company if current_job else "Unknown Company")
            sal_min = data.get("salary_min")
            sal_max = data.get("salary_max")
            sal_curr = data.get("salary_currency") or "USD"
            sal_raw = f"{sal_min} - {sal_max} {sal_curr}" if sal_min and sal_max else None

            return ExtractedJob(
                title=title,
                company=company,
                location=data.get("location") or (current_job.location if current_job else "Remote"),
                remote_type=data.get("remote_type") or "UNKNOWN",
                employment_type=data.get("employment_type"),
                experience_level=data.get("experience_level") or "UNKNOWN",
                salary_min=float(sal_min) if sal_min else None,
                salary_max=float(sal_max) if sal_max else None,
                salary_currency=sal_curr,
                salary_raw=sal_raw or (current_job.salary_raw if current_job else None),
                description_markdown=data.get("summary_markdown") or (current_job.description_markdown if current_job else raw_text),
                apply_url=current_job.apply_url if current_job else "",
                confidence_score=0.99,
                extracted_metadata={
                    "ai_enriched": True,
                    "provider": provider.provider_name,
                    "model": provider.model,
                }
            )
        except Exception:
            return current_job
