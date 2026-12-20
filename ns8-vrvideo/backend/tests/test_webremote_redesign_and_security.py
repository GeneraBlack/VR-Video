"""Phase 1 tests: Web-Remote security, roles, PIN 4-8, SSE, reactions, M3U setlist, self-healing & GZip/ETag."""
from __future__ import annotations

import asyncio
import base64
import json
import socket
import time
from pathlib import Path
from typing import Any

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from app.catalog_validator import ValidationTarget, compute_validation_key
from app.main import (
    MAX_SSE_STREAMS_PER_IP,
    MAX_SSE_STREAMS_PER_ROOM,
    PORTAL_ETAG,
    create_app,
)
from app.models import ServerListEntrySource, ServerListSourceConfig, ServerSettings
from app.resolver import ExtractionError, MediaResolver, ResolvedStream
from app.rooms import ALLOWED_REACTIONS, RoomError, RoomManager, RoomPinError
from app.store import StateStore
from app.updater import YtdlpUpdater

_TINY_JPEG_B64 = base64.b64encode(
    b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00"
    b"\xff\xdb\x00C\x00\x03\x02\x02\x03\x02\x02\x03\x03\x03\x03\x04\x03"
    b"\x03\x04\x05\x08\x05\x05\x04\x04\x05\n\x07\x07\x06\x08\x0c\n\x0c"
    b"\x0c\x0b\n\x0b\x0b\r\x0e\x12\x10\r\x0e\x11\x0e\x0b\x0b\x10\x16\x10"
    b"\x11\x13\x14\x15\x15\x15\x0c\x0f\x17\x18\x16\x14\x18\x12\x14\x15\x14"
    b"\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xff\xc4\x00\x14"
    b"\x00\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\t"
    b"\xff\xc4\x00\x14\x10\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
    b"\x00\x00\x00\x00\x00\xff\xda\x00\x08\x01\x01\x00\x00?\x00\xd2\xcf \xff\xd9"
).decode("ascii")


class _StubResolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater, *, fail_urls: set[str] | None = None) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])
        self.fail_urls = fail_urls or set()

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        if source_url in self.fail_urls:
            raise ExtractionError("Video unavailable (HTTP 404)", stderr="HTTP Error 404: Not Found")
        return ResolvedStream(
            stream_url=f"https://cdn.example.com/{platform}/resolved.mp4",
            media_type="audio" if audio_only else "video",
            content_type="audio/mpeg" if audio_only else "video/mp4",
            is_live=False,
            title="Stub Stream",
            expires_at=time.monotonic() + 300,
            http_headers={},
        )


