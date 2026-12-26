from __future__ import annotations

import asyncio
import ipaddress
import socket
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from urllib.parse import urlparse


class UnsafeUrlError(ValueError):
    """Raised when an external URL fails scheme, hostname, or SSRF validation."""


DnsResolver = Callable[[str], list[str]]

DNS_CACHE_TTL_SECONDS = 300.0
DNS_CACHE_STALE_SECONDS = 900.0
DNS_CACHE_MAX_ENTRIES = 2048
_DNS_CACHE_LOCK = threading.Lock()
_DNS_CACHE: OrderedDict[str, tuple[float, float, tuple[str, ...]]] = OrderedDict()
_DNS_CACHE_STATS: dict[str, int] = {"hits": 0, "misses": 0, "staleHits": 0}


def clear_dns_cache() -> int:
    """Clear the bounded SSRF DNS TTL cache and return evicted entry count."""
    with _DNS_CACHE_LOCK:
        count = len(_DNS_CACHE)
        _DNS_CACHE.clear()
        return count


def get_dns_cache_stats() -> dict[str, int]:
    """Return live stats for the SSRF DNS TTL cache."""
    now = time.monotonic()
    with _DNS_CACHE_LOCK:
        expired = [k for k, (_, stale_exp, _) in _DNS_CACHE.items() if stale_exp <= now]
        for k in expired:
            _DNS_CACHE.pop(k, None)
        fresh_entries = sum(1 for fresh_exp, _, _ in _DNS_CACHE.values() if fresh_exp > now)
        return {
            "entries": fresh_entries,
            "hits": _DNS_CACHE_STATS["hits"],
            "misses": _DNS_CACHE_STATS["misses"],
            "staleHits": _DNS_CACHE_STATS["staleHits"],
        }


def _lookup_cached_dns(hostname: str) -> list[str] | None:
    now = time.monotonic()
    with _DNS_CACHE_LOCK:
        hit = _DNS_CACHE.get(hostname)
        if hit is not None:
            fresh_exp, stale_exp, ips = hit
            if fresh_exp > now:
                _DNS_CACHE.move_to_end(hostname)
                _DNS_CACHE_STATS["hits"] += 1
                return list(ips)
            if stale_exp <= now:
                _DNS_CACHE.pop(hostname, None)
    return None


def _lookup_stale_dns(hostname: str) -> list[str] | None:
    now = time.monotonic()
    with _DNS_CACHE_LOCK:
        hit = _DNS_CACHE.get(hostname)
        if hit is not None:
            _fresh_exp, stale_exp, ips = hit
            if stale_exp > now:
                _DNS_CACHE.move_to_end(hostname)
                _DNS_CACHE_STATS["staleHits"] += 1
                return list(ips)
            _DNS_CACHE.pop(hostname, None)
    return None


def _store_cached_dns(hostname: str, ips: list[str]) -> None:
    if not ips:
        return
    now = time.monotonic()
    fresh_exp = now + DNS_CACHE_TTL_SECONDS
    stale_exp = fresh_exp + DNS_CACHE_STALE_SECONDS
    with _DNS_CACHE_LOCK:
        _DNS_CACHE[hostname] = (fresh_exp, stale_exp, tuple(ips))
        _DNS_CACHE.move_to_end(hostname)
        while len(_DNS_CACHE) > DNS_CACHE_MAX_ENTRIES:
            _DNS_CACHE.popitem(last=False)


def default_dns_resolver(hostname: str) -> list[str]:
    infos = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    ips: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if sockaddr and sockaddr[0] not in ips:
            ips.append(sockaddr[0])
    return ips


def _cached_default_dns_resolver(hostname: str) -> list[str]:
    cached = _lookup_cached_dns(hostname)
    if cached is not None:
        return cached
    with _DNS_CACHE_LOCK:
        _DNS_CACHE_STATS["misses"] += 1
    try:
        ips = default_dns_resolver(hostname)
    except OSError:
        stale_ips = _lookup_stale_dns(hostname)
        if stale_ips is not None:
            return stale_ips
        raise
    if ips:
        _store_cached_dns(hostname, ips)
    return ips


