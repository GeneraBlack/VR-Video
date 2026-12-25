"""Regression test suite for VR-Video v2.18.0:
1. Anonymous Jellyfin (`apiKey=""`) skips Stage-1 `/master.m3u8` (0x 401) -> Direct-Play or Stage-2 NS8 FFmpeg HLS,
   while authenticated Jellyfin (`apiKey!=""`) preserves Stage-1 `jellyfin-hls`.
2. Transparent 1x mid-stream VOD `Range` resume in `main.py` validates `206` + `Content-Range` start byte
   (and safely aborts without duplicating bytes if origin ignores `Range`).
3. Unrecoverable mid-stream drop sets `request.scope["_vrvideo_stream_aborted"] = True`, records rich `502`
   telemetry, and suppresses duplicate Uvicorn `HTTP 500 Unhandled RuntimeError` (while genuine 500s still
   record compact redacted tracebacks).
4. Rich privacy-safe Diagnostic Error Log (`telemetry.py`): full secret redaction, actionable hints,
   enriched grouped `recentErrors` + chronological `errorEvents`, and `clear_errors()` clearing both.
5. Off-loop `_config_watch_loop()` via `asyncio.to_thread`, 15s `disk_usage` caching in `collect_system_health()`,
   `Containerfile` `--timeout=20s --retries=5`, and `Status.vue` + `de`/`en` i18n diagnostic inspector guards.
"""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any, AsyncIterator
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.models import (
    PlaylistEntrySource,
    PlaylistSourceConfig,
    ServerListSourceConfig,
    ServerSettings,
)
from app.resolver import MediaResolver
from app.store import StateStore
from app.telemetry import (
    MAX_DIAGNOSTIC_DETAIL_LEN,
    MAX_DIAGNOSTIC_TRACEBACK_LEN,
    MAX_DIAGNOSTIC_URL_LEN,
    ServerTelemetry,
    TelemetryMiddleware,
    _infer_error_hint,
    _infer_platform_from_route,
    sanitize_diagnostic_text,
    sanitize_diagnostic_url,
)
from app.transcoder import TranscodeDecision
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]


class _ChunkedByteStream(httpx.AsyncByteStream):
    def __init__(self, chunks: list[bytes], *, drop_exc: Exception | None = None) -> None:
        self._chunks = chunks
        self._drop_exc = drop_exc

    async def __aiter__(self) -> AsyncIterator[bytes]:
        for ch in self._chunks:
            yield ch
        if self._drop_exc is not None:
            raise self._drop_exc

    async def aclose(self) -> None:
        return None


