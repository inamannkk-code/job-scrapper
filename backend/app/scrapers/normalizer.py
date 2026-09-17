import re
from typing import Optional, Tuple
import html2text
from bs4 import BeautifulSoup


# Initialize html2text converter
_html2text_handler = html2text.HTML2Text()
_html2text_handler.ignore_links = False
_html2text_handler.ignore_images = True
_html2text_handler.body_width = 0  # No wrapping


def clean_extracted_title(raw_title: Optional[str]) -> str:
    """
    Sanitizes raw job title, removing character-hyphenation artifacts (e.g. -S-e-n-i-o-r- -E-x-e-c-u-t-i-v-e-),
    unicode replacement characters, and extraneous surrounding delimiters.
    """
    if not raw_title:
        return "Untitled Position"
    
    # Normalize unicode quotes and dashes
    s = raw_title.replace("\u2013", " - ").replace("\u2014", " - ").replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\xa0", " ").replace("\u00a0", " ")
    
    # Strip unicode replacement characters, null bytes, and non-ascii artifacts
    s = re.sub(r'[\ufffd\uFFFD\x00\x7f-\x9f]', ' - ', s).strip()

    # 1. Collapse spaced single letter tokens if present: "S - e - n - i - o - r"
    for _ in range(30):
        new_s = re.sub(r'(?<=\b[A-Za-z0-9])\s*-\s*(?=[A-Za-z0-9]\b)', '', s)
        if new_s == s:
            break
        s = new_s

    # 2. Process word-by-word to un-mangle letter-by-letter hyphens
    words = s.split()
    cleaned_words = []
    for w in words:
        if re.search(r'(?:-[A-Za-z0-9]){2,}|(?:[A-Za-z0-9]-){2,}', w):
            w = w.replace('-', '')
        elif w.strip() in ['-&-', '- -', '---']:
            w = w.replace('-', '').strip() or '-'
        cleaned_words.append(w)
    
    s = ' '.join(cleaned_words)
    s = re.sub(r'\s*-\s*&\s*-\s*', ' & ', s)
    s = re.sub(r'\s*-\s*-\s*', ' - ', s)
    s = re.sub(r'\s*-\s*/\s*-\s*', ' / ', s)
    s = re.sub(r'\s+', ' ', s).strip(' -')
    return s or "Untitled Position"


clean_job_title = clean_extracted_title  # Alias for backward compatibility


