from __future__ import annotations

import asyncio
import gzip
import logging
import math
import os
import re
import shutil
import tempfile
import time
import traceback
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlparse, urlsplit, urlunsplit

logger = logging.getLogger(__name__)

# Only compress genuinely compressible text/manifest/JSON payloads; NEVER waste CPU re-compressing
# already-compressed binary video/audio/image streams or buffering SSE event streams.
COMPRESSIBLE_CONTENT_TYPE_PREFIXES: tuple[str, ...] = (
    "application/json",
    "application/vnd.apple.mpegurl",
    "application/x-mpegurl",
    "application/javascript",
    "application/manifest+json",
    "application/xml",
    "image/svg+xml",
    "text/html",
    "text/plain",
    "text/css",
    "text/javascript",
    "text/vtt",
    "text/csv",
    "text/markdown",
)
NEVER_COMPRESS_PREFIXES: tuple[str, ...] = (
    "video/",
    "audio/",
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
    "application/octet-stream",
    "text/event-stream",
)

ROUTE_GROUPS: tuple[str, ...] = (
    "hls_proxy",
    "media_resolve",
    "transcode",
    "catalog_api",
    "other",
)

LATENCY_WINDOW_SECONDS = 300.0  # 5-minute rolling percentile window
LATENCY_MAX_SAMPLES_PER_GROUP = 512
THROUGHPUT_WINDOW_SECONDS = 10  # 10-second rolling Mbit/s meter
MAX_RECENT_ERRORS = 40
MAX_RECENT_ERRORS_SNAPSHOT = 25
MAX_ERROR_EVENTS = 120
MAX_ERROR_EVENTS_SNAPSHOT = 100
TMP_DISK_USAGE_CACHE_TTL_SECONDS = 15.0
SLOW_REQUEST_LOG_THRESHOLD_MS = 1500.0

MAX_DIAGNOSTIC_URL_LEN = 260
MAX_DIAGNOSTIC_DETAIL_LEN = 600
MAX_DIAGNOSTIC_TRACEBACK_LEN = 900
MAX_DIAGNOSTIC_MESSAGE_LEN = 180
MAX_DIAGNOSTIC_ROUTE_LEN = 180
MAX_DIAGNOSTIC_HINT_LEN = 300

_REDACTED = "[REDACTED]"
_SENSITIVE_QUERY_KEYS: frozenset[str] = frozenset(
    {
        "api_key",
        "apikey",
        "token",
        "x-emby-token",
        "x-plex-token",
        "x_emby_token",
        "x_plex_token",
        "password",
        "passwd",
        "pwd",
        "key",
        "sig",
        "signature",
        "auth",
        "secret",
        "pass",
        "access_token",
        "refresh_token",
        "id_token",
        "authorization",
        "client_secret",
        "tt_chain_token",
        "sid_tt",
        "sessionid",
    }
)
_SENSITIVE_QUERY_SUFFIXES: tuple[str, ...] = (
    "_token",
    "_secret",
    "_key",
    "_password",
    "_sig",
)
_SUBSONIC_SENSITIVE_KEYS: frozenset[str] = frozenset({"u", "t", "s", "p"})

_DISCORD_WEBHOOK_PATH_RE = re.compile(
    r"(/api/(?:v\d+/)?webhooks/)[^/\s?#]+(?:/[^/\s?#]+)?",
    re.IGNORECASE,
)
_EMBEDDED_HTTP_URL_RE = re.compile(r"https?://[^\s'\"<>)}\]]+", re.IGNORECASE)
_SCHEME_USERINFO_RE = re.compile(
    r"\b((?:https?|socks5h?|socks4a?|rtsp|rtmp|ftp)://)([^/\s@]+)@",
    re.IGNORECASE,
)
_RELATIVE_SUBSONIC_RE = re.compile(r"/rest/[^\s'\"<>)}\]]*\?[^\s'\"<>)}\]]+", re.IGNORECASE)
_REQUESTS_DEP_WARN_RE = re.compile(
    r"(?:[^\s:]+:\d+:\s*)?RequestsDependencyWarning:(?:[^\r\n]*?(?:\r?\n\s*|\s+)warnings\.warn\(|[^\r\n]*)",
    re.IGNORECASE,
)
_COOKIE_QUOTED_KV_RE = re.compile(
    r"""(?i)(['"](?:set-)?cookie['"]\s*:\s*)(['"])[^'"]*\2"""
)
_COOKIE_HEADER_RE = re.compile(r"(?i)\b((?:set-)?cookie\s*:\s*)([^\r\n]+)")
_AUTH_HEADER_RE = re.compile(
    r"(?i)\b(authorization\s*[:=]\s*)(?:(?:bearer|basic|mediabrowser|emby|token)\s+)?[^\s,'\";)}\]]+"
)
_BEARER_TOKEN_RE = re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}")
_SENSITIVE_HEADER_OR_KV_RE = re.compile(
    r"(?i)\b(api_key|apikey|token|x-emby-token|x-plex-token|x-vrvideo-internal-token|"
    r"set-cookie|cookie|tt_chain_token|sid_tt|sessionid|"
    r"password|passwd|pwd|signature|auth|secret|access_token|refresh_token|client_secret)"
    r"(\s*[:=]\s*)([^\s&'\",;)}\]]+)"
)
_QUERY_SHORT_SECRET_RE = re.compile(
    r"(?i)([?&])(key|sig|pass)(=)([^\s&'\",;)}\]]+)"
)


def _cap_string(text: str, max_len: int) -> str:
    if max_len <= 0 or len(text) <= max_len:
        return text
    if max_len <= 3:
        return text[:max_len]
    return text[: max_len - 3].rstrip() + "..."


def _is_sensitive_query_key(key: str, *, is_subsonic_rest: bool) -> bool:
    k_low = (key or "").strip().lower()
    if not k_low:
        return False
    if k_low in _SENSITIVE_QUERY_KEYS:
        return True
    if k_low.endswith(_SENSITIVE_QUERY_SUFFIXES):
        return True
    if is_subsonic_rest and k_low in _SUBSONIC_SENSITIVE_KEYS:
        return True
    return False


