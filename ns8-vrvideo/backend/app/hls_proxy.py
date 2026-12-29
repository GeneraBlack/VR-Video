from __future__ import annotations

import json
import os
import re
import secrets
import tempfile
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urljoin, urlparse

from .models import Platform
from .resolver import ResolvedStream
from .security import UnsafeUrlError

MAX_HLS_PROXY_ENTRIES = 16384
HLS_PLAYLIST_TTL_SECONDS = 1800.0
HLS_SEGMENT_TTL_SECONDS = 180.0
MAX_HLS_MANIFEST_BYTES = 2 * 1024 * 1024  # 2 MB cap to prevent memory abuse
HLS_PRUNE_INTERVAL_SECONDS = 15.0
# Giant multi-hour broadcast live DVR windows (e.g. ZDF/ARD/3sat: 2,700 segments / 343 KB)
# are trimmed to the latest 36 segments (~2.4 min live buffer) to avoid megabyte manifest churn,
# token-table eviction, and AVPro live-edge stutter while keeping exact RFC 8216 sequence alignment.
MAX_LIVE_HLS_DVR_SEGMENTS = 36
LIVE_HLS_DVR_TRIM_TRIGGER = 44

ALLOWED_HLS_EXTENSIONS: frozenset[str] = frozenset({"m3u8", "ts", "m4s", "mp4", "aac", "key", "vtt"})
HLS_EXT_CONTENT_TYPES: dict[str, str] = {
    "m3u8": "application/vnd.apple.mpegurl",
    "ts": "video/mp2t",
    "m4s": "video/mp4",
    "mp4": "video/mp4",
    "aac": "audio/aac",
    "key": "application/octet-stream",
    "vtt": "text/vtt",
}
SAFE_HLS_SEGMENT_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "video/mp2t",
        "video/mp4",
        "audio/mp4",
        "audio/aac",
        "audio/mpeg",
        "text/vtt",
        "application/octet-stream",
    }
)

HlsAssetKind = Literal["playlist", "segment"]

_HLS_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "application/vnd.apple.mpegurl",
        "application/x-mpegurl",
    }
)
_URI_ATTR_RE = re.compile(r'(?<![A-Za-z0-9_-])URI="([^"]*)"')
_MEDIA_TYPE_ATTR_RE = re.compile(r'(?<![A-Za-z0-9_-])TYPE=([A-Z-]+)')
_MEDIA_GROUP_ATTR_RE = re.compile(r'(?<![A-Za-z0-9_-])GROUP-ID="([^"]*)"')
_MEDIA_DEFAULT_YES_RE = re.compile(r'(?<![A-Za-z0-9_-])DEFAULT=YES\b')
_RESOLUTION_ATTR_RE = re.compile(r'(?<![A-Za-z0-9_-])RESOLUTION=(\d+x\d+)', re.IGNORECASE)
_BANDWIDTH_ATTR_RE = re.compile(r'(?<![A-Za-z0-9_-])BANDWIDTH=(\d+)', re.IGNORECASE)
_ALLOWED_FORWARD_HEADERS: frozenset[str] = frozenset(
    {"user-agent", "referer", "origin", "x-emby-token", "x-plex-token", "cookie"}
)
_AUTH_FORWARD_HEADERS: frozenset[str] = frozenset({"x-emby-token", "x-plex-token", "cookie"})


def url_origin(url: str) -> tuple[str, str, int]:
    """Return normalized (scheme, hostname, port) for same-origin header scoping."""
    parsed = urlparse((url or "").strip())
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").lower().rstrip(".")
    try:
        port = parsed.port
    except ValueError:
        port = None
    if port is None:
        port = 443 if scheme == "https" else (80 if scheme == "http" else 0)
    return (scheme, host, port)


def strip_cross_origin_auth_headers(
    headers: dict[str, str] | None,
    from_url: str,
    to_url: str,
) -> dict[str, str]:
    """Keep server-side media auth tokens (e.g. X-Emby-Token) only on same-origin hops."""
    if not headers:
        return {}
    if url_origin(from_url) == url_origin(to_url):
        return dict(headers)
    return {k: v for k, v in headers.items() if k.lower() not in _AUTH_FORWARD_HEADERS}


def is_ip_bound_stream_url(url: str) -> bool:
    """Return True when upstream CDN URLs are bound to the extractor's outbound IP (e.g. googlevideo.com)."""
    parsed = urlparse((url or "").strip())
    host = (parsed.hostname or "").lower().rstrip(".")
    return host == "googlevideo.com" or host.endswith(".googlevideo.com")


