"""Phase 1 tests: Event-Autopilot (scheduler), Internal Cache Inspector/Clear & Prometheus /metrics."""
from __future__ import annotations

import asyncio
import json
import socket
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import uvicorn
from fastapi.testclient import TestClient

from app.catalog_validator import ValidationTarget, compute_validation_key
from app.main import create_app
from app.models import ServerSettings
from app.radio import RADIO_DIRECTORY_CACHE_FILENAME
from app.resolver import MediaResolver, ResolvedStream
from app.scheduler import ScheduleEntry
from app.server_lists import SERVER_LISTS_CACHE_FILENAME
from app.store import StateStore
from app.updater import YtdlpUpdater


class _StubResolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        return ResolvedStream(
            stream_url=f"https://cdn.example.com/{platform}/resolved.mp4",
            media_type="audio" if audio_only else "video",
            content_type="audio/mpeg" if audio_only else "video/mp4",
            is_live=False,
            title="Stub Stream",
            expires_at=time.monotonic() + 300,
            http_headers={},
        )


def _make_app(tmp_path: Path, *, settings: ServerSettings | None = None):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    if settings is not None:
        StateStore(data_dir).save_settings(settings)
    updater = YtdlpUpdater(ytdlp_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_StubResolver(updater),
        updater=updater,
        enable_background_tasks=False,
    )
    return app, data_dir


def test_schedule_entry_backwards_compat_and_autopilot_execution(tmp_path: Path) -> None:
    app, data_dir = _make_app(tmp_path)
    runtime = app.state.runtime

    # Legacy schedules.json without autopilot fields still loads cleanly
    legacy_payload = {
        "version": 1,
        "schedules": [
            {
                "id": "legacy-1",
                "name": "Legacy Morning",
                "enabled": True,
                "dayOfWeek": "*",
                "startTime": "08:00",
                "roomId": 0,
                "sourceUrl": "https://cdn.example.com/morning.mp4",
            }
        ],
    }
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "schedules.json").write_text(json.dumps(legacy_payload), encoding="utf-8")
    runtime.scheduler.load()
    loaded = runtime.scheduler.list_schedules()
    assert len(loaded) == 1
    assert loaded[0]["venueMode"] == ""
    assert loaded[0]["lightshowPreset"] == ""
    assert loaded[0]["broadcastText"] == ""

    with TestClient(app) as client:
        auth = {"X-VRVideo-Internal-Token": runtime.internal_token}
        # Upsert an Event-Autopilot schedule via internal API
        r_sched = client.post(
            "/api/v1/internal/schedules",
            headers=auth,
            json={
                "id": "rave-night",
                "name": "Friday Rave",
                "enabled": True,
                "dayOfWeek": 4,  # Friday
                "startTime": "22:00",
                "roomId": 1,
                "sourceUrl": "https://cdn.example.com/rave.m3u8",
                "title": "Main Stage Set",
                "mediaType": "live",
                "enableEventSync": True,
                "venueMode": "club",
                "lightshowPreset": "rave",
                "brandColorA": "#ff00aa",
                "brandColorB": "#00e5ff",
                "eventTitle": "Neon Friday",
                "eventTicker": "Live DJ Set Until 02:00 UTC",
                "broadcastText": "Welcome to Neon Friday!",
            },
        )
        assert r_sched.status_code == 200
        saved = r_sched.json()["schedule"]
        assert saved["venueMode"] == "club"
        assert saved["brandColorA"] == "#FF00AA"
        assert saved["lightshowPreset"] == "rave"

        # Invalid hex color in ScheduleEntry rejected with 400
        r_bad_hex = client.post(
            "/api/v1/internal/schedules",
            headers=auth,
            json={
                "name": "Bad Hex",
                "startTime": "23:00",
                "roomId": 1,
                "sourceUrl": "https://cdn.example.com/x.mp4",
                "brandColorA": "not-a-color",
            },
        )
        assert r_bad_hex.status_code == 400

    # Subscribe to SSE on room 1 and fire deterministic tick_once at Friday 22:00 UTC
    async def _verify_autopilot_and_sse() -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        sock.listen(128)
        sock.setblocking(False)
        port = sock.getsockname()[1]
        config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
        server = uvicorn.Server(config)
        srv_task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            for _ in range(50):
                if server.started:
                    break
                await asyncio.sleep(0.02)

            async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", timeout=5.0) as aclient:
                async with aclient.stream("GET", "/api/v1/rooms/1/events") as stream:
                    lines_iter = stream.aiter_lines()
                    assert await asyncio.wait_for(anext(lines_iter), timeout=2.0) == "event: state"
                    _ = await asyncio.wait_for(anext(lines_iter), timeout=2.0)

                    friday_22 = datetime(2026, 12, 18, 22, 0, tzinfo=timezone.utc)
                    assert friday_22.weekday() == 4
                    tick_res = runtime.scheduler.tick_once(
                        friday_22,
                        settings=runtime.settings,
                        room_manager=runtime.room_manager,
                        on_scheduled_event=runtime.handle_scheduled_event,
                    )
                    assert len(tick_res["scheduledTriggered"]) == 1
                    assert tick_res["scheduledTriggered"][0]["rooms"] == [1]

                    # Room 1 state reflects all autopilot fields atomically
                    st = runtime.get_room_state(1, mark_polled=False)
                    assert st["venueMode"] == "club"
                    assert st["lightshowPreset"] == "rave"
                    assert st["brandColorA"] == "#FF00AA"
                    assert st["brandColorB"] == "#00E5FF"
                    assert st["eventTitle"] == "Neon Friday"
                    assert st["eventTicker"] == "Live DJ Set Until 02:00 UTC"
                    assert st["roomBroadcastText"] == "Welcome to Neon Friday!"
                    assert st["roomBroadcastSeq"] == 1
                    assert st["items"][0]["title"] == "Main Stage Set"

                    # SSE subscriber received the autopilot state broadcast
                    got_autopilot_sse = False
                    for _ in range(8):
                        line = await asyncio.wait_for(anext(lines_iter), timeout=2.0)
                        if line.startswith("data: ") and "Neon Friday" in line:
                            got_autopilot_sse = True
                            break
                    assert got_autopilot_sse is True
        finally:
            server.should_exit = True
            await asyncio.wait_for(srv_task, timeout=5.0)
            sock.close()

    asyncio.run(_verify_autopilot_and_sse())