def test_anonymous_jellyfin_skips_stage1_hls_while_authenticated_keeps_it(tmp_path: Path) -> None:
    """Scenario 1: Anonymous Jellyfin (`apiKey=''`) skips Stage-1 `/master.m3u8` (0x 401); auth keeps Stage 1."""
    data_dir = tmp_path / "state_jf_v218"
    ytdlp_dir = tmp_path / "ytdlp_jf_v218"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
            enableMobileTranscode=True,
            maxVideoHeightMobile=720,
        )
    )
    store.save_server_list_sources(
        [
            ServerListSourceConfig(
                id="anon-jf",
                title="Public Anonymous Jellyfin",
                kind="jellyfin",
                baseUrl="https://cdn.clawsucht.eu",
                apiKey="",
                itemTypes="Movie",
                maxItems=10,
            ),
            ServerListSourceConfig(
                id="auth-jf",
                title="Private Auth Jellyfin",
                kind="jellyfin",
                baseUrl="https://private-jf.example.org",
                apiKey="SECRET_JF_KEY_218",
                itemTypes="Movie",
                maxItems=10,
            ),
        ]
    )

    mp4_bytes = b"\x00\x00\x00\x18ftypmp42" + (b"ANON_MP4_DATA___" * 64)
    seen_requests: list[tuple[str, str, str]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        token_hdr = req.headers.get("x-emby-token", "")
        seen_requests.append((req.method, url, token_hdr))

        # Anonymous public Jellyfin library listing
        if url.startswith("https://cdn.clawsucht.eu/Items"):
            return httpx.Response(
                200,
                json={
                    "Items": [
                        {
                            "Id": "anon-hevc",
                            "Name": "Anonymous HEVC MKV Movie",
                            "Type": "Movie",
                            "MediaSources": [
                                {
                                    "Id": "ms-anon-hevc",
                                    "Container": "mkv",
                                    "MediaStreams": [
                                        {"Index": 0, "Type": "Video", "Codec": "hevc", "Height": 1080},
                                        {"Index": 1, "Type": "Audio", "Codec": "ac3", "Language": "eng", "IsDefault": True},
                                    ],
                                }
                            ],
                        },
                        {
                            "Id": "anon-mp4",
                            "Name": "Anonymous Compatible MP4 Movie",
                            "Type": "Movie",
                            "MediaSources": [
                                {
                                    "Id": "ms-anon-mp4",
                                    "Container": "mp4",
                                    "MediaStreams": [
                                        {"Index": 0, "Type": "Video", "Codec": "h264", "Height": 720},
                                        {"Index": 1, "Type": "Audio", "Codec": "aac", "Language": "eng", "IsDefault": True},
                                    ],
                                }
                            ],
                        },
                    ]
                },
            )

        # Anonymous Jellyfin rejects native HLS transcoding with HTTP 401
        if url.startswith("https://cdn.clawsucht.eu/Videos/") and (
            "/master.m3u8" in url or "/main.m3u8" in url
        ):
            return httpx.Response(401, text="Unauthorized anonymous HLS transcode")

        if url.startswith("https://cdn.clawsucht.eu/Videos/anon-mp4/stream"):
            return httpx.Response(
                200,
                content=mp4_bytes,
                headers={
                    "Content-Type": "video/mp4",
                    "Content-Length": str(len(mp4_bytes)),
                    "Accept-Ranges": "bytes",
                },
            )

        # Authenticated private Jellyfin library listing
        if url.startswith("https://private-jf.example.org/Items"):
            return httpx.Response(
                200,
                json={
                    "Items": [
                        {
                            "Id": "auth-hevc",
                            "Name": "Private HEVC MKV Movie",
                            "Type": "Movie",
                            "MediaSources": [
                                {
                                    "Id": "ms-auth-hevc",
                                    "Container": "mkv",
                                    "MediaStreams": [
                                        {"Index": 0, "Type": "Video", "Codec": "hevc", "Height": 1080},
                                        {"Index": 1, "Type": "Audio", "Codec": "dts", "Language": "eng", "IsDefault": True},
                                    ],
                                }
                            ],
                        }
                    ]
                },
            )

        if url.startswith("https://private-jf.example.org/Videos/auth-hevc/master.m3u8"):
            if token_hdr != "SECRET_JF_KEY_218":
                return httpx.Response(401, text="Missing X-Emby-Token")
            return httpx.Response(
                200,
                text=(
                    "#EXTM3U\n"
                    '#EXT-X-STREAM-INF:BANDWIDTH=3500000,CODECS="avc1.424029,mp4a.40.2"\n'
                    "main.m3u8?MediaSourceId=ms-auth-hevc&VideoCodec=h264\n"
                ),
                headers={"Content-Type": "application/vnd.apple.mpegurl"},
            )

        return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )
    traefik = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net"}

    async def _fake_evaluate_mobile_stream(stream_url: str, **kwargs: Any) -> TranscodeDecision:
        if "anon-hevc" in stream_url:
            return TranscodeDecision(needs_transcode=True, reason="hevc/ac3 on android")
        return TranscodeDecision(needs_transcode=False, reason="compatible h264/aac mp4")

    ensure_hls_mock = AsyncMock(return_value=SimpleNamespace(job_key="job_anon_hevc_720p"))

    with (
        patch.object(
            app.state.runtime.transcode_manager,
            "evaluate_mobile_stream",
            side_effect=_fake_evaluate_mobile_stream,
        ),
        patch.object(
            app.state.runtime.transcode_manager,
            "ensure_hls_job",
            ensure_hls_mock,
        ),
        TestClient(app, client=("10.88.0.1", 40000)) as client,
    ):
        # Discover exact aligned slot indices from server_list_manager (each list starts on a new UI page/row)
        slots_by_title = {
            target.title: slot_idx
            for slot_idx, target in app.state.runtime.server_list_manager._slots.items()
        }
        slot_anon_hevc = slots_by_title["Anonymous HEVC MKV Movie"]
        slot_anon_mp4 = slots_by_title["Anonymous Compatible MP4 Movie"]
        slot_auth_hevc = slots_by_title["Private HEVC MKV Movie"]

        # 1. Anonymous Jellyfin MKV/HEVC on Quest/Android -> skips Stage 1 (/master.m3u8), uses Stage 2 NS8 FFmpeg HLS!
        r_anon_hevc = client.get(f"/api/v1/s/android/{slot_anon_hevc}", headers=traefik, follow_redirects=False)
        assert r_anon_hevc.status_code == 302
        assert r_anon_hevc.headers.get("x-vrvideo-transcode") == "ffmpeg-hls"
        assert r_anon_hevc.headers["location"] == "https://vrvideo.bls-isp.net/api/v1/transcode/job_anon_hevc_720p/index.m3u8"
        assert ensure_hls_mock.await_count == 1

        # 2. Anonymous Jellyfin compatible MP4 on Quest/Android -> skips Stage 1, 0% CPU direct proxy stream!
        r_anon_mp4 = client.get(f"/api/v1/s/android/{slot_anon_mp4}", headers=traefik, follow_redirects=False)
        assert r_anon_mp4.status_code == 200
        assert r_anon_mp4.content == mp4_bytes
        assert ensure_hls_mock.await_count == 1

        # Verify ZERO requests to /master.m3u8 or /main.m3u8 were ever made to anonymous cdn.clawsucht.eu!
        anon_hls_hits = [
            url for _, url, _ in seen_requests
            if url.startswith("https://cdn.clawsucht.eu/") and (".m3u8" in url)
        ]
        assert anon_hls_hits == [], f"Anonymous Jellyfin must never hit HLS transcode endpoints: {anon_hls_hits}"

        # 3. Authenticated Jellyfin MKV/HEVC on Quest/Android -> preserves Stage 1 jellyfin-hls (0% NS8 CPU)!
        r_auth_hevc = client.get(f"/api/v1/s/android/{slot_auth_hevc}", headers=traefik, follow_redirects=False)
        assert r_auth_hevc.status_code == 302
        assert r_auth_hevc.headers.get("x-vrvideo-transcode") == "jellyfin-hls"
        master_path = r_auth_hevc.headers["location"].replace("https://vrvideo.bls-isp.net", "")
        r_master = client.get(master_path, headers=traefik)
        assert r_master.status_code == 200
        assert "#EXTM3U" in r_master.text
        assert "SECRET_JF_KEY_218" not in r_master.text

        # Confirm 0 telemetry errors recorded across all 3 playbacks
        auth_hdr = {"X-VRVideo-Internal-Token": app.state.runtime.internal_token}
        tel = client.get("/api/v1/internal/telemetry", headers=auth_hdr).json()
        assert tel["recentErrors"] == []
        assert tel["errorEvents"] == []


