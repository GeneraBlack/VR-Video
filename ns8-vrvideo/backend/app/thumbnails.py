from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import shutil
import struct
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit

import httpx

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
FFMPEG_TIMEOUT_SECONDS = 12.0

ALLOWED_IMAGE_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "image/jpeg",
        "image/png",
        "image/webp",
    }
)

_JPEG_SOF_MARKERS: frozenset[int] = frozenset(
    {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
)
_TRANSIENT_THUMBNAIL_ERRORS: tuple[type[BaseException], ...] = (
    httpx.RemoteProtocolError,
    httpx.ReadError,
    httpx.ReadTimeout,
    httpx.ConnectError,
)


class ThumbnailError(RuntimeError):
    """Raised when fetching, validating, or converting a thumbnail fails."""

    def __init__(self, message: str, *, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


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


def detect_image_magic(data: bytes) -> str | None:
    """Verify magic header bytes so non-image payloads cannot spoof Content-Type."""
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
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

        if self._cache_dir is not None:
            self._cache_dir.mkdir(parents=True, exist_ok=True)

    def set_http_client(self, client: httpx.AsyncClient | None) -> None:
        self._http_client = client

    @property
    def cache_bytes(self) -> int:
        return self._total_bytes

    @property
    def cache_entries(self) -> int:
        return len(self._cache)

    def clear_cache(self) -> None:
        for entry in self._cache.values():
            if entry.file_path is not None:
                entry.file_path.unlink(missing_ok=True)
        self._cache.clear()
        self._hot_ram.clear()
        self._hot_ram_bytes = 0
        self._total_bytes = 0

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
            ext = ".jpg" if result.content_type == "image/jpeg" else (".png" if result.content_type == "image/png" else ".webp")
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
        try:
            validated = await validate_external_url_async(
                url,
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

        existing = self._inflight.get(cache_key)
        if existing is not None:
            return await asyncio.shield(existing)

        async def _run() -> ThumbnailResult:
            raw_bytes, detected_ct = await self._download_image(
                validated, active_settings, extra_headers=extra_headers
            )
            final_bytes, final_ct, converted = await self._normalize_image(raw_bytes, detected_ct)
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
    ) -> tuple[bytes | None, str | None]:
        """Fetch a single validated hop with 1 fresh-connection retry on transient transport drops.

        Returns `(data, None)` on HTTP 200 image bytes, or `(None, redirect_location)` on 3xx.
        Wraps both `client.send()` and `resp.aiter_bytes()` so `httpx.HTTPError`/`OSError`
        never escapes as an unhandled HTTP 500.
        """
        for attempt in range(2):
            attempt_headers = headers if attempt == 0 else {**headers, "Connection": "close"}
            resp: httpx.Response | None = None
            try:
                req = client.build_request("GET", url, headers=attempt_headers)
                resp = await client.send(req, stream=True)

                if resp.status_code in (301, 302, 303, 307, 308):
                    location = resp.headers.get("location")
                    if not location:
                        raise ThumbnailError("Upstream redirect missing Location header.", status_code=502)
                    return None, location

                if resp.status_code != 200:
                    raise ThumbnailError(
                        f"Upstream thumbnail returned HTTP {resp.status_code}.",
                        status_code=502,
                    )

                raw_ct = (resp.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
                if raw_ct not in ALLOWED_IMAGE_CONTENT_TYPES:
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
        req_headers = {"Accept": "image/jpeg,image/png,image/webp,*/*;q=0.1"}
        if extra_headers:
            for k, v in extra_headers.items():
                if k.lower() in ("x-emby-token", "user-agent", "referer"):
                    req_headers[k] = v

        current_url = start_url
        start_parts = urlsplit(start_url)
        start_origin = (start_parts.scheme.lower(), start_parts.netloc.lower())
        try:
            for _hop in range(MAX_REDIRECTS + 1):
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
                hop_headers = (
                    dict(req_headers)
                    if hop_origin == start_origin
                    else {k: v for k, v in req_headers.items() if k.lower() != "x-emby-token"}
                )

                data, redirect_location = await self._fetch_upstream_bytes(
                    client,
                    current_url,
                    hop_headers,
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
        if content_type == "image/webp":
            return True
        if len(data) > self._max_passthrough_bytes:
            return True
        dims = extract_image_dimensions(data, content_type)
        if dims is not None:
            width, height = dims
            if width > self._max_dimension or height > self._max_dimension:
                return True
        return False

    async def _normalize_image(self, data: bytes, content_type: str) -> tuple[bytes, str, bool]:
        if not self._needs_conversion(data, content_type):
            return data, content_type, False

        if not self._ffmpeg_path:
            logger.warning("ffmpeg not available; serving original %s thumbnail without conversion.", content_type)
            return data, content_type, False

        async with self._convert_semaphore:
            converted = await self._convert_to_jpeg_ffmpeg(data)

        if converted is not None:
            return converted, "image/jpeg", True

        # Graceful fallback when ffmpeg binary was unavailable or rejected an already-valid JPEG/PNG
        if content_type in ("image/jpeg", "image/png"):
            return data, content_type, False
        raise ThumbnailError("Failed to convert WebP thumbnail to JPEG.", status_code=415)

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
