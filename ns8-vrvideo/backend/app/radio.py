from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode, urljoin, urlsplit

import httpx

from . import SERVER_VERSION
from .community import sanitize_text
from .models import ServerSettings
from .security import DnsResolver, UnsafeUrlError, validate_external_url, validate_external_url_async

logger = logging.getLogger(__name__)

RADIO_BROWSER_SERVERS: tuple[str, ...] = (
    "https://de1.api.radio-browser.info",
    "https://at1.api.radio-browser.info",
)
RADIO_BROWSER_ALLOWED_DOMAIN = "api.radio-browser.info"
RADIO_TIMEOUT_SECONDS = 4.0
RADIO_CACHE_TTL_SECONDS = 15 * 60.0  # 15 minutes
MAX_RADIO_CACHE_ENTRIES = 128
MAX_RADIO_RESPONSE_BYTES = 2 * 1024 * 1024  # 2 MB ceiling
MAX_RADIO_REDIRECTS = 2

_RADIO_HOST_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}\.api\.radio-browser\.info$")
_PLAYABLE_AUDIO_CODECS: frozenset[str] = frozenset(
    {"mp3", "aac", "aac+", "aacp", "mpeg", "mp4a", "m4a", "mp3/aac"}
)
_PLAYABLE_AUDIO_EXTENSIONS: tuple[str, ...] = (".mp3", ".aac", ".m4a", ".m3u8")


class RadioDirectoryError(RuntimeError):
    """Raised when querying the Radio-Browser API fails across all servers."""


@dataclass(frozen=True)
class RadioStation:
    station_uuid: str
    name: str
    url: str
    country: str = ""
    tags: str = ""
    bitrate: int = 0
    codec: str = ""
    favicon: str = ""
    hls: bool = False
    subtitle: str = ""


_RADIO_CACHE: OrderedDict[str, tuple[float, list[RadioStation]]] = OrderedDict()


def clear_radio_cache() -> None:
    """Clear the bounded in-memory Radio-Browser LRU cache."""
    _RADIO_CACHE.clear()


def is_allowed_radio_browser_url(url: str) -> bool:
    """Enforce strict HTTPS + `*.api.radio-browser.info` host allowlist."""
    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return False
    if parts.scheme.lower() != "https":
        return False
    if parts.username or parts.password:
        return False
    host = (parts.hostname or "").lower().rstrip(".")
    return bool(_RADIO_HOST_RE.match(host))


def _policy_fingerprint(settings: ServerSettings) -> str:
    allow = ",".join(sorted(d.strip().lower() for d in settings.allowedDomains if d.strip()))
    block = ",".join(sorted(d.strip().lower() for d in settings.blockedDomains if d.strip()))
    return hashlib.sha256(f"A:{allow}|B:{block}".encode("utf-8")).hexdigest()[:12]


def _prune_cache(now: float) -> None:
    expired = [k for k, (exp, _) in _RADIO_CACHE.items() if exp <= now]
    for k in expired:
        _RADIO_CACHE.pop(k, None)
    while len(_RADIO_CACHE) > MAX_RADIO_CACHE_ENTRIES:
        _RADIO_CACHE.popitem(last=False)


def _is_playable_radio_codec(codec: str, stream_url: str, hls: bool) -> bool:
    clean_codec = (codec or "").strip().lower()
    path = urlsplit(stream_url).path.lower()
    if hls or path.endswith(".m3u8"):
        return True
    if clean_codec:
        if clean_codec in _PLAYABLE_AUDIO_CODECS:
            return True
        if clean_codec.startswith(("mp3", "aac")):
            return True
        return False
    return any(path.endswith(ext) for ext in _PLAYABLE_AUDIO_EXTENSIONS)


def _format_station_subtitle(country: str, tags: str, bitrate: int, codec: str, hls: bool) -> str:
    parts: list[str] = []
    if country:
        parts.append(country)
    if tags:
        parts.append(tags)
    if bitrate > 0:
        parts.append(f"{bitrate} kbps")
    elif hls:
        parts.append("HLS")
    elif codec:
        parts.append(codec.upper())
    return sanitize_text(" · ".join(parts), 160)


