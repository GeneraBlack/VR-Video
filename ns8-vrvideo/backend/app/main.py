from __future__ import annotations

import asyncio
import logging
import os
import time
from collections import deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urljoin

import httpx
from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse, Response, StreamingResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import MAX_SLOTS, PROTOCOL_VERSION, SERVER_VERSION
from .catalog import CatalogManager
from .models import (
    ErrorCode,
    ErrorDetail,
    ErrorEnvelope,
    Platform,
    RemoteConfigPayload,
    ServerSettings,
    utc_now_iso,
)
from .resolver import ExtractionError, MediaResolver, ResolvedStream
from .security import UnsafeUrlError, validate_external_url_async
from .store import StateStore
from .updater import YtdlpUpdater

logger = logging.getLogger(__name__)
VALID_PLATFORMS: set[str] = {"pc", "android", "ios"}
MAX_PROXY_REDIRECTS = 5
SAFE_PROXY_CONTENT_TYPES: tuple[str, ...] = (
    "video/",
    "audio/",
    "application/vnd.apple.mpegurl",
    "application/x-mpegurl",
    "application/dash+xml",
    "application/octet-stream",
)


def _error_response(status_code: int, code: ErrorCode, message: str, details: object = None) -> JSONResponse:
    envelope = ErrorEnvelope(error=ErrorDetail(code=code, message=message, details=details))
    return JSONResponse(status_code=status_code, content=envelope.model_dump(exclude_none=True))


def _sanitize_proxy_content_type(raw_ct: str | None, fallback: str) -> str:
    ct = (raw_ct or "").split(";", 1)[0].strip().lower()
    if any(ct.startswith(prefix) for prefix in SAFE_PROXY_CONTENT_TYPES):
        return ct
    fb = fallback.split(";", 1)[0].strip().lower()
    if any(fb.startswith(prefix) for prefix in SAFE_PROXY_CONTENT_TYPES):
        return fb
    return "application/octet-stream"


