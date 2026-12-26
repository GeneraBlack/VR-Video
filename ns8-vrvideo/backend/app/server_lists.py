from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import logging
import math
import os
import re
import secrets
import sys
import tempfile
import time
from array import array
from bisect import bisect_left
from collections import OrderedDict
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, quote, unquote, urlencode, urljoin, urlsplit, urlunsplit

import httpx

from . import MAX_SERVER_LIST_PAGES, MAX_SERVER_LIST_SLOTS, SERVER_LIST_PAGE_SIZE, SERVER_VERSION
from .catalog_validator import CatalogSourceValidator, ValidationTarget, compute_validation_key
from .models import (
    DEFAULT_AUDIO_EXTENSIONS,
    DEFAULT_SUBTITLE_EXTENSIONS,
    MediaType,
    ResolvedServerListTarget,
    ServerListEntrySource,
    ServerListGroupSummary,
    ServerListIndexPayload,
    ServerListItem,
    ServerListPagePayload,
    ServerListSearchIndexPayload,
    ServerListSourceConfig,
    ServerListSummary,
    ServerSettings,
    utc_now_iso,
)
from .playlist_parsers import (
    detect_playlist_format,
    parse_asx_entries,
    parse_pls_entries,
    parse_xspf_entries,
    safe_parse_xml,
)
from .resolver import EXTENDED_VIDEO_EXTENSIONS, MediaResolver, detect_media_type_from_url
from .security import DnsResolver, UnsafeUrlError, validate_external_url, validate_external_url_async
from .store import StateStore
from .subtitles import select_jellyfin_subtitle_stream
from .thumbnails import extract_jellyfin_thumbnail_url
from .transcoder import build_jellyfin_audio_stream_url

logger = logging.getLogger(__name__)
MAX_REMOTE_CATALOG_BYTES = 16 * 1024 * 1024
MAX_WEB_CATALOG_PER_LIST = 50000
MAX_WEB_QUERY_CACHE = 256
SERVER_LISTS_CACHE_FILENAME = "server-lists-cache.json.gz"
_TRIGRAM_TOKEN_RE = re.compile(r"[a-z0-9]+")
_MAX_TRIGRAMS_PER_ITEM = 48
JELLYFIN_PAGE_BATCH = 200
UI_ROW_ALIGNMENT = 8
_SERIES_EPISODE_RE = re.compile(r"^(.*?)\s+S(\d{1,2})E(\d{1,3})\b", re.IGNORECASE)
_SEASON_EPISODE_CODE_RE = re.compile(r"\bS(\d{1,2})E(\d{1,3})\b", re.IGNORECASE)
_M3U_ATTR_RE = re.compile(r'([A-Za-z0-9_-]+)\s*=\s*"([^"]*)"')
_SOMAFM_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
_CATALOG_FETCH_HEADERS: dict[str, str] = {
    "User-Agent": f"VR-Video/{SERVER_VERSION}",
}
_MEDIA_TYPE_TO_INT: dict[str, int] = {
    "video": 0,
    "audio": 1,
    "live": 2,
}
_REDACTED_QUERY_KEYS: frozenset[str] = frozenset(
    {"api_key", "apikey", "token", "x-emby-token", "x-plex-token", "password"}
)
_SUBSONIC_AUTH_KEYS: frozenset[str] = frozenset({"u", "t", "s", "p"})
_PUBLIC_CATALOG_KINDS: frozenset[str] = frozenset(
    {"json_catalog", "m3u_catalog", "rss_feed", "archive_org", "http_index", "peertube", "funkwhale"}
)
_XTREAM_STREAM_PATH_RE = re.compile(
    r"^((?:/[^/]+)*/(?:live|movie|series))/([^/]+)/([^/]+)/(\d+(?:\.[A-Za-z0-9]{1,8})?)$",
    re.IGNORECASE,
)
_HTTP_INDEX_MAX_DEPTH = 2
_HTTP_INDEX_MAX_DIRS = 100
_SUBTITLE_LANG_SUFFIX_RE = re.compile(r"\.[a-z]{2,3}(?:-[a-z]{2,4})?$", re.IGNORECASE)
_ARCHIVE_PLAYABLE_VIDEO_EXTS: tuple[str, ...] = (
    ".mp4", ".m4v", ".webm", ".mkv", ".mov", ".avi", ".ogv", ".flv", ".wmv", ".3gp"
)


def _intersect_sorted_u32(arrays: list[array]) -> list[int]:
    """Intersect one or more strictly-ascending sorted ``array('I')`` posting lists."""
    if not arrays:
        return []
    ordered = sorted(arrays, key=len)
    if not ordered[0]:
        return []
    if len(ordered) == 1:
        return ordered[0].tolist()

    unique_arrays: list[array] = [ordered[0]]
    seen_ids: set[int] = {id(ordered[0])}
    for arr in ordered[1:]:
        arr_id = id(arr)
        if arr_id not in seen_ids:
            seen_ids.add(arr_id)
            unique_arrays.append(arr)
    if len(unique_arrays) == 1:
        return unique_arrays[0].tolist()

    candidates: list[int] = unique_arrays[0].tolist()
    for other in unique_arrays[1:]:
        if not candidates:
            return []
        other_len = len(other)
        if other_len == 0:
            return []
        next_candidates: list[int] = []
        if other_len >= len(candidates) * 4:
            pos = 0
            for val in candidates:
                pos = bisect_left(other, val, pos, other_len)
                if pos >= other_len:
                    break
                if other[pos] == val:
                    next_candidates.append(val)
                    pos += 1
                    if pos >= other_len:
                        break
        else:
            i = 0
            j = 0
            cand_len = len(candidates)
            while i < cand_len and j < other_len:
                a = candidates[i]
                b = other[j]
                if a == b:
                    next_candidates.append(a)
                    i += 1
                    j += 1
                elif a < b:
                    i += 1
                else:
                    j += 1
        candidates = next_candidates
    return candidates


def _coerce_nonneg_int(val: Any) -> int | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return max(0, val)
    if isinstance(val, float):
        return max(0, int(val))
    if isinstance(val, str):
        s = val.strip()
        if s.isdigit():
            return max(0, int(s))
    return None


def extract_series_episode_info(
    title: str,
    series_name: str = "",
    season_num: Any = None,
    ep_num: Any = None,
) -> tuple[str, int, int]:
    """Extract normalized (seriesName, seasonNumber, episodeNumber) with SxxEyy title fallback."""
    clean_title = str(title or "").strip()
    clean_series = str(series_name or "").strip()
    season = _coerce_nonneg_int(season_num)
    episode = _coerce_nonneg_int(ep_num)

    if not clean_series and clean_title:
        match = _SERIES_EPISODE_RE.match(clean_title)
        if match:
            candidate = match.group(1).strip().rstrip("-\u2013\u2014").strip()
            if candidate:
                clean_series = candidate
                if season is None:
                    season = int(match.group(2))
                if episode is None:
                    episode = int(match.group(3))
    elif clean_series and (season is None or episode is None) and clean_title:
        code_match = _SEASON_EPISODE_CODE_RE.search(clean_title)
        if code_match:
            if season is None:
                season = int(code_match.group(1))
            if episode is None:
                episode = int(code_match.group(2))

    if not clean_series:
        return "", 0, 0
    return clean_series[:160], season if season is not None else 0, episode if episode is not None else 0


def _format_duration_minutes(seconds: float) -> str:
    if seconds <= 0:
        return ""
    mins = int(round(seconds / 60.0))
    if mins <= 0:
        return ""
    if mins >= 60:
        return f"{mins // 60}h {mins % 60:02d}m"
    return f"{mins}m"


def _origin_from_url(url: str) -> str:
    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return ""
    if parts.scheme in ("http", "https") and parts.netloc:
        return f"{parts.scheme}://{parts.netloc}"
    return ""


def _resolve_catalog_thumb_url(raw_thumb: str, source_origin: str = "") -> str:
    clean = str(raw_thumb or "").strip()
    if not clean:
        return ""
    low = clean.lower()
    if low.startswith(("http://", "https://")):
        return clean[:2048]
    if clean.startswith("/") and source_origin:
        return f"{source_origin}{clean}"[:2048]
    return ""


def _split_extinf_meta_and_title(extinf_payload: str) -> tuple[str, str]:
    """Split `#EXTINF:...` metadata from the trailing channel title, ignoring commas inside quotes."""
    in_quotes = False
    split_idx = -1
    for idx, ch in enumerate(extinf_payload):
        if ch == '"':
            in_quotes = not in_quotes
        elif ch == "," and not in_quotes:
            split_idx = idx
    if split_idx >= 0:
        return extinf_payload[:split_idx], extinf_payload[split_idx + 1 :].strip()
    return extinf_payload, ""


_HLS_MANIFEST_TAGS: tuple[str, ...] = (
    "#EXT-X-TARGETDURATION",
    "#EXT-X-STREAM-INF",
    "#EXT-X-MEDIA-SEQUENCE",
    "#EXT-X-KEY",
    "#EXT-X-PLAYLIST-TYPE",
    "#EXT-X-VERSION",
    "#EXT-X-ENDLIST",
    "#EXT-X-INDEPENDENT-SEGMENTS",
    "#EXT-X-MAP",
)


def is_hls_media_manifest(body: str) -> bool:
    """Return True if *body* is an HLS media/master manifest rather than an IPTV M3U playlist."""
    if not isinstance(body, str) or not body.strip():
        return False
    for raw_line in body.splitlines():
        line = raw_line.strip().upper()
        if not line:
            continue
        if any(line.startswith(tag) for tag in _HLS_MANIFEST_TAGS):
            return True
    return False


def parse_m3u_catalog(
    text: str,
    *,
    default_media_type: MediaType | None = None,
    audio_extensions: list[str] | None = None,
    max_items: int = MAX_WEB_CATALOG_PER_LIST,
    allow_live_schemes: bool = True,
    base_url: str = "",
    resolve_dns: bool = False,
    dns_resolver: DnsResolver | None = None,
) -> list[ServerListEntrySource]:
    """Parse M3U / M3U8 IPTV and radio playlists (`#EXTM3U`, `#EXTINF`, `#EXTGRP`) into server-list entries."""
    detected_fmt = detect_playlist_format(base_url, text or "")
    if detected_fmt in ("pls", "xspf", "asx"):
        return parse_playlist_catalog(
            text,
            url_or_ct=base_url,
            default_media_type=default_media_type,
            audio_extensions=audio_extensions,
            max_items=max_items,
            allow_live_schemes=allow_live_schemes,
            base_url=base_url,
            resolve_dns=resolve_dns,
            dns_resolver=dns_resolver,
        )
    out: list[ServerListEntrySource] = []
    seen_urls: set[str] = set()
    pending_title = ""
    pending_group = ""
    pending_country = ""
    pending_logo = ""
    pending_duration = 0.0
    pending_radio = False
    cap = max(1, min(int(max_items), MAX_WEB_CATALOG_PER_LIST))
    clean_base = (base_url or "").strip()
    source_origin = _origin_from_url(clean_base)

    def _reset_pending() -> None:
        nonlocal pending_title, pending_group, pending_country, pending_logo, pending_duration, pending_radio
        pending_title = ""
        pending_group = ""
        pending_country = ""
        pending_logo = ""
        pending_duration = 0.0
        pending_radio = False

    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#"):
            upper = line.upper()
            if upper.startswith("#EXTINF:"):
                payload = line[8:].strip()
                meta_part, display_title = _split_extinf_meta_and_title(payload)
                attrs = {k.lower(): v.strip() for k, v in _M3U_ATTR_RE.findall(meta_part)}

                # Leading duration token before attributes/spaces (e.g. `-1`, `0`, `120`)
                dur_token = meta_part.split(None, 1)[0].strip() if meta_part.strip() else ""
                try:
                    dur_val = float(dur_token)
                    pending_duration = dur_val if dur_val > 0 else 0.0
                except ValueError:
                    pending_duration = 0.0

                pending_logo = attrs.get("tvg-logo", "") or attrs.get("logo", "")
                pending_group = attrs.get("group-title", "") or pending_group
                pending_country = attrs.get("tvg-country", "")
                pending_radio = attrs.get("radio", "").lower() in ("true", "1", "yes")
                pending_title = display_title or attrs.get("tvg-name", "") or attrs.get("tvg-id", "")
            elif upper.startswith("#EXTGRP:"):
                grp = line[8:].strip()
                if grp:
                    pending_group = grp
            continue

        candidate_url = urljoin(clean_base, line) if (clean_base and "://" not in line) else line
        try:
            url = validate_external_url(
                candidate_url,
                allow_live_schemes=allow_live_schemes,
                resolve_dns=resolve_dns,
                dns_resolver=dns_resolver,
            )
        except UnsafeUrlError:
            _reset_pending()
            continue

        if url in seen_urls:
            _reset_pending()
            continue
        seen_urls.add(url)

        title = (pending_title or url).strip()[:160]
        sub_parts = [p for p in (pending_group[:80], pending_country[:24]) if p]
        subtitle = " · ".join(sub_parts)[:160]
        thumb_url = _resolve_catalog_thumb_url(pending_logo, source_origin)

        if default_media_type is not None:
            media_type: MediaType = default_media_type
        elif pending_radio:
            media_type = "audio"
        else:
            detected = detect_media_type_from_url(url, audio_extensions)
            path_low = urlsplit(url).path.lower()
            if detected == "audio":
                media_type = "audio"
            elif detected == "live":
                media_type = "live"
            elif path_low.endswith((".mp4", ".m4v", ".webm", ".mkv", ".mov")):
                media_type = "video"
            else:
                media_type = "live"

        out.append(
            ServerListEntrySource(
                url=url,
                title=title,
                subtitle=subtitle,
                duration=pending_duration,
                mediaType=media_type,
                preferredBackend="auto",
                thumbnailUrl=thumb_url,
                hasSubtitles=False,
            )
        )

        _reset_pending()
        if len(out) >= cap:
            break

    return out


def parse_playlist_catalog(
    text: str,
    *,
    url_or_ct: str = "",
    default_media_type: MediaType | None = None,
    audio_extensions: list[str] | None = None,
    max_items: int = MAX_WEB_CATALOG_PER_LIST,
    allow_live_schemes: bool = True,
    base_url: str = "",
    resolve_dns: bool = False,
    dns_resolver: DnsResolver | None = None,
    allowed_domains: list[str] | None = None,
    blocked_domains: list[str] | None = None,
) -> list[ServerListEntrySource]:
    """Parse M3U, PLS, XSPF, or ASX playlists into validated `ServerListEntrySource` entries."""
    fmt = detect_playlist_format(url_or_ct or base_url, text or "")
    wrapper_kwargs = {
        "default_media_type": default_media_type,
        "audio_extensions": audio_extensions,
        "max_items": max_items,
        "allow_live_schemes": allow_live_schemes,
        "base_url": base_url,
        "resolve_dns": resolve_dns,
        "dns_resolver": dns_resolver,
        "allowed_domains": allowed_domains,
        "blocked_domains": blocked_domains,
    }
    if fmt == "pls":
        return parse_pls_entries(text, **wrapper_kwargs)
    if fmt == "xspf":
        return parse_xspf_entries(text, **wrapper_kwargs)
    if fmt == "asx":
        return parse_asx_entries(text, **wrapper_kwargs)
    return parse_m3u_catalog(
        text,
        default_media_type=default_media_type,
        audio_extensions=audio_extensions,
        max_items=max_items,
        allow_live_schemes=allow_live_schemes,
        base_url=base_url,
        resolve_dns=resolve_dns,
        dns_resolver=dns_resolver,
    )


def _xml_local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[-1].lower()
    return tag.lower()


def _parse_media_duration(raw: Any) -> float:
    """Parse numeric seconds or `MM:SS` / `HH:MM:SS` duration strings into seconds."""
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return round(float(raw), 3) if raw > 0 else 0.0
    clean = str(raw or "").strip()
    if not clean:
        return 0.0
    parts = clean.split(":")
    try:
        if len(parts) == 3:
            val = int(parts[0]) * 3600.0 + int(parts[1]) * 60.0 + float(parts[2])
        elif len(parts) == 2:
            val = int(parts[0]) * 60.0 + float(parts[1])
        else:
            val = float(clean)
    except ValueError:
        return 0.0
    return round(val, 3) if val > 0.0 else 0.0


def _rss_media_type_from_hints(
    url: str,
    mime_type: str,
    medium: str,
    *,
    default_media_type: MediaType | None,
    audio_extensions: list[str] | None,
) -> MediaType:
    if default_media_type is not None:
        return default_media_type
    mime = (mime_type or "").split(";", 1)[0].strip().lower()
    med = (medium or "").strip().lower()
    if mime.startswith("audio/"):
        return "audio"
    if mime.startswith("video/"):
        return "video"
    if mime in ("application/vnd.apple.mpegurl", "application/x-mpegurl", "application/dash+xml"):
        return "live"
    if med == "audio":
        return "audio"
    if med == "video":
        return "video"
    detected = detect_media_type_from_url(url, audio_extensions)
    return detected or "video"


