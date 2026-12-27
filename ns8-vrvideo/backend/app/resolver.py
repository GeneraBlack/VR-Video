from __future__ import annotations

import asyncio
import html
import json
import logging
import math
import os
import re
import shutil
import tempfile
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlencode, urljoin, urlparse

import httpx

from . import DEFAULT_RELAY_USER_AGENT, MAX_COOKIES_BYTES, SERVER_VERSION
from .community import sanitize_text
from .models import (
    DEFAULT_AUDIO_EXTENSIONS,
    ChapterItem,
    MediaType,
    Platform,
    PlaylistEntrySource,
    ServerSettings,
)
from .security import DnsResolver, LIVE_STREAM_SCHEMES, UnsafeUrlError, validate_external_url_async
from .updater import YtdlpUpdater

logger = logging.getLogger(__name__)

DIRECT_VIDEO_EXTENSIONS = (".mp4", ".m4v", ".webm", ".m3u8")
EXTENDED_VIDEO_EXTENSIONS = (
    ".mp4",
    ".m4v",
    ".webm",
    ".mkv",
    ".mov",
    ".avi",
    ".flv",
    ".wmv",
    ".ogv",
    ".3gp",
    ".m3u8",
    ".mpd",
)
_VIDEO_CONTENT_TYPES: dict[str, str] = {
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
    ".mov": "video/quicktime",
    ".avi": "video/x-msvideo",
    ".flv": "video/x-flv",
    ".wmv": "video/x-ms-wmv",
    ".ogv": "video/ogg",
    ".3gp": "video/3gpp",
}
_AUDIO_CONTENT_TYPES: dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".alac": "audio/mp4",
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",
    ".wav": "audio/wav",
    ".flac": "audio/flac",
    ".aac": "audio/aac",
    ".wma": "audio/x-ms-wma",
    ".aiff": "audio/aiff",
    ".aif": "audio/aiff",
    ".mka": "audio/x-matroska",
}
_PEEK_VIDEO_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "video/mp4",
        "video/webm",
        "video/x-matroska",
        "video/quicktime",
        "video/x-msvideo",
        "video/x-ms-wmv",
        "video/ogg",
        "video/3gpp",
    }
)
_PLAYLIST_WRAPPER_EXTENSIONS: tuple[str, ...] = (".pls", ".xspf", ".asx")
_PLAYLIST_WRAPPER_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "audio/x-scpls",
        "audio/scpls",
        "application/pls+xml",
        "application/xspf+xml",
        "video/x-ms-asf",
        "video/x-ms-asx",
        "audio/x-ms-wax",
        "video/x-ms-wvx",
        "application/x-ms-asx",
    }
)
MAX_CACHE_ENTRIES = 1024
MAX_NEGATIVE_CACHE_ENTRIES = 512
DEFAULT_NEGATIVE_CACHE_TTL_SECONDS = 45.0
MAX_CONCURRENT_EXTRACTIONS = 4
MAX_CHAPTERS_PER_TRACK = 24
MAX_SKIP_SEGMENTS_PER_TRACK = 32
SPONSORBLOCK_API_URL = "https://sponsor.ajay.app/api/skipSegments"
SPONSORBLOCK_TIMEOUT_SECONDS = 2.0
SPONSORBLOCK_CACHE_TTL_SECONDS = 24 * 3600
MAX_SPONSORBLOCK_CACHE_ENTRIES = 1024
MAX_AVAILABLE_AT_WAIT_SECONDS = 25.0
AVAILABLE_AT_SAFETY_BUFFER_SECONDS = 1.0
HTTP_PEEK_TIMEOUT_SECONDS = 3.0
MAX_HTML_PEEK_BYTES = 512 * 1024
MAX_M3U_PLAYLIST_BYTES = 4 * 1024 * 1024
MAX_HTTP_PEEK_REDIRECTS = 5
_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")
_URL_CREDENTIALS_RE = re.compile(
    r"(https?|rtsps?|rtmps?|socks5h?|socks4a?)://[^/\s@]+@",
    re.IGNORECASE,
)
_QUERY_SECRET_RE = re.compile(r"([?&](?:api_key|apikey|token|x-emby-token|x-plex-token|password|key)=)[^&\s\"']+", re.IGNORECASE)
_DISCORD_SECRET_RE = re.compile(r"https?://(?:discord\.com|discordapp\.com)/api/webhooks/[^/\s\"']+/[^\s\"']+", re.IGNORECASE)
_PEERTUBE_WATCH_RE = re.compile(r"^/(?:w/[A-Za-z0-9]{6,32}|videos/watch/[A-Za-z0-9-]{6,64})(?:/|$)")
_BOT_DETECT_PATTERNS: tuple[str, ...] = (
    "sign in to confirm",
    "not a bot",
    "confirm you're not a bot",
    "bot check",
    "po token",
    "use --cookies",
    "too many requests",
    "http error 429",
)


def redact_secrets(
    text: str,
    settings: ServerSettings | None = None,
    *,
    cookies_path: Path | None = None,
) -> str:
    """Redact proxy credentials, PO-token URLs, cookie paths, and API tokens from logs/errors."""
    out = str(text or "")
    if settings is not None:
        for secret_val in (
            settings.ytdlpProxyUrl,
            settings.ytdlpPoTokenProviderUrl,
            settings.discordWebhookUrl,
        ):
            clean_val = (secret_val or "").strip()
            if clean_val and clean_val in out:
                out = out.replace(clean_val, "[REDACTED]")
    if cookies_path is not None:
        cp = str(cookies_path)
        if cp and cp in out:
            out = out.replace(cp, "[COOKIES_FILE]")
    out = _URL_CREDENTIALS_RE.sub(r"\1://***@", out)
    out = _QUERY_SECRET_RE.sub(r"\1[REDACTED]", out)
    out = _DISCORD_SECRET_RE.sub("https://discord.com/api/webhooks/***/***", out)
    return out


def validate_netscape_cookies(raw_text: str) -> tuple[str, int]:
    """Validate Netscape HTTP Cookie File format (max 512 KB) and return `(normalized_text, cookie_count)`."""
    if not isinstance(raw_text, str):
        raise ValueError("Cookies payload must be a UTF-8 string.")
    cleaned = raw_text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    encoded = cleaned.encode("utf-8")
    if len(encoded) == 0:
        raise ValueError("Cookies file is empty.")
    if len(encoded) > MAX_COOKIES_BYTES:
        raise ValueError(f"Cookies file exceeds the {MAX_COOKIES_BYTES} byte limit.")

    cookie_count = 0
    for line in cleaned.split("\n"):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#HttpOnly_"):
            candidate = stripped[len("#HttpOnly_"):]
        elif stripped.startswith("#"):
            continue
        else:
            candidate = stripped
        cols = candidate.split("\t")
        if len(cols) != 7:
            raise ValueError("Invalid Netscape cookies.txt line: expected 7 tab-separated columns.")
        domain, include_sub, path, secure, expiry, name, _val = cols
        if not domain or not path or not name:
            raise ValueError("Invalid Netscape cookies.txt line: missing domain, path, or cookie name.")
        if include_sub.upper() not in ("TRUE", "FALSE") or secure.upper() not in ("TRUE", "FALSE"):
            raise ValueError("Invalid Netscape cookies.txt line: boolean flags must be TRUE or FALSE.")
        if not expiry.isdigit():
            raise ValueError("Invalid Netscape cookies.txt line: expiry must be a non-negative integer.")
        cookie_count += 1

    if cookie_count == 0:
        raise ValueError("Cookies file contains no valid Netscape cookie entries.")

    if not cleaned.startswith("#"):
        cleaned = "# Netscape HTTP Cookie File\n" + cleaned
    if not cleaned.endswith("\n"):
        cleaned += "\n"
    if len(cleaned.encode("utf-8")) > MAX_COOKIES_BYTES:
        raise ValueError(f"Cookies file exceeds the {MAX_COOKIES_BYTES} byte limit.")
    return cleaned, cookie_count


def extract_youtube_video_id(url: str) -> str | None:
    """Extract canonical YouTube video ID from watch, youtu.be, shorts, live, or embed URLs."""
    parsed = urlparse((url or "").strip())
    host = (parsed.hostname or "").lower()
    path = parsed.path or ""
    candidate = ""
    if host in ("youtu.be", "www.youtu.be"):
        candidate = path.lstrip("/").split("/", 1)[0]
    elif host == "youtube.com" or host.endswith(".youtube.com"):
        if path.startswith(("/shorts/", "/live/", "/embed/")):
            parts = path.strip("/").split("/")
            if len(parts) >= 2:
                candidate = parts[1]
        else:
            qs = parse_qs(parsed.query)
            vals = qs.get("v")
            if vals:
                candidate = vals[0]
    if candidate and _YOUTUBE_ID_RE.match(candidate):
        return candidate
    return None


def extract_thumbnail_from_info(info: dict[str, Any], *, fallback_url: str = "") -> str:
    """Extract a valid http(s) thumbnail URL from yt-dlp metadata, with YouTube hqdefault fallback."""
    raw_thumb = info.get("thumbnail")
    if isinstance(raw_thumb, str) and raw_thumb.strip().lower().startswith(("http://", "https://")):
        return raw_thumb.strip()[:2048]
    thumbs = info.get("thumbnails")
    if isinstance(thumbs, list):
        for cand in reversed(thumbs):
            if isinstance(cand, dict) and isinstance(cand.get("url"), str):
                u = cand["url"].strip()
                if u.lower().startswith(("http://", "https://")):
                    return u[:2048]
    vid = extract_youtube_video_id(fallback_url)
    if vid:
        return f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    return ""


def extract_chapters_from_info(
    info: dict[str, Any],
    *,
    max_chapters: int = MAX_CHAPTERS_PER_TRACK,
) -> list[ChapterItem]:
    """Parse up to 24 sanitized chapters ({t, title}) from yt-dlp metadata."""
    raw = info.get("chapters")
    if not isinstance(raw, list):
        return []
    out: list[ChapterItem] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        start_raw = entry.get("start_time")
        if start_raw is None:
            start_raw = entry.get("t")
        if not isinstance(start_raw, (int, float)) or start_raw < 0:
            continue
        title = sanitize_text(str(entry.get("title") or ""), 120)
        if not title:
            continue
        out.append(ChapterItem(t=round(float(start_raw), 2), title=title))
    out.sort(key=lambda c: c.t)
    return out[: max(1, min(int(max_chapters), 64))]


def detect_has_subtitles_from_info(info: dict[str, Any], url: str = "") -> bool:
    subs = info.get("subtitles")
    if isinstance(subs, dict) and any(subs.values()):
        return True
    auto_subs = info.get("automatic_captions")
    if isinstance(auto_subs, dict) and any(auto_subs.values()):
        return True
    return extract_youtube_video_id(url) is not None


class ExtractionError(RuntimeError):
    """Raised when media resolution or playlist expansion fails."""

    def __init__(
        self,
        message: str,
        *,
        stderr: str = "",
        from_negative_cache: bool = False,
    ) -> None:
        super().__init__(message)
        self.stderr = stderr
        self.from_negative_cache = bool(from_negative_cache)


def extract_duration_from_info(
    info: dict[str, Any],
    *,
    is_live: bool = False,
) -> float:
    """Extract positive finite VOD duration in seconds from yt-dlp metadata (0.0 for live/unknown)."""
    if is_live or not isinstance(info, dict):
        return 0.0
    raw_dur = info.get("duration")
    if not isinstance(raw_dur, bool) and isinstance(raw_dur, (int, float)):
        val = float(raw_dur)
        if math.isfinite(val) and val > 0.0:
            return round(min(val, 864000.0), 2)
    raw_chapters = info.get("chapters")
    if isinstance(raw_chapters, list):
        max_end = 0.0
        for ch in raw_chapters:
            if not isinstance(ch, dict):
                continue
            end_raw = ch.get("end_time")
            if not isinstance(end_raw, bool) and isinstance(end_raw, (int, float)):
                end_val = float(end_raw)
                if math.isfinite(end_val) and end_val > max_end:
                    max_end = end_val
        if max_end > 0.0:
            return round(min(max_end, 864000.0), 2)
    return 0.0


@dataclass
class ResolvedStream:
    stream_url: str
    media_type: MediaType
    content_type: str
    is_live: bool
    title: str
    expires_at: float
    http_headers: dict[str, str]
    thumbnail_url: str = ""
    has_subtitles: bool = False
    chapters: list[ChapterItem] = field(default_factory=list)
    from_cache: bool = False
    available_at: float = 0.0
    ttl_seconds: float = 0.0
    duration: float = 0.0


_RTSP_SCHEMES: frozenset[str] = frozenset({"rtsp", "rtsps"})
_RTMP_SCHEMES: frozenset[str] = frozenset({"rtmp", "rtmps"})
_SRT_SCHEMES: frozenset[str] = frozenset({"srt"})
_UDP_RTP_SCHEMES: frozenset[str] = frozenset({"udp", "rtp"})
_MMS_SCHEMES: frozenset[str] = frozenset({"mms", "mmsh"})
_MPEGTS_EXTENSIONS: tuple[str, ...] = (".ts", ".m2ts", ".mts")
_YTDLP_SKIP_PEEK_DOMAINS: tuple[str, ...] = (
    "youtube.com",
    "youtu.be",
    "twitch.tv",
    "ttvnw.net",
    "soundcloud.com",
    "vimeo.com",
    "kick.com",
    "bilibili.com",
    "b23.tv",
    "nicovideo.jp",
    "nico.ms",
    "bandcamp.com",
    "mixcloud.com",
    "rumble.com",
    "odysee.com",
    "dailymotion.com",
    "archive.org",
)
_ANTIBOT_HTML_MARKERS: tuple[str, ...] = (
    "cf-turnstile",
    "challenges.cloudflare.com/turnstile",
    "/cdn-cgi/challenge-platform",
    "g-recaptcha",
    "h-captcha",
    "hcaptcha.com/1/api.js",
)
_META_VIDEO_RE = re.compile(
    r"""<meta\b[^>]*?(?:property|name)\s*=\s*["'](?:og:video(?::url|:secure_url)?|twitter:player:stream)["'][^>]*?content\s*=\s*["']([^"']+)["']""",
    re.IGNORECASE,
)
_META_VIDEO_REV_RE = re.compile(
    r"""<meta\b[^>]*?content\s*=\s*["']([^"']+)["'][^>]*?(?:property|name)\s*=\s*["'](?:og:video(?::url|:secure_url)?|twitter:player:stream)["']""",
    re.IGNORECASE,
)
_META_TITLE_RE = re.compile(
    r"""<meta\b[^>]*?(?:property|name)\s*=\s*["']og:title["'][^>]*?content\s*=\s*["']([^"']+)["']""",
    re.IGNORECASE,
)
_HTML_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_JSONLD_SCRIPT_RE = re.compile(
    r"""<script\b[^>]*type\s*=\s*["']application/ld\+json["'][^>]*>(.*?)</script>""",
    re.IGNORECASE | re.DOTALL,
)
_MEDIA_TAG_SRC_RE = re.compile(
    r"""<(?:video|audio|source)\b[^>]*?\bsrc\s*=\s*["']([^"']+)["']""",
    re.IGNORECASE,
)
_IFRAME_SRC_RE = re.compile(
    r"""<iframe\b[^>]*?\bsrc\s*=\s*["']([^"']+)["']""",
    re.IGNORECASE,
)
_HLS_LOADSOURCE_RE = re.compile(
    r"""loadSource\s*\(\s*["']([^"']+)["']\s*\)""",
    re.IGNORECASE,
)
_JS_PLAYER_KEY_RE = re.compile(
    r"""["']?(?:streamUrl|hlsUrl|stream_url|hls_url|playbackUrl|manifestUrl|videoUrl|audioUrl|source|file|stream|src)["']?\s*[:=]\s*["']([^"'\s<>]+)["']""",
    re.IGNORECASE,
)
_RAW_MEDIA_URL_RE = re.compile(
    r"""((?:https?:\\?/\\?/|rtsps?:\\?/\\?/|rtmps?:\\?/\\?/|srt:\\?/\\?/|udp:\\?/\\?/|rtp:\\?/\\?/|mmsh?:\\?/\\?/)[^\s"'<>`\\]*(?:\.m3u8|\.mpd|\.mp4|\.m4v|\.webm|\.mkv|\.mov|\.avi|\.flv|\.wmv|\.ogv|\.3gp|\.ts|\.m2ts|\.mts|\.mp3|\.aac|\.m4a|\.ogg|\.wav|\.flac|\.opus|\.wma|\.alac|\.aiff|\.aif|\.mka)(?:\?[^\s"'<>`]*)?|(?:rtsps?|rtmps?|srt|udp|rtp|mmsh?):\\?/\\?/[^\s"'<>`]+)""",
    re.IGNORECASE,
)
_SKIP_CANDIDATE_EXTENSIONS: tuple[str, ...] = (
    ".js",
    ".mjs",
    ".css",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".svg",
    ".ico",
    ".woff",
    ".woff2",
    ".ttf",
)


