from __future__ import annotations

import json
import os
import re
import secrets
import tempfile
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
        self._entries: OrderedDict[str, HlsProxyEntry] = OrderedDict()
        self._by_key: dict[tuple[str, HlsAssetKind], str] = {}

    def _prune(self, now: float) -> None:
        expired_tokens = [tok for tok, entry in self._entries.items() if entry.expires_at <= now]
        for tok in expired_tokens:
            entry = self._entries.pop(tok, None)
            if entry is not None and self._by_key.get((entry.url, entry.kind)) == tok:
                self._by_key.pop((entry.url, entry.kind), None)

    def register(
        self,
        url: str,
        *,
        kind: HlsAssetKind = "playlist",
        ext: str | None = None,
        headers: dict[str, str] | None = None,
        platform: Platform = "pc",
        catalog_url: str = "",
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

        now = self._clock()
        self._prune(now)

        ttl = self._playlist_ttl_seconds if kind == "playlist" else self._segment_ttl_seconds
        sanitized_headers = sanitize_hls_headers(headers)
        dedupe_key: tuple[str, HlsAssetKind] = (clean_url, kind)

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
                self._entries.move_to_end(existing_token)
                return existing
            self._by_key.pop(dedupe_key, None)

        while len(self._entries) >= self._max_entries:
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
        )
        self._entries[token] = entry
        self._entries.move_to_end(token)
        self._by_key[dedupe_key] = token
        return entry

    def get(self, token: str) -> HlsProxyEntry | None:
        if not token:
            return None
        entry = self._entries.get(token)
        if entry is None:
            return None
        now = self._clock()
        if entry.expires_at <= now:
            self._entries.pop(token, None)
            if self._by_key.get((entry.url, entry.kind)) == token:
                self._by_key.pop((entry.url, entry.kind), None)
            return None
        self._entries.move_to_end(token)
        return entry

    def clear(self) -> None:
        self._entries.clear()
        self._by_key.clear()

    def export_snapshot(self, *, wall_clock: Callable[[], float] = time.time) -> dict[str, Any]:
        """Serialize active non-expired HLS proxy tokens so streams survive short NS8 restarts."""
        now_mono = self._clock()
        self._prune(now_mono)
        items: list[dict[str, Any]] = []
        for entry in self._entries.values():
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
            while len(self._entries) >= self._max_entries:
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
            )
            self._entries[token] = entry
            self._entries.move_to_end(token)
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


def rewrite_hls_manifest(
    manifest_text: str,
    base_url: str,
    public_base: str,
    store: HlsProxyStore,
    *,
    headers: dict[str, str] | None = None,
    platform: Platform = "pc",
    catalog_url: str = "",
) -> str:
    """Rewrite all playlist/segment/map/key/part URIs in an HLS manifest to opaque server proxy tokens."""
    clean_public_base = public_base.rstrip("/")
    lines = manifest_text.splitlines()
    out_lines: list[str] = []
    next_uri_is_playlist = False
    # RFC 8216 section 4.3.4.1 forbids more than one DEFAULT=YES rendition per (TYPE, GROUP-ID);
    # some broadcast streams (e.g. KiKa) set DEFAULT=YES on multiple audio tracks, tripping strict AVPro/MF parsers.
    seen_default_media_groups: set[tuple[str, str]] = set()

    def _register_and_format(raw_uri: str, *, kind: HlsAssetKind, ext: str) -> str:
        resolved = _resolve_manifest_uri(raw_uri, base_url)
        scoped_headers = strip_cross_origin_auth_headers(headers, base_url, resolved)
        entry = store.register(
            resolved,
            kind=kind,
            ext=ext,
            headers=scoped_headers,
            platform=platform,
            catalog_url=catalog_url,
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

                def _replace_uri(match: re.Match[str]) -> str:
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
                    proxied = _register_and_format(resolved, kind=tag_kind, ext=tag_ext)
                    return f'URI="{proxied}"'

                out_lines.append(_URI_ATTR_RE.sub(_replace_uri, line_to_rewrite))
            else:
                out_lines.append(stripped)
            continue

        if next_uri_is_playlist:
            kind: HlsAssetKind = "playlist"
            ext = "m3u8"
            next_uri_is_playlist = False
            out_lines.append(_register_and_format(stripped, kind=kind, ext=ext))
        else:
            resolved = _resolve_manifest_uri(stripped, base_url)
            kind, ext = _infer_bare_uri_kind_and_ext(resolved)
            out_lines.append(_register_and_format(resolved, kind=kind, ext=ext))

    return "\n".join(out_lines) + ("\n" if out_lines else "")
