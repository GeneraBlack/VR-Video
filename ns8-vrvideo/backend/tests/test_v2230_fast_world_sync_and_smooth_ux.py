"""Comprehensive tests for Fast World Sync & Smooth UX (Adaptive Short Long-Polling,
metaRevs, /api/v1/bootstrap.json, 2-segment HLS prefetch, pre-end prewarm, and Web-Remote Live-Sync)."""
from __future__ import annotations

import asyncio
import gzip
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.models import ServerSettings
from app.portal_html import PORTAL_HTML
from app.rooms import RoomManager
from app.store import StateStore


def _make_app(tmp_path: Path, *, enable_room_long_poll: bool = True, long_poll_seconds: float = 1.5):
    data_dir = tmp_path / "data"
    ytdlp_dir = tmp_path / "ytdlp"
    data_dir.mkdir(parents=True, exist_ok=True)
    ytdlp_dir.mkdir(parents=True, exist_ok=True)
    store = StateStore(data_dir)
    settings = store.load_settings()
    settings.roomLongPollSeconds = long_poll_seconds
    settings.enableWebRemoteRooms = True
    store.save_settings(settings)
    return create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        enable_background_tasks=False,
        enable_room_long_poll=enable_room_long_poll,
    )


def test_meta_revs_and_bootstrap_endpoints(tmp_path: Path) -> None:
    app = _make_app(tmp_path, enable_room_long_poll=False)
    with TestClient(app) as client:
        cfg_resp = client.get("/api/v1/config.json")
        assert cfg_resp.status_code == 200
        cfg = cfg_resp.json()
        assert cfg["protocolVersion"] == 1
        assert isinstance(cfg["configRev"], int) and cfg["configRev"] > 0

        st_resp = client.get("/api/v1/rooms/0/state.json?peek=true")
        assert st_resp.status_code == 200
        st = st_resp.json()
        assert "metaRevs" in st
        assert st["metaRevs"]["configRev"] == cfg["configRev"]
        assert isinstance(st["metaRevs"]["catalogRev"], int)
        assert isinstance(st["metaRevs"]["serverListsRev"], int)
        assert isinstance(st["metaRevs"]["moderationRev"], int)

        boot_resp = client.get(
            "/api/v1/bootstrap.json",
            headers={"Accept-Encoding": "gzip"},
        )
        assert boot_resp.status_code == 200
        etag = boot_resp.headers.get("etag")
        assert etag
        boot = boot_resp.json()
        assert boot["protocolVersion"] == 1
        assert boot["config"]["configRev"] == cfg["configRev"]
        assert boot["catalog"]["protocolVersion"] == 1
        assert boot["serverListsIndex"]["protocolVersion"] == 1

        # ETag 304 Not Modified works cleanly
        not_mod = client.get("/api/v1/bootstrap.json", headers={"If-None-Match": etag})
        assert not_mod.status_code == 304

        # Profile bootstrap returns 404 for unknown slug
        prof_404 = client.get("/api/v1/profiles/nonexistent-club/bootstrap.json")
        assert prof_404.status_code == 404