def _has_fresh_dns_cache_entry(hostname: str) -> bool:
    now = time.monotonic()
    with _DNS_CACHE_LOCK:
        hit = _DNS_CACHE.get(hostname)
        return hit is not None and hit[0] > now


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True

    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None and _is_forbidden_ip(str(ip.ipv4_mapped)):
            return True
        if ip.sixtofour is not None and _is_forbidden_ip(str(ip.sixtofour)):
            return True
        if ip.teredo is not None:
            server_ip, client_ip = ip.teredo
            if _is_forbidden_ip(str(server_ip)) or _is_forbidden_ip(str(client_ip)):
                return True

    # Deny any non-global address (covers RFC1918, loopback, link-local, CGNAT 100.64/10,
    # benchmark 198.18/15, NAT64 64:ff9b::/96, multicast, reserved, unspecified).
    return (
        (not ip.is_global)
        or ip.is_private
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


LIVE_STREAM_SCHEMES: tuple[str, ...] = (
    "rtsp",
    "rtsps",
    "rtmp",
    "rtmps",
    "srt",
    "udp",
    "rtp",
    "mms",
    "mmsh",
)
ALLOWED_HTTP_SCHEMES: tuple[str, ...] = ("http", "https")
ALLOWED_LIVE_SCHEMES: tuple[str, ...] = (*ALLOWED_HTTP_SCHEMES, *LIVE_STREAM_SCHEMES)


def validate_external_url(
    raw_url: str,
    *,
    allowed_domains: list[str] | None = None,
    blocked_domains: list[str] | None = None,
    dns_resolver: DnsResolver | None = None,
    resolve_dns: bool = True,
    require_https: bool = False,
    allow_live_schemes: bool = False,
) -> str:
    """Validate that an external media URL is safe to fetch (anti-SSRF)."""
    url = (raw_url or "").strip()
    if not url or len(url) > 2048:
        raise UnsafeUrlError("URL must be non-empty and at most 2048 characters.")
    if any(ord(ch) < 32 or ch.isspace() for ch in url):
        raise UnsafeUrlError("URL contains forbidden whitespace or control characters.")

    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    allowed_schemes = ALLOWED_LIVE_SCHEMES if allow_live_schemes else ALLOWED_HTTP_SCHEMES
    if require_https:
        if scheme != "https":
            raise UnsafeUrlError("Only https URLs are permitted for mobile platforms.")
    elif scheme not in allowed_schemes:
        if not allow_live_schemes:
            raise UnsafeUrlError("Only http and https URLs are permitted.")
        raise UnsafeUrlError(f"Unsupported URL scheme: {scheme}")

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
            raise UnsafeUrlError(f"Blocked non-global or reserved IP address: {hostname}")
        return url

    if resolve_dns:
        resolver = dns_resolver or _cached_default_dns_resolver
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


async def validate_external_url_async(
    raw_url: str,
    *,
    allowed_domains: list[str] | None = None,
    blocked_domains: list[str] | None = None,
    dns_resolver: DnsResolver | None = None,
    resolve_dns: bool = True,
    require_https: bool = False,
    allow_live_schemes: bool = False,
) -> str:
    """Async SSRF validator: fast-path inline when DNS is disabled or cached; off-thread on cache miss."""
    use_fast_path = not resolve_dns
    if not use_fast_path and dns_resolver is None:
        host = (urlparse((raw_url or "").strip()).hostname or "").lower().rstrip(".")
        if host:
            try:
                ipaddress.ip_address(host)
                use_fast_path = True
            except ValueError:
                use_fast_path = _has_fresh_dns_cache_entry(host)
    if use_fast_path:
        return validate_external_url(
            raw_url,
            allowed_domains=allowed_domains,
            blocked_domains=blocked_domains,
            dns_resolver=dns_resolver,
            resolve_dns=resolve_dns,
            require_https=require_https,
            allow_live_schemes=allow_live_schemes,
        )
    return await asyncio.to_thread(
        validate_external_url,
        raw_url,
        allowed_domains=allowed_domains,
        blocked_domains=blocked_domains,
        dns_resolver=dns_resolver,
        resolve_dns=resolve_dns,
        require_https=require_https,
        allow_live_schemes=allow_live_schemes,
    )
