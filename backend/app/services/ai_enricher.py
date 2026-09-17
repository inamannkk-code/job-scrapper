import asyncio
import json
import re
from typing import Optional, Dict, Any, List
from app.core.ai_client import AIClientService, get_ai_client
from app.scrapers.base import ExtractedJob
from app.scrapers.normalizer import (
    clean_extracted_title,
    clean_markdown_description,
    beautify_job_markdown,
    normalize_location,
    normalize_remote_type,
    normalize_salary,
)

SYSTEM_PROMPT = """You are an expert technical recruiter and executive job description editor.
Given a raw job title and description, extract structured metadata and rewrite the description into a beautifully structured, highly readable format.

Formatting Instructions for `clean_description_markdown`:
1. Use clean bold headings with an empty line before and after:
   **About the Role**

   **Key Responsibilities**

   **Qualifications & Requirements**

   **Compensation & Benefits** (if mentioned)

   **Additional Details** (shift, hybrid schedule, working hours)

2. Under bulleted sections (**Key Responsibilities**, **Qualifications & Requirements**, **Compensation & Benefits**):
   - Place EVERY bullet on its own new line starting with '• '.
   - Bold key qualification keywords for readability (e.g. '• **ACCA / CPA:** Minimum 3 years...').
3. ELIMINATE all clutter, boilerplate disclaimers, repeated job titles, 'Apply Now' buttons, code IDs, cookie notices, and dead links.
4. Separate all sections with double line breaks for pristine readability.

Return ONLY a valid JSON object matching this schema:
{
  "title": "Clean standardized job title without single-letter hyphens or code prefixes",
  "hiring_company": "Hiring company name if mentioned, otherwise leave empty",
  "location": "Standardized location (e.g. London, UK or Remote)",
  "remote_type": "ONSITE" | "HYBRID" | "REMOTE",
  "salary_raw": "Compensation text or 'Competitive'",
  "primary_category": "Top-level domain: Sales | Accounting | Tax | Finance | Engineering | IT | Operations | HR | Legal",
  "semantic_tags": ["Array of keywords and broader parent categories, e.g. ['Tax', 'Corporate Tax', 'Finance']"],
  "clean_description_markdown": "Beautifully structured Markdown text with bold section titles (**Title**) and bullet points (• ) separated by clean blank lines"
}
"""