def _parse_station_entry(raw: dict[str, Any], settings: ServerSettings) -> RadioStation | None:
    lastcheckok = raw.get("lastcheckok")
    if lastcheckok in (0, False, "0", "false", "False"):
        return None

    stream_url = str(raw.get("url_resolved") or raw.get("url") or "").strip()
    if not stream_url.lower().startswith("https://"):
        return None

    try:
        validated_stream = validate_external_url(
            stream_url,
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            resolve_dns=False,
            require_https=True,
        )
    except UnsafeUrlError:
        return None

    raw_hls = raw.get("hls")
    hls_flag = (
        raw_hls is True
        or raw_hls == 1
        or str(raw_hls or "").strip().lower() in ("1", "true")
        or ".m3u8" in validated_stream.lower()
    )
    codec = sanitize_text(str(raw.get("codec") or ""), 24)
    if not _is_playable_radio_codec(codec, validated_stream, hls_flag):
        return None

    name = sanitize_text(str(raw.get("name") or ""), 160)
    if not name:
        return None

    country_code = sanitize_text(str(raw.get("countrycode") or ""), 8).upper()
    country_full = sanitize_text(str(raw.get("country") or ""), 48)
    country = country_code or country_full

    raw_tags = str(raw.get("tags") or "")
    tag_list = [sanitize_text(tok, 24) for tok in raw_tags.split(",") if sanitize_text(tok, 24)]
    tags_display = ", ".join(tag_list[:2])

    raw_bitrate = raw.get("bitrate")
    try:
        bitrate = max(0, int(raw_bitrate)) if raw_bitrate is not None and not isinstance(raw_bitrate, bool) else 0
    except (ValueError, TypeError):
        bitrate = 0

    raw_favicon = str(raw.get("favicon") or "").strip()
    favicon = ""
    if raw_favicon.lower().startswith("https://"):
        try:
            favicon = validate_external_url(
                raw_favicon,
                blocked_domains=settings.blockedDomains or None,
                resolve_dns=False,
                require_https=True,
            )[:2048]
        except UnsafeUrlError:
            favicon = ""

    uuid_str = sanitize_text(str(raw.get("stationuuid") or ""), 64)
    subtitle = _format_station_subtitle(country, tags_display, bitrate, codec, hls_flag)
    return RadioStation(
        station_uuid=uuid_str,
        name=name,
        url=validated_stream[:2048],
        country=country,
        tags=tags_display,
        bitrate=bitrate,
        codec=codec.upper() if codec else ("HLS" if hls_flag else ""),
        favicon=favicon,
        hls=hls_flag,
        subtitle=subtitle,
    )


async def _fetch_radio_browser_json(
    client: httpx.AsyncClient,
    url: str,
    *,
    settings: ServerSettings,
    dns_resolver: DnsResolver | None = None,
    resolve_dns: bool = True,
) -> list[dict[str, Any]]:
    current_url = url
    for _hop in range(MAX_RADIO_REDIRECTS + 1):
        if not is_allowed_radio_browser_url(current_url):
            raise RadioDirectoryError(f"Blocked non-allowlisted Radio-Browser URL: {current_url}")
        try:
            await validate_external_url_async(
                current_url,
                allowed_domains=[RADIO_BROWSER_ALLOWED_DOMAIN],
                blocked_domains=settings.blockedDomains or None,
                dns_resolver=dns_resolver,
                resolve_dns=resolve_dns,
                require_https=True,
            )
        except UnsafeUrlError as exc:
            raise RadioDirectoryError(str(exc)) from exc

        try:
            req = client.build_request(
                "GET",
                current_url,
                headers={
                    "Accept": "application/json",
                    "User-Agent": f"VRVideoNS8/{SERVER_VERSION}",
                },
            )
            resp = await asyncio.wait_for(
                client.send(req, stream=True),
                timeout=RADIO_TIMEOUT_SECONDS,
            )
        except (httpx.HTTPError, asyncio.TimeoutError) as exc:
            raise RadioDirectoryError(f"Radio-Browser request failed: {exc}") from exc

        try:
            if resp.status_code in (301, 302, 303, 307, 308):
                loc = resp.headers.get("location")
                if not loc:
                    raise RadioDirectoryError("Radio-Browser redirect missing Location header.")
                current_url = urljoin(current_url, loc)
                continue

            if resp.status_code != 200:
                raise RadioDirectoryError(f"Radio-Browser returned HTTP {resp.status_code}.")

            chunks: list[bytes] = []
            total = 0
            async for chunk in resp.aiter_bytes(chunk_size=65536):
                total += len(chunk)
                if total > MAX_RADIO_RESPONSE_BYTES:
                    raise RadioDirectoryError("Radio-Browser response exceeded 2 MB safety cap.")
                chunks.append(chunk)
            raw_bytes = b"".join(chunks)
        finally:
            await resp.aclose()

        try:
            parsed = json.loads(raw_bytes.decode("utf-8", errors="replace"))
        except ValueError as exc:
            raise RadioDirectoryError("Radio-Browser returned malformed JSON.") from exc
        if not isinstance(parsed, list):
            raise RadioDirectoryError("Radio-Browser returned unexpected JSON payload.")
        return [item for item in parsed if isinstance(item, dict)]

    raise RadioDirectoryError("Radio-Browser exceeded maximum redirect hops.")


