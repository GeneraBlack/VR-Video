from __future__ import annotations

import asyncio
import hashlib
import html
import json
import logging
import os
import re
import tempfile
import time
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode, urljoin, urlsplit

import httpx

from .models import DEFAULT_SUBTITLE_EXTENSIONS, ServerSettings
from .resolver import detect_media_type_from_url, is_soundcloud_url, ytdlp_js_runtime_args
from .security import DnsResolver, UnsafeUrlError, validate_external_url_async
from .updater import YtdlpUpdater

logger = logging.getLogger(__name__)

MAX_SUBTITLE_CUES = 2500
MAX_SUBTITLE_JSON_BYTES = 180 * 1024  # 180 KB safe ceiling for VRChat VRCJson on Quest
MAX_RAW_SUBTITLE_BYTES = 4 * 1024 * 1024  # 4 MB upstream raw VTT/SRT safety cap
DEFAULT_SUBTITLE_CACHE_TTL_SECONDS = 6 * 3600  # 6 hours
NEGATIVE_SUBTITLE_CACHE_TTL_SECONDS = 120.0  # 2 min negative cache prevents yt-dlp storms on sub-less tracks
DEFAULT_MAX_CACHE_ENTRIES = 256
DEFAULT_MAX_NEGATIVE_CACHE_ENTRIES = 512
DEFAULT_MAX_CONCURRENT_YTDLP = 2
YTDLP_SUBTITLE_TIMEOUT_SECONDS = 25.0
_DIRECT_NON_YTDLP_STREAM_EXTS: tuple[str, ...] = (
    ".m3u8",
    ".m3u",
    ".mpd",
    ".ts",
    ".m2ts",
    ".mts",
    ".flv",
    ".mp4",
    ".m4v",
    ".webm",
    ".mkv",
    ".mov",
    ".avi",
    ".pls",
    ".xspf",
    ".asx",
)
_LIVE_STREAM_SCHEMES_SUBS: frozenset[str] = frozenset(
    {"rtsp", "rtsps", "rtmp", "rtmps", "srt", "udp", "rtp", "mms", "mmsh"}
)


def _posix_sub_nice_preexec(niceness: int = 10) -> Callable[[], None] | None:
    if os.name != "posix":
        return None

    def _lower_prio() -> None:
        try:
            os.nice(niceness)
        except OSError:
            pass

    return _lower_prio


def _is_live_or_direct_stream_for_subs(url: str, media_type: str = "") -> bool:
    """Return True for live streams or direct media files where spawning yt-dlp --write-subs is pointless/harmful."""
    if (media_type or "").strip().lower() == "live":
        return True
    parts = urlsplit((url or "").strip())
    scheme = (parts.scheme or "").lower()
    if scheme in _LIVE_STREAM_SCHEMES_SUBS:
        return True
    path = (parts.path or "").lower()
    if path.endswith(_DIRECT_NON_YTDLP_STREAM_EXTS):
        return True
    if "/hls/live/" in path or "/livestream/" in path:
        return True
    return False
MAX_CUE_TEXT_CHARS = 300
MAX_CUE_LINES = 3
MAX_REDIRECTS = 5
LRCLIB_ALLOWED_HOST = "lrclib.net"
LRCLIB_BASE_URL = "https://lrclib.net"
LRCLIB_TIMEOUT_SECONDS = 3.0
LRCLIB_CACHE_TTL_SECONDS = 24 * 3600  # 24 hours
MAX_LRCLIB_CACHE_ENTRIES = 1024
MAX_LRCLIB_RESPONSE_BYTES = 1 * 1024 * 1024  # 1 MB safety cap
LRC_MAX_CUE_DURATION_SECONDS = 6.0

_TEXT_SUBTITLE_CODECS: frozenset[str] = frozenset(
    {
        "subrip",
        "srt",
        "vtt",
        "webvtt",
        "ass",
        "ssa",
        "mov_text",
        "text",
        "tx3g",
        "ttml",
        "sami",
        "microdvd",
        "subviewer",
    }
)
_BITMAP_SUBTITLE_CODECS: frozenset[str] = frozenset(
    {
        "pgssub",
        "hdmv_pgs_subtitle",
        "dvdsub",
        "dvd_subtitle",
        "dvbsub",
        "dvb_subtitle",
        "vobsub",
        "xsub",
    }
)

_SCRIPT_STYLE_RE = re.compile(r"<(?:script|style)\b[^>]*>.*?</(?:script|style)>", re.IGNORECASE | re.DOTALL)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_ASS_TAG_RE = re.compile(r"\{\\[^}]*\}")
_TIMESTAMP_LINE_RE = re.compile(
    r"^\s*(?P<start>(?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{1,3})\s*-->\s*(?P<end>(?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{1,3})(?:\s+.*)?$"
)
_JELLYFIN_VIDEO_URL_RE = re.compile(r"^(https?://[^/?#]+(?:/[^?#]*?)?)/Videos/([^/?#]+)/", re.IGNORECASE)
_LRC_TIMESTAMP_RE = re.compile(r"\[(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?\]")
_LRC_OFFSET_RE = re.compile(r"^\s*\[offset\s*:\s*([+-]?\d+)\s*\]\s*$", re.IGNORECASE)
_LRC_META_TAG_RE = re.compile(r"^\s*\[[a-zA-Z]{1,12}\s*:[^\]]*\]\s*$")
_LRC_INLINE_WORD_TIME_RE = re.compile(r"<\d{1,3}:\d{2}(?:[.:]\d{1,3})?>")
_SONG_BRACKET_NOISE_RE = re.compile(
    r"\s*[\(\[](?:official\s*(?:music\s*)?(?:video|audio|lyric(?:s)?(?:\s*video)?|visualizer|mv)|"
    r"lyric(?:s)?(?:\s*video)?|karaoke(?:\s*version)?|instrumental|audio|visualizer|"
    r"hd|4k|uhd|hq|mv|remaster(?:ed)?(?:\s*\d{4})?|explicit|clean|radio\s*edit|"
    r"topic|full\s*(?:song|hd))[\)\]]",
    re.IGNORECASE,
)
_SONG_FEAT_RE = re.compile(r"\s*[\(\[]?\b(?:feat\.?|ft\.?|featuring)\b[^)\]]*[\)\]]?", re.IGNORECASE)


