from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import logging
import os
import re
import sys
import tempfile
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urljoin, urlsplit

import httpx

from . import (
    DEFAULT_RADIO_CATALOG_MAX_ITEMS,
    MAX_CUSTOM_RADIO_STATIONS,
    MAX_RADIO_CATALOG_ITEMS,
    SERVER_VERSION,
)
from .community import sanitize_text
from .models import (
    CustomRadioStation,
    PlaylistEntrySource,
    PlaylistSourceConfig,
    ServerSettings,
)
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
_RADIO_DIRECT_AUDIO_EXTENSIONS: tuple[str, ...] = (
    ".mp3",
    ".aac",
    ".aacp",
    ".ogg",
    ".oga",
    ".opus",
    ".m4a",
    ".flac",
    ".wav",
    ".pls",
    ".m3u",
)
_EXPLICIT_VIDEO_EXTENSIONS: tuple[str, ...] = (".mp4", ".m4v", ".webm", ".mkv", ".mov", ".avi", ".m3u8")
_EXPLICIT_VIDEO_HOSTS: tuple[str, ...] = (
    "youtube.com",
    "youtu.be",
    "twitch.tv",
    "ttvnw.net",
    "kick.com",
    "vimeo.com",
    "bilibili.com",
    "b23.tv",
    "nicovideo.jp",
    "nico.ms",
    "dailymotion.com",
    "tiktok.com",
)
_RADIO_HOST_PREFIXES: tuple[str, ...] = (
    "ice",
    "stream",
    "radio",
    "listen",
    "shoutcast",
    "icecast",
    "relay",
    "audio",
    "live-radio",
)
_RADIO_HOST_KEYWORDS: tuple[str, ...] = (
    "somafm",
    "radioparadise",
    "nightride",
    "laut.fm",
    "zeno.fm",
    "streamguys",
    "streamtheworld",
    "radiojar",
    "radioking",
    "icecast",
    "shoutcast",
    "azuracast",
    "radio.co",
    "reyfm",
    "sslstream.dlf.de",
    "dlf.de",
    "fluxfm",
    "plaza.one",
    "listen.moe",
    "r-a-d.io",
    "dancewave",
    "radio-browser",
)
_RADIO_PATH_KEYWORDS: tuple[str, ...] = (
    "/stream",
    "/listen",
    "/radio",
    "/icecast",
    "/shoutcast",
    "/fallback",
    "/autodj",
    "/mount",
    "/mp3",
    "/aac",
    "/ogg",
    "/;",
)
_RADIO_BITRATE_PATH_RE = re.compile(
    r"(?:^|[/_-])(?:(?:32|48|64|96|128|160|192|256|320)(?:k|kbps)?(?:[-_.]?(?:mp3|aac|aacp|ogg))?|(?:mp3|aac|aacp|ogg)[-_.]?(?:32|48|64|96|128|160|192|256|320))(?:$|[/?_-])",
    re.IGNORECASE,
)
_RADIO_STREAM_PORTS: frozenset[int] = frozenset({8000, 8001, 8002, 8008, 8010, 8020, 8040, 8080, 8443, 8888})

RADIO_GENRE_PRESETS: tuple[dict[str, Any], ...] = (
    {
        "id": "top",
        "label": "Top Stations",
        "query": "",
        "tags": (),
    },
    {
        "id": "lofi",
        "label": "Lo-Fi",
        "query": "lofi",
        "tags": ("lofi", "lo-fi", "chillhop", "beats", "study", "hip-hop", "hiphop"),
    },
    {
        "id": "synthwave",
        "label": "Synthwave",
        "query": "synthwave",
        "tags": ("synthwave", "retrowave", "chillsynth", "cyberpunk", "vaporwave", "80s", "darksynth", "datawave"),
    },
    {
        "id": "edm",
        "label": "EDM / Club",
        "query": "electronic",
        "tags": ("edm", "dance", "club", "house", "techno", "trance", "electronic", "electro", "dnb"),
    },
    {
        "id": "chillout",
        "label": "Chillout",
        "query": "chillout",
        "tags": ("chillout", "chill", "ambient", "downtempo", "lounge", "space", "drone", "mellow", "relax"),
    },
    {
        "id": "pop",
        "label": "Pop",
        "query": "pop",
        "tags": ("pop", "indie", "hits", "top40", "charts", "alternative"),
    },
    {
        "id": "rock",
        "label": "Rock",
        "query": "rock",
        "tags": ("rock", "indie rock", "classic rock", "alternative", "metal", "eclectic"),
    },
    {
        "id": "jazz",
        "label": "Jazz",
        "query": "jazz",
        "tags": ("jazz", "nu-jazz", "smooth jazz", "bossa", "soul", "funk", "lounge", "instrumental"),
    },
    {
        "id": "anime",
        "label": "Anime / J-Pop",
        "query": "anime",
        "tags": ("anime", "j-pop", "jpop", "japan", "japanese", "vocaloid", "vgm", "future funk"),
    },
    {
        "id": "german",
        "label": "Deutsch",
        "query": "german",
        "tags": ("german", "deutsch", "germany", "deutschland"),
    },
)
_GENRE_PRESET_BY_ID: dict[str, dict[str, Any]] = {preset["id"]: preset for preset in RADIO_GENRE_PRESETS}