def is_rtsp_url(url: str) -> bool:
    """Return True for rtsp:// and rtsps:// URLs."""
    return urlparse((url or "").strip()).scheme.lower() in _RTSP_SCHEMES


def is_rtmp_url(url: str) -> bool:
    """Return True for rtmp:// and rtmps:// URLs."""
    return urlparse((url or "").strip()).scheme.lower() in _RTMP_SCHEMES


def is_srt_url(url: str) -> bool:
    """Return True for srt:// URLs."""
    return urlparse((url or "").strip()).scheme.lower() in _SRT_SCHEMES


def is_udp_rtp_url(url: str) -> bool:
    """Return True for udp:// and rtp:// URLs."""
    return urlparse((url or "").strip()).scheme.lower() in _UDP_RTP_SCHEMES


def is_mms_url(url: str) -> bool:
    """Return True for mms:// and mmsh:// URLs."""
    return urlparse((url or "").strip()).scheme.lower() in _MMS_SCHEMES


def is_dash_url(url: str) -> bool:
    """Return True when the URL points to an MPEG-DASH (.mpd) manifest."""
    raw = (url or "").strip()
    if not raw:
        return False
    path = (urlparse(raw).path or "").lower()
    return path.endswith(".mpd") or "/manifest(format=mpd" in raw.lower()


def is_live_protocol_url(url: str) -> bool:
    """Return True for rtsp(s), rtmp(s), srt, udp, rtp, and mms(h) live stream URLs."""
    return (
        is_rtsp_url(url)
        or is_rtmp_url(url)
        or is_srt_url(url)
        or is_udp_rtp_url(url)
        or is_mms_url(url)
    )


def is_mpegts_url(url: str) -> bool:
    """Return True when the URL path ends with .ts, .m2ts, or .mts."""
    path = (urlparse((url or "").strip()).path or "").lower()
    return path.endswith(_MPEGTS_EXTENSIONS)


def is_m3u_playlist_url(url: str) -> bool:
    """Return True when the URL path ends with .m3u."""
    path = (urlparse((url or "").strip()).path or "").lower()
    return path.endswith(".m3u")


def is_playlist_wrapper_url(url: str) -> bool:
    """Return True when the URL path ends with .pls, .xspf, or .asx."""
    path = (urlparse((url or "").strip()).path or "").lower()
    return path.endswith(_PLAYLIST_WRAPPER_EXTENSIONS)


def _is_known_ytdlp_host(url: str) -> bool:
    host = (urlparse((url or "").strip()).hostname or "").lower().rstrip(".")
    if not host:
        return False
    if host == "archive.org" or host.endswith(".archive.org"):
        return detect_media_type_from_url(url) is None
    return any(host == dom or host.endswith(f".{dom}") for dom in _YTDLP_SKIP_PEEK_DOMAINS)


def _should_peek_http(url: str) -> bool:
    parsed = urlparse((url or "").strip())
    if parsed.scheme.lower() not in ("http", "https"):
        return False
    if is_m3u_playlist_url(url) or is_playlist_wrapper_url(url) or is_dash_url(url):
        return False
    if detect_media_type_from_url(url) is not None:
        return False
    return not _is_known_ytdlp_host(url)


@dataclass(frozen=True)
class ExtractedWebstream:
    stream_url: str
    media_type: MediaType
    content_type: str
    is_live: bool
    title: str = ""
    http_headers: dict[str, str] = field(default_factory=dict)
    iframe_urls: tuple[str, ...] = ()


def _unescape_extracted_url(raw: str, base_url: str = "") -> str:
    cleaned = html.unescape((raw or "").strip())
    if not cleaned:
        return ""
    cleaned = (
        cleaned.replace("\\/", "/")
        .replace("\\u0026", "&")
        .replace("\\u003d", "=")
        .replace("\\u003f", "?")
        .replace("\\u002f", "/")
    )
    if cleaned.startswith(("//",)):
        base_scheme = urlparse(base_url).scheme.lower() if base_url else "https"
        cleaned = f"{base_scheme or 'https'}:{cleaned}"
    elif base_url and "://" not in cleaned and not cleaned.startswith(("data:", "javascript:", "blob:", "#")):
        cleaned = urljoin(base_url, cleaned)
    return cleaned


def _video_content_type_for_path(path: str) -> str:
    for ext, ct in _VIDEO_CONTENT_TYPES.items():
        if path.endswith(ext):
            return ct
    return "video/mp4"


def _audio_content_type_for_path(path: str) -> str:
    for ext, ct in _AUDIO_CONTENT_TYPES.items():
        if path.endswith(ext):
            return ct
    return "audio/mpeg"


def _live_protocol_content_type(url: str) -> str:
    if is_mpegts_url(url):
        return "video/mp2t"
    if is_rtsp_url(url):
        return "application/x-rtsp"
    if is_rtmp_url(url):
        return "application/x-rtmp"
    if is_srt_url(url):
        return "application/x-srt"
    if is_udp_rtp_url(url):
        return "application/x-rtp"
    if is_mms_url(url):
        return "video/x-ms-asf"
    return "application/x-rtmp"


def _classify_webstream_candidate(
    url: str,
) -> tuple[int, MediaType, str, bool] | None:
    """Return `(priority_rank, media_type, content_type, is_live)` or None if not a stream URL."""
    parsed = urlparse((url or "").strip())
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https", *LIVE_STREAM_SCHEMES):
        return None
    path = (parsed.path or "").lower()
    if any(path.endswith(ext) for ext in _SKIP_CANDIDATE_EXTENSIONS):
        return None
    is_https = scheme == "https"

    if path.endswith(".m3u8") or ("/hls" in path and path.endswith(".m3u")):
        return (0 if is_https else 1, "live", "application/vnd.apple.mpegurl", True)
    if is_dash_url(url):
        return (0 if is_https else 1, "live", "application/dash+xml", True)
    if path.endswith((".mp4", ".m4v", ".webm")):
        return (2 if is_https else 3, "video", _video_content_type_for_path(path), False)
    if any(path.endswith(ext) for ext in EXTENDED_VIDEO_EXTENSIONS):
        return (3 if is_https else 4, "video", _video_content_type_for_path(path), False)
    if is_live_protocol_url(url) or is_mpegts_url(url):
        return (4, "live", _live_protocol_content_type(url), True)
    if path.endswith(tuple(DEFAULT_AUDIO_EXTENSIONS)):
        return (5 if is_https else 6, "audio", _audio_content_type_for_path(path), False)
    if ".m3u8" in url.lower():
        return (1 if is_https else 2, "live", "application/vnd.apple.mpegurl", True)
    if ".mpd" in url.lower():
        return (1 if is_https else 2, "live", "application/dash+xml", True)
    return None


def _extract_jsonld_urls(raw_json: str) -> list[str]:
    out: list[str] = []
    try:
        payload = json.loads(raw_json)
    except (ValueError, TypeError):
        return out

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            for key in ("contentUrl", "embedUrl", "url"):
                val = node.get(key)
                if isinstance(val, str) and val.strip():
                    out.append(val.strip())
            for v in node.values():
                if isinstance(v, (dict, list)):
                    _walk(v)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(payload)
    return out


def _extract_html_candidates_and_iframes(
    html_text: str,
    base_url: str = "",
) -> tuple[list[tuple[str, MediaType, str, bool]], list[str], str]:
    """Extract prioritized media candidates, safe iframe embed URLs, and page title from HTML."""
    bounded = (html_text or "")[:MAX_HTML_PEEK_BYTES]
    title = ""
    og_t = _META_TITLE_RE.search(bounded)
    if og_t:
        title = sanitize_text(html.unescape(og_t.group(1)), 160)
    if not title:
        t_match = _HTML_TITLE_RE.search(bounded)
        if t_match:
            title = sanitize_text(html.unescape(re.sub(r"<[^>]+>", " ", t_match.group(1))), 160)

    raw_candidates: list[str] = []
    for pattern in (
        _META_VIDEO_RE,
        _META_VIDEO_REV_RE,
        _MEDIA_TAG_SRC_RE,
        _HLS_LOADSOURCE_RE,
        _JS_PLAYER_KEY_RE,
        _RAW_MEDIA_URL_RE,
    ):
        for match in pattern.findall(bounded):
            if isinstance(match, tuple):
                match = match[0]
            if match:
                raw_candidates.append(str(match))

    for ld_block in _JSONLD_SCRIPT_RE.findall(bounded):
        raw_candidates.extend(_extract_jsonld_urls(ld_block))

    ranked: list[tuple[int, int, str, MediaType, str, bool]] = []
    seen_urls: set[str] = set()
    for order_idx, raw_cand in enumerate(raw_candidates):
        resolved_url = _unescape_extracted_url(raw_cand, base_url)
        if not resolved_url or resolved_url in seen_urls:
            continue
        classified = _classify_webstream_candidate(resolved_url)
        if classified is None:
            continue
        seen_urls.add(resolved_url)
        rank, m_type, c_type, is_live = classified
        ranked.append((rank, order_idx, resolved_url, m_type, c_type, is_live))

    ranked.sort(key=lambda item: (item[0], item[1]))
    candidates = [(u, mt, ct, live) for _, _, u, mt, ct, live in ranked]

    iframes: list[str] = []
    seen_iframes: set[str] = set()
    for raw_if in _IFRAME_SRC_RE.findall(bounded):
        resolved_if = _unescape_extracted_url(raw_if, base_url)
        if not resolved_if or resolved_if in seen_iframes:
            continue
        if urlparse(resolved_if).scheme.lower() in ("http", "https"):
            seen_iframes.add(resolved_if)
            iframes.append(resolved_if)

    return candidates, iframes, title


def extract_webstream_from_html(html_text: str, base_url: str = "") -> ExtractedWebstream | None:
    """Extract a public direct/embedded media stream from an HTML preview or player page."""
    bounded = (html_text or "")[:MAX_HTML_PEEK_BYTES]
    if not bounded.strip():
        return None
    candidates, iframes, title = _extract_html_candidates_and_iframes(bounded, base_url=base_url)
    low_html = bounded.lower()
    if not candidates and any(marker in low_html for marker in _ANTIBOT_HTML_MARKERS):
        return None
    if not candidates:
        return None

    best_url, media_type, content_type, is_live = candidates[0]
    headers: dict[str, str] = {}
    parsed_base = urlparse((base_url or "").strip())
    if parsed_base.scheme.lower() in ("http", "https") and parsed_base.netloc:
        headers["Referer"] = base_url.strip()
        headers["Origin"] = f"{parsed_base.scheme.lower()}://{parsed_base.netloc}"

    return ExtractedWebstream(
        stream_url=best_url,
        media_type=media_type,
        content_type=content_type,
        is_live=is_live,
        title=title,
        http_headers=headers,
        iframe_urls=tuple(iframes[:3]),
    )


def expand_m3u_text(
    text: str,
    *,
    base_url: str = "",
    audio_extensions: list[str] | None = None,
    max_items: int = 256,
) -> list[dict[str, Any]]:
    """Parse an M3U/IPTV `#EXTM3U` text block into track dictionaries (returns [] for HLS manifests)."""
    from .server_lists import is_hls_media_manifest, parse_m3u_catalog

    if is_hls_media_manifest(text):
        return []
    entries = parse_m3u_catalog(
        text,
        audio_extensions=audio_extensions,
        max_items=max(1, min(int(max_items), 256)),
        allow_live_schemes=True,
        base_url=base_url,
    )
    return [
        {
            "url": entry.url,
            "title": entry.title,
            "artist": entry.subtitle,
            "duration": round(float(entry.duration or 0.0), 2),
            "mediaType": entry.mediaType or "live",
            "thumbnailUrl": entry.thumbnailUrl,
        }
        for entry in entries
    ]


def detect_media_type_from_url(
    url: str, audio_extensions: list[str] | None = None
) -> MediaType | None:
    if is_live_protocol_url(url):
        return "live"
    path = urlparse((url or "").strip()).path.lower()
    exts = tuple(audio_extensions or DEFAULT_AUDIO_EXTENSIONS)
    if any(path.endswith(ext) for ext in exts):
        return "audio"
    if path.endswith(".m3u8") or is_mpegts_url(url) or is_dash_url(url):
        return "live"
    if any(path.endswith(ext) for ext in EXTENDED_VIDEO_EXTENSIONS):
        return "video"
    return None


def is_direct_media_url(url: str, audio_extensions: list[str] | None = None) -> bool:
    return detect_media_type_from_url(url, audio_extensions) is not None


_TWITCH_NON_LIVE_PREFIXES: tuple[str, ...] = (
    "/videos/",
    "/clip/",
    "/collections/",
    "/directory",
    "/search",
    "/settings",
    "/downloads",
)
_TWITCH_NON_LIVE_EXACT: frozenset[str] = frozenset(
    {"", "/videos", "/clip", "/clips", "/collections"}
)
_TWITCH_HOSTS: frozenset[str] = frozenset(
    {"twitch.tv", "www.twitch.tv", "m.twitch.tv", "clips.twitch.tv"}
)
_SOUNDCLOUD_HOSTS: frozenset[str] = frozenset(
    {"soundcloud.com", "www.soundcloud.com", "m.soundcloud.com", "on.soundcloud.com"}
)


def is_soundcloud_url(url: str) -> bool:
    """Return True for canonical, mobile, and short SoundCloud URLs."""
    parsed = urlparse((url or "").strip())
    host = (parsed.hostname or "").lower().rstrip(".")
    return host in _SOUNDCLOUD_HOSTS


def is_twitch_url(url: str) -> bool:
    """Return True for Twitch web/clip/CDN URLs."""
    parsed = urlparse((url or "").strip())
    host = (parsed.hostname or "").lower().rstrip(".")
    return host in _TWITCH_HOSTS or host == "ttvnw.net" or host.endswith(".ttvnw.net")


def infer_media_type_hint(
    url: str, audio_extensions: list[str] | None = None
) -> MediaType:
    """Infer a catalog/room MediaType hint from platform URLs without bypassing yt-dlp.

    Unlike `detect_media_type_from_url()`, this classifies platform livestream URLs
    (Twitch channels, Kick channels, YouTube Live) as `"live"` and SoundCloud URLs
    as `"audio"` while keeping VODs/clips as `"video"`.
    """
    if is_live_protocol_url(url) or is_mpegts_url(url):
        return "live"
    parsed = urlparse((url or "").strip())
    host = (parsed.hostname or "").lower().rstrip(".")
    path = (parsed.path or "").lower()
    norm_path = path.rstrip("/")

    if host in _SOUNDCLOUD_HOSTS or host == "bandcamp.com" or host.endswith(".bandcamp.com") or host == "mixcloud.com" or host.endswith(".mixcloud.com"):
        return "audio"

    if host == "clips.twitch.tv":
        return "video"
    if host in ("twitch.tv", "www.twitch.tv", "m.twitch.tv"):
        if (
            norm_path in _TWITCH_NON_LIVE_EXACT
            or path.startswith(_TWITCH_NON_LIVE_PREFIXES)
            or "/clip/" in path
            or "/video/" in path
            or "/videos/" in path
            or norm_path.endswith("/videos")
            or norm_path.endswith("/clips")
        ):
            return "video"
        return "live"

    if host in ("kick.com", "www.kick.com"):
        if (
            not norm_path
            or path.startswith(("/video/", "/clip/", "/videos/", "/clips/", "/categories"))
            or norm_path in ("/video", "/clip", "/videos", "/clips")
            or "/video/" in path
            or "/clip/" in path
        ):
            return "video"
        return "live"

    if host == "youtube.com" or host.endswith(".youtube.com"):
        if path.startswith("/live/") or (norm_path.endswith("/live") and len(norm_path) > len("/live")):
            return "live"

    if host in ("vimeo.com", "www.vimeo.com", "player.vimeo.com"):
        if "/event/" in path or path.startswith("/live/"):
            return "live"
        return "video"

    if host == "live.bilibili.com":
        return "live"
    if host in ("bilibili.com", "www.bilibili.com", "m.bilibili.com", "b23.tv"):
        return "video"

    if host == "live.nicovideo.jp":
        return "live"
    if host in ("nicovideo.jp", "www.nicovideo.jp", "sp.nicovideo.jp", "nico.ms"):
        return "video"

    if _PEERTUBE_WATCH_RE.match(parsed.path or ""):
        return "video"

    return detect_media_type_from_url(url, audio_extensions) or "video"


