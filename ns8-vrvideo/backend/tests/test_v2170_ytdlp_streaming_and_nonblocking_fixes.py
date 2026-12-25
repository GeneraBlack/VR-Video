"""Regression test suite for VR-Video v2.17.0:
- Zero-timeout yt-dlp pipeline (timeout retry, no negative caching of timeouts,
  single-extraction multi-platform fan-out + URL coalescing, RAM-disk site mirror & XDG_CACHE_HOME)
- Bulletproof streaming & thumbnail proxy (http2=False, read>=180s, mid-stream error resilience, 1x retry)
- Non-blocking CatalogSourceValidator off-loop flush (asyncio.to_thread + orjson + gzip level 3)
- Containerfile, requirements.txt, and adaptive Status.vue polling guards
"""
from __future__ import annotations

import asyncio
import gzip
import json
import shutil
import struct
import time
from pathlib import Path
from typing import AsyncIterator
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.catalog_validator import (
    VALIDATION_CACHE_FILENAME,
    CatalogSourceValidator,
    SourceValidationRecord,
    _write_validation_cache_atomic,
)
from app.main import create_app
from app.models import PlaylistEntrySource, PlaylistSourceConfig, ServerSettings
from app.resolver import (
    ExtractionError,
    MediaResolver,
    _is_cacheable_negative_error,
)
from app.store import StateStore
from app.thumbnails import ThumbnailError, ThumbnailProxy
from app.transcoder import TranscodeManager
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]


def _make_minimal_jpeg(width: int = 128, height: int = 128, pad_bytes: int = 32) -> bytes:
    sof0_payload = struct.pack(">BHHBBBB", 8, height, width, 1, 1, 0x11, 0)
    sof0 = b"\xff\xc0" + struct.pack(">H", len(sof0_payload) + 2) + sof0_payload
    return (
        b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        + sof0
        + (b"\x00" * pad_bytes)
        + b"\xff\xd9"
    )


def _sample_multi_platform_info(url: str = "https://www.youtube.com/watch?v=fanout12345") -> dict:
    return {
        "id": "fanout12345",
        "title": "Multi-Platform Fanout Demo",
        "webpage_url": url,
        "is_live": False,
        "url": "https://cdn.example.org/video/1080p.mp4",
        "ext": "mp4",
        "vcodec": "avc1.640028",
        "acodec": "mp4a.40.2",
        "height": 1080,
        "formats": [
            {
                "format_id": "22",
                "url": "https://cdn.example.org/video/720p.mp4",
                "ext": "mp4",
                "vcodec": "avc1.64001f",
                "acodec": "mp4a.40.2",
                "height": 720,
                "fps": 30,
                "tbr": 2200,
                "protocol": "https",
            },
            {
                "format_id": "137+140",
                "url": "https://cdn.example.org/video/1080p.mp4",
                "ext": "mp4",
                "vcodec": "avc1.640028",
                "acodec": "mp4a.40.2",
                "height": 1080,
                "fps": 60,
                "tbr": 4800,
                "protocol": "https",
            },
            {
                "format_id": "140",
                "url": "https://cdn.example.org/audio/128k.m4a",
                "ext": "m4a",
                "vcodec": "none",
                "acodec": "mp4a.40.2",
                "abr": 128,
                "protocol": "https",
            },
        ],
    }