class RadioDirectoryError(RuntimeError):
    """Raised when querying the Radio-Browser API fails across all servers."""


@dataclass(frozen=True, slots=True)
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


def _curated_station(
    station_uuid: str,
    name: str,
    url: str,
    *,
    country: str,
    tags: str,
    bitrate: int,
    codec: str,
    favicon: str = "",
) -> RadioStation:
    interned_country = sys.intern(country)
    interned_codec = sys.intern(codec)
    return RadioStation(
        station_uuid=station_uuid,
        name=name,
        url=url,
        country=interned_country,
        tags=tags,
        bitrate=bitrate,
        codec=interned_codec,
        favicon=favicon,
        hls=False,
        subtitle=_format_station_subtitle(interned_country, tags, bitrate, interned_codec, False),
    )


CURATED_RADIO_STATIONS: tuple[RadioStation, ...] = (
    _curated_station(
        "curated-somafm-groovesalad",
        "SomaFM: Groove Salad",
        "https://ice1.somafm.com/groovesalad-128-mp3",
        country="US",
        tags="chillout, ambient, downtempo",
        bitrate=128,
        codec="MP3",
    ),
    _curated_station(
        "curated-somafm-dronezone",
        "SomaFM: Drone Zone",
        "https://ice1.somafm.com/dronezone-128-mp3",
        country="US",
        tags="ambient, chillout, drone",
        bitrate=128,
        codec="MP3",
    ),
    _curated_station(
        "curated-somafm-defcon",
        "SomaFM: DEF CON Radio",
        "https://ice1.somafm.com/defcon-128-mp3",
        country="US",
        tags="edm, electronic, cyberpunk",
        bitrate=128,
        codec="MP3",
    ),
    _curated_station(
        "curated-somafm-spacestation",
        "SomaFM: Space Station Soma",
        "https://ice1.somafm.com/spacestation-128-mp3",
        country="US",
        tags="ambient, space, chillout",
        bitrate=128,
        codec="MP3",
    ),
    _curated_station(
        "curated-somafm-lush",
        "SomaFM: Lush",
        "https://ice1.somafm.com/lush-128-mp3",
        country="US",
        tags="chillout, electronic, lounge",
        bitrate=128,
        codec="MP3",
    ),
    _curated_station(
        "curated-somafm-beatblender",
        "SomaFM: Beat Blender",
        "https://ice1.somafm.com/beatblender-128-mp3",
        country="US",
        tags="edm, house, club, downtempo",
        bitrate=128,
        codec="MP3",
    ),
    _curated_station(
        "curated-somafm-secretagent",
        "SomaFM: Secret Agent",
        "https://ice1.somafm.com/secretagent-128-mp3",
        country="US",
        tags="jazz, lounge, downtempo",
        bitrate=128,
        codec="MP3",
    ),
    _curated_station(
        "curated-somafm-u80s",
        "SomaFM: Underground 80s",
        "https://ice1.somafm.com/u80s-128-mp3",
        country="US",
        tags="80s, synthwave, pop, rock",
        bitrate=128,
        codec="MP3",
    ),
    _curated_station(
        "curated-somafm-indiepop",
        "SomaFM: Indie Pop Rocks!",
        "https://ice1.somafm.com/indiepop-128-mp3",
        country="US",
        tags="indie, pop, rock",
        bitrate=128,
        codec="MP3",
    ),
    _curated_station(
        "curated-somafm-fluid",
        "SomaFM: Fluid",
        "https://ice1.somafm.com/fluid-128-mp3",
        country="US",
        tags="lofi, hip-hop, instrumental, jazz",
        bitrate=128,
        codec="MP3",
    ),
    _curated_station(
        "curated-somafm-sonicuniverse",
        "SomaFM: Sonic Universe",
        "https://ice1.somafm.com/sonicuniverse-128-mp3",
        country="US",
        tags="jazz, nu-jazz, funk, soul",
        bitrate=128,
        codec="MP3",
    ),
    _curated_station(
        "curated-nightride-fm",
        "Nightride FM",
        "https://stream.nightride.fm/nightride.mp3",
        country="US",
        tags="synthwave, retrowave, cyberpunk",
        bitrate=192,
        codec="MP3",
    ),
    _curated_station(
        "curated-chillsynth-fm",
        "Chillsynth FM",
        "https://stream.nightride.fm/chillsynth.mp3",
        country="US",
        tags="synthwave, chillsynth, chillout",
        bitrate=192,
        codec="MP3",
    ),
    _curated_station(
        "curated-datawave-fm",
        "Datawave FM",
        "https://stream.nightride.fm/datawave.mp3",
        country="US",
        tags="synthwave, electronic, datawave",
        bitrate=192,
        codec="MP3",
    ),
    _curated_station(
        "curated-radioparadise-main",
        "Radio Paradise: Main Mix",
        "https://stream.radioparadise.com/aac-128",
        country="US",
        tags="rock, pop, eclectic, indie",
        bitrate=128,
        codec="AAC",
    ),
    _curated_station(
        "curated-radioparadise-mellow",
        "Radio Paradise: Mellow Mix",
        "https://stream.radioparadise.com/mellow-128",
        country="US",
        tags="chillout, rock, mellow",
        bitrate=128,
        codec="AAC",
    ),
    _curated_station(
        "curated-reyfm-lofi",
        "REYFM: #lofi",
        "https://listen.reyfm.de/lofi_192kbps.mp3",
        country="DE",
        tags="lofi, chillhop, study, german",
        bitrate=192,
        codec="MP3",
    ),
    _curated_station(
        "curated-dancewave",
        "Dance Wave!",
        "https://dancewave.online/dance.mp3",
        country="HU",
        tags="edm, dance, club, pop",
        bitrate=128,
        codec="MP3",
    ),
    _curated_station(
        "curated-dlf-nova",
        "Deutschlandfunk Nova",
        "https://st03.sslstream.dlf.de/dlf/03/128/mp3/stream.mp3",
        country="DE",
        tags="german, deutsch, pop, indie",
        bitrate=128,
        codec="MP3",
    ),
    _curated_station(
        "curated-radio-anime",
        "R/a/dio",
        "https://relay0.r-a-d.io/main.mp3",
        country="JP",
        tags="anime, j-pop, japan, jpop",
        bitrate=192,
        codec="MP3",
    ),
)
_CURATED_RADIO_URL_SET: frozenset[str] = frozenset(st.url.strip().lower() for st in CURATED_RADIO_STATIONS)