def sanitize_diagnostic_url(raw_url: str, *, _depth: int = 0) -> str:
    """Return a privacy-safe diagnostic URL with credentials, tokens & webhooks redacted and length capped."""
    cleaned = " ".join(str(raw_url or "").split()).strip()
    if not cleaned:
        return ""

    # Plain host/token without scheme, path, or query
    if "://" not in cleaned and not cleaned.startswith("/") and "?" not in cleaned:
        if "@" in cleaned:
            cleaned = f"***@{cleaned.rsplit('@', 1)[-1]}"
        return _cap_string(cleaned, MAX_DIAGNOSTIC_URL_LEN)

    try:
        parsed = urlsplit(cleaned)
    except ValueError:
        fallback = _SCHEME_USERINFO_RE.sub(r"\1***@", cleaned)
        fallback = _DISCORD_WEBHOOK_PATH_RE.sub(rf"\1{_REDACTED}", fallback)
        fallback = _SENSITIVE_HEADER_OR_KV_RE.sub(rf"\1\2{_REDACTED}", fallback)
        fallback = _QUERY_SHORT_SECRET_RE.sub(rf"\1\2\3{_REDACTED}", fallback)
        return _cap_string(fallback, MAX_DIAGNOSTIC_URL_LEN)

    netloc = parsed.netloc
    if "@" in netloc:
        netloc = f"***@{netloc.rsplit('@', 1)[-1]}"

    path = _DISCORD_WEBHOOK_PATH_RE.sub(rf"\1{_REDACTED}", parsed.path or "")
    is_subsonic_rest = "/rest/" in path.lower()

    sanitized_query = ""
    if parsed.query:
        pairs = parse_qsl(parsed.query, keep_blank_values=True)
        out_pairs: list[str] = []
        for k, v in pairs:
            if _is_sensitive_query_key(k, is_subsonic_rest=is_subsonic_rest):
                out_pairs.append(f"{k}={_REDACTED}")
            elif "://" in v and _depth < 2:
                out_pairs.append(f"{k}={sanitize_diagnostic_url(v, _depth=_depth + 1)}")
            else:
                safe_v = _SCHEME_USERINFO_RE.sub(r"\1***@", v)
                safe_v = _DISCORD_WEBHOOK_PATH_RE.sub(rf"\1{_REDACTED}", safe_v)
                out_pairs.append(f"{k}={safe_v}")
        sanitized_query = "&".join(out_pairs)

    # Drop URL fragments to prevent leaking OAuth/client-side tokens
    rebuilt = urlunsplit((parsed.scheme, netloc, path, sanitized_query, ""))
    return _cap_string(rebuilt, MAX_DIAGNOSTIC_URL_LEN)


def sanitize_diagnostic_text(
    raw: str,
    *,
    max_len: int = MAX_DIAGNOSTIC_DETAIL_LEN,
    preserve_newlines: bool = False,
) -> str:
    """Redact URLs, credentials, tokens, headers & Discord webhooks from diagnostic text and cap length."""
    text = str(raw or "")
    if not text:
        return ""

    def _replace_http_url(match: re.Match[str]) -> str:
        token = match.group(0)
        trailing = ""
        while token and token[-1] in ".,;:!?":
            trailing = token[-1] + trailing
            token = token[:-1]
        return sanitize_diagnostic_url(token) + trailing

    text = _REQUESTS_DEP_WARN_RE.sub("", text)
    text = _EMBEDDED_HTTP_URL_RE.sub(_replace_http_url, text)
    text = _SCHEME_USERINFO_RE.sub(r"\1***@", text)
    text = _RELATIVE_SUBSONIC_RE.sub(lambda m: sanitize_diagnostic_url(m.group(0)), text)
    text = _DISCORD_WEBHOOK_PATH_RE.sub(rf"\1{_REDACTED}", text)
    text = _COOKIE_QUOTED_KV_RE.sub(rf"\1\2{_REDACTED}\2", text)
    text = _COOKIE_HEADER_RE.sub(rf"\1{_REDACTED}", text)
    text = _AUTH_HEADER_RE.sub(rf"\1{_REDACTED}", text)
    text = _BEARER_TOKEN_RE.sub(rf"\1 {_REDACTED}", text)
    text = _SENSITIVE_HEADER_OR_KV_RE.sub(rf"\1\2{_REDACTED}", text)
    text = _QUERY_SHORT_SECRET_RE.sub(rf"\1\2\3{_REDACTED}", text)

    if preserve_newlines:
        lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
        normalized = "\n".join(lines).strip()
    else:
        normalized = " ".join(text.split()).strip()

    return _cap_string(normalized, max_len)


def _infer_platform_from_route(route: str) -> str:
    """Infer client platform ('pc', 'android', 'ios', or '') from an HTTP route path."""
    path = (route or "").split("?", 1)[0].strip().lower()
    if not path:
        return ""
    segments = [seg for seg in path.split("/") if seg]
    for seg in segments:
        if seg in ("pc", "android", "ios"):
            return seg
    if "quest" in segments:
        return "android"
    return ""


