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
    normalize_employment_type,
    normalize_experience_level,
    normalize_location,
    normalize_remote_type,
    normalize_salary,
)

SYSTEM_PROMPT = """You are a strict technical job description parser and structured data extraction engine.
Your task is to analyze raw fetched job details, format the description cleanly into Markdown, and extract missing metadata fields ONLY if they are absent from the explicit input columns.

RULES FOR EXTRACTION:
1. DO NOT ADD OR HALLUCINATE ANY INFORMATION FROM YOUR END. Rely strictly on facts present in the provided title and text.
2. MISSING FIELDS FALLBACK: If salary/compensation, location, employment type, or experience level are missing/null in the input parameters but mentioned inside the raw job description, EXTRACT them into their respective JSON fields.
3. FORMAT DESCRIPTION: Reorganize and clean the job description using GitHub Flavored Markdown (bold headers, bullet points `• `). Remove boilerplate ads, duplicate titles, and social sharing links. Do not add outside text.

Return ONLY a valid JSON object matching this schema:
{
  "title": "Clean standardized job title",
  "hiring_company": "Hiring company name if mentioned in text/title, otherwise null",
  "location": "Job location (city, state, country, or Remote) if mentioned in text, otherwise null",
  "remote_type": "ONSITE" | "HYBRID" | "REMOTE" | "UNKNOWN",
  "employment_type": "FULL_TIME" | "PART_TIME" | "CONTRACT" | "INTERNSHIP" | "TEMPORARY" | "UNKNOWN",
  "experience_level": "ENTRY" | "JUNIOR" | "MID" | "SENIOR" | "LEAD" | "EXECUTIVE" | "UNKNOWN",
  "salary_raw": "Extracted compensation/salary text if present anywhere in description or title (e.g. '$90k - $120k/yr', '£65,000', '€50/hr'), otherwise null",
  "primary_category": "Sales | Accounting | Tax | Finance | Engineering | IT | Operations | HR | Legal | General",
  "semantic_tags": ["Array of extracted keywords and parent domain categories"],
  "clean_description_markdown": "Clean Markdown description using ONLY facts from the source text, divided into **About the Role**, **Responsibilities**, **Requirements**, **Compensation & Benefits** (if present)."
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
    
    # Try extracting location text via regex if present in description
    loc_match = re.search(r"location:\s*([^\n\r]+)", text or "", re.IGNORECASE)
    extracted_loc = loc_match.group(1).strip() if loc_match else None

    # Try extracting raw salary text via regex if present in description
    sal_match = re.search(r"(?:[\$£€]\s?\d{2,3}(?:,\d{3})*(?:\.\d{2})?|\d{2,3}\s?k)(?:\s?-\s?(?:[\$£€]\s?\d{2,3}(?:,\d{3})*|\d{2,3}\s?k))?\s?(?:per\s?year|/yr|annually|p\.a\.|/hr|per\s?hour)?", text or "", re.IGNORECASE)
    salary_raw = sal_match.group(0).strip() if sal_match else None

    if any(k in combined for k in ["transfer pricing", "direct tax", "indirect tax", "taxation", "tax manager", "tax executive", "gst", "corporate tax", "international tax"]):
        return {
            "title": title.strip() if title else "Untitled Position",
            "hiring_company": hiring_comp,
            "location": extracted_loc,
            "salary_raw": salary_raw,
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
            "title": title.strip() if title else "Untitled Position",
            "hiring_company": hiring_comp,
            "location": extracted_loc,
            "salary_raw": salary_raw,
            "primary_category": "Finance",
            "semantic_tags": tags,
            "clean_description_markdown": clean_text,
        }
    elif any(k in combined for k in ["sage intacct", "erp", "sap", "oracle netsuite", "salesforce", "systems specialist", "it procurement"]):
        return {
            "title": title.strip() if title else "Untitled Position",
            "hiring_company": hiring_comp,
            "location": extracted_loc,
            "salary_raw": salary_raw,
            "primary_category": "IT",
            "semantic_tags": ["IT", "Finance", "ERP", "Financial Systems", "Software"],
            "clean_description_markdown": clean_text,
        }
    elif any(k in combined for k in ["software", "developer", "engineer", "frontend", "backend", "full stack", "react", "python", "devops", "systems engineer"]):
        return {
            "title": title.strip() if title else "Untitled Position",
            "hiring_company": hiring_comp,
            "location": extracted_loc,
            "salary_raw": salary_raw,
            "primary_category": "Engineering",
            "semantic_tags": ["Engineering", "Software", "Development", "IT"],
            "clean_description_markdown": clean_text,
        }
    elif any(k in combined for k in ["business development", "sales", "account executive", "growth", "bdr", "sdr", "fabric", "furnishing", "commercial"]):
        return {
            "title": title.strip() if title else "Untitled Position",
            "hiring_company": hiring_comp,
            "location": extracted_loc,
            "salary_raw": salary_raw,
            "primary_category": "Sales",
            "semantic_tags": ["Sales", "Business Development", "Commercial"],
            "clean_description_markdown": clean_text,
        }
    elif any(k in combined for k in ["customer support", "customer success", "support executive", "client service"]):
        return {
            "title": title.strip() if title else "Untitled Position",
            "hiring_company": hiring_comp,
            "location": extracted_loc,
            "salary_raw": salary_raw,
            "primary_category": "Operations",
            "semantic_tags": ["Operations", "Customer Support", "Service Delivery"],
            "clean_description_markdown": clean_text,
        }
    
    return {
        "title": title.strip() if title else "Untitled Position",
        "hiring_company": hiring_comp,
        "location": extracted_loc,
        "salary_raw": salary_raw,
        "primary_category": "General",
        "semantic_tags": ["General"],
        "clean_description_markdown": clean_text,
    }


FREE_FALLBACK_MODELS = [
    "openrouter/auto",
    "google/gemini-2.0-flash-lite-preview-02-05:free",
    "qwen/qwen-2.5-coder-32b-instruct:free",
    "mistralai/mistral-small-24b-instruct-2501:free"
]


async def enrich_job_with_ai(raw_title: str, raw_content: str, workspace_id: Optional[str] = None, db: Optional[Any] = None) -> Dict[str, Any]:
    client, primary_model = await get_ai_client(workspace_id, db=db)
    if not client:
        return classify_job_deterministic(raw_title, raw_content)

    models_to_attempt = [primary_model] if primary_model else FREE_FALLBACK_MODELS

    for current_model in models_to_attempt:
        try:
            # First attempt with json_object response format and strict timeout
            try:
                response = await asyncio.wait_for(
                    client.chat.completions.create(
                        model=current_model,
                        messages=[
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": f"Title: {raw_title}\n\nJob Content:\n{raw_content[:5000]}"}
                        ],
                        response_format={"type": "json_object"},
                        temperature=0.1,
                        max_tokens=1800,
                    ),
                    timeout=8.0,
                )
            except Exception as fmt_err:
                err_lower = str(fmt_err).lower()
                if any(x in err_lower for x in ["429", "rate limit", "quota", "credit", "exceeded"]):
                    print(f"AI Provider Rate Limit (429): {fmt_err}. Falling back to instant deterministic beautification.")
                    return classify_job_deterministic(raw_title, raw_content)

                if "response_format" in err_lower or "400" in err_lower or "404" in err_lower:
                    response = await asyncio.wait_for(
                        client.chat.completions.create(
                            model=current_model,
                            messages=[
                                {"role": "system", "content": SYSTEM_PROMPT},
                                {"role": "user", "content": f"Title: {raw_title}\n\nJob Content:\n{raw_content[:5000]}"}
                            ],
                            temperature=0.1,
                            max_tokens=1800,
                        ),
                        timeout=8.0,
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
        workspace_id: Optional[str] = None,
        db: Optional[Any] = None
    ) -> Dict[str, Any]:
        return await enrich_job_with_ai(raw_title, raw_content, workspace_id, db=db)

    @classmethod
    async def enrich_job(
        cls,
        raw_text: str,
        current_job: Optional[ExtractedJob] = None,
        workspace_id: Optional[str] = None,
        db: Optional[Any] = None
    ) -> Optional[ExtractedJob]:
        raw_title = current_job.title if current_job else ""
        content_to_enrich = raw_text or (current_job.description_markdown if current_job else "")
        try:
            ai_data = await enrich_job_with_ai(raw_title, content_to_enrich, workspace_id, db=db)
        except Exception:
            return current_job

        if not ai_data:
            return current_job

        # Rule 1: Title Precedence (Keep existing explicit title)
        if current_job and current_job.title and current_job.title.strip():
            title = current_job.title
        else:
            title = clean_extracted_title(ai_data.get("title") or "Untitled Position")

        # Rule 2: Company Precedence (Keep existing explicit company if present)
        if current_job and current_job.company and current_job.company.strip() and current_job.company != "Unknown Company":
            hiring_comp = current_job.company
        else:
            hiring_comp = ai_data.get("hiring_company") or "Unknown Company"

        # Rule 3: Location Precedence (Keep existing explicit location if present)
        if current_job and current_job.location and current_job.location.strip() and current_job.location.lower() not in ["not specified", "unspecified", "unknown"]:
            location = current_job.location
        else:
            loc_candidate = ai_data.get("location")
            if loc_candidate and loc_candidate.lower() in ["not specified", "unspecified", "unknown"]:
                loc_candidate = None
            location = loc_candidate or "Remote"

        # Rule 4: Remote Type Precedence (Keep existing explicit remote_type if present)
        if current_job and current_job.remote_type and str(current_job.remote_type).upper() not in ["UNKNOWN", "NONE", ""]:
            remote_type = current_job.remote_type
        else:
            remote_type = ai_data.get("remote_type") or "ONSITE"

        # Rule 5: Salary Precedence (Keep existing explicit salary if present; extract from description ONLY if missing)
        if current_job and (current_job.salary_raw or current_job.salary_min or current_job.salary_max):
            salary_raw = current_job.salary_raw
            sal_min = current_job.salary_min
            sal_max = current_job.salary_max
            curr = current_job.salary_currency or "USD"
        else:
            salary_raw = ai_data.get("salary_raw")
            sal_min, sal_max, curr, sal_cleaned = normalize_salary(salary_raw)
            if sal_cleaned:
                salary_raw = sal_cleaned

        # Rule 6: Employment Type Precedence (Keep existing explicit employment_type if present)
        if current_job and current_job.employment_type and str(current_job.employment_type).upper() not in ["UNKNOWN", "NONE", ""]:
            employment_type = current_job.employment_type
        else:
            emp_type_candidate = ai_data.get("employment_type")
            if emp_type_candidate and emp_type_candidate != "UNKNOWN":
                employment_type = normalize_employment_type(emp_type_candidate)
            else:
                employment_type = "FULL_TIME"

        # Rule 7: Experience Level Precedence (Keep existing explicit experience_level if present)
        if current_job and current_job.experience_level and str(current_job.experience_level).upper() not in ["UNKNOWN", "NONE", ""]:
            experience_level = current_job.experience_level
        else:
            exp_level_candidate = ai_data.get("experience_level")
            if exp_level_candidate and exp_level_candidate != "UNKNOWN":
                experience_level = exp_level_candidate
            else:
                experience_level = normalize_experience_level(title, content_to_enrich)

        primary_cat = ai_data.get("primary_category") or "Finance"
        tags = ai_data.get("semantic_tags") or []

        # Rule 8: Always format description Markdown cleanly
        clean_desc = ai_data.get("clean_description_markdown") or clean_markdown_description(content_to_enrich, title=title)

        country, state, city = normalize_location(location)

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
            employment_type=employment_type,
            experience_level=experience_level,
            salary_min=sal_min,
            salary_max=sal_max,
            salary_currency=curr,
            salary_raw=salary_raw,
            description_markdown=clean_desc,
            apply_url=current_job.apply_url if current_job else "",
            external_job_id=current_job.external_job_id if current_job else None,
            confidence_score=0.99,
            extracted_metadata=meta,
        )