def classify_job_deterministic(title: str, text: Optional[str] = None) -> Dict[str, Any]:
    """Fallback deterministic keyword classifier mapping roles to standard domains, semantic tags, and clean markdown."""
    combined = f"{title} {text or ''}".lower()
    clean_text = beautify_job_markdown(text or "", title=title)
    
    # Try extracting hiring company if present in text
    hiring_comp = None
    comp_match = re.search(r"(?:about|at|join)\s+([A-Z][A-Za-z0-9\s&]{2,25}?)(?:\s+(?:is|are|\.|,|!|\n))", text or "")
    if comp_match:
        cand = comp_match.group(1).strip()
        if cand.lower() not in ["the", "this", "our", "a", "an", "we", "us", "overview", "role"]:
            hiring_comp = cand
    
    if any(k in combined for k in ["transfer pricing", "direct tax", "indirect tax", "taxation", "tax manager", "tax executive", "gst", "corporate tax", "international tax"]):
        return {
            "title": clean_extracted_title(title),
            "hiring_company": hiring_comp,
            "primary_category": "Tax",
            "semantic_tags": ["Tax", "Finance", "Accounting", "Corporate Tax", "Direct Tax", "Transfer Pricing"],
            "clean_description_markdown": clean_text,
        }
    elif any(k in combined for k in ["credit controller", "credit control", "credit management", "accounts payable", "accounts receivable", "audit", "internal audit", "bookkeeper", "bookkeeping", "finance", "financial", "treasury"]):
        tags = ["Finance", "Accounting"]
        if "credit" in combined:
            tags.extend(["Credit Control", "Banking", "Collections"])
        if "audit" in combined:
            tags.extend(["Audit", "Internal Audit", "Risk Management"])
        if "bookkeep" in combined:
            tags.extend(["Bookkeeping", "General Ledger"])
        return {
            "title": clean_extracted_title(title),
            "hiring_company": hiring_comp,
            "primary_category": "Finance",
            "semantic_tags": tags,
            "clean_description_markdown": clean_text,
        }
    elif any(k in combined for k in ["sage intacct", "erp", "sap", "oracle netsuite", "salesforce", "systems specialist", "it procurement"]):
        return {
            "title": clean_extracted_title(title),
            "hiring_company": hiring_comp,
            "primary_category": "IT",
            "semantic_tags": ["IT", "Finance", "ERP", "Financial Systems", "Software"],
            "clean_description_markdown": clean_text,
        }
    elif any(k in combined for k in ["software", "developer", "engineer", "frontend", "backend", "full stack", "react", "python", "devops", "systems engineer"]):
        return {
            "title": clean_extracted_title(title),
            "hiring_company": hiring_comp,
            "primary_category": "Engineering",
            "semantic_tags": ["Engineering", "Software", "Development", "IT"],
            "clean_description_markdown": clean_text,
        }
    elif any(k in combined for k in ["business development", "sales", "account executive", "growth", "bdr", "sdr", "fabric", "furnishing", "commercial"]):
        return {
            "title": clean_extracted_title(title),
            "hiring_company": hiring_comp,
            "primary_category": "Sales",
            "semantic_tags": ["Sales", "Business Development", "Commercial"],
            "clean_description_markdown": clean_text,
        }
    elif any(k in combined for k in ["customer support", "customer success", "support executive", "client service"]):
        return {
            "title": clean_extracted_title(title),
            "hiring_company": hiring_comp,
            "primary_category": "Operations",
            "semantic_tags": ["Operations", "Customer Support", "Service Delivery"],
            "clean_description_markdown": clean_text,
        }
    
    return {
        "title": clean_extracted_title(title),
        "hiring_company": hiring_comp,
        "primary_category": "General",
        "semantic_tags": ["General"],
        "clean_description_markdown": clean_text,
    }


FREE_FALLBACK_MODELS = [
    "openrouter/free",
]


async def enrich_job_with_ai(raw_title: str, raw_content: str, workspace_id: Optional[str] = None) -> Dict[str, Any]:
    client, primary_model = await get_ai_client(workspace_id)
    if not client:
        return classify_job_deterministic(raw_title, raw_content)

    models_to_attempt = [primary_model] if primary_model else ["openrouter/free"]

    for current_model in models_to_attempt:
        try:
            # First attempt with json_object response format and strict timeout
            try:
                response = await asyncio.wait_for(
                    client.chat.completions.create(
                        model=current_model,
                        messages=[
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": f"Title: {raw_title}\n\nJob Content:\n{raw_content[:4000]}"}
                        ],
                        response_format={"type": "json_object"},
                        temperature=0.1,
                        max_tokens=1500,
                    ),
                    timeout=5.0,
                )
            except Exception as fmt_err:
                err_lower = str(fmt_err).lower()
                if any(x in err_lower for x in ["429", "rate limit", "quota", "credit", "exceeded"]):
                    print(f"AI Provider Rate Limit (429): {fmt_err}. Falling back to instant deterministic beautification.")
                    return classify_job_deterministic(raw_title, raw_content)

                if "response_format" in err_lower or "400" in err_lower:
                    response = await asyncio.wait_for(
                        client.chat.completions.create(
                            model=current_model,
                            messages=[
                                {"role": "system", "content": SYSTEM_PROMPT},
                                {"role": "user", "content": f"Title: {raw_title}\n\nJob Content:\n{raw_content[:4000]}"}
                            ],
                            temperature=0.1,
                            max_tokens=1500,
                        ),
                        timeout=5.0,
                    )
                else:
                    raise fmt_err

            content = response.choices[0].message.content
            if content:
                cleaned = content.strip()
                if "```json" in cleaned:
                    cleaned = cleaned.split("```json", 1)[1].split("```", 1)[0].strip()
                elif "```" in cleaned:
                    cleaned = cleaned.split("```", 1)[1].split("```", 1)[0].strip()
                
                # Extract first outermost JSON structure if text preamble exists
                json_match = re.search(r"(\{[\s\S]*\})", cleaned)
                if json_match:
                    cleaned = json_match.group(1)

                parsed = json.loads(cleaned)
                if not parsed.get("primary_category"):
                    det = classify_job_deterministic(raw_title, raw_content)
                    parsed["primary_category"] = det["primary_category"]
                    parsed["semantic_tags"] = list(set((parsed.get("semantic_tags") or []) + det["semantic_tags"]))
                desc = parsed.get("clean_description_markdown") or raw_content
                parsed["clean_description_markdown"] = beautify_job_markdown(desc, title=raw_title)
                return parsed
        except Exception as e:
            err_lower = str(e).lower()
            print(f"AI Provider enrichment failed with {current_model}: {e}")
            if any(x in err_lower for x in ["429", "rate limit", "quota", "credit", "exceeded"]):
                print("Rate limit reached. Instantly switching to deterministic beautification.")
                break
            continue

    return classify_job_deterministic(raw_title, raw_content)