def test_long_poll_instant_wakeup_on_show_and_branding_and_transport(tmp_path: Path) -> None:
    async def _run() -> None:
        app = _make_app(tmp_path, enable_room_long_poll=True, long_poll_seconds=2.0)
        transport = httpx.ASGITransport(app=app)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                # 1. peek=true ALWAYS returns immediately
                t0 = time.monotonic()
                r_peek = await client.get("/api/v1/rooms/2/state.json?peek=true")
                assert r_peek.status_code == 200
                assert (time.monotonic() - t0) < 0.3

                # 2. First Owner poll returns immediately (0ms hold)
                t0 = time.monotonic()
                r_first = await client.get("/api/v1/rooms/2/state.json")
                assert r_first.status_code == 200
                assert (time.monotonic() - t0) < 0.3
                base_cue_seq = r_first.json()["cueSeq"]

                # 3. Second Owner poll holds, then wakes IMMEDIATELY on POST /show
                async def _mutate_show_soon() -> None:
                    await asyncio.sleep(0.12)
                    res = await client.post(
                        "/api/v1/rooms/2/show",
                        json={"curtainActive": True, "screenBrightness": 0.65, "fadeSeconds": 0.9},
                    )
                    assert res.status_code == 200

                t_start = time.monotonic()
                poll_task = asyncio.create_task(client.get("/api/v1/rooms/2/state.json"))
                mut_task = asyncio.create_task(_mutate_show_soon())
                r_woken, _ = await asyncio.gather(poll_task, mut_task)
                elapsed = time.monotonic() - t_start

                assert r_woken.status_code == 200
                body = r_woken.json()
                assert body["cueSeq"] > base_cue_seq
                assert body["curtainActive"] is True
                assert abs(body["screenBrightness"] - 0.65) < 0.01
                assert elapsed < 0.9, f"Expected fast wakeup < 0.9s, got {elapsed:.3f}s"

                # 4. Next Owner poll wakes immediately on branding /meta update
                async def _mutate_meta_soon() -> None:
                    await asyncio.sleep(0.10)
                    res = await client.post(
                        "/api/v1/rooms/2/meta",
                        json={"brandColorA": "#FF2266", "venueMode": "club"},
                    )
                    assert res.status_code == 200

                t_start2 = time.monotonic()
                poll_task2 = asyncio.create_task(client.get("/api/v1/rooms/2/state.json"))
                mut_task2 = asyncio.create_task(_mutate_meta_soon())
                r_woken2, _ = await asyncio.gather(poll_task2, mut_task2)
                elapsed2 = time.monotonic() - t_start2

                assert r_woken2.status_code == 200
                b2 = r_woken2.json()
                assert b2["brandColorA"].upper() == "#FF2266"
                assert b2["venueMode"] == "club"
                assert elapsed2 < 0.9

                # 5. Mutation BEFORE next poll arrives -> instant return (0ms hold!)
                r_vol = await client.post(
                    "/api/v1/rooms/2/transport",
                    json={"action": "volume", "volume": 0.42},
                )
                assert r_vol.status_code == 200
                t_start3 = time.monotonic()
                r_instant = await client.get("/api/v1/rooms/2/state.json")
                elapsed3 = time.monotonic() - t_start3
                assert r_instant.status_code == 200
                assert abs(r_instant.json()["transportVolume"] - 0.42) < 0.01
                assert elapsed3 < 0.3

                # 6. Explicit wait=0 bypasses holding even when state is unchanged
                t_start4 = time.monotonic()
                r_nowait = await client.get("/api/v1/rooms/2/state.json?wait=0")
                assert r_nowait.status_code == 200
                assert (time.monotonic() - t_start4) < 0.25

                # 7. Unchanged state with short wait=0.25 times out cleanly & records metrics
                t_start5 = time.monotonic()
                r_to = await client.get("/api/v1/rooms/2/state.json?wait=0.25")
                elapsed5 = time.monotonic() - t_start5
                assert r_to.status_code == 200
                assert elapsed5 >= 0.20

                # 8. Metrics reflect wakeups + timeouts cleanly
                rt = app.state.runtime
                stats = rt.get_long_poll_stats()
                assert stats["active"] == 0
                assert stats["wakeups"] >= 2
                assert stats["timeouts"] >= 1

                # Telemetry latency for catalog_api should NOT be inflated by long-poll sleep!
                tel = rt.build_live_telemetry()
                assert tel["longPoll"]["wakeups"] >= 2
                assert tel["latency"]["catalog_api"]["p95Ms"] < 500.0

                prom = rt.build_prometheus_metrics()
                assert "vrvideo_room_long_poll_active 0" in prom
                assert "vrvideo_room_long_poll_wakeups_total" in prom

    asyncio.run(_run())


def test_long_poll_ignores_sse_listener_count_and_replaces_stale_waiter(tmp_path: Path) -> None:
    async def _run() -> None:
        app = _make_app(tmp_path, enable_room_long_poll=True, long_poll_seconds=1.2)
        transport = httpx.ASGITransport(app=app)
        async with app.router.lifespan_context(app):
            rt = app.state.runtime
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                # Prime room 5
                assert (await client.get("/api/v1/rooms/5/state.json")).status_code == 200

                # Changing SSE activeListeners alone should NOT wake the Owner long-poll!
                async def _subscribe_sse_only() -> None:
                    await asyncio.sleep(0.08)
                    q = rt.subscribe_room_events(5, "127.0.0.1")
                    await asyncio.sleep(0.05)
                    rt.unsubscribe_room_events(5, "127.0.0.1", q)

                t0 = time.monotonic()
                p_task = asyncio.create_task(client.get("/api/v1/rooms/5/state.json?wait=0.35"))
                s_task = asyncio.create_task(_subscribe_sse_only())
                r_unchanged, _ = await asyncio.gather(p_task, s_task)
                assert r_unchanged.status_code == 200
                assert (time.monotonic() - t0) >= 0.30

                # Competing poll on same room wakes older waiter promptly
                t1 = time.monotonic()
                older = asyncio.create_task(client.get("/api/v1/rooms/5/state.json?wait=2.0"))
                await asyncio.sleep(0.08)
                newer = asyncio.create_task(client.get("/api/v1/rooms/5/state.json?wait=0"))
                r_old, r_new = await asyncio.gather(older, newer)
                assert r_old.status_code == 200
                assert r_new.status_code == 200
                assert (time.monotonic() - t1) < 0.7

    asyncio.run(_run())


