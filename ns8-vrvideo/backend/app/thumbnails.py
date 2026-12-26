from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import math
import os
import re
import shutil
import struct
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit

import httpx

from . import SERVER_VERSION
from .models import ServerSettings
from .security import DnsResolver, UnsafeUrlError, validate_external_url_async

logger = logging.getLogger(__name__)

MAX_UPSTREAM_BYTES = 4 * 1024 * 1024  # 4 MB hard upstream ceiling
MAX_THUMBNAIL_DIMENSION = 512
MAX_PASSTHROUGH_BYTES = 256 * 1024  # Re-encode oversized JPEGs/PNGs above 256 KB
DEFAULT_CACHE_TTL_SECONDS = 12 * 3600  # 12 hours
DEFAULT_MAX_CACHE_BYTES = 100 * 1024 * 1024  # 100 MB LRU cap
MAX_REDIRECTS = 5
MAX_CONCURRENT_CONVERSIONS = 4
MAX_CONCURRENT_PER_HOST = 2
MAX_HOST_SEMAPHORES = 128
MAX_NEGATIVE_CACHE_ENTRIES = 512
NEGATIVE_CACHE_TTL_PERMANENT_SECONDS = 60.0
NEGATIVE_CACHE_TTL_RATE_LIMIT_SECONDS = 15.0
DEFAULT_RATE_LIMIT_COOLDOWN_SECONDS = 15.0
MIN_RATE_LIMIT_COOLDOWN_SECONDS = 5.0
MAX_RATE_LIMIT_COOLDOWN_SECONDS = 60.0
MAX_INLINE_RETRY_AFTER_SECONDS = 2.0
FFMPEG_TIMEOUT_SECONDS = 12.0
PILLOW_MAX_IMAGE_PIXELS = 40_000_000
ALPHA_COMPOSITE_BG_RGB: tuple[int, int, int] = (18, 22, 32)

DEFAULT_THUMBNAIL_USER_AGENT = (
    f"VR-Video/{SERVER_VERSION} (+https://github.com/GeneraBlack/VR-Video)"
)

ALLOWED_IMAGE_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "image/jpeg",
        "image/jpg",
        "image/png",
        "image/webp",
        "image/gif",
    }
)
_SNIFFABLE_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "",
        "application/octet-stream",
        "binary/octet-stream",
    }
)
_WIKIMEDIA_RAW_SVG_PATH_RE = re.compile(
    r"^/wikipedia/(?P<project>[A-Za-z0-9_-]+)/(?P<h1>[0-9a-fA-F])/(?P<h2>[0-9a-fA-F]{2})/(?P<filename>[^/]+\.svg)$",
    re.IGNORECASE,
)

_JPEG_SOF_MARKERS: frozenset[int] = frozenset(
    {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
)
_DISK_CACHE_EXT_TO_CT: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}
_TRANSIENT_THUMBNAIL_ERRORS: tuple[type[BaseException], ...] = (
    httpx.RemoteProtocolError,
    httpx.ReadError,
    httpx.ReadTimeout,
    httpx.ConnectError,
)