def ytdlp_js_runtime_args() -> list[str]:
    """Return yt-dlp CLI flags enabling JS challenge runtimes (Deno & Node.js) + EJS solver."""
    return [
        "--js-runtimes",
        "deno",
        "--js-runtimes",
        "node",
        "--remote-components",
        "ejs:github",
    ]


def _has_codec(val: Any) -> bool:
    s = str(val or "").strip().lower()
    return bool(s) and s != "none"


def _is_hls_format(fmt: dict[str, Any], url: str) -> bool:
    proto = str(fmt.get("protocol") or "").lower()
    low_url = (url or "").lower()
    return "m3u8" in proto or ".m3u8" in low_url or "/hls_variant/" in low_url or "/hls_playlist/" in low_url


def _is_format_unavailable_error(exc: ExtractionError) -> bool:
    haystack = f"{exc}\n{exc.stderr}".lower()
    return "requested format is not available" in haystack


def _needs_generic_impersonate_retry(exc: ExtractionError) -> bool:
    """Return True when yt-dlp failed with a Cloudflare 403 suggesting generic:impersonate."""
    haystack = f"{exc}\n{exc.stderr}".lower()
    return "generic:impersonate" in haystack or ("cloudflare" in haystack and "403" in haystack)


_COOKIE_ATTR_NAMES: frozenset[str] = frozenset(
    {"domain", "path", "secure", "expires", "max-age", "version", "samesite", "httponly"}
)


def _cookie_path_matches(target_path: str, cookie_path: str) -> bool:
    cpath = (cookie_path or "/").strip()
    if not cpath or cpath == "/":
        return True
    tpath = target_path or "/"
    if tpath == cpath:
        return True
    if cpath.endswith("/"):
        return tpath.startswith(cpath)
    return tpath.startswith(cpath + "/")


def _extract_scoped_cookie_header(
    raw_cookies: str,
    target_url: str,
    *,
    max_len: int = 2048,
) -> str:
    """Parse yt-dlp's Set-Cookie-style `cookies` field and emit only pairs scoped to `target_url`."""
    if not isinstance(raw_cookies, str) or not raw_cookies.strip() or not target_url:
        return ""
    limit = max(0, int(max_len))
    if limit == 0:
        return ""

    parsed = urlparse((target_url or "").strip())
    target_scheme = (parsed.scheme or "").lower()
    target_host = (parsed.hostname or "").lower().rstrip(".")
    target_path = parsed.path or "/"
    if target_scheme not in ("http", "https") or not target_host:
        return ""

    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for part in raw_cookies.split(";"):
        token = part.strip(" ")
        if not token:
            continue
        has_ctrl = any(ord(ch) < 32 or ord(ch) == 127 for ch in token)

        if "=" in token:
            raw_k, raw_v = token.split("=", 1)
            k = raw_k.strip(" ")
            k_low = k.lower()
            v = raw_v.strip(" ")
            if k_low in _COOKIE_ATTR_NAMES:
                if current is not None:
                    if has_ctrl:
                        current["invalid"] = True
                    elif k_low == "domain":
                        current["domain"] = v.lower()
                    elif k_low == "path":
                        current["path"] = v or "/"
                    elif k_low == "secure":
                        current["secure"] = True
                continue

            invalid = has_ctrl or not k or any(ch.isspace() for ch in k)
            current = {
                "name": k,
                "value": v,
                "domain": None,
                "path": "/",
                "secure": False,
                "invalid": invalid,
            }
            entries.append(current)
        else:
            flag_low = token.lower()
            if current is not None:
                if has_ctrl:
                    current["invalid"] = True
                elif flag_low == "secure":
                    current["secure"] = True

    emitted: list[str] = []
    cur_len = 0
    for entry in entries:
        if entry["invalid"]:
            continue
        if entry["secure"] and target_scheme != "https":
            continue
        raw_dom = entry["domain"]
        if raw_dom is not None:
            dom = raw_dom.strip().lower().lstrip(".").rstrip(".")
            if not dom or not (target_host == dom or target_host.endswith("." + dom)):
                continue
        if not _cookie_path_matches(target_path, entry["path"]):
            continue

        pair = f"{entry['name']}={entry['value']}"
        add_len = len(pair) + (2 if emitted else 0)
        if cur_len + add_len > limit:
            break
        emitted.append(pair)
        cur_len += add_len

    return "; ".join(emitted)


def _attach_scoped_cookies(
    headers: dict[str, str],
    target_url: str,
    *raw_cookie_sources: Any,
) -> dict[str, str]:
    """Attach a domain-scoped Cookie header from yt-dlp `cookies` fields when not already present."""
    if not target_url:
        return headers
    if any(k.lower() == "cookie" and v.strip() for k, v in headers.items()):
        return headers
    for raw in raw_cookie_sources:
        if isinstance(raw, str) and raw.strip():
            cookie_hdr = _extract_scoped_cookie_header(raw, target_url)
            if cookie_hdr:
                merged = dict(headers)
                merged["Cookie"] = cookie_hdr
                return merged
    return headers


_NON_CACHEABLE_NEGATIVE_PATTERNS: tuple[str, ...] = (
    "timed out",
    "timeout",
    "failed to launch",
    "service unavailable",
    "temporarily unavailable",
    "http error 500",
    "http error 502",
    "http error 503",
    "http error 504",
    "http error 429",
    "too many requests",
    "connection reset",
    "connection refused",
    "network is unreachable",
    "temporary failure",
    "remote end closed",
)
_PERMANENT_NEGATIVE_PATTERNS: tuple[str, ...] = (
    "offline",
    "private video",
    "unavailable",
    "removed",
    "geo",
    "copyright",
    "bot check",
    "sign in to confirm",
    "unsupported url",
    "no video formats found",
    "cloudflare anti-bot",
    "got http error 403 caused by cloudflare",
)
_PERMANENT_HTTP_STATUS_RE = re.compile(r"\b(?:404|410)\b")
_GEO_WORD_RE = re.compile(r"\bgeo\b")


def classify_user_media_error(
    *,
    error_text: str = "",
    status_code: int = 0,
    upstream_status: int = 0,
) -> tuple[str, str]:
    """Classify a media extraction/proxy error into a privacy-safe `(reason_code, short_english_fallback)` pair."""
    blob = str(error_text or "").lower()
    st = int(status_code or 0)
    up = int(upstream_status or 0)

    if (
        "cloudflare" in blob
        or "turnstile" in blob
        or "generic:impersonate" in blob
        or "cdn-cgi/challenge" in blob
    ):
        return (
            "CLOUDFLARE_BLOCKED",
            "Source site blocked playback with a Cloudflare security challenge.",
        )

    if (
        "unsupported url" in blob
        or "no video formats found" in blob
        or "no playable stream" in blob
    ):
        return (
            "UNSUPPORTED_URL",
            "This webpage has no public playable video stream or is DRM-protected.",
        )

    if (
        "sign in to confirm" in blob
        or "not a bot" in blob
        or "bot check" in blob
        or "po token" in blob
        or "captcha" in blob
        or "recaptcha" in blob
        or "hcaptcha" in blob
    ):
        return (
            "BOT_CHECK",
            "Source platform requested sign-in or anti-bot verification.",
        )

    if (
        "not currently live" in blob
        or "is offline" in blob
        or "currently offline" in blob
        or "live event will begin" in blob
        or "live stream recording is not available" in blob
        or "offline" in blob
    ):
        return (
            "OFFLINE",
            "This livestream or channel is currently offline.",
        )

    if (
        "geo-blocked" in blob
        or "geo-restricted" in blob
        or "geo blocked" in blob
        or "geo restricted" in blob
        or "not available in your country" in blob
        or "not made this video available in your country" in blob
        or "blocked it in your country" in blob
        or "copyright" in blob
        or "dmca" in blob
        or _GEO_WORD_RE.search(blob) is not None
    ):
        return (
            "GEO_BLOCKED",
            "This media is geo-restricted or copyright-blocked in the server's region.",
        )

    is_transient_unavail = "service unavailable" in blob or "temporarily unavailable" in blob
    if (
        up in (404, 410)
        or st in (404, 410)
        or "private video" in blob
        or "this video is private" in blob
        or "members-only" in blob
        or "has been removed" in blob
        or "video removed" in blob
        or "no longer available" in blob
        or "deleted" in blob
        or "does not exist" in blob
        or "http error 404" in blob
        or "http 404" in blob
        or "status 404" in blob
        or "http error 410" in blob
        or "http 410" in blob
        or "status 410" in blob
        or ("unavailable" in blob and not is_transient_unavail)
    ):
        return (
            "PRIVATE_OR_UNAVAILABLE",
            "This media is private, removed, or no longer available.",
        )

    if "use --cookies" in blob or "cookies-from-browser" in blob:
        return (
            "BOT_CHECK",
            "Source platform requested sign-in or anti-bot verification.",
        )

    if (
        "mid-stream" in blob
        or "midstream" in blob
        or "remoteprotocolerror" in blob
        or "peer closed" in blob
        or "connection reset" in blob
        or "incomplete read" in blob
        or "shorter than content-length" in blob
        or "range resume" in blob
    ):
        return (
            "MIDSTREAM_DROP",
            "The upstream server closed the stream connection unexpectedly.",
        )

    if (
        st == 504
        or up == 504
        or "timed out" in blob
        or "timeout" in blob
        or "readtimeout" in blob
        or "connecttimeout" in blob
    ):
        return (
            "TIMEOUT",
            "The source server took too long to respond and timed out.",
        )

    if (
        up == 429
        or st == 429
        or "http error 429" in blob
        or "http 429" in blob
        or "status 429" in blob
        or "too many requests" in blob
        or "rate limit" in blob
        or "rate-limit" in blob
    ):
        return (
            "UPSTREAM_RATE_LIMITED",
            "The source server is temporarily rate-limiting requests (HTTP 429).",
        )

    if (
        up == 401
        or st == 401
        or "http error 401" in blob
        or "http 401" in blob
        or "status 401" in blob
        or "unauthorized" in blob
        or "login required" in blob
        or "authentication required" in blob
        or "sign in required" in blob
    ):
        return (
            "UPSTREAM_AUTH_REQUIRED",
            "The source server requires login or authentication (HTTP 401).",
        )

    if (
        up == 403
        or st == 403
        or "http error 403" in blob
        or "http 403" in blob
        or "status 403" in blob
        or "403 forbidden" in blob
        or "access denied" in blob
        or "forbidden" in blob
    ):
        return (
            "UPSTREAM_FORBIDDEN",
            "The source server denied access to this stream (HTTP 403).",
        )

    return (
        "EXTRACTION_FAILED",
        "Could not extract a playable media stream from this link.",
    )


def _is_cacheable_negative_error(exc: ExtractionError) -> bool:
    """Return True ONLY for deterministic permanent errors; never cache timeouts or transient errors."""
    haystack = f"{exc}\n{exc.stderr}".lower()
    if any(pat in haystack for pat in _NON_CACHEABLE_NEGATIVE_PATTERNS):
        return False
    if any(pat in haystack for pat in _PERMANENT_NEGATIVE_PATTERNS):
        return True
    return _PERMANENT_HTTP_STATUS_RE.search(haystack) is not None


def _extract_available_at(info: dict[str, Any], stream_url: str) -> float:
    """Return the Unix epoch `available_at` timestamp for the selected stream, or 0.0."""
    target = (stream_url or "").strip()

    def _valid_ts(val: Any) -> float:
        if isinstance(val, (int, float)) and not isinstance(val, bool) and val > 0:
            return float(val)
        return 0.0

    for list_key in ("requested_downloads", "requested_formats", "formats"):
        entries = info.get(list_key)
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            if (
                str(entry.get("url") or "").strip() == target
                or str(entry.get("manifest_url") or "").strip() == target
            ):
                ts = _valid_ts(entry.get("available_at"))
                if ts > 0.0:
                    return ts

    if (
        str(info.get("url") or "").strip() == target
        or str(info.get("manifest_url") or "").strip() == target
        or not info.get("formats")
    ):
        return _valid_ts(info.get("available_at"))
    return 0.0