async def search_radio_stations(
    query: str = "",
    *,
    limit: int = 25,
    http_client: httpx.AsyncClient | None = None,
    settings: ServerSettings | None = None,
    dns_resolver: DnsResolver | None = None,
    resolve_dns: bool = True,
    servers: tuple[str, ...] = RADIO_BROWSER_SERVERS,
    clock: Callable[[], float] = time.monotonic,
) -> list[RadioStation]:
    """Query the public Radio-Browser API for playable HTTPS internet radio stations.

    Supports both keyword search (``query`` non-empty) and top-stations browsing
    (``query == ""``) with strict ``*.api.radio-browser.info`` HTTPS allowlist,
    4s timeout, automatic server fallback, and 15-minute bounded LRU caching.
    """
    active_settings = settings or ServerSettings()
    if not active_settings.enableRadioDirectory:
        return []

    clean_query = sanitize_text(query, 120)
    capped_limit = max(1, min(int(limit), 50))
    fp = _policy_fingerprint(active_settings)
    cache_key = f"{clean_query.lower()}|{capped_limit}|{fp}"

    now = clock()
    _prune_cache(now)
    hit = _RADIO_CACHE.get(cache_key)
    if hit is not None and hit[0] > now:
        _RADIO_CACHE.move_to_end(cache_key)
        return list(hit[1])

    fetch_limit = min(100, max(capped_limit * 3, 40))
    params: dict[str, str] = {
        "hidebroken": "true",
        "order": "clickcount",
        "reverse": "true",
        "limit": str(fetch_limit),
    }
    if clean_query:
        params["name"] = clean_query
    qs = urlencode(params)

    own_client = http_client is None
    client = http_client or httpx.AsyncClient(
        follow_redirects=False,
        timeout=httpx.Timeout(RADIO_TIMEOUT_SECONDS, read=RADIO_TIMEOUT_SECONDS),
    )

    last_err: Exception | None = None
    raw_stations: list[dict[str, Any]] | None = None
    try:
        for base in servers:
            clean_base = (base or "").strip().rstrip("/")
            target_url = f"{clean_base}/json/stations/search?{qs}"
            try:
                raw_stations = await _fetch_radio_browser_json(
                    client,
                    target_url,
                    settings=active_settings,
                    dns_resolver=dns_resolver,
                    resolve_dns=resolve_dns,
                )
                break
            except RadioDirectoryError as exc:
                last_err = exc
                logger.warning("Radio-Browser server %s failed: %s", clean_base, exc)
                continue
    finally:
        if own_client:
            await client.aclose()

    if raw_stations is None:
        raise RadioDirectoryError(str(last_err or "Radio-Browser directory is unavailable."))

    stations: list[RadioStation] = []
    seen_urls: set[str] = set()
    for raw in raw_stations:
        parsed = _parse_station_entry(raw, active_settings)
        if parsed is None:
            continue
        url_key = parsed.url.lower()
        if url_key in seen_urls:
            continue
        seen_urls.add(url_key)
        stations.append(parsed)
        if len(stations) >= capped_limit:
            break

    now_store = clock()
    _prune_cache(now_store)
    _RADIO_CACHE[cache_key] = (now_store + RADIO_CACHE_TTL_SECONDS, list(stations))
    _RADIO_CACHE.move_to_end(cache_key)
    return stations