def is_hls_resolved(resolved: ResolvedStream) -> bool:
    """Return True when a ResolvedStream points to an HLS (.m3u8) playlist."""
    ct = (resolved.content_type or "").split(";", 1)[0].strip().lower()
    if ct in _HLS_CONTENT_TYPES:
        return True
    path = (urlparse((resolved.stream_url or "").strip()).path or "").lower()
    return ".m3u8" in path


def sanitize_hls_headers(headers: dict[str, str] | None) -> dict[str, str]:
    """Keep only safe outbound headers (User-Agent, Referer, Origin, media auth tokens, scoped Cookie) without CRLF/control chars."""
    if not headers:
        return {}
    clean: dict[str, str] = {}
    for k, v in headers.items():
        if not isinstance(k, str) or not isinstance(v, str):
            continue
        k_low = k.lower()
        if k_low not in _ALLOWED_FORWARD_HEADERS:
            continue
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in v):
            continue
        val = v.strip()
        if not val:
            continue
        max_len = 2048 if k_low == "cookie" else 512
        clean[k] = val[:max_len]
    return clean


def sanitize_hls_segment_content_type(raw_ct: str | None, ext: str) -> str:
    """Return a safe Content-Type for proxied HLS segments, subtitles, or encryption keys."""
    ext_low = (ext or "").lower()
    fallback = HLS_EXT_CONTENT_TYPES.get(ext_low, "application/octet-stream")
    if ext_low == "key":
        return "application/octet-stream"
    if ext_low == "vtt":
        return "text/vtt"
    ct = (raw_ct or "").split(";", 1)[0].strip().lower()
    if ct in SAFE_HLS_SEGMENT_CONTENT_TYPES:
        return ct
    return fallback


@dataclass
class HlsProxyEntry:
    token: str
    url: str
    kind: HlsAssetKind
    ext: str
    headers: dict[str, str]
    platform: Platform
    expires_at: float
    catalog_url: str = ""
    source_url: str = ""
    audio_only: bool = False
    is_root_playlist: bool = True
    variant_hint: str = ""
    parent_token: str = ""