def test_transparent_midstream_vod_range_resume_and_safety_guard(tmp_path: Path) -> None:
    """Scenario 2: Transparent 1x mid-stream VOD Range resume recovers 4096 exact bytes with 0 errors; rejects non-206."""
    data_dir = tmp_path / "state_resume"
    ytdlp_dir = tmp_path / "ytdlp_resume"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="vods",
                title="VOD Resume Test",
                entries=[
                    PlaylistEntrySource(
                        url="https://cdn.clawsucht.eu/Videos/resume-ok/movie.mp4",
                        title="Resumable VOD",
                        mediaType="video",
                    ),
                    PlaylistEntrySource(
                        url="https://cdn.clawsucht.eu/Videos/resume-bad-200/movie.mp4",
                        title="Origin Ignores Range VOD",
                        mediaType="video",
                    ),
                ],
            )
        ]
    )

    full_payload = bytes((i * 31 + 7) % 256 for i in range(4096))
    assert len(full_payload) == 4096
    resume_ok_calls: list[dict[str, str]] = []
    resume_bad_calls: list[dict[str, str]] = []

    class _ResumeTransport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            path = request.url.path
            hdrs = {k.lower(): v for k, v in request.headers.items()}

            if request.method == "HEAD":
                return httpx.Response(
                    200,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Length": str(len(full_payload)),
                        "Accept-Ranges": "bytes",
                    },
                )

            if "/resume-ok/" in path:
                resume_ok_calls.append(hdrs)
                if len(resume_ok_calls) == 1:
                    return httpx.Response(
                        200,
                        headers={
                            "Content-Type": "video/mp4",
                            "Content-Length": str(len(full_payload)),
                            "Accept-Ranges": "bytes",
                        },
                        stream=_ChunkedByteStream(
                            [full_payload[:512], full_payload[512:1024]],
                            drop_exc=httpx.RemoteProtocolError(
                                "peer closed connection without sending complete message body"
                            ),
                        ),
                    )
                # Second call MUST request Range: bytes=1024- with Connection: close
                assert hdrs.get("range") == "bytes=1024-"
                assert hdrs.get("connection") == "close"
                return httpx.Response(
                    206,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Length": str(len(full_payload) - 1024),
                        "Content-Range": f"bytes 1024-{len(full_payload) - 1}/{len(full_payload)}",
                        "Accept-Ranges": "bytes",
                    },
                    stream=_ChunkedByteStream([full_payload[1024:2560], full_payload[2560:]]),
                )

            if "/resume-bad-200/" in path:
                resume_bad_calls.append(hdrs)
                if len(resume_bad_calls) == 1:
                    return httpx.Response(
                        200,
                        headers={
                            "Content-Type": "video/mp4",
                            "Content-Length": str(len(full_payload)),
                            "Accept-Ranges": "bytes",
                        },
                        stream=_ChunkedByteStream(
                            [full_payload[:1024]],
                            drop_exc=httpx.RemoteProtocolError("upstream reset at 1024"),
                        ),
                    )
                # Broken origin ignores Range and returns 200 OK from byte 0 -> proxy MUST NOT duplicate bytes!
                return httpx.Response(
                    200,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Length": str(len(full_payload)),
                    },
                    stream=_ChunkedByteStream([full_payload]),
                )

            return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=_ResumeTransport(), follow_redirects=False)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )
    traefik = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net"}

    with TestClient(app, client=("10.88.0.1", 40000)) as client:
        auth_hdr = {"X-VRVideo-Internal-Token": app.state.runtime.internal_token}

        # Part A: Seamless mid-stream Range resume yields exact 4096 bytes & 0 errors!
        r_ok = client.get("/api/v1/m/pc/0", headers=traefik)
        assert r_ok.status_code == 200
        assert len(r_ok.content) == 4096
        assert r_ok.content == full_payload
        assert len(resume_ok_calls) == 2

        tel_ok = client.get("/api/v1/internal/telemetry", headers=auth_hdr).json()
        assert tel_ok["recentErrors"] == []
        assert tel_ok["errorEvents"] == []

        # Part B: Origin ignoring Range (returning 200 instead of 206) is rejected -> NO byte duplication!
        r_bad = client.get("/api/v1/m/pc/1", headers=traefik)
        assert r_bad.status_code == 200
        assert r_bad.content == full_payload[:1024]
        assert len(resume_bad_calls) == 2

        tel_bad = client.get("/api/v1/internal/telemetry", headers=auth_hdr).json()
        assert len(tel_bad["recentErrors"]) == 1
        err = tel_bad["recentErrors"][0]
        assert err["source"] == "stream-proxy"
        assert err["statusCode"] == 502
        assert "1024 / 4096 bytes" in err["detail"]


