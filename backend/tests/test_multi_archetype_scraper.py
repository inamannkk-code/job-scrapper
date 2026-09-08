import json
import pytest
from app.models.source import ATSType
from app.scrapers.detector import ScraperStrategy, SourceDetector, detect_strategy
from app.scrapers.ats.eazerecruit import EazeRecruitScraper
from app.scrapers.spa.nextjs import NextJsScraper
from app.scrapers.spa.hash_spa import HashSpaScraper
from app.scrapers.aggregators.aggregator import AggregatorScraper, sanitize_job_url
from app.scrapers.generic.heuristic import GenericHeuristicScraper
from bs4 import BeautifulSoup


def test_detect_strategy_all_archetypes():
    # 1. Enterprise ATS
    assert detect_strategy("https://recruiting.ultipro.com/PKF1000PKFOD/JobBoard/10d2af85") == ScraperStrategy.ULTIPRO
    assert detect_strategy("https://qxhrms.darwinbox.com/ms/candidatev2/main/careers/allJobs") == ScraperStrategy.DARWINBOX
    assert detect_strategy("https://www.paycomonline.net/v4/ats/web.php/portal/E9A2AA28834E20BD25923E295653B2F6/career-page") == ScraperStrategy.PAYCOM
    assert detect_strategy("https://ats.eazerecruit.com/portal/jobs") == ScraperStrategy.EAZERECRUIT

    # 2. Next.js & Hash SPAs
    assert detect_strategy("https://www.ycombinator.com/jobs") == ScraperStrategy.NEXTJS
    assert detect_strategy("https://example.com/jobs", html_content='<script id="__NEXT_DATA__">{"props":{}}</script>') == ScraperStrategy.NEXTJS
    assert detect_strategy("https://kassen.ca/job-results#") == ScraperStrategy.HASH_SPA

    # 3. Aggregators
    assert detect_strategy("https://in.jooble.org/jobs-react-developer") == ScraperStrategy.AGGREGATOR
    assert detect_strategy("https://www.randstad.in/jobs/software-engineer") == ScraperStrategy.AGGREGATOR
    assert detect_strategy("https://www.jobleads.com/jobs/executive") == ScraperStrategy.AGGREGATOR

    # 4. Single Job Notice
    assert detect_strategy("https://silverrframe.in/private-jobs/tcs-recruitment-2026-freshers-apply-now/") == ScraperStrategy.SINGLE_PAGE
    assert detect_strategy("https://careers.example.com/job-details/sr-backend-engineer") == ScraperStrategy.SINGLE_PAGE

    # 5. Generic CMS
    assert detect_strategy("https://skipthedrive.com/job-category/remote-jobs/") == ScraperStrategy.GENERIC


def test_sanitize_job_url():
    dirty_url = "https://in.jooble.org/desc/12345?utm_source=google&gclid=Cj0KCQiA&gad_source=1&utm_medium=cpc&real_param=active"
    clean_url = sanitize_job_url(dirty_url)
    assert "utm_source" not in clean_url
    assert "gclid" not in clean_url
    assert "gad_source" not in clean_url
    assert "real_param=active" in clean_url


def test_nextjs_scraper_data_extraction():
    next_data = {
        "props": {
            "pageProps": {
                "companies": [
                    {
                        "name": "Acme Robotics",
                        "jobs": [
                            {
                                "id": "job-101",
                                "title": "Senior AI Systems Engineer",
                                "location": "San Francisco, CA",
                                "remote": True,
                                "min_salary": 180000,
                                "max_salary": 240000,
                                "currency": "USD",
                                "equity": "0.25% - 0.5%",
                                "apply_url": "https://acme.com/apply/101",
                                "description": "Build high-throughput robotics AI systems."
                            }
                        ]
                    }
                ]
            }
        }
    }
    
    html = f'<html><head><script id="__NEXT_DATA__" type="application/json">{json.dumps(next_data)}</script></head><body></body></html>'
    scraper = NextJsScraper()
    soup = BeautifulSoup(html, "html.parser")
    tag = soup.find("script", id="__NEXT_DATA__")
    parsed_json = json.loads(tag.string)
    jobs = scraper._extract_jobs_from_next_props(parsed_json["props"]["pageProps"], "https://ycombinator.com", "Y Combinator", "https://ycombinator.com/jobs")

    assert len(jobs) == 1
    job = jobs[0]
    assert job.title == "Senior AI Systems Engineer"
    assert job.company == "Acme Robotics"
    assert "Remote" in job.location
    assert job.salary_min == 180000.0
    assert job.salary_max == 240000.0
    assert job.apply_url == "https://acme.com/apply/101"
    assert job.confidence_score >= 0.95