def test_internal_cache_inspector_and_scoped_clear(tmp_path: Path) -> None:
    app, data_dir = _make_app(tmp_path)
    runtime = app.state.runtime

    with TestClient(app) as client:
        # Strictly guarded by X-VRVideo-Internal-Token
        assert client.get("/api/v1/internal/cache").status_code == 403
        assert client.post("/api/v1/internal/cache", json={"action": "status"}).status_code == 403
        assert client.get("/api/v1/internal/cache", headers={"X-VRVideo-Internal-Token": "wrong"}).status_code == 403

        auth = {"X-VRVideo-Internal-Token": runtime.internal_token}

        # Populate transcode, resolver, radio, server-lists, validator caches + settings.json
        tc_job_dir = runtime.transcode_manager.work_dir / "job-test-1"
        tc_job_dir.mkdir(parents=True, exist_ok=True)
        (tc_job_dir / "seg0.ts").write_bytes(b"T" * 1024)
        (tc_job_dir / "index.m3u8").write_text("#EXTM3U\n", encoding="utf-8")

        runtime.resolver._cache[("https://cdn.example.com/v1.mp4", "pc", False)] = ResolvedStream(
            stream_url="https://cdn.example.com/v1.mp4",
            media_type="video",
            content_type="video/mp4",
            is_live=False,
            title="Cached",
            expires_at=time.monotonic() + 300,
            http_headers={},
        )
        (data_dir / RADIO_DIRECTORY_CACHE_FILENAME).write_bytes(b"R" * 512)
        (data_dir / SERVER_LISTS_CACHE_FILENAME).write_bytes(b"S" * 256)
        val_url = "https://cdn.example.com/val.mp4"
        val_key = compute_validation_key(val_url)
        runtime.catalog_validator.sync_catalog(
            [ValidationTarget(key=val_key, url=val_url, title="Val", list_id="demo", media_type="video", source_kind="manual")]
        )
        runtime.catalog_validator.record_live_outcome(val_url, ok=True)
        runtime.catalog_validator.flush_to_disk(force=True)
        runtime.store.save_settings(runtime.settings)

        # GET status reports exact byte & file counts
        r_status = client.get("/api/v1/internal/cache", headers=auth)
        assert r_status.status_code == 200
        st = r_status.json()
        assert st["ok"] is True
        assert st["action"] == "status"
        assert st["scope"] == "status"
        assert st["transcodeBytes"] >= 1024
        assert st["transcodeFiles"] >= 2
        assert st["resolverEntries"] == 1
        assert st["radioCacheBytes"] == 512
        assert st["serverListsBytes"] == 256
        assert st["validatorCacheBytes"] > 0
        assert st["totalBytes"] == (
            st["transcodeBytes"]
            + st["radioCacheBytes"]
            + st["serverListsBytes"]
            + st["validatorCacheBytes"]
        )
        val_bytes_before = st["validatorCacheBytes"]

        # Scoped clear: transcode only -> leaves resolver & validator untouched
        r_clr_tc = client.post(
            "/api/v1/internal/cache",
            headers=auth,
            json={"action": "clear", "scope": "transcode"},
        )
        assert r_clr_tc.status_code == 200
        d_tc = r_clr_tc.json()
        assert d_tc["action"] == "clear"
        assert d_tc["scope"] == "transcode"
        assert d_tc["transcodeBytes"] == 0
        assert d_tc["transcodeFiles"] == 0
        assert d_tc["cleared"]["transcodeFiles"] >= 2
        assert d_tc["cleared"]["transcodeBytes"] >= 1024
        assert d_tc["resolverEntries"] == 1
        assert d_tc["validatorCacheBytes"] == val_bytes_before

        # Scoped clear: resolver only -> clears resolver, keeps validator
        r_clr_res = client.post(
            "/api/v1/internal/cache",
            headers=auth,
            json={"action": "clear", "scope": "resolver"},
        )
        assert r_clr_res.status_code == 200
        d_res = r_clr_res.json()
        assert d_res["resolverEntries"] == 0
        assert d_res["cleared"]["resolverEntries"] == 1
        assert d_res["validatorCacheBytes"] == val_bytes_before

        # Scoped clear: all_non_validator -> clears runtime caches but NEVER validator cache or settings.json
        (tc_job_dir).mkdir(parents=True, exist_ok=True)
        (tc_job_dir / "seg1.ts").write_bytes(b"Z" * 128)
        r_clr_all = client.post(
            "/api/v1/internal/cache",
            headers=auth,
            json={"action": "clear", "scope": "all_non_validator"},
        )
        assert r_clr_all.status_code == 200
        d_all = r_clr_all.json()
        assert d_all["transcodeBytes"] == 0
        assert d_all["radioCacheBytes"] == 0
        assert d_all["serverListsBytes"] == 0
        assert d_all["validatorCacheBytes"] == val_bytes_before
        assert runtime.catalog_validator._cache_file_path().is_file()
        assert runtime.store.settings_path.is_file()


