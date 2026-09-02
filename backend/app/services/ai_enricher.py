import json
import re
from typing import Optional, Dict, Any
import httpx
from app.core.config import settings
from app.scrapers.base import ExtractedJob


class AIEnrichmentService:
    """
    Multi-Provider AI Enrichment & Fallback Parsing Layer.
    Supports Google Gemini API (gemini-1.5-flash / gemini-2.5-flash) and OpenAI (gpt-4o / gpt-4o-mini).
    Strictly opt-in and operates only when an API key is configured and source.is_ai_enabled is True.
    """

    @classmethod
    def is_available(cls) -> bool:
        return bool(
            (settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip()) or
            (settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.strip())
        )

    @classmethod
    def get_active_provider(cls) -> str:
        if settings.AI_PROVIDER == "gemini" and settings.GEMINI_API_KEY:
            return "gemini"
        elif settings.OPENAI_API_KEY:
            return "openai"
        elif settings.GEMINI_API_KEY:
            return "gemini"
        return "none"

    @classmethod
    async def enrich_job(cls, raw_text: str, current_job: Optional[ExtractedJob] = None) -> Optional[ExtractedJob]:
        if not cls.is_available():
            return current_job

        provider = cls.get_active_provider()
        if provider == "gemini":
            return await cls._enrich_with_gemini(raw_text, current_job)
        elif provider == "openai":
            return await cls._enrich_with_openai(raw_text, current_job)
        return current_job

    @classmethod
    async def _enrich_with_gemini(cls, raw_text: str, current_job: Optional[ExtractedJob] = None) -> Optional[ExtractedJob]:
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            return current_job

        model = settings.GEMINI_MODEL or "gemini-1.5-flash"
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

        prompt = (
            "You are an expert HR and job market data extractor. "
            "Extract structured information from this job posting into a valid JSON object with the following keys:\n"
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
            "Output ONLY raw valid JSON (no markdown fences, no explanatory text):"
        )

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json"
            }
        }

        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(endpoint, json=payload)
                if resp.status_code != 200:
                    return current_job

                data_res = resp.json()
                text_out = data_res["candidates"][0]["content"]["parts"][0]["text"]
                # Clean any markdown fences if present
                clean_json_str = re.sub(r"^```(?:json)?\s*|\s*```$", "", text_out.strip(), flags=re.MULTILINE)
                data = json.loads(clean_json_str)

                return cls._build_extracted_job(data, current_job, raw_text, model, "gemini")
        except Exception:
            return current_job

    @classmethod
    async def _enrich_with_openai(cls, raw_text: str, current_job: Optional[ExtractedJob] = None) -> Optional[ExtractedJob]:
        api_key = settings.OPENAI_API_KEY
        if not api_key:
            return current_job

        try:
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=api_key)

            system_prompt = (
                "You are an expert recruitment and HR data extraction engine. "
                "Extract structured job information from the provided raw job posting text. "
                "Return a valid JSON object matching the requested schema strictly."
            )

            prompt = f"Raw Job Posting:\n\n{raw_text[:4000]}"

            response = await client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "job_extraction",
                        "schema": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "company": {"type": "string"},
                                "location": {"type": "string"},
                                "remote_type": {"type": "string", "enum": ["REMOTE", "HYBRID", "ONSITE", "UNKNOWN"]},
                                "employment_type": {"type": "string"},
                                "experience_level": {"type": "string", "enum": ["ENTRY", "MID", "SENIOR", "LEAD", "EXECUTIVE", "UNKNOWN"]},
                                "salary_min": {"type": ["number", "null"]},
                                "salary_max": {"type": ["number", "null"]},
                                "salary_currency": {"type": "string"},
                                "summary_markdown": {"type": "string"},
                            },
                            "required": ["title", "company", "remote_type", "experience_level"],
                            "additionalProperties": False
                        }
                    }
                },
                temperature=0.1,
            )

            content = response.choices[0].message.content
            if not content:
                return current_job

            data = json.loads(content)
            return cls._build_extracted_job(data, current_job, raw_text, settings.OPENAI_MODEL, "openai")
        except Exception:
            return current_job

    @classmethod
    def _build_extracted_job(
        cls,
        data: Dict[str, Any],
        current_job: Optional[ExtractedJob],
        raw_text: str,
        model_name: str,
        provider: str
    ) -> ExtractedJob:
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
            extracted_metadata={"ai_enriched": True, "provider": provider, "model": model_name}
        )