def test_long_poll_wakes_on_maintenance_and_shutdown(tmp_path: Path) -> None:
    async def _run() -> None:
        app = _make_app(tmp_path, enable_room_long_poll=True, long_poll_seconds=2.5)
        transport = httpx.ASGITransport(app=app)
        async with app.router.lifespan_context(app):
            rt = app.state.runtime
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                r0 = await client.get("/api/v1/rooms/7/state.json")
                assert r0.status_code == 200
                rev0 = r0.json()["metaRevs"]["configRev"]

                async def _toggle_maint() -> None:
                    await asyncio.sleep(0.10)
                    rt.apply_maintenance_action("start", message="Updating backend")

                t0 = time.monotonic()
                p_task = asyncio.create_task(client.get("/api/v1/rooms/7/state.json"))
                m_task = asyncio.create_task(_toggle_maint())
                r1, _ = await asyncio.gather(p_task, m_task)
                assert r1.status_code == 200
                assert r1.json()["maintenanceActive"] is True
                assert r1.json()["metaRevs"]["configRev"] != rev0
                assert (time.monotonic() - t0) < 0.9

    asyncio.run(_run())


def test_room_manager_get_rooms_nearing_end_only_picks_connected_vod_with_next_track() -> None:
    now_mono = [100.0]
    now_wall = [1_700_000_000.0]
    mgr = RoomManager(clock=lambda: now_mono[0], wall_clock=lambda: now_wall[0])

    # Room 1: connected, 2 VOD tracks, 15s left -> SHOULD match
    t1 = mgr.enqueue(1, source_url="https://example.com/v1.mp4", title="Track 1", duration=120.0, media_type="video")
    mgr.enqueue(1, source_url="https://example.com/v2.mp4", title="Track 2", duration=180.0, media_type="video")
    mgr.get_state(1, mark_polled=True)
    mgr.apply_transport(1, action="seek", position_sec=105.0)

    # Room 2: connected, only 1 track -> should NOT match
    mgr.enqueue(2, source_url="https://example.com/solo.mp4", title="Solo", duration=120.0, media_type="video")
    mgr.get_state(2, mark_polled=True)
    mgr.apply_transport(2, action="seek", position_sec=110.0)

    # Room 3: connected, 2 tracks, paused -> should NOT match
    mgr.enqueue(3, source_url="https://example.com/p1.mp4", title="Paused 1", duration=120.0, media_type="video")
    mgr.enqueue(3, source_url="https://example.com/p2.mp4", title="Paused 2", duration=120.0, media_type="video")
    mgr.get_state(3, mark_polled=True)
    mgr.apply_transport(3, action="seek", position_sec=110.0)
    mgr.apply_transport(3, action="pause")

    # Room 4: connected, 2 tracks, live stream -> should NOT match
    mgr.enqueue(4, source_url="https://example.com/live.m3u8", title="Live TV", duration=0.0, media_type="live")
    mgr.enqueue(4, source_url="https://example.com/next.mp4", title="Next", duration=120.0, media_type="video")
    mgr.get_state(4, mark_polled=True)

    nearing = mgr.get_rooms_nearing_end(lead_seconds=25.0)
    assert nearing == [(1, t1.seq)]


def test_portal_html_has_live_sync_toggle_i18n_and_valid_js() -> None:
    assert 'id="studioLiveSyncToggle"' in PORTAL_HTML
    assert "scheduleStudioLiveSync" in PORTAL_HTML
    assert "transportVolDebounceTimer" in PORTAL_HTML
    assert "transportSeekDebounceTimer" in PORTAL_HTML
    for key in ("studioLiveSyncLabel", "studioLiveSyncHint", "studioLiveSyncedOk"):
        assert PORTAL_HTML.count(f"{key}:") >= 5, f"Missing 5-language i18n key {key}"

    node_exe = shutil.which("node")
    if node_exe:
        m = re.search(r"<script>\s*(.*)\s*</script>", PORTAL_HTML, re.DOTALL)
        assert m is not None
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
            tf.write(m.group(1))
            js_path = Path(tf.name)
        try:
            proc = subprocess.run([node_exe, "--check", str(js_path)], capture_output=True, text=True)
            assert proc.returncode == 0, f"JS syntax error: {proc.stderr}"
        finally:
            js_path.unlink(missing_ok=True)