def beautify_job_markdown(text: str, title: str = "") -> str:
    """
    Transforms cluttered, messy, or unstructured job descriptions into clean,
    professionally formatted Markdown with standardized section headers and bullet points.
    Works seamlessly for both AI output and raw scraped text.
    """
    if not text or not text.strip():
        return ""

    # 0. Replace smart quotes, dashes, non-breaking spaces
    s = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\xa0", " ").replace("\u00a0", " ")

    # 1. Clean invisible characters and replacement tokens
    s = re.sub(r'[\ufffd\uFFFD\x00\x7f-\x9f]', '', s)

    # 2. Strip leading title repetitions, 'Share', 'Code: ...', 'Job Description :'
    s = re.sub(r'^.*?#{1,6}\s*Job Description\s*:?\s*', '', s, flags=re.DOTALL | re.I)
    if title:
        title_prefix = re.escape(clean_extracted_title(title))
        s = re.sub(rf'^\s*#{0,6}\s*{title_prefix}[^\n]*\n*', '', s, flags=re.IGNORECASE)

    # Strip boilerplate inline phrases
    s = re.sub(r'(?i)\b(?:share(?:\s+this\s+job)?|apply\s+now|apply\s+for\s+this\s+job|back\s+to\s+search)\b[.,;:!]?', '', s)
    s = re.sub(r'(?i)\bcode\s*:\s*[a-z0-9_\-]+', '', s)

    lines = s.split('\n')
    body_lines = []
    in_header = True
    for line in lines:
        st = line.strip()
        if in_header:
            if not st:
                continue
            if st.lower() in ['share', 'apply', 'apply now', 'apply for this job', 'back to search']:
                continue
            if title and re.match(r'^#{0,6}\s*(?:' + re.escape(title[:12].lower()) + r'|share|vacancydetail)', st.lower()):
                continue
            if re.match(r'^\*{0,2}code\s*:\s*[a-z0-9_\-]+\*{0,2}$', st.lower()):
                continue
            in_header = False
        body_lines.append(line)
    s = '\n'.join(body_lines)

    # 3. Standardize known section headers into bold format
    known_headings = [
        ("About the Role", [
            r"about (?:the )?(?:role|job|position|opportunity|us|company|team)",
            r"who we are",
            r"company overview",
            r"overview",
            r"the company",
            r"the position",
            r"the role",
            r"role (?:overview|summary|purpose|description)",
            r"job (?:summary|purpose|description|overview)",
            r"the opportunity",
        ]),
        ("Key Responsibilities", [
            r"(?:key |primary |core )?responsibilities(?: include)?",
            r"what you(?:'ll| will) do",
            r"duties (?:and|&) responsibilities",
            r"core duties",
            r"your role (?:and|&) impact",
            r"day[- ]to[- ]day",
            r"tasks (?:and|&) deliverables",
            r"accountabilities",
            r"responsibilities",
        ]),
        ("Qualifications & Requirements", [
            r"qualifications (?:and|&) requirements",
            r"qualifications",
            r"requirements",
            r"what you(?:'ll| will) need",
            r"what you(?:'ll| will) bring",
            r"skills (?:and|&) (?:requirements|experience)",
            r"skills",
            r"required (?:skills|experience|qualifications)",
            r"must[- ]have(?: skills)?",
            r"who you are",
            r"candidate profile",
            r"experience required",
        ]),
        ("Compensation & Benefits", [
            r"compensation (?:and|&) benefits",
            r"benefits (?:and|&) perks",
            r"salary (?:and|&) benefits",
            r"what we offer",
            r"why join us",
            r"perks (?:and|&) benefits",
            r"benefits",
            r"perks",
            r"rewards",
        ]),
        ("Additional Details", [
            r"additional (?:details|information)",
            r"working conditions",
            r"work schedule",
            r"working hours",
            r"location (?:and|&) schedule",
            r"employment details",
            r"other details",
        ]),
    ]

    # Standardize headers whether at line start or preceded by sentence boundaries
    for std_name, patterns in known_headings:
        pattern_str = "|".join(patterns)
        regex = re.compile(
            rf"(?:^|(?<=[.:\s]))\s*(?:\*\*\s*)?(?:#{1,6}\s*)?({pattern_str})\s*[:\-–]?\s*(?:\*\*)?(?=\s+|$)",
            re.IGNORECASE
        )

        def _format_heading(m, default_std=std_name):
            matched = re.sub(r'^[#*\s]+|[#*:\s\-–]+$', '', m.group(0)).strip()
            if matched.lower() in ["role overview", "job summary", "position summary", "company overview", "overview"]:
                title_text = matched.title()
            elif matched.lower() in ["responsibilities", "requirements", "qualifications", "benefits", "perks"]:
                title_text = matched.title()
            else:
                title_text = default_std
            return f"\n\n**{title_text}**\n\n"

        s = regex.sub(_format_heading, s)

    # 4. Break inline bullets into clean new lines
    s = re.sub(r"(?<=[.:\s])\s*[-–—•\*\+]\s+(?=[A-Z0-9\"\'\(\[])", "\n• ", s)
    s = re.sub(r"(?:^|\n)\s*(?:[•\u2022\u25cf\u25aa\u25b8\u2023\-\+]|(?<!\*)\*(?!\*))\s+", "\n• ", s)
    s = re.sub(r"(?<=[.:\s])\s*(\d+[\.\)])\s+", "\n• ", s)

    # 5. Convert markdown headings `### Section` -> `\n\n**Section**\n\n`
    s = re.sub(r'^\s*#{1,6}\s*([^\n#]+?)\s*#*\s*$', r'\n\n**\1**\n\n', s, flags=re.MULTILINE)

    # 6. Ensure clean spacing around standalone **Heading** lines
    s = re.sub(r'^\s*\*\*([A-Za-z0-9\s&/,:\-]+)\*\*\s*$', r'\n\n**\1**\n\n', s, flags=re.MULTILINE)

    # 7. Strip leftover '#' symbols anywhere in text
    s = re.sub(r'#+', '', s)

    # 8. Clean up bullet list formatting: each bullet on its own line
    s = re.sub(r'([^\n])\s*•\s+', r'\1\n• ', s)
    s = re.sub(r'^\s*•\s*$', '', s, flags=re.MULTILINE)

    # 9. Strip trailing raw metadata blocks
    meta_pattern = re.compile(
        r'(?:^|\n+)\s*\*\*(?:Experience|Timing|Working Shift|Shift|Job Type|Category|Salary|Skills|Keywords|Code)\s*:\s*\*\*.*$',
        re.DOTALL | re.IGNORECASE
    )
    s = meta_pattern.sub('', s)

    # 10. Normalize multiple blank lines to at most 2 newlines
    s = re.sub(r'\n{3,}', '\n\n', s)
    return s.strip()


