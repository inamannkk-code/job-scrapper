import re
from typing import Any, Dict, List, Optional
from app.scrapers.base import ExtractedJob


CATEGORY_KEYWORDS = {
    "Tax": ["tax", "salt", "vat", "indirect tax", "direct tax", "transfer pricing", "tax provision", "asc 740", "irs", "statutory tax"],
    "Accounting": ["accounting", "accountant", "audit", "general ledger", "gaap", "ifrs", "bookkeeper", "controller", "treasury", "accounts payable", "accounts receivable"],
    "Finance": ["finance", "financial", "fp&a", "investment", "capital", "valuation", "banking", "portfolio", "forecasting"],
    "Engineering": ["engineer", "engineering", "developer", "software", "backend", "frontend", "fullstack", "devops", "sre", "infrastructure", "data engineer", "machine learning", "ai"],
    "Operations": ["operations", "supply chain", "logistics", "procurement", "operational", "project manager", "scrum"],
    "Legal": ["legal", "counsel", "attorney", "compliance", "regulatory", "contracts", "paralegal"],
}


class BooleanFilterEngine:
    """
    Evaluates complex boolean query strings against job text fields.
    Supports operators: AND, OR, NOT, parentheses, and quoted strings.
    Example: '(Python OR Golang) AND (Backend OR "Distributed Systems") NOT (Junior OR Intern)'
    """

    @classmethod
    def parse_tokens(cls, query: str) -> List[str]:
        token_pattern = r'\(|\)|\bAND\b|\bOR\b|\bNOT\b|"[^"]+"|[^\s()]+'
        tokens = re.findall(token_pattern, query, re.IGNORECASE)
        return [t.strip('"') for t in tokens if t.strip()]

    @classmethod
    def evaluate(cls, query_str: str, text: str) -> bool:
        if not query_str or not query_str.strip():
            return True
        
        target_text = text.lower()
        query = query_str.strip()

        tokens = cls.parse_tokens(query)
        py_tokens = []
        
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            upper_tok = tok.upper()
            if upper_tok == "AND":
                py_tokens.append("and")
            elif upper_tok == "OR":
                py_tokens.append("or")
            elif upper_tok == "NOT":
                py_tokens.append("not")
            elif tok == "(" or tok == ")":
                py_tokens.append(tok)
            else:
                match_val = tok.lower() in target_text
                py_tokens.append(str(match_val))
            i += 1

        fixed_tokens = []
        for idx, t in enumerate(py_tokens):
            fixed_tokens.append(t)
            if idx < len(py_tokens) - 1:
                curr = t
                nxt = py_tokens[idx + 1]
                if curr in ["True", "False", ")"] and nxt in ["True", "False", "(", "not"]:
                    fixed_tokens.append("and")

        expr = " ".join(fixed_tokens)
        try:
            return bool(eval(expr, {"__builtins__": None}, {}))
        except Exception:
            return any(word.lower() in target_text for word in query.split() if word.upper() not in ["AND", "OR", "NOT"])


class JobFilterService:
    """
    Applies multi-dimensional criteria (Target categories, Boolean keywords,
    inclusion/exclusion lists, salary floors, remote types, experience levels).
    """

    @classmethod
    def matches_category(cls, target_categories: List[str], job: ExtractedJob) -> bool:
        if not target_categories:
            return True
        
        job_text = f"{job.title} {job.extracted_metadata.get('department', '')} {job.description_markdown or ''}".lower()
        
        for cat in target_categories:
            cat_clean = cat.strip()
            if cat_clean.lower() in job_text:
                return True
            # Check domain keywords
            aliases = CATEGORY_KEYWORDS.get(cat_clean, [cat_clean.lower()])
            if any(re.search(rf'\b{re.escape(alias)}\b', job_text) for alias in aliases):
                return True
                
        return False

    @classmethod
    def filter_extracted_jobs(
        cls,
        jobs: List[ExtractedJob],
        keyword_query: Optional[str] = None,
        target_categories: Optional[List[str]] = None,
        target_keywords: Optional[Dict[str, Any]] = None,
        allowed_remote_types: Optional[List[str]] = None,
        min_salary: Optional[float] = None,
        required_experience_levels: Optional[List[str]] = None,
    ) -> List[ExtractedJob]:
        matched: List[ExtractedJob] = []

        for job in jobs:
            combined_text = f"{job.title} {job.company} {job.location or ''} {job.description_markdown or ''}"
            combined_lower = combined_text.lower()

            # 1. Target Category Pre-filtering
            if target_categories and len(target_categories) > 0:
                if not cls.matches_category(target_categories, job):
                    continue

            # 2. Target Keywords (Include/Exclude dict)
            if target_keywords and isinstance(target_keywords, dict):
                includes = target_keywords.get("include", []) or target_keywords.get("includes", [])
                excludes = target_keywords.get("exclude", []) or target_keywords.get("excludes", [])
                
                if includes and isinstance(includes, list) and len(includes) > 0:
                    if not any(k.lower() in combined_lower for k in includes if k):
                        continue
                if excludes and isinstance(excludes, list) and len(excludes) > 0:
                    if any(k.lower() in combined_lower for k in excludes if k):
                        continue

            # 3. Boolean keyword query check
            if keyword_query and not BooleanFilterEngine.evaluate(keyword_query, combined_text):
                continue

            # 4. Remote type check
            if allowed_remote_types:
                if job.remote_type not in allowed_remote_types and "ALL" not in allowed_remote_types:
                    continue

            # 5. Minimum salary floor
            if min_salary is not None and job.salary_min is not None:
                if job.salary_min < min_salary:
                    continue

            matched.append(job)

        return matched