def _make_app(
    tmp_path: Path,
    *,
    settings: ServerSettings | None = None,
    room_manager: RoomManager | None = None,
    http_client: httpx.AsyncClient | None = None,
    fail_urls: set[str] | None = None,
    server_lists: list[ServerListSourceConfig] | None = None,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    if settings is not None:
        store.save_settings(settings)
    if server_lists is not None:
        store.save_server_list_sources(server_lists)
    updater = YtdlpUpdater(ytdlp_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_StubResolver(updater, fail_urls=fail_urls),
        updater=updater,
        room_manager=room_manager,
        http_client=http_client,
        enable_background_tasks=False,
    )
    return app, data_dir


def test_pin_4_to_8_alphanumeric_and_unlock_and_require_pin_host_controls(tmp_path: Path) -> None:
    settings = ServerSettings(
        requirePinForHostControls=True,
        enableAudienceReactions=True,
    )
    app, _ = _make_app(tmp_path, settings=settings)

    with TestClient(app) as client:
        # Config & health expose the additive flags
        cfg = client.get("/api/v1/config.json").json()
        assert cfg["requirePinForHostControls"] is True
        assert cfg["enableAudienceReactions"] is True
        health = client.get("/api/v1/health").json()
        assert health["requirePinForHostControls"] is True
        assert health["enableAudienceReactions"] is True

        # Invalid PIN formats rejected with 400
        for bad_pin in ("abc", "123456789", "ab$1", "12 34"):
            r_bad = client.post("/api/v1/rooms/1/pin", json={"pin": bad_pin})
            assert r_bad.status_code == 400

        # Without a PIN set on room 1, requirePinForHostControls blocks all host-only ops with 403
        assert client.post("/api/v1/rooms/1/unlock", json={"pin": ""}).status_code == 403
        assert client.post("/api/v1/rooms/1/meta", json={"label": "Club"}).status_code == 403
        assert client.post("/api/v1/rooms/1/moderation", json={"broadcastText": "Hi"}).status_code == 403
        assert client.post("/api/v1/rooms/1/branding", json={"imageBase64": _TINY_JPEG_B64}).status_code == 403
        assert client.delete("/api/v1/rooms/1").status_code == 403

        # Guests can still enqueue a track in an open lobby
        enq = client.post(
            "/api/v1/rooms/1/enqueue",
            json={"url": "https://cdn.example.com/song.mp4", "title": "Guest Song"},
        )
        assert enq.status_code == 201
        seq = enq.json()["seq"]

        # Guests cannot delete/move items when requirePinForHostControls=True and no PIN is set
        assert client.delete(f"/api/v1/rooms/1/items/{seq}").status_code == 403
        assert client.post(f"/api/v1/rooms/1/items/{seq}/move", json={"direction": "next"}).status_code == 403

        # Rejecting open-room host ops did NOT burn the PIN brute-force limiter
        assert app.state.runtime.room_pin_fail_limiter.is_limited("testclient") is False

        # Set a 6-char alphanumeric PIN
        r_pin = client.post("/api/v1/rooms/1/pin", json={"pin": "Host42"})
        assert r_pin.status_code == 200
        assert r_pin.json()["pinProtected"] is True

        # Wrong PIN on /unlock -> 403 and records fail limiter
        r_unlock_bad = client.post("/api/v1/rooms/1/unlock", json={"pin": "wrong1"})
        assert r_unlock_bad.status_code == 403
        assert app.state.runtime.room_pin_fail_limiter.is_limited("testclient") is False

        # Valid PIN on /unlock -> 200 without leaking PIN
        r_unlock_ok = client.post("/api/v1/rooms/1/unlock", json={"pin": "Host42"})
        assert r_unlock_ok.status_code == 200
        unlock_data = r_unlock_ok.json()
        assert unlock_data == {
            "ok": True,
            "hostUnlocked": True,
            "hasPin": True,
            "requirePinForHostControls": True,
        }
        assert "Host42" not in json.dumps(unlock_data)

        # Host ops succeed with PIN
        r_meta = client.post(
            "/api/v1/rooms/1/meta",
            json={
                "pin": "Host42",
                "label": "VIP Lounge",
                "channel2Url": "https://cdn.example.com/signage.m3u8?apiKey=SECRET123",
                "channel2Title": "Lobby Signage " + ("X" * 130),
            },
        )
        assert r_meta.status_code == 200
        meta_state = r_meta.json()["state"]
        assert meta_state["roomLabel"] == "VIP Lounge"
        assert meta_state["channel2Url"] == "https://cdn.example.com/signage.m3u8"
        assert "SECRET123" not in meta_state["channel2Url"]
        assert len(meta_state["channel2Title"]) <= 120

        # SSRF-blocked channel2Url rejected with 400
        r_ssrf_ch2 = client.post(
            "/api/v1/rooms/1/meta",
            json={"pin": "Host42", "channel2Url": "http://127.0.0.1/secret.m3u8"},
        )
        assert r_ssrf_ch2.status_code == 400

        # Push broadcast & clear work with PIN
        r_mod = client.post(
            "/api/v1/rooms/1/moderation",
            json={"pin": "Host42", "broadcastText": "Showtime!"},
        )
        assert r_mod.status_code == 200
        assert r_mod.json()["roomBroadcastText"] == "Showtime!"

        r_clr = client.delete("/api/v1/rooms/1", headers={"X-VRVideo-Room-Pin": "Host42"})
        assert r_clr.status_code == 200
        assert r_clr.json()["cleared"] == 1


def test_guest_dsp_protection(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path)
    with TestClient(app) as client:
        assert client.post("/api/v1/rooms/2/pin", json={"pin": "Dsp99"}).status_code == 200
        assert (
            client.post(
                "/api/v1/rooms/2/meta",
                json={"pin": "Dsp99", "hostOnlyControl": True, "guestDspAllowed": False},
            ).status_code
            == 200
        )

        # Guest enqueues with DSP overrides -> neutralized server-side
        r_guest = client.post(
            "/api/v1/rooms/2/enqueue",
            json={
                "url": "https://cdn.example.com/karaoke.mp4",
                "title": "Guest Karaoke",
                "vocalReduce": True,
                "pitchSemitones": 3,
                "playbackSpeed": 1.5,
                "normalizeAudio": True,
            },
        )
        assert r_guest.status_code == 201
        guest_item = r_guest.json()["item"]
        assert guest_item["vocalReduce"] is False
        assert guest_item["pitchSemitones"] == 0
        assert guest_item["playbackSpeed"] == 1.0
        assert guest_item["normalizeAudio"] is False

        # Host with PIN retains DSP overrides
        r_host = client.post(
            "/api/v1/rooms/2/enqueue",
            json={
                "url": "https://cdn.example.com/karaoke2.mp4",
                "title": "Host Karaoke",
                "pin": "Dsp99",
                "vocalReduce": True,
                "pitchSemitones": -2,
                "playbackSpeed": 0.75,
                "normalizeAudio": True,
            },
        )
        assert r_host.status_code == 201
        host_item = r_host.json()["item"]
        assert host_item["vocalReduce"] is True
        assert host_item["pitchSemitones"] == -2
        assert host_item["playbackSpeed"] == 0.75
        assert host_item["normalizeAudio"] is True


def test_audience_reactions_allowlist_and_rate_limits(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path)
    runtime = app.state.runtime

    with TestClient(app) as client:
        # Reject unknown / XSS reactions
        r_bad = client.post("/api/v1/rooms/0/react", json={"kind": "<script>alert(1)</script>"})
        assert r_bad.status_code == 400

        # Valid reaction succeeds and updates room state
        r_ok = client.post("/api/v1/rooms/0/react", json={"kind": "fire", "by": "Alice"})
        assert r_ok.status_code == 200
        d_ok = r_ok.json()
        assert d_ok["ok"] is True
        assert d_ok["reactionSeq"] == 1
        assert d_ok["kind"] == "fire"

        st = client.get("/api/v1/rooms/0/state.json").json()
        assert st["reactionSeq"] == 1
        assert st["lastReactionKind"] == "fire"
        assert st["lastReactionBy"] == "Alice"
        assert st["reactionsEnabled"] is True

        # Per-ClientKey cooldown (1 / 3s) blocks immediate second reaction
        r_burst = client.post("/api/v1/rooms/0/react", json={"kind": "applause"})
        assert r_burst.status_code == 429

        # Simulate cooldown expiry for client_key so we can test Per-IP (12 / min) cap
        client_key = runtime.make_client_key("testclient")
        for idx, kind in enumerate(ALLOWED_REACTIONS * 3):
            runtime.reaction_client_limiter._hits.pop(client_key, None)
            resp = client.post("/api/v1/rooms/0/react", json={"kind": kind})
            if idx < 11:  # 1 already sent + 11 = 12 per minute
                assert resp.status_code == 200, f"Expected 200 at idx={idx}, got {resp.text}"
            else:
                assert resp.status_code == 429
                break

        # Disabling reactions per-room blocks /react with 403
        runtime.reaction_client_limiter._hits.clear()
        runtime.reaction_ip_limiter._hits.clear()
        assert client.post("/api/v1/rooms/0/meta", json={"reactionsEnabled": False}).status_code == 200
        assert client.post("/api/v1/rooms/0/react", json={"kind": "heart"}).status_code == 403

        # Clearing room resets reaction metadata cleanly
        assert client.delete("/api/v1/rooms/0").status_code == 200
        st_cleared = client.get("/api/v1/rooms/0/state.json").json()
        assert st_cleared["reactionSeq"] == 0
        assert st_cleared["lastReactionKind"] == ""
        assert st_cleared["lastReactionBy"] == ""


def test_sse_events_live_updates_and_ip_room_caps(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path)
    runtime = app.state.runtime
    runtime._sse_keepalive_seconds = 0.15

    async def _run() -> None:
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
                # 1. Open an SSE stream and observe initial state + keepalive + live enqueue + live reaction
                async with aclient.stream("GET", "/api/v1/rooms/0/events") as stream:
                    assert stream.status_code == 200
                    assert stream.headers["content-type"].startswith("text/event-stream")
                    assert "content-encoding" not in stream.headers

                    lines_iter = stream.aiter_lines()
                    first_event = await asyncio.wait_for(anext(lines_iter), timeout=2.0)
                    first_data = await asyncio.wait_for(anext(lines_iter), timeout=2.0)
                    assert first_event == "event: state"
                    assert json.loads(first_data.removeprefix("data: "))["room"] == 0

                    # Wait briefly for keepalive comment
                    got_keepalive = False
                    for _ in range(5):
                        line = await asyncio.wait_for(anext(lines_iter), timeout=2.0)
                        if line == ": keepalive":
                            got_keepalive = True
                            break
                    assert got_keepalive is True

                    # Trigger enqueue -> SSE receives updated state
                    r_enq = await aclient.post(
                        "/api/v1/rooms/0/enqueue",
                        json={"url": "https://cdn.example.com/sse.mp4", "title": "SSE Track"},
                    )
                    assert r_enq.status_code == 201

                    got_sse_track = False
                    for _ in range(10):
                        line = await asyncio.wait_for(anext(lines_iter), timeout=2.0)
                        if line.startswith("data: ") and "SSE Track" in line:
                            got_sse_track = True
                            break
                    assert got_sse_track is True

                    # Trigger reaction -> SSE receives reaction event
                    r_react = await aclient.post("/api/v1/rooms/0/react", json={"kind": "cheer", "by": "Bob"})
                    assert r_react.status_code == 200
                    got_reaction = False
                    for _ in range(10):
                        line = await asyncio.wait_for(anext(lines_iter), timeout=2.0)
                        if line == "event: reaction":
                            data_line = await asyncio.wait_for(anext(lines_iter), timeout=2.0)
                            payload = json.loads(data_line.removeprefix("data: "))
                            assert payload["kind"] == "cheer"
                            assert payload["reactionSeq"] == 1
                            got_reaction = True
                            break
                    assert got_reaction is True

                # Wait briefly for disconnect cleanup
                for _ in range(25):
                    if runtime._sse_ip_counts.get("127.0.0.1", 0) == 0:
                        break
                    await asyncio.sleep(0.02)
                assert runtime._sse_ip_counts.get("127.0.0.1", 0) == 0

                # 2. Per-IP cap (max 4 open SSE streams -> 5th returns 429)
                open_queues = [runtime.subscribe_room_events(1, "198.51.100.7") for _ in range(MAX_SSE_STREAMS_PER_IP)]
                try:
                    r_ip_cap = await aclient.get(
                        "/api/v1/rooms/1/events",
                        headers={"X-Forwarded-For": "198.51.100.7"},
                    )
                    assert r_ip_cap.status_code == 429
                finally:
                    for q in open_queues:
                        runtime.unsubscribe_room_events(1, "198.51.100.7", q)

                # 3. Per-room cap (max 120 open SSE streams -> 121st returns 503)
                room_queues = []
                for idx in range(MAX_SSE_STREAMS_PER_ROOM):
                    ip = f"203.0.113.{idx}"
                    room_queues.append((ip, runtime.subscribe_room_events(2, ip)))
                try:
                    r_room_cap = await aclient.get(
                        "/api/v1/rooms/2/events",
                        headers={"X-Forwarded-For": "203.0.113.250"},
                    )
                    assert r_room_cap.status_code == 503
                finally:
                    for ip, q in room_queues:
                        runtime.unsubscribe_room_events(2, ip, q)
        finally:
            server.should_exit = True
            await asyncio.wait_for(srv_task, timeout=5.0)
            sock.close()

    asyncio.run(_run())


def test_session_setlist_m3u_ring_buffer_and_no_credential_leaks(tmp_path: Path) -> None:
    mgr = RoomManager()
    mgr.set_pin(4, "Set99")
    mgr.configure_room_policy(4, host_only_control=True, pin="Set99")

    # Enqueue 105 items -> ring buffer retains newest 100
    for i in range(105):
        mgr.enqueue(
            4,
            source_url=f"https://user:superpass@cdn.example.com/rest/stream?u=admin&t=tok&s=salt&apiKey=SECRET_{i}&id={i}",
            title=f"Track {i}\n#EXT-X-INJECT",
            artist="DJ\rTest",
            duration=120.0,
            pin="Set99",
        )

    # Host-only room requires PIN to export
    with pytest.raises(RoomPinError):
        mgr.export_session_setlist(4, pin="")

    exported = mgr.export_session_setlist(4, pin="Set99")
    assert exported["count"] == 100
    assert exported["entries"][0]["title"].startswith("Track 5")
    assert exported["entries"][-1]["title"].startswith("Track 104")
    m3u = exported["m3u"]
    assert m3u.startswith("#EXTM3U\n")
    assert "SECRET_" not in m3u
    assert "superpass" not in m3u
    assert "apiKey" not in m3u
    assert "\n#EXT-X-INJECT" not in m3u

    # Also test HTTP endpoint GET /api/v1/rooms/{room}/setlist.m3u
    app, _ = _make_app(tmp_path, room_manager=mgr)
    with TestClient(app) as client:
        assert client.get("/api/v1/rooms/4/setlist.m3u").status_code == 403
        r_m3u = client.get(
            "/api/v1/rooms/4/setlist.m3u",
            headers={"X-VRVideo-Room-Pin": "Set99"},
        )
        assert r_m3u.status_code == 200
        assert r_m3u.headers["content-type"].startswith("audio/x-mpegurl")
        assert "attachment;" in r_m3u.headers["content-disposition"]
        assert "#EXTM3U" in r_m3u.text
        assert "SECRET_" not in r_m3u.text


def test_self_healing_validator_hook_internal_only(tmp_path: Path) -> None:
    dead_url = "https://cdn.example.com/dead-video"
    ok_url = "https://cdn.example.com/live-ok.mp4"
    not_found_url = "https://cdn.example.com/gone.mp4"

    async def _mock_transport_handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == ok_url:
            return httpx.Response(200, headers={"content-type": "video/mp4"}, content=b"MP4DATA")
        if str(request.url) == not_found_url:
            return httpx.Response(404, content=b"Not Found")
        return httpx.Response(500)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(_mock_transport_handler))
    server_lists = [
        ServerListSourceConfig(
            id="demo",
            title="Demo List",
            kind="manual",
            entries=[
                ServerListEntrySource(url=dead_url, title="Dead Extract"),
                ServerListEntrySource(url=ok_url, title="Working Stream"),
                ServerListEntrySource(url=not_found_url, title="404 Stream"),
            ],
        )
    ]
    app, _ = _make_app(
        tmp_path,
        settings=ServerSettings(proxyMode=True),
        http_client=mock_client,
        fail_urls={dead_url},
        server_lists=server_lists,
    )
    runtime = app.state.runtime

    with TestClient(app) as client:
        # Unknown guest URL is never added by record_live_outcome
        assert runtime.catalog_validator.record_live_outcome("https://cdn.example.com/unknown.mp4", ok=False, reason="nope") is False

        # Slot 0 (dead_url) fails extraction -> internally marked failed
        r0 = client.get("/api/v1/s/pc/0")
        assert r0.status_code == 502
        assert runtime.catalog_validator.get_url_status(dead_url) == "failed"

        # Slot 1 (ok_url) proxies 200 -> internally marked passed
        r1 = client.get("/api/v1/s/pc/1?mode=proxy")
        assert r1.status_code == 200
        assert runtime.catalog_validator.get_url_status(ok_url) == "passed"

        # Slot 2 (not_found_url) proxies 404 -> internally marked failed with HTTP 404
        r2 = client.get("/api/v1/s/pc/2?mode=proxy")
        assert r2.status_code == 502
        assert runtime.catalog_validator.get_url_status(not_found_url) == "failed"
        fields2 = runtime.catalog_validator.get_item_fields(not_found_url)
        assert "404" in fields2["validationReason"]

        # Summary counters stay consistent
        summary = runtime.catalog_validator.get_summary("demo")
        assert summary["total"] == 3
        assert summary["passed"] == 1
        assert summary["failed"] == 2
        assert summary["waiting"] == 0


def test_portal_gzip_and_etag_304(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path)
    with TestClient(app) as client:
        r1 = client.get("/", headers={"Accept-Encoding": "gzip"})
        assert r1.status_code == 200
        assert r1.headers.get("content-encoding") == "gzip"
        etag = r1.headers.get("etag", "")
        assert PORTAL_ETAG in etag

        r_304 = client.get("/", headers={"If-None-Match": etag})
        assert r_304.status_code == 304

        r_304_weak = client.get("/r/1", headers={"If-None-Match": f"W/{etag}"})
        assert r_304_weak.status_code == 304