def test_ytdlp_timeout_retry_and_no_negative_caching_of_timeouts(tmp_path: Path) -> None:
    """Scenario 1: Transient yt-dlp timeout retries once (45s -> 35s) and is NEVER negatively cached."""
    assert _is_cacheable_negative_error(ExtractionError("Media extraction timed out.")) is False
    assert _is_cacheable_negative_error(ExtractionError("Failed to launch yt-dlp")) is False
    assert _is_cacheable_negative_error(ExtractionError("HTTP Error 503: Service Unavailable")) is False
    assert _is_cacheable_negative_error(ExtractionError("HTTP Error 429: Too Many Requests")) is False
    assert _is_cacheable_negative_error(ExtractionError("ERROR: Private video")) is True
    assert _is_cacheable_negative_error(ExtractionError("HTTP Error 404: Not Found")) is True
    assert _is_cacheable_negative_error(ExtractionError("Video unavailable (geo-blocked)")) is True

    now = [1000.0]
    updater = YtdlpUpdater(tmp_path / "ytdlp")
    resolver = MediaResolver(
        updater,
        resolve_dns=False,
        negative_cache_ttl_seconds=30.0,
        clock=lambda: now[0],
    )
    settings = ServerSettings()

    async def _run() -> None:
        # Part A: Attempt 1 times out (45s), attempt 2 retries (35s) and succeeds.
        retry_calls: list[tuple[list[str], float]] = []
        url_ok = "https://www.tiktok.com/@creator/video/7400000000000000001"

        async def _flaky_run_json(args: list[str], *, timeout_s: float, settings: ServerSettings) -> dict:
            retry_calls.append((list(args), timeout_s))
            if len(retry_calls) == 1:
                raise ExtractionError("Media extraction timed out.")
            return {
                "title": "TikTok Clip",
                "url": "https://cdn.example.org/tiktok/clip.mp4",
                "ext": "mp4",
                "vcodec": "avc1.64001f",
                "acodec": "mp4a.40.2",
                "is_live": False,
            }

        with patch.object(resolver, "_run_ytdlp_json", side_effect=_flaky_run_json):
            resolved = await resolver.resolve_stream(url_ok, "pc", settings)

        assert resolved.stream_url == "https://cdn.example.org/tiktok/clip.mp4"
        assert len(retry_calls) == 2
        assert retry_calls[0][1] == 45.0
        assert retry_calls[1][1] == 35.0
        # Verify --retries 2 and --fragment-retries 2 are passed alongside --socket-timeout 15
        first_args = retry_calls[0][0]
        assert "--retries" in first_args and first_args[first_args.index("--retries") + 1] == "2"
        assert (
            "--fragment-retries" in first_args
            and first_args[first_args.index("--fragment-retries") + 1] == "2"
        )
        assert "--socket-timeout" in first_args and first_args[first_args.index("--socket-timeout") + 1] == "15"
        assert resolver.negative_cache_stats()["entries"] == 0

        # Part B: Both attempts time out -> must raise ExtractionError AND NOT negatively cache!
        timeout_calls = {"n": 0}
        url_slow = "https://youtu.be/slowtimeout1"

        async def _always_timeout(args: list[str], *, timeout_s: float, settings: ServerSettings) -> dict:
            timeout_calls["n"] += 1
            raise ExtractionError("Media extraction timed out.")

        with patch.object(resolver, "_run_ytdlp_json", side_effect=_always_timeout):
            with pytest.raises(ExtractionError, match="timed out"):
                await resolver.resolve_stream(url_slow, "pc", settings)
            assert timeout_calls["n"] == 2
            assert resolver.negative_cache_stats()["entries"] == 0

            # Immediate follow-up MUST retry extraction (not blocked by negative cache)
            with pytest.raises(ExtractionError, match="timed out"):
                await resolver.resolve_stream(url_slow, "pc", settings)
            assert timeout_calls["n"] == 4
            assert resolver.negative_cache_hits == 0

        # Part C: Deterministic permanent error ("Private video") IS negatively cached.
        perm_calls = {"n": 0}
        url_private = "https://www.youtube.com/watch?v=private9999"

        async def _permanent_private(args: list[str], *, timeout_s: float, settings: ServerSettings) -> dict:
            perm_calls["n"] += 1
            raise ExtractionError("ERROR: Private video. Sign in if you've been granted access.")

        with patch.object(resolver, "_run_ytdlp_json", side_effect=_permanent_private):
            with pytest.raises(ExtractionError, match="Private video"):
                await resolver.resolve_stream(url_private, "pc", settings)
            assert perm_calls["n"] == 1
            assert resolver.negative_cache_stats()["entries"] == 1

            # Follow-up hits negative cache -> 0 extra yt-dlp calls
            with pytest.raises(ExtractionError, match="Private video"):
                await resolver.resolve_stream(url_private, "pc", settings)
            assert perm_calls["n"] == 1
            assert resolver.negative_cache_hits == 1

    asyncio.run(_run())