def _select_fallback_stream(
    info: dict[str, Any],
    platform: Platform,
    settings: ServerSettings,
    *,
    audio_only: bool,
    source_url: str = "",
) -> tuple[str, str, dict[str, str], bool]:
    """Select the best playable stream URL from a full `yt-dlp -J` metadata payload.

    Returns `(stream_url, content_type, http_headers, is_audio_only_stream)`.
    """
    require_https = platform in ("android", "ios")
    max_height = settings.maxVideoHeightMobile if require_https else settings.maxVideoHeightPc
    is_twitch = is_twitch_url(source_url) or is_twitch_url(
        str(info.get("webpage_url") or info.get("original_url") or "")
    )

    def _url_ok(raw: Any) -> str:
        u = str(raw or "").strip()
        if not u:
            return ""
        low = u.lower()
        if require_https:
            return u if low.startswith("https://") else ""
        return u if low.startswith(("http://", "https://")) else ""

    def _headers_for(fmt: dict[str, Any] | None, target_url: str = "") -> dict[str, str]:
        raw = (fmt.get("http_headers") if fmt else None) or info.get("http_headers") or {}
        hdrs = {str(k): str(v) for k, v in raw.items()} if isinstance(raw, dict) else {}
        return _attach_scoped_cookies(
            hdrs,
            target_url,
            fmt.get("cookies") if fmt else None,
            info.get("cookies"),
        )

    def _height(fmt: dict[str, Any]) -> int:
        h = fmt.get("height")
        return int(h) if isinstance(h, (int, float)) and h > 0 else 0

    def _fps(fmt: dict[str, Any]) -> float:
        fps_val = fmt.get("fps")
        return float(fps_val) if isinstance(fps_val, (int, float)) and fps_val > 0 else 0.0

    def _bitrate(fmt: dict[str, Any]) -> float:
        for key in ("abr", "tbr", "vbr"):
            val = fmt.get(key)
            if isinstance(val, (int, float)) and val > 0:
                return float(val)
        return 0.0

    formats = [f for f in (info.get("formats") or []) if isinstance(f, dict)]

    if audio_only:
        audio_candidates: list[tuple[tuple[int, int, int, int, int, float], dict[str, Any], str]] = []
        for fmt in formats:
            url = _url_ok(fmt.get("url"))
            if not url or not _has_codec(fmt.get("acodec")):
                continue
            ext = str(fmt.get("ext") or "").lower()
            is_audio_pure = 1 if not _has_codec(fmt.get("vcodec")) else 0
            is_https = 1 if url.lower().startswith("https://") else 0
            is_direct = 0 if _is_hls_format(fmt, url) else 1
            if ext in ("m4a", "mp3"):
                ext_rank = 3
            elif ext in ("mp4", "aac"):
                ext_rank = 2
            elif ext == "opus":
                ext_rank = 1
            else:
                ext_rank = 0
            acodec = str(fmt.get("acodec") or "").lower()
            is_aac = 1 if acodec.startswith("mp4a") else 0
            score = (is_https, is_audio_pure, is_direct, ext_rank, is_aac, _bitrate(fmt))
            audio_candidates.append((score, fmt, url))

        if audio_candidates:
            audio_candidates.sort(key=lambda item: item[0], reverse=True)
            _, best_fmt, best_url = audio_candidates[0]
            ext = str(best_fmt.get("ext") or "").lower()
            if _is_hls_format(best_fmt, best_url):
                ct = "application/vnd.apple.mpegurl"
            elif ext in ("m4a", "mp4"):
                ct = "audio/mp4"
            else:
                ct = "audio/mpeg"
            return best_url, ct, _headers_for(best_fmt, best_url), True

        top_manifest = _url_ok(info.get("manifest_url"))
        if top_manifest:
            return top_manifest, "application/vnd.apple.mpegurl", _headers_for(None, top_manifest), True
        for fmt in formats:
            m_url = _url_ok(fmt.get("manifest_url"))
            if m_url:
                return m_url, "application/vnd.apple.mpegurl", _headers_for(fmt, m_url), True
        top_url = _url_ok(info.get("url"))
        if top_url:
            ext = str(info.get("ext") or "").lower()
            ct = "audio/mp4" if ext in ("m4a", "mp4") else "audio/mpeg"
            return top_url, ct, _headers_for(None, top_url), True
        raise ExtractionError("No playable stream URL found for target platform.")

    # Optional adaptive master HLS playlist for Twitch when explicitly enabled
    if is_twitch and settings.twitchPreferMasterHls:
        master_manifest = _url_ok(info.get("manifest_url"))
        master_fmt: dict[str, Any] | None = None
        if not master_manifest:
            for fmt in formats:
                cand_m = _url_ok(fmt.get("manifest_url"))
                if cand_m:
                    master_manifest = cand_m
                    master_fmt = fmt
                    break
        if master_manifest:
            return master_manifest, "application/vnd.apple.mpegurl", _headers_for(master_fmt, master_manifest), False

    # 1. Best muxed (vcodec != none AND acodec != none) HTTPS format, preferring avc1 + mp4a within max_height
    muxed_candidates: list[tuple[tuple[int, int, int, int, int, int, float, float], dict[str, Any], str]] = []
    for fmt in formats:
        url = _url_ok(fmt.get("url"))
        if not url:
            continue
        if not (_has_codec(fmt.get("vcodec")) and _has_codec(fmt.get("acodec"))):
            continue
        vcodec = str(fmt.get("vcodec") or "").lower()
        acodec = str(fmt.get("acodec") or "").lower()
        ext = str(fmt.get("ext") or "").lower()
        h = _height(fmt)
        within_height = 1 if (h == 0 or h <= max_height) else 0
        is_https = 1 if url.lower().startswith("https://") else 0
        is_h264_aac = 1 if (vcodec.startswith("avc1") and acodec.startswith("mp4a")) else 0
        is_mp4 = 1 if ext == "mp4" else 0
        is_direct = 0 if _is_hls_format(fmt, url) else 1
        height_rank = h if within_height else -h
        score = (within_height, is_https, is_h264_aac, is_mp4, is_direct, height_rank, _fps(fmt), _bitrate(fmt))
        muxed_candidates.append((score, fmt, url))

    if muxed_candidates:
        muxed_candidates.sort(key=lambda item: item[0], reverse=True)
        _, best_fmt, best_url = muxed_candidates[0]
        ct = "application/vnd.apple.mpegurl" if _is_hls_format(best_fmt, best_url) else "video/mp4"
        return best_url, ct, _headers_for(best_fmt, best_url), False

    # 2. HLS master manifest_url (contains both audio + adaptive video variants)
    top_manifest = _url_ok(info.get("manifest_url"))
    if top_manifest:
        return top_manifest, "application/vnd.apple.mpegurl", _headers_for(None, top_manifest), False

    hls_candidates: list[tuple[tuple[int, int, int, int, int, float], dict[str, Any], str]] = []
    for fmt in formats:
        m_url = _url_ok(fmt.get("manifest_url"))
        if not m_url:
            continue
        vcodec = str(fmt.get("vcodec") or "").lower()
        has_video = 1 if _has_codec(vcodec) else 0
        if is_twitch and not has_video:
            continue
        h = _height(fmt)
        within_height = 1 if (h == 0 or h <= max_height) else 0
        is_https = 1 if m_url.lower().startswith("https://") else 0
        is_h264 = 1 if vcodec.startswith("avc1") else 0
        height_rank = h if within_height else -h
        hls_candidates.append(((has_video, is_https, within_height, is_h264, height_rank, _bitrate(fmt)), fmt, m_url))

    if hls_candidates:
        hls_candidates.sort(key=lambda item: item[0], reverse=True)
        _, best_fmt, best_manifest = hls_candidates[0]
        return best_manifest, "application/vnd.apple.mpegurl", _headers_for(best_fmt, best_manifest), False

    # 3. Last resort: top-level url or requested_formats[0]
    top_url = _url_ok(info.get("url"))
    top_fmt: dict[str, Any] | None = None
    if not top_url and isinstance(info.get("requested_formats"), list) and info["requested_formats"]:
        first_rf = info["requested_formats"][0]
        if isinstance(first_rf, dict):
            top_url = _url_ok(first_rf.get("url"))
            if top_url:
                top_fmt = first_rf
    if top_url:
        is_audio = str(info.get("vcodec") or "").lower() == "none"
        if is_audio:
            ext = str(info.get("ext") or "").lower()
            ct = "audio/mp4" if ext in ("m4a", "mp4") else "audio/mpeg"
        elif _is_hls_format(info, top_url):
            ct = "application/vnd.apple.mpegurl"
        else:
            ct = "video/mp4"
        return top_url, ct, _headers_for(top_fmt, top_url), is_audio

    raise ExtractionError("No playable stream URL found for target platform.")


def select_format_expression(
    platform: Platform,
    *,
    audio_only: bool,
    max_height_pc: int = 1080,
    max_height_mobile: int = 720,
    source_url: str = "",
) -> str:
    """Return a VRChat-compatible yt-dlp format selector for the target platform.

    Note: yt-dlp reports HLS streams with protocol='m3u8' or 'm3u8_native' (never starting
    with 'https'), so HLS rules match `[protocol*=m3u8][url^=https]` and Python enforces
    HTTPS on the extracted stream URL for Android/Quest and iOS.
    """
    if audio_only:
        if platform in ("android", "ios"):
            return (
                "bestaudio[protocol^=http][url^=https][ext=mp3]/"
                "bestaudio[protocol^=http][url^=https][ext=m4a]/"
                "bestaudio[url^=https][ext=mp3]/"
                "bestaudio[url^=https][ext=m4a]/"
                "bestaudio[url^=https]/bestaudio"
            )
        return (
            "bestaudio[protocol^=http][ext=mp3]/"
            "bestaudio[protocol^=http][ext=m4a]/"
            "bestaudio[ext=mp3]/bestaudio[ext=m4a]/bestaudio[ext=opus]/bestaudio"
        )

    if is_twitch_url(source_url):
        if platform in ("android", "ios"):
            return (
                f"best[protocol*=m3u8][url^=https][vcodec^=avc1][acodec!=none][height<={max_height_mobile}]/"
                f"best[protocol*=m3u8][url^=https][vcodec!=none][acodec!=none][height<={max_height_mobile}]/"
                f"best[url^=https][vcodec^=avc1][acodec!=none][height<={max_height_mobile}]/"
                f"best[protocol*=m3u8][url^=https][vcodec^=avc1][acodec!=none]/"
                f"best[protocol*=m3u8][url^=https][vcodec!=none]/"
                f"best[url^=https][vcodec!=none]"
            )
        return (
            f"best[protocol*=m3u8][vcodec^=avc1][acodec^=mp4a][height<={max_height_pc}]/"
            f"best[protocol*=m3u8][vcodec^=avc1][acodec!=none][height<={max_height_pc}]/"
            f"best[vcodec^=avc1][acodec^=mp4a][height<={max_height_pc}]/"
            f"best[protocol*=m3u8][vcodec!=none][acodec!=none][height<={max_height_pc}]/"
            f"best[protocol*=m3u8][vcodec^=avc1][acodec!=none]/"
            f"best[vcodec!=none][acodec!=none]/"
            f"best[vcodec!=none]"
        )

    if platform == "android":
        return (
            f"best[url^=https][vcodec^=avc1][acodec^=mp4a][height<={max_height_mobile}]/"
            f"best[url^=https][ext=mp4][acodec!=none][vcodec!=none][height<={max_height_mobile}]/"
            f"best[protocol*=m3u8][url^=https][height<={max_height_mobile}]/"
            f"best[protocol*=m3u8][url^=https][vcodec^=avc1][acodec!=none]/"
            f"best[protocol*=m3u8][url^=https]/"
            f"best[url^=https][height<={max_height_mobile}]/best[url^=https]"
        )
    if platform == "ios":
        return (
            f"best[url^=https][vcodec^=avc1][acodec^=mp4a][height<={max_height_mobile}]/"
            f"best[protocol*=m3u8][url^=https][height<={max_height_mobile}]/"
            f"best[protocol*=m3u8][url^=https][vcodec^=avc1][acodec!=none]/"
            f"best[protocol*=m3u8][url^=https]/"
            f"best[url^=https][ext=mp4][height<={max_height_mobile}]/best[url^=https]"
        )
    return (
        f"best[vcodec^=avc1][acodec^=mp4a][height<={max_height_pc}]/"
        f"best[ext=mp4][acodec!=none][vcodec!=none][height<={max_height_pc}]/"
        f"best[protocol*=m3u8][height<={max_height_pc}]/"
        f"best[height<={max_height_pc}]/best"
    )


_SNAPSHOT_STRIP_HEADERS: frozenset[str] = frozenset(
    {"cookie", "x-emby-token", "x-plex-token", "authorization"}
)


def _sanitize_snapshot_headers(headers: Any) -> dict[str, str]:
    """Strip sensitive auth/cookie headers and control chars before persisting resolver snapshots."""
    if not isinstance(headers, dict):
        return {}
    clean: dict[str, str] = {}
    for raw_k, raw_v in headers.items():
        if not isinstance(raw_k, str) or not isinstance(raw_v, str):
            continue
        k = raw_k.strip()
        if not k or k.lower() in _SNAPSHOT_STRIP_HEADERS:
            continue
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in k):
            continue
        v = raw_v.strip()
        if not v or any(ord(ch) < 32 or ord(ch) == 127 for ch in v):
            continue
        clean[k[:64]] = v[:512]
    return clean