def test_internal_prometheus_metrics_endpoint(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path)
    runtime = app.state.runtime

    with TestClient(app) as client:
        assert client.get("/api/v1/internal/metrics").status_code == 403
        assert client.get("/api/v1/internal/metrics", headers={"X-VRVideo-Internal-Token": "bad"}).status_code == 403

        # Seed room, validator, and analytics data
        client.post("/api/v1/rooms/0/enqueue", json={"url": "https://cdn.example.com/a.mp4", "title": "A"})
        u1 = "https://cdn.example.com/m1.mp4"
        u2 = "https://cdn.example.com/m2.mp4"
        runtime.catalog_validator.sync_catalog(
            [
                ValidationTarget(key=compute_validation_key(u1), url=u1, title="M1", list_id="l", media_type="video", source_kind="manual"),
                ValidationTarget(key=compute_validation_key(u2), url=u2, title="M2", list_id="l", media_type="video", source_kind="manual"),
            ]
        )
        runtime.catalog_validator.record_live_outcome(u1, ok=True)
        runtime.catalog_validator.record_live_outcome(u2, ok=False, reason="HTTP 404")
        runtime.analytics.record_resolve(source="direct", cache_hit=False)
        runtime.analytics.record_resolve(source="direct", cache_hit=True)

        auth = {"X-VRVideo-Internal-Token": runtime.internal_token}
        r_metrics = client.get("/api/v1/internal/metrics", headers=auth)
        assert r_metrics.status_code == 200
        assert r_metrics.headers["content-type"].startswith("text/plain")
        assert "version=0.0.4" in r_metrics.headers["content-type"]

        body = r_metrics.text
        expected_lines = [
            "vrvideo_rooms_active 1",
            "vrvideo_transcodes_active 0",
            "vrvideo_validator_checked 2",
            "vrvideo_validator_passed 1",
            "vrvideo_validator_failed 1",
            "vrvideo_validator_restarts_total 0",
            "vrvideo_analytics_resolves_total 2",
            "vrvideo_analytics_cache_hits_total 1",
        ]
        for line in expected_lines:
            assert line in body, f"Missing metric line '{line}' in:\n{body}"
        for metric_name in (
            "vrvideo_rooms_active",
            "vrvideo_transcodes_active",
            "vrvideo_validator_checked",
            "vrvideo_validator_passed",
            "vrvideo_validator_failed",
            "vrvideo_validator_restarts_total",
            "vrvideo_analytics_resolves_total",
            "vrvideo_analytics_cache_hits_total",
        ):
            assert f"# HELP {metric_name} " in body
            assert f"# TYPE {metric_name} " in body