class HlsProxyStore:
    """Bounded, opaque-token store mapping short random IDs to upstream HLS playlist/segment URLs.

    Because the public proxy endpoint only accepts opaque server-issued tokens (no URL query params),
    clients cannot supply arbitrary upstream URLs through `/api/v1/hls/{token}.{ext}`.
    """

    def __init__(
        self,
        *,
        max_entries: int = MAX_HLS_PROXY_ENTRIES,
        playlist_ttl_seconds: float = HLS_PLAYLIST_TTL_SECONDS,
        segment_ttl_seconds: float = HLS_SEGMENT_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_entries = max(16, int(max_entries))
        self._playlist_ttl_seconds = max(1.0, float(playlist_ttl_seconds))
        self._segment_ttl_seconds = max(1.0, float(segment_ttl_seconds))
        self._clock = clock
        self._lock = threading.RLock()
        self._entries: OrderedDict[str, HlsProxyEntry] = OrderedDict()
        self._segment_order: OrderedDict[str, None] = OrderedDict()
        self._by_key: dict[tuple[str, HlsAssetKind], str] = {}
        self._last_prune_mono: float = -1e9

    def _evict_token_unlocked(self, tok: str) -> None:
        entry = self._entries.pop(tok, None)
        self._segment_order.pop(tok, None)
        if entry is not None and self._by_key.get((entry.url, entry.kind)) == tok:
            self._by_key.pop((entry.url, entry.kind), None)

    def _prune(self, now: float) -> None:
        expired_tokens = [tok for tok, entry in self._entries.items() if entry.expires_at <= now]
        for tok in expired_tokens:
            self._evict_token_unlocked(tok)
        self._last_prune_mono = now

    def _prune_head_segments_unlocked(self, now: float, *, max_checks: int = 8) -> None:
        """O(1) bounded head sweep of the oldest segment tokens."""
        checked = 0
        while self._segment_order and checked < max_checks:
            oldest_tok = next(iter(self._segment_order))
            entry = self._entries.get(oldest_tok)
            if entry is None:
                self._segment_order.pop(oldest_tok, None)
            elif entry.expires_at <= now:
                self._evict_token_unlocked(oldest_tok)
            else:
                break
            checked += 1

    def register(
        self,
        url: str,
        *,
        kind: HlsAssetKind = "playlist",
        ext: str | None = None,
        headers: dict[str, str] | None = None,
        platform: Platform = "pc",
        catalog_url: str = "",
        source_url: str = "",
        audio_only: bool = False,
        is_root_playlist: bool = True,
        variant_hint: str = "",
        parent_token: str = "",
        _skip_prune: bool = False,
        _sanitized_headers: dict[str, str] | None = None,
    ) -> HlsProxyEntry:
        clean_url = (url or "").strip()
        parsed = urlparse(clean_url)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            raise UnsafeUrlError("HLS proxy target must be a valid http:// or https:// URL.")
        if len(clean_url) > 2048 or any(ord(ch) < 32 or ch.isspace() for ch in clean_url):
            raise UnsafeUrlError("HLS proxy target URL is malformed or too long.")

        norm_ext = (ext or "").lower()
        if norm_ext not in ALLOWED_HLS_EXTENSIONS:
            norm_ext = "m3u8" if kind == "playlist" else _infer_segment_ext_from_url(clean_url)

        sanitized_headers = (
            dict(_sanitized_headers) if _sanitized_headers is not None else sanitize_hls_headers(headers)
        )
        clean_source_url = (source_url or "").strip()[:2048]
        clean_variant_hint = (variant_hint or "").strip()[:64]
        clean_parent_token = (parent_token or "").strip()[:64]
        dedupe_key: tuple[str, HlsAssetKind] = (clean_url, kind)

        with self._lock:
            now = self._clock()
            if not _skip_prune:
                if (now - self._last_prune_mono) >= HLS_PRUNE_INTERVAL_SECONDS:
                    self._prune(now)
                else:
                    self._prune_head_segments_unlocked(now)

            ttl = self._playlist_ttl_seconds if kind == "playlist" else self._segment_ttl_seconds

            existing_token = self._by_key.get(dedupe_key)
            if existing_token is not None:
                existing = self._entries.get(existing_token)
                if existing is not None and existing.expires_at > now:
                    existing.expires_at = now + ttl
                    if sanitized_headers:
                        existing.headers = sanitized_headers
                    if platform in ("android", "ios") and existing.platform == "pc":
                        existing.platform = platform
                    if catalog_url and not existing.catalog_url:
                        existing.catalog_url = catalog_url
                    if clean_source_url and not existing.source_url:
                        existing.source_url = clean_source_url
                    if audio_only and not existing.audio_only:
                        existing.audio_only = True
                    if clean_variant_hint and not existing.variant_hint:
                        existing.variant_hint = clean_variant_hint
                    if clean_parent_token and not existing.parent_token:
                        existing.parent_token = clean_parent_token
                    self._entries.move_to_end(existing_token)
                    if existing.kind == "segment" and existing_token in self._segment_order:
                        self._segment_order.move_to_end(existing_token)
                    return existing
                self._by_key.pop(dedupe_key, None)

            while len(self._entries) >= self._max_entries:
                # Prefer evicting oldest segment token in O(1) so active playlist tokens survive segment churn
                if self._segment_order:
                    evicted_tok, _ = self._segment_order.popitem(last=False)
                    self._evict_token_unlocked(evicted_tok)
                else:
                    evicted_tok, evicted_entry = self._entries.popitem(last=False)
                    if self._by_key.get((evicted_entry.url, evicted_entry.kind)) == evicted_tok:
                        self._by_key.pop((evicted_entry.url, evicted_entry.kind), None)

            token = secrets.token_urlsafe(16)
            while token in self._entries:
                token = secrets.token_urlsafe(16)

            entry = HlsProxyEntry(
                token=token,
                url=clean_url,
                kind=kind,
                ext=norm_ext,
                headers=sanitized_headers,
                platform=platform,
                expires_at=now + ttl,
                catalog_url=catalog_url,
                source_url=clean_source_url,
                audio_only=bool(audio_only),
                is_root_playlist=bool(is_root_playlist),
                variant_hint=clean_variant_hint,
                parent_token=clean_parent_token,
            )
            self._entries[token] = entry
            self._entries.move_to_end(token)
            if kind == "segment":
                self._segment_order[token] = None
                self._segment_order.move_to_end(token)
            self._by_key[dedupe_key] = token
            return entry

    def update_entry_target(
        self,
        token: str,
        new_url: str,
        *,
        headers: dict[str, str] | None = None,
    ) -> HlsProxyEntry | None:
        """Update an existing HLS token's upstream URL & headers in-place (for WAN IP / token self-healing)."""
        clean_url = (new_url or "").strip()
        parsed = urlparse(clean_url)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            raise UnsafeUrlError("HLS proxy target must be a valid http:// or https:// URL.")
        if len(clean_url) > 2048 or any(ord(ch) < 32 or ch.isspace() for ch in clean_url):
            raise UnsafeUrlError("HLS proxy target URL is malformed or too long.")
        sanitized_headers = sanitize_hls_headers(headers) if headers is not None else None
        with self._lock:
            entry = self._entries.get(token)
            if entry is None:
                return None
            old_key = (entry.url, entry.kind)
            if self._by_key.get(old_key) == token:
                self._by_key.pop(old_key, None)
            entry.url = clean_url
            if sanitized_headers is not None:
                entry.headers = sanitized_headers
            ttl = self._playlist_ttl_seconds if entry.kind == "playlist" else self._segment_ttl_seconds
            entry.expires_at = self._clock() + ttl
            self._by_key[(clean_url, entry.kind)] = token
            self._entries.move_to_end(token)
            return entry

    def evict_token(self, token: str) -> bool:
        """Evict a single HLS token from the store."""
        if not token:
            return False
        with self._lock:
            existed = token in self._entries
            self._evict_token_unlocked(token)
            return existed

    def get(self, token: str) -> HlsProxyEntry | None:
        if not token:
            return None
        with self._lock:
            entry = self._entries.get(token)
            if entry is None:
                return None
            now = self._clock()
            if entry.expires_at <= now:
                self._evict_token_unlocked(token)
                return None
            self._entries.move_to_end(token)
            if entry.kind == "segment" and token in self._segment_order:
                self._segment_order.move_to_end(token)
            return entry

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._segment_order.clear()
            self._by_key.clear()

    def export_snapshot(self, *, wall_clock: Callable[[], float] = time.time) -> dict[str, Any]:
        """Serialize active non-expired HLS proxy tokens so streams survive short NS8 restarts."""
        with self._lock:
            now_mono = self._clock()
            self._prune(now_mono)
            entries_copy = list(self._entries.values())
        items: list[dict[str, Any]] = []
        for entry in entries_copy:
            rem = entry.expires_at - now_mono
            if rem <= 0.5:
                continue
            items.append(
                {
                    "token": entry.token,
                    "url": entry.url,
                    "kind": entry.kind,
                    "ext": entry.ext,
                    "headers": dict(entry.headers),
                    "platform": entry.platform,
                    "remainingTtlSeconds": round(rem, 3),
                    "catalogUrl": entry.catalog_url,
                    "sourceUrl": entry.source_url,
                    "audioOnly": bool(entry.audio_only),
                    "isRootPlaylist": bool(entry.is_root_playlist),
                    "variantHint": entry.variant_hint,
                    "parentToken": entry.parent_token,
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
        """Restore non-expired HLS tokens from a snapshot dictionary, adjusting TTL for downtime."""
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
        with self._lock:
            now_mono = self._clock()
            self._prune(now_mono)
            restored = 0
            for raw in raw_entries:
                if not isinstance(raw, dict):
                    continue
                token = str(raw.get("token") or "").strip()
                url = str(raw.get("url") or "").strip()
                kind = str(raw.get("kind") or "").strip()
                ext = str(raw.get("ext") or "").strip().lower()
                platform = str(raw.get("platform") or "pc").strip().lower()
                if (
                    not token
                    or len(token) > 64
                    or kind not in ("playlist", "segment")
                    or ext not in ALLOWED_HLS_EXTENSIONS
                    or platform not in ("pc", "android", "ios")
                ):
                    continue
                parsed = urlparse(url)
                if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname or len(url) > 2048:
                    continue
                try:
                    rem = float(raw.get("remainingTtlSeconds", 0.0)) - elapsed
                except (TypeError, ValueError):
                    continue
                if rem <= 0.5:
                    continue
                max_ttl = self._playlist_ttl_seconds if kind == "playlist" else self._segment_ttl_seconds
                eff_ttl = min(rem, max_ttl)
                headers = sanitize_hls_headers(raw.get("headers") if isinstance(raw.get("headers"), dict) else None)
                catalog_url = str(raw.get("catalogUrl") or "").strip()[:2048]
                source_url = str(raw.get("sourceUrl") or "").strip()[:2048]
                audio_only = bool(raw.get("audioOnly", False))
                is_root_playlist = bool(raw.get("isRootPlaylist", True))
                variant_hint = str(raw.get("variantHint") or "").strip()[:64]
                parent_token = str(raw.get("parentToken") or "").strip()[:64]
                while len(self._entries) >= self._max_entries:
                    if self._segment_order:
                        evicted_tok, _ = self._segment_order.popitem(last=False)
                        self._evict_token_unlocked(evicted_tok)
                    else:
                        evicted_tok, evicted_entry = self._entries.popitem(last=False)
                        if self._by_key.get((evicted_entry.url, evicted_entry.kind)) == evicted_tok:
                            self._by_key.pop((evicted_entry.url, evicted_entry.kind), None)
                typed_kind: HlsAssetKind = "playlist" if kind == "playlist" else "segment"
                typed_platform: Platform = platform  # type: ignore[assignment]
                entry = HlsProxyEntry(
                    token=token,
                    url=url,
                    kind=typed_kind,
                    ext=ext,
                    headers=headers,
                    platform=typed_platform,
                    expires_at=now_mono + eff_ttl,
                    catalog_url=catalog_url,
                    source_url=source_url,
                    audio_only=audio_only,
                    is_root_playlist=is_root_playlist,
                    variant_hint=variant_hint,
                    parent_token=parent_token,
                )
                self._entries[token] = entry
                self._entries.move_to_end(token)
                if typed_kind == "segment":
                    self._segment_order[token] = None
                    self._segment_order.move_to_end(token)
                self._by_key[(url, typed_kind)] = token
                restored += 1
            return restored

    def save_snapshot_atomic(
        self,
        path: Path,
        *,
        wall_clock: Callable[[], float] = time.time,
    ) -> int:
        """Atomically persist active HLS tokens (0600) or remove stale snapshot when empty."""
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
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-hls-snap-", suffix=".json")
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
        """Fail-open restore of persisted HLS tokens from disk."""
        if not path.is_file():
            return 0
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return 0
        return self.import_snapshot(payload, wall_clock=wall_clock)

    def __len__(self) -> int:
        with self._lock:
            self._prune(self._clock())
            return len(self._entries)


def _infer_segment_ext_from_url(url: str, *, default: str = "ts") -> str:
    path = (urlparse(url).path or "").lower()
    if path.endswith((".vtt", ".webvtt")):
        return "vtt"
    if path.endswith(".m4s"):
        return "m4s"
    if path.endswith((".mp4", ".m4v", ".m4a")):
        return "mp4"
    if path.endswith(".aac"):
        return "aac"
    if path.endswith(".key"):
        return "key"
    if path.endswith(".ts"):
        return "ts"
    return default


def _infer_bare_uri_kind_and_ext(url: str) -> tuple[HlsAssetKind, str]:
    path = (urlparse(url).path or "").lower()
    if path.endswith(".m3u8") or (
        ("/hls_playlist/" in path or "/hls_variant/" in path)
        and not path.endswith((".ts", ".m4s", ".mp4", ".aac", ".key", ".vtt", ".webvtt"))
    ):
        return "playlist", "m3u8"
    return "segment", _infer_segment_ext_from_url(url, default="ts")


def _resolve_manifest_uri(raw_uri: str, base_url: str) -> str:
    candidate = (raw_uri or "").strip()
    if not candidate:
        raise UnsafeUrlError("HLS manifest contains an empty URI.")
    if any(ord(ch) < 32 or ch.isspace() for ch in candidate):
        raise UnsafeUrlError("HLS manifest URI contains forbidden whitespace or control characters.")

    parsed_raw = urlparse(candidate)
    if parsed_raw.scheme:
        if parsed_raw.scheme.lower() not in ("http", "https"):
            raise UnsafeUrlError(f"Disallowed URI scheme in HLS manifest: {parsed_raw.scheme}")
        resolved = candidate
    else:
        resolved = urljoin(base_url, candidate)

    parsed_res = urlparse(resolved)
    if parsed_res.scheme.lower() not in ("http", "https") or not parsed_res.hostname:
        raise UnsafeUrlError("Resolved HLS manifest URI must be a valid http:// or https:// URL.")
    if len(resolved) > 2048:
        raise UnsafeUrlError("Resolved HLS manifest URI exceeds maximum allowed length.")
    return resolved


def trim_live_hls_dvr_window(
    manifest_text: str,
    *,
    max_segments: int = MAX_LIVE_HLS_DVR_SEGMENTS,
    trigger_segments: int = LIVE_HLS_DVR_TRIM_TRIGGER,
) -> str:
    """Trim oversized live DVR media playlists (e.g. ZDF/ARD 3h 2,700-seg lists) to the live tail.

    Strictly preserves master playlists, VOD/EVENT playlists, `#EXT-X-ENDLIST` playlists,
    LL-HLS partial playlists (`#EXT-X-PART:` / `#EXT-X-SERVER-CONTROL:`), and normal live
    playlists (`<= trigger_segments`). Updates `#EXT-X-MEDIA-SEQUENCE` and
    `#EXT-X-DISCONTINUITY-SEQUENCE` and preserves active `#EXT-X-KEY` / `#EXT-X-MAP` per RFC 8216.
    """
    if max_segments <= 0 or "#EXTINF:" not in manifest_text:
        return manifest_text
    if (
        "#EXT-X-ENDLIST" in manifest_text
        or "#EXT-X-PLAYLIST-TYPE:VOD" in manifest_text
        or "#EXT-X-PLAYLIST-TYPE:EVENT" in manifest_text
        or "#EXT-X-PART:" in manifest_text
        or "#EXT-X-SERVER-CONTROL:" in manifest_text
        or "#EXT-X-STREAM-INF:" in manifest_text
    ):
        return manifest_text

    # Fast segment count check before full parsing
    if manifest_text.count("#EXTINF:") <= max(max_segments, trigger_segments):
        return manifest_text

    header_lines: list[str] = []
    segments: list[list[str]] = []
    cur_seg: list[str] = []
    in_segments = False
    media_seq_idx: int = -1
    media_seq_val: int = 0
    disc_seq_idx: int = -1
    disc_seq_val: int = 0

    for raw_line in manifest_text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        if not in_segments:
            if stripped.startswith("#EXT-X-MEDIA-SEQUENCE:"):
                try:
                    media_seq_val = int(stripped.split(":", 1)[1].strip())
                except ValueError:
                    media_seq_val = 0
                media_seq_idx = len(header_lines)
                header_lines.append(stripped)
                continue
            if stripped.startswith("#EXT-X-DISCONTINUITY-SEQUENCE:"):
                try:
                    disc_seq_val = int(stripped.split(":", 1)[1].strip())
                except ValueError:
                    disc_seq_val = 0
                disc_seq_idx = len(header_lines)
                header_lines.append(stripped)
                continue
            if stripped.startswith("#EXTINF:") or stripped.startswith("#EXT-X-PROGRAM-DATE-TIME:") or not stripped.startswith("#"):
                in_segments = True
            else:
                header_lines.append(stripped)
                continue

        if stripped.startswith("#"):
            cur_seg.append(stripped)
        else:
            cur_seg.append(stripped)
            segments.append(cur_seg)
            cur_seg = []

    if len(segments) <= max(max_segments, trigger_segments):
        return manifest_text

    drop_count = len(segments) - max_segments
    dropped = segments[:drop_count]
    kept = segments[drop_count:]

    last_key_line = ""
    last_map_line = ""
    dropped_discontinuities = 0
    for seg_lines in dropped:
        for sl in seg_lines:
            if sl.startswith("#EXT-X-KEY:"):
                last_key_line = sl
            elif sl.startswith("#EXT-X-MAP:"):
                last_map_line = sl
            elif sl == "#EXT-X-DISCONTINUITY":
                dropped_discontinuities += 1

    new_media_seq = media_seq_val + drop_count
    if media_seq_idx >= 0:
        header_lines[media_seq_idx] = f"#EXT-X-MEDIA-SEQUENCE:{new_media_seq}"
    else:
        header_lines.append(f"#EXT-X-MEDIA-SEQUENCE:{new_media_seq}")

    if dropped_discontinuities > 0:
        new_disc_seq = disc_seq_val + dropped_discontinuities
        if disc_seq_idx >= 0:
            header_lines[disc_seq_idx] = f"#EXT-X-DISCONTINUITY-SEQUENCE:{new_disc_seq}"
        else:
            header_lines.append(f"#EXT-X-DISCONTINUITY-SEQUENCE:{new_disc_seq}")

    out_lines: list[str] = list(header_lines)
    if last_key_line and not any(sl.startswith("#EXT-X-KEY:") for sl in kept[0]):
        out_lines.append(last_key_line)
    if last_map_line and not any(sl.startswith("#EXT-X-MAP:") for sl in kept[0]):
        out_lines.append(last_map_line)
    for seg_lines in kept:
        out_lines.extend(seg_lines)
    if cur_seg:
        out_lines.extend(cur_seg)
    return "\n".join(out_lines) + "\n"


def select_matching_hls_variant_url(
    master_manifest: str,
    base_url: str,
    *,
    variant_hint: str = "",
    audio_only: bool = False,
) -> str | None:
    """Given a freshly fetched HLS manifest, select the matching child media playlist URL.

    Returns None if `master_manifest` is already a media playlist (no `#EXT-X-STREAM-INF:` / audio rendition)
    so the caller can use `base_url` directly.
    """
    text = master_manifest or ""
    hint = (variant_hint or "").strip().lower()
    want_audio = bool(audio_only) or hint.startswith("audio")

    audio_candidates: list[tuple[str, str]] = []
    video_candidates: list[tuple[str, int, str]] = []
    pending_res = ""
    pending_bw = 0
    expect_variant_uri = False

    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        if stripped.startswith("#EXT-X-MEDIA:"):
            m_type = _MEDIA_TYPE_ATTR_RE.search(stripped)
            m_uri = _URI_ATTR_RE.search(stripped)
            if m_type and m_uri and m_type.group(1).upper() == "AUDIO":
                m_grp = _MEDIA_GROUP_ATTR_RE.search(stripped)
                grp_hint = f"audio:{m_grp.group(1).lower()}" if m_grp else "audio"
                try:
                    audio_candidates.append((grp_hint, _resolve_manifest_uri(m_uri.group(1), base_url)))
                except UnsafeUrlError:
                    pass
            continue
        if stripped.startswith("#EXT-X-STREAM-INF:"):
            m_res = _RESOLUTION_ATTR_RE.search(stripped)
            m_bw = _BANDWIDTH_ATTR_RE.search(stripped)
            pending_res = m_res.group(1).lower() if m_res else ""
            pending_bw = int(m_bw.group(1)) if m_bw else 0
            expect_variant_uri = True
            continue
        if stripped.startswith("#"):
            continue
        if expect_variant_uri:
            expect_variant_uri = False
            try:
                resolved = _resolve_manifest_uri(stripped, base_url)
                video_candidates.append((pending_res, pending_bw, resolved))
            except UnsafeUrlError:
                pass
            pending_res = ""
            pending_bw = 0

    if want_audio and audio_candidates:
        if hint:
            for grp_hint, url in audio_candidates:
                if grp_hint == hint:
                    return url
        return audio_candidates[0][1]

    if not video_candidates:
        return None

    if hint.startswith("res:"):
        target_res = hint[4:]
        for res, _bw, url in video_candidates:
            if res == target_res:
                return url
    elif hint.startswith("bw:"):
        try:
            target_bw = int(hint[3:])
            best = min(video_candidates, key=lambda item: abs(item[1] - target_bw))
            return best[2]
        except ValueError:
            pass

    # Default: pick highest-bandwidth rendition (preferring <= 1080p if resolutions are present)
    def _rank(item: tuple[str, int, str]) -> tuple[int, int]:
        res, bw, _ = item
        height = 0
        if "x" in res:
            try:
                height = int(res.split("x", 1)[1])
            except ValueError:
                height = 0
        within_1080 = 1 if (height == 0 or height <= 1080) else 0
        return (within_1080, bw)

    return max(video_candidates, key=_rank)[2]


def rewrite_hls_manifest(
    manifest_text: str,
    base_url: str,
    public_base: str,
    store: HlsProxyStore,
    *,
    headers: dict[str, str] | None = None,
    platform: Platform = "pc",
    catalog_url: str = "",
    source_url: str = "",
    audio_only: bool = False,
    parent_token: str = "",
    max_live_segments: int = MAX_LIVE_HLS_DVR_SEGMENTS,
) -> str:
    """Rewrite all playlist/segment/map/key/part URIs in an HLS manifest to opaque server proxy tokens."""
    clean_public_base = public_base.rstrip("/")
    effective_manifest = (
        trim_live_hls_dvr_window(manifest_text, max_segments=max_live_segments)
        if max_live_segments > 0
        else manifest_text
    )
    lines = effective_manifest.splitlines()
    out_lines: list[str] = []
    next_uri_is_playlist = False
    next_variant_hint = ""
    # RFC 8216 section 4.3.4.1 forbids more than one DEFAULT=YES rendition per (TYPE, GROUP-ID);
    # some broadcast streams (e.g. KiKa) set DEFAULT=YES on multiple audio tracks, tripping strict AVPro/MF parsers.
    seen_default_media_groups: set[tuple[str, str]] = set()

    # Pre-sanitize headers & base origin ONCE per manifest instead of per-segment
    base_origin = url_origin(base_url)
    same_origin_headers = sanitize_hls_headers(headers)
    cross_origin_headers = {
        k: v for k, v in same_origin_headers.items() if k.lower() not in _AUTH_FORWARD_HEADERS
    }
    # Perform at most one rate-limited prune before the batch loop
    with store._lock:
        now_batch = store._clock()
        if (now_batch - store._last_prune_mono) >= HLS_PRUNE_INTERVAL_SECONDS:
            store._prune(now_batch)

    def _register_and_format(
        raw_uri: str,
        *,
        kind: HlsAssetKind,
        ext: str,
        variant_hint: str = "",
    ) -> str:
        resolved = _resolve_manifest_uri(raw_uri, base_url)
        scoped_headers = (
            same_origin_headers
            if (not same_origin_headers or url_origin(resolved) == base_origin)
            else cross_origin_headers
        )
        entry = store.register(
            resolved,
            kind=kind,
            ext=ext,
            platform=platform,
            catalog_url=catalog_url,
            source_url=source_url if kind == "playlist" else "",
            audio_only=audio_only if kind == "playlist" else False,
            is_root_playlist=False,
            variant_hint=variant_hint if kind == "playlist" else "",
            parent_token=parent_token,
            _skip_prune=True,
            _sanitized_headers=scoped_headers,
        )
        return f"{clean_public_base}/api/v1/hls/{entry.token}.{entry.ext}"

    for line in lines:
        stripped = line.strip()
        if not stripped:
            out_lines.append("")
            continue

        if stripped.startswith("#"):
            if stripped.startswith("#EXT-X-STREAM-INF:"):
                next_uri_is_playlist = True
                m_res = _RESOLUTION_ATTR_RE.search(stripped)
                m_bw = _BANDWIDTH_ATTR_RE.search(stripped)
                if m_res:
                    next_variant_hint = f"res:{m_res.group(1).lower()}"
                elif m_bw:
                    next_variant_hint = f"bw:{m_bw.group(1)}"
                else:
                    next_variant_hint = ""
                out_lines.append(stripped)
            elif stripped.startswith(
                (
                    "#EXT-X-MAP:",
                    "#EXT-X-KEY:",
                    "#EXT-X-MEDIA:",
                    "#EXT-X-I-FRAME-STREAM-INF:",
                    "#EXT-X-PART:",
                    "#EXT-X-PRELOAD-HINT:",
                )
            ):
                is_playlist_tag = stripped.startswith(("#EXT-X-MEDIA:", "#EXT-X-I-FRAME-STREAM-INF:"))
                is_key_tag = stripped.startswith("#EXT-X-KEY:")
                is_map_tag = stripped.startswith("#EXT-X-MAP:")
                media_hint = ""
                if stripped.startswith("#EXT-X-MEDIA:"):
                    m_t = _MEDIA_TYPE_ATTR_RE.search(stripped)
                    m_g = _MEDIA_GROUP_ATTR_RE.search(stripped)
                    if m_t and m_t.group(1).upper() == "AUDIO":
                        media_hint = f"audio:{m_g.group(1).lower()}" if m_g else "audio"

                line_to_rewrite = stripped
                if stripped.startswith("#EXT-X-MEDIA:") and _MEDIA_DEFAULT_YES_RE.search(stripped):
                    m_type = _MEDIA_TYPE_ATTR_RE.search(stripped)
                    m_grp = _MEDIA_GROUP_ATTR_RE.search(stripped)
                    if m_type and m_grp:
                        group_key = (m_type.group(1), m_grp.group(1))
                        if group_key in seen_default_media_groups:
                            line_to_rewrite = _MEDIA_DEFAULT_YES_RE.sub("DEFAULT=NO", stripped)
                        else:
                            seen_default_media_groups.add(group_key)

                def _replace_uri(match: re.Match[str], tag_hint: str = media_hint) -> str:
                    raw_val = match.group(1)
                    resolved = _resolve_manifest_uri(raw_val, base_url)
                    if is_playlist_tag:
                        tag_kind: HlsAssetKind = "playlist"
                        tag_ext = "m3u8"
                    elif is_key_tag:
                        tag_kind = "segment"
                        tag_ext = "key"
                    elif is_map_tag:
                        tag_kind = "segment"
                        tag_ext = _infer_segment_ext_from_url(resolved, default="mp4")
                    else:
                        tag_kind = "segment"
                        tag_ext = _infer_segment_ext_from_url(resolved, default="ts")
                    proxied = _register_and_format(resolved, kind=tag_kind, ext=tag_ext, variant_hint=tag_hint)
                    return f'URI="{proxied}"'

                out_lines.append(_URI_ATTR_RE.sub(_replace_uri, line_to_rewrite))
            else:
                out_lines.append(stripped)
            continue

        if next_uri_is_playlist:
            kind: HlsAssetKind = "playlist"
            ext = "m3u8"
            hint_for_uri = next_variant_hint
            next_uri_is_playlist = False
            next_variant_hint = ""
            out_lines.append(_register_and_format(stripped, kind=kind, ext=ext, variant_hint=hint_for_uri))
        else:
            resolved = _resolve_manifest_uri(stripped, base_url)
            kind, ext = _infer_bare_uri_kind_and_ext(resolved)
            out_lines.append(_register_and_format(resolved, kind=kind, ext=ext))

    return "\n".join(out_lines) + ("\n" if out_lines else "")