class MediaResolver:
    """Resolves media URLs & playlists via yt-dlp with bounded LRU TTL cache,
    singleflight task deduplication, and bounded subprocess concurrency."""

    def __init__(
        self,
        updater: YtdlpUpdater,
        *,
        dns_resolver: DnsResolver | None = None,
        resolve_dns: bool = True,
        max_cache_entries: int = MAX_CACHE_ENTRIES,
        max_concurrent_extractions: int = MAX_CONCURRENT_EXTRACTIONS,
        negative_cache_ttl_seconds: float = DEFAULT_NEGATIVE_CACHE_TTL_SECONDS,
        max_negative_cache_entries: int = MAX_NEGATIVE_CACHE_ENTRIES,
        http_client: httpx.AsyncClient | None = None,
        data_dir: Path | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.updater = updater
        self._dns_resolver = dns_resolver
        self._resolve_dns = resolve_dns
        self._max_cache_entries = max(16, max_cache_entries)
        self._negative_cache_ttl_seconds = max(0.0, float(negative_cache_ttl_seconds))
        self._max_negative_cache_entries = max(16, int(max_negative_cache_entries))
        self._http_client = http_client
        self._data_dir = data_dir
        self._clock = clock
        self._cache: OrderedDict[tuple[str, Platform, bool], ResolvedStream] = OrderedDict()
        self._neg_cache: OrderedDict[tuple[str, Platform, bool], tuple[float, str, str]] = OrderedDict()
        self.negative_cache_hits: int = 0
        self._inflight: dict[tuple[str, Platform, bool], asyncio.Task[ResolvedStream]] = {}
        self._inflight_by_url: dict[str, asyncio.Task[ResolvedStream]] = {}
        self._inflight_tasks: set[asyncio.Task[ResolvedStream]] = set()
        self._swr_keys: set[tuple[str, Platform, bool]] = set()
        self._swr_tasks: set[asyncio.Task[None]] = set()
        self._semaphore = asyncio.Semaphore(max(1, max_concurrent_extractions))
        self._sb_cache: OrderedDict[str, tuple[float, list[list[float]]]] = OrderedDict()

    def set_data_dir(self, data_dir: Path | None) -> None:
        self._data_dir = data_dir

    def cookies_file_path(self) -> Path | None:
        if self._data_dir is None:
            return None
        return self._data_dir / "ytdlp-cookies.txt"

    def has_valid_cookies(self) -> bool:
        path = self.cookies_file_path()
        if path is None:
            return False
        try:
            return path.is_file() and path.stat().st_size > 0
        except OSError:
            return False

    def build_auth_args(self, settings: ServerSettings) -> list[str]:
        """Build optional yt-dlp cookies, proxy, and PO-Token provider CLI flags."""
        args: list[str] = []
        cookies_path = self.cookies_file_path()
        if cookies_path is not None:
            try:
                if cookies_path.is_file() and cookies_path.stat().st_size > 0:
                    args.extend(["--cookies", str(cookies_path)])
            except OSError:
                pass
        proxy_url = (settings.ytdlpProxyUrl or "").strip()
        if proxy_url:
            args.extend(["--proxy", proxy_url])
        po_url = (settings.ytdlpPoTokenProviderUrl or "").strip()
        if po_url:
            args.extend(["--extractor-args", f"youtubepot-bgutilhttp:base_url={po_url}"])
        return args

    def set_http_client(self, client: httpx.AsyncClient | None) -> None:
        self._http_client = client

    def clear_cache(self) -> None:
        self._cache.clear()
        self._neg_cache.clear()

    def has_fresh_cache(
        self,
        source_url: str,
        platform: Platform,
        audio_only: bool = False,
    ) -> bool:
        """Return True if a non-expired resolved stream entry is already cached."""
        clean_url = (source_url or "").strip()
        if not clean_url:
            return False
        key = (clean_url, platform, bool(audio_only))
        cached = self._cache.get(key)
        return cached is not None and cached.expires_at > time.monotonic()

    def peek_fresh_cache(
        self,
        source_url: str,
        platform: Platform,
        audio_only: bool = False,
    ) -> ResolvedStream | None:
        """Return a non-expired cached ResolvedStream without triggering SWR or extraction."""
        clean_url = (source_url or "").strip()
        if not clean_url:
            return None
        key = (clean_url, platform, bool(audio_only))
        cached = self._cache.get(key)
        if cached is not None and cached.expires_at > time.monotonic():
            return cached
        return None

    async def shutdown(self) -> None:
        """Cancel any still-running extraction & SWR background tasks cleanly on server shutdown."""
        pending: list[asyncio.Task[Any]] = [*self._inflight_tasks, *self._swr_tasks]
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        self._inflight_tasks.clear()
        self._inflight.clear()
        self._inflight_by_url.clear()
        self._swr_tasks.clear()
        self._swr_keys.clear()

    def evict_cache(
        self,
        source_url: str,
        platform: Platform,
        audio_only: bool = False,
    ) -> bool:
        """Evict a single cached extraction entry (and any negative cooldown) so URLs can be re-resolved."""
        key = ((source_url or "").strip(), platform, bool(audio_only))
        removed_pos = self._cache.pop(key, None) is not None
        removed_neg = self._neg_cache.pop(key, None) is not None
        return removed_pos or removed_neg

    def clear_negative_cache(self) -> int:
        """Clear all negative-cache entries and return the count of cleared entries."""
        count = len(self._neg_cache)
        self._neg_cache.clear()
        return count

    def clear_negative_cache_entry(self, source_url: str) -> int:
        """Remove all negative-cache entries matching `source_url` across platforms and modes."""
        clean_url = (source_url or "").strip()
        if not clean_url:
            return 0
        matching = [key for key in self._neg_cache if key[0] == clean_url]
        for key in matching:
            self._neg_cache.pop(key, None)
        return len(matching)

    def export_snapshot(self, *, wall_clock: Callable[[], float] = time.time) -> dict[str, Any]:
        """Serialize active non-expired positive resolver cache entries without cookies or media tokens."""
        now_mono = self._clock()
        self._prune_cache(now_mono)
        items: list[dict[str, Any]] = []
        for (source_url, platform, audio_only), rs in self._cache.items():
            rem = rs.expires_at - now_mono
            if rem <= 0.5:
                continue
            safe_headers = _sanitize_snapshot_headers(rs.http_headers)
            chapters_out = [
                {"t": round(float(c.t), 2), "title": sanitize_text(str(c.title or ""), 120)}
                for c in (rs.chapters or ())[:MAX_CHAPTERS_PER_TRACK]
                if getattr(c, "title", "")
            ]
            items.append(
                {
                    "sourceUrl": source_url,
                    "platform": platform,
                    "audioOnly": bool(audio_only),
                    "streamUrl": rs.stream_url,
                    "mediaType": rs.media_type,
                    "contentType": rs.content_type,
                    "isLive": bool(rs.is_live),
                    "title": rs.title,
                    "remainingTtlSeconds": round(rem, 3),
                    "ttlSeconds": round(max(rem, float(rs.ttl_seconds or rem)), 3),
                    "httpHeaders": safe_headers,
                    "thumbnailUrl": rs.thumbnail_url,
                    "hasSubtitles": bool(rs.has_subtitles),
                    "chapters": chapters_out,
                    "availableAt": float(rs.available_at or 0.0),
                    "duration": round(max(0.0, float(rs.duration or 0.0)), 2),
                }
            )
        return {
            "version": 1,
            "savedAtUnix": float(wall_clock()),
            "entries": items,
        }

    def import_snapshot(
        self,
        payload: dict[str, Any],
        *,
        wall_clock: Callable[[], float] = time.time,
    ) -> int:
        """Restore non-expired positive resolver entries from a snapshot, deducting offline downtime."""
        if not isinstance(payload, dict) or payload.get("version") != 1:
            return 0
        raw_entries = payload.get("entries")
        if not isinstance(raw_entries, list):
            return 0
        try:
            saved_at = float(payload.get("savedAtUnix", 0.0))
        except (TypeError, ValueError):
            saved_at = 0.0
        elapsed = max(0.0, float(wall_clock()) - saved_at) if saved_at > 0.0 else 0.0
        now_mono = self._clock()
        self._prune_cache(now_mono)
        restored = 0
        for raw in raw_entries:
            if not isinstance(raw, dict):
                continue
            source_url = str(raw.get("sourceUrl") or "").strip()
            stream_url = str(raw.get("streamUrl") or "").strip()
            platform = str(raw.get("platform") or "").strip().lower()
            audio_only = bool(raw.get("audioOnly", False))
            media_type = str(raw.get("mediaType") or "video").strip().lower()
            if (
                not source_url
                or not stream_url
                or len(source_url) > 2048
                or len(stream_url) > 2048
                or any(ord(ch) < 32 or ch.isspace() for ch in source_url)
                or any(ord(ch) < 32 or ch.isspace() for ch in stream_url)
                or platform not in ("pc", "android", "ios")
                or media_type not in ("video", "audio", "live")
            ):
                continue
            src_parsed = urlparse(source_url)
            stm_parsed = urlparse(stream_url)
            if src_parsed.scheme.lower() not in ("http", "https") or not src_parsed.hostname:
                continue
            if stm_parsed.scheme.lower() not in ("http", "https", *LIVE_STREAM_SCHEMES) or not stm_parsed.hostname:
                continue
            try:
                rem = float(raw.get("remainingTtlSeconds", 0.0)) - elapsed
            except (TypeError, ValueError):
                continue
            if rem <= 0.5:
                continue
            eff_rem = min(rem, 86400.0)
            try:
                raw_ttl = float(raw.get("ttlSeconds", eff_rem) or eff_rem)
            except (TypeError, ValueError):
                raw_ttl = eff_rem
            eff_ttl = max(eff_rem, min(raw_ttl, 86400.0))

            safe_headers = _sanitize_snapshot_headers(raw.get("httpHeaders"))
            raw_thumb = str(raw.get("thumbnailUrl") or "").strip()[:2048]
            if raw_thumb and (
                not raw_thumb.lower().startswith(("http://", "https://"))
                or any(ord(ch) < 32 or ch.isspace() for ch in raw_thumb)
            ):
                raw_thumb = ""

            chapters: list[ChapterItem] = []
            raw_chapters = raw.get("chapters")
            if isinstance(raw_chapters, list):
                for ch in raw_chapters[:MAX_CHAPTERS_PER_TRACK]:
                    if not isinstance(ch, dict):
                        continue
                    t_val = ch.get("t")
                    if isinstance(t_val, bool) or not isinstance(t_val, (int, float)) or t_val < 0:
                        continue
                    ch_title = sanitize_text(str(ch.get("title") or ""), 120)
                    if ch_title:
                        chapters.append(ChapterItem(t=round(float(t_val), 2), title=ch_title))

            try:
                available_at = max(0.0, float(raw.get("availableAt", 0.0) or 0.0))
            except (TypeError, ValueError):
                available_at = 0.0
            try:
                raw_dur_val = float(raw.get("duration", 0.0) or 0.0)
                snap_duration = round(min(raw_dur_val, 864000.0), 2) if (math.isfinite(raw_dur_val) and raw_dur_val > 0.0) else 0.0
            except (TypeError, ValueError):
                snap_duration = 0.0

            while len(self._cache) >= self._max_cache_entries:
                self._cache.popitem(last=False)

            typed_platform: Platform = platform  # type: ignore[assignment]
            typed_media: MediaType = media_type  # type: ignore[assignment]
            cache_key = (source_url, typed_platform, audio_only)
            self._cache[cache_key] = ResolvedStream(
                stream_url=stream_url,
                media_type=typed_media,
                content_type=str(raw.get("contentType") or "video/mp4")[:128],
                is_live=bool(raw.get("isLive", False)),
                title=sanitize_text(str(raw.get("title") or source_url), 160),
                expires_at=now_mono + eff_rem,
                http_headers=safe_headers,
                thumbnail_url=raw_thumb,
                has_subtitles=bool(raw.get("hasSubtitles", False)),
                chapters=chapters,
                available_at=available_at,
                ttl_seconds=eff_ttl,
                duration=0.0 if bool(raw.get("isLive", False)) else snap_duration,
            )
            self._cache.move_to_end(cache_key)
            restored += 1
        return restored

    def save_snapshot_atomic(
        self,
        path: Path,
        *,
        wall_clock: Callable[[], float] = time.time,
    ) -> int:
        """Atomically persist positive resolver cache (0600) or unlink stale snapshot when empty."""
        snap = self.export_snapshot(wall_clock=wall_clock)
        entries = snap["entries"]
        if not entries:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
            return 0
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(snap, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-resolver-snap-", suffix=".json")
        try:
            if os.name == "posix":
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(raw)
            os.replace(tmp_name, path)
            if os.name == "posix":
                os.chmod(path, 0o600)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
        return len(entries)

    def load_snapshot(
        self,
        path: Path,
        *,
        wall_clock: Callable[[], float] = time.time,
    ) -> int:
        """Fail-open restore of persisted positive resolver cache entries from disk."""
        if not path.is_file():
            return 0
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return 0
        return self.import_snapshot(payload, wall_clock=wall_clock)

    def _prune_neg_cache(self, now: float) -> None:
        expired = [k for k, (exp, _m, _e) in self._neg_cache.items() if exp <= now]
        for k in expired:
            self._neg_cache.pop(k, None)
        while len(self._neg_cache) > self._max_negative_cache_entries:
            self._neg_cache.popitem(last=False)

    def negative_cache_stats(self) -> dict[str, int]:
        self._prune_neg_cache(self._clock())
        return {
            "entries": len(self._neg_cache),
            "hits": self.negative_cache_hits,
        }

    def peek_negative_cache(
        self,
        source_url: str,
        platform: Platform = "pc",
        audio_only: bool = False,
    ) -> tuple[str, str] | None:
        """Read-only lookup for an active negative cooldown entry without incrementing hit counters."""
        clean_url = (source_url or "").strip()
        if not clean_url:
            return None
        key = (clean_url, platform, bool(audio_only))
        entry = self._neg_cache.get(key)
        if entry is None:
            return None
        neg_exp, neg_msg, neg_stderr = entry
        if neg_exp > self._clock():
            return (neg_msg, neg_stderr)
        self._neg_cache.pop(key, None)
        return None

    def clear_sponsorblock_cache(self) -> None:
        self._sb_cache.clear()

    async def fetch_sponsorblock_segments(self, video_id: str) -> list[list[float]]:
        """Query public SponsorBlock API for skip segments (fail-open, 2s timeout, 24h cache)."""
        clean_id = (video_id or "").strip()
        if not clean_id or not _YOUTUBE_ID_RE.match(clean_id):
            return []

        now = self._clock()
        expired = [k for k, (exp, _) in self._sb_cache.items() if exp <= now]
        for k in expired:
            self._sb_cache.pop(k, None)

        hit = self._sb_cache.get(clean_id)
        if hit is not None and hit[0] > now:
            self._sb_cache.move_to_end(clean_id)
            return [list(seg) for seg in hit[1]]

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(
            follow_redirects=False,
            verify=False,
            timeout=httpx.Timeout(SPONSORBLOCK_TIMEOUT_SECONDS, read=SPONSORBLOCK_TIMEOUT_SECONDS),
        )
        segments: list[list[float]] = []
        try:
            query = urlencode(
                {
                    "videoID": clean_id,
                    "categories": json.dumps(["sponsor", "selfpromo", "interaction", "intro", "outro"]),
                }
            )
            req_url = f"{SPONSORBLOCK_API_URL}?{query}"
            resp = await asyncio.wait_for(
                client.get(req_url, headers={"Accept": "application/json"}),
                timeout=SPONSORBLOCK_TIMEOUT_SECONDS,
            )
            if resp.status_code == 200:
                raw = resp.json()
                if isinstance(raw, list):
                    for item in raw:
                        if not isinstance(item, dict):
                            continue
                        seg = item.get("segment")
                        if (
                            isinstance(seg, list)
                            and len(seg) == 2
                            and isinstance(seg[0], (int, float))
                            and isinstance(seg[1], (int, float))
                            and 0.0 <= float(seg[0]) < float(seg[1])
                        ):
                            segments.append([round(float(seg[0]), 2), round(float(seg[1]), 2)])
                    segments.sort(key=lambda s: (s[0], s[1]))
                    segments = segments[:MAX_SKIP_SEGMENTS_PER_TRACK]
        except Exception as exc:
            logger.debug("SponsorBlock lookup failed (fail-open) for %s: %s", clean_id, exc)
            segments = []
        finally:
            if own_client:
                await client.aclose()

        while len(self._sb_cache) >= MAX_SPONSORBLOCK_CACHE_ENTRIES:
            self._sb_cache.popitem(last=False)
        self._sb_cache[clean_id] = (self._clock() + SPONSORBLOCK_CACHE_TTL_SECONDS, segments)
        self._sb_cache.move_to_end(clean_id)
        return [list(seg) for seg in segments]

    def _prune_cache(self, now: float) -> None:
        expired = [k for k, v in self._cache.items() if v.expires_at <= now]
        for k in expired:
            self._cache.pop(k, None)
        while len(self._cache) > self._max_cache_entries:
            self._cache.popitem(last=False)

    async def _fetch_http_peek_or_text(
        self,
        url: str,
        settings: ServerSettings,
        *,
        http_client: httpx.AsyncClient | None = None,
        timeout_s: float = HTTP_PEEK_TIMEOUT_SECONDS,
        max_bytes: int = MAX_HTML_PEEK_BYTES,
        read_all_text: bool = False,
        extra_headers: dict[str, str] | None = None,
    ) -> tuple[str, int, dict[str, str], str] | None:
        """Fetch headers (and bounded body for HTML or when read_all_text=True) with SSRF redirect checks."""
        provided_client = http_client or self._http_client
        own_client = provided_client is None
        client = provided_client or httpx.AsyncClient(
            follow_redirects=False,
            verify=False,
            timeout=httpx.Timeout(timeout_s, read=timeout_s),
            headers={"User-Agent": DEFAULT_RELAY_USER_AGENT},
        )
        req_headers = {
            "User-Agent": DEFAULT_RELAY_USER_AGENT,
            "Accept": "*/*",
            **(extra_headers or {}),
        }
        current_url = url
        try:
            for _hop in range(MAX_HTTP_PEEK_REDIRECTS + 1):
                current_url = await validate_external_url_async(
                    current_url,
                    allowed_domains=settings.allowedDomains or None,
                    blocked_domains=settings.blockedDomains or None,
                    dns_resolver=self._dns_resolver,
                    resolve_dns=self._resolve_dns,
                    allow_live_schemes=False,
                )
                async with client.stream("GET", current_url, headers=req_headers) as resp:
                    if resp.status_code in (301, 302, 303, 307, 308):
                        loc = (resp.headers.get("location") or "").strip()
                        if loc and _hop < MAX_HTTP_PEEK_REDIRECTS:
                            current_url = urljoin(current_url, loc)
                            continue
                        return None

                    hdrs = {str(k).lower(): str(v) for k, v in resp.headers.items()}
                    if resp.status_code >= 400:
                        return current_url, resp.status_code, hdrs, ""

                    raw_ct = hdrs.get("content-type", "")
                    ct_clean = raw_ct.split(";", 1)[0].strip().lower()
                    should_read = (
                        read_all_text
                        or ct_clean in ("text/html", "application/xhtml+xml")
                        or ct_clean in _PLAYLIST_WRAPPER_CONTENT_TYPES
                    )
                    body_text = ""
                    if should_read:
                        chunks: list[bytes] = []
                        total = 0
                        async for chunk in resp.aiter_bytes(chunk_size=16384):
                            if not chunk:
                                continue
                            remaining = max_bytes - total
                            if remaining <= 0:
                                break
                            chunks.append(chunk[:remaining])
                            total += min(len(chunk), remaining)
                            if total >= max_bytes:
                                break
                        body_text = b"".join(chunks).decode("utf-8-sig", errors="replace")
                    return current_url, resp.status_code, hdrs, body_text
            return None
        except (httpx.HTTPError, OSError, TimeoutError, UnsafeUrlError, ValueError):
            return None
        finally:
            if own_client:
                await client.aclose()

    async def _peek_http_stream(
        self,
        url: str,
        platform: Platform,
        settings: ServerSettings,
        *,
        audio_only: bool = False,
        http_client: httpx.AsyncClient | None = None,
    ) -> ResolvedStream | tuple[str, str] | None:
        """Peek headers of an extensionless HTTP(S) URL to detect direct audio/TS/HLS or capture HTML."""
        res = await self._fetch_http_peek_or_text(
            url,
            settings,
            http_client=http_client,
            timeout_s=HTTP_PEEK_TIMEOUT_SECONDS,
            max_bytes=MAX_HTML_PEEK_BYTES,
            read_all_text=False,
        )
        if res is None:
            return None
        final_url, status_code, hdrs, body_text = res
        if status_code >= 400:
            return None

        raw_ct = hdrs.get("content-type", "")
        ct_clean = raw_ct.split(";", 1)[0].strip().lower()
        has_icy = any(k.startswith("icy-") for k in hdrs)
        require_https = platform in ("android", "ios") and not settings.proxyMode
        is_https = final_url.lower().startswith("https://")
        ttl = min(settings.streamCacheTtlSeconds, 60)
        title = sanitize_text(hdrs.get("icy-name", ""), 160) or (
            urlparse(final_url).path.rsplit("/", 1)[-1] or final_url
        )

        if ct_clean in ("application/vnd.apple.mpegurl", "application/x-mpegurl"):
            return ResolvedStream(
                stream_url=final_url,
                media_type="audio" if audio_only else "live",
                content_type="application/vnd.apple.mpegurl",
                is_live=True,
                title=title[:160],
                expires_at=time.monotonic() + ttl,
                http_headers={},
            )

        if ct_clean == "application/dash+xml":
            return ResolvedStream(
                stream_url=final_url,
                media_type="audio" if audio_only else "live",
                content_type="application/dash+xml",
                is_live=True,
                title=title[:160],
                expires_at=time.monotonic() + ttl,
                http_headers={},
            )

        if ct_clean in ("video/mp2t", "video/x-flv"):
            return ResolvedStream(
                stream_url=final_url,
                media_type="audio" if audio_only else "live",
                content_type=ct_clean,
                is_live=True,
                title=title[:160],
                expires_at=time.monotonic() + ttl,
                http_headers={},
            )

        if ct_clean.startswith("audio/") or (has_icy and ct_clean in ("", "application/octet-stream")):
            if require_https and not is_https:
                return None
            return ResolvedStream(
                stream_url=final_url,
                media_type="audio",
                content_type=ct_clean or "audio/mpeg",
                is_live=has_icy,
                title=title[:160],
                expires_at=time.monotonic() + (ttl if has_icy else settings.streamCacheTtlSeconds),
                http_headers={},
            )

        if ct_clean in _PEEK_VIDEO_CONTENT_TYPES:
            if require_https and not is_https:
                return None
            return ResolvedStream(
                stream_url=final_url,
                media_type="audio" if audio_only else "video",
                content_type=ct_clean,
                is_live=False,
                title=title[:160],
                expires_at=time.monotonic() + settings.streamCacheTtlSeconds,
                http_headers={},
            )

        if ct_clean in _PLAYLIST_WRAPPER_CONTENT_TYPES and body_text:
            try:
                return await self._resolve_playlist_wrapper_body(
                    final_url,
                    body_text,
                    ct_clean,
                    platform,
                    settings,
                    audio_only=audio_only,
                    http_client=http_client,
                )
            except ExtractionError:
                return None

        if ct_clean in ("text/html", "application/xhtml+xml") and body_text:
            return final_url, body_text
        return None

    async def _validate_webstream_candidates(
        self,
        candidates: list[tuple[str, MediaType, str, bool]],
        platform: Platform,
        settings: ServerSettings,
        *,
        page_url: str,
        title: str,
        audio_only: bool,
    ) -> ResolvedStream | None:
        require_https = platform in ("android", "ios") and not settings.proxyMode
        parsed_page = urlparse(page_url)
        headers: dict[str, str] = {}
        if parsed_page.scheme.lower() in ("http", "https") and parsed_page.netloc:
            headers["Referer"] = page_url
            headers["Origin"] = f"{parsed_page.scheme.lower()}://{parsed_page.netloc}"

        for cand_url, m_type, c_type, is_live in candidates:
            is_restreamable = (
                is_live_protocol_url(cand_url)
                or is_mpegts_url(cand_url)
                or is_dash_url(cand_url)
                or c_type in ("application/vnd.apple.mpegurl", "application/dash+xml")
            )
            try:
                validated_cand = await validate_external_url_async(
                    cand_url,
                    blocked_domains=settings.blockedDomains or None,
                    dns_resolver=self._dns_resolver,
                    resolve_dns=self._resolve_dns,
                    require_https=(require_https and not is_restreamable),
                    allow_live_schemes=True,
                )
            except UnsafeUrlError:
                continue

            eff_media_type: MediaType = "audio" if audio_only else m_type
            ttl = min(settings.streamCacheTtlSeconds, 60 if is_live else settings.streamCacheTtlSeconds)
            return ResolvedStream(
                stream_url=validated_cand,
                media_type=eff_media_type,
                content_type=c_type,
                is_live=is_live,
                title=(title or urlparse(page_url).hostname or page_url)[:160],
                expires_at=time.monotonic() + ttl,
                http_headers=headers if urlparse(validated_cand).scheme.lower() in ("http", "https") else {},
            )
        return None

    async def _resolve_from_html_fallback(
        self,
        source_url: str,
        *,
        peeked_url: str,
        peeked_html: str,
        platform: Platform,
        settings: ServerSettings,
        audio_only: bool,
        http_client: httpx.AsyncClient | None = None,
    ) -> ResolvedStream | None:
        """Fallback HTML/iframe extractor invoked only after yt-dlp fails on non-platform URLs."""
        page_url = peeked_url or source_url
        html_body = peeked_html
        if not html_body:
            res = await self._fetch_http_peek_or_text(
                source_url,
                settings,
                http_client=http_client,
                timeout_s=HTTP_PEEK_TIMEOUT_SECONDS,
                max_bytes=MAX_HTML_PEEK_BYTES,
                read_all_text=False,
            )
            if res is None:
                return None
            fetched_url, status_code, hdrs, fetched_body = res
            ct_clean = hdrs.get("content-type", "").split(";", 1)[0].strip().lower()
            if status_code >= 400 or ct_clean not in ("text/html", "application/xhtml+xml") or not fetched_body:
                return None
            page_url = fetched_url
            html_body = fetched_body

        candidates, iframes, title = _extract_html_candidates_and_iframes(html_body, base_url=page_url)
        low_html = html_body.lower()
        if not candidates and any(marker in low_html for marker in _ANTIBOT_HTML_MARKERS):
            return None

        resolved = await self._validate_webstream_candidates(
            candidates,
            platform,
            settings,
            page_url=page_url,
            title=title,
            audio_only=audio_only,
        )
        if resolved is not None:
            return resolved

        # 1-level-deep safe iframe embed inspection
        for iframe_url in iframes[:2]:
            iframe_res = await self._fetch_http_peek_or_text(
                iframe_url,
                settings,
                http_client=http_client,
                timeout_s=HTTP_PEEK_TIMEOUT_SECONDS,
                max_bytes=MAX_HTML_PEEK_BYTES,
                read_all_text=False,
                extra_headers={"Referer": page_url},
            )
            if iframe_res is None:
                continue
            if_final_url, if_status, if_hdrs, if_body = iframe_res
            if_ct = if_hdrs.get("content-type", "").split(";", 1)[0].strip().lower()
            if if_status >= 400 or if_ct not in ("text/html", "application/xhtml+xml") or not if_body:
                continue
            if_candidates, _nested_if, if_title = _extract_html_candidates_and_iframes(
                if_body, base_url=if_final_url
            )
            if not if_candidates and any(marker in if_body.lower() for marker in _ANTIBOT_HTML_MARKERS):
                continue
            resolved_if = await self._validate_webstream_candidates(
                if_candidates,
                platform,
                settings,
                page_url=if_final_url,
                title=title or if_title,
                audio_only=audio_only,
            )
            if resolved_if is not None:
                return resolved_if
        return None

    def _parse_playlist_wrapper_entries(
        self,
        url_or_ct: str,
        body_text: str,
        settings: ServerSettings,
        *,
        base_url: str,
        max_items: int,
    ) -> list[Any]:
        from .playlist_parsers import (
            detect_playlist_format,
            parse_asx_entries,
            parse_pls_entries,
            parse_xspf_entries,
        )

        fmt = detect_playlist_format(url_or_ct, body_text)
        kwargs = {
            "audio_extensions": settings.defaults.audioExtensions,
            "max_items": max_items,
            "allow_live_schemes": True,
            "base_url": base_url,
            "resolve_dns": self._resolve_dns,
            "dns_resolver": self._dns_resolver,
            "allowed_domains": settings.allowedDomains or None,
            "blocked_domains": settings.blockedDomains or None,
        }
        try:
            if fmt == "pls":
                return parse_pls_entries(body_text, **kwargs)
            if fmt == "xspf":
                return parse_xspf_entries(body_text, **kwargs)
            if fmt == "asx":
                return parse_asx_entries(body_text, **kwargs)
        except ValueError as exc:
            raise ExtractionError(str(exc)) from exc
        return []

    async def _resolve_playlist_wrapper_body(
        self,
        wrapper_url: str,
        body_text: str,
        content_type: str,
        platform: Platform,
        settings: ServerSettings,
        *,
        audio_only: bool = False,
        http_client: httpx.AsyncClient | None = None,
        _wrapper_depth: int = 0,
    ) -> ResolvedStream:
        entries = self._parse_playlist_wrapper_entries(
            wrapper_url if is_playlist_wrapper_url(wrapper_url) else content_type,
            body_text,
            settings,
            base_url=wrapper_url,
            max_items=20,
        )
        if not entries:
            raise ExtractionError("Playlist wrapper contained no playable entries.")

        require_https = platform in ("android", "ios") and not settings.proxyMode
        last_error: ExtractionError | None = None
        for entry in entries:
            if _wrapper_depth >= 1 and is_playlist_wrapper_url(entry.url):
                continue
            direct_type = detect_media_type_from_url(entry.url, settings.defaults.audioExtensions)
            is_restream_source = (
                is_live_protocol_url(entry.url)
                or is_mpegts_url(entry.url)
                or is_dash_url(entry.url)
            )
            if direct_type is not None:
                if require_https and not is_restream_source and not entry.url.lower().startswith("https://"):
                    last_error = ExtractionError("Direct media URL must use HTTPS on Android/Quest and iOS.")
                    continue
                resolved = await self.resolve_stream(
                    entry.url,
                    platform,
                    settings,
                    audio_only=audio_only,
                    http_client=http_client,
                    _wrapper_depth=_wrapper_depth + 1,
                )
                nice_title = entry.title if (entry.title and entry.title != entry.url) else resolved.title
                nice_thumb = resolved.thumbnail_url or entry.thumbnailUrl
                return replace(resolved, title=nice_title[:160], thumbnail_url=nice_thumb)

            if _is_known_ytdlp_host(entry.url):
                try:
                    resolved = await self.resolve_stream(
                        entry.url,
                        platform,
                        settings,
                        audio_only=audio_only,
                        http_client=http_client,
                        _wrapper_depth=_wrapper_depth + 1,
                    )
                    nice_title = entry.title if (entry.title and entry.title != entry.url) else resolved.title
                    return replace(resolved, title=nice_title[:160], thumbnail_url=resolved.thumbnail_url or entry.thumbnailUrl)
                except ExtractionError as exc:
                    last_error = exc
                    continue

            if require_https and not is_restream_source and not entry.url.lower().startswith("https://"):
                last_error = ExtractionError("Direct media URL must use HTTPS on Android/Quest and iOS.")
                continue

            if _should_peek_http(entry.url):
                peek_res = await self._peek_http_stream(
                    entry.url,
                    platform,
                    settings,
                    audio_only=audio_only,
                    http_client=http_client,
                )
                if isinstance(peek_res, ResolvedStream):
                    nice_title = entry.title if (entry.title and entry.title != entry.url) else peek_res.title
                    return replace(peek_res, title=nice_title[:160], thumbnail_url=peek_res.thumbnail_url or entry.thumbnailUrl)

            eff_type: MediaType = "audio" if audio_only else (entry.mediaType or "live")
            ttl = min(settings.streamCacheTtlSeconds, 60 if eff_type == "live" else settings.streamCacheTtlSeconds)
            return ResolvedStream(
                stream_url=entry.url,
                media_type=eff_type,
                content_type="audio/mpeg" if eff_type == "audio" else "application/octet-stream",
                is_live=(eff_type == "live"),
                title=(entry.title or urlparse(entry.url).path.rsplit("/", 1)[-1] or entry.url)[:160],
                expires_at=time.monotonic() + ttl,
                http_headers={},
                thumbnail_url=entry.thumbnailUrl,
            )

        if last_error is not None:
            raise last_error
        raise ExtractionError("Playlist wrapper contained no playable entries for target platform.")

    async def _resolve_playlist_wrapper_url(
        self,
        wrapper_url: str,
        platform: Platform,
        settings: ServerSettings,
        *,
        audio_only: bool = False,
        http_client: httpx.AsyncClient | None = None,
        _wrapper_depth: int = 0,
    ) -> ResolvedStream:
        res = await self._fetch_http_peek_or_text(
            wrapper_url,
            settings,
            http_client=http_client,
            timeout_s=10.0,
            max_bytes=MAX_M3U_PLAYLIST_BYTES,
            read_all_text=True,
        )
        if res is None or res[1] >= 400:
            raise ExtractionError("Failed to fetch playlist wrapper.")
        final_url, _status, hdrs, body_text = res
        ct_clean = hdrs.get("content-type", "").split(";", 1)[0].strip().lower()
        return await self._resolve_playlist_wrapper_body(
            final_url,
            body_text,
            ct_clean,
            platform,
            settings,
            audio_only=audio_only,
            http_client=http_client,
            _wrapper_depth=_wrapper_depth,
        )

    @staticmethod
    def _direct_content_type(url: str, direct_type: MediaType) -> str:
        path = (urlparse(url).path or "").lower()
        if is_mpegts_url(url):
            return "video/mp2t"
        if is_dash_url(url):
            return "application/dash+xml"
        if is_live_protocol_url(url):
            return _live_protocol_content_type(url)
        if direct_type == "audio":
            return _audio_content_type_for_path(path)
        if direct_type == "live":
            return "application/vnd.apple.mpegurl"
        return _video_content_type_for_path(path)

    async def resolve_stream(
        self,
        source_url: str,
        platform: Platform,
        settings: ServerSettings,
        *,
        audio_only: bool = False,
        direct_passthrough: bool = False,
        http_client: httpx.AsyncClient | None = None,
        _wrapper_depth: int = 0,
    ) -> ResolvedStream:
        require_https = platform in ("android", "ios") and not settings.proxyMode
        validated = await validate_external_url_async(
            source_url,
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self._dns_resolver,
            resolve_dns=self._resolve_dns,
            require_https=False,
            allow_live_schemes=True,
        )

        # Direct media files & live protocols (RTSP/RTMP/SRT/UDP/RTP/MMS/MPEG-TS/HLS/DASH) pass through without yt-dlp
        direct_type = detect_media_type_from_url(validated, settings.defaults.audioExtensions)
        if direct_type is None and direct_passthrough:
            direct_type = "audio" if audio_only else "video"
        if direct_type is not None:
            is_restream_source = (
                is_live_protocol_url(validated)
                or is_mpegts_url(validated)
                or is_dash_url(validated)
            )
            if require_https and not is_restream_source and not validated.lower().startswith("https://"):
                raise ExtractionError("Direct media URL must use HTTPS on Android/Quest and iOS.")
            content_type = self._direct_content_type(validated, direct_type)
            return ResolvedStream(
                stream_url=validated,
                media_type="audio" if audio_only else direct_type,
                content_type=content_type,
                is_live=(direct_type == "live"),
                title=urlparse(validated).path.rsplit("/", 1)[-1] or validated,
                expires_at=time.monotonic() + settings.streamCacheTtlSeconds,
                http_headers={},
            )

        cache_key = (validated, platform, audio_only)
        now = time.monotonic()
        cached = self._cache.get(cache_key)
        if cached and cached.expires_at > now:
            self._cache.move_to_end(cache_key)
            # Proactive Stale-While-Revalidate: refresh active yt-dlp URLs silently in background
            # once 80% of their TTL has elapsed so clients never hit a 2-5s re-extraction stall.
            remaining = cached.expires_at - now
            if (
                cached.ttl_seconds >= 30.0
                and remaining <= (cached.ttl_seconds * 0.20)
                and cache_key not in self._swr_keys
                and cache_key not in self._inflight
                and len(self._swr_tasks) < 8
            ):
                self._schedule_swr_refresh(
                    cache_key,
                    validated,
                    platform,
                    settings,
                    audio_only=audio_only,
                    http_client=http_client,
                )
            return replace(cached, from_cache=True)

        # Short negative cooldown cache: stops thundering-herd yt-dlp retries on dead/geo-blocked URLs
        if self._negative_cache_ttl_seconds > 0.0:
            neg_now = self._clock()
            neg_entry = self._neg_cache.get(cache_key)
            if neg_entry is not None:
                neg_exp, neg_msg, neg_stderr = neg_entry
                if neg_exp > neg_now:
                    self._neg_cache.move_to_end(cache_key)
                    self.negative_cache_hits += 1
                    raise ExtractionError(neg_msg, stderr=neg_stderr, from_negative_cache=True)
                self._neg_cache.pop(cache_key, None)

        # Singleflight task map: 40 simultaneous VRChat clients await ONE yt-dlp extraction,
        # and the entry is always popped in `finally` (zero lock/memory leak).
        existing_task = self._inflight.get(cache_key)
        if existing_task is not None:
            return await asyncio.shield(existing_task)

        # URL-level coordination: coalesce simultaneous cross-platform non-audio requests (e.g. PC + Quest)
        # onto 1 yt-dlp extraction whose multi-platform fan-out populates all sibling caches.
        if not audio_only and _wrapper_depth == 0:
            url_task = self._inflight_by_url.get(validated)
            if url_task is not None and not url_task.done():
                try:
                    await asyncio.shield(url_task)
                except asyncio.CancelledError:
                    cur = asyncio.current_task()
                    if cur is not None and cur.cancelling():
                        raise
                except ExtractionError as sibling_exc:
                    if _is_cacheable_negative_error(sibling_exc):
                        raise
                except Exception:
                    pass

                now_after = time.monotonic()
                cached_after = self._cache.get(cache_key)
                if cached_after and cached_after.expires_at > now_after:
                    self._cache.move_to_end(cache_key)
                    return replace(cached_after, from_cache=True)

                existing_after = self._inflight.get(cache_key)
                if existing_after is not None:
                    return await asyncio.shield(existing_after)

        async def _run_and_store() -> ResolvedStream:
            peeked_url = validated
            peeked_html = ""
            resolved: ResolvedStream | None = None

            if is_playlist_wrapper_url(validated) and _wrapper_depth == 0:
                resolved = await self._resolve_playlist_wrapper_url(
                    validated,
                    platform,
                    settings,
                    audio_only=audio_only,
                    http_client=http_client,
                    _wrapper_depth=_wrapper_depth,
                )
            elif _should_peek_http(validated):
                peek_result = await self._peek_http_stream(
                    validated,
                    platform,
                    settings,
                    audio_only=audio_only,
                    http_client=http_client,
                )
                if isinstance(peek_result, ResolvedStream):
                    resolved = peek_result
                elif isinstance(peek_result, tuple):
                    peeked_url, peeked_html = peek_result

            if resolved is None:
                async with self._semaphore:
                    try:
                        resolved = await self._extract_with_ytdlp(
                            validated, platform, settings, audio_only=audio_only
                        )
                    except ExtractionError as ytdlp_exc:
                        if _should_peek_http(validated):
                            resolved = await self._resolve_from_html_fallback(
                                validated,
                                peeked_url=peeked_url,
                                peeked_html=peeked_html,
                                platform=platform,
                                settings=settings,
                                audio_only=audio_only,
                                http_client=http_client,
                            )
                        if resolved is None:
                            raise ytdlp_exc

            if resolved.available_at > 0.0:
                wait_s = resolved.available_at - time.time()
                if 0.0 < wait_s <= MAX_AVAILABLE_AT_WAIT_SECONDS:
                    sleep_s = wait_s + AVAILABLE_AT_SAFETY_BUFFER_SECONDS
                    logger.info(
                        "Waiting %.1fs until upstream stream unlocks (available_at=%d) for %s",
                        sleep_s,
                        int(resolved.available_at),
                        validated,
                    )
                    await asyncio.sleep(sleep_s)
                    ttl = min(
                        settings.streamCacheTtlSeconds,
                        60 if resolved.is_live else settings.streamCacheTtlSeconds,
                    )
                    resolved = replace(resolved, expires_at=time.monotonic() + ttl)
            store_now = time.monotonic()
            self._prune_cache(store_now)
            eff_ttl = max(0.0, resolved.expires_at - store_now)
            stored = replace(resolved, ttl_seconds=eff_ttl)
            self._cache[cache_key] = stored
            self._cache.move_to_end(cache_key)
            self._neg_cache.pop(cache_key, None)
            return stored

        async def _run_and_store_guarded() -> ResolvedStream:
            try:
                return await _run_and_store()
            except ExtractionError as exc:
                if self._negative_cache_ttl_seconds > 0.0 and _is_cacheable_negative_error(exc):
                    neg_now = self._clock()
                    self._prune_neg_cache(neg_now)
                    self._neg_cache[cache_key] = (
                        neg_now + self._negative_cache_ttl_seconds,
                        str(exc),
                        exc.stderr,
                    )
                    self._neg_cache.move_to_end(cache_key)
                raise

        task = asyncio.create_task(_run_and_store_guarded())
        self._inflight[cache_key] = task
        registered_url_inflight = False
        if not audio_only and _wrapper_depth == 0 and validated not in self._inflight_by_url:
            self._inflight_by_url[validated] = task
            registered_url_inflight = True
        self._inflight_tasks.add(task)

        def _cleanup_task(done_task: asyncio.Task[ResolvedStream]) -> None:
            self._inflight_tasks.discard(done_task)
            if self._inflight.get(cache_key) is done_task:
                self._inflight.pop(cache_key, None)
            if registered_url_inflight and self._inflight_by_url.get(validated) is done_task:
                self._inflight_by_url.pop(validated, None)
            if not done_task.cancelled():
                done_task.exception()

        task.add_done_callback(_cleanup_task)
        try:
            return await asyncio.shield(task)
        finally:
            if self._inflight.get(cache_key) is task:
                self._inflight.pop(cache_key, None)
            if registered_url_inflight and self._inflight_by_url.get(validated) is task:
                self._inflight_by_url.pop(validated, None)

    def _schedule_swr_refresh(
        self,
        cache_key: tuple[str, Platform, bool],
        validated_url: str,
        platform: Platform,
        settings: ServerSettings,
        *,
        audio_only: bool,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._swr_keys.add(cache_key)

        async def _refresh() -> None:
            try:
                async with self._semaphore:
                    fresh = await self._extract_with_ytdlp(
                        validated_url, platform, settings, audio_only=audio_only
                    )
                now_mono = time.monotonic()
                eff_ttl = max(0.0, fresh.expires_at - now_mono)
                self._prune_cache(now_mono)
                self._cache[cache_key] = replace(fresh, ttl_seconds=eff_ttl)
                self._cache.move_to_end(cache_key)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.debug("Background SWR refresh skipped for %s (%s): %s", validated_url, platform, exc)
            finally:
                self._swr_keys.discard(cache_key)

        task = asyncio.create_task(_refresh())
        self._swr_tasks.add(task)
        task.add_done_callback(self._swr_tasks.discard)

    async def _run_ytdlp_json(
        self,
        args: list[str],
        timeout_s: float,
        *,
        settings: ServerSettings | None = None,
    ) -> dict:
        cmd, env = self.updater.build_ytdlp_command(args)
        try:
            ytdlp_kwargs: dict[str, Any] = {
                "stdout": asyncio.subprocess.PIPE,
                "stderr": asyncio.subprocess.PIPE,
                "env": env,
            }
            if os.name == "posix":
                def _lower_ytdlp_prio() -> None:
                    try:
                        os.nice(5)
                    except OSError:
                        pass

                ytdlp_kwargs["preexec_fn"] = _lower_ytdlp_prio
            proc = await asyncio.create_subprocess_exec(*cmd, **ytdlp_kwargs)
        except OSError as exc:
            raise ExtractionError("Failed to launch media extractor.") from exc

        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout_s)
        except (asyncio.TimeoutError, asyncio.CancelledError) as exc:
            proc.kill()
            await proc.wait()
            if isinstance(exc, asyncio.TimeoutError):
                raise ExtractionError("Media extraction timed out.") from exc
            raise

        if proc.returncode != 0:
            raw_err = stderr.decode("utf-8", errors="replace").strip()
            err_text = redact_secrets(raw_err, settings, cookies_path=self.cookies_file_path())
            err_lines = err_text.splitlines()
            logger.warning("yt-dlp failed (rc=%s): %s", proc.returncode, err_lines[-1] if err_lines else "")
            low_err = err_text.lower()
            if "not currently live" in low_err or "is offline" in low_err:
                message = "Twitch channel is currently offline."
            elif "live stream recording is not available" in low_err or "live event will begin" in low_err:
                message = "Livestream is currently offline or unavailable."
            elif "sign in to confirm" in low_err or "not a bot" in low_err:
                message = "Upstream platform requested verification (bot check)."
            else:
                message = "Upstream media extraction failed."
            raise ExtractionError(message, stderr=err_text)

        try:
            data = json.loads(stdout.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ExtractionError("Media extractor returned malformed metadata.") from exc

        if not isinstance(data, dict):
            raise ExtractionError("Media extractor returned unexpected payload.")
        return data

    async def detect_deno_version(self) -> str:
        """Detect installed Deno runtime version (returns empty string if unavailable)."""
        exe = shutil.which("deno")
        if not exe:
            return ""
        try:
            proc = await asyncio.create_subprocess_exec(
                exe,
                "--version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=3.0)
            if proc.returncode != 0:
                return ""
            first = stdout.decode("utf-8", errors="replace").strip().splitlines()
            return first[0][:80] if first else ""
        except Exception:
            return ""

    async def run_diagnostic_probe(self, url: str, settings: ServerSettings) -> dict[str, Any]:
        """Run a bounded 20s yt-dlp diagnostic extraction probe with full secret redaction."""
        validated = await validate_external_url_async(
            url,
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self._dns_resolver,
            resolve_dns=self._resolve_dns,
        )
        ytdlp_ver = self.updater.detect_version_sync()
        deno_ver = await self.detect_deno_version()
        has_cookies = self.has_valid_cookies()

        args = [
            "--no-config",
            "--no-warnings",
            "--no-check-certificates",
            "--no-playlist",
            "--skip-download",
            *ytdlp_js_runtime_args(),
            *self.build_auth_args(settings),
            "--socket-timeout",
            "15",
            "-J",
            "--",
            validated,
        ]
        try:
            async with self._semaphore:
                info = await self._run_ytdlp_json(args, timeout_s=20.0, settings=settings)
        except ExtractionError as exc:
            haystack = f"{exc}\n{exc.stderr}".lower()
            bot_suspected = any(pat in haystack for pat in _BOT_DETECT_PATTERNS)
            raw_summary = exc.stderr.splitlines()[-1] if exc.stderr.strip() else str(exc)
            redacted = redact_secrets(raw_summary, settings, cookies_path=self.cookies_file_path())[:240]
            return {
                "ok": False,
                "title": "",
                "duration": 0.0,
                "formatCount": 0,
                "ytdlpVersion": ytdlp_ver,
                "denoVersion": deno_ver,
                "hasCookies": has_cookies,
                "botDetectionSuspected": bot_suspected,
                "errorSummary": redacted,
            }

        formats = info.get("formats")
        fmt_count = len(formats) if isinstance(formats, list) else (1 if info.get("url") else 0)
        dur_raw = info.get("duration")
        duration = float(dur_raw) if isinstance(dur_raw, (int, float)) and dur_raw >= 0 else 0.0
        return {
            "ok": True,
            "title": sanitize_text(str(info.get("title") or ""), 160),
            "duration": duration,
            "formatCount": fmt_count,
            "ytdlpVersion": ytdlp_ver,
            "denoVersion": deno_ver,
            "hasCookies": has_cookies,
            "botDetectionSuspected": False,
            "errorSummary": "",
        }

    async def _fanout_sibling_platforms(
        self,
        *,
        source_url: str,
        primary_platform: Platform,
        primary_audio_only: bool,
        info: dict[str, Any],
        settings: ServerSettings,
        is_live: bool,
        title: str,
        thumbnail_url: str,
        has_subtitles: bool,
        chapters: list[ChapterItem],
        ttl: float,
        duration: float = 0.0,
    ) -> None:
        """Derive and cache sibling platform streams from a single yt-dlp metadata payload."""
        formats = info.get("formats")
        if not isinstance(formats, list) or not formats:
            return

        targets: list[tuple[Platform, bool]] = []
        for sib_platform in ("pc", "android", "ios"):
            if sib_platform != primary_platform:
                targets.append((sib_platform, primary_audio_only))
        if not primary_audio_only:
            has_any_audio = any(
                isinstance(f, dict) and _has_codec(f.get("acodec")) for f in formats
            )
            if has_any_audio:
                for sib_platform in ("pc", "android", "ios"):
                    targets.append((sib_platform, True))

        is_sc = is_soundcloud_url(source_url)
        store_now = time.monotonic()
        wall_now = time.time()
        validated_urls: dict[tuple[str, bool], str | None] = {}

        for sib_platform, sib_audio_only in targets:
            sib_effective_audio = sib_audio_only or is_sc
            try:
                sib_url, sib_ct, sib_headers, sib_is_audio = _select_fallback_stream(
                    info,
                    sib_platform,
                    settings,
                    audio_only=sib_effective_audio,
                    source_url=source_url,
                )
            except ExtractionError:
                continue

            require_https = sib_platform in ("android", "ios")
            val_key = (sib_url, require_https)
            if val_key not in validated_urls:
                try:
                    validated_urls[val_key] = await validate_external_url_async(
                        sib_url,
                        blocked_domains=settings.blockedDomains or None,
                        dns_resolver=self._dns_resolver,
                        resolve_dns=self._resolve_dns,
                        require_https=require_https,
                    )
                except UnsafeUrlError:
                    validated_urls[val_key] = None
            validated_sib_url = validated_urls[val_key]
            if not validated_sib_url:
                continue

            sib_available_at = _extract_available_at(info, validated_sib_url)
            if sib_available_at > 0.0 and (sib_available_at - wall_now) > 0.0:
                continue

            if sib_effective_audio or sib_is_audio:
                sib_media_type: MediaType = "audio"
            elif is_live:
                sib_media_type = "live"
            else:
                sib_media_type = "video"

            sib_headers = _attach_scoped_cookies(
                sib_headers,
                validated_sib_url,
                info.get("cookies"),
            )

            sib_key = (source_url, sib_platform, sib_audio_only)
            self._prune_cache(store_now)
            self._cache[sib_key] = ResolvedStream(
                stream_url=validated_sib_url,
                media_type=sib_media_type,
                content_type=sib_ct,
                is_live=is_live,
                title=title,
                expires_at=store_now + ttl,
                http_headers=sib_headers,
                thumbnail_url=thumbnail_url,
                has_subtitles=has_subtitles,
                chapters=list(chapters),
                available_at=sib_available_at,
                ttl_seconds=float(ttl),
                duration=0.0 if is_live else duration,
            )
            self._cache.move_to_end(sib_key)
            self._neg_cache.pop(sib_key, None)

    async def _extract_with_ytdlp(
        self,
        source_url: str,
        platform: Platform,
        settings: ServerSettings,
        *,
        audio_only: bool,
    ) -> ResolvedStream:
        effective_audio_only = audio_only or is_soundcloud_url(source_url)
        is_twitch = is_twitch_url(source_url)
        fmt = select_format_expression(
            platform,
            audio_only=effective_audio_only,
            max_height_pc=settings.maxVideoHeightPc,
            max_height_mobile=settings.maxVideoHeightMobile,
            source_url=source_url,
        )
        base_args = [
            "--no-config",
            "--no-warnings",
            "--no-check-certificates",
            "--no-playlist",
            "--skip-download",
            *ytdlp_js_runtime_args(),
            *self.build_auth_args(settings),
            "--socket-timeout",
            "15",
            "--retries",
            "2",
            "--fragment-retries",
            "2",
        ]
        args = [
            *base_args,
            "--dump-single-json",
            "-f",
            fmt,
            "--",
            source_url,
        ]
        used_fallback = False
        timed_out_once = False
        try:
            started = time.monotonic()
            try:
                info = await self._run_ytdlp_json(args, timeout_s=45.0, settings=settings)
            except ExtractionError as timeout_exc:
                if "timed out" not in str(timeout_exc).lower():
                    raise
                timed_out_once = True
                elapsed = time.monotonic() - started
                host = urlparse(source_url).hostname or source_url
                logger.warning(
                    "yt-dlp extraction timed out after %.1fs for host=%s (%s); retrying once with 35s timeout.",
                    elapsed,
                    host,
                    platform,
                )
                info = await self._run_ytdlp_json(args, timeout_s=35.0, settings=settings)
        except ExtractionError as exc:
            if _needs_generic_impersonate_retry(exc):
                host = urlparse(source_url).hostname or source_url
                logger.info(
                    "yt-dlp hit Cloudflare 403 for host=%s (%s); retrying once with generic:impersonate.",
                    host,
                    platform,
                )
                imp_args = [
                    *base_args,
                    "--extractor-args",
                    "generic:impersonate",
                    "--dump-single-json",
                    "-f",
                    fmt,
                    "--",
                    source_url,
                ]
                try:
                    info = await self._run_ytdlp_json(imp_args, timeout_s=25.0, settings=settings)
                except ExtractionError as imp_exc:
                    if not _is_format_unavailable_error(imp_exc):
                        raise
                    logger.info(
                        "Impersonated yt-dlp format selector unavailable for %s (%s); retrying with -J fallback.",
                        source_url,
                        platform,
                    )
                    imp_fallback_args = [
                        *base_args,
                        "--extractor-args",
                        "generic:impersonate",
                        "-J",
                        "--",
                        source_url,
                    ]
                    info = await self._run_ytdlp_json(imp_fallback_args, timeout_s=25.0, settings=settings)
                    used_fallback = True
            elif _is_format_unavailable_error(exc):
                logger.info(
                    "Primary yt-dlp format selector unavailable for %s (%s); retrying with -J fallback.",
                    source_url,
                    platform,
                )
                fallback_args = [
                    *base_args,
                    "-J",
                    "--",
                    source_url,
                ]
                if timed_out_once:
                    info = await self._run_ytdlp_json(fallback_args, timeout_s=45.0, settings=settings)
                else:
                    fb_started = time.monotonic()
                    try:
                        info = await self._run_ytdlp_json(fallback_args, timeout_s=45.0, settings=settings)
                    except ExtractionError as fb_exc:
                        if "timed out" not in str(fb_exc).lower():
                            raise
                        fb_elapsed = time.monotonic() - fb_started
                        host = urlparse(source_url).hostname or source_url
                        logger.warning(
                            "yt-dlp fallback (-J) timed out after %.1fs for host=%s (%s); retrying once with 35s timeout.",
                            fb_elapsed,
                            host,
                            platform,
                        )
                        info = await self._run_ytdlp_json(fallback_args, timeout_s=35.0, settings=settings)
                used_fallback = True
            else:
                raise

        is_live = bool(info.get("is_live"))
        require_https = platform in ("android", "ios")

        def _valid_manifest(raw: Any) -> str:
            u = str(raw or "").strip()
            if not u:
                return ""
            low = u.lower()
            if require_https:
                return u if low.startswith("https://") else ""
            return u if low.startswith(("http://", "https://")) else ""

        twitch_master_url = ""
        twitch_master_fmt: dict[str, Any] | None = None
        if is_twitch and not effective_audio_only and settings.twitchPreferMasterHls:
            twitch_master_url = _valid_manifest(info.get("manifest_url"))
            if not twitch_master_url:
                for list_key in ("requested_formats", "formats"):
                    entries = info.get(list_key)
                    if isinstance(entries, list):
                        for entry in entries:
                            if isinstance(entry, dict):
                                cand_m = _valid_manifest(entry.get("manifest_url"))
                                if cand_m:
                                    twitch_master_url = cand_m
                                    twitch_master_fmt = entry
                                    break
                    if twitch_master_url:
                        break

        if twitch_master_url:
            stream_url = twitch_master_url
            content_type = "application/vnd.apple.mpegurl"
            media_type: MediaType = "live" if is_live else "video"
            raw_headers = (
                (twitch_master_fmt.get("http_headers") if twitch_master_fmt else None)
                or info.get("http_headers")
                or {}
            )
            headers = {str(k): str(v) for k, v in raw_headers.items()} if isinstance(raw_headers, dict) else {}
            headers = _attach_scoped_cookies(
                headers,
                stream_url,
                twitch_master_fmt.get("cookies") if twitch_master_fmt else None,
                info.get("cookies"),
            )
        elif used_fallback:
            stream_url, content_type, headers, is_audio_stream = _select_fallback_stream(
                info, platform, settings, audio_only=effective_audio_only, source_url=source_url
            )
            if effective_audio_only or is_audio_stream:
                media_type = "audio"
            elif is_live:
                media_type = "live"
            else:
                media_type = "video"
        else:
            selected_fmt: dict[str, Any] | None = None
            raw_stream_url = info.get("url")
            if not raw_stream_url and isinstance(info.get("requested_formats"), list) and info["requested_formats"]:
                first_rf = info["requested_formats"][0]
                if isinstance(first_rf, dict):
                    raw_stream_url = first_rf.get("url")
                    selected_fmt = first_rf
            if not raw_stream_url:
                raw_stream_url = info.get("manifest_url")
            if (
                (not raw_stream_url or (is_twitch and not effective_audio_only and str(info.get("vcodec") or "").lower() == "none"))
                and info.get("formats")
            ):
                stream_url, content_type, headers, is_audio_stream = _select_fallback_stream(
                    info, platform, settings, audio_only=effective_audio_only, source_url=source_url
                )
                if effective_audio_only or is_audio_stream:
                    media_type = "audio"
                elif is_live:
                    media_type = "live"
                else:
                    media_type = "video"
            else:
                if not raw_stream_url:
                    raise ExtractionError("No playable stream URL found for target platform.")
                stream_url = str(raw_stream_url)
                vcodec = str(info.get("vcodec") or "")
                ext = str(info.get("ext") or "")
                if effective_audio_only or vcodec == "none":
                    media_type = "audio"
                    if _is_hls_format(info, stream_url):
                        content_type = "application/vnd.apple.mpegurl"
                    else:
                        content_type = "audio/mp4" if ext == "m4a" else "audio/mpeg"
                elif is_live:
                    media_type = "live"
                    content_type = "application/vnd.apple.mpegurl"
                else:
                    media_type = "video"
                    content_type = (
                        "application/vnd.apple.mpegurl" if _is_hls_format(info, stream_url) else "video/mp4"
                    )
                raw_headers = (
                    (selected_fmt.get("http_headers") if selected_fmt else None)
                    or info.get("http_headers")
                    or {}
                )
                headers = {str(k): str(v) for k, v in raw_headers.items()} if isinstance(raw_headers, dict) else {}
                cookie_sources: list[Any] = [
                    selected_fmt.get("cookies") if selected_fmt else None,
                    info.get("cookies"),
                ]
                for list_key in ("requested_downloads", "requested_formats", "formats"):
                    entries = info.get(list_key)
                    if isinstance(entries, list):
                        for entry in entries:
                            if isinstance(entry, dict) and (
                                str(entry.get("url") or "").strip() == stream_url
                                or str(entry.get("manifest_url") or "").strip() == stream_url
                            ):
                                if entry.get("cookies"):
                                    cookie_sources.append(entry.get("cookies"))
                headers = _attach_scoped_cookies(headers, stream_url, *cookie_sources)

        # Validate extracted upstream CDN URL against SSRF, blocked_domains, and mobile HTTPS rule
        await validate_external_url_async(
            stream_url,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self._dns_resolver,
            resolve_dns=self._resolve_dns,
            require_https=(platform in ("android", "ios")),
        )

        ttl = min(settings.streamCacheTtlSeconds, 60 if is_live else settings.streamCacheTtlSeconds)
        title = str(info.get("title") or source_url)[:160]
        thumbnail_url = extract_thumbnail_from_info(info, fallback_url=source_url)
        has_subtitles = detect_has_subtitles_from_info(info, source_url)
        chapters = extract_chapters_from_info(info)
        duration = extract_duration_from_info(info, is_live=is_live)
        primary_available_at = _extract_available_at(info, stream_url)

        if isinstance(info.get("formats"), list) and info["formats"]:
            await self._fanout_sibling_platforms(
                source_url=source_url,
                primary_platform=platform,
                primary_audio_only=audio_only,
                info=info,
                settings=settings,
                is_live=is_live,
                title=title,
                thumbnail_url=thumbnail_url,
                has_subtitles=has_subtitles,
                chapters=chapters,
                ttl=ttl,
                duration=duration,
            )

        return ResolvedStream(
            stream_url=stream_url,
            media_type=media_type,
            content_type=content_type,
            is_live=is_live,
            title=title,
            expires_at=time.monotonic() + ttl,
            http_headers=headers,
            thumbnail_url=thumbnail_url,
            has_subtitles=has_subtitles,
            chapters=chapters,
            available_at=primary_available_at,
            duration=duration,
        )

    async def _validate_m3u_entries(
        self,
        raw_tracks: list[dict[str, Any]],
        settings: ServerSettings,
        *,
        max_items: int,
    ) -> list[PlaylistEntrySource]:
        entries: list[PlaylistEntrySource] = []
        validated_hosts: dict[str, bool] = {}
        for item in raw_tracks[:max_items]:
            raw_url = str(item.get("url") or "").strip()
            if not raw_url:
                continue
            host_key = (urlparse(raw_url).hostname or "").lower()
            if host_key in validated_hosts:
                if not validated_hosts[host_key]:
                    continue
                try:
                    valid_url = await validate_external_url_async(
                        raw_url,
                        allowed_domains=settings.allowedDomains or None,
                        blocked_domains=settings.blockedDomains or None,
                        resolve_dns=False,
                        allow_live_schemes=True,
                    )
                except UnsafeUrlError:
                    continue
            else:
                try:
                    valid_url = await validate_external_url_async(
                        raw_url,
                        allowed_domains=settings.allowedDomains or None,
                        blocked_domains=settings.blockedDomains or None,
                        dns_resolver=self._dns_resolver,
                        resolve_dns=self._resolve_dns,
                        allow_live_schemes=True,
                    )
                    if host_key:
                        validated_hosts[host_key] = True
                except UnsafeUrlError:
                    if host_key:
                        validated_hosts[host_key] = False
                    continue

            thumb_url = str(item.get("thumbnailUrl") or "").strip()
            if thumb_url:
                try:
                    thumb_url = await validate_external_url_async(
                        thumb_url,
                        blocked_domains=settings.blockedDomains or None,
                        resolve_dns=False,
                        allow_live_schemes=False,
                    )
                except UnsafeUrlError:
                    thumb_url = ""

            mtype_raw = str(item.get("mediaType") or "live").lower()
            mtype: MediaType = mtype_raw if mtype_raw in ("video", "audio", "live") else "live"  # type: ignore[assignment]
            entries.append(
                PlaylistEntrySource(
                    url=valid_url,
                    title=str(item.get("title") or valid_url)[:160],
                    artist=str(item.get("artist") or "")[:120],
                    duration=max(0.0, float(item.get("duration") or 0.0)),
                    mediaType=mtype,
                    thumbnailUrl=thumb_url,
                )
            )
        return entries

    async def expand_m3u_playlist_text(
        self,
        m3u_text: str,
        settings: ServerSettings,
        *,
        base_url: str = "",
        max_items: int = 256,
    ) -> list[PlaylistEntrySource]:
        """Parse and SSRF-validate an inline `#EXTM3U` playlist string into `PlaylistEntrySource` items."""
        raw_tracks = expand_m3u_text(
            m3u_text,
            base_url=base_url,
            audio_extensions=settings.defaults.audioExtensions,
            max_items=max_items,
        )
        if not raw_tracks:
            return []
        return await self._validate_m3u_entries(raw_tracks, settings, max_items=max_items)

    async def expand_playlist(
        self,
        playlist_url: str,
        settings: ServerSettings,
        *,
        max_items: int = 50,
        http_client: httpx.AsyncClient | None = None,
    ) -> list[PlaylistEntrySource]:
        from .server_lists import is_hls_media_manifest

        validated = await validate_external_url_async(
            playlist_url,
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self._dns_resolver,
            resolve_dns=self._resolve_dns,
            allow_live_schemes=True,
        )

        if is_live_protocol_url(validated) or is_mpegts_url(validated):
            return [
                PlaylistEntrySource(
                    url=validated,
                    title=urlparse(validated).path.rsplit("/", 1)[-1] or validated,
                    mediaType="live",
                )
            ]

        path_low = (urlparse(validated).path or "").lower()
        if is_playlist_wrapper_url(validated):
            res = await self._fetch_http_peek_or_text(
                validated,
                settings,
                http_client=http_client,
                timeout_s=10.0,
                max_bytes=MAX_M3U_PLAYLIST_BYTES,
                read_all_text=True,
            )
            if res is None or res[1] >= 400:
                raise ExtractionError("Failed to fetch playlist wrapper.")
            final_url, _status, hdrs, body_text = res
            ct_clean = hdrs.get("content-type", "").split(";", 1)[0].strip().lower()
            wrapper_entries = self._parse_playlist_wrapper_entries(
                final_url if is_playlist_wrapper_url(final_url) else ct_clean,
                body_text,
                settings,
                base_url=final_url,
                max_items=max_items,
            )
            if not wrapper_entries:
                raise ExtractionError("Playlist wrapper contained no playable entries.")
            return [
                PlaylistEntrySource(
                    url=entry.url,
                    title=entry.title,
                    artist=entry.subtitle,
                    duration=entry.duration,
                    mediaType=entry.mediaType,
                    preferredBackend=entry.preferredBackend,
                    thumbnailUrl=entry.thumbnailUrl,
                    hasSubtitles=entry.hasSubtitles,
                )
                for entry in wrapper_entries
            ]

        is_m3u = is_m3u_playlist_url(validated)
        is_m3u8 = path_low.endswith(".m3u8")
        if is_m3u or is_m3u8:
            res = await self._fetch_http_peek_or_text(
                validated,
                settings,
                http_client=http_client,
                timeout_s=10.0,
                max_bytes=MAX_M3U_PLAYLIST_BYTES,
                read_all_text=True,
            )
            if res is None or res[1] >= 400:
                if is_m3u8:
                    return [
                        PlaylistEntrySource(
                            url=validated,
                            title=urlparse(validated).path.rsplit("/", 1)[-1] or validated,
                            mediaType="live",
                        )
                    ]
                raise ExtractionError("Failed to fetch M3U playlist.")
            final_url, _status, _hdrs, body_text = res
            if is_m3u8 and is_hls_media_manifest(body_text):
                return [
                    PlaylistEntrySource(
                        url=validated,
                        title=urlparse(validated).path.rsplit("/", 1)[-1] or validated,
                        mediaType="live",
                    )
                ]
            tracks = expand_m3u_text(
                body_text,
                base_url=final_url,
                audio_extensions=settings.defaults.audioExtensions,
                max_items=max_items,
            )
            if tracks:
                return await self._validate_m3u_entries(tracks, settings, max_items=max_items)
            if is_m3u8:
                return [
                    PlaylistEntrySource(
                        url=validated,
                        title=urlparse(validated).path.rsplit("/", 1)[-1] or validated,
                        mediaType="live",
                    )
                ]
            raise ExtractionError("M3U playlist contained no playable entries.")

        direct_type = detect_media_type_from_url(validated, settings.defaults.audioExtensions)
        if direct_type is not None:
            return [
                PlaylistEntrySource(
                    url=validated,
                    title=urlparse(validated).path.rsplit("/", 1)[-1] or validated,
                    mediaType=direct_type,
                )
            ]

        args = [
            "--no-config",
            "--no-warnings",
            "--no-check-certificates",
            "--flat-playlist",
            "--dump-single-json",
            *ytdlp_js_runtime_args(),
            *self.build_auth_args(settings),
            "--socket-timeout",
            "15",
            "--playlist-end",
            str(max(1, min(max_items, 256))),
            "--",
            validated,
        ]
        try:
            async with self._semaphore:
                data = await self._run_ytdlp_json(args, timeout_s=45.0, settings=settings)
        except ExtractionError:
            if _should_peek_http(validated):
                res = await self._fetch_http_peek_or_text(
                    validated,
                    settings,
                    http_client=http_client,
                    timeout_s=HTTP_PEEK_TIMEOUT_SECONDS,
                    max_bytes=MAX_M3U_PLAYLIST_BYTES,
                    read_all_text=True,
                )
                if res is not None and res[1] < 400 and "#EXTM3U" in res[3].upper() and not is_hls_media_manifest(res[3]):
                    tracks = expand_m3u_text(
                        res[3],
                        base_url=res[0],
                        audio_extensions=settings.defaults.audioExtensions,
                        max_items=max_items,
                    )
                    if tracks:
                        return await self._validate_m3u_entries(tracks, settings, max_items=max_items)
            raise

        raw_entries = data.get("entries")
        if raw_entries is None:
            raw_entries = [data]

        playlist_is_sc = is_soundcloud_url(validated)
        playlist_thumb = extract_thumbnail_from_info(data)
        results: list[PlaylistEntrySource] = []
        for entry in raw_entries[:max_items]:
            if not isinstance(entry, dict):
                continue
            item_url = entry.get("webpage_url") or entry.get("url")
            if not item_url:
                continue
            if not str(item_url).startswith(("http://", "https://")):
                ie_key = str(entry.get("ie_key") or "").lower()
                if ie_key.startswith("youtube") or "youtube" in validated.lower():
                    item_url = f"https://www.youtube.com/watch?v={item_url}"
                elif (ie_key.startswith("soundcloud") or playlist_is_sc) and str(item_url).startswith("/"):
                    item_url = f"https://soundcloud.com{item_url}"
                else:
                    continue
            duration_raw = entry.get("duration")
            duration = float(duration_raw) if isinstance(duration_raw, (int, float)) and duration_raw >= 0 else 0.0
            is_live = bool(entry.get("live_status") == "is_live" or entry.get("is_live"))
            item_url_str = str(item_url)
            if is_live:
                detected: MediaType = "live"
            elif playlist_is_sc or is_soundcloud_url(item_url_str):
                detected = "audio"
            else:
                detected = infer_media_type_hint(item_url_str, settings.defaults.audioExtensions)
            thumb_url = extract_thumbnail_from_info(entry, fallback_url=item_url_str) or playlist_thumb
            chapters = extract_chapters_from_info(entry)
            has_subs = settings.enableSubtitles and detect_has_subtitles_from_info(entry, item_url_str)
            skip_segs: list[list[float]] = []
            if settings.enableSponsorBlock:
                vid = extract_youtube_video_id(item_url_str)
                if vid:
                    skip_segs = await self.fetch_sponsorblock_segments(vid)

            results.append(
                PlaylistEntrySource(
                    url=item_url_str,
                    title=str(entry.get("title") or item_url_str)[:160],
                    artist=str(entry.get("uploader") or entry.get("channel") or "")[:120],
                    duration=duration,
                    mediaType=detected,
                    thumbnailUrl=thumb_url,
                    hasSubtitles=has_subs,
                    chapters=chapters,
                    skipSegments=skip_segs,
                )
            )
        return results