def test_unrecoverable_midstream_drop_suppresses_duplicate_runtime_error_500(tmp_path: Path) -> None:
    """Scenario 3: Unrecoverable abort records rich 502 and suppresses Uvicorn Content-Length RuntimeError 500."""
    data_dir = tmp_path / "state_abort"
    ytdlp_dir = tmp_path / "ytdlp_abort"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="abort-list",
                title="Abort Test",
                entries=[
                    PlaylistEntrySource(
                        url="https://cdn.clawsucht.eu/Videos/no-ranges/movie.mp4?api_key=TOPSECRET_STREAM_KEY",
                        title="No Ranges Drop",
                        mediaType="video",
                    ),
                ],
            )
        ]
    )

    class _NoRangeDropTransport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                headers={
                    "Content-Type": "video/mp4",
                    "Content-Length": "4096",
                },
                stream=_ChunkedByteStream(
                    [b"X" * 1024],
                    drop_exc=httpx.RemoteProtocolError("peer closed connection abruptly"),
                ),
            )

    mock_client = httpx.AsyncClient(transport=_NoRangeDropTransport(), follow_redirects=False)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )
    traefik = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net"}

    with TestClient(app, client=("10.88.0.1", 40000)) as client:
        r = client.get("/api/v1/m/pc/0", headers=traefik)
        assert r.status_code == 200
        assert r.content == b"X" * 1024

        auth_hdr = {"X-VRVideo-Internal-Token": app.state.runtime.internal_token}
        tel = client.get("/api/v1/internal/telemetry", headers=auth_hdr).json()
        assert len(tel["recentErrors"]) == 1
        err = tel["recentErrors"][0]
        assert err["source"] == "stream-proxy"
        assert err["statusCode"] == 502
        assert err["route"] == "/api/v1/m/pc/0"
        assert err["method"] == "GET"
        assert err["platform"] == "pc"
        assert err["errorType"] == "RemoteProtocolError"
        assert "1024 / 4096 bytes" in err["detail"]
        assert "TOPSECRET_STREAM_KEY" not in json.dumps(tel["recentErrors"])
        assert "api_key=[REDACTED]" in err["targetUrl"]
        assert "Range resume" in err["hint"] or "mid-stream" in err["hint"].lower()
        assert all(e["statusCode"] != 500 for e in tel["recentErrors"])

    # Direct ASGI verification of TelemetryMiddleware post-abort Content-Length RuntimeError suppression
    # vs genuine unhandled HTTP 500 traceback capture.
    async def _run_asgi_checks() -> None:
        telemetry = ServerTelemetry()

        async def _aborted_stream_app(scope: dict[str, Any], receive: Any, send: Any) -> None:
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"partial", "more_body": True})
            scope["_vrvideo_stream_aborted"] = True
            telemetry.record_error(
                source="stream-proxy",
                status_code=502,
                message="Mid-stream RemoteProtocolError",
                url_or_host="https://cdn.clawsucht.eu/Videos/4/stream?Static=true",
                route=scope["path"],
                method=scope["method"],
                platform="pc",
                error_type="RemoteProtocolError",
                detail="peer closed (received 1024 / 4096 bytes)",
            )
            # Simulate Uvicorn httptools throwing when Content-Length wasn't fulfilled
            raise RuntimeError("Response content shorter than Content-Length")

        mw_aborted = TelemetryMiddleware(_aborted_stream_app, telemetry)
        scope_aborted: dict[str, Any] = {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/s/pc/4",
            "headers": [],
        }

        async def _noop_receive() -> dict[str, Any]:
            return {"type": "http.request", "body": b"", "more_body": False}

        async def _noop_send(message: dict[str, Any]) -> None:
            return None

        # Must NOT raise and must NOT add a duplicate HTTP 500 Unhandled RuntimeError
        await mw_aborted(scope_aborted, _noop_receive, _noop_send)

        # Also test ExceptionGroup wrapper (Starlette/anyio TaskGroup wrapping Uvicorn's RuntimeError)
        async def _aborted_group_app(scope: dict[str, Any], receive: Any, send: Any) -> None:
            scope["_vrvideo_stream_aborted"] = True
            raise ExceptionGroup(
                "unhandled errors in a TaskGroup",
                [RuntimeError("Response content shorter than Content-Length")],
            )

        mw_group = TelemetryMiddleware(_aborted_group_app, telemetry)
        await mw_group(
            {"type": "http", "method": "GET", "path": "/api/v1/s/android/4", "headers": []},
            _noop_receive,
            _noop_send,
        )

        snap_after_abort = telemetry.snapshot(
            hls_stats={},
            vod_stats={},
            local_seg_stats={},
            radio_hub_stats={},
            dns_stats={},
            json_stats={},
            sse_clients=0,
            active_transcodes=0,
            active_program_mixers=0,
            probe_cache_entries=0,
        )
        assert len(snap_after_abort["recentErrors"]) == 1
        assert snap_after_abort["recentErrors"][0]["statusCode"] == 502
        assert all(
            "Unhandled RuntimeError" not in e["message"]
            for e in snap_after_abort["recentErrors"] + snap_after_abort["errorEvents"]
        )

        # Genuine unhandled 500 MUST still re-raise AND record compact redacted traceback!
        async def _crashing_app(scope: dict[str, Any], receive: Any, send: Any) -> None:
            raise ValueError("Unexpected failure for https://user:secretpw@origin.example/x?api_key=LEAK500")

        mw_crash = TelemetryMiddleware(_crashing_app, telemetry)
        with pytest.raises(ValueError, match="Unexpected failure"):
            await mw_crash(
                {"type": "http", "method": "GET", "path": "/api/v1/s/android/9", "headers": []},
                _noop_receive,
                _noop_send,
            )

        snap_after_crash = telemetry.snapshot(
            hls_stats={},
            vod_stats={},
            local_seg_stats={},
            radio_hub_stats={},
            dns_stats={},
            json_stats={},
            sse_clients=0,
            active_transcodes=0,
            active_program_mixers=0,
            probe_cache_entries=0,
        )
        err_500 = next((e for e in snap_after_crash["recentErrors"] if e["statusCode"] == 500), None)
        assert err_500 is not None
        assert err_500["severity"] == "critical"
        assert err_500["route"] == "/api/v1/s/android/9"
        assert err_500["method"] == "GET"
        assert err_500["platform"] == "android"
        assert err_500["errorType"] == "ValueError"
        assert err_500["traceback"] != ""
        assert "ValueError" in err_500["traceback"]
        assert "LEAK500" not in json.dumps(err_500)
        assert "secretpw" not in json.dumps(err_500)
        assert "[REDACTED]" in err_500["detail"]
        assert "***@origin.example" in err_500["detail"]
        assert "stack trace" in err_500["hint"].lower()

    asyncio.run(_run_asgi_checks())