def parse_rss_feed_entries(
    xml_text: str,
    *,
    base_url: str = "",
    default_media_type: MediaType | None = None,
    audio_extensions: list[str] | None = None,
    max_items: int = MAX_WEB_CATALOG_PER_LIST,
    resolve_dns: bool = False,
    dns_resolver: DnsResolver | None = None,
    allowed_domains: list[str] | None = None,
    blocked_domains: list[str] | None = None,
) -> list[ServerListEntrySource]:
    """Parse RSS 2.0 (`<channel>/<item>`) and Atom (`<feed>/<entry>`) feeds safely via `safe_parse_xml`."""
    root = safe_parse_xml(xml_text)
    root_name = _xml_local_name(root.tag)
    cap = max(1, min(int(max_items), MAX_WEB_CATALOG_PER_LIST))
    clean_base = (base_url or "").strip()

    def _validate_media_url(raw_u: str) -> str | None:
        cand = (raw_u or "").strip()
        if not cand:
            return None
        if clean_base and "://" not in cand:
            cand = urljoin(clean_base, cand)
        try:
            return validate_external_url(
                cand,
                allowed_domains=allowed_domains,
                blocked_domains=blocked_domains,
                dns_resolver=dns_resolver,
                resolve_dns=resolve_dns,
                allow_live_schemes=True,
            )
        except UnsafeUrlError:
            return None

    def _validate_thumb(raw_t: str) -> str:
        cand = (raw_t or "").strip()
        if not cand:
            return ""
        if clean_base and "://" not in cand:
            cand = urljoin(clean_base, cand)
        try:
            return validate_external_url(
                cand,
                blocked_domains=blocked_domains,
                resolve_dns=False,
                allow_live_schemes=False,
            )
        except UnsafeUrlError:
            return ""

    def _first_child_text(node: Any, *names: str) -> str:
        targets = {n.lower() for n in names}
        for child in node:
            if _xml_local_name(child.tag) in targets and child.text:
                txt = child.text.strip()
                if txt:
                    return txt
        return ""

    def _extract_image_from_node(node: Any) -> str:
        for child in node:
            cname = _xml_local_name(child.tag)
            attrs = {k.lower(): v for k, v in child.attrib.items()}
            if cname == "image":
                href = (attrs.get("href") or "").strip()
                if href:
                    return href
                url_txt = _first_child_text(child, "url")
                if url_txt:
                    return url_txt
                if child.text and child.text.strip():
                    return child.text.strip()
            elif cname in ("thumbnail", "logo", "icon"):
                cand = (attrs.get("url") or attrs.get("href") or (child.text or "")).strip()
                if cand:
                    return cand
        return ""

    def _extract_author_from_node(node: Any) -> str:
        for child in node:
            cname = _xml_local_name(child.tag)
            if cname == "author":
                nested = _first_child_text(child, "name")
                if nested:
                    return nested
                if child.text and child.text.strip():
                    return child.text.strip()
            elif cname in ("creator", "managingeditor"):
                if child.text and child.text.strip():
                    return child.text.strip()
        return ""

    feed_title = ""
    feed_thumb = ""
    feed_author = ""
    item_nodes: list[Any] = []

    if root_name == "rss" or root_name == "rdf":
        channel = next((c for c in root if _xml_local_name(c.tag) == "channel"), root)
        feed_title = _first_child_text(channel, "title")
        feed_thumb = _extract_image_from_node(channel)
        feed_author = _extract_author_from_node(channel)
        item_nodes = [c for c in channel if _xml_local_name(c.tag) == "item"]
        if not item_nodes and root_name == "rdf":
            item_nodes = [c for c in root if _xml_local_name(c.tag) == "item"]
    elif root_name == "feed":
        feed_title = _first_child_text(root, "title")
        feed_thumb = _extract_image_from_node(root)
        feed_author = _extract_author_from_node(root)
        item_nodes = [c for c in root if _xml_local_name(c.tag) == "entry"]
    else:
        raise ValueError(f"Unsupported RSS/Atom root element: <{root_name}>.")

    out: list[ServerListEntrySource] = []
    seen_urls: set[str] = set()

    for node in item_nodes:
        if len(out) >= cap:
            break
        candidates: list[tuple[int, str, str, str, str, str]] = []
        # tuple: (priority, url, mime_type, medium, duration_attr, thumb_attr)
        for elem in node.iter():
            ename = _xml_local_name(elem.tag)
            attrs = {k.lower(): v for k, v in elem.attrib.items()}
            if ename == "enclosure":
                u = (attrs.get("url") or "").strip()
                if u:
                    candidates.append((0, u, attrs.get("type", ""), "", attrs.get("duration", ""), ""))
            elif ename == "link":
                rel = (attrs.get("rel") or "").strip().lower()
                mime = (attrs.get("type") or "").strip().lower()
                href = (attrs.get("href") or "").strip()
                if href and (rel == "enclosure" or mime.startswith(("audio/", "video/"))):
                    candidates.append((0 if rel == "enclosure" else 2, href, mime, "", "", ""))
            elif ename == "content":
                u = (attrs.get("url") or "").strip()
                if u:
                    thumb_nested = ""
                    for sub_el in elem:
                        if _xml_local_name(sub_el.tag) == "thumbnail":
                            thumb_nested = (
                                {k.lower(): v for k, v in sub_el.attrib.items()}.get("url") or ""
                            ).strip()
                            if thumb_nested:
                                break
                    candidates.append(
                        (1, u, attrs.get("type", ""), attrs.get("medium", ""), attrs.get("duration", ""), thumb_nested)
                    )

        candidates.sort(key=lambda c: c[0])
        chosen: tuple[str, str, str, str, str] | None = None
        for _prio, raw_u, mime, medium, dur_attr, nested_thumb in candidates:
            valid_u = _validate_media_url(raw_u)
            if valid_u and valid_u not in seen_urls:
                chosen = (valid_u, mime, medium, dur_attr, nested_thumb)
                break
        if chosen is None:
            continue

        valid_url, mime, medium, dur_attr, nested_thumb = chosen
        seen_urls.add(valid_url)

        title = _first_child_text(node, "title") or valid_url
        dur_seconds = _parse_media_duration(_first_child_text(node, "duration") or dur_attr)
        media_type = _rss_media_type_from_hints(
            valid_url,
            mime,
            medium,
            default_media_type=default_media_type,
            audio_extensions=audio_extensions,
        )
        raw_thumb = _extract_image_from_node(node) or nested_thumb or feed_thumb
        thumb_url = _validate_thumb(raw_thumb)
        author = _extract_author_from_node(node) or feed_author or feed_title
        sub_parts = [p for p in (author[:80], _format_duration_minutes(dur_seconds)) if p]

        out.append(
            ServerListEntrySource(
                url=valid_url,
                title=title[:160],
                subtitle=" · ".join(sub_parts)[:160],
                duration=dur_seconds,
                mediaType=media_type,
                preferredBackend="auto",
                thumbnailUrl=thumb_url[:2048],
                hasSubtitles=False,
            )
        )

    return out


