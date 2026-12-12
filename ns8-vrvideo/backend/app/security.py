from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable
from urllib.parse import urlparse


class UnsafeUrlError(ValueError):
    """Raised when an external URL fails scheme, hostname, or SSRF validation."""


DnsResolver = Callable[[str], list[str]]


def default_dns_resolver(hostname: str) -> list[str]:
    infos = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    ips: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if sockaddr and sockaddr[0] not in ips:
            ips.append(sockaddr[0])
    return ips


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _domain_matches(hostname: str, pattern: str) -> bool:
    host = hostname.lower().rstrip(".")
    pat = pattern.lower().strip().lstrip(".")
    if not pat:
        return False
    return host == pat or host.endswith(f".{pat}")


def validate_external_url(
    raw_url: str,
    *,
    allowed_domains: list[str] | None = None,
    blocked_domains: list[str] | None = None,
    dns_resolver: DnsResolver | None = None,
    resolve_dns: bool = True,
) -> str:
    """Validate that an external media URL is safe to fetch (anti-SSRF)."""
    url = (raw_url or "").strip()
    if not url or len(url) > 2048:
        raise UnsafeUrlError("URL must be non-empty and at most 2048 characters.")

    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https"):
        raise UnsafeUrlError("Only http and https URLs are permitted.")
    if not parsed.hostname:
        raise UnsafeUrlError("URL must include a valid hostname.")
    if parsed.username or parsed.password:
        raise UnsafeUrlError("Embedded credentials in URLs are not permitted.")

    hostname = parsed.hostname.lower().rstrip(".")
    if hostname in ("localhost", "localhost.localdomain") or hostname.endswith(".local") or hostname.endswith(".internal"):
        raise UnsafeUrlError(f"Blocked internal hostname: {hostname}")

    if blocked_domains and any(_domain_matches(hostname, d) for d in blocked_domains):
        raise UnsafeUrlError(f"Domain is blocked by server policy: {hostname}")

    if allowed_domains and not any(_domain_matches(hostname, d) for d in allowed_domains):
        raise UnsafeUrlError(f"Domain is not in server allowlist: {hostname}")

    # Direct IP literal check
    try:
        ipaddress.ip_address(hostname)
        is_ip_literal = True
    except ValueError:
        is_ip_literal = False

    if is_ip_literal:
        if _is_forbidden_ip(hostname):
            raise UnsafeUrlError(f"Blocked private or reserved IP address: {hostname}")
        return url

    if resolve_dns:
        resolver = dns_resolver or default_dns_resolver
        try:
            ips = resolver(hostname)
        except OSError as exc:
            raise UnsafeUrlError(f"Could not resolve hostname {hostname}: {exc}") from exc
        if not ips:
            raise UnsafeUrlError(f"Hostname resolved to no addresses: {hostname}")
        for ip in ips:
            if _is_forbidden_ip(ip):
                raise UnsafeUrlError(f"Hostname {hostname} resolves to forbidden IP {ip}")

    return url