class AIEnrichmentService:
    """
    Provider-Agnostic AI Enrichment & Semantic Classification Layer.
    Delegates to OpenRouter AI via AIClientService when active, with deterministic fallback.
    """

    @classmethod
    async def enrich_job_with_ai(
        cls,
        raw_title: str,
        raw_content: str,
        workspace_id: Optional[str] = None
    ) -> Dict[str, Any]:
        return await enrich_job_with_ai(raw_title, raw_content, workspace_id)

    @classmethod
    async def enrich_job(
        cls,
        raw_text: str,
        current_job: Optional[ExtractedJob] = None,
        workspace_id: Optional[str] = None
    ) -> Optional[ExtractedJob]:
        raw_title = current_job.title if current_job else ""
        content_to_enrich = raw_text or (current_job.description_markdown if current_job else "")
        try:
            ai_data = await enrich_job_with_ai(raw_title, content_to_enrich, workspace_id)
        except Exception:
            return current_job

        if not ai_data:
            return current_job

        title = clean_extracted_title(ai_data.get("title") or (current_job.title if current_job else "Untitled Position"))
        hiring_comp = (current_job.company if current_job and current_job.company else None) or ai_data.get("hiring_company") or "Unknown Company"
        loc_candidate = ai_data.get("location")
        if loc_candidate and loc_candidate.lower() in ["not specified", "unspecified", "unknown"]:
            loc_candidate = None
        location = (current_job.location if current_job and current_job.location else None) or loc_candidate or "Remote"
        remote_type = (current_job.remote_type if current_job and current_job.remote_type else None) or ai_data.get("remote_type") or "ONSITE"
        salary_raw = (current_job.salary_raw if current_job and current_job.salary_raw else None) or ai_data.get("salary_raw")
        primary_cat = ai_data.get("primary_category") or "Finance"
        tags = ai_data.get("semantic_tags") or []
        clean_desc = ai_data.get("clean_description_markdown") or clean_markdown_description(content_to_enrich, title=title)

        country, state, city = normalize_location(location)
        sal_min, sal_max, curr, sal_cleaned = normalize_salary(salary_raw)

        meta = (current_job.extracted_metadata if current_job else {}).copy()
        meta.update({
            "ai_enriched": True,
            "primary_category": primary_cat,
            "semantic_tags": tags,
        })

        return ExtractedJob(
            title=title,
            company=hiring_comp,
            location=location,
            country=country,
            state=state,
            city=city,
            remote_type=normalize_remote_type(f"{title} {location} {remote_type}"),
            employment_type=current_job.employment_type if current_job else "FULL_TIME",
            experience_level=current_job.experience_level if current_job else "MID",
            salary_min=sal_min or (current_job.salary_min if current_job else None),
            salary_max=sal_max or (current_job.salary_max if current_job else None),
            salary_currency=curr,
            salary_raw=sal_cleaned or salary_raw,
            description_markdown=clean_desc,
            apply_url=current_job.apply_url if current_job else "",
            external_job_id=current_job.external_job_id if current_job else None,
            confidence_score=0.99,
            extracted_metadata=meta,
        )