class _HtmlDirectoryLinkParser(HTMLParser):
    """Extract `<a href="...">` targets from Apache/Nginx/Caddy HTML directory listings."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._current_href: str | None = None
        self._text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        for k, v in attrs:
            if k.lower() == "href" and v is not None:
                self._current_href = v.strip()
                self._text_parts = []
                break

    def handle_data(self, data: str) -> None:
        if self._current_href is not None:
            self._text_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._current_href is not None:
            self.links.append((self._current_href, "".join(self._text_parts).strip()))
            self._current_href = None
            self._text_parts = []


def _extract_somafm_entry_url(raw: dict[str, Any]) -> tuple[str, bool]:
    """Resolve a direct playable SomaFM MP3 stream URL from a SomaFM `channels.json` item."""
    playlists = raw.get("playlists")
    if not isinstance(playlists, list):
        return "", False
    cid = str(raw.get("id") or "").strip().lower()
    pls_fallback = ""
    for pl in playlists:
        if not isinstance(pl, dict):
            continue
        u = str(pl.get("url") or "").strip()
        if not u.lower().startswith(("http://", "https://")):
            continue
        fmt = str(pl.get("format") or "").strip().lower()
        if not u.lower().endswith((".pls", ".m3u")) and fmt in ("mp3", "aac", "aacp"):
            return u, True
        if fmt == "mp3" and not pls_fallback:
            pls_fallback = u
    if _SOMAFM_ID_RE.match(cid) and "somafm.com" in pls_fallback.lower():
        return f"https://ice6.somafm.com/{cid}-128-mp3", True
    return pls_fallback, bool(pls_fallback)


def _extract_karamoe_fields(
    raw: dict[str, Any],
    source_origin: str,
    audio_extensions: list[str] | None,
) -> tuple[str, str, str, MediaType, float] | None:
    """Resolve direct playable hardsubbed MP4/media URL & metadata from a Karaoke Mugen API row."""
    kid = str(raw.get("kid") or "").strip()
    hmf = str(raw.get("hardsubbed_mediafile") or "").strip()
    mf = str(raw.get("mediafile") or "").strip()
    if not kid or (not hmf and not mf):
        return None
    origin = source_origin or "https://kara.moe"
    if hmf:
        url = f"{origin}/hardsubs/{quote(hmf, safe='')}"
        media_type: MediaType = "video"
    else:
        url = f"{origin}/downloads/medias/{quote(mf, safe='')}"
        media_type = detect_media_type_from_url(url, audio_extensions) or "video"

    title = str(raw.get("songname") or "").strip()
    if not title and isinstance(raw.get("titles"), dict):
        titles = raw["titles"]
        def_lang = str(raw.get("titles_default_language") or "").strip()
        if def_lang and titles.get(def_lang):
            title = str(titles[def_lang]).strip()
        else:
            for val in titles.values():
                if str(val or "").strip():
                    title = str(val).strip()
                    break
    if not title:
        title = kid

    dur_raw = raw.get("duration")
    dur_seconds = float(dur_raw) if isinstance(dur_raw, (int, float)) and dur_raw > 0 else 0.0
    parts: list[str] = ["Karaoke Mugen"]
    year = raw.get("year")
    if isinstance(year, int) and year > 1900:
        parts.append(str(year))
    dur_lbl = _format_duration_minutes(dur_seconds)
    if dur_lbl:
        parts.append(dur_lbl)
    return url, title[:160], " · ".join(parts)[:160], media_type, dur_seconds


def parse_cdnbean_or_generic_items(
    raw_items: list[Any],
    *,
    default_media_type: MediaType | None = None,
    audio_extensions: list[str] | None = None,
    source_url: str = "",
) -> list[ServerListEntrySource]:
    """Parse CDNBean, PeerTube (`data[]`), SomaFM (`channels[]`), iptv-org (`streams`), or generic JSON arrays."""
    out: list[ServerListEntrySource] = []
    source_origin = _origin_from_url(source_url)
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        karamoe = _extract_karamoe_fields(raw, source_origin, audio_extensions)
        if karamoe is not None:
            k_url, k_title, k_sub, k_type, k_dur = karamoe
            out.append(
                ServerListEntrySource(
                    url=k_url,
                    title=k_title,
                    subtitle=k_sub,
                    duration=k_dur,
                    mediaType=default_media_type or k_type,
                    preferredBackend="auto",
                    thumbnailUrl="",
                    hasSubtitles=False,
                )
            )
            continue
        url = str(
            raw.get("url")
            or raw.get("StreamUrl")
            or raw.get("streamUrl")
            or raw.get("DownloadUrl")
            or raw.get("downloadUrl")
            or ""
        ).strip()
        is_somafm_channel = False
        if not url:
            url, is_somafm_channel = _extract_somafm_entry_url(raw)
        if not url or not url.lower().startswith(("http://", "https://")):
            continue

        # CDNBean episode schema vs movie schema vs PeerTube / SomaFM / iptv-org schema
        series_name = str(raw.get("SeriesName") or raw.get("seriesName") or "").strip()
        ep_title = str(raw.get("EpisodeTitle") or raw.get("episodeTitle") or "").strip()
        season_num = (
            raw.get("SeasonNumber")
            if raw.get("SeasonNumber") is not None
            else (
                raw.get("seasonNumber")
                if raw.get("seasonNumber") is not None
                else raw.get("ParentIndexNumber")
            )
        )
        ep_num = (
            raw.get("EpisodeNumber")
            if raw.get("EpisodeNumber") is not None
            else (
                raw.get("episodeNumber")
                if raw.get("episodeNumber") is not None
                else raw.get("IndexNumber")
            )
        )
        iptv_channel = str(raw.get("channel") or "").strip()
        base_title = str(
            raw.get("title")
            or raw.get("Title")
            or raw.get("Name")
            or raw.get("name")
            or (iptv_channel.split("@", 1)[0] if iptv_channel else "")
            or ""
        ).strip()
        year = raw.get("Year") or raw.get("ProductionYear")

        c_season = _coerce_nonneg_int(season_num)
        c_ep = _coerce_nonneg_int(ep_num)
        if series_name:
            code = ""
            if c_season is not None and c_ep is not None:
                code = f" S{c_season:02d}E{c_ep:02d}"
            elif c_ep is not None:
                code = f" E{c_ep:02d}"
            label = f"{series_name}{code}"
            if ep_title and ep_title.lower() not in label.lower():
                label = f"{label} - {ep_title}"
            title = label
        else:
            title = base_title or url
            if isinstance(year, int) and year > 1800 and f"({year})" not in title:
                title = f"{title} ({year})"

        parsed_series, parsed_season, parsed_ep = extract_series_episode_info(
            title,
            series_name=series_name,
            season_num=season_num,
            ep_num=ep_num,
        )

        dur_seconds = 0.0
        if isinstance(raw.get("duration"), (int, float)) and raw["duration"] > 0:
            dur_seconds = float(raw["duration"])
        elif isinstance(raw.get("DurationMinutes"), (int, float)) and raw["DurationMinutes"] > 0:
            dur_seconds = float(raw["DurationMinutes"]) * 60.0
        elif isinstance(raw.get("RunTimeTicks"), (int, float)) and raw["RunTimeTicks"] > 0:
            dur_seconds = float(raw["RunTimeTicks"]) / 10_000_000.0

        subtitle = str(raw.get("subtitle") or "").strip()
        if not subtitle:
            parts: list[str] = []
            genres = raw.get("Genres") or raw.get("genres") or raw.get("genre")
            if isinstance(genres, list):
                g_str = ", ".join(str(g).strip() for g in genres[:3] if str(g).strip())
                if g_str:
                    parts.append(g_str)
            elif isinstance(genres, str) and genres.strip():
                parts.append(genres.strip()[:70])
            elif isinstance(raw.get("category"), dict):
                cat_lbl = str(raw["category"].get("label") or "").strip()
                if cat_lbl and cat_lbl.lower() != "unknown":
                    parts.append(cat_lbl[:60])
            artist = str(raw.get("artist") or raw.get("Artist") or raw.get("dj") or "").strip()
            if artist:
                parts.append(artist[:60])
            if not parts and iptv_channel and raw.get("quality"):
                parts.append(str(raw.get("quality")).strip()[:24])
            dur_label = _format_duration_minutes(dur_seconds)
            if dur_label:
                parts.append(dur_label)
            subtitle = " · ".join(parts)

        raw_type = str(raw.get("mediaType") or raw.get("Type") or "").strip().lower()
        if raw_type in ("audio", "music", "track"):
            media_type: MediaType = "audio"
        elif raw_type == "live":
            media_type = "live"
        elif raw_type in ("video", "movie", "episode"):
            media_type = "video"
        elif default_media_type is not None:
            media_type = default_media_type
        elif is_somafm_channel:
            media_type = "audio"
        elif iptv_channel:
            media_type = "live"
        else:
            media_type = detect_media_type_from_url(url, audio_extensions) or "video"

        pref_raw = str(raw.get("preferredBackend") or "auto").strip().lower()
        pref = pref_raw if pref_raw in ("auto", "avpro", "unity") else "auto"

        raw_thumb = str(
            raw.get("thumbnailUrl")
            or raw.get("ThumbnailUrl")
            or raw.get("ImageUrl")
            or raw.get("imageUrl")
            or raw.get("PosterUrl")
            or raw.get("xlimage")
            or raw.get("largeimage")
            or raw.get("image")
            or raw.get("thumbnailPath")
            or ""
        ).strip()
        thumb_url = _resolve_catalog_thumb_url(raw_thumb, source_origin)
        raw_sub_url = str(raw.get("subtitleUrl") or raw.get("SubtitleUrl") or "").strip()
        sub_url = _resolve_catalog_thumb_url(raw_sub_url, source_origin)
        has_subs = bool(raw.get("hasSubtitles") or raw.get("HasSubtitles") or sub_url)
        jf_item_id = str(raw.get("jellyfinItemId") or "").strip()[:128]
        jf_base_url = str(raw.get("jellyfinBaseUrl") or "").strip()[:2048]
        jf_api_key = str(raw.get("jellyfinApiKey") or "").strip()[:256]
        media_source = raw.get("mediaSource") if isinstance(raw.get("mediaSource"), dict) else None

        out.append(
            ServerListEntrySource(
                url=url,
                title=title[:160],
                subtitle=subtitle[:160],
                duration=max(0.0, dur_seconds),
                mediaType=media_type,
                preferredBackend=pref,  # type: ignore[arg-type]
                thumbnailUrl=thumb_url,
                hasSubtitles=has_subs,
                subtitleUrl=sub_url,
                jellyfinItemId=jf_item_id,
                jellyfinBaseUrl=jf_base_url,
                jellyfinApiKey=jf_api_key,
                mediaSource=media_source,
                seriesName=parsed_series,
                seasonNumber=parsed_season,
                episodeNumber=parsed_ep,
            )
        )
    return out


class ServerListManager:
    """Manages large server media lists (Jellyfin libraries, CDNBean/JSON catalogs,
    and manual URL lists) with compact 64-item pages (0..31) and 2,048 pre-baked slots."""

    def __init__(
        self,
        store: StateStore,
        resolver: MediaResolver,
        http_client: httpx.AsyncClient | None = None,
        validator: CatalogSourceValidator | None = None,
    ) -> None:
        self.store = store
        self.resolver = resolver
        self._http_client = http_client
        self._validator = validator
        self._lock = asyncio.Lock()
        self._revision: int = self.store.load_server_lists_revision()
        self._index: ServerListIndexPayload = ServerListIndexPayload(
            revision=self._revision,
            updatedAt=utc_now_iso(),
            pageSize=SERVER_LIST_PAGE_SIZE,
            maxSlots=MAX_SERVER_LIST_SLOTS,
            totalItems=0,
            totalPages=0,
            lists=[],
        )
        self._pages: dict[int, ServerListPagePayload] = {}
        self._slots: dict[int, ResolvedServerListTarget] = {}
        self._search_index: ServerListSearchIndexPayload = ServerListSearchIndexPayload(
            revision=self._revision,
            maxSlots=MAX_SERVER_LIST_SLOTS,
            totalItems=0,
            titles=[],
            mediaTypes=[],
        )
        self._last_entries_by_id: dict[str, list[ServerListEntrySource]] = {}
        self._catalog_entries: list[tuple[ServerListSourceConfig, list[ServerListEntrySource]]] = []
        self._catalog_slot_by_obj_id: dict[int, int] = {}
        self._catalog_slot_by_key: dict[tuple[str, str, str], int] = {}
        self._catalog_resolved_media_types: dict[int, MediaType] = {}
        self._web_rows: list[dict[str, Any]] = []
        self._web_blobs: list[str] = []
        self._web_search_targets: list[ResolvedServerListTarget] = []
        self._web_indices_by_list: dict[str, array] = {}
        self._web_index_sets_by_list: dict[str, array] = {}
        self._web_lists_meta: list[dict[str, Any]] = []
        self._web_source_kinds_by_id: dict[str, str] = {}
        self._web_total_catalog_items: int = 0
        self._web_trigrams: dict[str, array] = {}
        self._web_query_cache: OrderedDict[tuple[str, str], list[int]] = OrderedDict()

    @staticmethod
    def _extract_search_trigrams(blob: str) -> set[str]:
        out: set[str] = set()
        for tok in _TRIGRAM_TOKEN_RE.findall(blob):
            if len(tok) < 3:
                continue
            for i in range(len(tok) - 2):
                out.add(tok[i : i + 3])
                if len(out) >= _MAX_TRIGRAMS_PER_ITEM:
                    return out
        return out

    @staticmethod
    def _sources_signature(
        sources: list[ServerListSourceConfig],
        settings: ServerSettings,
    ) -> str:
        payload = {
            "audioExtensions": [str(ext).lower() for ext in settings.defaults.audioExtensions],
            "sources": [src.model_dump(mode="json") for src in sources],
        }
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def set_http_client(self, client: httpx.AsyncClient | None) -> None:
        self._http_client = client

    def set_validator(self, validator: CatalogSourceValidator | None) -> None:
        self._validator = validator
        if validator is not None and self._web_search_targets:
            self._sync_validation_targets()

    def _sync_validation_targets(self) -> None:
        if self._validator is None:
            return
        targets: list[ValidationTarget] = []
        for target in self._web_search_targets:
            raw_url = target.sourceUrl or target.publicSourceUrl
            key = compute_validation_key(raw_url)
            if not key or not raw_url:
                continue
            targets.append(
                ValidationTarget(
                    key=key,
                    url=raw_url,
                    title=target.title,
                    list_id=target.listId,
                    media_type=target.mediaType,
                    source_kind=self._web_source_kinds_by_id.get(target.listId, ""),
                )
            )
        self._validator.sync_catalog(targets)

    @property
    def index(self) -> ServerListIndexPayload:
        return self._index

    @property
    def search_index(self) -> ServerListSearchIndexPayload:
        return self._search_index

    @property
    def slot_count(self) -> int:
        return len(self._slots)

    def get_slot(self, slot: int) -> ResolvedServerListTarget | None:
        return self._slots.get(slot)

    def _build_grouped_series(self, query: str = "") -> list[dict[str, Any]]:
        """Aggregate grouped Series -> Seasons -> Episodes across the full web catalog."""
        clean_q = str(query or "").strip().lower()
        tokens = [t for t in clean_q.split() if t]

        buckets: dict[str, dict[str, Any]] = {}

        def _add_episode(
            *,
            slot: int,
            list_id: str,
            title: str,
            subtitle: str,
            duration: float,
            media_type: MediaType,
            safe_public_url: str,
            has_thumb_source: bool,
            has_subtitles: bool,
            subtitle_url: str,
            jellyfin_item_id: str,
            s_name: str,
            s_season: int,
            s_ep: int,
        ) -> None:
            key = s_name.lower()
            bucket = buckets.get(key)
            if bucket is None:
                bucket = {
                    "name": s_name,
                    "listId": list_id,
                    "startSlot": slot,
                    "thumbnailUrl": "",
                    "hasThumbnail": False,
                    "episodes": [],
                }
                buckets[key] = bucket
            elif slot >= 0 and (bucket["startSlot"] < 0 or slot < bucket["startSlot"]):
                bucket["startSlot"] = slot

            ep_has_thumb = slot >= 0 and has_thumb_source
            ep_thumb_url = f"/api/v1/server-lists/thumb/{slot}.jpg" if ep_has_thumb else ""
            if ep_has_thumb and not bucket["thumbnailUrl"]:
                bucket["thumbnailUrl"] = ep_thumb_url
                bucket["hasThumbnail"] = True

            ep_dict: dict[str, Any] = {
                "slot": slot,
                "listId": list_id,
                "sourceId": list_id,
                "title": title,
                "subtitle": subtitle,
                "duration": max(0.0, float(duration or 0.0)),
                "mediaType": media_type,
                "seriesName": s_name,
                "seasonNumber": s_season,
                "episodeNumber": s_ep,
                "url": safe_public_url,
                "sourceUrl": safe_public_url,
                "hasThumbnail": ep_has_thumb,
                "thumbnailUrl": ep_thumb_url,
                "hasSubtitles": has_subtitles,
                "subtitleUrl": subtitle_url,
                "jellyfinItemId": jellyfin_item_id,
            }
            if self._validator is not None:
                ep_dict.update(self._validator.get_item_fields(safe_public_url))
            bucket["episodes"].append(ep_dict)

        if self._catalog_entries:
            for source, entries in self._catalog_entries:
                for entry in entries:
                    url = entry.url.strip()
                    if not url:
                        continue
                    title = (entry.title or url).strip()[:160]
                    s_name = entry.seriesName.strip()
                    s_season = max(0, int(entry.seasonNumber or 0))
                    s_ep = max(0, int(entry.episodeNumber or 0))
                    if not s_name or (s_season == 0 and s_ep == 0):
                        s_name, s_season, s_ep = extract_series_episode_info(
                            title,
                            series_name=s_name,
                            season_num=s_season if s_season > 0 else None,
                            ep_num=s_ep if s_ep > 0 else None,
                        )
                    if not s_name:
                        continue

                    safe_public_url = self._strip_api_key(url)[:2048]
                    slot = self._catalog_slot_by_obj_id.get(id(entry), -1)
                    if slot < 0:
                        slot = self._catalog_slot_by_key.get((source.id, safe_public_url, title), -1)
                    media_type: MediaType = (
                        self._catalog_resolved_media_types.get(id(entry))
                        or entry.mediaType
                        or source.mediaTypeOverride
                        or detect_media_type_from_url(url)
                        or "video"
                    )
                    safe_sub_url = self._strip_api_key(entry.subtitleUrl)[:2048]
                    _add_episode(
                        slot=slot,
                        list_id=source.id,
                        title=title,
                        subtitle=entry.subtitle.strip()[:160],
                        duration=max(0.0, float(entry.duration or 0.0)),
                        media_type=media_type,
                        safe_public_url=safe_public_url,
                        has_thumb_source=bool(entry.thumbnailUrl),
                        has_subtitles=bool(entry.hasSubtitles or entry.subtitleUrl),
                        subtitle_url=safe_sub_url,
                        jellyfin_item_id=entry.jellyfinItemId,
                        s_name=s_name,
                        s_season=s_season,
                        s_ep=s_ep,
                    )
        else:
            for slot in sorted(self._slots):
                target = self._slots[slot]
                s_name = target.seriesName.strip()
                s_season = max(0, int(target.seasonNumber or 0))
                s_ep = max(0, int(target.episodeNumber or 0))
                if not s_name:
                    s_name, s_season, s_ep = extract_series_episode_info(target.title)
                if not s_name:
                    continue
                safe_public_url = self._strip_api_key(target.publicSourceUrl or target.sourceUrl)[:2048]
                safe_sub_url = self._strip_api_key(target.subtitleUrl)[:2048]
                _add_episode(
                    slot=slot,
                    list_id=target.listId,
                    title=target.title,
                    subtitle=target.subtitle,
                    duration=max(0.0, float(target.duration or 0.0)),
                    media_type=target.mediaType,
                    safe_public_url=safe_public_url,
                    has_thumb_source=bool(target.thumbnailUrl),
                    has_subtitles=bool(target.hasSubtitles or target.subtitleUrl),
                    subtitle_url=safe_sub_url,
                    jellyfin_item_id=target.jellyfinItemId,
                    s_name=s_name,
                    s_season=s_season,
                    s_ep=s_ep,
                )

        out: list[dict[str, Any]] = []
        for bucket in sorted(buckets.values(), key=lambda b: str(b["name"]).lower()):
            name_low = str(bucket["name"]).lower()
            eps: list[dict[str, Any]] = bucket["episodes"]
            if tokens:
                if all(tok in name_low for tok in tokens):
                    matched_eps = eps
                else:
                    matched_eps = [
                        ep
                        for ep in eps
                        if all(
                            tok in f"{name_low} {str(ep['title']).lower()} {str(ep['subtitle']).lower()}"
                            for tok in tokens
                        )
                    ]
                    if not matched_eps:
                        continue
            else:
                matched_eps = eps

            seasons_map: dict[int, list[dict[str, Any]]] = {}
            for ep in matched_eps:
                seasons_map.setdefault(int(ep["seasonNumber"]), []).append(ep)

            seasons_list: list[dict[str, Any]] = []
            for s_num in sorted(seasons_map):
                s_eps = sorted(
                    seasons_map[s_num],
                    key=lambda e: (int(e["episodeNumber"]), str(e["title"]).lower(), int(e["slot"])),
                )
                seasons_list.append(
                    {
                        "seasonNumber": s_num,
                        "episodeCount": len(s_eps),
                        "episodes": s_eps,
                    }
                )

            out.append(
                {
                    "name": bucket["name"],
                    "listId": bucket["listId"],
                    "startSlot": bucket["startSlot"],
                    "seasonCount": max(1, len(seasons_list)),
                    "episodeCount": len(matched_eps),
                    "hasThumbnail": bool(bucket["hasThumbnail"]),
                    "thumbnailUrl": bucket["thumbnailUrl"],
                    "seasons": seasons_list,
                }
            )

        return out

    def get_grouped_series_page(
        self,
        query: str = "",
        limit: int = 500,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        """Return a paginated slice of grouped series plus total matching series count."""
        capped_limit = max(1, min(int(limit), 2000))
        safe_offset = max(0, int(offset))
        all_series = self._build_grouped_series(query=query)
        total_count = len(all_series)
        return all_series[safe_offset : safe_offset + capped_limit], total_count

    def get_grouped_series(self, query: str = "", limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        """Return grouped Series -> Seasons -> Episodes using strictly redacted/proxy URLs."""
        page, _ = self.get_grouped_series_page(query=query, limit=limit, offset=offset)
        return page

    @staticmethod
    def _allocate_in_world_list_budgets(
        avail_counts: list[int],
        max_slots: int = MAX_SERVER_LIST_SLOTS,
        align: int = UI_ROW_ALIGNMENT,
    ) -> list[int]:
        """Fair water-filling allocator across non-empty lists respecting 8-slot row alignment."""
        if not avail_counts or max_slots <= 0:
            return [0] * len(avail_counts)

        cursor = 0
        fits_all = True
        for count in avail_counts:
            if count <= 0:
                continue
            if cursor % align != 0:
                cursor += align - (cursor % align)
            if cursor + count > max_slots:
                fits_all = False
                break
            cursor += count
        if fits_all:
            return list(avail_counts)

        total_blocks = max_slots // align
        non_empty = [i for i, c in enumerate(avail_counts) if c > 0]
        if total_blocks <= 0 or not non_empty:
            return [0] * len(avail_counts)

        if len(non_empty) > total_blocks:
            out = [0] * len(avail_counts)
            for idx in non_empty[:total_blocks]:
                out[idx] = min(avail_counts[idx], align)
            return out

        max_blocks = {i: math.ceil(avail_counts[i] / align) for i in non_empty}
        blocks = {i: 0 for i in non_empty}
        remaining = total_blocks
        while remaining > 0:
            active = [i for i in non_empty if blocks[i] < max_blocks[i]]
            if not active:
                break
            if remaining >= len(active):
                min_headroom = min(max_blocks[i] - blocks[i] for i in active)
                step = min(remaining // len(active), min_headroom)
                for i in active:
                    blocks[i] += step
                remaining -= step * len(active)
            else:
                for i in active[:remaining]:
                    blocks[i] += 1
                remaining = 0

        return [min(avail_counts[i], blocks.get(i, 0) * align) for i in range(len(avail_counts))]

    def get_page(self, page: int) -> ServerListPagePayload:
        existing = self._pages.get(page)
        if existing is not None:
            return existing
        return ServerListPagePayload(
            revision=self._revision,
            page=page,
            pageSize=SERVER_LIST_PAGE_SIZE,
            totalPages=self._index.totalPages,
            items=[],
        )

    def _build_web_catalog_index(self) -> None:
        """Pre-compute API payloads, per-list index slices, and a compact uint32 trigram search index."""
        summary_by_id = {s.id: s for s in self._index.lists}
        lists_meta: list[dict[str, Any]] = []
        source_kinds_by_id: dict[str, str] = {}
        web_rows: list[dict[str, Any]] = []
        web_blobs: list[str] = []
        web_targets: list[ResolvedServerListTarget] = []
        indices_by_list: dict[str, array] = {}
        index_sets_by_list: dict[str, array] = {}
        trigrams: dict[str, array] = {}
        total_catalog_items = 0
        karaoke_source_tag = sys.intern("karaoke")

        for source, entries in self._catalog_entries:
            total_catalog_items += len(entries)
            list_id = sys.intern(source.id)
            list_title = sys.intern(source.title)
            source_kind = sys.intern(source.kind)
            source_preferred = sys.intern(source.preferredBackend)
            source_kinds_by_id[list_id] = source_kind
            sm = summary_by_id.get(list_id)
            lists_meta.append(
                {
                    "id": list_id,
                    "title": list_title,
                    "kind": source_kind,
                    "itemCount": len(entries),
                    "inWorldCount": sm.itemCount if sm is not None else 0,
                    "truncated": len(entries) > (sm.itemCount if sm is not None else 0),
                }
            )
            list_bucket = array("I")
            source_title_low = list_title.lower()
            source_id_low = list_id.lower()

            for entry in entries:
                raw_url = entry.url.strip()
                if not raw_url:
                    continue
                title = (entry.title or raw_url).strip()[:160]
                subtitle = entry.subtitle.strip()[:160]
                series_name = entry.seriesName.strip()[:120]
                duration = max(0.0, float(entry.duration or 0.0))

                slot = self._catalog_slot_by_obj_id.get(id(entry), -1)
                public_url = self._strip_api_key(raw_url)[:2048]
                if slot < 0:
                    slot = self._catalog_slot_by_key.get((list_id, public_url, title), -1)

                media_type = sys.intern(
                    self._catalog_resolved_media_types.get(id(entry)) or entry.mediaType or "video"
                )
                preferred = sys.intern(
                    entry.preferredBackend if entry.preferredBackend != "auto" else source_preferred
                )
                has_thumb = False
                thumb_url = ""
                if slot >= 0 and entry.thumbnailUrl:
                    has_thumb = True
                    thumb_url = f"/api/v1/server-lists/thumb/{slot}.jpg"
                elif (
                    entry.thumbnailUrl
                    and source_kind in _PUBLIC_CATALOG_KINDS
                    and entry.thumbnailUrl.lower().startswith("https://")
                    and "api_key=" not in entry.thumbnailUrl.lower()
                    and "x-plex-token=" not in entry.thumbnailUrl.lower()
                    and "password=" not in entry.thumbnailUrl.lower()
                ):
                    has_thumb = True
                    thumb_url = entry.thumbnailUrl[:2048]

                raw_sub_url = (entry.subtitleUrl or "").strip()[:2048]
                public_sub_url = self._strip_api_key(raw_sub_url)[:2048]
                has_subs = bool(entry.hasSubtitles or raw_sub_url)

                is_karaoke = list_id.startswith("karamoe") or ("karaoke" in subtitle.lower())
                row_idx = len(web_rows)
                web_rows.append(
                    {
                        "slot": slot,
                        "listId": list_id,
                        "sourceId": list_id,
                        "sourceName": list_title,
                        "source": karaoke_source_tag if is_karaoke else source_kind,
                        "title": title or public_url,
                        "subtitle": subtitle,
                        "duration": duration,
                        "mediaType": media_type,
                        "itemType": media_type,
                        "preferredBackend": preferred,
                        "url": public_url,
                        "sourceUrl": public_url,
                        "hasThumbnail": has_thumb,
                        "thumbnailUrl": thumb_url,
                        "hasSubtitles": has_subs,
                        "subtitleUrl": public_sub_url,
                        "isKaraoke": is_karaoke,
                    }
                )
                web_targets.append(
                    ResolvedServerListTarget(
                        slot=slot,
                        listId=list_id,
                        sourceUrl=raw_url,
                        publicSourceUrl=public_url,
                        title=title or public_url,
                        subtitle=subtitle,
                        duration=duration,
                        mediaType=media_type,
                        preferredBackend=preferred,
                        thumbnailUrl=entry.thumbnailUrl[:2048] if (slot >= 0 or source_kind in _PUBLIC_CATALOG_KINDS) else "",
                        hasSubtitles=has_subs,
                        subtitleUrl=raw_sub_url,
                        jellyfinItemId=entry.jellyfinItemId,
                        jellyfinBaseUrl=entry.jellyfinBaseUrl,
                        jellyfinApiKey=entry.jellyfinApiKey,
                        mediaSource=entry.mediaSource,
                        seriesName=series_name,
                        seasonNumber=max(0, int(entry.seasonNumber or 0)),
                        episodeNumber=max(0, int(entry.episodeNumber or 0)),
                    )
                )
                blob = f"{title} {subtitle} {series_name} {source_title_low} {source_id_low}".lower()
                web_blobs.append(blob)
                list_bucket.append(row_idx)
                for tg in self._extract_search_trigrams(blob):
                    bucket = trigrams.get(tg)
                    if bucket is None:
                        bucket = array("I")
                        trigrams[tg] = bucket
                    bucket.append(row_idx)

            indices_by_list[list_id] = list_bucket
            index_sets_by_list[list_id] = list_bucket

        self._web_rows = web_rows
        self._web_blobs = web_blobs
        self._web_search_targets = web_targets
        self._web_indices_by_list = indices_by_list
        self._web_index_sets_by_list = index_sets_by_list
        self._web_lists_meta = lists_meta
        self._web_source_kinds_by_id = source_kinds_by_id
        self._web_total_catalog_items = total_catalog_items
        self._web_trigrams = trigrams
        self._web_query_cache.clear()
        self._sync_validation_targets()

    def _query_matching_indices(self, list_id: str, clean_q: str) -> list[int]:
        clean_list = str(list_id or "all").strip() or "all"
        if not clean_q:
            if clean_list == "all":
                return list(range(len(self._web_rows)))
            arr = self._web_indices_by_list.get(clean_list)
            return arr.tolist() if arr is not None else []

        cache_key = (clean_list, clean_q)
        cached = self._web_query_cache.get(cache_key)
        if cached is not None:
            self._web_query_cache.move_to_end(cache_key)
            return cached

        tokens = [t for t in clean_q.split() if t]
        if not tokens:
            return []

        candidate_arrays: list[array] = []
        if clean_list != "all":
            list_arr = self._web_index_sets_by_list.get(clean_list)
            if not list_arr:
                self._web_query_cache[cache_key] = []
                while len(self._web_query_cache) > MAX_WEB_QUERY_CACHE:
                    self._web_query_cache.popitem(last=False)
                return []
            candidate_arrays.append(list_arr)

        for tok in tokens:
            for sub in _TRIGRAM_TOKEN_RE.findall(tok):
                if len(sub) < 3:
                    continue
                for i in range(len(sub) - 2):
                    tg = sub[i : i + 3]
                    posting = self._web_trigrams.get(tg)
                    if not posting:
                        self._web_query_cache[cache_key] = []
                        while len(self._web_query_cache) > MAX_WEB_QUERY_CACHE:
                            self._web_query_cache.popitem(last=False)
                        return []
                    candidate_arrays.append(posting)

        blobs = self._web_blobs
        if candidate_arrays:
            narrowed = _intersect_sorted_u32(candidate_arrays)
            matched = [idx for idx in narrowed if all(tok in blobs[idx] for tok in tokens)]
        else:
            base_indices = range(len(blobs)) if clean_list == "all" else self._web_indices_by_list.get(clean_list, ())
            matched = [idx for idx in base_indices if all(tok in blobs[idx] for tok in tokens)]

        self._web_query_cache[cache_key] = matched
        while len(self._web_query_cache) > MAX_WEB_QUERY_CACHE:
            self._web_query_cache.popitem(last=False)
        return matched

    def search_targets(
        self,
        query: str,
        *,
        list_id: str = "all",
        limit: int = 120,
    ) -> list[ResolvedServerListTarget]:
        """Fast trigram-indexed lookup across ALL cached entries (including items > 2,048)."""
        clean_q = str(query or "").strip().lower()
        if not clean_q or not self._web_search_targets:
            return []
        cap = max(1, min(int(limit), 500))
        indices = self._query_matching_indices(list_id, clean_q)
        return [self._web_search_targets[idx] for idx in indices[:cap]]

    def get_web_catalog_page(
        self,
        *,
        list_id: str = "all",
        query: str = "",
        page: int = 0,
        page_size: int = 36,
        status_filter: str = "all",
    ) -> dict[str, Any]:
        """Return a fast O(1)/trigram-indexed paginated slice across all cached entries (up to 50k/list)."""
        clean_list_id = str(list_id or "all").strip() or "all"
        clean_q = str(query or "").strip().lower()
        clean_status = str(status_filter or "all").strip().lower()
        if clean_status not in ("all", "passed", "failed", "waiting"):
            clean_status = "all"
        safe_limit = max(1, min(int(page_size), 100))
        safe_page = max(0, int(page))

        if clean_status != "all" and self._validator is not None:
            if not clean_q:
                if clean_list_id == "all":
                    base_indices: list[int] | range | array = range(len(self._web_rows))
                else:
                    base_indices = self._web_indices_by_list.get(clean_list_id, ())
            else:
                base_indices = self._query_matching_indices(clean_list_id, clean_q)
            matching = [
                idx
                for idx in base_indices
                if self._validator.get_status(
                    self._web_search_targets[idx].sourceUrl
                    if idx < len(self._web_search_targets)
                    else str(self._web_rows[idx].get("url") or "")
                )
                == clean_status
            ]
            total_items = len(matching)
            total_pages = math.ceil(total_items / safe_limit) if total_items > 0 else 0
            if total_pages > 0 and safe_page >= total_pages:
                safe_page = total_pages - 1
            start = safe_page * safe_limit
            slice_indices = list(matching[start : start + safe_limit])
        elif not clean_q:
            if clean_list_id == "all":
                total_items = len(self._web_rows)
                total_pages = math.ceil(total_items / safe_limit) if total_items > 0 else 0
                if total_pages > 0 and safe_page >= total_pages:
                    safe_page = total_pages - 1
                start = safe_page * safe_limit
                slice_indices = list(range(start, min(total_items, start + safe_limit)))
            else:
                list_indices = self._web_indices_by_list.get(clean_list_id, ())
                total_items = len(list_indices)
                total_pages = math.ceil(total_items / safe_limit) if total_items > 0 else 0
                if total_pages > 0 and safe_page >= total_pages:
                    safe_page = total_pages - 1
                start = safe_page * safe_limit
                slice_indices = list(list_indices[start : start + safe_limit])
        else:
            matching = self._query_matching_indices(clean_list_id, clean_q)
            total_items = len(matching)
            total_pages = math.ceil(total_items / safe_limit) if total_items > 0 else 0
            if total_pages > 0 and safe_page >= total_pages:
                safe_page = total_pages - 1
            start = safe_page * safe_limit
            slice_indices = list(matching[start : start + safe_limit])

        if self._validator is not None:
            page_rows = [
                self._validator.annotate_row(
                    self._web_rows[idx],
                    raw_url=self._web_search_targets[idx].sourceUrl if idx < len(self._web_search_targets) else "",
                )
                for idx in slice_indices
            ]
            validation_summary: dict[str, Any] | None = self._validator.get_summary(clean_list_id)
        else:
            page_rows = [self._web_rows[idx] for idx in slice_indices]
            validation_summary = None

        out: dict[str, Any] = {
            "revision": self._revision,
            "page": safe_page,
            "pageSize": safe_limit,
            "totalItems": total_items,
            "totalPages": total_pages,
            "totalCatalogItems": self._web_total_catalog_items,
            "statusFilter": clean_status,
            "lists": self._web_lists_meta,
            "items": page_rows,
        }
        if validation_summary is not None:
            out["validationSummary"] = validation_summary
        return out

    async def rebuild(
        self,
        settings: ServerSettings,
        sources: list[ServerListSourceConfig],
    ) -> ServerListIndexPayload:
        async with self._lock:
            resolved_groups: list[tuple[ServerListSourceConfig, list[ServerListEntrySource]]] = []

            for source in sources:
                entries: list[ServerListEntrySource] = list(source.entries)
                if source.kind == "jellyfin" and source.baseUrl:
                    try:
                        fetched = await self._fetch_jellyfin_items(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch Jellyfin server list %s (%s); keeping previous entries: %s",
                            source.id,
                            source.baseUrl,
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))
                elif source.kind == "plex" and source.baseUrl:
                    try:
                        fetched = await self._fetch_plex_items(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch Plex server list %s (%s); keeping previous entries: %s",
                            source.id,
                            self._strip_api_key(source.baseUrl),
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))
                elif source.kind == "subsonic" and source.baseUrl:
                    try:
                        fetched = await self._fetch_subsonic_items(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch Subsonic server list %s (%s); keeping previous entries: %s",
                            source.id,
                            self._strip_api_key(source.baseUrl),
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))
                elif source.kind == "json_catalog" and source.sourceUrl:
                    try:
                        fetched = await self._fetch_json_catalog(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch JSON server list %s (%s); keeping previous entries: %s",
                            source.id,
                            source.sourceUrl,
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))
                elif source.kind == "m3u_catalog" and source.sourceUrl:
                    try:
                        fetched = await self._fetch_m3u_catalog(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch M3U server list %s (%s); keeping previous entries: %s",
                            source.id,
                            source.sourceUrl,
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))
                elif source.kind == "rss_feed" and source.sourceUrl:
                    try:
                        fetched = await self._fetch_rss_feed(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch RSS/Atom server list %s (%s); keeping previous entries: %s",
                            source.id,
                            self._strip_api_key(source.sourceUrl),
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))
                elif source.kind == "archive_org" and source.sourceUrl:
                    try:
                        fetched = await self._fetch_archive_org(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch Archive.org server list %s (%s); keeping previous entries: %s",
                            source.id,
                            source.sourceUrl,
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))
                elif source.kind == "http_index" and source.sourceUrl:
                    try:
                        fetched = await self._fetch_http_index(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch HTTP directory server list %s (%s); keeping previous entries: %s",
                            source.id,
                            self._strip_api_key(source.sourceUrl),
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))
                elif source.kind == "peertube" and source.sourceUrl:
                    try:
                        fetched = await self._fetch_peertube(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch PeerTube server list %s (%s); keeping previous entries: %s",
                            source.id,
                            source.sourceUrl,
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))
                elif source.kind == "funkwhale" and source.sourceUrl:
                    try:
                        fetched = await self._fetch_funkwhale(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch Funkwhale server list %s (%s); keeping previous entries: %s",
                            source.id,
                            self._strip_api_key(source.sourceUrl),
                            exc,
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))
                elif source.kind == "xtream" and source.baseUrl:
                    try:
                        fetched = await self._fetch_xtream(source, settings)
                        entries.extend(fetched)
                        self._last_entries_by_id[source.id] = list(fetched)
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch Xtream server list %s (%s); keeping previous entries: %s",
                            source.id,
                            self._strip_api_key(source.baseUrl),
                            self._strip_api_key(str(exc)),
                        )
                        entries.extend(self._last_entries_by_id.get(source.id, []))

                resolved_groups.append((source, entries[: min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)]))
            index = await asyncio.to_thread(self._commit_resolved_groups, settings, resolved_groups)
            await asyncio.to_thread(self._save_disk_cache, settings, sources, time.time())
            return index

    def _commit_resolved_groups(
        self,
        settings: ServerSettings,
        resolved_groups: list[tuple[ServerListSourceConfig, list[ServerListEntrySource]]],
    ) -> ServerListIndexPayload:

        prepared_by_list: list[tuple[ServerListSourceConfig, list[tuple[ServerListEntrySource, str, int, int]]]] = []
        catalog_entries: list[tuple[ServerListSourceConfig, list[ServerListEntrySource]]] = []
        resolved_media_types: dict[int, MediaType] = {}

        for source, entries in resolved_groups:
            prepared: list[tuple[ServerListEntrySource, str, int, int]] = []
            for entry in entries:
                url = entry.url.strip()
                if not url:
                    continue
                s_name = entry.seriesName.strip()
                s_season = max(0, int(entry.seasonNumber or 0))
                s_ep = max(0, int(entry.episodeNumber or 0))
                if not s_name or (s_season == 0 and s_ep == 0):
                    s_name, s_season, s_ep = extract_series_episode_info(
                        entry.title,
                        series_name=s_name,
                        season_num=s_season if s_season > 0 else None,
                        ep_num=s_ep if s_ep > 0 else None,
                    )
                resolved_media_types[id(entry)] = self._resolve_media_type(source, entry, settings)
                prepared.append((entry, s_name, s_season, s_ep))

            if any(s_name for _, s_name, _, _ in prepared):
                prepared.sort(
                    key=lambda tup: (
                        0 if tup[1] else 1,
                        tup[1].lower() if tup[1] else "\uffff" + tup[0].title.lower(),
                        tup[2],
                        tup[3],
                        tup[0].title.lower(),
                    )
                )
            prepared_by_list.append((source, prepared))
            catalog_entries.append((source, [tup[0] for tup in prepared]))

        budgets = self._allocate_in_world_list_budgets(
            [len(p) for _, p in prepared_by_list],
            max_slots=MAX_SERVER_LIST_SLOTS,
            align=UI_ROW_ALIGNMENT,
        )

        new_slots: dict[int, ResolvedServerListTarget] = {}
        pages_items: dict[int, list[ServerListItem]] = {}
        summaries: list[ServerListSummary] = []
        slot_by_obj_id: dict[int, int] = {}
        slot_by_key: dict[tuple[str, str, str], int] = {}

        cursor = 0
        total_items = 0

        for list_idx, (source, prepared) in enumerate(prepared_by_list):
            avail_count = len(prepared)
            budget = budgets[list_idx]

            if budget <= 0:
                aligned_cursor = cursor
                if aligned_cursor % UI_ROW_ALIGNMENT != 0:
                    aligned_cursor += UI_ROW_ALIGNMENT - (aligned_cursor % UI_ROW_ALIGNMENT)
                if aligned_cursor >= MAX_SERVER_LIST_SLOTS:
                    if avail_count > 0:
                        logger.warning(
                            "Reached maximum %d server-list slots; skipping list %s.",
                            MAX_SERVER_LIST_SLOTS,
                            source.id,
                        )
                    continue
                summaries.append(
                    ServerListSummary(
                        id=source.id,
                        title=source.title,
                        kind=source.kind,
                        startSlot=aligned_cursor,
                        itemCount=0,
                        totalAvailableItems=avail_count,
                        truncated=avail_count > 0,
                        groups=[],
                    )
                )
                continue

            # Align every list's startSlot to a multiple of 8 (UI row page size) so every
            # 8-row UI page lives strictly inside one single 64-item server page.
            if cursor % UI_ROW_ALIGNMENT != 0:
                cursor += UI_ROW_ALIGNMENT - (cursor % UI_ROW_ALIGNMENT)
            if cursor >= MAX_SERVER_LIST_SLOTS:
                logger.warning("Reached maximum %d server-list slots; skipping list %s.", MAX_SERVER_LIST_SLOTS, source.id)
                break

            start_slot = cursor
            count_for_list = 0

            list_groups: list[ServerListGroupSummary] = []
            cur_group_key = ""
            cur_group_name = ""
            cur_group_start = 0
            cur_group_count = 0
            cur_group_seasons: set[int] = set()

            def _flush_group() -> None:
                nonlocal cur_group_key, cur_group_name, cur_group_start, cur_group_count, cur_group_seasons
                if cur_group_key and cur_group_count > 0:
                    list_groups.append(
                        ServerListGroupSummary(
                            name=cur_group_name,
                            startSlot=cur_group_start,
                            itemCount=cur_group_count,
                            seasonCount=max(1, len(cur_group_seasons)),
                        )
                    )
                cur_group_key = ""
                cur_group_name = ""
                cur_group_start = 0
                cur_group_count = 0
                cur_group_seasons = set()

            for entry, s_name, s_season, s_ep in prepared[:budget]:
                if cursor >= MAX_SERVER_LIST_SLOTS:
                    break
                url = entry.url.strip()

                media_type = resolved_media_types.get(id(entry)) or self._resolve_media_type(source, entry, settings)
                preferred = entry.preferredBackend if entry.preferredBackend != "auto" else source.preferredBackend
                title = (entry.title or url).strip()[:160]
                subtitle = entry.subtitle.strip()[:160]
                duration = max(0.0, float(entry.duration or 0.0))

                public_url = self._strip_api_key(url)
                slot = cursor
                cursor += 1
                count_for_list += 1
                total_items += 1

                slot_by_obj_id[id(entry)] = slot
                slot_by_key.setdefault((source.id, public_url[:2048], title), slot)

                g_key = s_name.lower() if s_name else ""
                if g_key:
                    if g_key == cur_group_key:
                        cur_group_count += 1
                        if s_season > 0:
                            cur_group_seasons.add(s_season)
                    else:
                        _flush_group()
                        cur_group_key = g_key
                        cur_group_name = s_name
                        cur_group_start = slot
                        cur_group_count = 1
                        cur_group_seasons = {s_season} if s_season > 0 else set()
                else:
                    _flush_group()

                raw_sub_url = (entry.subtitleUrl or "").strip()[:2048]
                public_sub_url = self._strip_api_key(raw_sub_url)[:2048]
                has_subs = bool(entry.hasSubtitles or raw_sub_url)

                new_slots[slot] = ResolvedServerListTarget(
                    slot=slot,
                    listId=source.id,
                    sourceUrl=url,
                    publicSourceUrl=public_url[:2048],
                    title=title,
                    subtitle=subtitle,
                    duration=duration,
                    mediaType=media_type,
                    preferredBackend=preferred,
                    thumbnailUrl=entry.thumbnailUrl[:2048],
                    hasSubtitles=has_subs,
                    subtitleUrl=raw_sub_url,
                    jellyfinItemId=entry.jellyfinItemId,
                    jellyfinBaseUrl=entry.jellyfinBaseUrl,
                    jellyfinApiKey=entry.jellyfinApiKey,
                    mediaSource=entry.mediaSource,
                    seriesName=s_name,
                    seasonNumber=s_season,
                    episodeNumber=s_ep,
                )

                page_idx = slot // SERVER_LIST_PAGE_SIZE
                pages_items.setdefault(page_idx, []).append(
                    ServerListItem(
                        slot=slot,
                        listId=source.id,
                        title=title,
                        subtitle=subtitle,
                        duration=duration,
                        mediaType=media_type,
                        preferredBackend=preferred,
                        sourceUrl=public_url[:2048],
                        hasThumbnail=bool(entry.thumbnailUrl),
                        hasSubtitles=has_subs,
                        subtitleUrl=public_sub_url,
                        seriesName=s_name,
                        seasonNumber=s_season,
                        episodeNumber=s_ep,
                    )
                )

            _flush_group()

            summaries.append(
                ServerListSummary(
                    id=source.id,
                    title=source.title,
                    kind=source.kind,
                    startSlot=start_slot,
                    itemCount=count_for_list,
                    totalAvailableItems=avail_count,
                    truncated=count_for_list < avail_count,
                    groups=list_groups,
                )
            )

        total_pages = min(MAX_SERVER_LIST_PAGES, math.ceil(cursor / SERVER_LIST_PAGE_SIZE)) if cursor > 0 else 0
        self._revision += 1
        self._catalog_entries = catalog_entries
        self._catalog_slot_by_obj_id = slot_by_obj_id
        self._catalog_slot_by_key = slot_by_key
        self._catalog_resolved_media_types = resolved_media_types
        self._slots = new_slots
        self._pages = {
            p: ServerListPagePayload(
                revision=self._revision,
                page=p,
                pageSize=SERVER_LIST_PAGE_SIZE,
                totalPages=total_pages,
                items=pages_items.get(p, []),
            )
            for p in range(total_pages)
        }
        self._index = ServerListIndexPayload(
            revision=self._revision,
            updatedAt=utc_now_iso(),
            pageSize=SERVER_LIST_PAGE_SIZE,
            maxSlots=MAX_SERVER_LIST_SLOTS,
            totalItems=total_items,
            totalPages=total_pages,
            lists=summaries,
        )
        index_titles: list[str] = [""] * cursor
        index_media_types: list[int] = [0] * cursor
        for slot_idx, target in new_slots.items():
            if 0 <= slot_idx < cursor:
                index_titles[slot_idx] = target.title
                index_media_types[slot_idx] = _MEDIA_TYPE_TO_INT.get(target.mediaType, 0)
        self._search_index = ServerListSearchIndexPayload(
            protocolVersion=1,
            revision=self._revision,
            maxSlots=MAX_SERVER_LIST_SLOTS,
            totalItems=total_items,
            titles=index_titles,
            mediaTypes=index_media_types,
        )
        self.store.save_server_lists_revision(self._revision)
        self._build_web_catalog_index()
        return self._index

    def _cache_file_path(self) -> Path:
        return self.store.data_dir / SERVER_LISTS_CACHE_FILENAME

    def _save_disk_cache(
        self,
        settings: ServerSettings,
        sources: list[ServerListSourceConfig],
        saved_at_unix: float,
    ) -> None:
        cache_path = self._cache_file_path()
        if not sources:
            try:
                cache_path.unlink(missing_ok=True)
            except OSError:
                pass
            return

        payload = {
            "version": 1,
            "sourcesSignature": self._sources_signature(sources, settings),
            "savedAtUnix": float(saved_at_unix),
            "entriesById": {
                sid: [entry.model_dump(mode="json") for entry in entries]
                for sid, entries in self._last_entries_by_id.items()
            },
        }
        try:
            self.store.ensure_dir()
            fd, tmp_name = tempfile.mkstemp(
                dir=str(self.store.data_dir),
                prefix=".tmp-sl-cache-",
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
        except Exception as exc:
            logger.warning("Failed to persist server lists disk cache: %s", exc)

    async def load_disk_cache_async(
        self,
        settings: ServerSettings,
        sources: list[ServerListSourceConfig],
        *,
        max_age_s: float = 1800.0,
    ) -> tuple[bool, bool]:
        """Off-loop wrapper around `load_disk_cache` so large 24k+ catalogs never stall the event loop."""
        return await asyncio.to_thread(self.load_disk_cache, settings, sources, max_age_s=max_age_s)

    def load_disk_cache(
        self,
        settings: ServerSettings,
        sources: list[ServerListSourceConfig],
        *,
        max_age_s: float = 1800.0,
    ) -> tuple[bool, bool]:
        """Restore server-list catalogs and web search index from gzipped disk cache without network calls."""
        if not sources:
            return False, False
        cache_path = self._cache_file_path()
        if not cache_path.is_file():
            return False, False
        try:
            with gzip.open(cache_path, "rb") as gz:
                payload = json.loads(gz.read().decode("utf-8"))
        except Exception:
            return False, False

        if not isinstance(payload, dict) or payload.get("version") != 1:
            return False, False
        expected_sig = self._sources_signature(sources, settings)
        if payload.get("sourcesSignature") != expected_sig:
            return False, False

        raw_by_id = payload.get("entriesById")
        if not isinstance(raw_by_id, dict):
            return False, False

        restored_by_id: dict[str, list[ServerListEntrySource]] = {}
        resolved_groups: list[tuple[ServerListSourceConfig, list[ServerListEntrySource]]] = []
        for source in sources:
            entries: list[ServerListEntrySource] = list(source.entries)
            raw_list = raw_by_id.get(source.id)
            if isinstance(raw_list, list):
                parsed_remote: list[ServerListEntrySource] = []
                for item in raw_list:
                    try:
                        parsed_remote.append(ServerListEntrySource.model_validate(item))
                    except Exception:
                        continue
                restored_by_id[source.id] = parsed_remote
                entries.extend(parsed_remote)
            resolved_groups.append((source, entries[: min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)]))

        self._last_entries_by_id = restored_by_id
        self._commit_resolved_groups(settings, resolved_groups)
        try:
            saved_at = float(payload.get("savedAtUnix") or 0.0)
        except (TypeError, ValueError):
            saved_at = 0.0
        is_fresh = saved_at > 0.0 and (time.time() - saved_at) < max(60.0, float(max_age_s))
        return True, is_fresh

    async def _fetch_jellyfin_items(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        assert source.baseUrl is not None
        base = (
            await validate_external_url_async(
                source.baseUrl.strip().rstrip("/"),
                allowed_domains=settings.allowedDomains or None,
                blocked_domains=settings.blockedDomains or None,
                dns_resolver=self.resolver._dns_resolver,
                resolve_dns=self.resolver._resolve_dns,
            )
        ).rstrip("/")

        headers: dict[str, str] = {"Accept": "application/json"}
        if source.apiKey:
            headers["X-Emby-Token"] = source.apiKey

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(follow_redirects=False, verify=False, timeout=httpx.Timeout(20.0, read=45.0))
        results: list[ServerListEntrySource] = []
        start_index = 0
        limit_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)

        try:
            while len(results) < limit_cap:
                batch_limit = min(JELLYFIN_PAGE_BATCH, limit_cap - len(results))
                item_types_val = source.itemTypes or "Movie"
                sort_by_val = source.sortBy or "SortName"
                if "episode" in item_types_val.lower() and sort_by_val == "SortName":
                    sort_by_val = "SeriesSortName,ParentIndexNumber,IndexNumber"
                params: dict[str, str | int] = {
                    "recursive": "true",
                    "includeItemTypes": item_types_val,
                    "sortBy": sort_by_val,
                    "sortOrder": source.sortOrder or "Ascending",
                    "startIndex": start_index,
                    "limit": batch_limit,
                    "fields": "Genres,RunTimeTicks,ProductionYear,SeriesName,ParentIndexNumber,IndexNumber,Artists,ImageTags,MediaSources",
                }
                if source.parentId:
                    params["parentId"] = source.parentId
                if source.genres:
                    params["genres"] = source.genres
                if source.searchTerm:
                    params["searchTerm"] = source.searchTerm

                req_url = f"{base}/Items?{urlencode(params)}"
                resp = await client.get(req_url, headers=headers)
                if resp.status_code != 200:
                    raise RuntimeError(f"Jellyfin returned HTTP {resp.status_code}")

                payload = resp.json()
                raw_items = payload.get("Items") if isinstance(payload, dict) else None
                if not isinstance(raw_items, list) or not raw_items:
                    break

                for item in raw_items:
                    if not isinstance(item, dict):
                        continue
                    item_id = str(item.get("Id") or "").strip()
                    if not item_id:
                        continue
                    safe_id = quote(item_id, safe="")
                    item_type = str(item.get("Type") or "").strip()
                    is_audio = item_type.lower() == "audio" or source.mediaTypeOverride == "audio"
                    api_suffix = f"&api_key={quote(source.apiKey, safe='')}" if source.apiKey else ""

                    media_sources = item.get("MediaSources")
                    primary_ms = (
                        media_sources[0]
                        if isinstance(media_sources, list) and media_sources and isinstance(media_sources[0], dict)
                        else None
                    )

                    if is_audio:
                        stream_url = build_jellyfin_audio_stream_url(
                            base,
                            item_id,
                            primary_ms,
                            api_key=source.apiKey,
                        )
                        media_type: MediaType = "audio"
                    else:
                        stream_url = f"{base}/Videos/{safe_id}/stream.mp4?Static=true{api_suffix}"
                        media_type = "video"

                    artists = item.get("Artists")
                    artist_str = ", ".join(str(a) for a in artists[:2]) if isinstance(artists, list) else ""

                    image_tags = item.get("ImageTags")
                    has_thumb = bool(
                        (isinstance(image_tags, dict) and image_tags.get("Primary"))
                        or item.get("PrimaryImageTag")
                        or item.get("SeriesPrimaryImageTag")
                    )
                    thumb_url = (
                        extract_jellyfin_thumbnail_url(base, item_id)
                        if has_thumb
                        else ""
                    )

                    ms_streams = primary_ms.get("MediaStreams") if primary_ms else None
                    has_subs = bool(
                        isinstance(ms_streams, list)
                        and select_jellyfin_subtitle_stream(ms_streams, preferred_lang=settings.preferredAudioLang) is not None
                    )

                    normalized = {
                        "url": stream_url,
                        "Name": item.get("Name", ""),
                        "SeriesName": item.get("SeriesName", ""),
                        "EpisodeTitle": item.get("Name", "") if item_type.lower() == "episode" else "",
                        "ParentIndexNumber": item.get("ParentIndexNumber"),
                        "IndexNumber": item.get("IndexNumber"),
                        "ProductionYear": item.get("ProductionYear"),
                        "Genres": item.get("Genres", []),
                        "RunTimeTicks": item.get("RunTimeTicks"),
                        "Artist": artist_str,
                        "mediaType": media_type,
                        "thumbnailUrl": thumb_url,
                        "hasSubtitles": has_subs,
                        "jellyfinItemId": item_id,
                        "jellyfinBaseUrl": base,
                        "jellyfinApiKey": source.apiKey,
                        "mediaSource": primary_ms,
                    }
                    parsed = parse_cdnbean_or_generic_items(
                        [normalized],
                        default_media_type=media_type,
                        audio_extensions=settings.defaults.audioExtensions,
                    )
                    results.extend(parsed)
                    if len(results) >= limit_cap:
                        break

                start_index += len(raw_items)
                total_record_count = payload.get("TotalRecordCount")
                if isinstance(total_record_count, int) and start_index >= total_record_count:
                    break
                if len(raw_items) < batch_limit:
                    break
        finally:
            if own_client:
                await client.aclose()

        return results[:limit_cap]

    async def _fetch_remote_catalog_text(
        self,
        source_url: str,
        settings: ServerSettings,
        *,
        accept: str,
        label: str,
        http_client: httpx.AsyncClient | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> tuple[str, str]:
        validated = await validate_external_url_async(
            source_url.strip(),
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
        )

        provided_client = http_client or self._http_client
        own_client = provided_client is None
        client = provided_client or httpx.AsyncClient(follow_redirects=False, verify=False, timeout=httpx.Timeout(20.0, read=45.0))
        headers = {**_CATALOG_FETCH_HEADERS, "Accept": accept}
        if extra_headers:
            headers.update(extra_headers)
        try:
            async with client.stream("GET", validated, headers=headers) as resp:
                if resp.status_code != 200:
                    raise RuntimeError(f"{label} returned HTTP {resp.status_code}")
                chunks: list[bytes] = []
                total = 0
                async for chunk in resp.aiter_bytes(chunk_size=65536):
                    total += len(chunk)
                    if total > MAX_REMOTE_CATALOG_BYTES:
                        raise RuntimeError(f"{label} exceeds 16 MB safety limit.")
                    chunks.append(chunk)
                return validated, b"".join(chunks).decode("utf-8-sig", errors="replace")
        finally:
            if own_client:
                await client.aclose()

    async def _fetch_json_catalog(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        assert source.sourceUrl is not None
        target_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)
        own_client = self._http_client is None
        shared_client = self._http_client or httpx.AsyncClient(follow_redirects=False, verify=False, timeout=httpx.Timeout(20.0, read=45.0))
        try:
            validated, body = await self._fetch_remote_catalog_text(
                source.sourceUrl,
                settings,
                accept="application/json",
                label="JSON catalog",
                http_client=shared_client,
            )
            raw = json.loads(body)

            items_list: list[Any]
            if isinstance(raw, list):
                items_list = raw
            elif isinstance(raw, dict):
                items_list = (
                    raw.get("items")
                    or raw.get("Items")
                    or raw.get("entries")
                    or raw.get("data")
                    or raw.get("channels")
                    or raw.get("streams")
                    or raw.get("content")
                    or []
                )
            else:
                items_list = []

            parsed = parse_cdnbean_or_generic_items(
                items_list,
                default_media_type=source.mediaTypeOverride,
                audio_extensions=settings.defaults.audioExtensions,
                source_url=validated,
            )

            # Auto-paginate Karaoke Mugen (/api/karas/search) in <=1,000-item chunks using bounded
            # concurrency so the full 24k+ catalog loads quickly while staying well under 16 MB/page.
            parsed_url = urlsplit(validated)
            is_karamoe_search = (
                (parsed_url.hostname or "").lower().rstrip(".").endswith("kara.moe")
                and "/api/karas/search" in parsed_url.path.lower()
                and isinstance(raw, dict)
                and isinstance(raw.get("content"), list)
            )
            if is_karamoe_search and len(parsed) < target_cap and len(raw["content"]) > 0:
                infos = raw.get("infos") if isinstance(raw.get("infos"), dict) else {}
                try:
                    api_total = int(infos.get("count") or 0)
                except (TypeError, ValueError):
                    api_total = 0
                try:
                    initial_from = max(0, int(infos.get("from") or 0))
                except (TypeError, ValueError):
                    initial_from = 0

                existing_params = dict(parse_qsl(parsed_url.query, keep_blank_values=True))
                seen_urls = {entry.url for entry in parsed}
                first_step = len(raw["content"])
                cursor_from = initial_from + first_step

                if api_total > 0:
                    end_limit = min(api_total, initial_from + target_cap)
                    offsets: list[int] = []
                    pos = cursor_from
                    while pos < end_limit and len(offsets) < 60:
                        offsets.append(pos)
                        pos += 1000

                    if offsets:
                        sem = asyncio.Semaphore(4)

                        async def _fetch_chunk(off: int) -> list[ServerListEntrySource]:
                            chunk_size = min(1000, max(1, end_limit - off))
                            page_params = dict(existing_params)
                            page_params["from"] = str(off)
                            page_params["size"] = str(chunk_size)
                            next_url = urlunsplit(
                                (
                                    parsed_url.scheme,
                                    parsed_url.netloc,
                                    parsed_url.path,
                                    urlencode(page_params),
                                    parsed_url.fragment,
                                )
                            )
                            async with sem:
                                _, next_body = await self._fetch_remote_catalog_text(
                                    next_url,
                                    settings,
                                    accept="application/json",
                                    label="JSON catalog",
                                    http_client=shared_client,
                                )
                            next_raw = json.loads(next_body)
                            next_rows = next_raw.get("content") if isinstance(next_raw, dict) else None
                            if not isinstance(next_rows, list) or not next_rows:
                                return []
                            return parse_cdnbean_or_generic_items(
                                next_rows,
                                default_media_type=source.mediaTypeOverride,
                                audio_extensions=settings.defaults.audioExtensions,
                                source_url=next_url,
                            )

                        batches = await asyncio.gather(*(_fetch_chunk(off) for off in offsets))
                        for batch_entries in batches:
                            for entry in batch_entries:
                                if entry.url not in seen_urls:
                                    seen_urls.add(entry.url)
                                    parsed.append(entry)
                else:
                    for _page_hop in range(60):
                        if len(parsed) >= target_cap:
                            break
                        chunk_size = min(1000, max(1, target_cap - len(parsed)))
                        page_params = dict(existing_params)
                        page_params["from"] = str(cursor_from)
                        page_params["size"] = str(chunk_size)
                        next_url = urlunsplit(
                            (
                                parsed_url.scheme,
                                parsed_url.netloc,
                                parsed_url.path,
                                urlencode(page_params),
                                parsed_url.fragment,
                            )
                        )
                        _, next_body = await self._fetch_remote_catalog_text(
                            next_url,
                            settings,
                            accept="application/json",
                            label="JSON catalog",
                            http_client=shared_client,
                        )
                        next_raw = json.loads(next_body)
                        next_rows = next_raw.get("content") if isinstance(next_raw, dict) else None
                        if not isinstance(next_rows, list) or not next_rows:
                            break
                        next_parsed = parse_cdnbean_or_generic_items(
                            next_rows,
                            default_media_type=source.mediaTypeOverride,
                            audio_extensions=settings.defaults.audioExtensions,
                            source_url=next_url,
                        )
                        for entry in next_parsed:
                            if entry.url not in seen_urls:
                                seen_urls.add(entry.url)
                                parsed.append(entry)
                        cursor_from += len(next_rows)
                        if len(next_rows) < chunk_size:
                            break

            return parsed[:target_cap]
        finally:
            if own_client:
                await shared_client.aclose()

    async def _fetch_m3u_catalog(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        assert source.sourceUrl is not None
        _validated, body = await self._fetch_remote_catalog_text(
            source.sourceUrl,
            settings,
            accept=(
                "application/vnd.apple.mpegurl, audio/x-mpegurl, audio/x-scpls, "
                "application/xspf+xml, video/x-ms-asf, text/plain, */*"
            ),
            label="Playlist catalog",
        )
        return parse_playlist_catalog(
            body,
            url_or_ct=_validated,
            default_media_type=source.mediaTypeOverride,
            audio_extensions=settings.defaults.audioExtensions,
            max_items=min(source.maxItems, MAX_WEB_CATALOG_PER_LIST),
            allow_live_schemes=True,
            base_url=_validated,
            resolve_dns=self.resolver._resolve_dns,
            dns_resolver=self.resolver._dns_resolver,
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
        )

    def _validate_derived_url(
        self,
        raw_url: str,
        settings: ServerSettings,
        *,
        allow_live_schemes: bool = False,
    ) -> str | None:
        cand = (raw_url or "").strip()
        if not cand:
            return None
        use_dns = bool(self.resolver._resolve_dns and self.resolver._dns_resolver is not None)
        try:
            return validate_external_url(
                cand,
                allowed_domains=settings.allowedDomains or None,
                blocked_domains=settings.blockedDomains or None,
                dns_resolver=self.resolver._dns_resolver,
                resolve_dns=use_dns,
                allow_live_schemes=allow_live_schemes,
            )
        except UnsafeUrlError:
            return None

    async def _fetch_rss_feed(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        assert source.sourceUrl is not None
        validated, body = await self._fetch_remote_catalog_text(
            source.sourceUrl,
            settings,
            accept="application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
            label="RSS/Atom feed",
        )
        return parse_rss_feed_entries(
            body,
            base_url=validated,
            default_media_type=source.mediaTypeOverride,
            audio_extensions=settings.defaults.audioExtensions,
            max_items=min(source.maxItems, MAX_WEB_CATALOG_PER_LIST),
            resolve_dns=self.resolver._resolve_dns,
            dns_resolver=self.resolver._dns_resolver,
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
        )

    @staticmethod
    def _archive_file_rank(fname: str, fmt: str, audio_exts: tuple[str, ...]) -> tuple[int, str] | None:
        low = fname.lower()
        fmt_low = (fmt or "").strip().lower()
        if any(low.endswith(skip) for skip in (".thumb.jpg", "_meta.xml", "_files.xml", ".torrent", ".sqlite", ".afpk")):
            return None
        if low.endswith(".mp4"):
            if fmt_low == "h.264":
                return (0, low)
            if "h.264" in fmt_low:
                return (1, low)
            if "mpeg4" in fmt_low:
                return (2, low)
            return (3, low)
        if low.endswith((".m4v", ".webm", ".mkv", ".mov")):
            return (4, low)
        if low.endswith(audio_exts) or low.endswith(".mp3"):
            if low.endswith(".mp3"):
                return (5, low)
            return (6, low)
        if low.endswith(_ARCHIVE_PLAYABLE_VIDEO_EXTS):
            return (7, low)
        return None

    @staticmethod
    def _archive_normalized_stem(fname: str) -> str:
        base = fname.rsplit("/", 1)[-1]
        stem = base.rsplit(".", 1)[0] if "." in base else base
        for suffix in (".ia", "_512kb", "_archive"):
            if stem.lower().endswith(suffix):
                stem = stem[: -len(suffix)]
        return stem.lower()

    @staticmethod
    def _pick_archive_subtitle(
        norm_stem: str,
        sub_files: list[str],
        single_media_item: bool,
    ) -> str:
        if not sub_files:
            return ""
        ext_prio = {ext: idx for idx, ext in enumerate(DEFAULT_SUBTITLE_EXTENSIONS)}
        matches: list[tuple[int, int, str]] = []
        for sf in sub_files:
            base = sf.rsplit("/", 1)[-1]
            low = base.lower()
            ext = next((e for e in DEFAULT_SUBTITLE_EXTENSIONS if low.endswith(e)), "")
            if not ext:
                continue
            s_stem = base[: -len(ext)].lower()
            s_base = _SUBTITLE_LANG_SUFFIX_RE.sub("", s_stem)
            if s_stem == norm_stem:
                matches.append((0, ext_prio[ext], sf))
            elif s_base == norm_stem:
                matches.append((1, ext_prio[ext], sf))
            elif single_media_item:
                matches.append((2, ext_prio[ext], sf))
        if not matches:
            return ""
        matches.sort(key=lambda t: (t[0], t[1], t[2]))
        return matches[0][2]

    def _extract_archive_org_item_entries(
        self,
        item_id: str,
        meta_json: dict[str, Any],
        source: ServerListSourceConfig,
        settings: ServerSettings,
        *,
        title_hint: str = "",
        creator_hint: str = "",
    ) -> list[ServerListEntrySource]:
        raw_files = meta_json.get("files")
        if not isinstance(raw_files, list) or not raw_files:
            return []

        metadata = meta_json.get("metadata") if isinstance(meta_json.get("metadata"), dict) else {}
        item_title = str(metadata.get("title") or title_hint or item_id).strip()
        creator = str(metadata.get("creator") or creator_hint or "").strip()
        if isinstance(metadata.get("creator"), list):
            creator = ", ".join(str(c).strip() for c in metadata["creator"][:2] if str(c).strip())
        audio_exts = tuple(ext.lower() for ext in (settings.defaults.audioExtensions or DEFAULT_AUDIO_EXTENSIONS))

        sub_files: list[str] = []
        grouped_media: dict[str, tuple[tuple[int, str], dict[str, Any]]] = {}

        for fobj in raw_files:
            if not isinstance(fobj, dict):
                continue
            fname = str(fobj.get("name") or "").strip().lstrip("/")
            if not fname:
                continue
            low = fname.lower()
            if low.endswith(DEFAULT_SUBTITLE_EXTENSIONS):
                sub_files.append(fname)
                continue
            rank = self._archive_file_rank(fname, str(fobj.get("format") or ""), audio_exts)
            if rank is None:
                continue
            stem = self._archive_normalized_stem(fname)
            existing = grouped_media.get(stem)
            if existing is None or rank < existing[0]:
                grouped_media[stem] = (rank, fobj)

        if not grouped_media:
            return []

        safe_id = quote(item_id, safe="")
        thumb_url = self._validate_derived_url(
            f"https://archive.org/services/img/{safe_id}",
            settings,
        ) or ""
        single_item = len(grouped_media) == 1
        out: list[ServerListEntrySource] = []

        for stem, (_rank, fobj) in grouped_media.items():
            fname = str(fobj.get("name") or "").strip().lstrip("/")
            media_url = self._validate_derived_url(
                f"https://archive.org/download/{safe_id}/{quote(fname, safe='/')}",
                settings,
            )
            if not media_url:
                continue

            sub_fname = self._pick_archive_subtitle(stem, sub_files, single_item)
            sub_url = ""
            if sub_fname:
                sub_url = self._validate_derived_url(
                    f"https://archive.org/download/{safe_id}/{quote(sub_fname, safe='/')}",
                    settings,
                ) or ""

            file_title = str(fobj.get("title") or "").strip()
            if file_title and not single_item:
                entry_title = f"{item_title} - {file_title}" if item_title and file_title.lower() not in item_title.lower() else file_title
            elif not single_item:
                entry_title = f"{item_title} - {fname.rsplit('/', 1)[-1]}"
            else:
                entry_title = item_title

            dur_seconds = _parse_media_duration(fobj.get("length") or metadata.get("runtime"))
            media_type = (
                source.mediaTypeOverride
                or detect_media_type_from_url(media_url, settings.defaults.audioExtensions)
                or "video"
            )
            sub_parts = [p for p in (creator[:80], _format_duration_minutes(dur_seconds)) if p]
            out.append(
                ServerListEntrySource(
                    url=media_url,
                    title=entry_title[:160],
                    subtitle=" · ".join(sub_parts)[:160],
                    duration=dur_seconds,
                    mediaType=media_type,
                    preferredBackend=source.preferredBackend,
                    thumbnailUrl=thumb_url[:2048],
                    hasSubtitles=bool(sub_url),
                    subtitleUrl=sub_url[:2048],
                )
            )
        return out

    async def _fetch_archive_org(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        assert source.sourceUrl is not None
        raw_src = source.sourceUrl.strip()
        limit_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)

        collection_slug = ""
        item_id = ""
        explicit_search_url = ""

        if raw_src.lower().startswith("collection:"):
            collection_slug = raw_src.split(":", 1)[1].strip().strip("/")
            if not collection_slug:
                raise ValueError("Empty archive.org collection slug.")
            query_str = f"collection:({collection_slug}) AND mediatype:(movies OR audio)"
            explicit_search_url = (
                "https://archive.org/advancedsearch.php?"
                + urlencode(
                    [
                        ("q", query_str),
                        ("fl[]", "identifier"),
                        ("fl[]", "title"),
                        ("fl[]", "mediatype"),
                        ("fl[]", "runtime"),
                        ("fl[]", "creator"),
                        ("fl[]", "year"),
                        ("rows", str(limit_cap)),
                        ("page", "1"),
                        ("output", "json"),
                    ]
                )
            )
        else:
            validated = await validate_external_url_async(
                raw_src,
                allowed_domains=settings.allowedDomains or None,
                blocked_domains=settings.blockedDomains or None,
                dns_resolver=self.resolver._dns_resolver,
                resolve_dns=self.resolver._resolve_dns,
            )
            parts = urlsplit(validated)
            host = (parts.hostname or "").lower().rstrip(".")
            if host != "archive.org" and not host.endswith(".archive.org"):
                raise UnsafeUrlError("archive_org sourceUrl must use an archive.org domain.")
            path = (parts.path or "").strip("/")
            if path.startswith("metadata/"):
                item_id = path.split("/", 1)[1].split("/", 1)[0].strip()
            elif path.startswith("details/"):
                slug = path.split("/", 1)[1].split("/", 1)[0].strip()
                item_id = slug
                collection_slug = slug
            elif path == "advancedsearch.php":
                explicit_search_url = validated
            else:
                raise ValueError("Unsupported archive.org URL; expected /details/<id>, /metadata/<id>, or collection:<slug>.")

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(follow_redirects=False, verify=False, timeout=httpx.Timeout(20.0, read=45.0))
        try:
            # Single item or ambiguous /details/<slug> -> probe /metadata/<id> first
            if item_id and not explicit_search_url:
                meta_url = await validate_external_url_async(
                    f"https://archive.org/metadata/{quote(item_id, safe='')}",
                    allowed_domains=settings.allowedDomains or None,
                    blocked_domains=settings.blockedDomains or None,
                    dns_resolver=self.resolver._dns_resolver,
                    resolve_dns=self.resolver._resolve_dns,
                )
                try:
                    _, meta_body = await self._fetch_remote_catalog_text(
                        meta_url,
                        settings,
                        accept="application/json",
                        label="Archive.org metadata",
                        http_client=client,
                    )
                    meta_json = json.loads(meta_body)
                except Exception:
                    meta_json = None

                if isinstance(meta_json, dict):
                    meta_info = meta_json.get("metadata") if isinstance(meta_json.get("metadata"), dict) else {}
                    mtype = str(meta_info.get("mediatype") or "").strip().lower()
                    if mtype != "collection":
                        item_entries = self._extract_archive_org_item_entries(
                            item_id,
                            meta_json,
                            source,
                            settings,
                        )
                        if item_entries:
                            return item_entries[:limit_cap]
                    if not collection_slug:
                        raise RuntimeError(f"Archive.org item '{item_id}' contained no playable media files.")
                elif not collection_slug:
                    raise RuntimeError(f"Failed to fetch Archive.org metadata for '{item_id}'.")

            if not explicit_search_url:
                query_str = f"collection:({collection_slug}) AND mediatype:(movies OR audio)"
                explicit_search_url = (
                    "https://archive.org/advancedsearch.php?"
                    + urlencode(
                        [
                            ("q", query_str),
                            ("fl[]", "identifier"),
                            ("fl[]", "title"),
                            ("fl[]", "mediatype"),
                            ("fl[]", "runtime"),
                            ("fl[]", "creator"),
                            ("fl[]", "year"),
                            ("rows", str(limit_cap)),
                            ("page", "1"),
                            ("output", "json"),
                        ]
                    )
                )

            _, search_body = await self._fetch_remote_catalog_text(
                explicit_search_url,
                settings,
                accept="application/json",
                label="Archive.org search",
                http_client=client,
            )
            search_json = json.loads(search_body)
            resp_obj = search_json.get("response") if isinstance(search_json, dict) else None
            docs = resp_obj.get("docs") if isinstance(resp_obj, dict) else None
            if not isinstance(docs, list):
                return []

            sem = asyncio.Semaphore(4)

            async def _resolve_doc(doc: Any) -> list[ServerListEntrySource]:
                if not isinstance(doc, dict):
                    return []
                ident = str(doc.get("identifier") or "").strip()
                if not ident:
                    return []
                doc_title = str(doc.get("title") or ident).strip()
                doc_creator = str(doc.get("creator") or "").strip()
                doc_mtype = str(doc.get("mediatype") or "").strip().lower()
                doc_dur = _parse_media_duration(doc.get("runtime"))
                safe_ident = quote(ident, safe="")
                thumb_url = self._validate_derived_url(
                    f"https://archive.org/services/img/{safe_ident}",
                    settings,
                ) or ""

                async with sem:
                    try:
                        _, item_body = await self._fetch_remote_catalog_text(
                            f"https://archive.org/metadata/{safe_ident}",
                            settings,
                            accept="application/json",
                            label="Archive.org item metadata",
                            http_client=client,
                        )
                        item_json = json.loads(item_body)
                        if isinstance(item_json, dict):
                            extracted = self._extract_archive_org_item_entries(
                                ident,
                                item_json,
                                source,
                                settings,
                                title_hint=doc_title,
                                creator_hint=doc_creator,
                            )
                            if extracted:
                                return extracted
                    except Exception:
                        pass

                fallback_url = self._validate_derived_url(
                    f"https://archive.org/details/{safe_ident}",
                    settings,
                )
                if not fallback_url:
                    return []
                m_type: MediaType = source.mediaTypeOverride or ("audio" if doc_mtype == "audio" else "video")
                sub_parts = [p for p in (doc_creator[:80], _format_duration_minutes(doc_dur)) if p]
                return [
                    ServerListEntrySource(
                        url=fallback_url,
                        title=doc_title[:160],
                        subtitle=" · ".join(sub_parts)[:160],
                        duration=doc_dur,
                        mediaType=m_type,
                        preferredBackend=source.preferredBackend,
                        thumbnailUrl=thumb_url[:2048],
                        hasSubtitles=False,
                    )
                ]

            batches = await asyncio.gather(*(_resolve_doc(d) for d in docs[:limit_cap]))
            out: list[ServerListEntrySource] = []
            seen_urls: set[str] = set()
            for batch in batches:
                for entry in batch:
                    if entry.url not in seen_urls:
                        seen_urls.add(entry.url)
                        out.append(entry)
                        if len(out) >= limit_cap:
                            return out
            return out
        finally:
            if own_client:
                await client.aclose()

    @staticmethod
    def _normalize_http_dir_base(url: str) -> str:
        parts = urlsplit(url)
        path = parts.path or "/"
        if not path.endswith("/"):
            last_seg = path.rsplit("/", 1)[-1]
            if "." not in last_seg:
                path = f"{path}/"
        return urlunsplit((parts.scheme, parts.netloc, path, "", ""))

    @staticmethod
    def _is_child_index_path(root_path: str, current_dir_path: str, candidate_path: str) -> bool:
        if not candidate_path or candidate_path == current_dir_path:
            return False
        if not candidate_path.startswith(root_path):
            return False
        # Ignore ancestor/parent directory links
        if len(candidate_path) <= len(current_dir_path) and current_dir_path.startswith(candidate_path):
            return False
        return True

    @staticmethod
    def _parse_webdav_propfind_xml(
        xml_text: str,
        *,
        dir_base: str,
        root_origin: str,
        root_path: str,
        current_dir_path: str,
    ) -> tuple[list[str], list[str]]:
        root = safe_parse_xml(xml_text)
        subdirs: list[str] = []
        files: list[str] = []
        for elem in root.iter():
            if _xml_local_name(elem.tag) != "response":
                continue
            href_raw = ""
            is_collection = False
            for child in elem.iter():
                cname = _xml_local_name(child.tag)
                if cname == "href" and not href_raw and child.text:
                    href_raw = child.text.strip()
                elif cname == "collection":
                    is_collection = True
            if not href_raw:
                continue
            resolved = urljoin(dir_base, href_raw)
            rparts = urlsplit(resolved)
            if f"{rparts.scheme}://{rparts.netloc}".lower() != root_origin.lower():
                continue
            cpath = rparts.path or "/"
            if not ServerListManager._is_child_index_path(root_path, current_dir_path, cpath):
                continue
            clean_url = urlunsplit((rparts.scheme, rparts.netloc, cpath, "", ""))
            if is_collection or cpath.endswith("/"):
                if not cpath.endswith("/"):
                    clean_url = f"{clean_url}/"
                subdirs.append(clean_url)
            else:
                files.append(clean_url)
        return subdirs, files

    @staticmethod
    def _parse_html_directory_links(
        html_text: str,
        *,
        dir_base: str,
        root_origin: str,
        root_path: str,
        current_dir_path: str,
    ) -> tuple[list[str], list[str]]:
        parser = _HtmlDirectoryLinkParser()
        parser.feed(html_text)
        subdirs: list[str] = []
        files: list[str] = []
        for raw_href, _label in parser.links:
            href = (raw_href or "").strip()
            if not href or href.startswith(("#", "?", "javascript:", "mailto:")):
                continue
            if href in (".", "./", "..", "../") or href.startswith("../"):
                continue
            resolved = urljoin(dir_base, href)
            rparts = urlsplit(resolved)
            if rparts.scheme.lower() not in ("http", "https"):
                continue
            if f"{rparts.scheme}://{rparts.netloc}".lower() != root_origin.lower():
                continue
            if rparts.query:
                continue
            cpath = rparts.path or "/"
            if not ServerListManager._is_child_index_path(root_path, current_dir_path, cpath):
                continue
            clean_url = urlunsplit((rparts.scheme, rparts.netloc, cpath, "", ""))
            if cpath.endswith("/"):
                subdirs.append(clean_url)
            else:
                files.append(clean_url)
        return subdirs, files

    async def _fetch_http_index(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        assert source.sourceUrl is not None
        root_url = await validate_external_url_async(
            source.sourceUrl.strip(),
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
        )
        root_base = self._normalize_http_dir_base(root_url)
        root_parts = urlsplit(root_base)
        root_origin = f"{root_parts.scheme}://{root_parts.netloc}"
        root_path = root_parts.path or "/"

        limit_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)
        audio_exts = tuple(ext.lower() for ext in (settings.defaults.audioExtensions or DEFAULT_AUDIO_EXTENSIONS))
        video_exts = tuple(ext.lower() for ext in EXTENDED_VIDEO_EXTENSIONS)
        sub_prio = {ext: idx for idx, ext in enumerate(DEFAULT_SUBTITLE_EXTENSIONS)}

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(follow_redirects=False, verify=False, timeout=httpx.Timeout(20.0, read=45.0))
        results: list[ServerListEntrySource] = []
        seen_media_urls: set[str] = set()
        visited_dirs: set[str] = set()
        queue: list[tuple[str, int]] = [(root_url, 0)]
        dirs_fetched = 0

        try:
            while queue and len(results) < limit_cap and dirs_fetched < _HTTP_INDEX_MAX_DIRS:
                dir_url, depth = queue.pop(0)
                dir_base = self._normalize_http_dir_base(dir_url)
                if dir_base in visited_dirs:
                    continue
                visited_dirs.add(dir_base)
                dirs_fetched += 1

                req_url = dir_url
                resp: httpx.Response | None = None
                for _redir in range(4):
                    cur_resp = await client.get(
                        req_url,
                        headers={**_CATALOG_FETCH_HEADERS, "Accept": "text/html, application/xml, text/xml, */*"},
                    )
                    if cur_resp.status_code in (301, 302, 303, 307, 308):
                        loc = (cur_resp.headers.get("location") or "").strip()
                        if not loc:
                            break
                        next_u = urljoin(req_url, loc)
                        req_url = await validate_external_url_async(
                            next_u,
                            allowed_domains=settings.allowedDomains or None,
                            blocked_domains=settings.blockedDomains or None,
                            dns_resolver=self.resolver._dns_resolver,
                            resolve_dns=self.resolver._resolve_dns,
                        )
                        continue
                    resp = cur_resp
                    break

                if resp is None:
                    raise RuntimeError("HTTP index redirect chain missing target.")

                if resp.status_code in (403, 405, 501):
                    propfind_body = (
                        '<?xml version="1.0" encoding="utf-8"?>'
                        '<d:propfind xmlns:d="DAV:"><d:prop><d:resourcetype/>'
                        "<d:getcontenttype/><d:getcontentlength/></d:prop></d:propfind>"
                    )
                    resp = await client.request(
                        "PROPFIND",
                        req_url,
                        headers={
                            **_CATALOG_FETCH_HEADERS,
                            "Depth": "1",
                            "Content-Type": "application/xml; charset=utf-8",
                        },
                        content=propfind_body,
                    )

                if resp.status_code not in (200, 207):
                    if depth == 0:
                        raise RuntimeError(f"HTTP index returned HTTP {resp.status_code}")
                    continue

                raw_bytes = resp.content
                if len(raw_bytes) > MAX_REMOTE_CATALOG_BYTES:
                    if depth == 0:
                        raise RuntimeError("HTTP index exceeds 16 MB safety limit.")
                    continue
                body_text = raw_bytes.decode("utf-8-sig", errors="replace")
                effective_base = self._normalize_http_dir_base(req_url)
                current_dir_path = urlsplit(effective_base).path or "/"
                ct = (resp.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
                head_low = body_text.lstrip()[:512].lower()
                is_xml = "xml" in ct or "<d:multistatus" in head_low or "<multistatus" in head_low

                if is_xml:
                    subdirs, files = self._parse_webdav_propfind_xml(
                        body_text,
                        dir_base=effective_base,
                        root_origin=root_origin,
                        root_path=root_path,
                        current_dir_path=current_dir_path,
                    )
                else:
                    subdirs, files = self._parse_html_directory_links(
                        body_text,
                        dir_base=effective_base,
                        root_origin=root_origin,
                        root_path=root_path,
                        current_dir_path=current_dir_path,
                    )

                if depth < _HTTP_INDEX_MAX_DEPTH:
                    for sd in subdirs:
                        if sd not in visited_dirs:
                            queue.append((sd, depth + 1))

                # Index subtitles in this directory by exact stem and language-stripped stem
                sub_by_stem: dict[str, tuple[int, str]] = {}
                media_files: list[str] = []
                for f_url in files:
                    fpath_low = urlsplit(f_url).path.lower()
                    fname = fpath_low.rsplit("/", 1)[-1]
                    matched_sub_ext = next((e for e in DEFAULT_SUBTITLE_EXTENSIONS if fname.endswith(e)), "")
                    if matched_sub_ext:
                        stem = unquote(fname)[: -len(matched_sub_ext)].lower()
                        prio = sub_prio[matched_sub_ext]
                        for cand_stem in (stem, _SUBTITLE_LANG_SUFFIX_RE.sub("", stem)):
                            if not cand_stem:
                                continue
                            prev = sub_by_stem.get(cand_stem)
                            if prev is None or prio < prev[0]:
                                sub_by_stem[cand_stem] = (prio, f_url)
                    elif fpath_low.endswith(video_exts) or fpath_low.endswith(audio_exts):
                        media_files.append(f_url)

                for m_url in media_files:
                    valid_media = self._validate_derived_url(m_url, settings)
                    if not valid_media or valid_media in seen_media_urls:
                        continue
                    seen_media_urls.add(valid_media)

                    raw_name = unquote(urlsplit(valid_media).path.rsplit("/", 1)[-1])
                    stem_display = raw_name.rsplit(".", 1)[0] if "." in raw_name else raw_name
                    stem_key = stem_display.lower()

                    sub_url = ""
                    sub_match = sub_by_stem.get(stem_key)
                    if sub_match is not None:
                        sub_url = self._validate_derived_url(sub_match[1], settings) or ""

                    media_type: MediaType = (
                        source.mediaTypeOverride
                        or detect_media_type_from_url(valid_media, settings.defaults.audioExtensions)
                        or "video"
                    )
                    clean_title = stem_display.replace("_", " ").strip() or raw_name
                    s_name, s_season, s_ep = extract_series_episode_info(clean_title)
                    rel_dir = current_dir_path[len(root_path) :].strip("/")
                    subtitle_txt = unquote(rel_dir)[:160] if rel_dir else ""

                    results.append(
                        ServerListEntrySource(
                            url=valid_media,
                            title=clean_title[:160],
                            subtitle=subtitle_txt,
                            duration=0.0,
                            mediaType=media_type,
                            preferredBackend=source.preferredBackend,
                            thumbnailUrl="",
                            hasSubtitles=bool(sub_url),
                            subtitleUrl=sub_url[:2048],
                            seriesName=s_name,
                            seasonNumber=s_season,
                            episodeNumber=s_ep,
                        )
                    )
                    if len(results) >= limit_cap:
                        break
        finally:
            if own_client:
                await client.aclose()

        return results[:limit_cap]

    async def _fetch_peertube(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        assert source.sourceUrl is not None
        validated = await validate_external_url_async(
            source.sourceUrl.strip(),
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
        )
        parts = urlsplit(validated)
        origin = f"{parts.scheme}://{parts.netloc}"
        path = (parts.path or "").rstrip("/")

        if "/api/v1/" in path.lower():
            endpoint = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
            existing_params = dict(parse_qsl(parts.query, keep_blank_values=True))
        else:
            existing_params = {}
            chan_match = re.match(r"^/(?:c|video-channels)/([^/]+)", path, re.IGNORECASE)
            pl_match = re.match(r"^/(?:w/p|video-playlists)/([^/]+)", path, re.IGNORECASE)
            if chan_match:
                handle = quote(chan_match.group(1), safe="")
                endpoint = f"{origin}/api/v1/video-channels/{handle}/videos"
            elif pl_match:
                pl_id = quote(pl_match.group(1), safe="")
                endpoint = f"{origin}/api/v1/video-playlists/{pl_id}/videos"
            else:
                endpoint = f"{origin}/api/v1/videos"

        limit_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)
        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(follow_redirects=False, verify=False, timeout=httpx.Timeout(20.0, read=45.0))
        results: list[ServerListEntrySource] = []
        seen_urls: set[str] = set()
        start = 0
        page_size = min(100, limit_cap)

        try:
            for _page in range(500):
                if len(results) >= limit_cap:
                    break
                params = dict(existing_params)
                params["start"] = str(start)
                params["count"] = str(min(page_size, limit_cap - len(results)))
                req_url = f"{endpoint}?{urlencode(params)}"
                _, body = await self._fetch_remote_catalog_text(
                    req_url,
                    settings,
                    accept="application/json",
                    label="PeerTube API",
                    http_client=client,
                )
                payload = json.loads(body)
                if not isinstance(payload, dict):
                    break
                raw_items = payload.get("data")
                if not isinstance(raw_items, list) or not raw_items:
                    break

                for raw_item in raw_items:
                    if not isinstance(raw_item, dict):
                        continue
                    video_obj = raw_item.get("video") if isinstance(raw_item.get("video"), dict) else raw_item
                    if not isinstance(video_obj, dict):
                        continue

                    cand_url = ""
                    files = video_obj.get("files")
                    if isinstance(files, list) and files:
                        best_res = -1
                        for fobj in files:
                            if not isinstance(fobj, dict):
                                continue
                            f_url = str(fobj.get("fileUrl") or fobj.get("fileDownloadUrl") or "").strip()
                            if not f_url:
                                continue
                            res_obj = fobj.get("resolution")
                            res_id = int(res_obj.get("id") or 0) if isinstance(res_obj, dict) and str(res_obj.get("id") or "").isdigit() else 0
                            if res_id <= 1080 and res_id >= best_res:
                                best_res = res_id
                                cand_url = f_url
                            elif not cand_url:
                                cand_url = f_url
                    if not cand_url and isinstance(video_obj.get("streamingPlaylists"), list):
                        for sp in video_obj["streamingPlaylists"]:
                            if isinstance(sp, dict) and sp.get("playlistUrl"):
                                cand_url = str(sp["playlistUrl"]).strip()
                                break
                    if not cand_url:
                        cand_url = str(video_obj.get("url") or "").strip()
                    if not cand_url:
                        short_uuid = str(video_obj.get("shortUUID") or "").strip()
                        uuid_val = str(video_obj.get("uuid") or "").strip()
                        if short_uuid:
                            cand_url = f"{origin}/w/{quote(short_uuid, safe='')}"
                        elif uuid_val:
                            cand_url = f"{origin}/videos/watch/{quote(uuid_val, safe='')}"
                    if cand_url and "://" not in cand_url:
                        cand_url = urljoin(origin, cand_url)

                    valid_url = self._validate_derived_url(cand_url, settings)
                    if not valid_url or valid_url in seen_urls:
                        continue
                    seen_urls.add(valid_url)

                    title = str(video_obj.get("name") or video_obj.get("title") or valid_url).strip()
                    dur_seconds = _parse_media_duration(video_obj.get("duration"))
                    is_live = bool(video_obj.get("isLive"))
                    media_type: MediaType = source.mediaTypeOverride or ("live" if is_live else "video")

                    chan_obj = video_obj.get("channel") if isinstance(video_obj.get("channel"), dict) else {}
                    acct_obj = video_obj.get("account") if isinstance(video_obj.get("account"), dict) else {}
                    cat_obj = video_obj.get("category") if isinstance(video_obj.get("category"), dict) else {}
                    chan_name = str(
                        chan_obj.get("displayName")
                        or chan_obj.get("name")
                        or acct_obj.get("displayName")
                        or acct_obj.get("name")
                        or ""
                    ).strip()
                    cat_label = str(cat_obj.get("label") or "").strip()
                    if cat_label.lower() == "unknown":
                        cat_label = ""
                    sub_parts = [p for p in (chan_name[:70], cat_label[:50], _format_duration_minutes(dur_seconds)) if p]

                    raw_thumb = str(
                        video_obj.get("thumbnailUrl")
                        or video_obj.get("thumbnailPath")
                        or video_obj.get("previewPath")
                        or ""
                    ).strip()
                    resolved_thumb = _resolve_catalog_thumb_url(raw_thumb, origin)
                    thumb_url = self._validate_derived_url(resolved_thumb, settings) if resolved_thumb else ""

                    results.append(
                        ServerListEntrySource(
                            url=valid_url,
                            title=title[:160],
                            subtitle=" · ".join(sub_parts)[:160],
                            duration=dur_seconds,
                            mediaType=media_type,
                            preferredBackend=source.preferredBackend,
                            thumbnailUrl=(thumb_url or "")[:2048],
                            hasSubtitles=False,
                        )
                    )
                    if len(results) >= limit_cap:
                        break

                start += len(raw_items)
                total = payload.get("total")
                if isinstance(total, int) and start >= total:
                    break
                if len(raw_items) < int(params["count"]):
                    break
        finally:
            if own_client:
                await client.aclose()

        return results[:limit_cap]

    async def _fetch_funkwhale(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        assert source.sourceUrl is not None
        validated = await validate_external_url_async(
            source.sourceUrl.strip(),
            allowed_domains=settings.allowedDomains or None,
            blocked_domains=settings.blockedDomains or None,
            dns_resolver=self.resolver._dns_resolver,
            resolve_dns=self.resolver._resolve_dns,
        )
        parts = urlsplit(validated)
        origin = f"{parts.scheme}://{parts.netloc}"
        path = (parts.path or "").rstrip("/")

        if "/api/v1/" in path.lower():
            next_url: str | None = validated
        else:
            chan_match = re.match(r"^/(?:library/)?channels/([^/]+)", path, re.IGNORECASE)
            limit_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)
            page_sz = min(100, limit_cap)
            if chan_match:
                chan_id = quote(chan_match.group(1), safe="")
                next_url = f"{origin}/api/v1/channels/{chan_id}/tracks/?page=1&page_size={page_sz}"
            else:
                next_url = f"{origin}/api/v1/tracks/?page=1&page_size={page_sz}"

        limit_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)
        auth_headers = {"Authorization": f"Bearer {source.apiKey.strip()}"} if source.apiKey.strip() else None
        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(follow_redirects=False, verify=False, timeout=httpx.Timeout(20.0, read=45.0))
        results: list[ServerListEntrySource] = []
        seen_urls: set[str] = set()
        visited_pages: set[str] = set()

        try:
            for _page in range(500):
                if not next_url or next_url in visited_pages or len(results) >= limit_cap:
                    break
                visited_pages.add(next_url)
                _, body = await self._fetch_remote_catalog_text(
                    next_url,
                    settings,
                    accept="application/json",
                    label="Funkwhale API",
                    http_client=client,
                    extra_headers=auth_headers,
                )
                payload = json.loads(body)
                if not isinstance(payload, dict):
                    break
                raw_tracks = payload.get("results")
                if not isinstance(raw_tracks, list) or not raw_tracks:
                    break

                for track in raw_tracks:
                    if not isinstance(track, dict):
                        continue
                    uploads = track.get("uploads")
                    first_upload = uploads[0] if isinstance(uploads, list) and uploads and isinstance(uploads[0], dict) else {}
                    raw_listen = str(track.get("listen_url") or first_upload.get("listen_url") or "").strip()
                    if not raw_listen:
                        continue
                    if "://" not in raw_listen:
                        raw_listen = urljoin(origin, raw_listen)
                    valid_url = self._validate_derived_url(raw_listen, settings)
                    if not valid_url or valid_url in seen_urls:
                        continue
                    seen_urls.add(valid_url)

                    title = str(track.get("title") or track.get("name") or valid_url).strip()
                    artist_obj = track.get("artist")
                    artist_name = (
                        str(artist_obj.get("name") or "").strip()
                        if isinstance(artist_obj, dict)
                        else str(track.get("artist_name") or artist_obj or "").strip()
                    )
                    album_obj = track.get("album") if isinstance(track.get("album"), dict) else {}
                    album_title = str(album_obj.get("title") or "").strip()
                    dur_seconds = _parse_media_duration(track.get("duration") or first_upload.get("duration"))
                    sub_parts = [p for p in (artist_name[:60], album_title[:60], _format_duration_minutes(dur_seconds)) if p]

                    raw_cover = ""
                    cover_obj = album_obj.get("cover") or track.get("cover")
                    if isinstance(cover_obj, dict):
                        urls_map = cover_obj.get("urls") if isinstance(cover_obj.get("urls"), dict) else cover_obj
                        for key in ("medium_square_crop", "large_square_crop", "small_square_crop", "original"):
                            if urls_map.get(key):
                                raw_cover = str(urls_map[key]).strip()
                                break
                    elif isinstance(cover_obj, str):
                        raw_cover = cover_obj.strip()
                    resolved_cover = _resolve_catalog_thumb_url(raw_cover, origin)
                    thumb_url = self._validate_derived_url(resolved_cover, settings) if resolved_cover else ""

                    results.append(
                        ServerListEntrySource(
                            url=valid_url,
                            title=title[:160],
                            subtitle=" · ".join(sub_parts)[:160],
                            duration=dur_seconds,
                            mediaType=source.mediaTypeOverride or "audio",
                            preferredBackend=source.preferredBackend,
                            thumbnailUrl=(thumb_url or "")[:2048],
                            hasSubtitles=False,
                        )
                    )
                    if len(results) >= limit_cap:
                        break

                raw_next = payload.get("next")
                if isinstance(raw_next, str) and raw_next.strip():
                    cand_next = raw_next.strip()
                    if "://" not in cand_next:
                        cand_next = urljoin(origin, cand_next)
                    next_url = self._validate_derived_url(cand_next, settings)
                else:
                    next_url = None
        finally:
            if own_client:
                await client.aclose()

        return results[:limit_cap]

    async def _fetch_xtream(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        assert source.baseUrl is not None
        base = (
            await validate_external_url_async(
                source.baseUrl.strip().rstrip("/"),
                allowed_domains=settings.allowedDomains or None,
                blocked_domains=settings.blockedDomains or None,
                dns_resolver=self.resolver._dns_resolver,
                resolve_dns=self.resolver._resolve_dns,
            )
        ).rstrip("/")

        username = (source.username or "").strip()
        password = source.apiKey or ""
        safe_u = quote(username, safe="")
        safe_p = quote(password, safe="")
        category_id = (source.sectionId or source.parentId or "").strip()
        limit_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)

        raw_types = [t.strip().lower() for t in (source.itemTypes or "Live,VOD").split(",") if t.strip()]
        want_live = any(t in ("live", "livetv", "channels") for t in raw_types)
        want_vod = any(t in ("vod", "movie", "movies") for t in raw_types)
        want_series = any(t in ("series", "episode", "episodes", "shows") for t in raw_types)
        if not (want_live or want_vod or want_series):
            want_live = True
            want_vod = True

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(follow_redirects=False, verify=False, timeout=httpx.Timeout(20.0, read=45.0))
        results: list[ServerListEntrySource] = []
        seen_urls: set[str] = set()

        async def _xtream_get(action: str, extra: dict[str, str] | None = None) -> Any:
            params: dict[str, str] = {
                "username": username,
                "password": password,
                "action": action,
            }
            if category_id and action in ("get_live_streams", "get_vod_streams", "get_series"):
                params["category_id"] = category_id
            if extra:
                params.update(extra)
            req_url = f"{base}/player_api.php?{urlencode(params)}"
            try:
                resp = await client.get(
                    req_url,
                    headers={**_CATALOG_FETCH_HEADERS, "Accept": "application/json"},
                )
            except Exception as exc:
                raise RuntimeError(f"Xtream {action} request failed: {self._strip_api_key(str(exc))}") from None
            if resp.status_code != 200:
                raise RuntimeError(f"Xtream {action} returned HTTP {resp.status_code}")
            return resp.json()

        try:
            if want_live and len(results) < limit_cap:
                live_rows = await _xtream_get("get_live_streams")
                if isinstance(live_rows, list):
                    for item in live_rows:
                        if not isinstance(item, dict):
                            continue
                        if category_id and str(item.get("category_id") or "").strip() not in ("", category_id):
                            continue
                        stream_id = item.get("stream_id")
                        if stream_id is None or str(stream_id).strip() == "":
                            continue
                        ext = str(item.get("container_extension") or "m3u8").strip().lstrip(".").lower()
                        if ext not in ("m3u8", "ts"):
                            ext = "m3u8"
                        stream_url = f"{base}/live/{safe_u}/{safe_p}/{quote(str(stream_id), safe='')}.{ext}"
                        if stream_url in seen_urls:
                            continue
                        seen_urls.add(stream_url)
                        title = str(item.get("name") or item.get("title") or f"Live {stream_id}").strip()
                        thumb_raw = str(item.get("stream_icon") or "").strip()
                        thumb_url = self._validate_derived_url(thumb_raw, settings) if thumb_raw else ""
                        results.append(
                            ServerListEntrySource(
                                url=stream_url,
                                title=title[:160],
                                subtitle="Live TV",
                                duration=0.0,
                                mediaType=source.mediaTypeOverride or "live",
                                preferredBackend=source.preferredBackend,
                                thumbnailUrl=(thumb_url or "")[:2048],
                                hasSubtitles=False,
                            )
                        )
                        if len(results) >= limit_cap:
                            break

            if want_vod and len(results) < limit_cap:
                vod_rows = await _xtream_get("get_vod_streams")
                if isinstance(vod_rows, list):
                    for item in vod_rows:
                        if not isinstance(item, dict):
                            continue
                        if category_id and str(item.get("category_id") or "").strip() not in ("", category_id):
                            continue
                        stream_id = item.get("stream_id")
                        if stream_id is None or str(stream_id).strip() == "":
                            continue
                        ext = str(item.get("container_extension") or "mp4").strip().lstrip(".").lower() or "mp4"
                        stream_url = f"{base}/movie/{safe_u}/{safe_p}/{quote(str(stream_id), safe='')}.{quote(ext, safe='')}"
                        if stream_url in seen_urls:
                            continue
                        seen_urls.add(stream_url)
                        title = str(item.get("name") or item.get("title") or f"Movie {stream_id}").strip()
                        thumb_raw = str(item.get("stream_icon") or item.get("cover") or "").strip()
                        thumb_url = self._validate_derived_url(thumb_raw, settings) if thumb_raw else ""
                        results.append(
                            ServerListEntrySource(
                                url=stream_url,
                                title=title[:160],
                                subtitle="VOD",
                                duration=0.0,
                                mediaType=source.mediaTypeOverride or "video",
                                preferredBackend=source.preferredBackend,
                                thumbnailUrl=(thumb_url or "")[:2048],
                                hasSubtitles=False,
                            )
                        )
                        if len(results) >= limit_cap:
                            break

            if want_series and len(results) < limit_cap:
                series_rows = await _xtream_get("get_series")
                if isinstance(series_rows, list):
                    for s_item in series_rows:
                        if len(results) >= limit_cap:
                            break
                        if not isinstance(s_item, dict):
                            continue
                        if category_id and str(s_item.get("category_id") or "").strip() not in ("", category_id):
                            continue
                        series_id = s_item.get("series_id")
                        if series_id is None or str(series_id).strip() == "":
                            continue
                        series_title = str(s_item.get("name") or s_item.get("title") or f"Series {series_id}").strip()
                        series_cover = str(s_item.get("cover") or "").strip()
                        try:
                            s_info = await _xtream_get("get_series_info", {"series_id": str(series_id)})
                        except Exception:
                            continue
                        if not isinstance(s_info, dict):
                            continue
                        ep_container = s_info.get("episodes")
                        ep_pairs: list[tuple[Any, dict[str, Any]]] = []
                        if isinstance(ep_container, dict):
                            for season_key, ep_list in ep_container.items():
                                if isinstance(ep_list, list):
                                    for ep in ep_list:
                                        if isinstance(ep, dict):
                                            ep_pairs.append((season_key, ep))
                        elif isinstance(ep_container, list):
                            for ep in ep_container:
                                if isinstance(ep, dict):
                                    ep_pairs.append((ep.get("season"), ep))

                        for season_key, ep in ep_pairs:
                            ep_id = ep.get("id")
                            if ep_id is None or str(ep_id).strip() == "":
                                continue
                            ext = str(ep.get("container_extension") or "mp4").strip().lstrip(".").lower() or "mp4"
                            stream_url = (
                                f"{base}/series/{safe_u}/{safe_p}/{quote(str(ep_id), safe='')}.{quote(ext, safe='')}"
                            )
                            if stream_url in seen_urls:
                                continue
                            seen_urls.add(stream_url)

                            s_num = _coerce_nonneg_int(ep.get("season") if ep.get("season") is not None else season_key)
                            e_num = _coerce_nonneg_int(ep.get("episode_num"))
                            ep_name = str(ep.get("title") or "").strip()
                            code = ""
                            if s_num is not None and e_num is not None:
                                code = f" S{s_num:02d}E{e_num:02d}"
                            elif e_num is not None:
                                code = f" E{e_num:02d}"
                            full_title = f"{series_title}{code}"
                            if ep_name and ep_name.lower() not in full_title.lower():
                                full_title = f"{full_title} - {ep_name}"

                            parsed_s_name, parsed_s_num, parsed_e_num = extract_series_episode_info(
                                full_title,
                                series_name=series_title,
                                season_num=s_num,
                                ep_num=e_num,
                            )
                            ep_info = ep.get("info") if isinstance(ep.get("info"), dict) else {}
                            dur_seconds = _parse_media_duration(ep_info.get("duration_secs") or ep_info.get("duration"))
                            ep_thumb = str(ep_info.get("movie_image") or series_cover or "").strip()
                            thumb_url = self._validate_derived_url(ep_thumb, settings) if ep_thumb else ""
                            sub_parts = [p for p in (f"Season {parsed_s_num}" if parsed_s_num else "", _format_duration_minutes(dur_seconds)) if p]

                            results.append(
                                ServerListEntrySource(
                                    url=stream_url,
                                    title=full_title[:160],
                                    subtitle=" · ".join(sub_parts)[:160],
                                    duration=dur_seconds,
                                    mediaType=source.mediaTypeOverride or "video",
                                    preferredBackend=source.preferredBackend,
                                    thumbnailUrl=(thumb_url or "")[:2048],
                                    hasSubtitles=False,
                                    seriesName=parsed_s_name,
                                    seasonNumber=parsed_s_num,
                                    episodeNumber=parsed_e_num,
                                )
                            )
                            if len(results) >= limit_cap:
                                break
        finally:
            if own_client:
                await client.aclose()

        return results[:limit_cap]

    async def _fetch_plex_items(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        """Fetch movies, episodes (with series grouping), or music tracks from Plex Media Server."""
        assert source.baseUrl is not None
        base = (
            await validate_external_url_async(
                source.baseUrl.strip().rstrip("/"),
                allowed_domains=settings.allowedDomains or None,
                blocked_domains=settings.blockedDomains or None,
                dns_resolver=self.resolver._dns_resolver,
                resolve_dns=self.resolver._resolve_dns,
            )
        ).rstrip("/")

        headers: dict[str, str] = {"Accept": "application/json"}
        if source.apiKey:
            headers["X-Plex-Token"] = source.apiKey

        limit_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)
        section_id = (source.sectionId or source.parentId or "").strip()
        if section_id:
            endpoint = f"{base}/library/sections/{quote(section_id, safe='')}/all"
        else:
            endpoint = f"{base}/library/recentlyAdded"

        params = {
            "X-Plex-Container-Start": 0,
            "X-Plex-Container-Size": limit_cap,
        }
        req_url = f"{endpoint}?{urlencode(params)}"

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(follow_redirects=False, verify=False, timeout=httpx.Timeout(20.0, read=45.0))
        try:
            resp = await client.get(req_url, headers=headers)
            if resp.status_code != 200:
                raise RuntimeError(f"Plex returned HTTP {resp.status_code}")
            payload = resp.json()
        finally:
            if own_client:
                await client.aclose()

        container = payload.get("MediaContainer") if isinstance(payload, dict) else None
        raw_items = container.get("Metadata") if isinstance(container, dict) else None
        if not isinstance(raw_items, list):
            return []

        token_qs = f"X-Plex-Token={quote(source.apiKey, safe='')}" if source.apiKey else ""
        results: list[ServerListEntrySource] = []

        for item in raw_items:
            if not isinstance(item, dict):
                continue
            media_list = item.get("Media")
            part_key = ""
            if isinstance(media_list, list) and media_list and isinstance(media_list[0], dict):
                parts = media_list[0].get("Part")
                if isinstance(parts, list) and parts and isinstance(parts[0], dict):
                    part_key = str(parts[0].get("key") or "").strip()
            if not part_key:
                continue

            if not part_key.startswith("/"):
                part_key = "/" + part_key
            stream_url = f"{base}{part_key}"
            if token_qs:
                sep = "&" if "?" in stream_url else "?"
                stream_url = f"{stream_url}{sep}{token_qs}"

            raw_type = str(item.get("type") or "").strip().lower()
            raw_title = str(item.get("title") or "").strip()
            gp_title = str(item.get("grandparentTitle") or "").strip()
            parent_title = str(item.get("parentTitle") or "").strip()
            year = item.get("year")
            dur_ms = item.get("duration")
            dur_seconds = float(dur_ms) / 1000.0 if isinstance(dur_ms, (int, float)) and dur_ms > 0 else 0.0

            series_name = ""
            season_num = 0
            episode_num = 0
            subtitle = ""

            if raw_type == "track" or source.mediaTypeOverride == "audio":
                media_type: MediaType = "audio"
                artist = gp_title or str(item.get("originalTitle") or "").strip()
                title = raw_title or part_key
                sub_parts = [p for p in (artist[:60], parent_title[:60], _format_duration_minutes(dur_seconds)) if p]
                subtitle = " · ".join(sub_parts)
            elif raw_type == "episode":
                media_type = "video"
                s_idx = _coerce_nonneg_int(item.get("parentIndex"))
                e_idx = _coerce_nonneg_int(item.get("index"))
                if gp_title:
                    code = ""
                    if s_idx is not None and e_idx is not None:
                        code = f" S{s_idx:02d}E{e_idx:02d}"
                    elif e_idx is not None:
                        code = f" E{e_idx:02d}"
                    title = f"{gp_title}{code}"
                    if raw_title and raw_title.lower() not in title.lower():
                        title = f"{title} - {raw_title}"
                else:
                    title = raw_title or part_key
                series_name, season_num, episode_num = extract_series_episode_info(
                    title,
                    series_name=gp_title,
                    season_num=s_idx,
                    ep_num=e_idx,
                )
                sub_parts = [p for p in (parent_title[:60], _format_duration_minutes(dur_seconds)) if p]
                subtitle = " · ".join(sub_parts)
            else:
                media_type = "video"
                title = raw_title or part_key
                if isinstance(year, int) and year > 1800 and f"({year})" not in title:
                    title = f"{title} ({year})"
                genres_raw = item.get("Genre")
                genre_names: list[str] = []
                if isinstance(genres_raw, list):
                    for g in genres_raw[:3]:
                        if isinstance(g, dict) and g.get("tag"):
                            genre_names.append(str(g["tag"]).strip())
                sub_parts = [p for p in (", ".join(genre_names), _format_duration_minutes(dur_seconds)) if p]
                subtitle = " · ".join(sub_parts)

            thumb_path = str(
                item.get("thumb") or item.get("parentThumb") or item.get("grandparentThumb") or ""
            ).strip()
            thumb_url = ""
            if thumb_path:
                transcode_params: dict[str, str | int] = {
                    "width": 512,
                    "height": 512,
                    "minSize": 1,
                    "url": thumb_path,
                }
                if source.apiKey:
                    transcode_params["X-Plex-Token"] = source.apiKey
                thumb_url = f"{base}/photo/:/transcode?{urlencode(transcode_params)}"

            results.append(
                ServerListEntrySource(
                    url=stream_url,
                    title=title[:160],
                    subtitle=subtitle[:160],
                    duration=max(0.0, dur_seconds),
                    mediaType=media_type,
                    preferredBackend=source.preferredBackend,
                    thumbnailUrl=thumb_url[:2048],
                    hasSubtitles=False,
                    seriesName=series_name,
                    seasonNumber=season_num,
                    episodeNumber=episode_num,
                )
            )
            if len(results) >= limit_cap:
                break

        return results[:limit_cap]

    @staticmethod
    def _build_subsonic_auth_params(username: str, password: str) -> dict[str, str]:
        """Build OpenSubsonic salted MD5 authentication query parameters (`u/t/s/v/c/f`)."""
        salt = secrets.token_hex(8)
        token = hashlib.md5(f"{password}{salt}".encode("utf-8")).hexdigest()
        return {
            "u": username,
            "t": token,
            "s": salt,
            "v": "1.16.1",
            "c": "vrvideo",
            "f": "json",
        }

    async def _fetch_subsonic_items(
        self,
        source: ServerListSourceConfig,
        settings: ServerSettings,
    ) -> list[ServerListEntrySource]:
        """Fetch albums & tracks from Subsonic / Navidrome / OpenSubsonic servers as audio items."""
        assert source.baseUrl is not None
        base = (
            await validate_external_url_async(
                source.baseUrl.strip().rstrip("/"),
                allowed_domains=settings.allowedDomains or None,
                blocked_domains=settings.blockedDomains or None,
                dns_resolver=self.resolver._dns_resolver,
                resolve_dns=self.resolver._resolve_dns,
            )
        ).rstrip("/")

        username = (source.username or "").strip()
        password = source.apiKey or ""
        limit_cap = min(source.maxItems, MAX_WEB_CATALOG_PER_LIST)

        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(follow_redirects=False, verify=False, timeout=httpx.Timeout(20.0, read=45.0))
        results: list[ServerListEntrySource] = []
        album_offset = 0
        album_batch_size = 50
        max_album_pages = 200

        try:
            for _page in range(max_album_pages):
                if len(results) >= limit_cap:
                    break
                list_auth = self._build_subsonic_auth_params(username, password)
                list_params = {
                    "type": "alphabeticalByName",
                    "size": album_batch_size,
                    "offset": album_offset,
                    **list_auth,
                }
                list_resp = await client.get(
                    f"{base}/rest/getAlbumList2?{urlencode(list_params)}",
                    headers={"Accept": "application/json"},
                )
                if list_resp.status_code != 200:
                    raise RuntimeError(f"Subsonic getAlbumList2 returned HTTP {list_resp.status_code}")

                list_json = list_resp.json()
                sub_resp = list_json.get("subsonic-response") if isinstance(list_json, dict) else None
                if not isinstance(sub_resp, dict) or str(sub_resp.get("status") or "").lower() != "ok":
                    raise RuntimeError("Subsonic getAlbumList2 returned non-ok status")

                album_list2 = sub_resp.get("albumList2")
                albums = album_list2.get("album") if isinstance(album_list2, dict) else None
                if not isinstance(albums, list) or not albums:
                    break

                for album in albums:
                    if len(results) >= limit_cap:
                        break
                    if not isinstance(album, dict):
                        continue
                    album_id = str(album.get("id") or "").strip()
                    if not album_id:
                        continue
                    album_name = str(album.get("name") or album.get("title") or "").strip()
                    album_artist = str(album.get("artist") or "").strip()
                    album_cover = str(album.get("coverArt") or "").strip()

                    alb_auth = self._build_subsonic_auth_params(username, password)
                    alb_resp = await client.get(
                        f"{base}/rest/getAlbum?{urlencode({'id': album_id, **alb_auth})}",
                        headers={"Accept": "application/json"},
                    )
                    if alb_resp.status_code != 200:
                        continue
                    alb_json = alb_resp.json()
                    alb_sub = alb_json.get("subsonic-response") if isinstance(alb_json, dict) else None
                    alb_obj = alb_sub.get("album") if isinstance(alb_sub, dict) else None
                    songs = alb_obj.get("song") if isinstance(alb_obj, dict) else None
                    if not isinstance(songs, list):
                        continue

                    for song in songs:
                        if len(results) >= limit_cap:
                            break
                        if not isinstance(song, dict):
                            continue
                        song_id = str(song.get("id") or "").strip()
                        if not song_id:
                            continue

                        stream_auth = self._build_subsonic_auth_params(username, password)
                        stream_url = f"{base}/rest/stream?{urlencode({'id': song_id, **stream_auth})}"

                        cover_id = str(song.get("coverArt") or album_cover).strip()
                        thumb_url = ""
                        if cover_id:
                            cover_auth = self._build_subsonic_auth_params(username, password)
                            thumb_url = f"{base}/rest/getCoverArt?{urlencode({'id': cover_id, 'size': 512, **cover_auth})}"

                        song_title = str(song.get("title") or song_id).strip()
                        song_artist = str(song.get("artist") or album_artist).strip()
                        song_album = str(song.get("album") or album_name).strip()
                        dur_raw = song.get("duration")
                        dur_seconds = float(dur_raw) if isinstance(dur_raw, (int, float)) and dur_raw > 0 else 0.0
                        sub_parts = [p for p in (song_artist[:60], song_album[:60], _format_duration_minutes(dur_seconds)) if p]

                        results.append(
                            ServerListEntrySource(
                                url=stream_url,
                                title=song_title[:160],
                                subtitle=" · ".join(sub_parts)[:160],
                                duration=max(0.0, dur_seconds),
                                mediaType="audio",
                                preferredBackend=source.preferredBackend,
                                thumbnailUrl=thumb_url[:2048],
                                hasSubtitles=False,
                            )
                        )

                album_offset += len(albums)
                if len(albums) < album_batch_size:
                    break
        finally:
            if own_client:
                await client.aclose()

        return results[:limit_cap]

    @staticmethod
    def _strip_api_key(url: str) -> str:
        raw = (url or "").strip()
        if not raw:
            return ""
        try:
            parts = urlsplit(raw)
        except ValueError:
            return raw

        netloc = parts.netloc
        if "@" in netloc and (parts.username is not None or parts.password is not None):
            host_port = netloc.rsplit("@", 1)[-1]
            netloc = host_port

        path = parts.path or ""
        xtream_match = _XTREAM_STREAM_PATH_RE.match(path)
        if xtream_match:
            path = f"{xtream_match.group(1)}/***/***/{xtream_match.group(4)}"

        new_query = parts.query
        if parts.query:
            params = parse_qsl(parts.query, keep_blank_values=True)
            lower_keys = {k.lower() for k, _ in params}
            path_low = path.lower()
            is_subsonic_rest = "/rest/" in path_low and (
                "u" in lower_keys and ("t" in lower_keys or "p" in lower_keys)
            )
            has_user_pass_query = "username" in lower_keys and (
                "password" in lower_keys or "token" in lower_keys or "/player_api.php" in path_low
            )
            redact_keys = (
                _REDACTED_QUERY_KEYS
                | (_SUBSONIC_AUTH_KEYS if is_subsonic_rest else frozenset())
                | ({"username"} if has_user_pass_query else frozenset())
            )
            if any(k.lower() in redact_keys for k, _ in params):
                kept = [(k, v) for k, v in params if k.lower() not in redact_keys]
                new_query = urlencode(kept, doseq=True)

        if netloc == parts.netloc and path == parts.path and new_query == parts.query:
            return raw
        return urlunsplit((parts.scheme, netloc, path, new_query, parts.fragment))

    @staticmethod
    def _resolve_media_type(
        source: ServerListSourceConfig,
        entry: ServerListEntrySource,
        settings: ServerSettings,
    ) -> MediaType:
        if source.mediaTypeOverride is not None:
            return source.mediaTypeOverride
        if entry.mediaType is not None:
            return entry.mediaType
        detected = detect_media_type_from_url(entry.url, settings.defaults.audioExtensions)
        return detected or "video"
