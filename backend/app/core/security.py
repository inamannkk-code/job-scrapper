import ipaddress
import socket
from datetime import datetime, timedelta, timezone
from typing import Any, Optional, Union
from urllib.parse import urlparse
from jose import jwt
from passlib.context import CryptContext
from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(subject: Union[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode = {"exp": expire, "sub": str(subject)}
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def is_private_ip(ip_str: str) -> bool:
    """Checks if an IP address string belongs to private, loopback, link-local, or reserved ranges."""
    try:
        ip = ipaddress.ip_address(ip_str)
        return (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        )
    except ValueError:
        return True


def validate_safe_url(url: str) -> str:
    """
    Validates a target URL against Server-Side Request Forgery (SSRF).
    Ensures http/https scheme, safe port, and resolves hostname to verify it is not targeting
    internal/private network resources (e.g., localhost, 127.0.0.1, 10.0.0.0/8, 169.254.169.254).
    """
    if not url or not isinstance(url, str):
        raise ValueError("URL must be a non-empty string.")

    cleaned_url = url.strip()
    parsed = urlparse(cleaned_url)

    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError(f"Invalid URL scheme '{parsed.scheme}'. Only HTTP and HTTPS are permitted.")

    hostname = parsed.hostname
    if not hostname:
        raise ValueError("URL is missing a valid hostname.")

    hostname_lower = hostname.lower()
    if hostname_lower in ("localhost", "127.0.0.1", "::1") or hostname_lower.endswith((".local", ".internal", ".localhost")):
        raise ValueError(f"Access to local hostname '{hostname}' is forbidden.")

    # Validate port if explicitly specified
    if parsed.port and parsed.port not in (80, 443, 8080, 8443):
        raise ValueError(f"Port {parsed.port} is not permitted for web scraping.")

    # Resolve hostname to IPv4/IPv6 and verify not private
    try:
        addr_info = socket.getaddrinfo(hostname, None)
        for entry in addr_info:
            ip = entry[4][0]
            if is_private_ip(ip):
                raise ValueError(f"Resolved IP '{ip}' for host '{hostname}' is in a restricted or private network range.")
    except socket.gaierror:
        # DNS resolution failure
        pass

    return cleaned_url