def _infer_error_hint(
    source: str,
    status_code: int,
    upstream_status: int,
    message: str,
    detail: str,
    target_url: str,
) -> str:
    """Produce a concise actionable admin diagnosis hint for Cockpit Status.vue."""
    st = int(status_code or 0)
    up = int(upstream_status or 0)
    src_low = (source or "").strip().lower()
    url_low = (target_url or "").strip().lower()
    blob = f"{message or ''} {detail or ''}".lower()

    # 1. Anonymous Jellyfin HLS transcode 401
    if (up == 401 or st == 401) and (
        "/main.m3u8" in url_low
        or "/master.m3u8" in url_low
        or "/videos/" in url_low
        or "jellyfin" in blob
    ):
        return (
            "Anonymous Jellyfin server rejected native HLS transcoding (HTTP 401). "
            "Add a Jellyfin API key or rely on Direct-Play / NS8 mobile transcode."
        )

    # 1b. Thumbnail-specific rate limits & unsupported formats
    if "thumb" in src_low:
        if up == 429 or st == 429 or "429" in blob or "too many requests" in blob:
            return (
                "Image CDN rate-limited thumbnail fetches (HTTP 429). "
                "Automatic per-host throttling and cooldown are active; wait briefly and retry."
            )
        if st == 415 or up == 415:
            return (
                "Thumbnail URL returned an unsupported non-image or raw SVG format (HTTP 415). "
                "Use a direct PNG, JPEG, or WebP cover image URL."
            )

    # 1c. Cloudflare / Turnstile anti-bot challenges & unsupported non-video webpages
    if "cloudflare" in blob or "turnstile" in blob or "generic:impersonate" in blob:
        return (
            "Origin blocked headless access with a Cloudflare anti-bot or Turnstile challenge. "
            "Automatic TLS impersonation retry failed or an interactive browser check is required."
        )

    if "unsupported url" in blob or "no video formats found" in blob:
        return (
            "Webpage is DRM-protected, behind a login portal, or has no public video stream extractable by yt-dlp. "
            "Use a direct media URL or a supported platform instead."
        )

    # 2. Generic authentication / authorization errors
    if up == 401 or st == 401:
        return "Upstream requires authentication (HTTP 401). Verify API key, credentials, or cookies for this source."

    if up == 403 or st == 403:
        if "bot" in blob or "sign in" in blob or "cookies" in blob:
            return "Upstream triggered an anti-bot or sign-in check (HTTP 403). Refresh cookies or update yt-dlp."
        return "Upstream denied access (HTTP 403). Check geo-restrictions, expired signed URLs, or hotlink headers."

    # 3. yt-dlp / resolver diagnostics
    is_resolver_source = (
        src_low in ("yt-dlp", "ytdlp", "resolver")
        or src_low.startswith("resolver:")
    )
    is_resolver = (
        is_resolver_source
        or src_low in ("media_resolve", "relay")
        or "yt-dlp" in blob
    )
    if is_resolver:
        if "not a bot" in blob or "sign in to confirm" in blob or "captcha" in blob or "cookies" in blob:
            return "Extractor hit anti-bot or sign-in verification. Upload fresh browser cookies or update yt-dlp in Settings."
        if "timed out" in blob or "timeout" in blob:
            return "Media extraction timed out. Upstream site was slow or host I/O was busy; request retries automatically."
        if "private video" in blob or "unavailable" in blob or "geo" in blob or "removed" in blob:
            return "Source media is private, removed, or geo-restricted on the origin platform."
        if up == 429 or st == 429 or "429" in blob or "too many requests" in blob:
            return "Origin rate-limited extraction (HTTP 429). Wait briefly or configure cookies/proxy for this provider."
        if "extract" in blob or is_resolver_source:
            return "Media URL extraction failed. Update yt-dlp in Settings or verify that the source URL is publicly playable."

    # 4. Rate limits
    if st == 429 or up == 429:
        return "Upstream or relay rate limit triggered (HTTP 429). Reduce request rate or retry after cooldown."

    # 5. Missing / expired targets
    if up in (404, 410) or st in (404, 410):
        if "hls" in src_low or ".m3u8" in url_low or ".ts" in url_low or ".m4s" in url_low:
            return "HLS playlist or segment returned 404/410. Stream may be offline or signed segment URL expired."
        return "Origin returned 404/410 Not Found. Media item may be removed or its signed stream URL expired."

    # 6. Mid-stream truncation / socket resets
    if (
        "mid-stream" in blob
        or "remoteprotocolerror" in blob
        or "content-length" in blob
        or "incomplete" in blob
        or "connection reset" in blob
        or "peer closed" in blob
    ):
        return (
            "Upstream closed the connection mid-stream before transfer completed. "
            "Mid-stream Range resume could not recover; verify origin server stability."
        )

    if "readtimeout" in blob or "connecttimeout" in blob or "timed out" in blob or "timeout" in blob:
        return "Upstream stalled or timed out while delivering media data. Check origin responsiveness and network path."

    # 7. Genuine unhandled 500
    if st == 500 and ("unhandled" in blob or up == 0):
        return "Unhandled backend exception (HTTP 500). Inspect the stack trace and route details below to diagnose the bug."

    # 8. Upstream 502 / 503 / 504 drops
    if up in (502, 503, 504) or st in (502, 503, 504):
        if "hls" in src_low:
            return (
                "Upstream HLS origin dropped or returned 5xx. Transient blips use stale-if-error grace; "
                "persistent errors indicate an origin outage."
            )
        if "thumb" in src_low:
            return "Thumbnail origin failed or timed out (502). Client falls back gracefully; verify image host availability."
        if "transcode" in src_low:
            return "FFmpeg transcode or upstream input failed. Check FFmpeg logs, /tmp RAM usage, and codec compatibility."
        return "Upstream media server dropped the connection or returned 502/503/504. Check origin health and network reachability."

    # 9. Generic fallbacks
    if st >= 500 or up >= 500:
        return "Server or upstream returned a 5xx error. Review route, redacted target URL, and error details for root cause."
    if 400 <= st < 500 or 400 <= up < 500:
        return "Request was rejected with a 4xx status. Verify URL parameters, permissions, and upstream configuration."
    return ""


def _classify_error_severity(
    status_code: int,
    upstream_status: int = 0,
    message: str = "",
) -> str:
    """Return 'critical' for 500 or >=503/unhandled 500, 'error' for other 5xx/502, 'warning' for 4xx."""
    st = int(status_code or 0)
    up = int(upstream_status or 0)
    if st == 500 or st >= 503 or up >= 503 or (st >= 500 and "unhandled" in (message or "").lower()):
        return "critical"
    if st >= 500 or up >= 500:
        return "error"
    if 400 <= st < 500 or 400 <= up < 500:
        return "warning"
    return "error"


def _is_aborted_content_length_error(exc: BaseException) -> bool:
    """Return True if exc is (or wraps solely) Uvicorn's post-abort Content-Length RuntimeError."""
    if isinstance(exc, RuntimeError) and "response content shorter than content-length" in str(exc).lower():
        return True
    if isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        return all(_is_aborted_content_length_error(sub) for sub in exc.exceptions)
    return False


def _format_compact_traceback(
    exc: BaseException,
    *,
    max_frames: int = 4,
    max_len: int = MAX_DIAGNOSTIC_TRACEBACK_LEN,
) -> str:
    """Capture redacted last N stack frames + exception summary for genuine unhandled 500 errors."""
    try:
        raw_parts = traceback.format_exception(type(exc), exc, exc.__traceback__)
    except Exception:
        return sanitize_diagnostic_text(f"{type(exc).__name__}: {exc}", max_len=max_len)

    frame_indices = [i for i, part in enumerate(raw_parts) if part.lstrip().startswith("File ")]
    if frame_indices:
        selected_frames = [raw_parts[i] for i in frame_indices[-max(1, int(max_frames)) :]]
        tail_parts = raw_parts[frame_indices[-1] + 1 :]
    else:
        selected_frames = []
        tail_parts = [p for p in raw_parts if not p.startswith("Traceback (most recent call last):")]

    combined = "".join(selected_frames) + "".join(tail_parts)
    sanitized = sanitize_diagnostic_text(combined, max_len=4096, preserve_newlines=True)
    if len(sanitized) <= max_len:
        return sanitized
    # Keep innermost frames and final exception summary when trimming long tracebacks
    return "..." + sanitized[-(max_len - 3) :]


