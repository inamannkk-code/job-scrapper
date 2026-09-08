import pytest
from app.models.source import ATSType, ScraperType
from app.scrapers.detector import SourceDetector


def test_target_sources_strategy_routing():
    # 1. UltiPro ATS
    assert SourceDetector.detect_ats_from_url(
        "https://recruiting.ultipro.com/PKF1000PKFOD/JobBoard/10d2af85-af4a-4113-a44f-d3b75c23eccb/"
    ) == ATSType.ULTIPRO

    # 2. Paycom ATS
    assert SourceDetector.detect_ats_from_url(
        "https://www.paycomonline.net/v4/ats/web.php/portal/E9A2AA28834E20BD25923E295653B2F6/career-page"
    ) == ATSType.PAYCOM

    # 3. Darwinbox ATS
    assert SourceDetector.detect_ats_from_url(
        "https://qxhrms.darwinbox.com/ms/candidatev2/main/careers/allJobs"
    ) == ATSType.DARWINBOX

    # 4. Greenhouse ATS
    assert SourceDetector.detect_ats_from_url("https://boards.greenhouse.io/stripe") == ATSType.GREENHOUSE

    # 5. Lever ATS
    assert SourceDetector.detect_ats_from_url("https://jobs.lever.co/spotify") == ATSType.LEVER

    # 6. Ashby ATS
    assert SourceDetector.detect_ats_from_url("https://jobs.ashbyhq.com/openai") == ATSType.ASHBY

    # 7. Workday ATS
    assert SourceDetector.detect_ats_from_url("https://myworkdayjobs.com/company") == ATSType.WORKDAY

    # 8. SmartRecruiters ATS
    assert SourceDetector.detect_ats_from_url("https://jobs.smartrecruiters.com/AcmeCorp") == ATSType.SMARTRECRUITERS

    # 9. Workable ATS
    assert SourceDetector.detect_ats_from_url("https://apply.workable.com/spotify/") == ATSType.WORKABLE

    # 10. BambooHR ATS
    assert SourceDetector.detect_ats_from_url("https://acme.bamboohr.com/careers/list") == ATSType.BAMBOOHR

    # 11. EazeRecruit ATS
    assert SourceDetector.detect_ats_from_url("https://ats.eazerecruit.com/") == ATSType.EAZERECRUIT

    # 12. Generic Job Boards / Aggregators / Single Page
    generic_urls = [
        "https://www.accountingjobs.ca/jobs",
        "https://www.financejobs.net",
        "https://www.jobleads.com/home",
        "https://in.jooble.org/jobs-us%20tax%20/Bangalore",
        "https://www.randstad.in/jobs/s-finance/",
        "https://www.silverrframe.in/private-jobs/wipro-analyst-2026-investment-banking-bengaluru-msrlcc3t",
        "https://www.skipthedrive.com",
        "https://www.ycombinator.com/jobs",
        "https://accountingcareers.ca/jobs",
        "https://jobs.consultants500.com",
        "https://www.kassen.ca/job-results",
    ]

    for g_url in generic_urls:
        detected_ats = SourceDetector.detect_ats_from_url(g_url)
        assert detected_ats in (ATSType.UNKNOWN, ATSType.GENERIC)
        scraper = SourceDetector.get_scraper_for_type(detected_ats)
        assert scraper is not None