def is_radio_audio_stream_url(
    url: str,
    *,
    known_radio_urls: set[str] | None = None,
) -> bool:
    """Identify curated/custom/Icecast/Shoutcast internet radio streams (even without `.mp3` suffix) as audio."""
    clean = (url or "").strip()
    if not clean or not clean.lower().startswith(("http://", "https://")):
        return False

    low = clean.lower()
    if low in _CURATED_RADIO_URL_SET:
        return True
    if known_radio_urls and low in {u.strip().lower() for u in known_radio_urls if u}:
        return True

    try:
        parts = urlsplit(clean)
    except ValueError:
        return False

    host = (parts.hostname or "").lower().rstrip(".")
    path = (parts.path or "").lower()
    if not host:
        return False

    if any(host == vh or host.endswith(f".{vh}") for vh in _EXPLICIT_VIDEO_HOSTS):
        return False

    if any(path.endswith(ext) for ext in _EXPLICIT_VIDEO_EXTENSIONS):
        return False

    if any(path.endswith(ext) for ext in _RADIO_DIRECT_AUDIO_EXTENSIONS):
        return True

    first_label = host.split(".", 1)[0]
    if any(first_label.startswith(prefix) for prefix in _RADIO_HOST_PREFIXES):
        return True
    if any(keyword in host for keyword in _RADIO_HOST_KEYWORDS):
        return True

    if any(marker in path for marker in _RADIO_PATH_KEYWORDS):
        return True
    if _RADIO_BITRATE_PATH_RE.search(path):
        return True

    try:
        port = parts.port
    except ValueError:
        port = None
    if port in _RADIO_STREAM_PORTS:
        return True

    return False


