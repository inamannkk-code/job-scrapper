import pytest
from app.core.security import validate_safe_url


def test_validate_safe_url_valid_public():
    assert validate_safe_url("https://www.google.com") == "https://www.google.com"
    assert validate_safe_url("https://boards.greenhouse.io/stripe") == "https://boards.greenhouse.io/stripe"
    assert validate_safe_url("http://example.com/jobs") == "http://example.com/jobs"


def test_validate_safe_url_blocks_localhost_and_loopback():
    with pytest.raises(ValueError, match="forbidden|restricted|private|permitted"):
        validate_safe_url("http://localhost:8000/api")

    with pytest.raises(ValueError, match="forbidden|restricted|private|permitted"):
        validate_safe_url("http://127.0.0.1:8000")

    with pytest.raises(ValueError, match="forbidden|restricted|private|permitted"):
        validate_safe_url("http://127.0.0.5/jobs")


def test_validate_safe_url_blocks_private_networks():
    with pytest.raises(ValueError, match="restricted|private|permitted"):
        validate_safe_url("http://10.0.0.1/admin")

    with pytest.raises(ValueError, match="restricted|private|permitted"):
        validate_safe_url("http://192.168.1.1/secret")

    with pytest.raises(ValueError, match="restricted|private|permitted"):
        validate_safe_url("http://172.16.0.1/status")


def test_validate_safe_url_blocks_cloud_metadata():
    with pytest.raises(ValueError, match="restricted|private|permitted"):
        validate_safe_url("http://169.254.169.254/latest/meta-data/")


def test_validate_safe_url_blocks_invalid_schemes():
    with pytest.raises(ValueError, match="scheme"):
        validate_safe_url("ftp://ftp.example.com")

    with pytest.raises(ValueError, match="scheme"):
        validate_safe_url("file:///etc/passwd")

    with pytest.raises(ValueError, match="scheme"):
        validate_safe_url("javascript:alert(1)")
