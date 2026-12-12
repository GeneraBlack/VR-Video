from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse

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
from .security import UnsafeUrlError
from .store import StateStore
from .updater import YtdlpUpdater

logger = logging.getLogger(__name__)
VALID_PLATFORMS: set[str] = {"pc", "android", "ios"}


def _error_response(status_code: int, code: ErrorCode, message: str, details: object = None) -> JSONResponse:
    envelope = ErrorEnvelope(error=ErrorDetail(code=code, message=message, details=details))
    return JSONResponse(status_code=status_code, content=envelope.model_dump(exclude_none=True))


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
    ) -> None:
        self.store = StateStore(data_dir)
        self.updater = updater or YtdlpUpdater(ytdlp_dir)
        self.resolver = resolver or MediaResolver(self.updater)
        self.catalog_manager = CatalogManager(self.store, self.resolver)
        self.settings: ServerSettings = self.store.load_settings()
        self.enable_background_tasks = enable_background_tasks
        self._tasks: list[asyncio.Task[None]] = []
        self._http_client: httpx.AsyncClient | None = None

    async def startup(self) -> None:
        self._http_client = httpx.AsyncClient(follow_redirects=True, timeout=httpx.Timeout(20.0, read=60.0))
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
        if self._http_client is not None:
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
                    self.resolver.clear_cache()
            except Exception as exc:
                logger.exception("Scheduled yt-dlp auto-update failed: %s", exc)


async def _proxy_stream_response(
    client: httpx.AsyncClient,
    resolved: ResolvedStream,
    request: Request,
) -> StreamingResponse | JSONResponse:
    req_headers: dict[str, str] = {}
    for k, v in resolved.http_headers.items():
        if k.lower() in ("user-agent", "referer", "origin"):
            req_headers[k] = v
    range_header = request.headers.get("range")
    if range_header:
        req_headers["Range"] = range_header

    try:
        upstream_req = client.build_request("GET", resolved.stream_url, headers=req_headers)
        upstream_resp = await client.send(upstream_req, stream=True)
    except httpx.HTTPError as exc:
        return _error_response(502, "UPSTREAM_UNAVAILABLE", f"Upstream media unreachable: {exc}")

    if upstream_resp.status_code >= 400:
        await upstream_resp.aclose()
        return _error_response(
            502,
            "UPSTREAM_UNAVAILABLE",
            f"Upstream returned HTTP {upstream_resp.status_code}.",
        )

    out_headers: dict[str, str] = {
        "Cache-Control": "no-store",
        "X-VRVideo-Media-Type": resolved.media_type,
    }
    for h in ("content-length", "content-range", "accept-ranges", "content-type"):
        val = upstream_resp.headers.get(h)
        if val:
            out_headers[h.title()] = val

    async def body_iter() -> AsyncIterator[bytes]:
        try:
            async for chunk in upstream_resp.aiter_bytes(chunk_size=65536):
                yield chunk
        finally:
            await upstream_resp.aclose()

    return StreamingResponse(
        body_iter(),
        status_code=upstream_resp.status_code,
        media_type=upstream_resp.headers.get("content-type", resolved.content_type),
        headers=out_headers,
    )


def create_app(
    *,
    data_dir: Path | None = None,
    ytdlp_dir: Path | None = None,
    resolver: MediaResolver | None = None,
    updater: YtdlpUpdater | None = None,
    enable_background_tasks: bool = True,
) -> FastAPI:
    resolved_data = data_dir or Path(os.environ.get("VRVIDEO_DATA_DIR", "/data/state"))
    resolved_ytdlp = ytdlp_dir or Path(os.environ.get("VRVIDEO_YTDLP_DIR", "/data/ytdlp"))
    runtime = AppRuntime(
        resolved_data,
        resolved_ytdlp,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=enable_background_tasks,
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
            notice=runtime.settings.notice,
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

    @app.get("/api/v1/m/{platform}/{slot}")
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

        use_proxy = (mode == "proxy") or (mode == "auto" and runtime.settings.proxyMode)
        if use_proxy and runtime._http_client is not None:
            return await _proxy_stream_response(runtime._http_client, resolved, request)

        return RedirectResponse(
            url=resolved.stream_url,
            status_code=302,
            headers={
                "Cache-Control": "no-store",
                "X-VRVideo-Media-Type": resolved.media_type,
            },
        )

    @app.get("/api/v1/r")
    @app.get("/api/v1/r/{platform}")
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
        if platform not in VALID_PLATFORMS:
            return _error_response(
                400,
                "UNSUPPORTED_PLATFORM",
                f"Unsupported platform '{platform}'. Expected one of: pc, android, ios.",
            )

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

        use_proxy = (mode == "proxy") or (mode == "auto" and runtime.settings.proxyMode)
        if use_proxy and runtime._http_client is not None:
            return await _proxy_stream_response(runtime._http_client, resolved, request)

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
