from __future__ import annotations

import asyncio
import logging
from typing import Literal
from urllib.parse import quote, urljoin

import httpx

from . import DEFAULT_RELAY_USER_AGENT
from .models import CommunitySubmission, ServerSettings, utc_now_iso
from .resolver import extract_youtube_video_id
from .security import DnsResolver, UnsafeUrlError, validate_external_url_async

logger = logging.getLogger(__name__)

MAX_CONCURRENT_LINK_CHECKS = 4
LINK_CHECK_TIMEOUT_SECONDS = 6.0
MAX_LINK_CHECK_REDIRECTS = 3
YOUTUBE_OEMBED_URL = "https://www.youtube.com/oembed"

LinkStatus = Literal["unknown", "ok", "dead"]


async def _check_youtube_oembed(
    client: httpx.AsyncClient,
    video_id: str,
    *,
    settings: ServerSettings,
    dns_resolver: DnsResolver | None,
    resolve_dns: bool,
) -> LinkStatus:
    canonical_yt = f"https://www.youtube.com/watch?v={video_id}"
    oembed_url = f"{YOUTUBE_OEMBED_URL}?url={quote(canonical_yt, safe='')}&format=json"
    try:
        await validate_external_url_async(
            oembed_url,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=dns_resolver,
            resolve_dns=resolve_dns,
            require_https=True,
        )
    except UnsafeUrlError:
        return "unknown"

    try:
        resp = await asyncio.wait_for(
            client.get(
                oembed_url,
                headers={
                    "Accept": "application/json",
                    "User-Agent": DEFAULT_RELAY_USER_AGENT,
                },
            ),
            timeout=LINK_CHECK_TIMEOUT_SECONDS,
        )
    except (httpx.HTTPError, asyncio.TimeoutError):
        return "unknown"

    if resp.status_code == 200:
        return "ok"
    if resp.status_code in (401, 403, 404):
        return "dead"
    return "unknown"


async def _check_direct_url(
    client: httpx.AsyncClient,
    url: str,
    *,
    settings: ServerSettings,
    dns_resolver: DnsResolver | None,
    resolve_dns: bool,
) -> LinkStatus:
    async def _probe(method: Literal["HEAD", "GET"], extra_headers: dict[str, str]) -> int | None:
        current_url = url
        for _hop in range(MAX_LINK_CHECK_REDIRECTS + 1):
            try:
                await validate_external_url_async(
                    current_url,
                    allowed_domains=settings.allowedDomains or None,
                    blocked_domains=settings.blockedDomains or None,
                    dns_resolver=dns_resolver,
                    resolve_dns=resolve_dns,
                )
            except UnsafeUrlError:
                return None

            headers = {
                "User-Agent": DEFAULT_RELAY_USER_AGENT,
                **extra_headers,
            }
            try:
                req = client.build_request(method, current_url, headers=headers)
                resp = await asyncio.wait_for(
                    client.send(req, stream=(method == "GET")),
                    timeout=LINK_CHECK_TIMEOUT_SECONDS,
                )
            except (httpx.HTTPError, asyncio.TimeoutError):
                return None

            try:
                status = resp.status_code
                if status in (301, 302, 303, 307, 308):
                    loc = resp.headers.get("location")
                    if not loc:
                        return None
                    current_url = urljoin(current_url, loc)
                    continue
                return status
            finally:
                await resp.aclose()
        return None

    head_status = await _probe("HEAD", {})
    if head_status is None:
        return "unknown"
    if head_status in (200, 206):
        return "ok"
    if head_status in (404, 410):
        return "dead"
    if head_status in (403, 405, 501):
        range_status = await _probe("GET", {"Range": "bytes=0-0"})
        if range_status is None:
            return "unknown"
        if range_status in (200, 206):
            return "ok"
        if range_status in (404, 410):
            return "dead"
    return "unknown"


async def check_single_link(
    url: str,
    *,
    settings: ServerSettings,
    http_client: httpx.AsyncClient,
    dns_resolver: DnsResolver | None = None,
    resolve_dns: bool = True,
) -> LinkStatus:
    """Check one media URL safely (YouTube oEmbed or SSRF-validated HEAD with Range 0-0 fallback)."""
    try:
        validated = await validate_external_url_async(
            url,
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=dns_resolver,
            resolve_dns=resolve_dns,
        )
    except UnsafeUrlError:
        return "unknown"

    yt_vid = extract_youtube_video_id(validated)
    if yt_vid:
        return await _check_youtube_oembed(
            http_client,
            yt_vid,
            settings=settings,
            dns_resolver=dns_resolver,
            resolve_dns=resolve_dns,
        )

    return await _check_direct_url(
        http_client,
        validated,
        settings=settings,
        dns_resolver=dns_resolver,
        resolve_dns=resolve_dns,
    )


async def check_community_links(
    entries: list[CommunitySubmission],
    *,
    settings: ServerSettings | None = None,
    http_client: httpx.AsyncClient | None = None,
    max_check: int = 200,
    dns_resolver: DnsResolver | None = None,
    resolve_dns: bool = True,
) -> dict[str, int]:
    """Check up to `max_check` community catalog links with Semaphore(4) concurrency.

    Mutates each checked `CommunitySubmission`'s `linkStatus` and `lastCheckedAt` in place
    and returns `{"checked": N, "alive": A, "dead": D, "unknown": U}`.
    """
    active_settings = settings or ServerSettings()
    capped = max(0, int(max_check))
    targets = list(entries[:capped])
    if not targets:
        return {"checked": 0, "alive": 0, "dead": 0, "unknown": 0}

    own_client = http_client is None
    client = http_client or httpx.AsyncClient(
        follow_redirects=False,
        verify=False,
        timeout=httpx.Timeout(LINK_CHECK_TIMEOUT_SECONDS, read=LINK_CHECK_TIMEOUT_SECONDS),
    )
    sem = asyncio.Semaphore(MAX_CONCURRENT_LINK_CHECKS)

    async def _worker(entry: CommunitySubmission) -> LinkStatus:
        async with sem:
            status = await check_single_link(
                entry.url,
                settings=active_settings,
                http_client=client,
                dns_resolver=dns_resolver,
                resolve_dns=resolve_dns,
            )
        entry.linkStatus = status
        entry.lastCheckedAt = utc_now_iso()
        return status

    try:
        results = await asyncio.gather(*(_worker(e) for e in targets))
    finally:
        if own_client:
            await client.aclose()

    alive = sum(1 for r in results if r == "ok")
    dead = sum(1 for r in results if r == "dead")
    unknown = sum(1 for r in results if r == "unknown")
    return {
        "checked": len(results),
        "alive": alive,
        "dead": dead,
        "unknown": unknown,
    }