class SubtitleError(RuntimeError):
    """Raised when subtitle extraction or parsing fails."""

    def __init__(self, message: str, *, status_code: int = 404) -> None:
        super().__init__(message)
        self.status_code = status_code


def _normalize_lang_code(lang: str | None) -> str:
    val = (lang or "").strip().lower().split("-", 1)[0].split("_", 1)[0]
    if val in ("deu", "ger", "de"):
        return "de"
    if val in ("eng", "en"):
        return "en"
    if val in ("jpn", "ja"):
        return "ja"
    if val in ("fra", "fre", "fr"):
        return "fr"
    if val in ("spa", "es"):
        return "es"
    if re.match(r"^[a-z]{2,3}$", val):
        return val
    return "und"


def _lang_preferences(preferred_lang: str | None) -> list[str]:
    norm = _normalize_lang_code(preferred_lang)
    if norm == "en":
        return ["en", "de"]
    if norm == "de" or norm in ("und", "auto", ""):
        return ["de", "en"]
    return [norm, "de", "en"]


def _parse_timestamp_seconds(ts: str) -> float | None:
    raw = ts.strip().replace(",", ".")
    parts = raw.split(":")
    try:
        if len(parts) == 3:
            hours = int(parts[0])
            minutes = int(parts[1])
            seconds = float(parts[2])
        elif len(parts) == 2:
            hours = 0
            minutes = int(parts[0])
            seconds = float(parts[1])
        else:
            return None
    except ValueError:
        return None
    if hours < 0 or minutes < 0 or seconds < 0:
        return None
    return round(hours * 3600.0 + minutes * 60.0 + seconds, 3)


def sanitize_subtitle_text(raw: str) -> str:
    """Strip HTML/VTT/ASS/XSS markup and control chars, returning clean plain text."""
    if not raw:
        return ""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    # Pass 1: remove script/style blocks and all tags before HTML entity decoding
    text = _SCRIPT_STYLE_RE.sub("", text)
    text = _ASS_TAG_RE.sub("", text)
    text = _HTML_TAG_RE.sub("", text)
    # Decode entities so &amp; / &#39; / &nbsp; become readable characters
    text = html.unescape(text)
    # Pass 2: defend against double-encoded tags such as &lt;script&gt;...&lt;/script&gt;
    text = _SCRIPT_STYLE_RE.sub("", text)
    text = _ASS_TAG_RE.sub("", text)
    text = _HTML_TAG_RE.sub("", text)
    # Neutralize any unclosed angle brackets and replace non-breaking spaces
    text = text.replace("<", "").replace(">", "").replace("\u00a0", " ")
    # Strip ASCII control characters except newline
    text = "".join(ch for ch in text if ch == "\n" or (ord(ch) >= 32 and ord(ch) != 127))

    clean_lines: list[str] = []
    for line in text.split("\n"):
        collapsed = " ".join(line.split()).strip()
        if not collapsed:
            continue
        if clean_lines and clean_lines[-1] == collapsed:
            continue
        clean_lines.append(collapsed)
        if len(clean_lines) >= MAX_CUE_LINES:
            break

    joined = "\n".join(clean_lines).strip()
    if len(joined) > MAX_CUE_TEXT_CHARS:
        joined = joined[:MAX_CUE_TEXT_CHARS].rstrip()
    return joined


def _extract_ass_cues(content: str) -> list[tuple[float, float, str]]:
    """Parse ASS/SSA `[Events]` `Dialogue:` lines into (start, end, sanitized_text) tuples."""
    cues: list[tuple[float, float, str]] = []
    start_idx = 1
    end_idx = 2
    text_idx = 9
    in_events = False

    for raw_line in content.split("\n"):
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            in_events = line.lower() == "[events]"
            continue
        low = line.lower()
        if in_events and low.startswith("format:"):
            cols = [c.strip().lower() for c in line[7:].split(",")]
            if "start" in cols and "end" in cols and "text" in cols:
                start_idx = cols.index("start")
                end_idx = cols.index("end")
                text_idx = cols.index("text")
            continue
        if low.startswith("dialogue:"):
            payload = line[9:].lstrip()
            parts = payload.split(",", text_idx)
            if len(parts) <= max(start_idx, end_idx, text_idx):
                continue
            start = _parse_timestamp_seconds(parts[start_idx])
            end = _parse_timestamp_seconds(parts[end_idx])
            if start is None or end is None or end <= start:
                continue
            raw_dialogue = parts[text_idx].replace("\\N", "\n").replace("\\n", "\n").replace("\\h", " ")
            cleaned = sanitize_subtitle_text(raw_dialogue)
            if cleaned:
                cues.append((start, end, cleaned))
    return cues


