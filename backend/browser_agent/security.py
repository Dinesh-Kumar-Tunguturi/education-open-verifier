"""Browser-level security policy — enforced in executor, not prompts."""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass, field
from urllib.parse import urlparse

from django.conf import settings


class BrowserSecurityError(Exception):
    pass


@dataclass
class BrowserSecurityPolicy:
    allowlist: list[str] = field(default_factory=list)
    max_navigation_depth: int = 20
    max_execution_seconds: int = 180
    max_concurrency: int = 2
    allow_downloads: bool = False
    download_mime_allowlist: list[str] = field(default_factory=list)
    headless_only: bool = True
    # Fixture mode: allow ONLY 127.0.0.1 loopback for local HTML fixtures.
    # Does not open private LAN ranges or cloud metadata endpoints.
    fixture_mode: bool = False
    fixture_hosts: list[str] = field(default_factory=lambda: ["127.0.0.1"])

    @classmethod
    def from_settings(cls) -> BrowserSecurityPolicy:
        return cls(
            allowlist=list(settings.BROWSER_DOMAIN_ALLOWLIST),
            max_navigation_depth=settings.BROWSER_MAX_NAVIGATION_DEPTH,
            max_execution_seconds=settings.BROWSER_MAX_EXECUTION_SECONDS,
            max_concurrency=settings.BROWSER_MAX_CONCURRENCY,
            allow_downloads=False,
            headless_only=True,
            fixture_mode=bool(getattr(settings, "BROWSER_FIXTURE_MODE", False)),
            fixture_hosts=["127.0.0.1"],
        )


def _hostname(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise BrowserSecurityError(f"Unsupported URL scheme: {parsed.scheme}")
    host = parsed.hostname
    if not host:
        raise BrowserSecurityError("URL missing hostname")
    return host.lower()


def is_loopback_host(host: str) -> bool:
    if host in {"127.0.0.1", "::1"}:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def is_private_host(host: str) -> bool:
    """True for localhost names, private, link-local, reserved — blocked in production."""
    if host in {"localhost", "0.0.0.0"}:
        return True
    if host.endswith(".local") or host.endswith(".internal"):
        return True
    if is_loopback_host(host):
        return True
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return True
    for info in infos:
        ip_str = info[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            return True
    return False


def validate_navigation_url(url: str, policy: BrowserSecurityPolicy | None = None) -> str:
    policy = policy or BrowserSecurityPolicy.from_settings()
    host = _hostname(url)

    # Fixture mode: allow explicit loopback IPs only (not hostname "localhost", not RFC1918 LAN).
    if policy.fixture_mode and host in {h.lower() for h in policy.fixture_hosts}:
        if not is_loopback_host(host):
            raise BrowserSecurityError("Fixture mode only permits loopback fixture hosts")
        return url

    if is_private_host(host):
        raise BrowserSecurityError("Navigation to localhost/private networks is blocked")
    allowed = {h.lower().lstrip(".") for h in policy.allowlist}
    if not any(host == a or host.endswith("." + a) for a in allowed):
        raise BrowserSecurityError(f"Host not in allowlist: {host}")
    return url


def validate_redirect(from_url: str, to_url: str, policy: BrowserSecurityPolicy | None = None) -> str:
    return validate_navigation_url(to_url, policy)


def assert_live_portal_allowed() -> None:
    if not settings.ALLOW_LIVE_PORTAL:
        raise BrowserSecurityError("Live portal access disabled (ALLOW_LIVE_PORTAL=false)")
    if not settings.PORTAL_TERMS_CONFIRMED:
        raise BrowserSecurityError(
            "Portal terms/permission not confirmed (PORTAL_TERMS_CONFIRMED=false). "
            "robots.txt is not authorization."
        )
    if not settings.BROWSER_HEADLESS:
        raise BrowserSecurityError("Headed browser mode is forbidden")


def assert_chromium_session_allowed(*, fixture_mode: bool, live_mode: bool) -> None:
    """Gate real Chromium launch: fixture XOR live; never headed."""
    if not settings.BROWSER_HEADLESS:
        raise BrowserSecurityError("Headed browser mode is forbidden")
    if fixture_mode and live_mode:
        raise BrowserSecurityError("Fixture mode and live mode are mutually exclusive")
    if live_mode:
        assert_live_portal_allowed()
        return
    if fixture_mode:
        if not getattr(settings, "BROWSER_FIXTURE_MODE", False):
            raise BrowserSecurityError("BROWSER_FIXTURE_MODE is not enabled")
        return
    raise BrowserSecurityError("Neither fixture nor live browser mode is enabled")