def test_single_extraction_multi_platform_fanout_and_concurrent_coalescing(tmp_path: Path) -> None:
    """Scenario 2: 1 yt-dlp extraction warms pc/android/ios/audio and coalesces concurrent requests."""
    updater = YtdlpUpdater(tmp_path / "ytdlp")
    resolver = MediaResolver(updater, resolve_dns=False)
    settings = ServerSettings(maxVideoHeightPc=1080, maxVideoHeightMobile=720)

    async def _run() -> None:
        # Part A: Sequential pc -> android -> ios -> audio uses ONLY 1 yt-dlp call
        url_seq = "https://www.youtube.com/watch?v=fanout12345"
        seq_calls = {"n": 0}

        async def _fake_run_seq(args: list[str], *, timeout_s: float, settings: ServerSettings) -> dict:
            seq_calls["n"] += 1
            return _sample_multi_platform_info(url_seq)

        with patch.object(resolver, "_run_ytdlp_json", side_effect=_fake_run_seq):
            pc_res = await resolver.resolve_stream(url_seq, "pc", settings)
            assert seq_calls["n"] == 1
            assert pc_res.stream_url == "https://cdn.example.org/video/1080p.mp4"
            assert resolver.has_fresh_cache(url_seq, "android", audio_only=False) is True
            assert resolver.has_fresh_cache(url_seq, "ios", audio_only=False) is True
            assert resolver.has_fresh_cache(url_seq, "pc", audio_only=True) is True

            android_res = await resolver.resolve_stream(url_seq, "android", settings)
            ios_res = await resolver.resolve_stream(url_seq, "ios", settings)
            audio_res = await resolver.resolve_stream(url_seq, "pc", settings, audio_only=True)

        assert seq_calls["n"] == 1, "Sibling android/ios/audio requests must hit fan-out cache with 0 extra yt-dlp calls"
        assert android_res.from_cache is True
        assert android_res.stream_url == "https://cdn.example.org/video/720p.mp4"
        assert ios_res.from_cache is True
        assert ios_res.stream_url == "https://cdn.example.org/video/720p.mp4"
        assert audio_res.from_cache is True
        assert audio_res.stream_url == "https://cdn.example.org/audio/128k.m4a"
        assert audio_res.media_type == "audio"

        # Part B: Simultaneous pc + android + ios requests coalesce onto 1 extraction
        url_conc = "https://www.youtube.com/watch?v=coalesce999"
        conc_calls = {"n": 0}

        async def _fake_run_conc(args: list[str], *, timeout_s: float, settings: ServerSettings) -> dict:
            conc_calls["n"] += 1
            await asyncio.sleep(0.05)
            return _sample_multi_platform_info(url_conc)

        with patch.object(resolver, "_run_ytdlp_json", side_effect=_fake_run_conc):
            r_pc, r_and, r_ios = await asyncio.gather(
                resolver.resolve_stream(url_conc, "pc", settings),
                resolver.resolve_stream(url_conc, "android", settings),
                resolver.resolve_stream(url_conc, "ios", settings),
            )

        assert conc_calls["n"] == 1, "Concurrent cross-platform requests must coalesce onto 1 yt-dlp extraction"
        assert r_pc.stream_url == "https://cdn.example.org/video/1080p.mp4"
        assert r_and.stream_url == "https://cdn.example.org/video/720p.mp4"
        assert r_ios.stream_url == "https://cdn.example.org/video/720p.mp4"

    asyncio.run(_run())