def clean_markdown_description(text: str, title: str = "") -> str:
    """
    Sanitizes raw scraped text into clean, structured text with section headers and bullet points.
    Delegates to beautify_job_markdown for comprehensive normalization.
    """
    return beautify_job_markdown(text, title=title)


def extract_clean_description(soup: BeautifulSoup, title: str = "") -> str:
    """
    Strictly scopes and extracts clean job description Markdown:
    - Isolates the core job description container
    - Decomposes navigation, headers, footers, forms, social share links, and scripts
    - Strips dead hyperlinks and removes Cloudflare email obfuscation spans
    - Applies clean_markdown_description normalization
    """
    if not soup:
        return ""

    # 1. Target the job details container
    container = soup.find(
        lambda tag: tag.name in ["div", "section", "article"]
        and ("Job Description" in tag.text or "job-detail" in str(tag.get("class", [])))
    )
    if not container:
        container = soup.select_one(".job-detail, .job-description, .job-details, .vacancydetail, main, article")

    if not container:
        container = soup.body if soup.body else soup

    # Create an isolated clone to avoid mutating the main soup
    scoped = BeautifulSoup(str(container), "html.parser")

    # 2. Decompose all junk and non-content elements
    unwanted_selectors = [
        "nav", "header", "footer", "form", ".share", ".social-share", ".social-links",
        "a[href*='tel:']", "a[href*='mailto:']", "[href*='/cdn-cgi/']",
        ".breadcrumb", ".breadcrumbs", "[class*='nav']", "button", "input", "select",
        "script", "style", "iframe", ".cookie-banner", ".cookie-notice"
    ]
    for sel in unwanted_selectors:
        for node in scoped.select(sel):
            node.decompose()

    # 3. Convert only the clean inner content to Markdown
    try:
        import markdownify
        clean_md = markdownify.markdownify(
            str(scoped),
            heading_style="ATX",
            strip=["a", "img"]  # Strip dead navigation hyperlinks from the description body
        ).strip()
    except Exception:
        clean_md = _html2text_handler.handle(str(scoped)).strip()

    # 4. Remove leftover raw email protection artifacts
    clean_md = re.sub(r"\[.*?email protected.*?\]\(.*?\)", "", clean_md)
    clean_md = re.sub(r"/cdn-cgi/l/email-protection[^\s\)]*", "", clean_md)
    clean_md = clean_markdown_description(clean_md, title=title)
    return clean_md


def clean_html_to_markdown(raw_html: Optional[str], title: str = "") -> str:
    """
    Converts HTML to clean, standardized Markdown while isolating the main job description content
    and stripping headers, navigation bars, footers, cookie notices, and sidebar clutter.
    """
    if not raw_html or not raw_html.strip():
        return ""
    soup = BeautifulSoup(raw_html, "html.parser")
    return extract_clean_description(soup, title=title)