class ThumbnailError(RuntimeError):
    """Raised when fetching, validating, or converting a thumbnail fails."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 502,
        upstream_status: int = 0,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.upstream_status = int(upstream_status or 0)


@dataclass(frozen=True)
class ThumbnailResult:
    data: bytes
    content_type: str
    converted: bool
    from_cache: bool
    etag: str


@dataclass
class _CacheEntry:
    content_type: str
    converted: bool
    etag: str
    size: int
    expires_at: float
    data: bytes | None = None
    file_path: Path | None = None


@dataclass(frozen=True)
class _NegativeCacheEntry:
    message: str
    status_code: int
    upstream_status: int
    expires_at: float


def _rewrite_wikimedia_svg_url(url: str) -> str:
    """Rewrite canonical Wikimedia raw .svg URLs to Wikimedia's 500px PNG raster bucket.

    Only rewrites `https://upload.wikimedia.org/wikipedia/<project>/<h1:1hex>/<h2:2hex>/<filename>.svg`
    (not already under `/thumb/`), preserving percent-encoding cleanly. All other URLs pass through
    unchanged so generic `image/svg+xml` responses continue to be rejected with HTTP 415.
    """
    raw = (url or "").strip()
    if not raw or any(ord(ch) < 32 or ch.isspace() for ch in raw):
        return url
    parts = urlsplit(raw)
    if parts.scheme.lower() != "https":
        return url
    if parts.username or parts.password:
        return url
    if (parts.hostname or "").lower() != "upload.wikimedia.org" or parts.port not in (None, 443):
        return url
    if "/thumb/" in parts.path.lower():
        return url
    match = _WIKIMEDIA_RAW_SVG_PATH_RE.match(parts.path)
    if not match:
        return url
    project = match.group("project")
    if project.lower() == "thumb":
        return url
    h1 = match.group("h1")
    h2 = match.group("h2")
    filename = match.group("filename")
    return f"https://upload.wikimedia.org/wikipedia/{project}/thumb/{h1}/{h2}/{filename}/500px-{filename}.png"


def _parse_retry_after_seconds(value: str | None) -> float | None:
    """Parse a numeric Retry-After header value into non-negative finite seconds."""
    if not value:
        return None
    raw = value.strip()
    if not raw:
        return None
    try:
        parsed = float(raw)
    except ValueError:
        return None
    if not math.isfinite(parsed) or parsed < 0.0:
        return None
    return parsed


def detect_image_magic(data: bytes) -> str | None:
    """Verify magic header bytes so non-image payloads cannot spoof Content-Type."""
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if len(data) >= 6 and data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return None


def extract_image_dimensions(data: bytes, content_type: str) -> tuple[int, int] | None:
    """Parse (width, height) from PNG IHDR or JPEG SOF markers without external libs."""
    if content_type == "image/png":
        if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
            width, height = struct.unpack(">II", data[16:24])
            if width > 0 and height > 0:
                return int(width), int(height)
        return None

    if content_type == "image/jpeg":
        if len(data) < 4 or data[:2] != b"\xff\xd8":
            return None
        pos = 2
        length = len(data)
        while pos + 1 < length:
            # Skip any fill bytes (0xFF)
            while pos < length and data[pos] != 0xFF:
                pos += 1
            while pos < length and data[pos] == 0xFF:
                pos += 1
            if pos >= length:
                break
            marker = data[pos]
            pos += 1
            if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                continue
            if pos + 2 > length:
                break
            seg_len = struct.unpack(">H", data[pos : pos + 2])[0]
            if seg_len < 2 or pos + seg_len > length:
                break
            if marker in _JPEG_SOF_MARKERS and seg_len >= 7:
                height, width = struct.unpack(">HH", data[pos + 3 : pos + 7])
                if width > 0 and height > 0:
                    return int(width), int(height)
                return None
            pos += seg_len
        return None

    return None


def extract_jellyfin_thumbnail_url(
    base_url: str,
    item_id: str,
    *,
    api_key: str = "",
    max_width: int = MAX_THUMBNAIL_DIMENSION,
    quality: int = 80,
) -> str:
    """Build a Jellyfin Primary cover image URL sized for VRChat."""
    clean_base = base_url.strip().rstrip("/")
    safe_id = quote(item_id.strip(), safe="")
    width = max(64, min(int(max_width), MAX_THUMBNAIL_DIMENSION))
    qual = max(30, min(int(quality), 95))
    url = f"{clean_base}/Items/{safe_id}/Images/Primary?maxWidth={width}&quality={qual}"
    if api_key:
        url += f"&api_key={quote(api_key, safe='')}"
    return url


class ThumbnailProxy:
    """SSRF-safe cover/thumbnail proxy with <=512x512 JPEG normalization and 12h/100MB LRU cache."""

    def __init__(
        self,
        *,
        http_client: httpx.AsyncClient | None = None,
        dns_resolver: DnsResolver | None = None,
        resolve_dns: bool = True,
        cache_dir: Path | None = None,
        cache_ttl_seconds: float = DEFAULT_CACHE_TTL_SECONDS,
        max_cache_bytes: int = DEFAULT_MAX_CACHE_BYTES,
        max_upstream_bytes: int = MAX_UPSTREAM_BYTES,
        max_dimension: int = MAX_THUMBNAIL_DIMENSION,
        max_passthrough_bytes: int = MAX_PASSTHROUGH_BYTES,
        ffmpeg_path: str | None = "auto",
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._http_client = http_client
        self._dns_resolver = dns_resolver
        self._resolve_dns = resolve_dns
        self._cache_dir = cache_dir
        self._cache_ttl_seconds = max(1.0, float(cache_ttl_seconds))
        self._max_cache_bytes = max(1024, int(max_cache_bytes))
        self._max_upstream_bytes = max(1024, int(max_upstream_bytes))
        self._max_dimension = max(64, int(max_dimension))
        self._max_passthrough_bytes = max(1024, int(max_passthrough_bytes))
        self._ffmpeg_path = shutil.which("ffmpeg") if ffmpeg_path == "auto" else ffmpeg_path
        self._clock = clock
        self._cache: OrderedDict[str, _CacheEntry] = OrderedDict()
        self._total_bytes: int = 0
        self._hot_ram: OrderedDict[str, bytes] = OrderedDict()
        self._hot_ram_bytes: int = 0
        self._max_hot_ram_bytes: int = min(16 * 1024 * 1024, self._max_cache_bytes)
        self._inflight: dict[str, asyncio.Task[ThumbnailResult]] = {}
        self._convert_semaphore = asyncio.Semaphore(MAX_CONCURRENT_CONVERSIONS)
        self._host_semaphores: OrderedDict[str, asyncio.Semaphore] = OrderedDict()
        self._host_cooldowns: OrderedDict[str, float] = OrderedDict()
        self._neg_cache: OrderedDict[str, _NegativeCacheEntry] = OrderedDict()
        self._pillow_conversions: int = 0
        self._ffmpeg_conversions: int = 0
        self._cooldown_skips: int = 0
        self._neg_cache_hits: int = 0
        self._disk_hydrated: int = 0

        if self._cache_dir is not None:
            self._hydrate_disk_cache()

    def set_http_client(self, client: httpx.AsyncClient | None) -> None:
        self._http_client = client

    @property
    def cache_bytes(self) -> int:
        return self._total_bytes

    @property
    def cache_entries(self) -> int:
        return len(self._cache)

    def stats(self) -> dict[str, int]:
        return {
            "entries": len(self._cache),
            "bytes": self._total_bytes,
            "hotRamBytes": self._hot_ram_bytes,
            "pillowConversions": self._pillow_conversions,
            "ffmpegConversions": self._ffmpeg_conversions,
            "cooldownSkips": self._cooldown_skips,
            "negCacheHits": self._neg_cache_hits,
            "diskHydrated": self._disk_hydrated,
        }

    def _hydrate_disk_cache(self) -> int:
        """Scan `cache_dir` on startup and lazily register valid non-expired thumbnails without loading into RAM."""
        if self._cache_dir is None or not self._cache_dir.is_dir():
            return 0
        wall_now = time.time()
        mono_now = self._clock()
        valid_candidates: list[tuple[float, int, Path, str, str, int]] = []
        try:
            dir_entries = list(self._cache_dir.iterdir())
        except OSError:
            return 0

        for path in dir_entries:
            name = path.name
            if not name or name.startswith(".tmp-") or name.startswith("."):
                continue
            ext = path.suffix.lower()
            content_type = _DISK_CACHE_EXT_TO_CT.get(ext)
            if content_type is None:
                continue
            key = path.stem
            if not key:
                continue
            try:
                if not path.is_file():
                    continue
                st = path.stat()
            except OSError:
                continue

            age = max(0.0, wall_now - st.st_mtime)
            if age >= self._cache_ttl_seconds:
                path.unlink(missing_ok=True)
                continue

            size = int(st.st_size)
            if size <= 0:
                path.unlink(missing_ok=True)
                continue
            if size > self._max_cache_bytes:
                continue

            valid_candidates.append((st.st_mtime, st.st_mtime_ns, path, key, content_type, size))

        # Newest files win when cache_dir exceeds max_cache_bytes
        valid_candidates.sort(key=lambda item: item[0], reverse=True)

        selected: list[tuple[float, int, Path, str, str, int]] = []
        seen_keys: set[str] = set()
        planned_bytes = self._total_bytes
        for item in valid_candidates:
            mtime, mtime_ns, path, key, content_type, size = item
            if key in seen_keys or key in self._cache:
                path.unlink(missing_ok=True)
                continue
            if planned_bytes + size > self._max_cache_bytes:
                path.unlink(missing_ok=True)
                continue
            seen_keys.add(key)
            planned_bytes += size
            selected.append(item)

        # Insert oldest-to-newest so newest entries sit at the MRU end of OrderedDict
        hydrated = 0
        for mtime, mtime_ns, path, key, content_type, size in reversed(selected):
            age = max(0.0, wall_now - mtime)
            remaining_ttl = max(0.001, self._cache_ttl_seconds - age)
            etag_seed = f"{key}:{size}:{mtime_ns}".encode("utf-8")
            etag = f'"{hashlib.sha256(etag_seed).hexdigest()[:24]}"'
            self._cache[key] = _CacheEntry(
                content_type=content_type,
                converted=False,
                etag=etag,
                size=size,
                expires_at=mono_now + remaining_ttl,
                data=None,
                file_path=path,
            )
            self._total_bytes += size
            hydrated += 1

        self._disk_hydrated += hydrated
        return hydrated

    def clear_cache(self) -> None:
        for entry in self._cache.values():
            if entry.file_path is not None:
                entry.file_path.unlink(missing_ok=True)
        if self._cache_dir is not None and self._cache_dir.is_dir():
            try:
                for item in self._cache_dir.iterdir():
                    if item.is_file() and item.suffix.lower() in _DISK_CACHE_EXT_TO_CT:
                        item.unlink(missing_ok=True)
            except OSError:
                pass
        self._cache.clear()
        self._hot_ram.clear()
        self._hot_ram_bytes = 0
        self._total_bytes = 0
        self._neg_cache.clear()
        self._host_cooldowns.clear()

    def _get_host_semaphore(self, host: str) -> asyncio.Semaphore:
        key = host or ""
        sem = self._host_semaphores.get(key)
        if sem is not None:
            self._host_semaphores.move_to_end(key)
            return sem
        sem = asyncio.Semaphore(MAX_CONCURRENT_PER_HOST)
        self._host_semaphores[key] = sem
        self._host_semaphores.move_to_end(key)
        while len(self._host_semaphores) > MAX_HOST_SEMAPHORES:
            self._host_semaphores.popitem(last=False)
        return sem

    def _set_host_cooldown(self, host: str, cooldown_s: float) -> None:
        if not host:
            return
        now = self._clock()
        expired = [h for h, exp in self._host_cooldowns.items() if exp <= now]
        for h in expired:
            self._host_cooldowns.pop(h, None)
        self._host_cooldowns[host] = now + max(1.0, float(cooldown_s))
        self._host_cooldowns.move_to_end(host)
        while len(self._host_cooldowns) > MAX_HOST_SEMAPHORES:
            self._host_cooldowns.popitem(last=False)

    def _check_host_cooldown(self, host: str) -> None:
        if not host:
            return
        expires_at = self._host_cooldowns.get(host)
        if expires_at is None:
            return
        now = self._clock()
        if expires_at <= now:
            self._host_cooldowns.pop(host, None)
            return
        remaining = max(1, int(math.ceil(expires_at - now)))
        self._cooldown_skips += 1
        raise ThumbnailError(
            f"Upstream thumbnail host '{host}' is rate-limited (HTTP 429 cooldown, {remaining}s remaining).",
            status_code=502,
            upstream_status=429,
        )

    def _get_negative_cached(self, key: str) -> _NegativeCacheEntry | None:
        entry = self._neg_cache.get(key)
        if entry is None:
            return None
        if entry.expires_at <= self._clock():
            self._neg_cache.pop(key, None)
            return None
        self._neg_cache.move_to_end(key)
        return entry

    def _put_negative_cached(self, key: str, exc: ThumbnailError, ttl_seconds: float) -> None:
        if ttl_seconds <= 0.0:
            return
        now = self._clock()
        expired = [k for k, v in self._neg_cache.items() if v.expires_at <= now]
        for k in expired:
            self._neg_cache.pop(k, None)
        self._neg_cache[key] = _NegativeCacheEntry(
            message=str(exc),
            status_code=exc.status_code,
            upstream_status=exc.upstream_status,
            expires_at=now + ttl_seconds,
        )
        self._neg_cache.move_to_end(key)
        while len(self._neg_cache) > MAX_NEGATIVE_CACHE_ENTRIES:
            self._neg_cache.popitem(last=False)

    def _negative_cache_ttl_for_error(self, exc: ThumbnailError, host: str) -> float:
        if exc.status_code == 415 or exc.upstream_status in (404, 410):
            return NEGATIVE_CACHE_TTL_PERMANENT_SECONDS
        if exc.upstream_status == 429:
            cooldown_exp = self._host_cooldowns.get(host)
            if cooldown_exp is not None:
                remaining = cooldown_exp - self._clock()
                if remaining > 0.0:
                    return min(NEGATIVE_CACHE_TTL_RATE_LIMIT_SECONDS, remaining)
            return NEGATIVE_CACHE_TTL_RATE_LIMIT_SECONDS
        return 0.0

    def _evict_entry(self, key: str) -> None:
        entry = self._cache.pop(key, None)
        ram_old = self._hot_ram.pop(key, None)
        if ram_old is not None:
            self._hot_ram_bytes = max(0, self._hot_ram_bytes - len(ram_old))
        if entry is None:
            return
        self._total_bytes = max(0, self._total_bytes - entry.size)
        if entry.file_path is not None:
            entry.file_path.unlink(missing_ok=True)

    def _put_hot_ram(self, key: str, data: bytes) -> None:
        size = len(data)
        if size <= 0 or size > self._max_hot_ram_bytes:
            return
        old = self._hot_ram.pop(key, None)
        if old is not None:
            self._hot_ram_bytes = max(0, self._hot_ram_bytes - len(old))
        while self._hot_ram and (self._hot_ram_bytes + size > self._max_hot_ram_bytes):
            _, evicted = self._hot_ram.popitem(last=False)
            self._hot_ram_bytes = max(0, self._hot_ram_bytes - len(evicted))
        self._hot_ram[key] = data
        self._hot_ram.move_to_end(key)
        self._hot_ram_bytes += size

    def _prune_expired(self, now: float) -> None:
        expired = [k for k, v in self._cache.items() if v.expires_at <= now]
        for k in expired:
            self._evict_entry(k)

    def _get_cached(self, key: str) -> ThumbnailResult | None:
        now = self._clock()
        self._prune_expired(now)
        entry = self._cache.get(key)
        if entry is None:
            return None

        ram_hit = self._hot_ram.get(key)
        if ram_hit is not None:
            self._hot_ram.move_to_end(key)
            self._cache.move_to_end(key)
            return ThumbnailResult(
                data=ram_hit,
                content_type=entry.content_type,
                converted=entry.converted,
                from_cache=True,
                etag=entry.etag,
            )

        if entry.file_path is not None:
            try:
                data = entry.file_path.read_bytes()
            except OSError:
                self._evict_entry(key)
                return None
            self._put_hot_ram(key, data)
        else:
            data = entry.data
            if data is None:
                self._evict_entry(key)
                return None

        self._cache.move_to_end(key)
        return ThumbnailResult(
            data=data,
            content_type=entry.content_type,
            converted=entry.converted,
            from_cache=True,
            etag=entry.etag,
        )

    async def _get_cached_async(self, key: str) -> ThumbnailResult | None:
        """Non-blocking cache lookup: serves hot RAM inline and offloads disk reads to a worker thread."""
        now = self._clock()
        self._prune_expired(now)
        entry = self._cache.get(key)
        if entry is None:
            return None

        ram_hit = self._hot_ram.get(key)
        if ram_hit is not None:
            self._hot_ram.move_to_end(key)
            self._cache.move_to_end(key)
            return ThumbnailResult(
                data=ram_hit,
                content_type=entry.content_type,
                converted=entry.converted,
                from_cache=True,
                etag=entry.etag,
            )

        if entry.file_path is not None:
            try:
                data = await asyncio.to_thread(entry.file_path.read_bytes)
            except OSError:
                self._evict_entry(key)
                return None
            self._put_hot_ram(key, data)
        else:
            data = entry.data
            if data is None:
                self._evict_entry(key)
                return None

        self._cache.move_to_end(key)
        return ThumbnailResult(
            data=data,
            content_type=entry.content_type,
            converted=entry.converted,
            from_cache=True,
            etag=entry.etag,
        )

    def _put_cached(self, key: str, result: ThumbnailResult) -> None:
        size = len(result.data)
        if size > self._max_cache_bytes:
            return

        now = self._clock()
        self._prune_expired(now)
        if key in self._cache:
            self._evict_entry(key)

        while self._cache and (self._total_bytes + size > self._max_cache_bytes):
            oldest_key = next(iter(self._cache))
            self._evict_entry(oldest_key)

        file_path: Path | None = None
        mem_data: bytes | None = result.data
        if self._cache_dir is not None:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            ext = (
                ".jpg"
                if result.content_type == "image/jpeg"
                else (
                    ".png"
                    if result.content_type == "image/png"
                    else (".gif" if result.content_type == "image/gif" else ".webp")
                )
            )
            file_path = self._cache_dir / f"{key}{ext}"
            tmp_path = self._cache_dir / f".tmp-{key}-{os.getpid()}"
            try:
                tmp_path.write_bytes(result.data)
                os.replace(tmp_path, file_path)
                mem_data = None
            except OSError:
                tmp_path.unlink(missing_ok=True)
                file_path = None
                mem_data = result.data

        self._neg_cache.pop(key, None)
        self._cache[key] = _CacheEntry(
            content_type=result.content_type,
            converted=result.converted,
            etag=result.etag,
            size=size,
            expires_at=now + self._cache_ttl_seconds,
            data=mem_data,
            file_path=file_path,
        )
        self._cache.move_to_end(key)
        self._total_bytes += size
        self._put_hot_ram(key, result.data)

    async def fetch_thumbnail(
        self,
        url: str,
        settings: ServerSettings | None = None,
        *,
        extra_headers: dict[str, str] | None = None,
    ) -> ThumbnailResult:
        """Fetch, SSRF-validate, normalize (<=512x512 JPEG), and cache a remote cover image."""
        active_settings = settings or ServerSettings()
        rewritten = _rewrite_wikimedia_svg_url(url)
        try:
            validated = await validate_external_url_async(
                rewritten,
                allowed_domains=active_settings.allowedDomains or None,
                blocked_domains=active_settings.blockedDomains or None,
                dns_resolver=self._dns_resolver,
                resolve_dns=self._resolve_dns,
                require_https=False,
            )
        except UnsafeUrlError as exc:
            raise ThumbnailError(str(exc), status_code=400) from exc

        cache_key = hashlib.sha256(validated.encode("utf-8")).hexdigest()
        cached = await self._get_cached_async(cache_key)
        if cached is not None:
            return cached

        neg = self._get_negative_cached(cache_key)
        if neg is not None:
            self._neg_cache_hits += 1
            raise ThumbnailError(
                neg.message,
                status_code=neg.status_code,
                upstream_status=neg.upstream_status,
            )

        start_host = (urlsplit(validated).hostname or "").lower().rstrip(".")
        self._check_host_cooldown(start_host)

        existing = self._inflight.get(cache_key)
        if existing is not None:
            return await asyncio.shield(existing)

        async def _run() -> ThumbnailResult:
            try:
                raw_bytes, detected_ct = await self._download_image(
                    validated, active_settings, extra_headers=extra_headers
                )
                final_bytes, final_ct, converted = await self._normalize_image(raw_bytes, detected_ct)
            except ThumbnailError as exc:
                neg_ttl = self._negative_cache_ttl_for_error(exc, start_host)
                if neg_ttl > 0.0:
                    self._put_negative_cached(cache_key, exc, neg_ttl)
                raise
            etag = f'"{hashlib.sha256(final_bytes).hexdigest()[:24]}"'
            res = ThumbnailResult(
                data=final_bytes,
                content_type=final_ct,
                converted=converted,
                from_cache=False,
                etag=etag,
            )
            self._put_cached(cache_key, res)
            return res

        task = asyncio.create_task(_run())
        self._inflight[cache_key] = task
        try:
            return await asyncio.shield(task)
        finally:
            if self._inflight.get(cache_key) is task:
                self._inflight.pop(cache_key, None)

    async def _fetch_upstream_bytes(
        self,
        client: httpx.AsyncClient,
        url: str,
        headers: dict[str, str],
        *,
        host: str = "",
    ) -> tuple[bytes | None, str | None]:
        """Fetch a single validated hop with 1 fresh-connection retry on transient transport drops.

        Returns `(data, None)` on HTTP 200 image bytes, or `(None, redirect_location)` on 3xx.
        Wraps both `client.send()` and `resp.aiter_bytes()` so `httpx.HTTPError`/`OSError`
        never escapes as an unhandled HTTP 500.
        """
        resolved_host = host or (urlsplit(url).hostname or "").lower().rstrip(".")
        for attempt in range(2):
            attempt_headers = headers if attempt == 0 else {**headers, "Connection": "close"}
            resp: httpx.Response | None = None
            try:
                req = client.build_request("GET", url, headers=attempt_headers)
                resp = await client.send(req, stream=True)

                if resp.status_code in (301, 302, 303, 307, 308):
                    location = resp.headers.get("location")
                    if not location:
                        raise ThumbnailError(
                            "Upstream redirect missing Location header.",
                            status_code=502,
                            upstream_status=resp.status_code,
                        )
                    return None, location

                if resp.status_code == 429:
                    retry_after_raw = _parse_retry_after_seconds(resp.headers.get("retry-after"))
                    if (
                        attempt == 0
                        and retry_after_raw is not None
                        and retry_after_raw <= MAX_INLINE_RETRY_AFTER_SECONDS
                    ):
                        try:
                            await resp.aclose()
                        except (httpx.HTTPError, OSError):
                            pass
                        resp = None
                        if retry_after_raw > 0.0:
                            await asyncio.sleep(retry_after_raw)
                        continue
                    cooldown_s = (
                        max(
                            MIN_RATE_LIMIT_COOLDOWN_SECONDS,
                            min(MAX_RATE_LIMIT_COOLDOWN_SECONDS, retry_after_raw),
                        )
                        if retry_after_raw is not None
                        else DEFAULT_RATE_LIMIT_COOLDOWN_SECONDS
                    )
                    self._set_host_cooldown(resolved_host, cooldown_s)
                    raise ThumbnailError(
                        "Upstream thumbnail returned HTTP 429.",
                        status_code=502,
                        upstream_status=429,
                    )

                if resp.status_code != 200:
                    raise ThumbnailError(
                        f"Upstream thumbnail returned HTTP {resp.status_code}.",
                        status_code=502,
                        upstream_status=resp.status_code,
                    )

                raw_ct = (resp.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
                if raw_ct not in ALLOWED_IMAGE_CONTENT_TYPES and raw_ct not in _SNIFFABLE_CONTENT_TYPES:
                    raise ThumbnailError(
                        f"Unsupported thumbnail content-type '{raw_ct or 'unknown'}'.",
                        status_code=415,
                    )

                content_len_hdr = resp.headers.get("content-length")
                if content_len_hdr:
                    try:
                        declared = int(content_len_hdr)
                    except ValueError:
                        declared = 0
                    if declared > self._max_upstream_bytes:
                        raise ThumbnailError(
                            f"Thumbnail exceeds {self._max_upstream_bytes} byte limit.",
                            status_code=413,
                        )

                chunks: list[bytes] = []
                total = 0
                async for chunk in resp.aiter_bytes(chunk_size=65536):
                    total += len(chunk)
                    if total > self._max_upstream_bytes:
                        raise ThumbnailError(
                            f"Thumbnail exceeds {self._max_upstream_bytes} byte limit.",
                            status_code=413,
                        )
                    chunks.append(chunk)
                return b"".join(chunks), None
            except _TRANSIENT_THUMBNAIL_ERRORS as exc:
                if attempt == 0:
                    logger.debug(
                        "Transient thumbnail transport error (%s); retrying once with fresh connection.",
                        type(exc).__name__,
                    )
                    continue
                logger.warning(
                    "Upstream thumbnail fetch failed after retry (%s): %s",
                    type(exc).__name__,
                    exc,
                )
                raise ThumbnailError("Upstream thumbnail source is unreachable.", status_code=502) from exc
            except (httpx.HTTPError, OSError) as exc:
                logger.warning(
                    "Upstream thumbnail transport error (%s): %s",
                    type(exc).__name__,
                    exc,
                )
                raise ThumbnailError("Upstream thumbnail source is unreachable.", status_code=502) from exc
            finally:
                if resp is not None:
                    try:
                        await resp.aclose()
                    except (httpx.HTTPError, OSError):
                        pass

        raise ThumbnailError("Upstream thumbnail source is unreachable.", status_code=502)

    async def _download_image(
        self,
        start_url: str,
        settings: ServerSettings,
        *,
        extra_headers: dict[str, str] | None = None,
    ) -> tuple[bytes, str]:
        own_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(
            follow_redirects=False,
            verify=False,
            http2=False,
            timeout=httpx.Timeout(10.0, read=20.0),
        )
        req_headers = {
            "Accept": "image/jpeg,image/png,image/webp,image/gif,*/*;q=0.1",
            "User-Agent": DEFAULT_THUMBNAIL_USER_AGENT,
        }
        if extra_headers:
            for k, v in extra_headers.items():
                lk = k.lower()
                if lk == "user-agent":
                    if v:
                        req_headers["User-Agent"] = v
                elif lk in ("x-emby-token", "referer"):
                    req_headers[k] = v

        current_url = start_url
        start_parts = urlsplit(start_url)
        start_origin = (start_parts.scheme.lower(), start_parts.netloc.lower())
        try:
            for _hop in range(MAX_REDIRECTS + 1):
                current_url = _rewrite_wikimedia_svg_url(current_url)
                try:
                    await validate_external_url_async(
                        current_url,
                        allowed_domains=settings.allowedDomains or None,
                        blocked_domains=settings.blockedDomains or None,
                        dns_resolver=self._dns_resolver,
                        resolve_dns=self._resolve_dns,
                        require_https=False,
                    )
                except UnsafeUrlError as exc:
                    raise ThumbnailError(str(exc), status_code=400) from exc

                hop_parts = urlsplit(current_url)
                hop_origin = (hop_parts.scheme.lower(), hop_parts.netloc.lower())
                hop_host = (hop_parts.hostname or "").lower().rstrip(".")
                hop_headers = (
                    dict(req_headers)
                    if hop_origin == start_origin
                    else {k: v for k, v in req_headers.items() if k.lower() != "x-emby-token"}
                )

                self._check_host_cooldown(hop_host)
                host_sem = self._get_host_semaphore(hop_host)
                async with host_sem:
                    self._check_host_cooldown(hop_host)
                    data, redirect_location = await self._fetch_upstream_bytes(
                        client,
                        current_url,
                        hop_headers,
                        host=hop_host,
                    )
                if redirect_location is not None:
                    current_url = urljoin(current_url, redirect_location)
                    continue

                if not data:
                    raise ThumbnailError("Upstream returned empty thumbnail body.", status_code=502)

                detected = detect_image_magic(data)
                if detected is None or detected not in ALLOWED_IMAGE_CONTENT_TYPES:
                    raise ThumbnailError("Thumbnail payload failed image magic validation.", status_code=415)

                return data, detected

            raise ThumbnailError("Upstream thumbnail exceeded maximum redirect hops.", status_code=502)
        finally:
            if own_client:
                await client.aclose()

    def _needs_conversion(self, data: bytes, content_type: str) -> bool:
        if content_type in ("image/webp", "image/gif"):
            return True
        if len(data) > self._max_passthrough_bytes:
            return True
        dims = extract_image_dimensions(data, content_type)
        if dims is not None:
            width, height = dims
            if width > self._max_dimension or height > self._max_dimension:
                return True
        return False

    def _convert_to_jpeg_pillow(self, raw_bytes: bytes) -> bytes | None:
        """Primary in-process Pillow resizer and JPEG encoder (zero subprocess forks)."""
        try:
            from PIL import Image, ImageOps, UnidentifiedImageError  # type: ignore[import-not-found]
        except ImportError:
            return None

        Image.MAX_IMAGE_PIXELS = PILLOW_MAX_IMAGE_PIXELS
        try:
            with Image.open(io.BytesIO(raw_bytes)) as opened:
                if getattr(opened, "is_animated", False):
                    opened.seek(0)
                opened.load()
                orig_has_transparency = "transparency" in opened.info
                img = ImageOps.exif_transpose(opened)
                if img is None:
                    img = opened
                has_alpha = (
                    img.mode in ("RGBA", "LA", "PA", "RGBa", "La")
                    or (img.mode == "P" and ("transparency" in img.info or orig_has_transparency))
                )
                if has_alpha:
                    rgba = img.convert("RGBA")
                    bg = Image.new("RGBA", rgba.size, (*ALPHA_COMPOSITE_BG_RGB, 255))
                    rgb = Image.alpha_composite(bg, rgba).convert("RGB")
                else:
                    rgb = img.convert("RGB")
                rgb.thumbnail((self._max_dimension, self._max_dimension), Image.Resampling.LANCZOS)
                out = io.BytesIO()
                rgb.save(out, format="JPEG", quality=85, optimize=True)
                result = out.getvalue()
                if result.startswith(b"\xff\xd8\xff"):
                    return result
                return None
        except Image.DecompressionBombError as exc:
            raise ThumbnailError("Thumbnail image dimensions exceed safety limit.", status_code=413) from exc
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            logger.debug(
                "Pillow could not decode thumbnail payload (%s); falling back if available: %s",
                type(exc).__name__,
                exc,
            )
            return None

    async def _normalize_image(self, data: bytes, content_type: str) -> tuple[bytes, str, bool]:
        if not self._needs_conversion(data, content_type):
            return data, content_type, False

        async with self._convert_semaphore:
            converted = await asyncio.to_thread(self._convert_to_jpeg_pillow, data)
            if converted is not None:
                self._pillow_conversions += 1
                return converted, "image/jpeg", True

            if not self._ffmpeg_path:
                logger.warning(
                    "Pillow could not decode %s and ffmpeg is unavailable; serving original thumbnail.",
                    content_type,
                )
                return data, content_type, False

            converted = await self._convert_to_jpeg_ffmpeg(data)

        if converted is not None:
            self._ffmpeg_conversions += 1
            return converted, "image/jpeg", True

        # Graceful fallback when ffmpeg binary was unavailable or rejected an already-valid JPEG/PNG
        if content_type in ("image/jpeg", "image/png"):
            return data, content_type, False
        raise ThumbnailError(f"Failed to convert {content_type} thumbnail to JPEG.", status_code=415)

    async def _convert_to_jpeg_ffmpeg(self, raw_bytes: bytes) -> bytes | None:
        if not self._ffmpeg_path:
            return None
        vf = (
            f"scale='min({self._max_dimension},iw)':'min({self._max_dimension},ih)'"
            ":force_original_aspect_ratio=decrease"
        )
        cmd = [
            self._ffmpeg_path,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            "pipe:0",
            "-vf",
            vf,
            "-frames:v",
            "1",
            "-q:v",
            "4",
            "-f",
            "image2pipe",
            "-vcodec",
            "mjpeg",
            "pipe:1",
        ]
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError:
            logger.warning("Failed to spawn ffmpeg for thumbnail conversion; falling back.")
            return None

        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(input=raw_bytes),
                timeout=FFMPEG_TIMEOUT_SECONDS,
            )
        except (asyncio.TimeoutError, asyncio.CancelledError) as exc:
            proc.kill()
            await proc.wait()
            if isinstance(exc, asyncio.TimeoutError):
                raise ThumbnailError("Thumbnail conversion timed out.", status_code=504) from exc
            raise

        if proc.returncode != 0 or not stdout or not stdout.startswith(b"\xff\xd8\xff"):
            err_tail = stderr.decode("utf-8", errors="replace").strip()[-200:]
            logger.warning("ffmpeg thumbnail conversion failed (rc=%s): %s", proc.returncode, err_tail)
            return None
        return stdout