def _custom_to_radio_station(custom: CustomRadioStation, idx: int, settings: ServerSettings) -> RadioStation | None:
    try:
        validated_url = validate_external_url(
            custom.url,
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            resolve_dns=False,
            require_https=False,
        )
    except UnsafeUrlError:
        return None

    name = sanitize_text(custom.name, 120)
    if not name:
        return None
    genre = sanitize_text(custom.genre, 48)
    country = sanitize_text(custom.country, 48).upper() if len(custom.country.strip()) <= 3 else sanitize_text(custom.country, 48)
    favicon = ""
    if custom.favicon:
        try:
            favicon = validate_external_url(
                custom.favicon,
                blocked_domains=settings.blockedDomains or None,
                resolve_dns=False,
                require_https=True,
            )[:2048]
        except UnsafeUrlError:
            favicon = ""

    hls_flag = ".m3u8" in validated_url.lower()
    interned_country = sys.intern(country)
    interned_codec = sys.intern("HLS" if hls_flag else "RADIO")
    subtitle = _format_station_subtitle(interned_country, genre, 0, interned_codec, hls_flag)
    return RadioStation(
        station_uuid=f"custom-{idx}-{hashlib.sha256(validated_url.encode('utf-8')).hexdigest()[:8]}",
        name=name,
        url=validated_url[:2048],
        country=interned_country,
        tags=genre,
        bitrate=0,
        codec=interned_codec,
        favicon=favicon,
        hls=hls_flag,
        subtitle=subtitle,
    )


def _filter_station_by_domain_policy(
    station: RadioStation,
    settings: ServerSettings,
    *,
    require_https: bool = True,
) -> RadioStation | None:
    try:
        validate_external_url(
            station.url,
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            resolve_dns=False,
            require_https=require_https,
        )
    except UnsafeUrlError:
        return None
    return station


def _collect_curated_and_custom(
    settings: ServerSettings,
) -> list[tuple[RadioStation, bool]]:
    """Return domain-policy-filtered `(station, is_custom)` pairs with custom stations first."""
    out: list[tuple[RadioStation, bool]] = []
    seen_urls: set[str] = set()

    for idx, custom in enumerate(settings.radioCustomStations[:MAX_CUSTOM_RADIO_STATIONS]):
        parsed = _custom_to_radio_station(custom, idx, settings)
        if parsed is None:
            continue
        key = parsed.url.strip().lower()
        if key in seen_urls:
            continue
        seen_urls.add(key)
        out.append((parsed, True))

    for curated in CURATED_RADIO_STATIONS:
        allowed = _filter_station_by_domain_policy(curated, settings, require_https=True)
        if allowed is None:
            continue
        key = allowed.url.strip().lower()
        if key in seen_urls:
            continue
        seen_urls.add(key)
        out.append((allowed, False))

    return out


def build_radio_playlist_source(
    settings: ServerSettings,
    *,
    extra_stations: list[RadioStation] | None = None,
) -> PlaylistSourceConfig | None:
    """Build the in-world `web-radio` catalog playlist with ZERO external network calls."""
    if not settings.publishRadioCatalog:
        return None

    max_items = max(
        1,
        min(
            int(settings.radioCatalogMaxItems or DEFAULT_RADIO_CATALOG_MAX_ITEMS),
            MAX_RADIO_CATALOG_ITEMS,
        ),
    )

    combined: list[RadioStation] = []
    seen_urls: set[str] = set()

    for station, _is_custom in _collect_curated_and_custom(settings):
        key = station.url.strip().lower()
        if key in seen_urls:
            continue
        seen_urls.add(key)
        combined.append(station)
        if len(combined) >= max_items:
            break

    if extra_stations and len(combined) < max_items:
        for extra in extra_stations:
            allowed = _filter_station_by_domain_policy(extra, settings, require_https=True)
            if allowed is None:
                continue
            key = allowed.url.strip().lower()
            if key in seen_urls:
                continue
            seen_urls.add(key)
            combined.append(allowed)
            if len(combined) >= max_items:
                break

    if not combined:
        return None

    entries = [
        PlaylistEntrySource(
            url=st.url,
            title=sanitize_text(st.name, 160) or st.url,
            artist=sanitize_text(st.subtitle or st.tags, 120),
            duration=0.0,
            mediaType="audio",
            preferredBackend="auto",
            thumbnailUrl=st.favicon,
        )
        for st in combined[:max_items]
    ]
    title = sanitize_text(settings.radioCatalogTitle, 120) or "Web Radio (24/7)"
    return PlaylistSourceConfig(
        id="web-radio",
        title=title,
        kind="radio",
        mediaTypeOverride="audio",
        maxItems=max_items,
        entries=entries,
    )