def parse_workplace_and_location(body_text: str) -> Tuple[str, str]:
    """
    Accurately extracts arrangement (ONSITE, HYBRID, REMOTE) and standardized location.
    Defaults to ONSITE for specific office physical listings.
    """
    if not body_text:
        return "ONSITE", "India"

    # Detect arrangement
    arrangement = "ONSITE"  # Safe default for specific office addresses
    lower_text = body_text.lower()
    
    if "hybrid" in lower_text:
        arrangement = "HYBRID"
    elif "remote" in lower_text and "on-site" not in lower_text and "onsite" not in lower_text:
        arrangement = "REMOTE"
    elif "on-site" in lower_text or "onsite" in lower_text or "day shift (onsite)" in lower_text:
        arrangement = "ONSITE"

    # Extract location (e.g. from "Location : Mumbai (On-site) (India)" or "Location: Bengaluru, Karnataka, India")
    loc_match = re.search(r"(?:Location|📍|City)\s*:\s*([^\n\r\|<]+)", body_text, re.IGNORECASE)
    if not loc_match:
        loc_match = re.search(r"(?:Location|📍)\s*([^\n\r\|<]+)", body_text, re.IGNORECASE)
    
    raw_location = loc_match.group(1).strip() if loc_match else "India"
    
    # Sanitize "Mumbai (On-site) (India)" -> "Mumbai, India"
    clean_loc = re.sub(r"\((?:On-site|Onsite|Hybrid|Remote)\)", "", raw_location, flags=re.IGNORECASE)
    clean_loc = clean_loc.replace("(", ", ").replace(")", "").strip(" ,")
    clean_loc = re.sub(r"\s+", " ", clean_loc)

    return arrangement, clean_loc


def normalize_remote_type(text: Optional[str]) -> str:
    """Classifies workplace arrangement into REMOTE, HYBRID, ONSITE, or UNKNOWN."""
    if not text:
        return "UNKNOWN"
    
    lower = text.lower()
    if any(k in lower for k in ["remote", "work from home", "wfh", "anywhere", "telecommute", "distributed"]):
        if "hybrid" in lower:
            return "HYBRID"
        return "REMOTE"
    elif "hybrid" in lower or "flexible" in lower:
        return "HYBRID"
    elif any(k in lower for k in ["onsite", "on-site", "in-office", "in office", "in-person"]):
        return "ONSITE"
    return "UNKNOWN"


def normalize_employment_type(text: Optional[str]) -> str:
    """Normalizes job commitment type."""
    if not text:
        return "FULL_TIME"
    
    lower = text.lower()
    if "full" in lower or "ft" in lower:
        return "FULL_TIME"
    elif "part" in lower or "pt" in lower:
        return "PART_TIME"
    elif "contract" in lower or "freelance" in lower or "contractor" in lower:
        return "CONTRACT"
    elif "intern" in lower or "apprenticeship" in lower:
        return "INTERNSHIP"
    elif "temp" in lower:
        return "TEMPORARY"
    return "FULL_TIME"


def normalize_experience_level(title: str, text: Optional[str] = None) -> str:
    """Infers experience level from title and description."""
    combined = f"{title} {text or ''}".lower()
    
    if any(k in combined for k in ["vp", "vice president", "director", "c-level", "chief", "head of"]):
        return "EXECUTIVE"
    elif any(k in combined for k in ["lead", "principal", "staff", "architect", "manager"]):
        return "LEAD"
    elif any(k in combined for k in ["sr", "senior", "sr.", "expert", "advanced", "level 3", "level iii"]):
        return "SENIOR"
    elif any(k in combined for k in ["junior", "jr", "jr.", "entry", "associate", "intern", "graduate", "level 1", "level i", "less than"]):
        return "ENTRY"
    elif any(k in combined for k in ["mid", "intermediate", "level 2", "level ii"]):
        return "MID"
    
    return "MID"


# Common Country / State / Province normalization dictionaries
US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri",
    "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio",
    "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
    "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}