def is_compressible_content_type(raw_ct: str | None) -> bool:
    """Return True only for text/JSON/HLS-manifest types that actually benefit from gzip."""
    clean = (raw_ct or "").split(";", 1)[0].strip().lower()
    if not clean:
        return False
    if clean.startswith(NEVER_COMPRESS_PREFIXES):
        return False
    return clean.startswith(COMPRESSIBLE_CONTENT_TYPE_PREFIXES)


def classify_route_group(path: str) -> str:
    """Map an HTTP request path into a low-cardinality telemetry group (never leaks URLs/tokens)."""
    p = (path or "").strip()
    if p.startswith("/api/v1/hls/"):
        return "hls_proxy"
    if p.startswith(("/api/v1/transcode/",)) or (
        p.startswith("/api/v1/rooms/") and ("/program.m3u8" in p or "/program/" in p)
    ):
        return "transcode"
    if p.startswith(("/api/v1/s/", "/api/v1/m/", "/api/v1/dyn/", "/api/v1/r/", "/api/v1/live/")) or p == "/api/v1/r":
        return "media_resolve"
    if p.startswith("/api/v1/rooms/") and (
        "/s/" in p or "/pc/" in p or "/android/" in p or "/ios/" in p
    ):
        return "media_resolve"
    if p.startswith(
        (
            "/api/v1/config.json",
            "/api/v1/catalog.json",
            "/api/v1/server-lists/",
            "/api/v1/search",
            "/api/v1/series",
            "/api/v1/radio/",
            "/api/v1/thumb/",
            "/api/v1/subs/",
            "/api/v1/community",
        )
    ) or (p.startswith("/api/v1/rooms/") and p.endswith("/state.json")):
        return "catalog_api"
    return "other"


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return round(sorted_vals[0], 1)
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    lo = math.floor(k)
    hi = min(len(sorted_vals) - 1, math.ceil(k))
    if lo == hi:
        return round(sorted_vals[lo], 1)
    frac = k - lo
    return round(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac, 1)


@dataclass(slots=True)
class _ErrorRecord:
    key: tuple[str, int, str, str]
    id: str
    severity: str
    source: str
    status_code: int
    upstream_status: int
    host: str
    target_url: str
    method: str
    route: str
    platform: str
    duration_ms: float
    error_type: str
    message: str
    detail: str
    traceback: str
    hint: str
    count: int
    first_seen_unix: float
    last_seen_unix: float


