import pytest
from app.models.source import ATSType
from app.scrapers.detector import SourceDetector


def test_source_detector_extended_ats_urls():
    assert SourceDetector.detect_ats_from_url("https://recruiting.ultipro.com/PKF1000PKFOD/JobBoard/10d2af85-af4a-4113-a44f-d3b75c23eccb/") == ATSType.ULTIPRO
    assert SourceDetector.detect_ats_from_url("https://www.paycomonline.net/v4/ats/web.php/portal/E9A2AA28834E20BD25923E295653B2F6/career-page") == ATSType.PAYCOM
    assert SourceDetector.detect_ats_from_url("https://qxhrms.darwinbox.com/ms/candidatev2/main/careers/allJobs") == ATSType.DARWINBOX
    assert SourceDetector.detect_ats_from_url("https://jobs.smartrecruiters.com/AcmeCorp") == ATSType.SMARTRECRUITERS
    assert SourceDetector.detect_ats_from_url("https://apply.workable.com/spotify/") == ATSType.WORKABLE
    assert SourceDetector.detect_ats_from_url("https://acme.bamboohr.com/careers/list") == ATSType.BAMBOOHR
    assert SourceDetector.detect_ats_from_url("https://boards.greenhouse.io/stripe") == ATSType.GREENHOUSE
    assert SourceDetector.detect_ats_from_url("https://jobs.lever.co/spotify") == ATSType.LEVER
    assert SourceDetector.detect_ats_from_url("https://jobs.ashbyhq.com/openai") == ATSType.ASHBY
    assert SourceDetector.detect_ats_from_url("https://myworkdayjobs.com/wipro") == ATSType.WORKDAY


def test_source_detector_get_scraper_instances():
    for ats in [
        ATSType.ULTIPRO,
        ATSType.PAYCOM,
        ATSType.DARWINBOX,
        ATSType.SMARTRECRUITERS,
        ATSType.WORKABLE,
        ATSType.BAMBOOHR,
        ATSType.GREENHOUSE,
        ATSType.LEVER,
        ATSType.ASHBY,
        ATSType.WORKDAY,
        ATSType.GENERIC,
    ]:
        scraper = SourceDetector.get_scraper_for_type(ats)
        assert scraper is not None