def test_eazerecruit_json_parsing():
    scraper = EazeRecruitScraper()
    sample_item = {
        "id": "eaze-789",
        "title": "Full Stack Lead Developer",
        "company": "Eaze Technologies",
        "location": "Bengaluru, Karnataka",
        "salary": "₹24,00,000 - ₹32,00,000",
        "employment_type": "Full-Time",
        "description": "<p>Lead our engineering team with React and Python.</p>",
        "apply_url": "https://ats.eazerecruit.com/portal/jobs/789/apply"
    }

    job = scraper._parse_json_job(sample_item, "https://ats.eazerecruit.com", "EazeRecruit")
    assert job is not None
    assert job.title == "Full Stack Lead Developer"
    assert job.company == "Eaze Technologies"
    assert job.salary_min == 2400000.0
    assert job.salary_max == 3200000.0
    assert job.salary_currency == "INR"
    assert job.external_job_id == "eaze-789"


def test_hash_spa_dom_extraction():
    scraper = HashSpaScraper()
    html = """
    <div class="job-results-container">
        <div class="job-result-item">
            <h3 class="job-title">Senior Portfolio Manager</h3>
            <span class="company">Kassen Capital</span>
            <span class="location">Toronto, ON</span>
            <span class="salary">$140,000 - $175,000</span>
            <a href="/jobs/kassen-spm-2026">View Position</a>
        </div>
    </div>
    """
    soup = BeautifulSoup(html, "html.parser")
    jobs = scraper._extract_jobs_from_dom(soup, "https://kassen.ca/job-results#", "https://kassen.ca", "Kassen")
    assert len(jobs) == 1
    assert jobs[0].title == "Senior Portfolio Manager"
    assert jobs[0].company == "Kassen Capital"
    assert "Toronto" in jobs[0].location
    assert jobs[0].salary_min == 140000.0


def test_aggregator_card_extraction():
    scraper = AggregatorScraper()
    html = """
    <div class="search-results">
        <article data-test-name="jobCard">
            <h3 data-test-name="jobTitle"><a href="/desc/987?utm_source=test&gclid=123">Cloud Solutions Architect</a></h3>
            <span data-test-name="company">Randstad Technologies</span>
            <span data-test-name="location">Hyderabad, Telangana</span>
            <span data-test-name="salary">₹18,00,000 - ₹25,00,000</span>
            <p class="description">Leading cloud modernization projects.</p>
        </article>
    </div>
    """
    soup = BeautifulSoup(html, "html.parser")
    jobs = scraper._extract_aggregator_cards(soup, "https://in.jooble.org/jobs", "https://in.jooble.org", "Jooble")
    assert len(jobs) == 1
    assert jobs[0].title == "Cloud Solutions Architect"
    assert jobs[0].company == "Randstad Technologies"
    assert "utm_source" not in jobs[0].apply_url
    assert "gclid" not in jobs[0].apply_url
    assert jobs[0].salary_min == 1800000.0


def test_single_page_direct_extraction():
    scraper = GenericHeuristicScraper()
    html = """
    <html>
        <head><title>TCS Recruitment 2026 for Software Engineer</title></head>
        <body>
            <h1 class="entry-title">TCS Recruitment 2026 Freshers Apply Now</h1>
            <div class="company-name">Tata Consultancy Services</div>
            <div>Location: Mumbai, Maharashtra</div>
            <div>Salary: ₹4,50,000 - ₹7,00,000</div>
            <div class="job-description">
                <p>Tata Consultancy Services is hiring fresh engineering graduates for 2026 batch.</p>
            </div>
            <a href="https://ibegin.tcs.com/apply">Apply Now</a>
        </body>
    </html>
    """
    soup = BeautifulSoup(html, "html.parser")
    job = scraper._extract_single_job_from_page(soup, "https://silverrframe.in/private-jobs/tcs-recruitment-2026-freshers-apply-now/", "Silverrframe")
    assert job is not None
    assert "TCS Recruitment" in job.title
    assert "Tata Consultancy Services" in job.company
    assert job.salary_min == 450000.0
    assert job.salary_max == 700000.0
    assert job.apply_url == "https://ibegin.tcs.com/apply"