def test_rich_diagnostic_error_log_redaction_timeline_hints_and_clear(tmp_path: Path) -> None:
    """Scenario 4: Secret redaction, actionable hints, enriched recentErrors + errorEvents, and clear_errors()."""
    # 1. URL secret redaction
    secret_jf_url = (
        "https://admin:SuperPass123@jf.example.org/Videos/abc/main.m3u8"
        "?api_key=JFKEY99&token=TOK88&password=PW77&sig=SIG66&X-Emby-Token=EMBY55&keep=ok#frag=secretfrag"
    )
    redacted_jf = sanitize_diagnostic_url(secret_jf_url)
    for leaked in ("SuperPass123", "JFKEY99", "TOK88", "PW77", "SIG66", "EMBY55", "secretfrag"):
        assert leaked not in redacted_jf, f"Secret leaked in redacted URL: {leaked}"
    assert "***@jf.example.org" in redacted_jf
    assert "api_key=[REDACTED]" in redacted_jf
    assert "token=[REDACTED]" in redacted_jf
    assert "password=[REDACTED]" in redacted_jf
    assert "sig=[REDACTED]" in redacted_jf
    assert "X-Emby-Token=[REDACTED]" in redacted_jf
    assert "keep=ok" in redacted_jf

    # Subsonic /rest/ u/t/s/p redaction
    subsonic_url = "https://music.example.org/rest/stream.view?u=alice&t=deadbeefmd5&s=salt999&p=enc:1234&id=track42&v=1.16.1"
    redacted_sub = sanitize_diagnostic_url(subsonic_url)
    for leaked in ("alice", "deadbeefmd5", "salt999", "enc:1234"):
        assert leaked not in redacted_sub
    assert "u=[REDACTED]" in redacted_sub
    assert "t=[REDACTED]" in redacted_sub
    assert "s=[REDACTED]" in redacted_sub
    assert "p=[REDACTED]" in redacted_sub
    assert "id=track42" in redacted_sub

    # Discord webhook redaction
    webhook_url = "https://discord.com/api/webhooks/123456789012345678/AbCdEfGhIjKlMnOpQrStUvWxYz"
    redacted_wh = sanitize_diagnostic_url(webhook_url)
    assert "123456789012345678" not in redacted_wh
    assert "AbCdEfGhIjKlMnOpQrStUvWxYz" not in redacted_wh
    assert "/api/webhooks/[REDACTED]" in redacted_wh

    # Text redaction & length capping
    noisy_text = (
        "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.SECRETJWT "
        "proxy=socks5://proxyuser:proxypass@10.0.0.5:1080 "
        "webhook=https://discord.com/api/v10/webhooks/999/WHSECRET "
        + ("A" * 800)
    )
    redacted_text = sanitize_diagnostic_text(noisy_text)
    for leaked in ("SECRETJWT", "proxypass", "WHSECRET"):
        assert leaked not in redacted_text
    assert len(redacted_text) <= MAX_DIAGNOSTIC_DETAIL_LEN
    assert len(sanitize_diagnostic_url("https://cdn.example.org/" + ("x" * 500))) <= MAX_DIAGNOSTIC_URL_LEN
    assert len(sanitize_diagnostic_text("L\n" * 1000, max_len=MAX_DIAGNOSTIC_TRACEBACK_LEN, preserve_newlines=True)) <= MAX_DIAGNOSTIC_TRACEBACK_LEN

    # 2. Platform inference & actionable hints (including Jellyfin 401 and resolver:youtube!)
    assert _infer_platform_from_route("/api/v1/s/pc/4") == "pc"
    assert _infer_platform_from_route("/api/v1/m/android/12") == "android"
    assert _infer_platform_from_route("/api/v1/r/ios?u=https://example.org") == "ios"
    assert _infer_platform_from_route("/api/v1/catalog.json") == ""

    jf_hint = _infer_error_hint(
        "hls-proxy", 502, 401, "Upstream HLS returned HTTP 401.", "", "https://cdn.clawsucht.eu/Videos/1/main.m3u8"
    )
    assert "jellyfin" in jf_hint.lower() and "401" in jf_hint

    yt_hint = _infer_error_hint(
        "resolver:youtube", 502, 0, "Sign in to confirm you're not a bot", "", "https://youtube.com/watch?v=123"
    )
    assert "cookies" in yt_hint.lower() or "anti-bot" in yt_hint.lower()

    # 3. Enriched recentErrors (19-key schema) + chronological errorEvents (17-key schema) + E2E clear
    t_wall = [1_750_000_000.0]
    tel = ServerTelemetry(wall_clock=lambda: t_wall[0])
    tel.record_error(
        source="hls-proxy",
        status_code=502,
        upstream_status=401,
        message="Upstream HLS returned HTTP 401.",
        url_or_host=secret_jf_url,
        route="/api/v1/hls/tok1.m3u8",
        method="GET",
        platform="android",
        error_type="UpstreamHttpError",
        detail="Upstream returned HTTP 401 with token=DETAILSECRET",
        duration_ms=42.34,
    )
    t_wall[0] += 5.0
    tel.record_error(
        source="hls-proxy",
        status_code=502,
        upstream_status=401,
        message="Upstream HLS returned HTTP 401.",
        url_or_host=secret_jf_url,
        route="/api/v1/hls/tok1.m3u8",
        method="GET",
        platform="android",
        error_type="UpstreamHttpError",
        detail="Upstream returned HTTP 401 (2nd hit)",
        duration_ms=51.2,
    )
    t_wall[0] += 5.0
    tel.record_error(
        source="resolver:youtube",
        status_code=502,
        upstream_status=0,
        message="Media extraction timed out.",
        url_or_host="https://www.youtube.com/watch?v=abc123&api_key=YTSECRET",
        route="/api/v1/r/pc",
        method="GET",
        platform="pc",
        error_type="ExtractionError",
        detail="yt-dlp timed out after 45s",
    )

    snap = tel.snapshot(
        hls_stats={},
        vod_stats={},
        local_seg_stats={},
        radio_hub_stats={},
        dns_stats={},
        json_stats={},
        sse_clients=0,
        active_transcodes=0,
        active_program_mixers=0,
        probe_cache_entries=0,
    )
    expected_group_keys = {
        "id", "severity", "source", "statusCode", "upstreamStatus", "host", "targetUrl",
        "method", "route", "platform", "durationMs", "errorType", "message", "detail",
        "traceback", "hint", "count", "firstSeenUnix", "lastSeenUnix",
    }
    expected_event_keys = {
        "id", "severity", "source", "statusCode", "upstreamStatus", "host", "targetUrl",
        "method", "route", "platform", "durationMs", "errorType", "message", "detail",
        "traceback", "hint", "timestampUnix",
    }
    assert len(snap["recentErrors"]) == 2
    assert len(snap["errorEvents"]) == 3
    for grp in snap["recentErrors"]:
        assert set(grp.keys()) == expected_group_keys
    for ev in snap["errorEvents"]:
        assert set(ev.keys()) == expected_event_keys

    # Newest-first ordering on chronological errorEvents
    assert snap["errorEvents"][0]["timestampUnix"] >= snap["errorEvents"][1]["timestampUnix"]
    assert snap["errorEvents"][1]["timestampUnix"] >= snap["errorEvents"][2]["timestampUnix"]
    assert snap["errorEvents"][0]["source"] == "resolver:youtube"
    assert "DETAILSECRET" not in json.dumps(snap["errorEvents"])
    assert "YTSECRET" not in json.dumps(snap["recentErrors"])

    hls_grp = next(g for g in snap["recentErrors"] if g["source"] == "hls-proxy")
    assert hls_grp["count"] == 2
    assert hls_grp["upstreamStatus"] == 401
    assert hls_grp["firstSeenUnix"] == 1_750_000_000
    assert hls_grp["lastSeenUnix"] == 1_750_000_005

    # E2E clear via POST /api/v1/internal/cache {"action":"clear","scope":"errors"} clears BOTH!
    data_dir = tmp_path / "state_clear"
    ytdlp_dir = tmp_path / "ytdlp_clear"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(publishRadioCatalog=False, enableCrossPlatformPrewarm=False))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )
    with TestClient(app, client=("10.88.0.1", 40000)) as client:
        app.state.runtime.telemetry.record_error(
            source="hls-proxy",
            status_code=502,
            upstream_status=401,
            message="Test error",
            url_or_host="https://cdn.example.org/Videos/1/main.m3u8?api_key=CLEARKEY",
            route="/api/v1/hls/abc.m3u8",
            method="GET",
        )
        auth_hdr = {"X-VRVideo-Internal-Token": app.state.runtime.internal_token}
        before = client.get("/api/v1/internal/telemetry", headers=auth_hdr).json()
        assert len(before["recentErrors"]) == 1
        assert len(before["errorEvents"]) == 1
        assert "CLEARKEY" not in json.dumps(before)

        clr = client.post(
            "/api/v1/internal/cache",
            json={"action": "clear", "scope": "errors"},
            headers=auth_hdr,
        )
        assert clr.status_code == 200
        assert clr.json()["ok"] is True
        assert clr.json()["cleared"]["errors"] == 1

        after = client.get("/api/v1/internal/telemetry", headers=auth_hdr).json()
        assert after["recentErrors"] == []
        assert after["errorEvents"] == []