def test_updater_ram_disk_site_mirror_and_xdg_cache_home(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Scenario 3: YtdlpUpdater mirrors site/yt_dlp to RAM target and uses it + /tmp/ytdlp-cache."""
    ytdlp_dir = tmp_path / "disk_ytdlp"
    site_pkg = ytdlp_dir / "site" / "yt_dlp"
    site_pkg.mkdir(parents=True, exist_ok=True)
    (site_pkg / "__init__.py").write_text("# stub\n", encoding="utf-8")
    (site_pkg / "version.py").write_text("__version__ = '2026.05.01'\n", encoding="utf-8")

    updater = YtdlpUpdater(ytdlp_dir)
    ram_target = tmp_path / "ram_root" / "vrvideo-ytdlp-site"

    # Low free space (<150 MB) fails open cleanly and falls back to disk site_dir
    DiskUsage = shutil.disk_usage(tmp_path).__class__
    with patch("app.updater.shutil.disk_usage", return_value=DiskUsage(total=500_000_000, used=450_000_000, free=50_000_000)):
        assert updater.sync_site_to_ram_cache(ram_root=ram_target) is None
    assert updater._ram_site_dir is None

    # Normal free space mirrors atomically into ram_target
    mirrored = updater.sync_site_to_ram_cache(ram_root=ram_target)
    assert mirrored == ram_target
    assert (ram_target / "yt_dlp" / "version.py").is_file()
    assert updater._ram_site_dir == ram_target

    # build_ytdlp_command prefers RAM mirror for PYTHONPATH and rewrites legacy /data/ytdlp/.cache
    monkeypatch.setenv("XDG_CACHE_HOME", "/data/ytdlp/.cache")
    monkeypatch.delenv("PYTHONPATH", raising=False)
    cmd, env = updater.build_ytdlp_command(["--version"])
    assert "-m" in cmd and "yt_dlp" in cmd
    assert env["PYTHONPATH"] == str(ram_target)
    assert str(updater.site_dir) not in env["PYTHONPATH"]
    assert env["XDG_CACHE_HOME"] == "/tmp/ytdlp-cache"

    # Re-syncing after a site update atomically refreshes the RAM mirror
    (site_pkg / "version.py").write_text("__version__ = '2026.06.01'\n", encoding="utf-8")
    refreshed = updater.sync_site_to_ram_cache()
    assert refreshed == ram_target
    assert "2026.06.01" in (ram_target / "yt_dlp" / "version.py").read_text(encoding="utf-8")


def test_streaming_body_iter_and_thumbnails_midstream_resilience_and_http_client_config(
    tmp_path: Path,
) -> None:
    """Scenario 4: http2=False, read>=180s, safe mid-stream body_iter handling, thumbnail 1x retry & 502."""
    # Part A: Verify default AppRuntime._http_client has http2=False and read >= 180.0
    data_dir_cfg = tmp_path / "state_cfg"
    ytdlp_dir_cfg = tmp_path / "ytdlp_cfg"
    app_cfg = create_app(
        data_dir=data_dir_cfg,
        ytdlp_dir=ytdlp_dir_cfg,
        enable_background_tasks=False,
    )
    with TestClient(app_cfg, client=("10.88.0.1", 40000)):
        client_obj = app_cfg.state.runtime._http_client
        assert client_obj is not None
        assert client_obj.timeout.read is not None and client_obj.timeout.read >= 180.0
        pool = client_obj._transport._pool
        assert getattr(pool, "_http2", None) is False
        assert getattr(pool, "_max_connections", 0) == 300
        assert getattr(pool, "_max_keepalive_connections", 0) == 100

    # Part B: Mid-stream ReadTimeout & RemoteProtocolError inside main.py body_iter()
    data_dir = tmp_path / "state_stream"
    ytdlp_dir = tmp_path / "ytdlp_stream"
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
                title="VODs",
                entries=[
                    PlaylistEntrySource(
                        url="https://cdn.example.org/movies/paused_timeout.mp4",
                        title="Paused Timeout Movie",
                        mediaType="video",
                    ),
                    PlaylistEntrySource(
                        url="https://cdn.example.org/movies/proto_drop.mp4",
                        title="Proto Drop Movie",
                        mediaType="video",
                    ),
                ],
            )
        ]
    )

    class _DroppingByteStream(httpx.AsyncByteStream):
        def __init__(self, first_chunk: bytes, exc: Exception) -> None:
            self._first_chunk = first_chunk
            self._exc = exc

        async def __aiter__(self) -> AsyncIterator[bytes]:
            yield self._first_chunk
            raise self._exc

        async def aclose(self) -> None:
            return None

    class _DroppingStreamTransport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            path = request.url.path
            if path.endswith("paused_timeout.mp4"):
                return httpx.Response(
                    200,
                    headers={"Content-Type": "video/mp4"},
                    stream=_DroppingByteStream(
                        b"MP4_PARTIAL_1" + (b"\x01" * 131072),
                        httpx.ReadTimeout("Simulated 180s pause timeout"),
                    ),
                )
            if path.endswith("proto_drop.mp4"):
                return httpx.Response(
                    200,
                    headers={"Content-Type": "video/mp4"},
                    stream=_DroppingByteStream(
                        b"MP4_PARTIAL_2" + (b"\x02" * 131072),
                        httpx.RemoteProtocolError("peer closed connection without sending complete message body"),
                    ),
                )
            return httpx.Response(404)

    mock_stream_client = httpx.AsyncClient(transport=_DroppingStreamTransport(), follow_redirects=False)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_stream_client,
    )
    traefik = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net"}

    with TestClient(app, client=("10.88.0.1", 40000), raise_server_exceptions=True) as client:
        r_timeout = client.get("/api/v1/m/pc/0", headers=traefik)
        assert r_timeout.status_code == 200
        assert r_timeout.content.startswith(b"MP4_PARTIAL_1")

        r_proto = client.get("/api/v1/m/pc/1", headers=traefik)
        assert r_proto.status_code == 200
        assert r_proto.content.startswith(b"MP4_PARTIAL_2")

        auth = {"X-VRVideo-Internal-Token": app.state.runtime.internal_token}
        tel = client.get("/api/v1/internal/telemetry", headers=auth).json()
        stream_errs = [e for e in tel.get("recentErrors", []) if e.get("source") == "stream-proxy"]
        assert len(stream_errs) >= 2
        messages = " ".join(str(e.get("message") or "") for e in stream_errs)
        assert "ReadTimeout" in messages
        assert "RemoteProtocolError" in messages
        assert all(e.get("statusCode") == 502 for e in stream_errs)

    # Part C: thumbnails.py mid-stream RemoteProtocolError -> 1x fresh-connection retry -> 200 OK; double fail -> 502
    async def _run_thumbs() -> None:
        valid_jpeg = _make_minimal_jpeg(256, 256)
        seen_headers: list[dict[str, str]] = []
        fail_counts = {"retry_ok": 0, "always_fail": 0}

        class _OkByteStream(httpx.AsyncByteStream):
            def __init__(self, payload: bytes) -> None:
                self._payload = payload

            async def __aiter__(self) -> AsyncIterator[bytes]:
                yield self._payload[:32]
                yield self._payload[32:]

            async def aclose(self) -> None:
                return None

        class _ThumbTransport(httpx.AsyncBaseTransport):
            async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
                seen_headers.append({k.lower(): v for k, v in request.headers.items()})
                if request.url.path == "/retry-ok.jpg":
                    fail_counts["retry_ok"] += 1
                    if fail_counts["retry_ok"] == 1:
                        return httpx.Response(
                            200,
                            headers={"Content-Type": "image/jpeg"},
                            stream=_DroppingByteStream(
                                valid_jpeg[:16],
                                httpx.RemoteProtocolError("Simulated HTTP/2 stream reset"),
                            ),
                        )
                    return httpx.Response(
                        200,
                        headers={"Content-Type": "image/jpeg"},
                        stream=_OkByteStream(valid_jpeg),
                    )
                if request.url.path == "/always-fail.jpg":
                    fail_counts["always_fail"] += 1
                    return httpx.Response(
                        200,
                        headers={"Content-Type": "image/jpeg"},
                        stream=_DroppingByteStream(
                            b"\xff\xd8\xff",
                            httpx.ReadTimeout("Simulated CDN read timeout"),
                        ),
                    )
                return httpx.Response(404)

        thumb_client = httpx.AsyncClient(transport=_ThumbTransport(), follow_redirects=False)
        proxy = ThumbnailProxy(
            http_client=thumb_client,
            dns_resolver=lambda _: ["93.184.216.34"],
            ffmpeg_path=None,
        )
        try:
            # 1. Transient mid-stream RemoteProtocolError on attempt 1 -> retries with Connection: close -> 200 OK
            thumb_res = await proxy.fetch_thumbnail("https://img.example.org/retry-ok.jpg")
            assert thumb_res.data == valid_jpeg
            assert thumb_res.content_type == "image/jpeg"
            assert thumb_res.from_cache is False
            assert fail_counts["retry_ok"] == 2
            assert seen_headers[1].get("connection") == "close"

            # 2. Both attempts fail mid-stream -> clean ThumbnailError(status_code=502), NEVER HTTP 500
            with pytest.raises(ThumbnailError) as exc_info:
                await proxy.fetch_thumbnail("https://img.example.org/always-fail.jpg")
            assert exc_info.value.status_code == 502
            assert fail_counts["always_fail"] == 2
        finally:
            await thumb_client.aclose()

    asyncio.run(_run_thumbs())


def test_catalog_validator_flush_to_disk_async_offloop_orjson_and_barrier(tmp_path: Path) -> None:
    """Scenario 5: flush_to_disk_async() writes gzipped orjson off-loop without stalling event loop."""
    store = StateStore(tmp_path / "val_state")
    updater = YtdlpUpdater(tmp_path / "val_ytdlp")
    resolver = MediaResolver(updater, resolve_dns=False)
    tc = TranscodeManager(work_dir=tmp_path / "val_tc", ffprobe_path="ffprobe", ffmpeg_path="ffmpeg")
    now = 1_750_000_000.0
    validator = CatalogSourceValidator(
        store,
        resolver,
        tc,
        check_delay_seconds=0.0,
        clock=lambda: now,
    )

    for idx in range(500):
        passed = (idx % 5) != 0
        validator._set_record(
            f"key-{idx:04d}",
            SourceValidationRecord(
                status="passed" if passed else "failed",
                checked_at=now - idx,
                has_video=True,
                has_audio=passed,
                video_codec="h264",
                audio_codec="aac" if passed else "",
                reason="" if passed else "missing audio stream",
            ),
        )
    validator._dirty_count = 500

    async def _run() -> None:
        orig_persist = validator._persist_snapshot_blocking
        write_calls = {"n": 0}
        write_started = asyncio.Event()
        loop = asyncio.get_running_loop()

        def _slow_persist(cache_path: Path, records_snapshot: dict, saved_at_unix: float) -> None:
            write_calls["n"] += 1
            loop.call_soon_threadsafe(write_started.set)
            time.sleep(0.15)
            orig_persist(cache_path, records_snapshot, saved_at_unix)

        ticks = 0
        max_gap = 0.0
        stop_ticker = False

        async def _ticker() -> None:
            nonlocal ticks, max_gap
            last = time.monotonic()
            while not stop_ticker:
                await asyncio.sleep(0.01)
                cur = time.monotonic()
                gap = cur - last
                if gap > max_gap:
                    max_gap = gap
                last = cur
                ticks += 1

        with patch.object(validator, "_persist_snapshot_blocking", side_effect=_slow_persist):
            ticker_task = asyncio.create_task(_ticker())
            flush1 = asyncio.create_task(validator.flush_to_disk_async(force=False))
            await write_started.wait()
            # While flush1 is actively mid-write in worker thread (dirty_count already 0),
            # a second flush_to_disk_async(force=False) must wait as a barrier until the write completes!
            barrier_start = time.monotonic()
            res2 = await validator.flush_to_disk_async(force=False)
            barrier_elapsed = time.monotonic() - barrier_start
            res1 = await flush1
            stop_ticker = True
            await ticker_task

        assert res1 is True
        assert res2 is False
        assert write_calls["n"] == 1
        assert barrier_elapsed >= 0.08, "Concurrent flush_to_disk_async must wait for in-flight disk write"
        assert ticks >= 5, f"Event loop should remain responsive during off-loop flush (ticks={ticks})"
        assert max_gap < 0.12, f"Event loop blocked too long during off-loop flush (max_gap={max_gap:.3f}s)"

        # Verify gzipped JSON output is valid and round-trips via load_from_disk()
        cache_path = store.data_dir / VALIDATION_CACHE_FILENAME
        assert cache_path.is_file()
        with gzip.open(cache_path, "rb") as gz:
            parsed = json.loads(gz.read().decode("utf-8"))
        assert len(parsed["records"]) == 500

        validator2 = CatalogSourceValidator(store, resolver, tc, clock=lambda: now)
        restored = validator2.load_from_disk()
        assert restored == 500
        rec_pass = validator2._records.get("key-0001")
        rec_fail = validator2._records.get("key-0000")
        assert rec_pass is not None and rec_pass.status == "passed" and rec_pass.audio_codec == "aac"
        assert rec_fail is not None and rec_fail.status == "failed" and rec_fail.reason == "missing audio stream"

        # Verify atomic writer supports both orjson and stdlib json fallback cleanly
        fallback_path = tmp_path / "fallback_val.json.gz"
        with patch("app.catalog_validator._orjson", None):
            _write_validation_cache_atomic(fallback_path, {"version": 1, "records": {"k": {"s": 1}}})
        with gzip.open(fallback_path, "rb") as gz_fb:
            assert json.loads(gz_fb.read().decode("utf-8"))["records"]["k"]["s"] == 1

    asyncio.run(_run())


def test_containerfile_requirements_and_status_vue_guards() -> None:
    """Scenario 6: Static guards for curl-cffi, XDG_CACHE_HOME=/tmp, HEALTHCHECK 10s, adaptive Status.vue."""
    reqs = (REPO_ROOT / "ns8-vrvideo" / "backend" / "requirements.txt").read_text(encoding="utf-8")
    assert "curl-cffi>=0.7.0,<1.0.0" in reqs
    assert "httpx[http2]>=" in reqs
    assert "h2>=" in reqs
    assert "orjson>=" in reqs
    assert "yt-dlp[default]>=" in reqs

    containerfile = (REPO_ROOT / "ns8-vrvideo" / "backend" / "Containerfile").read_text(encoding="utf-8")
    assert "XDG_CACHE_HOME=/tmp/ytdlp-cache" in containerfile
    assert "XDG_CACHE_HOME=/data/ytdlp/.cache" not in containerfile
    assert "HEALTHCHECK" in containerfile and "--timeout=20s" in containerfile and "--retries=5" in containerfile
    assert "--loop" in containerfile and "uvloop" in containerfile
    assert "--http" in containerfile and "httptools" in containerfile

    status_vue = (REPO_ROOT / "ns8-vrvideo" / "ui" / "src" / "views" / "Status.vue").read_text(encoding="utf-8")
    assert "validatorRefreshTickCount" in status_vue
    assert 'this.validatorEffectiveState === "running"' in status_vue
    assert "this.validatorRefreshTickCount >= 6" in status_vue