def _extract_raw_cues(raw_text: str) -> list[tuple[float, float, str]]:
    """Parse VTT, SRT, or ASS/SSA cue blocks into (start, end, sanitized_text) tuples."""
    content = (raw_text or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    low_content = content.lower()
    if "dialogue:" in low_content and ("[events]" in low_content or "[script info]" in low_content or "format:" in low_content):
        ass_cues = _extract_ass_cues(content)
        if ass_cues:
            return ass_cues
    lines = content.split("\n")
    cues: list[tuple[float, float, str]] = []

    i = 0
    total = len(lines)
    while i < total:
        line = lines[i].strip()
        if not line:
            i += 1
            continue

        # Skip WebVTT preamble / metadata blocks
        upper = line.upper()
        if upper.startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            i += 1
            while i < total and lines[i].strip() != "":
                i += 1
            continue

        match = _TIMESTAMP_LINE_RE.match(line)
        if match is None:
            # Might be an SRT sequence number or VTT cue identifier before the timing line
            if i + 1 < total and _TIMESTAMP_LINE_RE.match(lines[i + 1].strip()):
                i += 1
                match = _TIMESTAMP_LINE_RE.match(lines[i].strip())
            else:
                i += 1
                continue

        assert match is not None
        start = _parse_timestamp_seconds(match.group("start"))
        end = _parse_timestamp_seconds(match.group("end"))
        i += 1

        text_lines: list[str] = []
        while i < total and lines[i].strip() != "":
            text_lines.append(lines[i])
            i += 1

        if start is None or end is None or end <= start:
            continue

        cleaned = sanitize_subtitle_text("\n".join(text_lines))
        if cleaned:
            cues.append((start, end, cleaned))

    return cues


def _deduplicate_and_normalize_cues(raw_cues: list[tuple[float, float, str]]) -> list[list[Any]]:
    """Deduplicate overlapping YouTube-style rolling auto-captions and ensure sorted non-overlapping cues."""
    if not raw_cues:
        return []

    ordered = sorted(raw_cues, key=lambda c: (c[0], c[1]))
    merged: list[list[Any]] = []  # [start, end, text]

    for start, end, text in ordered:
        if end <= start or not text:
            continue

        if merged:
            prev_start, prev_end, prev_text = merged[-1]
            prev_lines = prev_text.split("\n")
            curr_lines = text.split("\n")

            # 1. Exact duplicate text adjacent or overlapping -> extend previous cue end
            if text == prev_text and start <= prev_end + 0.15:
                merged[-1][1] = round(max(prev_end, end), 3)
                continue

            # 2. Ultra-short YouTube transition flicker (< 50ms) repeating last line of previous cue
            if (end - start) < 0.05 and (text == prev_lines[-1] or text == prev_text):
                continue

            # 3. Rolling 2-line caption: curr starts with prev's last line -> strip repeated prefix line
            if start <= prev_end + 0.25 and len(curr_lines) >= 2 and curr_lines[0] == prev_lines[-1]:
                trimmed = "\n".join(curr_lines[1:]).strip()
                if not trimmed:
                    merged[-1][1] = round(max(prev_end, end), 3)
                    continue
                text = trimmed
                if text == prev_text:
                    merged[-1][1] = round(max(prev_end, end), 3)
                    continue

            # 4. Enforce non-overlap so UdonSharp binary search is deterministic
            if start < prev_end:
                if (start - prev_start) < 0.05:
                    # Previous cue was a tiny flicker frame immediately superseded by current cue
                    if text.startswith(prev_text) or prev_text.startswith(text):
                        merged[-1] = [round(prev_start, 3), round(end, 3), text]
                        continue
                    merged.pop()
                else:
                    merged[-1][1] = round(start, 3)

        merged.append([round(start, 3), round(end, 3), text])

    # Final pass to discard any degenerate zero-duration cues
    return [c for c in merged if c[1] > c[0] and c[2]]


def parse_subtitles(
    raw_text: str,
    *,
    lang: str = "und",
    label: str = "",
    source: str = "direct",
    max_cues: int = MAX_SUBTITLE_CUES,
    max_json_bytes: int = MAX_SUBTITLE_JSON_BYTES,
) -> dict[str, Any]:
    """Parse VTT/SRT text into Protocol v1 compact subtitles JSON, capped at 2500 cues & 180 KB."""
    raw_cues = _extract_raw_cues(raw_text)
    cues = _deduplicate_and_normalize_cues(raw_cues)

    truncated = False
    cue_cap = max(1, min(int(max_cues), MAX_SUBTITLE_CUES))
    if len(cues) > cue_cap:
        cues = cues[:cue_cap]
        truncated = True

    clean_lang = _normalize_lang_code(lang)
    valid_source = source if source in ("jellyfin", "ytdlp", "direct", "manual") else "direct"
    payload: dict[str, Any] = {
        "protocolVersion": 1,
        "lang": clean_lang,
        "source": valid_source,
        "cues": cues,
    }
    if label:
        payload["label"] = sanitize_subtitle_text(label)[:64]
    if truncated:
        payload["truncated"] = True

    byte_cap = max(256, min(int(max_json_bytes), MAX_SUBTITLE_JSON_BYTES))

    def _encoded_size(candidate_cues: list[list[Any]], is_trunc: bool) -> int:
        obj = dict(payload)
        obj["cues"] = candidate_cues
        if is_trunc:
            obj["truncated"] = True
        return len(json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))

    if _encoded_size(cues, truncated) > byte_cap:
        truncated = True
        lo, hi = 0, len(cues)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if _encoded_size(cues[:mid], True) <= byte_cap:
                lo = mid
            else:
                hi = mid - 1
        cues = cues[:lo]
        payload["cues"] = cues
        payload["truncated"] = True

    return payload


def _parse_lrc_timestamp(mins_s: str, secs_s: str, frac_s: str | None) -> float | None:
    try:
        mins = int(mins_s)
        secs = int(secs_s)
        frac = (int(frac_s) / (10 ** len(frac_s))) if frac_s else 0.0
    except ValueError:
        return None
    if mins < 0 or secs < 0 or secs >= 60:
        return None
    return round(mins * 60.0 + secs + frac, 3)


def parse_lrc_lyrics(
    raw_lrc: str,
    *,
    lang: str = "und",
    label: str = "",
    duration_hint: float = 0.0,
    max_cues: int = MAX_SUBTITLE_CUES,
    max_json_bytes: int = MAX_SUBTITLE_JSON_BYTES,
) -> dict[str, Any]:
    """Parse synced .lrc lyrics (supporting multi-timestamps & XSS sanitization) into Protocol v1 JSON."""
    content = (raw_lrc or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    offset_seconds = 0.0
    timeline: list[tuple[float, str]] = []

    for raw_line in content.split("\n"):
        line = raw_line.strip()
        if not line:
            continue
        m_off = _LRC_OFFSET_RE.match(line)
        if m_off:
            try:
                offset_ms = max(-10000, min(int(m_off.group(1)), 10000))
                offset_seconds = offset_ms / 1000.0
            except ValueError:
                pass
            continue

        matches = list(_LRC_TIMESTAMP_RE.finditer(line))
        if not matches:
            if _LRC_META_TAG_RE.match(line):
                continue
            continue

        stripped_text = _LRC_TIMESTAMP_RE.sub("", line)
        stripped_text = _LRC_INLINE_WORD_TIME_RE.sub("", stripped_text)
        cleaned_text = sanitize_subtitle_text(stripped_text)

        for m in matches:
            ts = _parse_lrc_timestamp(m.group(1), m.group(2), m.group(3))
            if ts is None:
                continue
            shifted = round(max(0.0, ts - offset_seconds), 3)
            timeline.append((shifted, cleaned_text))

    timeline.sort(key=lambda item: item[0])

    raw_cues: list[tuple[float, float, str]] = []
    total_events = len(timeline)
    for idx, (start, text) in enumerate(timeline):
        if not text:
            continue
        next_start: float | None = None
        for nxt_idx in range(idx + 1, total_events):
            cand_start = timeline[nxt_idx][0]
            if cand_start > start:
                next_start = cand_start
                break

        if next_start is not None:
            end = min(next_start, start + LRC_MAX_CUE_DURATION_SECONDS)
        elif duration_hint > start:
            end = min(float(duration_hint), start + LRC_MAX_CUE_DURATION_SECONDS)
        else:
            end = start + 5.0

        end = round(end, 3)
        if end <= start:
            end = round(start + 0.5, 3)
        raw_cues.append((start, end, text))

    cues = _deduplicate_and_normalize_cues(raw_cues)
    truncated = False
    cue_cap = max(1, min(int(max_cues), MAX_SUBTITLE_CUES))
    if len(cues) > cue_cap:
        cues = cues[:cue_cap]
        truncated = True

    payload: dict[str, Any] = {
        "protocolVersion": 1,
        "lang": _normalize_lang_code(lang),
        "source": "lrclib",
        "isLyrics": True,
        "cues": cues,
    }
    if label:
        payload["label"] = sanitize_subtitle_text(label)[:64]
    if truncated:
        payload["truncated"] = True

    byte_cap = max(256, min(int(max_json_bytes), MAX_SUBTITLE_JSON_BYTES))

    def _encoded_size(candidate_cues: list[list[Any]], is_trunc: bool) -> int:
        obj = dict(payload)
        obj["cues"] = candidate_cues
        if is_trunc:
            obj["truncated"] = True
        return len(json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))

    if _encoded_size(cues, truncated) > byte_cap:
        truncated = True
        lo, hi = 0, len(cues)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if _encoded_size(cues[:mid], True) <= byte_cap:
                lo = mid
            else:
                hi = mid - 1
        cues = cues[:lo]
        payload["cues"] = cues
        payload["truncated"] = True

    return payload