CA_PROVINCES = {
    "ON": "Ontario", "BC": "British Columbia", "AB": "Alberta", "QC": "Quebec",
    "MB": "Manitoba", "SK": "Saskatchewan", "NS": "Nova Scotia", "NB": "New Brunswick",
    "NL": "Newfoundland and Labrador", "PE": "Prince Edward Island", "NT": "Northwest Territories",
    "YT": "Yukon", "NU": "Nunavut"
}

IN_STATES = {
    "MH": "Maharashtra", "KA": "Karnataka", "DL": "Delhi", "TN": "Tamil Nadu",
    "TS": "Telangana", "TG": "Telangana", "UP": "Uttar Pradesh", "GJ": "Gujarat",
    "HR": "Haryana", "WB": "West Bengal", "KL": "Kerala", "AP": "Andhra Pradesh"
}


def normalize_location(raw_location: Optional[str]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Parses a raw location string and extracts (country, state, city).
    Examples:
      'San Francisco, CA, USA' -> ('United States', 'California', 'San Francisco')
      'Windsor, ON' -> ('Canada', 'Ontario', 'Windsor')
      'Toronto, ON, Canada' -> ('Canada', 'Ontario', 'Toronto')
      'London, UK' -> ('United Kingdom', None, 'London')
      'Pune, Maharashtra, India' -> ('India', 'Maharashtra', 'Pune')
    """
    if not raw_location or not raw_location.strip():
        return (None, None, None)
    
    loc = raw_location.strip()
    # Remove metadata prefix if present (e.g., 'Location: Windsor, ON' -> 'Windsor, ON')
    loc = re.sub(r'^location\s*[:\-]?\s*', '', loc, flags=re.I)
    # Remove remote tags from location string
    loc_clean = re.sub(r'\(?(remote|hybrid|on-site|onsite)\)?', '', loc, flags=re.I).strip(' ,-|')
    
    parts = [p.strip() for p in re.split(r'[,|/]', loc_clean) if p.strip()]
    if not parts:
        return (None, None, None)
    
    city = None
    state = None
    country = None

    if len(parts) == 1:
        val = parts[0]
        val_upper = val.upper()
        if val_upper in US_STATES:
            state = US_STATES[val_upper]
            country = "United States"
        elif val_upper in CA_PROVINCES:
            state = CA_PROVINCES[val_upper]
            country = "Canada"
        elif val.lower() in ["canada", "ca"]:
            country = "Canada"
        elif val.lower() in ["uk", "united kingdom", "great britain", "england"]:
            country = "United Kingdom"
        elif val.lower() in ["india", "in"]:
            country = "India"
        elif val.lower() in ["us", "usa", "united states"]:
            country = "United States"
        elif val.lower() == "london":
            city = "London"
            country = "United Kingdom"
        else:
            city = val
    elif len(parts) == 2:
        city = parts[0]
        second = parts[1].strip()
        second_upper = second.upper()
        
        if second_upper in US_STATES:
            state = US_STATES[second_upper]
            country = "United States"
        elif any(second.lower() == s.lower() for s in US_STATES.values()):
            state = second
            country = "United States"
        elif second_upper in CA_PROVINCES:
            state = CA_PROVINCES[second_upper]
            country = "Canada"
        elif any(second.lower() == s.lower() for s in CA_PROVINCES.values()):
            state = second
            country = "Canada"
        elif second.lower() in ["uk", "united kingdom", "england"]:
            country = "United Kingdom"
        elif second.lower() in ["canada", "ca"]:
            country = "Canada"
        elif second.lower() in ["india", "in"]:
            country = "India"
        else:
            country = second
    elif len(parts) >= 3:
        city = parts[0]
        second = parts[1].strip()
        second_upper = second.upper()
        
        if second_upper in US_STATES:
            state = US_STATES[second_upper]
        elif second_upper in CA_PROVINCES:
            state = CA_PROVINCES[second_upper]
        elif second_upper in IN_STATES:
            state = IN_STATES[second_upper]
        else:
            state = second
            
        third = parts[2].strip()
        if third.upper() in ["US", "USA", "UNITED STATES"]:
            country = "United States"
        elif third.upper() in ["CA", "CAN", "CANADA"]:
            country = "Canada"
        elif third.upper() in ["UK", "UNITED KINGDOM"]:
            country = "United Kingdom"
        elif third.upper() in ["IN", "IND", "INDIA"]:
            country = "India"
        else:
            country = third

    return (country, state, city)


def normalize_salary(salary_text: Optional[str]) -> Tuple[Optional[float], Optional[float], str, Optional[str]]:
    """
    Extracts min_salary, max_salary, currency, and raw string from salary mentions.
    Handles global currencies and formats:
      - '$120,000 - $160,000 / year' -> (120000.0, 160000.0, 'USD', '$120,000 - $160,000 / year')
      - '60K CAD/yr - 70K CAD/yr' -> (60000.0, 70000.0, 'CAD', '60K CAD/yr - 70K CAD/yr')
      - '₹8,00,000 - ₹12,00,000' -> (800000.0, 1200000.0, 'INR', ...)
      - '£50k - £70k' -> (50000.0, 70000.0, 'GBP', ...)
      - '€45,000' -> (45000.0, 45000.0, 'EUR', ...)
    """
    if not salary_text or not salary_text.strip():
        return (None, None, "USD", None)
    
    raw = salary_text.strip()
    # Strip prefix like "Salary" or "Compensation:"
    raw_cleaned = re.sub(r'^(salary|compensation|pay|rate)\s*[:\-]?\s*', '', raw, flags=re.I)
    
    currency = "USD"
    if any(k in raw.upper() for k in ["CAD", "C$", "CAD$"]):
        currency = "CAD"
    elif any(k in raw.upper() for k in ["AUD", "A$", "AUD$"]):
        currency = "AUD"
    elif any(k in raw.upper() for k in ["INR", "₹", "RS", "RS.", "RUPEES"]):
        currency = "INR"
    elif any(k in raw.upper() for k in ["GBP", "£"]):
        currency = "GBP"
    elif any(k in raw.upper() for k in ["EUR", "€"]):
        currency = "EUR"
    elif "$" in raw:
        currency = "USD"

    # Detect if hourly/monthly/annual
    is_hourly = bool(re.search(r'\b(hr|hour|hourly|/hr)\b', raw, flags=re.I))
    is_monthly = bool(re.search(r'\b(mo|month|monthly|/mo)\b', raw, flags=re.I))
    
    # Expand 'k' / 'K' notation: e.g. 60K -> 60000
    normalized_text = re.sub(r'(\d+(?:\.\d+)?)\s*[kK]\b', lambda m: str(int(float(m.group(1)) * 1000)), raw_cleaned)
    # Expand 'L' / 'LPA' (Lakhs) for Indian INR salaries: e.g. 8 LPA -> 800000
    normalized_text = re.sub(r'(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lpa|lac|lacs)\b', lambda m: str(int(float(m.group(1)) * 100000)), normalized_text, flags=re.I)
    
    matches = re.findall(r'[\$€£₹]?\s*(\d+(?:,\d{2,3})*(?:\.\d+)?|\d+)', normalized_text)
    
    numbers = []
    for m in matches:
        num_str = m.replace(',', '').strip()
        try:
            num = float(num_str)
            if num > 0:
                if is_hourly and num < 500:
                    num = num * 2080  # Annualize hourly rate assuming 2080 hrs
                elif is_monthly and num < 40000:
                    num = num * 12    # Annualize monthly rate
                numbers.append(num)
        except ValueError:
            continue
    
    if not numbers:
        return (None, None, currency, raw_cleaned)
    
    if len(numbers) == 1:
        return (numbers[0], numbers[0], currency, raw_cleaned)
    
    # Range detected
    min_sal = min(numbers[0], numbers[1])
    max_sal = max(numbers[0], numbers[1])
    return (min_sal, max_sal, currency, raw_cleaned)