class ServerTelemetry:
    """Lightweight privacy-safe live server telemetry: latencies, throughput, errors & container health.

    Stores ZERO client IPs, ZERO usernames, and ZERO secret query parameters/tokens.
    """

    def __init__(self, *, clock=time.monotonic, wall_clock=time.time) -> None:
        self._clock = clock
        self._wall_clock = wall_clock
        self._started_mono: float = self._clock()
        self._started_unix: float = self._wall_clock()

        self._latencies: dict[str, deque[tuple[float, float]]] = {
            grp: deque(maxlen=LATENCY_MAX_SAMPLES_PER_GROUP) for grp in ROUTE_GROUPS
        }
        self._request_counts: dict[str, int] = {grp: 0 for grp in ROUTE_GROUPS}
        self._status_counts: dict[str, int] = {
            "2xx": 0,
            "304": 0,
            "3xx": 0,
            "4xx": 0,
            "5xx": 0,
            "502": 0,
            "429": 0,
        }
        self._recent_requests: deque[tuple[float, int]] = deque(maxlen=4096)

        self.active_streams: int = 0
        self.total_requests: int = 0
        self.total_egress_bytes: int = 0
        self._egress_buckets: deque[list[int]] = deque(maxlen=60)  # [unix_sec, bytes]

        self._errors: dict[tuple[str, int, str, str], _ErrorRecord] = {}
        self._error_events: deque[dict[str, Any]] = deque(maxlen=MAX_ERROR_EVENTS)
        self._next_group_id: int = 0
        self._next_event_id: int = 0

        self.event_loop_lag_ms: float = 0.0
        self._loop_lag_samples: deque[tuple[float, float]] = deque(maxlen=180)

        self._prev_cpu_time: float = self._read_process_cpu_seconds()
        self._prev_cpu_mono: float = self._clock()
        self._last_cpu_pct: float = 0.0

        self._tmp_usage_cached_at: float = float("-inf")
        self._tmp_usage_cached_path: str = ""
        self._tmp_usage_cached_values: tuple[int, int] = (0, 0)

    @staticmethod
    def _read_process_cpu_seconds() -> float:
        try:
            t = os.times()
            return float(t.user + t.system)
        except Exception:
            return 0.0

    def record_egress_bytes(self, nbytes: int) -> None:
        if nbytes <= 0:
            return
        self.total_egress_bytes += nbytes
        sec = int(self._clock())
        if self._egress_buckets and self._egress_buckets[-1][0] == sec:
            self._egress_buckets[-1][1] += nbytes
        else:
            self._egress_buckets.append([sec, nbytes])

    def current_egress_mbps(self) -> float:
        now_sec = int(self._clock())
        cutoff = now_sec - THROUGHPUT_WINDOW_SECONDS
        total_bytes = sum(b for s, b in self._egress_buckets if s > cutoff)
        if total_bytes <= 0:
            return 0.0
        return round((total_bytes * 8.0) / (THROUGHPUT_WINDOW_SECONDS * 1_000_000.0), 2)

    def record_request(self, route_group: str, status_code: int, duration_ms: float) -> None:
        grp = route_group if route_group in self._latencies else "other"
        now = self._clock()
        self.total_requests += 1
        self._request_counts[grp] += 1
        self._latencies[grp].append((now, max(0.0, float(duration_ms))))
        self._recent_requests.append((now, int(status_code)))

        if status_code == 304:
            self._status_counts["304"] += 1
        elif 200 <= status_code < 300:
            self._status_counts["2xx"] += 1
        elif 300 <= status_code < 400:
            self._status_counts["3xx"] += 1
        elif 400 <= status_code < 500:
            self._status_counts["4xx"] += 1
            if status_code == 429:
                self._status_counts["429"] += 1
        elif status_code >= 500:
            self._status_counts["5xx"] += 1
            if status_code == 502:
                self._status_counts["502"] += 1

    def record_error(
        self,
        *,
        source: str,
        status_code: int,
        message: str,
        url_or_host: str = "",
        route: str = "",
        method: str = "",
        platform: str = "",
        detail: str = "",
        error_type: str = "",
        traceback_text: str = "",
        upstream_status: int = 0,
        duration_ms: float = 0.0,
        hint: str = "",
    ) -> None:
        """Record a privacy-safe grouped & chronological diagnostic error into bounded RAM ringbuffers."""
        clean_src = (source or "backend").strip().lower()[:32]
        clean_st = int(status_code)
        clean_up_st = max(0, int(upstream_status or 0))
        clean_msg = sanitize_diagnostic_text(
            message or "Unknown error",
            max_len=MAX_DIAGNOSTIC_MESSAGE_LEN,
        ) or "Unknown error"

        host = ""
        target_url = ""
        raw_h = (url_or_host or "").strip()
        if raw_h:
            if "://" in raw_h:
                try:
                    host = (urlparse(raw_h).hostname or "").lower()[:96]
                except ValueError:
                    host = ""
                target_url = sanitize_diagnostic_url(raw_h)
            else:
                host_part = raw_h.split("/", 1)[0].split("?", 1)[0]
                if "@" in host_part:
                    host_part = host_part.rsplit("@", 1)[-1]
                host = host_part.lower()[:96]
                if "/" in raw_h or "?" in raw_h:
                    target_url = sanitize_diagnostic_url(raw_h)

        raw_route = (route or "").strip()
        if raw_route:
            clean_route = _cap_string(
                sanitize_diagnostic_url(raw_route) if ("?" in raw_route or "://" in raw_route) else " ".join(raw_route.split()),
                MAX_DIAGNOSTIC_ROUTE_LEN,
            )
        else:
            clean_route = ""

        clean_method = (method or "").strip().upper()[:12]
        raw_plat = (platform or "").strip().lower()
        if raw_plat in ("pc", "android", "ios"):
            clean_platform = raw_plat
        elif raw_plat == "quest":
            clean_platform = "android"
        else:
            clean_platform = _infer_platform_from_route(clean_route)

        clean_error_type = " ".join((error_type or "").split())[:64]
        clean_detail = sanitize_diagnostic_text(detail, max_len=MAX_DIAGNOSTIC_DETAIL_LEN) if detail else ""
        clean_traceback = (
            sanitize_diagnostic_text(
                traceback_text,
                max_len=MAX_DIAGNOSTIC_TRACEBACK_LEN,
                preserve_newlines=True,
            )
            if traceback_text
            else ""
        )
        clean_duration_ms = round(max(0.0, float(duration_ms or 0.0)), 1)

        if hint:
            clean_hint = sanitize_diagnostic_text(hint, max_len=MAX_DIAGNOSTIC_HINT_LEN)
        else:
            clean_hint = _cap_string(
                _infer_error_hint(
                    clean_src,
                    clean_st,
                    clean_up_st,
                    clean_msg,
                    clean_detail,
                    target_url,
                ),
                MAX_DIAGNOSTIC_HINT_LEN,
            )

        severity = _classify_error_severity(clean_st, clean_up_st, clean_msg)
        now_unix = self._wall_clock()

        # 1. Append individual chronological event (bounded deque)
        self._next_event_id += 1
        self._error_events.append(
            {
                "id": f"e-{self._next_event_id}",
                "severity": severity,
                "source": clean_src,
                "statusCode": clean_st,
                "upstreamStatus": clean_up_st,
                "host": host,
                "targetUrl": target_url,
                "method": clean_method,
                "route": clean_route,
                "platform": clean_platform,
                "durationMs": clean_duration_ms,
                "errorType": clean_error_type,
                "message": clean_msg,
                "detail": clean_detail,
                "traceback": clean_traceback,
                "hint": clean_hint,
                "timestampUnix": int(now_unix),
            }
        )

        # 2. Upsert grouped error summary (bounded dict, evicting oldest on capacity)
        key = (clean_src, clean_st, host, clean_msg)
        existing = self._errors.get(key)
        if existing is not None:
            existing.count += 1
            existing.last_seen_unix = now_unix
            existing.severity = severity
            if clean_up_st:
                existing.upstream_status = clean_up_st
            if target_url:
                existing.target_url = target_url
            if clean_method:
                existing.method = clean_method
            if clean_route:
                existing.route = clean_route
            if clean_platform:
                existing.platform = clean_platform
            if clean_duration_ms > 0.0:
                existing.duration_ms = clean_duration_ms
            if clean_error_type:
                existing.error_type = clean_error_type
            if clean_detail:
                existing.detail = clean_detail
            if clean_traceback:
                existing.traceback = clean_traceback
            if clean_hint:
                existing.hint = clean_hint
            return

        if len(self._errors) >= MAX_RECENT_ERRORS:
            oldest_key = min(self._errors.items(), key=lambda kv: kv[1].last_seen_unix)[0]
            self._errors.pop(oldest_key, None)

        self._next_group_id += 1
        self._errors[key] = _ErrorRecord(
            key=key,
            id=f"g-{self._next_group_id}",
            severity=severity,
            source=clean_src,
            status_code=clean_st,
            upstream_status=clean_up_st,
            host=host,
            target_url=target_url,
            method=clean_method,
            route=clean_route,
            platform=clean_platform,
            duration_ms=clean_duration_ms,
            error_type=clean_error_type,
            message=clean_msg,
            detail=clean_detail,
            traceback=clean_traceback,
            hint=clean_hint,
            count=1,
            first_seen_unix=now_unix,
            last_seen_unix=now_unix,
        )

    def clear_errors(self) -> int:
        n = len(self._errors)
        self._errors.clear()
        self._error_events.clear()
        return n

    def record_loop_lag(self, lag_ms: float) -> None:
        val = max(0.0, round(float(lag_ms), 2))
        self.event_loop_lag_ms = val
        self._loop_lag_samples.append((self._clock(), val))

    def _compute_cpu_percent(self) -> float:
        now_mono = self._clock()
        dt = now_mono - self._prev_cpu_mono
        if dt < 0.25:
            return self._last_cpu_pct
        now_cpu = self._read_process_cpu_seconds()
        dcpu = max(0.0, now_cpu - self._prev_cpu_time)
        self._prev_cpu_mono = now_mono
        self._prev_cpu_time = now_cpu
        self._last_cpu_pct = round(min(100.0 * (os.cpu_count() or 1), (dcpu / dt) * 100.0), 1)
        return self._last_cpu_pct

    @staticmethod
    def _read_linux_memory() -> tuple[int, int]:
        """Return (rss_or_cgroup_bytes, cgroup_limit_bytes) on Linux containers; (0, 0) otherwise."""
        rss_bytes = 0
        limit_bytes = 0
        # cgroup v2 current & max memory
        try:
            cur_p = Path("/sys/fs/cgroup/memory.current")
            if cur_p.is_file():
                rss_bytes = int(cur_p.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            pass
        try:
            max_p = Path("/sys/fs/cgroup/memory.max")
            if max_p.is_file():
                raw_max = max_p.read_text(encoding="utf-8").strip()
                if raw_max.isdigit():
                    limit_bytes = int(raw_max)
        except (OSError, ValueError):
            pass
        if rss_bytes == 0:
            try:
                status_p = Path("/proc/self/status")
                if status_p.is_file():
                    for line in status_p.read_text(encoding="utf-8").splitlines():
                        if line.startswith("VmRSS:"):
                            parts = line.split()
                            if len(parts) >= 2 and parts[1].isdigit():
                                rss_bytes = int(parts[1]) * 1024
                            break
            except (OSError, ValueError):
                pass
        return rss_bytes, limit_bytes

    @staticmethod
    def _read_open_fds() -> int:
        try:
            fd_dir = Path("/proc/self/fd")
            if fd_dir.is_dir():
                return sum(1 for _ in fd_dir.iterdir())
        except OSError:
            pass
        return 0

    def collect_system_health(self, tmp_dir: Path | None = None) -> dict[str, Any]:
        now = self._clock()
        cutoff_5m = now - LATENCY_WINDOW_SECONDS
        recent_lags = [v for ts, v in self._loop_lag_samples if ts >= cutoff_5m]
        max_lag_5m = round(max(recent_lags), 1) if recent_lags else round(self.event_loop_lag_ms, 1)

        mem_bytes, mem_limit = self._read_linux_memory()
        open_fds = self._read_open_fds()

        cache_key = str(tmp_dir) if tmp_dir is not None else ""
        if (
            self._tmp_usage_cached_path == cache_key
            and (now - self._tmp_usage_cached_at) < TMP_DISK_USAGE_CACHE_TTL_SECONDS
        ):
            tmp_used, tmp_total = self._tmp_usage_cached_values
        else:
            target_tmp = tmp_dir if (tmp_dir is not None and tmp_dir.exists()) else Path(tempfile.gettempdir())
            tmp_used = 0
            tmp_total = 0
            try:
                du = shutil.disk_usage(str(target_tmp))
                tmp_used = int(du.used)
                tmp_total = int(du.total)
            except OSError:
                pass
            self._tmp_usage_cached_at = now
            self._tmp_usage_cached_path = cache_key
            self._tmp_usage_cached_values = (tmp_used, tmp_total)

        return {
            "uptimeSeconds": max(0, int(now - self._started_mono)),
            "startedAtUnix": int(self._started_unix),
            "memoryBytes": mem_bytes,
            "memoryLimitBytes": mem_limit,
            "cpuPercent": self._compute_cpu_percent(),
            "openFds": open_fds,
            "eventLoopLagMs": round(self.event_loop_lag_ms, 1),
            "eventLoopLagMax5mMs": max_lag_5m,
            "tmpUsedBytes": tmp_used,
            "tmpTotalBytes": tmp_total,
        }

    def snapshot(
        self,
        *,
        hls_stats: dict[str, int],
        vod_stats: dict[str, int],
        local_seg_stats: dict[str, int],
        radio_hub_stats: dict[str, int],
        dns_stats: dict[str, int],
        json_stats: dict[str, int],
        sse_clients: int,
        active_transcodes: int,
        active_program_mixers: int,
        probe_cache_entries: int,
        tmp_dir: Path | None = None,
        thumbnail_stats: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = self._clock()
        cutoff_5m = now - LATENCY_WINDOW_SECONDS
        cutoff_1m = now - 60.0

        latency_by_group: dict[str, dict[str, Any]] = {}
        for grp in ROUTE_GROUPS:
            samples = [ms for ts, ms in self._latencies[grp] if ts >= cutoff_5m]
            samples.sort()
            latency_by_group[grp] = {
                "count5m": len(samples),
                "total": self._request_counts[grp],
                "p50Ms": _percentile(samples, 50.0),
                "p95Ms": _percentile(samples, 95.0),
                "p99Ms": _percentile(samples, 99.0),
            }

        recent_5m = [st for ts, st in self._recent_requests if ts >= cutoff_5m]
        req_1m = sum(1 for ts, _ in self._recent_requests if ts >= cutoff_1m)
        err_5m = sum(1 for st in recent_5m if st >= 500)
        err_rate_5m = round((err_5m / len(recent_5m)) * 100.0, 2) if recent_5m else 0.0

        total_saved_bytes = int(hls_stats.get("bytesSaved", 0)) + int(vod_stats.get("bytesSaved", 0))
        egress_bytes = self.total_egress_bytes
        upstream_bytes_est = max(0, egress_bytes - total_saved_bytes)
        if egress_bytes > 0 and total_saved_bytes > 0:
            offload_factor = round(egress_bytes / max(1, upstream_bytes_est), 2)
            bandwidth_saved_pct = round(min(99.9, (total_saved_bytes / max(1, egress_bytes)) * 100.0), 1)
        else:
            offload_factor = 1.0
            bandwidth_saved_pct = 0.0

        def _hit_rate(hits: int, misses: int) -> float:
            tot = hits + misses
            return round((hits / tot) * 100.0, 1) if tot > 0 else 0.0

        sorted_errors = sorted(
            self._errors.values(),
            key=lambda e: e.last_seen_unix,
            reverse=True,
        )[:MAX_RECENT_ERRORS_SNAPSHOT]
        recent_errors = [
            {
                "id": e.id,
                "severity": e.severity,
                "source": e.source,
                "statusCode": e.status_code,
                "upstreamStatus": e.upstream_status,
                "host": e.host,
                "targetUrl": e.target_url,
                "method": e.method,
                "route": e.route,
                "platform": e.platform,
                "durationMs": e.duration_ms,
                "errorType": e.error_type,
                "message": e.message,
                "detail": e.detail,
                "traceback": e.traceback,
                "hint": e.hint,
                "count": e.count,
                "firstSeenUnix": int(e.first_seen_unix),
                "lastSeenUnix": int(e.last_seen_unix),
            }
            for e in sorted_errors
        ]

        error_events = [dict(ev) for ev in list(reversed(self._error_events))[:MAX_ERROR_EVENTS_SNAPSHOT]]

        dns_cache: dict[str, Any] = {
            **dns_stats,
            "hitRatePct": _hit_rate(dns_stats.get("hits", 0), dns_stats.get("misses", 0)),
        }
        if "staleHits" in dns_stats:
            dns_cache["staleHits"] = int(dns_stats.get("staleHits", 0) or 0)

        thumb_in = thumbnail_stats if isinstance(thumbnail_stats, dict) else {}
        thumbnails_cache: dict[str, int] = {
            "entries": int(thumb_in.get("entries", 0) or 0),
            "bytes": int(thumb_in.get("bytes", 0) or 0),
            "hotRamBytes": int(thumb_in.get("hotRamBytes", 0) or 0),
            "pillowConversions": int(thumb_in.get("pillowConversions", 0) or 0),
            "ffmpegConversions": int(thumb_in.get("ffmpegConversions", 0) or 0),
            "cooldownSkips": int(thumb_in.get("cooldownSkips", 0) or 0),
            "negCacheHits": int(thumb_in.get("negCacheHits", 0) or 0),
            "diskHydrated": int(thumb_in.get("diskHydrated", 0) or 0),
        }

        return {
            "live": {
                "activeStreams": self.active_streams,
                "sseClients": int(sse_clients),
                "activeTranscodes": int(active_transcodes),
                "activeProgramMixers": int(active_program_mixers),
                "requestsPerMin": req_1m,
                "totalRequests": self.total_requests,
                "errorRate5mPct": err_rate_5m,
                "egressMbps": self.current_egress_mbps(),
                "totalEgressBytes": egress_bytes,
                "totalSavedBytes": total_saved_bytes,
                "bandwidthSavedPct": bandwidth_saved_pct,
                "offloadFactor": offload_factor,
            },
            "statusCounts": dict(self._status_counts),
            "latency": latency_by_group,
            "caches": {
                "hls": {
                    **hls_stats,
                    "hitRatePct": _hit_rate(hls_stats.get("hits", 0), hls_stats.get("misses", 0)),
                },
                "vodRange": {
                    **vod_stats,
                    "hitRatePct": _hit_rate(vod_stats.get("hits", 0), vod_stats.get("misses", 0)),
                },
                "localSegments": {
                    **local_seg_stats,
                    "hitRatePct": _hit_rate(local_seg_stats.get("hits", 0), local_seg_stats.get("misses", 0)),
                },
                "radioFanout": dict(radio_hub_stats),
                "dns": dns_cache,
                "json": {
                    **json_stats,
                    "hitRatePct": _hit_rate(json_stats.get("hits", 0), json_stats.get("misses", 0)),
                },
                "thumbnails": thumbnails_cache,
                "probeEntries": int(probe_cache_entries),
            },
            "system": self.collect_system_health(tmp_dir=tmp_dir),
            "recentErrors": recent_errors,
            "errorEvents": error_events,
        }

    def format_prometheus_metrics(
        self,
        snapshot: dict[str, Any] | None = None,
        *,
        dns_stats: dict[str, Any] | None = None,
        thumbnail_stats: dict[str, Any] | None = None,
    ) -> str:
        """Render DNS stale-hit and thumbnail proxy cache metrics in Prometheus text exposition format."""
        return format_prometheus_metrics(
            snapshot,
            dns_stats=dns_stats,
            thumbnail_stats=thumbnail_stats,
        )


def format_prometheus_metrics(
    snapshot: dict[str, Any] | None = None,
    *,
    dns_stats: dict[str, Any] | None = None,
    thumbnail_stats: dict[str, Any] | None = None,
) -> str:
    """Render DNS stale-hit and thumbnail proxy cache metrics in Prometheus text exposition format."""
    caches = snapshot.get("caches", {}) if isinstance(snapshot, dict) else {}
    dns_in = dns_stats if isinstance(dns_stats, dict) else (caches.get("dns", {}) if isinstance(caches, dict) else {})
    thumb_in = (
        thumbnail_stats
        if isinstance(thumbnail_stats, dict)
        else (caches.get("thumbnails", {}) if isinstance(caches, dict) else {})
    )

    dns_stale_hits = int(dns_in.get("staleHits", 0) or 0) if isinstance(dns_in, dict) else 0
    thumb_entries = int(thumb_in.get("entries", 0) or 0) if isinstance(thumb_in, dict) else 0
    thumb_bytes = int(thumb_in.get("bytes", 0) or 0) if isinstance(thumb_in, dict) else 0
    thumb_pillow = int(thumb_in.get("pillowConversions", 0) or 0) if isinstance(thumb_in, dict) else 0
    thumb_ffmpeg = int(thumb_in.get("ffmpegConversions", 0) or 0) if isinstance(thumb_in, dict) else 0
    thumb_cooldown_skips = int(thumb_in.get("cooldownSkips", 0) or 0) if isinstance(thumb_in, dict) else 0

    lines = [
        "# HELP vrvideo_dns_stale_hits_total Total SSRF DNS stale-if-error fallback hits during transient resolver failures.",
        "# TYPE vrvideo_dns_stale_hits_total counter",
        f"vrvideo_dns_stale_hits_total {dns_stale_hits}",
        "# HELP vrvideo_thumbnail_cache_entries Number of cached thumbnails currently tracked by the thumbnail proxy.",
        "# TYPE vrvideo_thumbnail_cache_entries gauge",
        f"vrvideo_thumbnail_cache_entries {thumb_entries}",
        "# HELP vrvideo_thumbnail_cache_bytes Total bytes stored in the thumbnail proxy cache.",
        "# TYPE vrvideo_thumbnail_cache_bytes gauge",
        f"vrvideo_thumbnail_cache_bytes {thumb_bytes}",
        "# HELP vrvideo_thumbnail_conversions_total Total thumbnail image conversions partitioned by engine.",
        "# TYPE vrvideo_thumbnail_conversions_total counter",
        f'vrvideo_thumbnail_conversions_total{{engine="pillow"}} {thumb_pillow}',
        f'vrvideo_thumbnail_conversions_total{{engine="ffmpeg"}} {thumb_ffmpeg}',
        "# HELP vrvideo_thumbnail_cooldown_skips_total Total thumbnail requests short-circuited by per-host HTTP 429 cooldown.",
        "# TYPE vrvideo_thumbnail_cooldown_skips_total counter",
        f"vrvideo_thumbnail_cooldown_skips_total {thumb_cooldown_skips}",
    ]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Pure-ASGI Middlewares (zero BaseHTTPMiddleware streaming overhead!)
# ---------------------------------------------------------------------------


class SelectiveGZipMiddleware:
    """Fast pure-ASGI GZip middleware that compresses ONLY text/JSON/M3U8 payloads at level 4.

    Never wastes CPU re-compressing video/audio/image streams or buffering SSE event streams.
    """

    def __init__(self, app: Any, *, minimum_size: int = 1024, compresslevel: int = 4) -> None:
        self.app = app
        self.minimum_size = max(256, int(minimum_size))
        self.compresslevel = max(1, min(9, int(compresslevel)))

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        method = str(scope.get("method") or "GET").upper()
        if method == "HEAD":
            await self.app(scope, receive, send)
            return

        accept_enc = ""
        for k, v in scope.get("headers") or ():
            if k.lower() == b"accept-encoding":
                accept_enc = v.decode("latin-1", errors="ignore").lower()
                break
        if "gzip" not in accept_enc:
            await self.app(scope, receive, send)
            return

        start_msg: dict[str, Any] | None = None
        should_compress = False
        buffered_chunks: list[bytes] = []

        async def _send_wrapper(message: dict[str, Any]) -> None:
            nonlocal start_msg, should_compress
            msg_type = message.get("type")

            if msg_type == "http.response.start":
                status = int(message.get("status", 200))
                raw_headers: list[tuple[bytes, bytes]] = list(message.get("headers") or [])
                ct = ""
                has_ce = False
                declared_len: int | None = None
                for hk, hv in raw_headers:
                    hkl = hk.lower()
                    if hkl == b"content-type":
                        ct = hv.decode("latin-1", errors="ignore")
                    elif hkl == b"content-encoding":
                        has_ce = True
                    elif hkl == b"content-length":
                        try:
                            declared_len = int(hv.decode("latin-1").strip())
                        except ValueError:
                            declared_len = None

                if (
                    status not in (204, 304)
                    and not has_ce
                    and is_compressible_content_type(ct)
                    and (declared_len is None or declared_len >= self.minimum_size)
                ):
                    should_compress = True
                    start_msg = message
                    return

                should_compress = False
                await send(message)
                return

            if msg_type == "http.response.body" and should_compress and start_msg is not None:
                body = message.get("body") or b""
                more_body = bool(message.get("more_body", False))
                if body:
                    buffered_chunks.append(body)
                if more_body:
                    return

                full_body = b"".join(buffered_chunks)
                buffered_chunks.clear()
                orig_headers = list(start_msg.get("headers") or [])
                if len(full_body) < self.minimum_size:
                    await send(start_msg)
                    await send({"type": "http.response.body", "body": full_body, "more_body": False})
                    start_msg = None
                    return

                compressed = gzip.compress(full_body, compresslevel=self.compresslevel)
                new_headers: list[tuple[bytes, bytes]] = []
                has_vary = False
                for hk, hv in orig_headers:
                    hkl = hk.lower()
                    if hkl == b"content-length":
                        continue
                    if hkl == b"vary":
                        has_vary = True
                        val = hv.decode("latin-1", errors="ignore")
                        if "accept-encoding" not in val.lower():
                            hv = f"{val}, Accept-Encoding".encode("latin-1")
                    new_headers.append((hk, hv))
                new_headers.append((b"content-encoding", b"gzip"))
                new_headers.append((b"content-length", str(len(compressed)).encode("latin-1")))
                if not has_vary:
                    new_headers.append((b"vary", b"Accept-Encoding"))

                await send(
                    {
                        "type": "http.response.start",
                        "status": start_msg["status"],
                        "headers": new_headers,
                    }
                )
                await send({"type": "http.response.body", "body": compressed, "more_body": False})
                start_msg = None
                return

            await send(message)

        await self.app(scope, receive, _send_wrapper)


class TelemetryMiddleware:
    """Pure-ASGI zero-copy telemetry middleware tracking latencies, status codes, egress & active streams."""

    def __init__(self, app: Any, telemetry: ServerTelemetry) -> None:
        self.app = app
        self.telemetry = telemetry

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        path = str(scope.get("path") or "/")
        method = str(scope.get("method") or "GET").upper()
        group = classify_route_group(path)
        is_stream_group = group in ("hls_proxy", "media_resolve", "transcode")
        is_sse = path.endswith("/events")

        start_mono = time.monotonic()
        status_code = 500
        first_byte_recorded = False
        first_byte_ms = 0.0

        if is_stream_group:
            self.telemetry.active_streams += 1

        async def _send_wrapper(message: dict[str, Any]) -> None:
            nonlocal status_code, first_byte_recorded, first_byte_ms
            msg_type = message.get("type")
            if msg_type == "http.response.start":
                status_code = int(message.get("status", 200))
                if not first_byte_recorded:
                    first_byte_recorded = True
                    first_byte_ms = (time.monotonic() - start_mono) * 1000.0
            elif msg_type == "http.response.body":
                body = message.get("body")
                if body:
                    self.telemetry.record_egress_bytes(len(body))
            await send(message)

        try:
            await self.app(scope, receive, _send_wrapper)
        except Exception as exc:
            if scope.get("_vrvideo_stream_aborted") and _is_aborted_content_length_error(exc):
                if not first_byte_recorded:
                    status_code = 502
                logger.debug(
                    "Suppressed post-abort Content-Length RuntimeError on %s %s (stream abort already recorded)",
                    method,
                    path,
                )
            else:
                status_code = 500
                elapsed_err_ms = (time.monotonic() - start_mono) * 1000.0
                compact_tb = _format_compact_traceback(exc)
                self.telemetry.record_error(
                    source=group,
                    status_code=500,
                    message=f"Unhandled {type(exc).__name__}",
                    route=path,
                    method=method,
                    platform=_infer_platform_from_route(path),
                    error_type=type(exc).__name__,
                    detail=sanitize_diagnostic_text(str(exc), max_len=MAX_DIAGNOSTIC_DETAIL_LEN),
                    traceback_text=compact_tb,
                    duration_ms=round(elapsed_err_ms, 1),
                )
                raise
        finally:
            if is_stream_group:
                self.telemetry.active_streams = max(0, self.telemetry.active_streams - 1)
            elapsed_ms = first_byte_ms if (is_stream_group or is_sse) and first_byte_recorded else (
                (time.monotonic() - start_mono) * 1000.0
            )
            long_poll_wait_ms = float(scope.get("_vrvideo_long_poll_wait_ms") or 0.0)
            effective_elapsed_ms = (
                max(0.1, elapsed_ms - long_poll_wait_ms) if long_poll_wait_ms > 0.0 else elapsed_ms
            )
            self.telemetry.record_request(group, status_code, effective_elapsed_ms)
            if status_code >= 500:
                logger.warning("HTTP %d %s %s (%.1fms)", status_code, method, path, effective_elapsed_ms)
            elif not is_sse and not is_stream_group and effective_elapsed_ms >= SLOW_REQUEST_LOG_THRESHOLD_MS:
                logger.info("Slow HTTP %d %s %s (%.1fms)", status_code, method, path, effective_elapsed_ms)