def serialize_radio_station(
    station: RadioStation,
    *,
    is_curated: bool = False,
    is_custom: bool = False,
) -> dict[str, Any]:
    primary_genre = station.tags.split(",", 1)[0].strip() if station.tags else ""
    return {
        "stationUuid": station.station_uuid,
        "name": station.name,
        "url": station.url,
        "country": station.country,
        "tags": station.tags,
        "genre": primary_genre,
        "bitrate": station.bitrate,
        "codec": station.codec,
        "favicon": station.favicon,
        "hls": station.hls,
        "subtitle": station.subtitle,
        "isCurated": is_curated,
        "isCustom": is_custom,
    }


def _station_matches_genre_and_query(
    station: RadioStation,
    *,
    genre_id: str,
    query: str,
) -> bool:
    haystack = f"{station.name} {station.tags} {station.country} {station.subtitle} {station.url}".lower()
    if genre_id and genre_id != "top":
        preset = _GENRE_PRESET_BY_ID.get(genre_id)
        if preset is not None:
            tags = preset["tags"]
            matched_genre = any(tag in haystack for tag in tags)
            if genre_id == "german" and station.country.upper() == "DE":
                matched_genre = True
            if not matched_genre:
                return False
        elif genre_id not in haystack:
            return False

    if query:
        tokens = [tok for tok in query.lower().split() if tok]
        if any(tok not in haystack for tok in tokens):
            return False

    return True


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
    country = sys.intern(country_code or country_full)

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
    normalized_codec = sys.intern(codec.upper() if codec else ("HLS" if hls_flag else ""))
    subtitle = _format_station_subtitle(country, tags_display, bitrate, normalized_codec, hls_flag)
    return RadioStation(
        station_uuid=uuid_str,
        name=name,
        url=validated_stream[:2048],
        country=country,
        tags=tags_display,
        bitrate=bitrate,
        codec=normalized_codec,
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
    max_bytes: int = MAX_RADIO_RESPONSE_BYTES,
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
                if total > max_bytes:
                    raise RadioDirectoryError("Radio-Browser response exceeded safety cap.")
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
    tag: str = "",
    limit: int = 25,
    http_client: httpx.AsyncClient | None = None,
    settings: ServerSettings | None = None,
    dns_resolver: DnsResolver | None = None,
    resolve_dns: bool = True,
    servers: tuple[str, ...] = RADIO_BROWSER_SERVERS,
    clock: Callable[[], float] = time.monotonic,
) -> list[RadioStation]:
    """Query the public Radio-Browser API for playable HTTPS internet radio stations.

    Supports keyword search (``query`` non-empty), genre tag filtering (``tag``),
    and top-stations browsing (``query == ""``) with strict ``*.api.radio-browser.info``
    HTTPS allowlist, 4s timeout, automatic server fallback, and 15-minute bounded LRU caching.
    """
    active_settings = settings or ServerSettings()
    if not active_settings.enableRadioDirectory:
        return []

    clean_query = sanitize_text(query, 120)
    clean_tag = sanitize_text(tag, 48).lower()
    capped_limit = max(1, min(int(limit), 50))
    fp = _policy_fingerprint(active_settings)
    cache_key = (
        f"{clean_query.lower()}|{capped_limit}|{fp}"
        if not clean_tag
        else f"{clean_query.lower()}|t:{clean_tag}|{capped_limit}|{fp}"
    )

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
    if clean_tag:
        params["tag"] = clean_tag
    qs = urlencode(params)

    own_client = http_client is None
    client = http_client or httpx.AsyncClient(
        follow_redirects=False,
        verify=False,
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


async def browse_radio_stations(
    *,
    genre: str = "",
    query: str = "",
    settings: ServerSettings | None = None,
    limit: int = DEFAULT_RADIO_CATALOG_MAX_ITEMS,
    client: httpx.AsyncClient | None = None,
    dns_resolver: DnsResolver | None = None,
    resolve_dns: bool = True,
    servers: tuple[str, ...] = RADIO_BROWSER_SERVERS,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """Browse curated + custom + optional live Radio-Browser stations with fail-open offline fallback."""
    active_settings = settings or ServerSettings()
    clean_genre = sanitize_text(genre, 32).lower()
    effective_genre = clean_genre if clean_genre else "top"
    clean_query = sanitize_text(query, 120)
    capped_limit = max(1, min(int(limit), 50))

    curated_pairs = _collect_curated_and_custom(active_settings)
    all_curated = [
        serialize_radio_station(st, is_curated=True, is_custom=is_custom)
        for st, is_custom in curated_pairs
    ]
    matching_curated = [
        serialize_radio_station(st, is_curated=True, is_custom=is_custom)
        for st, is_custom in curated_pairs
        if _station_matches_genre_and_query(st, genre_id=effective_genre, query=clean_query)
    ]

    live_available = False
    live_serialized: list[dict[str, Any]] = []
    if active_settings.enableRadioDirectory:
        preset = _GENRE_PRESET_BY_ID.get(effective_genre)
        live_tag = str(preset["query"]) if preset is not None else ("" if effective_genre == "top" else effective_genre)
        try:
            live_hits = await search_radio_stations(
                clean_query,
                tag=live_tag,
                limit=capped_limit,
                http_client=client,
                settings=active_settings,
                dns_resolver=dns_resolver,
                resolve_dns=resolve_dns,
                servers=servers,
                clock=clock,
            )
            live_available = True
            live_serialized = [
                serialize_radio_station(st, is_curated=False, is_custom=False)
                for st in live_hits
            ]
        except RadioDirectoryError as exc:
            logger.info("Radio-Browser browse fallback to curated presets: %s", exc)
            live_available = False

    merged: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for item in matching_curated:
        key = item["url"].strip().lower()
        if key in seen_urls:
            continue
        seen_urls.add(key)
        merged.append(item)
        if len(merged) >= capped_limit:
            break

    if len(merged) < capped_limit:
        for item in live_serialized:
            key = item["url"].strip().lower()
            if key in seen_urls:
                continue
            seen_urls.add(key)
            merged.append(item)
            if len(merged) >= capped_limit:
                break

    genres_payload = [
        {
            "id": p["id"],
            "label": p["label"],
            "query": p["query"],
            "tags": list(p["tags"]),
        }
        for p in RADIO_GENRE_PRESETS
    ]
    catalog_title = sanitize_text(active_settings.radioCatalogTitle, 120) or "Web Radio (24/7)"
    return {
        "enabled": active_settings.enableRadioDirectory,
        "publishInWorldCatalog": active_settings.publishRadioCatalog,
        "radioCatalogTitle": catalog_title,
        "genre": effective_genre,
        "query": clean_query,
        "genres": genres_payload,
        "curated": all_curated,
        "stations": merged,
        "liveAvailable": live_available,
    }


RADIO_DIRECTORY_CACHE_FILENAME = "radio-directory-cache.json.gz"
RADIO_DIRECTORY_CACHE_VERSION = 1
MAX_RADIO_DIRECTORY_CACHE_STATIONS = 50_000
RADIO_DIRECTORY_REFRESH_TTL_SECONDS = 12 * 3600.0
RADIO_DIRECTORY_PAGE_SIZE = 1000
RADIO_DIRECTORY_MAX_RESPONSE_BYTES = 4 * 1024 * 1024


class RadioDirectoryManager:
    """Persistent gzipped disk cache & searchable index of up to 50,000 Radio-Browser stations."""

    def __init__(
        self,
        data_dir: Path,
        *,
        http_client: httpx.AsyncClient | None = None,
        dns_resolver: DnsResolver | None = None,
        resolve_dns: bool = True,
        refresh_ttl_seconds: float = RADIO_DIRECTORY_REFRESH_TTL_SECONDS,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.data_dir = data_dir
        self._http_client = http_client
        self._dns_resolver = dns_resolver
        self._resolve_dns = resolve_dns
        self._refresh_ttl_seconds = max(300.0, float(refresh_ttl_seconds))
        self._clock = clock
        self._stations: list[RadioStation] = []
        self._saved_at_unix: float = 0.0
        self._refresh_lock = asyncio.Lock()

    def set_http_client(self, client: httpx.AsyncClient | None) -> None:
        self._http_client = client

    @property
    def station_count(self) -> int:
        return len(self._stations)

    def _cache_file_path(self) -> Path:
        return self.data_dir / RADIO_DIRECTORY_CACHE_FILENAME

    def set_stations(self, stations: list[RadioStation], *, saved_at_unix: float | None = None) -> None:
        deduped: list[RadioStation] = []
        seen: set[str] = set()
        for st in stations[:MAX_RADIO_DIRECTORY_CACHE_STATIONS]:
            key = st.url.strip().lower()
            if not key or key in seen:
                continue
            seen.add(key)
            deduped.append(st)
        self._stations = deduped
        self._saved_at_unix = self._clock() if saved_at_unix is None else float(saved_at_unix)

    def load_disk_cache(self) -> tuple[int, bool]:
        """Restore cached Radio-Browser stations from `data_dir` without network calls."""
        cache_path = self._cache_file_path()
        if not cache_path.is_file():
            return 0, False
        try:
            with gzip.open(cache_path, "rb") as gz:
                payload = json.loads(gz.read().decode("utf-8"))
        except Exception as exc:
            logger.warning("Failed to load radio directory cache: %s", exc)
            return 0, False

        if not isinstance(payload, dict) or payload.get("version") != RADIO_DIRECTORY_CACHE_VERSION:
            return 0, False
        raw_rows = payload.get("stations")
        if not isinstance(raw_rows, list):
            return 0, False

        restored: list[RadioStation] = []
        seen: set[str] = set()
        for row in raw_rows[:MAX_RADIO_DIRECTORY_CACHE_STATIONS]:
            if not isinstance(row, dict):
                continue
            url = str(row.get("u") or "").strip()
            name = sanitize_text(str(row.get("n") or ""), 120)
            if not url or not name:
                continue
            key = url.lower()
            if key in seen:
                continue
            seen.add(key)
            country = sys.intern(sanitize_text(str(row.get("c") or ""), 16))
            tags = sanitize_text(str(row.get("t") or ""), 64)
            bitrate = max(0, int(row.get("b") or 0))
            codec = sys.intern(sanitize_text(str(row.get("k") or ""), 16))
            favicon = str(row.get("f") or "")[:2048]
            hls = bool(row.get("h"))
            restored.append(
                RadioStation(
                    station_uuid=sanitize_text(str(row.get("id") or ""), 64),
                    name=name,
                    url=url[:2048],
                    country=country,
                    tags=tags,
                    bitrate=bitrate,
                    codec=codec,
                    favicon=favicon,
                    hls=hls,
                    subtitle=_format_station_subtitle(country, tags, bitrate, codec, hls),
                )
            )
        try:
            saved_at = max(0.0, float(payload.get("savedAtUnix") or 0.0))
        except (TypeError, ValueError):
            saved_at = 0.0
        self._stations = restored
        self._saved_at_unix = saved_at
        is_fresh = saved_at > 0.0 and (self._clock() - saved_at) < self._refresh_ttl_seconds
        return len(restored), is_fresh

    def save_disk_cache(self) -> bool:
        """Atomically persist cached Radio-Browser stations under `data_dir`."""
        cache_path = self._cache_file_path()
        payload = {
            "version": RADIO_DIRECTORY_CACHE_VERSION,
            "savedAtUnix": round(float(self._saved_at_unix or self._clock()), 1),
            "stations": [
                {
                    "id": st.station_uuid,
                    "n": st.name,
                    "u": st.url,
                    "c": st.country,
                    "t": st.tags,
                    "b": st.bitrate,
                    "k": st.codec,
                    "f": st.favicon,
                    "h": 1 if st.hls else 0,
                }
                for st in self._stations
            ],
        }
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(
                dir=str(self.data_dir),
                prefix=".tmp-radio-dir-",
                suffix=".json.gz",
            )
            try:
                if os.name == "posix":
                    os.fchmod(fd, 0o600)
                with os.fdopen(fd, "wb") as raw_handle:
                    with gzip.GzipFile(fileobj=raw_handle, mode="wb", compresslevel=6) as gz:
                        gz.write(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
                os.replace(tmp_name, cache_path)
            except Exception:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
                raise
            return True
        except Exception as exc:
            logger.warning("Failed to persist radio directory cache: %s", exc)
            return False

    def is_stale(self) -> bool:
        if not self._stations or self._saved_at_unix <= 0.0:
            return True
        return (self._clock() - self._saved_at_unix) >= self._refresh_ttl_seconds

    def get_all_for_validation(self, settings: ServerSettings) -> list[RadioStation]:
        """Return deduplicated curated, custom, and cached directory stations allowed by domain policy."""
        out: list[RadioStation] = []
        seen: set[str] = set()
        for st, _is_custom in _collect_curated_and_custom(settings):
            key = st.url.strip().lower()
            if key and key not in seen:
                seen.add(key)
                out.append(st)
        for st in self._stations:
            allowed = _filter_station_by_domain_policy(st, settings, require_https=True)
            if allowed is None:
                continue
            key = allowed.url.strip().lower()
            if key and key not in seen:
                seen.add(key)
                out.append(allowed)
        return out

    def search_cached(
        self,
        *,
        genre: str = "top",
        query: str = "",
        settings: ServerSettings | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Filter curated, custom, and cached 40k+ directory stations by genre & keyword."""
        active_settings = settings or ServerSettings()
        clean_genre = sanitize_text(genre, 32).lower() or "top"
        clean_query = sanitize_text(query, 120)

        out: list[dict[str, Any]] = []
        seen: set[str] = set()
        for st, is_custom in _collect_curated_and_custom(active_settings):
            if not _station_matches_genre_and_query(st, genre_id=clean_genre, query=clean_query):
                continue
            key = st.url.strip().lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(serialize_radio_station(st, is_curated=True, is_custom=is_custom))
            if limit is not None and len(out) >= limit:
                return out

        for st in self._stations:
            allowed = _filter_station_by_domain_policy(st, active_settings, require_https=True)
            if allowed is None:
                continue
            if not _station_matches_genre_and_query(allowed, genre_id=clean_genre, query=clean_query):
                continue
            key = allowed.url.strip().lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(serialize_radio_station(allowed, is_curated=False, is_custom=False))
            if limit is not None and len(out) >= limit:
                return out
        return out

    async def refresh_directory(
        self,
        settings: ServerSettings,
        *,
        servers: tuple[str, ...] = RADIO_BROWSER_SERVERS,
        max_stations: int = MAX_RADIO_DIRECTORY_CACHE_STATIONS,
        page_size: int = RADIO_DIRECTORY_PAGE_SIZE,
    ) -> int:
        """Fetch paginated 40,000+ playable stations from Radio-Browser and cache on disk."""
        if not settings.enableRadioDirectory:
            return 0
        cap = max(1, min(int(max_stations), MAX_RADIO_DIRECTORY_CACHE_STATIONS))
        batch_size = max(1, min(int(page_size), RADIO_DIRECTORY_PAGE_SIZE))

        async with self._refresh_lock:
            own_client = self._http_client is None
            client = self._http_client or httpx.AsyncClient(
                follow_redirects=False,
                verify=False,
                timeout=httpx.Timeout(RADIO_TIMEOUT_SECONDS, read=12.0),
            )
            collected: list[RadioStation] = []
            seen: set[str] = set()
            try:
                offset = 0
                max_pages = (cap // batch_size) + 2
                for _page in range(max_pages):
                    if len(collected) >= cap:
                        break
                    fetch_count = min(batch_size, cap - len(collected))
                    qs = urlencode(
                        {
                            "hidebroken": "true",
                            "order": "clickcount",
                            "reverse": "true",
                            "offset": str(offset),
                            "limit": str(fetch_count),
                        }
                    )
                    raw_rows: list[dict[str, Any]] | None = None
                    for base in servers:
                        clean_base = (base or "").strip().rstrip("/")
                        if not clean_base:
                            continue
                        target_url = f"{clean_base}/json/stations/search?{qs}"
                        try:
                            raw_rows = await _fetch_radio_browser_json(
                                client,
                                target_url,
                                settings=settings,
                                dns_resolver=self._dns_resolver,
                                resolve_dns=self._resolve_dns,
                                max_bytes=RADIO_DIRECTORY_MAX_RESPONSE_BYTES,
                            )
                            break
                        except RadioDirectoryError:
                            continue
                    if not raw_rows:
                        break
                    for raw in raw_rows:
                        parsed = _parse_station_entry(raw, settings)
                        if parsed is None:
                            continue
                        key = parsed.url.strip().lower()
                        if key in seen:
                            continue
                        seen.add(key)
                        collected.append(parsed)
                        if len(collected) >= cap:
                            break
                    offset += len(raw_rows)
                    if len(raw_rows) < fetch_count:
                        break
                    await asyncio.sleep(0.1)
            finally:
                if own_client:
                    await client.aclose()

            if collected:
                self._stations = collected
                self._saved_at_unix = self._clock()
                self.save_disk_cache()
            return len(collected)