def clean_song_metadata_for_lyrics(title: str, artist: str = "") -> tuple[str, str]:
    """Normalize track title and artist by stripping video/HD noise and splitting `Artist - Title`."""
    raw_title = sanitize_subtitle_text(title or "").replace("\n", " ").strip()
    raw_artist = sanitize_subtitle_text(artist or "").replace("\n", " ").strip()

    if raw_artist.lower().endswith(" - topic"):
        raw_artist = raw_artist[:-8].strip()

    # Strip trailing channel pipe segments like "Song Title | Official Music Video"
    if " | " in raw_title:
        raw_title = raw_title.split(" | ", 1)[0].strip()

    cleaned_title = _SONG_BRACKET_NOISE_RE.sub("", raw_title)
    cleaned_title = _SONG_FEAT_RE.sub("", cleaned_title)
    cleaned_title = " ".join(cleaned_title.split()).strip(" -–—")

    if not raw_artist:
        for sep in (" - ", " – ", " — "):
            if sep in cleaned_title:
                left, right = cleaned_title.split(sep, 1)
                left_c = left.strip()
                right_c = right.strip()
                if left_c and right_c:
                    raw_artist = left_c
                    cleaned_title = right_c
                    break

    raw_artist = _SONG_FEAT_RE.sub("", raw_artist)
    raw_artist = " ".join(raw_artist.split()).strip(" -–—")
    return cleaned_title[:160], raw_artist[:120]


def detect_jellyfin_item_from_url(url: str) -> tuple[str, str] | None:
    """Extract (base_url, item_id) from a Jellyfin /Videos/{id}/... stream URL."""
    raw = (url or "").strip()
    if not raw or "/subtitles/" in raw.lower():
        return None
    m = _JELLYFIN_VIDEO_URL_RE.match(raw)
    if not m:
        return None
    return m.group(1).rstrip("/"), m.group(2)


def select_jellyfin_subtitle_stream(
    media_streams: list[dict[str, Any]],
    preferred_lang: str = "auto",
) -> dict[str, Any] | None:
    """Select the best text-based subtitle stream from Jellyfin MediaStreams."""
    candidates: list[dict[str, Any]] = []
    for stream in media_streams:
        if not isinstance(stream, dict):
            continue
        if str(stream.get("Type") or "").lower() != "subtitle":
            continue
        codec = str(stream.get("Codec") or "").strip().lower()
        if codec in _BITMAP_SUBTITLE_CODECS:
            continue
        is_text = bool(stream.get("IsTextSubtitleStream")) or (codec in _TEXT_SUBTITLE_CODECS)
        if not is_text:
            continue
        if not isinstance(stream.get("Index"), int):
            continue
        candidates.append(stream)

    if not candidates:
        return None

    prefs = _lang_preferences(preferred_lang)
    for pref in prefs:
        for stream in candidates:
            if _normalize_lang_code(stream.get("Language")) == pref:
                return stream

    for stream in candidates:
        if stream.get("IsDefault"):
            return stream
    return candidates[0]