class SimpleRateLimiter:
    """Bounded per-IP sliding-window rate limiter for ad-hoc relay requests."""

    def __init__(self, max_requests: int = 30, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        if len(self._hits) > 2048:
            self._hits.clear()
        bucket = self._hits.setdefault(key, deque())
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True


class AppRuntime:
    """Holds mutable runtime dependencies so tests and production share identical logic."""

    def __init__(
        self,
        data_dir: Path,
        ytdlp_dir: Path,
        *,
        resolver: MediaResolver | None = None,
        updater: YtdlpUpdater | None = None,
        enable_background_tasks: bool = True,
        http_client: httpx.AsyncClient | None = None,
        relay_rate_limit_per_min: int = 30,
    ) -> None:
        self.store = StateStore(data_dir)
        self.updater = updater or YtdlpUpdater(ytdlp_dir)
        self.resolver = resolver or MediaResolver(self.updater)
        self.catalog_manager = CatalogManager(self.store, self.resolver)
        self.settings: ServerSettings = self.store.load_settings()
        self.enable_background_tasks = enable_background_tasks
        self.rate_limiter = SimpleRateLimiter(max_requests=relay_rate_limit_per_min, window_seconds=60.0)
        self._tasks: list[asyncio.Task[None]] = []
        self._external_http_client = http_client is not None
        self._http_client: httpx.AsyncClient | None = http_client
        self._last_ytdlp_version: str = self.updater.detect_version_sync()

    async def startup(self) -> None:
        self.store.ensure_dir()
        self.updater.ensure_dir()
        if self._http_client is None:
            # Never auto-follow redirects — every redirect hop is SSRF-validated manually.
            self._http_client = httpx.AsyncClient(
                follow_redirects=False,
                timeout=httpx.Timeout(20.0, read=60.0),
            )
        await self.reload_from_disk()
        if self.enable_background_tasks:
            self._tasks.append(asyncio.create_task(self._config_watch_loop(), name="config-watch"))
            self._tasks.append(asyncio.create_task(self._playlist_refresh_loop(), name="playlist-refresh"))
            self._tasks.append(asyncio.create_task(self._ytdlp_update_loop(), name="ytdlp-auto-update"))

    async def shutdown(self) -> None:
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()
        if self._http_client is not None and not self._external_http_client:
            await self._http_client.aclose()
            self._http_client = None

    async def reload_from_disk(self) -> None:
        self.settings = self.store.load_settings()
        sources = self.store.load_playlist_sources()
        self.store.has_config_changed()
        await self.catalog_manager.rebuild(self.settings, sources)

    async def _config_watch_loop(self) -> None:
        while True:
            await asyncio.sleep(5.0)
            try:
                self.updater.refresh_persisted_state()
                curr_ver = self.updater.detect_version_sync()
                if curr_ver != self._last_ytdlp_version:
                    logger.info("Detected yt-dlp upgrade (%s -> %s); clearing stream cache.", self._last_ytdlp_version, curr_ver)
                    self._last_ytdlp_version = curr_ver
                    self.resolver.clear_cache()

                if self.store.has_config_changed():
                    logger.info("Detected NS8 configuration update on disk; reloading catalog.")
                    self.resolver.clear_cache()
                    await self.reload_from_disk()
            except Exception as exc:
                logger.exception("Error reloading configuration: %s", exc)

    async def _playlist_refresh_loop(self) -> None:
        while True:
            interval_s = max(300, self.settings.playlistRefreshMinutes * 60)
            await asyncio.sleep(interval_s)
            try:
                sources = self.store.load_playlist_sources()
                await self.catalog_manager.rebuild(self.settings, sources)
            except Exception as exc:
                logger.exception("Error refreshing playlists: %s", exc)

    async def _ytdlp_update_loop(self) -> None:
        while True:
            interval_s = max(3600, self.settings.ytdlpUpdateIntervalHours * 3600)
            await asyncio.sleep(interval_s)
            if not self.settings.autoUpdateYtdlp:
                continue
            try:
                res = await self.updater.update_now()
                if res.ok and res.current_version != res.previous_version:
                    self._last_ytdlp_version = res.current_version
                    self.resolver.clear_cache()
            except Exception as exc:
                logger.exception("Scheduled yt-dlp auto-update failed: %s", exc)


async def _proxy_stream_response(
    runtime: AppRuntime,
    resolved: ResolvedStream,
    request: Request,
    *,
    platform: Platform,
    head_only: bool = False,
) -> Response:
    client = runtime._http_client
    if client is None:
        return _error_response(502, "UPSTREAM_UNAVAILABLE", "Proxy HTTP client unavailable.")

    req_headers: dict[str, str] = {"Accept-Encoding": "identity"}
    for k, v in resolved.http_headers.items():
        if k.lower() in ("user-agent", "referer", "origin"):
            req_headers[k] = v
    range_header = request.headers.get("range")
    if range_header:
        req_headers["Range"] = range_header

    method = "HEAD" if head_only else "GET"
    current_url = resolved.stream_url
    upstream_resp: httpx.Response | None = None

    # Manually follow redirects with strict per-hop SSRF & domain policy validation
    for _hop in range(MAX_PROXY_REDIRECTS + 1):
        try:
            await validate_external_url_async(
                current_url,
                allowed_domains=runtime.settings.allowedDomains or None,
                blocked_domains=runtime.settings.blockedDomains or None,
                dns_resolver=runtime.resolver._dns_resolver,
                resolve_dns=runtime.resolver._resolve_dns,
                require_https=(platform in ("android", "ios")),
            )
        except UnsafeUrlError as exc:
            return _error_response(400, "INVALID_URL", str(exc))

        try:
            upstream_req = client.build_request(method, current_url, headers=req_headers)
            upstream_resp = await client.send(upstream_req, stream=not head_only)
        except httpx.HTTPError:
            return _error_response(502, "UPSTREAM_UNAVAILABLE", "Upstream media source is unreachable.")

        if upstream_resp.status_code in (301, 302, 303, 307, 308):
            location = upstream_resp.headers.get("location")
            await upstream_resp.aclose()
            upstream_resp = None
            if not location:
                return _error_response(502, "UPSTREAM_UNAVAILABLE", "Upstream redirect missing Location header.")
            current_url = urljoin(current_url, location)
            continue
        break

    if upstream_resp is None:
        return _error_response(502, "UPSTREAM_UNAVAILABLE", "Upstream exceeded maximum redirect hops.")

    if upstream_resp.status_code not in (200, 206):
        status = upstream_resp.status_code
        await upstream_resp.aclose()
        return _error_response(502, "UPSTREAM_UNAVAILABLE", f"Upstream returned HTTP {status}.")

    safe_ct = _sanitize_proxy_content_type(upstream_resp.headers.get("content-type"), resolved.content_type)
    out_headers: dict[str, str] = {
        "Cache-Control": "no-store",
        "X-VRVideo-Media-Type": resolved.media_type,
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox",
    }
    has_encoding = bool(upstream_resp.headers.get("content-encoding"))
    for h in ("content-range", "accept-ranges"):
        val = upstream_resp.headers.get(h)
        if val:
            out_headers[h.title()] = val
    if not has_encoding:
        cl = upstream_resp.headers.get("content-length")
        if cl:
            out_headers["Content-Length"] = cl

    if head_only:
        await upstream_resp.aclose()
        return Response(status_code=upstream_resp.status_code, media_type=safe_ct, headers=out_headers)

    async def body_iter() -> AsyncIterator[bytes]:
        try:
            async for chunk in upstream_resp.aiter_bytes(chunk_size=65536):
                yield chunk
        finally:
            await upstream_resp.aclose()

    return StreamingResponse(
        body_iter(),
        status_code=upstream_resp.status_code,
        media_type=safe_ct,
        headers=out_headers,
    )


def create_app(
    *,
    data_dir: Path | None = None,
    ytdlp_dir: Path | None = None,
    resolver: MediaResolver | None = None,
    updater: YtdlpUpdater | None = None,
    enable_background_tasks: bool = True,
    http_client: httpx.AsyncClient | None = None,
    relay_rate_limit_per_min: int = 30,
) -> FastAPI:
    resolved_data = data_dir or Path(os.environ.get("VRVIDEO_DATA_DIR", "/data/state"))
    resolved_ytdlp = ytdlp_dir or Path(os.environ.get("VRVIDEO_YTDLP_DIR", "/data/ytdlp"))
    runtime = AppRuntime(
        resolved_data,
        resolved_ytdlp,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=enable_background_tasks,
        http_client=http_client,
        relay_rate_limit_per_min=relay_rate_limit_per_min,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        await runtime.startup()
        try:
            yield
        finally:
            await runtime.shutdown()

    app = FastAPI(
        title="VR-Video NS8 Media Relay",
        version=SERVER_VERSION,
        lifespan=lifespan,
    )
    app.state.runtime = runtime

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        return _error_response(400, "INVALID_URL", "Invalid or missing request parameters.")

    @app.exception_handler(StarletteHTTPException)
    async def _handle_http_exc(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code: ErrorCode = "SLOT_NOT_FOUND" if exc.status_code == 404 else "INVALID_URL"
        return _error_response(exc.status_code, code, str(exc.detail or "Request error."))

    @app.exception_handler(Exception)
    async def _handle_unhandled(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error in VR-Video backend: %s", exc)
        return _error_response(500, "INTERNAL_ERROR", "Internal server error.")

    @app.get("/api/v1/health")
    async def get_health() -> dict[str, object]:
        return {
            "status": "ok",
            "protocolVersion": PROTOCOL_VERSION,
            "serverVersion": SERVER_VERSION,
            "ytdlpVersion": runtime.updater.detect_version_sync(),
            "ytdlpLastCheckedAt": runtime.updater.last_checked_at,
            "ytdlpStatus": runtime.updater.last_status,
            "assignedSlots": runtime.catalog_manager.slot_count,
            "playlistCount": len(runtime.catalog_manager.catalog.playlists),
        }

    @app.get("/api/v1/config.json")
    async def get_config() -> JSONResponse:
        payload = RemoteConfigPayload(
            serverVersion=SERVER_VERSION,
            ytdlpVersion=runtime.updater.detect_version_sync(),
            updatedAt=utc_now_iso(),
            slotCount=MAX_SLOTS,
            notice=runtime.settings.notice[:240],
            defaults=runtime.settings.defaults,
            domainBackendOverrides=runtime.settings.domainBackendOverrides,
        )
        return JSONResponse(
            content=payload.model_dump(mode="json"),
            headers={"Cache-Control": "public, max-age=30"},
        )

    @app.get("/api/v1/catalog.json")
    async def get_catalog() -> JSONResponse:
        return JSONResponse(
            content=runtime.catalog_manager.catalog.model_dump(mode="json"),
            headers={"Cache-Control": "public, max-age=30"},
        )

    @app.api_route("/api/v1/m/{platform}/{slot}", methods=["GET", "HEAD"])
    async def resolve_slot_media(
        platform: str,
        slot: int,
        request: Request,
        mode: Literal["auto", "redirect", "proxy"] = Query(default="auto"),
    ):
        if platform not in VALID_PLATFORMS:
            return _error_response(
                400,
                "UNSUPPORTED_PLATFORM",
                f"Unsupported platform '{platform}'. Expected one of: pc, android, ios.",
            )
        if slot < 0 or slot >= MAX_SLOTS:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Slot {slot} is out of valid range 0..{MAX_SLOTS - 1}.",
                details={"slot": slot},
            )
        if mode == "proxy" and not runtime.settings.proxyMode:
            return _error_response(403, "INVALID_URL", "Stream proxy mode is disabled on this server.")

        target = runtime.catalog_manager.get_slot(slot)
        if target is None:
            return _error_response(
                404,
                "SLOT_NOT_FOUND",
                f"Slot {slot} is not assigned to any active playlist item.",
                details={"slot": slot},
            )

        typed_platform: Platform = platform  # type: ignore[assignment]
        try:
            resolved = await runtime.resolver.resolve_stream(
                target.sourceUrl,
                typed_platform,
                runtime.settings,
                audio_only=(target.mediaType == "audio"),
            )
        except UnsafeUrlError as exc:
            return _error_response(400, "INVALID_URL", str(exc))
        except ExtractionError as exc:
            return _error_response(502, "EXTRACTION_FAILED", str(exc))

        use_proxy = runtime.settings.proxyMode and mode != "redirect"
        if use_proxy:
            return await _proxy_stream_response(
                runtime,
                resolved,
                request,
                platform=typed_platform,
                head_only=(request.method == "HEAD"),
            )

        return RedirectResponse(
            url=resolved.stream_url,
            status_code=302,
            headers={
                "Cache-Control": "no-store",
                "X-VRVideo-Media-Type": resolved.media_type,
            },
        )

    @app.api_route("/api/v1/r", methods=["GET", "HEAD"])
    @app.api_route("/api/v1/r/{platform}", methods=["GET", "HEAD"])
    async def relay_adhoc_url(
        request: Request,
        platform: str = "pc",
        u: str = Query(..., min_length=1, max_length=2048),
        media: Literal["auto", "audio", "video"] = Query(default="auto"),
        mode: Literal["auto", "redirect", "proxy"] = Query(default="auto"),
    ):
        if not runtime.settings.relayEnabled:
            return _error_response(
                403,
                "INVALID_URL",
                "On-demand relay endpoint is disabled on this server.",
            )
        if mode == "proxy" and not runtime.settings.proxyMode:
            return _error_response(403, "INVALID_URL", "Stream proxy mode is disabled on this server.")
        if platform not in VALID_PLATFORMS:
            return _error_response(
                400,
                "UNSUPPORTED_PLATFORM",
                f"Unsupported platform '{platform}'. Expected one of: pc, android, ios.",
            )

        client_ip = request.client.host if request.client else "unknown"
        if not runtime.rate_limiter.allow(client_ip):
            return _error_response(429, "RATE_LIMITED", "Too many relay requests. Please try again shortly.")

        typed_platform: Platform = platform  # type: ignore[assignment]
        try:
            resolved = await runtime.resolver.resolve_stream(
                u,
                typed_platform,
                runtime.settings,
                audio_only=(media == "audio"),
            )
        except UnsafeUrlError as exc:
            return _error_response(400, "INVALID_URL", str(exc))
        except ExtractionError as exc:
            return _error_response(502, "EXTRACTION_FAILED", str(exc))

        use_proxy = runtime.settings.proxyMode and mode != "redirect"
        if use_proxy:
            return await _proxy_stream_response(
                runtime,
                resolved,
                request,
                platform=typed_platform,
                head_only=(request.method == "HEAD"),
            )

        return RedirectResponse(
            url=resolved.stream_url,
            status_code=302,
            headers={
                "Cache-Control": "no-store",
                "X-VRVideo-Media-Type": resolved.media_type,
            },
        )

    return app


app = create_app()