def test_offloop_config_watcher_disk_cache_containerfile_and_ui_guards(tmp_path: Path) -> None:
    """Scenario 5: Off-loop _config_watch_loop, 15s disk_usage cache, Containerfile, and Status.vue/i18n guards."""
    # Part A: _config_watch_loop() offloads disk checks via asyncio.to_thread
    data_dir = tmp_path / "state_watch"
    ytdlp_dir = tmp_path / "ytdlp_watch"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(publishRadioCatalog=False, enableCrossPlatformPrewarm=False))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )
    runtime = app.state.runtime

    async def _run_watch_check() -> None:
        to_thread_calls: list[str] = []
        disk_ops: list[str] = []
        sleep_count = {"n": 0}

        async def _fake_sleep(_delay: float) -> None:
            sleep_count["n"] += 1
            if sleep_count["n"] >= 2:
                raise asyncio.CancelledError()

        async def _spy_to_thread(func: Any, *args: Any, **kwargs: Any) -> Any:
            to_thread_calls.append(getattr(func, "__name__", str(func)))
            return func(*args, **kwargs)

        with (
            patch("app.main.asyncio.sleep", side_effect=_fake_sleep),
            patch("app.main.asyncio.to_thread", side_effect=_spy_to_thread),
            patch.object(runtime.updater, "refresh_persisted_state", side_effect=lambda: disk_ops.append("refresh")),
            patch.object(
                runtime.updater,
                "detect_version_sync",
                side_effect=lambda: (disk_ops.append("detect"), runtime._last_ytdlp_version)[1],
            ),
            patch.object(runtime.store, "has_config_changed", side_effect=lambda: (disk_ops.append("cfg"), False)[1]),
        ):
            with pytest.raises(asyncio.CancelledError):
                await runtime._config_watch_loop()

        assert len(to_thread_calls) == 1
        assert to_thread_calls[0] == "_poll_disk_state"
        assert disk_ops == ["refresh", "detect", "cfg"]

    asyncio.run(_run_watch_check())

    # Part B: collect_system_health() caches shutil.disk_usage() for 15 seconds
    t_mono = [100.0]
    tel = ServerTelemetry(clock=lambda: t_mono[0])
    fake_du = SimpleNamespace(total=640 * 1024 * 1024, used=12 * 1024 * 1024, free=628 * 1024 * 1024)
    du_calls = {"n": 0}

    def _spy_disk_usage(_path: str) -> Any:
        du_calls["n"] += 1
        return fake_du

    with patch("app.telemetry.shutil.disk_usage", side_effect=_spy_disk_usage):
        h1 = tel.collect_system_health(tmp_dir=tmp_path)
        t_mono[0] = 105.0
        h2 = tel.collect_system_health(tmp_dir=tmp_path)
        t_mono[0] = 114.9
        h3 = tel.collect_system_health(tmp_dir=tmp_path)
        assert du_calls["n"] == 1
        assert h1["tmpUsedBytes"] == h2["tmpUsedBytes"] == h3["tmpUsedBytes"] == 12 * 1024 * 1024

        # Advance past 15s TTL -> recomputes disk_usage once
        t_mono[0] = 115.1
        h4 = tel.collect_system_health(tmp_dir=tmp_path)
        assert du_calls["n"] == 2
        assert h4["tmpTotalBytes"] == 640 * 1024 * 1024

    # Part C: Containerfile HEALTHCHECK guard
    containerfile = (REPO_ROOT / "ns8-vrvideo" / "backend" / "Containerfile").read_text(encoding="utf-8")
    assert "HEALTHCHECK" in containerfile
    assert "--timeout=20s" in containerfile
    assert "--retries=5" in containerfile

    # Part D: Status.vue + de/en translation.json diagnostic error log inspector guards
    status_vue = (REPO_ROOT / "ns8-vrvideo" / "ui" / "src" / "views" / "Status.vue").read_text(encoding="utf-8")
    assert "createSuccessNotificationForApp" not in status_vue
    for required_symbol in (
        "telemetryErrorView",
        "telemetryErrorEvents",
        "telemetryErrorFilterPills",
        "telemetryErrorSearch",
        "toggleTelemetryError",
        "copyTelemetryErrorsMarkdown",
        "exportTelemetryErrorsJson",
        "clearTelemetryErrors",
        "tel_err_view_grouped",
        "tel_err_view_timeline",
        "tel_err_field_hint",
        "tel_err_field_traceback",
        "upstreamStatus",
    ):
        assert required_symbol in status_vue, f"Missing {required_symbol} in Status.vue"

    de_json = json.loads(
        (REPO_ROOT / "ns8-vrvideo" / "ui" / "public" / "i18n" / "de" / "translation.json").read_text(encoding="utf-8")
    )
    en_json = json.loads(
        (REPO_ROOT / "ns8-vrvideo" / "ui" / "public" / "i18n" / "en" / "translation.json").read_text(encoding="utf-8")
    )
    de_status_keys = set(de_json["status"].keys())
    en_status_keys = set(en_json["status"].keys())
    assert de_status_keys == en_status_keys
    used_err_keys = set(re.findall(r"status\.(tel_err_[a-z0-9_]+)", status_vue))
    assert len(used_err_keys) >= 25
    assert used_err_keys.issubset(de_status_keys)
    assert used_err_keys.issubset(en_status_keys)