class SubtitleManager:
    """Extracts, sanitizes, and caches compact JSON subtitles from Jellyfin and yt-dlp."""

    def __init__(
        self,
        updater: YtdlpUpdater,
        *,
        http_client: httpx.AsyncClient | None = None,
        dns_resolver: DnsResolver | None = None,
        resolve_dns: bool = True,
        cache_ttl_seconds: float = DEFAULT_SUBTITLE_CACHE_TTL_SECONDS,
        max_cache_entries: int = DEFAULT_MAX_CACHE_ENTRIES,
        max_concurrent_ytdlp: int = DEFAULT_MAX_CONCURRENT_YTDLP,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.updater = updater
        self._http_client = http_client
        self._dns_resolver = dns_resolver
        self._resolve_dns = resolve_dns
        self._cache_ttl_seconds = max(5.0, float(cache_ttl_seconds))
        self._max_cache_entries = max(16, int(max_cache_entries))
        self._yt_semaphore = asyncio.Semaphore(max(1, int(max_concurrent_ytdlp)))
        self._clock = clock
        self._cache: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
        self._neg_cache: OrderedDict[str, float] = OrderedDict()
        self._lrclib_cache: OrderedDict[str, tuple[float, dict[str, Any] | None]] = OrderedDict()
        self._inflight: dict[str, asyncio.Task[dict[str, Any]]] = {}

    def set_http_client(self, client: httpx.AsyncClient | None) -> None:
        self._http_client = client

    def clear_cache(self) -> None:
        self._cache.clear()
        self._lrclib_cache.clear()

    def _prune_cache(self, now: float) -> None:
        expired = [k for k, (exp, _) in self._cache.items() if exp <= now]
        for k in expired:
            self._cache.pop(k, None)
        while len(self._cache) > self._max_cache_entries:
            self._cache.popitem(last=False)

    def _prune_lrclib_cache(self, now: float) -> None:
        expired = [k for k, (exp, _) in self._lrclib_cache.items() if exp <= now]
        for k in expired:
            self._lrclib_cache.pop(k, None)
        while len(self._lrclib_cache) > MAX_LRCLIB_CACHE_ENTRIES:
            self._lrclib_cache.popitem(last=False)

    async def _fetch_lrclib_json(
        self,
        client: httpx.AsyncClient,
        url: str,
        *,
        settings: ServerSettings,
    ) -> Any:
        await validate_external_url_async(
            url,
            allowed_domains=[LRCLIB_ALLOWED_HOST],
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self._dns_resolver,
            resolve_dns=self._resolve_dns,
            require_https=True,
        )
        req = client.build_request(
            "GET",
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "VRVideoNS8/1.8.0 (https://github.com/vr-video)",
            },
        )
        resp = await asyncio.wait_for(
            client.send(req, stream=True),
            timeout=LRCLIB_TIMEOUT_SECONDS,
        )
        try:
            if resp.status_code != 200:
                return None
            chunks: list[bytes] = []
            total = 0
            async for chunk in resp.aiter_bytes(chunk_size=32768):
                total += len(chunk)
                if total > MAX_LRCLIB_RESPONSE_BYTES:
                    return None
                chunks.append(chunk)
            return json.loads(b"".join(chunks).decode("utf-8", errors="replace"))
        finally:
            await resp.aclose()

    async def fetch_lrclib_lyrics(
        self,
        title: str,
        artist: str = "",
        duration: float = 0.0,
        settings: ServerSettings | None = None,
    ) -> dict[str, Any] | None:
        """Query public LRCLIB API for synced .lrc lyrics (3s timeout, strict host, fail-open, 24h cache)."""
        active_settings = settings or ServerSettings()
        track_name, artist_name = clean_song_metadata_for_lyrics(title, artist)
        if not track_name:
            return None

        dur_bucket = int(round(duration)) if isinstance(duration, (int, float)) and duration > 0 else 0
        cache_key = f"{artist_name.lower()}|{track_name.lower()}|{dur_bucket}"
        now = self._clock()
        self._prune_lrclib_cache(now)
        hit = self._lrclib_cache.get(cache_key)
        if hit is not None and hit[0] > now:
            self._lrclib_cache.move_to_end(cache_key)
            return dict(hit[1]) if hit[1] is not None else None

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(
            follow_redirects=False,
            verify=False,
            timeout=httpx.Timeout(LRCLIB_TIMEOUT_SECONDS, read=LRCLIB_TIMEOUT_SECONDS),
        )
        result_payload: dict[str, Any] | None = None
        try:
            synced_lrc = ""
            resolved_duration = float(duration) if duration and duration > 0 else 0.0

            # 1. Exact lookup via /api/get when artist is known
            if artist_name:
                params: dict[str, str | int] = {
                    "track_name": track_name,
                    "artist_name": artist_name,
                }
                if dur_bucket > 0:
                    params["duration"] = dur_bucket
                get_url = f"{LRCLIB_BASE_URL}/api/get?{urlencode(params)}"
                data = await self._fetch_lrclib_json(client, get_url, settings=active_settings)
                if isinstance(data, dict):
                    cand_lrc = str(data.get("syncedLyrics") or "").strip()
                    if cand_lrc:
                        synced_lrc = cand_lrc
                        if isinstance(data.get("duration"), (int, float)) and data["duration"] > 0:
                            resolved_duration = float(data["duration"])

            # 2. Fallback search via /api/search
            if not synced_lrc:
                search_params: dict[str, str] = {"track_name": track_name}
                if artist_name:
                    search_params["artist_name"] = artist_name
                else:
                    search_params = {"q": track_name}
                search_url = f"{LRCLIB_BASE_URL}/api/search?{urlencode(search_params)}"
                items = await self._fetch_lrclib_json(client, search_url, settings=active_settings)
                if isinstance(items, list):
                    best_entry: dict[str, Any] | None = None
                    best_rank: tuple[int, float] | None = None
                    for item in items[:15]:
                        if not isinstance(item, dict):
                            continue
                        cand_lrc = str(item.get("syncedLyrics") or "").strip()
                        if not cand_lrc:
                            continue
                        item_artist = str(item.get("artistName") or "").lower()
                        artist_match = 1 if (artist_name and artist_name.lower() in item_artist) else 0
                        item_dur = item.get("duration")
                        dur_diff = (
                            abs(float(item_dur) - float(duration))
                            if duration > 0 and isinstance(item_dur, (int, float)) and item_dur > 0
                            else 0.0
                        )
                        rank = (-artist_match, dur_diff)
                        if best_rank is None or rank < best_rank:
                            best_rank = rank
                            best_entry = item
                    if best_entry is not None:
                        synced_lrc = str(best_entry.get("syncedLyrics") or "").strip()
                        if isinstance(best_entry.get("duration"), (int, float)) and best_entry["duration"] > 0:
                            resolved_duration = float(best_entry["duration"])

            if synced_lrc:
                parsed = parse_lrc_lyrics(
                    synced_lrc,
                    label=f"Lyrics · {track_name}"[:64],
                    duration_hint=resolved_duration,
                )
                if parsed.get("cues"):
                    result_payload = parsed
        except Exception as exc:
            logger.debug("LRCLIB lookup failed (fail-open) for '%s' / '%s': %s", artist_name, track_name, exc)
            result_payload = None
        finally:
            if own_client:
                await client.aclose()

        self._prune_lrclib_cache(self._clock())
        self._lrclib_cache[cache_key] = (self._clock() + LRCLIB_CACHE_TTL_SECONDS, result_payload)
        self._lrclib_cache.move_to_end(cache_key)
        return dict(result_payload) if result_payload is not None else None

    async def get_subtitles_for_url(
        self,
        source_url: str,
        *,
        preferred_lang: str = "auto",
        settings: ServerSettings | None = None,
        cache_key: str = "",
        jellyfin_api_key: str = "",
        title: str = "",
        artist: str = "",
        duration: float = 0.0,
        media_type: str = "",
    ) -> dict[str, Any]:
        """Resolve subtitles for a Jellyfin/yt-dlp URL with 6h LRU cache and automatic LRCLIB fallback."""
        active_settings = settings or ServerSettings()
        try:
            validated = await validate_external_url_async(
                source_url,
                allowed_domains=active_settings.allowedDomains or None,
                blocked_domains=active_settings.blockedDomains or None,
                dns_resolver=self._dns_resolver,
                resolve_dns=self._resolve_dns,
            )
        except UnsafeUrlError as exc:
            raise SubtitleError(str(exc), status_code=400) from exc

        lang_key = _normalize_lang_code(preferred_lang) if preferred_lang not in ("", "auto") else "auto"
        key_basis = cache_key or hashlib.sha256(validated.encode("utf-8")).hexdigest()[:24]
        full_key = f"{key_basis}|{lang_key}"

        now = self._clock()
        self._prune_cache(now)
        hit = self._cache.get(full_key)
        if hit is not None and hit[0] > now:
            self._cache.move_to_end(full_key)
            return hit[1]
        neg_exp = self._neg_cache.get(full_key)
        if neg_exp is not None:
            if neg_exp > now:
                self._neg_cache.move_to_end(full_key)
                raise SubtitleError("No subtitles available for this media URL.", status_code=404)
            self._neg_cache.pop(full_key, None)

        existing = self._inflight.get(full_key)
        if existing is not None:
            return await asyncio.shield(existing)

        async def _try_lrclib() -> dict[str, Any] | None:
            if not active_settings.enableKaraokeLyrics:
                return None
            if not (title or artist):
                return None
            return await self.fetch_lrclib_lyrics(title, artist, duration, settings=active_settings)

        async def _run() -> dict[str, Any]:
            jf_info = detect_jellyfin_item_from_url(validated)
            is_direct_audio = (
                detect_media_type_from_url(validated, active_settings.defaults.audioExtensions) == "audio"
                or "/audio/" in validated.lower()
                or is_soundcloud_url(validated)
            )
            is_live_or_direct = _is_live_or_direct_stream_for_subs(validated, media_type)
            payload: dict[str, Any] | None = None
            primary_err: SubtitleError | None = None

            if jf_info is not None:
                base_url, item_id = jf_info
                api_key = jellyfin_api_key or self._extract_api_key_from_url(validated)
                try:
                    payload = await self.fetch_jellyfin_subtitles(
                        base_url,
                        item_id,
                        api_key=api_key,
                        preferred_lang=preferred_lang,
                        settings=active_settings,
                    )
                except SubtitleError as exc:
                    primary_err = exc
            elif is_live_or_direct:
                # Never spawn yt-dlp --write-subs on live TV/HLS (.m3u8) or direct media streams
                raise SubtitleError("Subtitles are not extracted for live or direct streams.", status_code=404)
            elif is_direct_audio:
                if active_settings.enableKaraokeLyrics and (title or artist):
                    payload = await _try_lrclib()
                if payload is None:
                    raise SubtitleError("No subtitles or synced lyrics available for this audio track.", status_code=404)
            else:
                try:
                    payload = await self.fetch_ytdlp_subtitles(
                        validated,
                        preferred_lang=preferred_lang,
                        settings=active_settings,
                    )
                except SubtitleError as exc:
                    primary_err = exc

            if payload is None:
                if primary_err is not None and primary_err.status_code == 400:
                    raise primary_err
                fallback = await _try_lrclib()
                if fallback is not None and fallback.get("cues"):
                    payload = fallback
                else:
                    if primary_err is None or primary_err.status_code == 404:
                        now_neg = self._clock()
                        self._neg_cache[full_key] = now_neg + NEGATIVE_SUBTITLE_CACHE_TTL_SECONDS
                        self._neg_cache.move_to_end(full_key)
                        while len(self._neg_cache) > DEFAULT_MAX_NEGATIVE_CACHE_ENTRIES:
                            self._neg_cache.popitem(last=False)
                    if primary_err is not None:
                        raise primary_err
                    raise SubtitleError("No subtitles available for this media URL.", status_code=404)

            self._neg_cache.pop(full_key, None)
            self._prune_cache(self._clock())
            self._cache[full_key] = (self._clock() + self._cache_ttl_seconds, payload)
            self._cache.move_to_end(full_key)
            return payload

        task = asyncio.create_task(_run())
        self._inflight[full_key] = task
        try:
            return await asyncio.shield(task)
        finally:
            if self._inflight.get(full_key) is task:
                self._inflight.pop(full_key, None)

    @staticmethod
    def _infer_sidecar_lang(subtitle_url: str, preferred_lang: str) -> str:
        path = urlsplit(subtitle_url).path.lower()
        base_name = path.rsplit("/", 1)[-1]
        for ext in DEFAULT_SUBTITLE_EXTENSIONS:
            if base_name.endswith(ext):
                stem = base_name[: -len(ext)]
                parts = stem.split(".")
                if len(parts) >= 2:
                    cand = _normalize_lang_code(parts[-1])
                    if cand != "und":
                        return cand
                break
        if preferred_lang and preferred_lang not in ("", "auto"):
            return _normalize_lang_code(preferred_lang)
        return "und"

    async def extract_from_sidecar_url(
        self,
        subtitle_url: str,
        settings: ServerSettings | None = None,
        *,
        preferred_lang: str = "auto",
        label: str = "",
        source: str = "direct",
    ) -> dict[str, Any]:
        """Fetch and parse a `.vtt`/`.srt`/`.ass`/`.ssa` sidecar subtitle URL with SSRF & 4 MB caps."""
        active_settings = settings or ServerSettings()
        try:
            validated = await validate_external_url_async(
                subtitle_url,
                allowed_domains=active_settings.allowedDomains or None,
                blocked_domains=active_settings.blockedDomains or None,
                dns_resolver=self._dns_resolver,
                resolve_dns=self._resolve_dns,
                allow_live_schemes=False,
            )
        except UnsafeUrlError as exc:
            raise SubtitleError(str(exc), status_code=400) from exc

        inferred_lang = self._infer_sidecar_lang(validated, preferred_lang)
        key_basis = hashlib.sha256(validated.encode("utf-8")).hexdigest()[:24]
        full_key = f"sidecar|{key_basis}|{inferred_lang}"

        now = self._clock()
        self._prune_cache(now)
        hit = self._cache.get(full_key)
        if hit is not None and hit[0] > now:
            self._cache.move_to_end(full_key)
            return hit[1]

        existing = self._inflight.get(full_key)
        if existing is not None:
            return await asyncio.shield(existing)

        async def _run() -> dict[str, Any]:
            own_client = self._http_client is None
            client = self._http_client or httpx.AsyncClient(
                follow_redirects=False,
                verify=False,
                timeout=httpx.Timeout(12.0, read=25.0),
            )
            try:
                raw_text = await self._download_text_bounded(
                    client,
                    validated,
                    headers={"Accept": "text/vtt, text/plain, application/x-subrip, text/x-ssa, */*"},
                    settings=active_settings,
                )
            finally:
                if own_client:
                    await client.aclose()

            payload = parse_subtitles(
                raw_text,
                lang=inferred_lang,
                label=label,
                source=source,
            )
            if not payload["cues"]:
                raise SubtitleError("Sidecar subtitle file contained no valid cues.", status_code=404)

            self._prune_cache(self._clock())
            self._cache[full_key] = (self._clock() + self._cache_ttl_seconds, payload)
            self._cache.move_to_end(full_key)
            return payload

        task = asyncio.create_task(_run())
        self._inflight[full_key] = task
        try:
            return await asyncio.shield(task)
        finally:
            if self._inflight.get(full_key) is task:
                self._inflight.pop(full_key, None)

    @staticmethod
    def _extract_api_key_from_url(url: str) -> str:
        from urllib.parse import parse_qs

        qs = parse_qs(urlsplit(url).query)
        for key in ("api_key", "apiKey"):
            vals = qs.get(key)
            if vals and vals[0]:
                return vals[0]
        return ""

    async def fetch_jellyfin_subtitles(
        self,
        base_url: str,
        item_id: str,
        *,
        api_key: str = "",
        preferred_lang: str = "auto",
        settings: ServerSettings | None = None,
    ) -> dict[str, Any]:
        """Fetch and parse a Jellyfin item's preferred text subtitle track as compact JSON."""
        active_settings = settings or ServerSettings()
        try:
            base = (
                await validate_external_url_async(
                    base_url.strip().rstrip("/"),
                    allowed_domains=active_settings.allowedDomains or None,
                    blocked_domains=active_settings.blockedDomains or None,
                    dns_resolver=self._dns_resolver,
                    resolve_dns=self._resolve_dns,
                )
            ).rstrip("/")
        except UnsafeUrlError as exc:
            raise SubtitleError(str(exc), status_code=400) from exc

        safe_id = quote(item_id.strip(), safe="")
        headers: dict[str, str] = {"Accept": "application/json"}
        if api_key:
            headers["X-Emby-Token"] = api_key

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(
            follow_redirects=False,
            verify=False,
            timeout=httpx.Timeout(12.0, read=25.0),
        )

        try:
            meta_url = f"{base}/Items/{safe_id}?fields=MediaSources"
            try:
                meta_resp = await client.get(meta_url, headers=headers)
            except httpx.HTTPError as exc:
                raise SubtitleError("Jellyfin metadata request failed.", status_code=502) from exc

            if meta_resp.status_code in (400, 404):
                fallback_url = f"{base}/Items?ids={safe_id}&fields=MediaSources"
                try:
                    fb_resp = await client.get(fallback_url, headers=headers)
                except httpx.HTTPError as exc:
                    raise SubtitleError("Jellyfin metadata request failed.", status_code=502) from exc
                if fb_resp.status_code == 200:
                    meta_resp = fb_resp

            if meta_resp.status_code == 404:
                raise SubtitleError("Jellyfin media item not found.", status_code=404)
            if meta_resp.status_code != 200:
                raise SubtitleError(
                    f"Jellyfin metadata returned HTTP {meta_resp.status_code}.",
                    status_code=502,
                )

            try:
                meta = meta_resp.json()
            except ValueError as exc:
                raise SubtitleError("Jellyfin returned malformed metadata JSON.", status_code=502) from exc

            if isinstance(meta, dict) and isinstance(meta.get("Items"), list):
                items_list = meta["Items"]
                meta = items_list[0] if items_list and isinstance(items_list[0], dict) else {}

            sources = meta.get("MediaSources") if isinstance(meta, dict) else None
            if not isinstance(sources, list) or not sources or not isinstance(sources[0], dict):
                raise SubtitleError("No MediaSources available for subtitle lookup.", status_code=404)

            media_source = sources[0]
            media_source_id = str(media_source.get("Id") or item_id).strip()
            streams = media_source.get("MediaStreams")
            if not isinstance(streams, list):
                raise SubtitleError("No subtitle streams found.", status_code=404)

            chosen = select_jellyfin_subtitle_stream(streams, preferred_lang=preferred_lang)
            if chosen is None:
                raise SubtitleError("No text-based subtitle stream found for this item.", status_code=404)

            stream_index = int(chosen["Index"])
            stream_lang = _normalize_lang_code(chosen.get("Language"))
            stream_label = str(chosen.get("DisplayTitle") or chosen.get("Title") or stream_lang)
            safe_ms_id = quote(media_source_id, safe="")
            vtt_url = f"{base}/Videos/{safe_id}/{safe_ms_id}/Subtitles/{stream_index}/Stream.vtt"

            raw_text = await self._download_text_bounded(
                client,
                vtt_url,
                headers={"Accept": "text/vtt, text/plain, */*"} | ({"X-Emby-Token": api_key} if api_key else {}),
                settings=active_settings,
            )
            payload = parse_subtitles(raw_text, lang=stream_lang, label=stream_label, source="jellyfin")
            if not payload["cues"]:
                raise SubtitleError("Subtitle stream contained no valid cues.", status_code=404)
            return payload
        finally:
            if own_client:
                await client.aclose()

    async def _download_text_bounded(
        self,
        client: httpx.AsyncClient,
        start_url: str,
        *,
        headers: dict[str, str],
        settings: ServerSettings,
    ) -> str:
        current_url = start_url
        start_parts = urlsplit(start_url)
        start_origin = (start_parts.scheme.lower(), start_parts.netloc.lower())
        for _hop in range(MAX_REDIRECTS + 1):
            try:
                await validate_external_url_async(
                    current_url,
                    allowed_domains=settings.allowedDomains or None,
                    blocked_domains=settings.blockedDomains or None,
                    dns_resolver=self._dns_resolver,
                    resolve_dns=self._resolve_dns,
                )
            except UnsafeUrlError as exc:
                raise SubtitleError(str(exc), status_code=400) from exc

            hop_parts = urlsplit(current_url)
            hop_origin = (hop_parts.scheme.lower(), hop_parts.netloc.lower())
            hop_headers = (
                dict(headers)
                if hop_origin == start_origin
                else {k: v for k, v in headers.items() if k.lower() != "x-emby-token"}
            )

            try:
                req = client.build_request("GET", current_url, headers=hop_headers)
                resp = await client.send(req, stream=True)
            except httpx.HTTPError as exc:
                raise SubtitleError("Upstream subtitle download failed.", status_code=502) from exc

            try:
                if resp.status_code in (301, 302, 303, 307, 308):
                    location = resp.headers.get("location")
                    if not location:
                        raise SubtitleError("Upstream redirect missing Location header.", status_code=502)
                    current_url = urljoin(current_url, location)
                    continue
                if resp.status_code == 404:
                    raise SubtitleError("Subtitle track not found upstream.", status_code=404)
                if resp.status_code != 200:
                    raise SubtitleError(f"Upstream subtitle returned HTTP {resp.status_code}.", status_code=502)

                chunks: list[bytes] = []
                total = 0
                async for chunk in resp.aiter_bytes(chunk_size=65536):
                    total += len(chunk)
                    if total > MAX_RAW_SUBTITLE_BYTES:
                        raise SubtitleError("Upstream subtitle exceeds 4 MB safety limit.", status_code=413)
                    chunks.append(chunk)
                return b"".join(chunks).decode("utf-8", errors="replace")
            finally:
                await resp.aclose()

        raise SubtitleError("Upstream subtitle exceeded maximum redirect hops.", status_code=502)

    async def fetch_ytdlp_subtitles(
        self,
        source_url: str,
        *,
        preferred_lang: str = "auto",
        settings: ServerSettings | None = None,
    ) -> dict[str, Any]:
        """Extract VTT/SRT subtitles via yt-dlp without downloading video media."""
        active_settings = settings or ServerSettings()
        try:
            validated = await validate_external_url_async(
                source_url,
                allowed_domains=active_settings.allowedDomains or None,
                blocked_domains=active_settings.blockedDomains or None,
                dns_resolver=self._dns_resolver,
                resolve_dns=self._resolve_dns,
            )
        except UnsafeUrlError as exc:
            raise SubtitleError(str(exc), status_code=400) from exc

        prefs = _lang_preferences(preferred_lang)
        lang_expr = ",".join(dict.fromkeys([f"{p}.*" for p in prefs] + prefs))

        with tempfile.TemporaryDirectory(prefix="vrvideo-subs-") as tmp_str:
            tmp_dir = Path(tmp_str)
            out_template = str(tmp_dir / "sub.%(ext)s")
            args = [
                "--no-config",
                "--no-warnings",
                "--no-check-certificates",
                "--no-playlist",
                "--skip-download",
                "--write-subs",
                "--write-auto-subs",
                "--sub-format",
                "vtt/srt/best",
                "--sub-langs",
                lang_expr,
                *ytdlp_js_runtime_args(),
                "--socket-timeout",
                "15",
                "-o",
                out_template,
                "--",
                validated,
            ]

            async with self._yt_semaphore:
                await self._run_ytdlp_subtitles(args)

            sub_files = [
                p for p in tmp_dir.iterdir()
                if p.is_file() and p.suffix.lower() in (".vtt", ".srt")
            ]
            if not sub_files:
                raise SubtitleError("No subtitles available for this media URL.", status_code=404)

            chosen_file, chosen_lang = self._pick_best_subtitle_file(sub_files, prefs)
            raw_bytes = chosen_file.read_bytes()
            if len(raw_bytes) > MAX_RAW_SUBTITLE_BYTES:
                raw_bytes = raw_bytes[:MAX_RAW_SUBTITLE_BYTES]
            raw_text = raw_bytes.decode("utf-8", errors="replace")

        payload = parse_subtitles(raw_text, lang=chosen_lang, source="ytdlp")
        if not payload["cues"]:
            raise SubtitleError("Extracted subtitle file contained no valid cues.", status_code=404)
        return payload

    @staticmethod
    def _pick_best_subtitle_file(files: list[Path], prefs: list[str]) -> tuple[Path, str]:
        def _lang_from_name(path: Path) -> str:
            # yt-dlp names files like sub.de.vtt, sub.en-US.vtt, sub.de-orig.srt
            parts = path.name.split(".")
            if len(parts) >= 3:
                return _normalize_lang_code(parts[-2])
            return "und"

        for pref in prefs:
            matching = [p for p in files if _lang_from_name(p) == pref]
            if matching:
                # Prefer .vtt over .srt
                matching.sort(key=lambda p: (0 if p.suffix.lower() == ".vtt" else 1, len(p.name)))
                return matching[0], pref

        files_sorted = sorted(files, key=lambda p: (0 if p.suffix.lower() == ".vtt" else 1, p.name))
        return files_sorted[0], _lang_from_name(files_sorted[0])

    async def _run_ytdlp_subtitles(self, args: list[str]) -> None:
        cmd, env = self.updater.build_ytdlp_command(args)
        try:
            sub_kwargs: dict[str, Any] = {
                "stdout": asyncio.subprocess.PIPE,
                "stderr": asyncio.subprocess.PIPE,
                "env": env,
            }
            nice_fn = _posix_sub_nice_preexec(10)
            if nice_fn is not None:
                sub_kwargs["preexec_fn"] = nice_fn
            proc = await asyncio.create_subprocess_exec(*cmd, **sub_kwargs)
        except OSError as exc:
            raise SubtitleError("Failed to launch yt-dlp for subtitle extraction.", status_code=502) from exc

        try:
            _stdout, stderr = await asyncio.wait_for(
                proc.communicate(),
                timeout=YTDLP_SUBTITLE_TIMEOUT_SECONDS,
            )
        except (asyncio.TimeoutError, asyncio.CancelledError) as exc:
            proc.kill()
            await proc.wait()
            if isinstance(exc, asyncio.TimeoutError):
                raise SubtitleError("Subtitle extraction timed out.", status_code=504) from exc
            raise

        if proc.returncode != 0:
            err_lines = stderr.decode("utf-8", errors="replace").strip().splitlines()
            logger.warning("yt-dlp subtitle extraction rc=%s: %s", proc.returncode, err_lines[-1] if err_lines else "")
            raise SubtitleError("Upstream subtitle extraction failed.", status_code=502)
