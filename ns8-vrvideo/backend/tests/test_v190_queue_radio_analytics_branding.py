from __future__ import annotations

import asyncio
import base64
import importlib.util
import json
import shutil
import struct
import sys
import time
import zlib
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app import PROTOCOL_VERSION, SERVER_VERSION
from app.analytics import AnalyticsTracker, classify_media_source
from app.link_checker import check_community_links
from app.main import _normalize_branding_image_to_jpeg, create_app
from app.models import CommunitySubmission, PlaylistEntrySource, ServerSettings
from app.radio import (
    clear_radio_cache,
    is_allowed_radio_browser_url,
    search_radio_stations,
)
from app.resolver import ExtractionError, MediaResolver, ResolvedStream
from app.rooms import RoomError, RoomManager, RoomPinError
from app.search import LiveSearchService
from app.store import StateStore
from app.transcoder import (
    SAFE_FFMPEG_PROTOCOL_WHITELIST,
    SAFE_FFMPEG_RW_TIMEOUT_US,
    VOCAL_REDUCTION_AUDIO_FILTER,
    TranscodeBusyError,
    TranscodeJob,
    TranscodeManager,
)
from app.updater import YtdlpUpdater

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _make_minimal_png(width: int = 2, height: int = 2) -> bytes:
    """Build a valid minimal RGB PNG image purely in stdlib (no Pillow required)."""

    def _chunk(chunk_type: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)

    raw_rows = b"".join(b"\x00" + (b"\x20\x40\x80" * width) for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw_rows))
        + _chunk(b"IEND", b"")
    )


def _make_minimal_jpeg() -> bytes:
    """Valid minimal 2x2 baseline JPEG (FF D8 FF ... FF D9) accepted by Pillow, ffmpeg, and passthrough."""
    return base64.b64decode(
        "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAUDBAQEAwUEBAQFBQUGBwwIBwcHBw8LCwkMEQ8SEhEP"
        "ERETFhwXExQaFRERGCEYGh0dHx8fExciJCIeJBweHx7/2wBDAQUFBQcGBw4ICA4eFBEUHh4eHh4e"
        "Hh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh7/wAARCAACAAIDASIA"
        "AhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQA"
        "AAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3"
        "ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWm"
        "p6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEA"
        "AwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSEx"
        "BhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElK"
        "U1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3"
        "uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDxWiii"
        "vuz50//Z"
    )


class _MockResolver(MediaResolver):
    def __init__(
        self,
        updater: YtdlpUpdater,
        *,
        fail_urls: set[str] | None = None,
        playlist_tracks: list[PlaylistEntrySource] | None = None,
    ) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])
        self.fail_urls = fail_urls or set()
        self.playlist_tracks = playlist_tracks or []
        self.expand_calls = 0

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        if source_url in self.fail_urls:
            raise ExtractionError("Simulated yt-dlp extraction failure")
        return ResolvedStream(
            stream_url=f"https://cdn.example.com/{platform}/resolved.mp3"
            if audio_only
            else f"https://cdn.example.com/{platform}/resolved.mp4",
            media_type="audio" if audio_only else "video",
            content_type="audio/mpeg" if audio_only else "video/mp4",
            is_live=False,
            title="Resolved Stream",
            expires_at=time.monotonic() + 300,
            http_headers={},
        )

    async def expand_playlist(self, playlist_url, settings, *, max_items=50):
        self.expand_calls += 1
        return list(self.playlist_tracks[:max_items])


# ---------------------------------------------------------------------------
# 1. Version, Settings & Health / Config Flags (v1.9.0)
# ---------------------------------------------------------------------------


def test_v190_version_settings_and_health_config_flags(tmp_path: Path) -> None:
    assert SERVER_VERSION == "2.13.1"
    assert PROTOCOL_VERSION == 1

    defaults = ServerSettings()
    assert defaults.enableRadioDirectory is True
    assert defaults.enableVocalReduction is False

    sub = CommunitySubmission(
        id="sub1",
        url="https://cdn.example.com/demo.mp4",
        title="Demo",
    )
    assert sub.playCount == 0
    assert sub.linkStatus == "unknown"
    assert sub.lastCheckedAt == ""

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    StateStore(data_dir).save_settings(defaults)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )
    with TestClient(app) as client:
        health = client.get("/api/v1/health").json()
        assert health["serverVersion"] == "2.13.1"
        assert health["radioDirectoryEnabled"] is True
        assert health["vocalReductionEnabled"] is False
        assert health["hasIdleBranding"] is False

        cfg = client.get("/api/v1/config.json").json()
        _validator("config").validate(cfg)
        assert cfg["serverVersion"] == "2.13.1"
        assert cfg["hasIdleBranding"] is False
        assert cfg["idleBrandingVersion"] == ""
        assert cfg["radioDirectoryEnabled"] is True
        assert cfg["vocalReductionEnabled"] is False


# ---------------------------------------------------------------------------
# 2. Granular Queue Management, Host/Guest Mode & Watch-Party Event-Sync
# ---------------------------------------------------------------------------


def test_room_manager_granular_queue_host_mode_and_event_sync() -> None:
    mono = [100.0]
    wall = [1760000000.0]
    mgr = RoomManager(
        max_rooms=16,
        slots_per_room=16,
        max_dynamic_slots=16,
        clock=lambda: mono[0],
        wall_clock=lambda: wall[0],
    )
    room_validator = _validator("room_state")

    # Enabling host-only control without a PIN MUST fail with 400
    with pytest.raises(RoomError) as exc_no_pin:
        mgr.configure_room_policy(0, host_only_control=True)
    assert exc_no_pin.value.status_code == 400

    # Set PIN, label, host-only control, guest limit=2, event-sync=True
    mgr.set_pin(0, "2468")
    mgr.set_room_label(0, "Friday Club", pin="2468")
    policy = mgr.configure_room_policy(
        0,
        host_only_control=True,
        guest_max_items=2,
        event_sync_enabled=True,
        pin="2468",
    )
    assert policy["hostOnlyControl"] is True
    assert policy["guestMaxItems"] == 2
    assert policy["eventSyncEnabled"] is True

    # Guest WITHOUT PIN cannot use play_now=True (403)
    with pytest.raises(RoomPinError) as exc_guest_playnow:
        mgr.enqueue(
            0,
            source_url="https://cdn.example.com/a.mp3",
            title="Guest Instant",
            play_now=True,
            client_key="guest_a",
        )
    assert exc_guest_playnow.value.status_code == 403

    # Guest A enqueues first item into empty event-sync room -> sets eventStartedAtUnix
    wall[0] = 1760000100.0
    t1 = mgr.enqueue(
        0,
        source_url="https://cdn.example.com/1.mp3",
        title="Track 1",
        submitted_by="Alice",
        client_key="guest_a",
        vocal_reduce=True,
    )
    assert t1.seq == 1
    assert t1.vocal_reduce is True

    wall[0] = 1760000110.0
    t2 = mgr.enqueue(
        0,
        source_url="https://cdn.example.com/2.mp3",
        title="Track 2",
        submitted_by="Alice",
        client_key="guest_a",
    )
    assert t2.seq == 2

    # Guest A's 3rd item exceeds guest_max_items=2 -> 429
    with pytest.raises(RoomError) as exc_limit:
        mgr.enqueue(
            0,
            source_url="https://cdn.example.com/3.mp3",
            title="Track 3",
            submitted_by="Alice",
            client_key="guest_a",
        )
    assert exc_limit.value.status_code == 429

    # Guest B (different client_key) can still enqueue
    t3 = mgr.enqueue(
        0,
        source_url="https://cdn.example.com/3.mp3",
        title="Track 3",
        submitted_by="Bob",
        client_key="guest_b",
    )
    assert t3.seq == 3

    # Host with valid PIN can play_now=True (updates eventStartedAtUnix) and bypasses guest limit
    wall[0] = 1760000250.0
    t4 = mgr.enqueue(
        0,
        source_url="https://cdn.example.com/4.mp3",
        title="Host Drop",
        pin="2468",
        play_now=True,
        client_key="guest_a",
    )
    assert t4.seq == 4

    wall[0] = 1760000275.5
    st = mgr.get_state(0, mark_polled=False)
    room_validator.validate(st)
    assert st["hostOnlyControl"] is True
    assert st["guestMaxItems"] == 2
    assert st["eventSyncEnabled"] is True
    assert st["eventStartedAtUnix"] == 1760000250.0
    assert st["eventStartedAt"] is not None
    assert st["serverNowUnix"] == 1760000275.5
    assert st["serverNow"].endswith("Z")
    assert [it["seq"] for it in st["items"]] == [1, 2, 3, 4]
    assert st["items"][0]["vocalReduce"] is True
    assert st["items"][1]["vocalReduce"] is False
    # client_key MUST NEVER leak in state.json
    dumped = json.dumps(st)
    assert "guest_a" not in dumped
    assert "guest_b" not in dumped
    assert "client_key" not in dumped
    assert "clientKey" not in dumped

    # Granular move: PIN required when PIN is set
    with pytest.raises(RoomPinError):
        mgr.move_item(0, 3, "next", pin="0000")

    rev_before = st["revision"]
    assert mgr.move_item(0, 3, "next", pin="2468") is True
    st_next = mgr.get_state(0, mark_polled=False)
    assert st_next["revision"] == rev_before + 1
    assert [it["seq"] for it in st_next["items"]] == [3, 1, 2, 4]

    assert mgr.move_item(0, 3, "down", pin="2468") is True
    assert [it["seq"] for it in mgr.get_state(0, mark_polled=False)["items"]] == [1, 3, 2, 4]

    assert mgr.move_item(0, 4, "up", pin="2468") is True
    assert [it["seq"] for it in mgr.get_state(0, mark_polled=False)["items"]] == [1, 3, 4, 2]

    assert mgr.move_item(0, 999, "up", pin="2468") is False

    # Granular remove: frees dynamic slot & updates ordered_seqs
    dyn_t3 = t3.dyn_slot
    assert mgr.get_dynamic_slot(dyn_t3) is t3
    with pytest.raises(RoomPinError):
        mgr.remove_item(0, 3, pin="")
    assert mgr.remove_item(0, 3, pin="2468") is True
    assert mgr.get_dynamic_slot(dyn_t3) is None
    assert [it["seq"] for it in mgr.get_state(0, mark_polled=False)["items"]] == [1, 4, 2]
    assert mgr.remove_item(0, 3, pin="2468") is False

    # Clear room resets ordered_seqs, host_only_control, event_sync_enabled, event_started_at_epoch
    assert mgr.clear_room(0, pin="2468") == 3
    st_cleared = mgr.get_state(0, mark_polled=False)
    assert st_cleared["items"] == []
    assert st_cleared["hostOnlyControl"] is False
    assert st_cleared["eventSyncEnabled"] is False
    assert st_cleared["eventStartedAt"] is None
    assert st_cleared["eventStartedAtUnix"] == 0.0

    # Expiry also resets policy & event sync
    mgr.configure_room_policy(0, host_only_control=True, event_sync_enabled=True, pin="2468")
    mgr.enqueue(0, source_url="https://cdn.example.com/exp.mp3", title="Expire Me", pin="2468")
    mono[0] += 13 * 3600
    assert 0 in mgr.cleanup_expired()
    st_exp = mgr.get_state(0, mark_polled=False)
    assert st_exp["hostOnlyControl"] is False
    assert st_exp["eventSyncEnabled"] is False
    assert st_exp["eventStartedAtUnix"] == 0.0
    assert st_exp["pinProtected"] is False


def test_room_queue_and_policy_http_endpoints(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater)
    wall = [1760001000.0]
    room_mgr = RoomManager(wall_clock=lambda: wall[0])
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        room_manager=room_mgr,
        enable_background_tasks=False,
        room_rate_limit_per_min=100,
    )
    validator = _validator("room_state")

    with TestClient(app) as client:
        # Host-only without PIN -> 400
        r_bad_meta = client.post("/api/v1/rooms/3/meta", json={"hostOnlyControl": True})
        assert r_bad_meta.status_code == 400

        # Set PIN & enable host mode + label + event sync
        assert client.post("/api/v1/rooms/3/pin", json={"pin": "7777"}).status_code == 200
        r_meta = client.post(
            "/api/v1/rooms/3/meta",
            json={
                "label": "Watch Party",
                "hostOnlyControl": True,
                "guestMaxItems": 1,
                "eventSyncEnabled": True,
                "pin": "7777",
            },
        )
        assert r_meta.status_code == 200
        mj = r_meta.json()
        assert isinstance(mj.get("state"), dict)
        assert {k: v for k, v in mj.items() if k != "state"} == {
            "ok": True,
            "room": 3,
            "roomLabel": "Watch Party",
            "hostOnlyControl": True,
            "guestMaxItems": 1,
            "eventSyncEnabled": True,
            "upvoteQueueEnabled": False,
            "autoDjMode": "global",
            "autoDjUrl": "",
            "autoDjTitle": "",
            "autoDjActive": False,
            "autoDjEffectiveTitle": "",
            "autoDjStartedNow": False,
            "brandingMode": "global",
            "brandingLayout": "single",
            "brandingVersion": "",
            "brandingSeq": 0,
            "brandingPinTag": "",
            "hasRoomBranding": False,
            "venueMode": "default",
            "brandColorA": "",
            "brandColorB": "",
            "eventTitle": "",
            "eventTicker": "",
        }

        # Updating policy without label preserves existing roomLabel
        r_meta2 = client.post(
            "/api/v1/rooms/3/meta",
            json={"guestMaxItems": 2, "pin": "7777"},
        )
        assert r_meta2.status_code == 200
        assert r_meta2.json()["roomLabel"] == "Watch Party"
        assert r_meta2.json()["guestMaxItems"] == 2

        # Guest playNow=True without PIN -> 403
        r_g_now = client.post(
            "/api/v1/rooms/3/enqueue",
            json={"url": "https://cdn.example.com/a.mp3", "title": "A", "playNow": True},
        )
        assert r_g_now.status_code == 403

        # Guest queue up to 2 items succeeds, 3rd returns 429
        r1 = client.post(
            "/api/v1/rooms/3/enqueue",
            json={"url": "https://cdn.example.com/1.mp3", "title": "One"},
        )
        assert r1.status_code == 201
        r2 = client.post(
            "/api/v1/rooms/3/enqueue",
            json={"url": "https://cdn.example.com/2.mp3", "title": "Two"},
        )
        assert r2.status_code == 201
        r3 = client.post(
            "/api/v1/rooms/3/enqueue",
            json={"url": "https://cdn.example.com/3.mp3", "title": "Three"},
        )
        assert r3.status_code == 429
        assert r3.json()["error"]["code"] == "RATE_LIMITED"

        # Move item seq=2 to next (wrong PIN -> 403, right PIN -> 200)
        assert (
            client.post("/api/v1/rooms/3/items/2/move", json={"direction": "next", "pin": "0000"}).status_code
            == 403
        )
        r_move = client.post("/api/v1/rooms/3/items/2/move", json={"direction": "next", "pin": "7777"})
        assert r_move.status_code == 200
        assert r_move.json()["ok"] is True
        assert r_move.json()["seq"] == 2
        assert r_move.json()["revision"] >= 1

        st = client.get("/api/v1/rooms/3/state.json?peek=1").json()
        validator.validate(st)
        assert [it["seq"] for it in st["items"]] == [2, 1]

        # Delete item seq=2 (wrong PIN -> 403, right PIN -> 200, again -> 404)
        assert client.delete("/api/v1/rooms/3/items/2?pin=0000").status_code == 403
        r_del = client.delete("/api/v1/rooms/3/items/2?pin=7777")
        assert r_del.status_code == 200
        assert r_del.json() == {"ok": True, "room": 3, "seq": 2, "removed": True}
        assert client.delete("/api/v1/rooms/3/items/2?pin=7777").status_code == 404


# ---------------------------------------------------------------------------
# 3. Radio-Browser Directory API & Search Integration
# ---------------------------------------------------------------------------


def test_radio_browser_allowlist_filtering_fallback_cache_and_search(tmp_path: Path) -> None:
    clear_radio_cache()

    # Strict *.api.radio-browser.info HTTPS allowlist
    assert is_allowed_radio_browser_url("https://de1.api.radio-browser.info/json/stations/search") is True
    assert is_allowed_radio_browser_url("https://at1.api.radio-browser.info/json/stations/search") is True
    assert is_allowed_radio_browser_url("http://de1.api.radio-browser.info/json/stations/search") is False
    assert is_allowed_radio_browser_url("https://api.radio-browser.info/json/stations/search") is False
    assert is_allowed_radio_browser_url("https://evil-api.radio-browser.info/json/stations/search") is False
    assert is_allowed_radio_browser_url("https://127.0.0.1/json/stations/search") is False

    seen_requests: list[httpx.Request] = []
    fail_de1 = [False]

    sample_stations = [
        {
            "stationuuid": "st-1",
            "name": "Nightwave Plaza",
            "url_resolved": "https://radio.plaza.one/mp3",
            "countrycode": "DE",
            "tags": "synthwave,lofi,chill",
            "bitrate": 192,
            "codec": "MP3",
            "hls": 0,
            "lastcheckok": 1,
            "favicon": "https://radio.plaza.one/icon.png",
        },
        {
            "stationuuid": "st-2",
            "name": "HLS Club FM",
            "url_resolved": "https://stream.clubfm.example/live/index.m3u8",
            "countrycode": "US",
            "tags": "electronic,house",
            "bitrate": 128,
            "codec": "AAC",
            "hls": 1,
            "lastcheckok": 1,
            "favicon": "",
        },
        # Filtered out: HTTP-only
        {
            "stationuuid": "st-http",
            "name": "Insecure AM",
            "url_resolved": "http://insecure.example/stream.mp3",
            "codec": "MP3",
            "lastcheckok": 1,
        },
        # Filtered out: incompatible codec (FLAC)
        {
            "stationuuid": "st-flac",
            "name": "Lossless Radio",
            "url_resolved": "https://lossless.example/stream.flac",
            "codec": "FLAC",
            "hls": 0,
            "lastcheckok": 1,
        },
        # Filtered out: broken
        {
            "stationuuid": "st-broken",
            "name": "Dead Station",
            "url_resolved": "https://dead.example/stream.mp3",
            "codec": "MP3",
            "lastcheckok": 0,
        },
        # Filtered out: SSRF loopback
        {
            "stationuuid": "st-ssrf",
            "name": "Localhost Stream",
            "url_resolved": "https://127.0.0.1/stream.mp3",
            "codec": "MP3",
            "lastcheckok": 1,
        },
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(request)
        if fail_de1[0] and request.url.host == "de1.api.radio-browser.info":
            return httpx.Response(503, text="overloaded")
        return httpx.Response(200, json=sample_stations)

    transport = httpx.MockTransport(handler)

    async def _run_unit():
        async with httpx.AsyncClient(transport=transport) as client:
            # Empty query -> top stations
            stations = await search_radio_stations(
                "",
                limit=10,
                http_client=client,
                settings=ServerSettings(),
                resolve_dns=False,
            )
            assert len(stations) == 2
            assert stations[0].name == "Nightwave Plaza"
            assert stations[0].subtitle == "DE · synthwave, lofi · 192 kbps"
            assert stations[1].name == "HLS Club FM"
            assert stations[1].hls is True
            assert len(seen_requests) == 1
            assert seen_requests[0].url.host == "de1.api.radio-browser.info"
            assert seen_requests[0].url.params["hidebroken"] == "true"
            assert seen_requests[0].url.params["order"] == "clickcount"
            assert seen_requests[0].url.params["reverse"] == "true"
            assert "name" not in seen_requests[0].url.params

            # Cache hit -> no second HTTP request
            stations_cached = await search_radio_stations(
                "",
                limit=10,
                http_client=client,
                settings=ServerSettings(),
                resolve_dns=False,
            )
            assert len(stations_cached) == 2
            assert len(seen_requests) == 1

            # Fallback from de1 -> at1 on 503
            fail_de1[0] = True
            stations_fb = await search_radio_stations(
                "techno",
                limit=10,
                http_client=client,
                settings=ServerSettings(),
                resolve_dns=False,
            )
            assert len(stations_fb) == 2
            assert seen_requests[-2].url.host == "de1.api.radio-browser.info"
            assert seen_requests[-1].url.host == "at1.api.radio-browser.info"
            assert seen_requests[-1].url.params["name"] == "techno"

    asyncio.run(_run_unit())

    # End-to-end /api/v1/search?q=&source=radio
    clear_radio_cache()
    fail_de1[0] = False
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater)
    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    search_svc = LiveSearchService(updater, http_client=mock_http, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        http_client=mock_http,
        search_service=search_svc,
        enable_background_tasks=False,
    )
    with TestClient(app) as client:
        r = client.get("/api/v1/search?q=&source=radio")
        assert r.status_code == 200
        body = r.json()
        assert body["source"] == "radio"
        assert body["count"] == 2
        assert body["results"][0]["source"] == "radio"
        assert body["results"][0]["mediaType"] == "audio"
        assert body["results"][0]["itemType"] == "live"
        assert body["results"][0]["subtitle"] == "DE · synthwave, lofi · 192 kbps"

        # Respect enableRadioDirectory=False -> 403
        app.state.runtime.settings.enableRadioDirectory = False
        r_off = client.get("/api/v1/search?q=&source=radio")
        assert r_off.status_code == 403


# ---------------------------------------------------------------------------
# 4. Playlist Resolve & Community Play-Count Charts
# ---------------------------------------------------------------------------


def test_playlist_resolve_and_community_play_count_charts(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    tracks = [
        PlaylistEntrySource(
            url="https://www.youtube.com/watch?v=track000001",
            title="Synth Intro",
            artist="DJ Nova",
            duration=185.0,
            mediaType="video",
            thumbnailUrl="https://i.ytimg.com/vi/track000001/hqdefault.jpg",
        ),
        PlaylistEntrySource(
            url="https://soundcloud.com/djnova/midnight-set",
            title="Midnight Set",
            artist="DJ Nova",
            duration=240.5,
            mediaType="audio",
            thumbnailUrl="https://i1.sndcdn.com/artworks-0001.jpg",
        ),
    ]
    resolver = _MockResolver(updater, playlist_tracks=tracks)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        search_rate_limit_per_min=5,
    )

    with TestClient(app) as client:
        # SSRF blocked
        assert (
            client.post("/api/v1/playlist/resolve", json={"url": "http://127.0.0.1/playlist"}).status_code
            == 400
        )

        # Resolve YouTube playlist
        pl_url = "https://www.youtube.com/playlist?list=PL1234567890"
        r_pl = client.post("/api/v1/playlist/resolve", json={"url": pl_url})
        assert r_pl.status_code == 200
        pj = r_pl.json()
        assert pj["ok"] is True
        assert pj["url"] == pl_url
        assert pj["count"] == 2
        assert pj["tracks"][0]["title"] == "Synth Intro"
        assert pj["tracks"][1]["mediaType"] == "audio"
        assert resolver.expand_calls == 1

        # Second call hits 10m cache -> expand_playlist NOT called again
        r_pl2 = client.post("/api/v1/playlist/resolve", json={"url": pl_url})
        assert r_pl2.status_code == 200
        assert resolver.expand_calls == 1

        # Submit 2 community entries: Track A then Track B (B is newer)
        sub_a = client.post(
            "/api/v1/community/submit",
            json={
                "url": "https://www.youtube.com/watch?v=aaaa1111111",
                "title": "Old Classic",
                "submittedBy": "Host",
            },
        )
        assert sub_a.status_code == 201
        slot_a = sub_a.json()["slot"]

        sub_b = client.post(
            "/api/v1/community/submit",
            json={
                "url": "https://www.youtube.com/watch?v=bbbb2222222",
                "title": "Brand New Track",
                "submittedBy": "Host",
            },
        )
        assert sub_b.status_code == 201

        # Play Old Classic via /api/v1/m/pc/{slot} AND via room enqueue (youtu.be canonical variant!)
        r_play = client.get(f"/api/v1/m/pc/{slot_a}", follow_redirects=False)
        assert r_play.status_code == 302
        r_enq = client.post(
            "/api/v1/rooms/0/enqueue",
            json={"url": "https://youtu.be/aaaa1111111", "title": "Old Classic"},
        )
        assert r_enq.status_code == 201

        # Default sort=recent -> Brand New Track first; sort=popular -> Old Classic first (playCount=2)
        recent = client.get("/api/v1/community?sort=recent").json()
        assert recent["items"][0]["title"] == "Brand New Track"
        assert recent["items"][0]["playCount"] == 0
        assert recent["items"][0]["linkStatus"] == "unknown"
        assert recent["items"][0]["lastCheckedAt"] == ""

        popular = client.get("/api/v1/community?sort=popular").json()
        assert popular["items"][0]["title"] == "Old Classic"
        assert popular["items"][0]["playCount"] == 2
        assert popular["items"][1]["title"] == "Brand New Track"
        assert popular["items"][1]["playCount"] == 0

    # After TestClient shutdown, playCount is flushed atomically to community.json
    saved_entries = StateStore(data_dir).load_community_entries()
    by_title = {e.title: e for e in saved_entries}
    assert by_title["Old Classic"].playCount == 2


# ---------------------------------------------------------------------------
# 5. Privacy-Safe Analytics & Dead-Link Checker
# ---------------------------------------------------------------------------


def test_analytics_tracker_zero_pii_and_dead_link_checker_endpoints(tmp_path: Path) -> None:
    # Unit test AnalyticsTracker: zero PII, 7-day retention, rates
    analytics_file = tmp_path / "analytics.json"
    mono = [1000.0]
    day = ["2026-12-01"]
    tracker = AnalyticsTracker(
        analytics_file,
        flush_interval_seconds=60.0,
        clock=lambda: mono[0],
        date_provider=lambda: day[0],
    )
    tracker.record_resolve(source="youtube", cache_hit=False)
    tracker.record_resolve(source="youtube", cache_hit=True)
    tracker.record_resolve(source="twitch", ytdlp_error=True)
    tracker.record_transcode(vocal_reduce=False)
    tracker.record_transcode(vocal_reduce=True)
    tracker.record_room_enqueue()
    tracker.flush(force=True)

    # Advance 10 days -> old bucket pruned cleanly
    day[0] = "2026-12-11"
    tracker.record_resolve(source="jellyfin", cache_hit=True)
    tracker.flush(force=True)

    summary = tracker.summary()
    assert summary["today"]["date"] == "2026-12-11"
    assert summary["today"]["totalResolves"] == 1
    assert summary["last7Days"]["totalResolves"] == 1
    assert summary["sources"]["jellyfin"] == 1
    assert summary["sources"]["youtube"] == 0
    assert summary["cacheHitRatePct"] == 100.0
    assert summary["ytdlpErrorRatePct"] == 0.0

    # Verify zero PII keys/strings on disk
    disk_text = analytics_file.read_text(encoding="utf-8")
    assert "http://" not in disk_text
    assert "https://" not in disk_text
    assert "127.0.0.1" not in disk_text

    assert classify_media_source("https://youtu.be/abc123456") == "youtube"
    assert classify_media_source("https://www.twitch.tv/monstercat") == "twitch"
    assert classify_media_source("https://soundcloud.com/a/b") == "soundcloud"
    assert classify_media_source("https://jf.example/Videos/1/stream.mp4") == "jellyfin"
    assert classify_media_source("https://cdn.example/video.mp4") == "direct"

    # Integration test: internal analytics, check-links, prune-dead
    def link_handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "www.youtube.com" and request.url.path == "/oembed":
            u = request.url.params.get("url", "")
            if "aliveYT1111" in u:
                return httpx.Response(200, json={"title": "Alive YT"})
            return httpx.Response(404, text="Not Found")
        if request.url.path == "/range-only.mp3":
            if request.method == "HEAD":
                return httpx.Response(405)
            if request.headers.get("range") == "bytes=0-0":
                return httpx.Response(206, content=b"I")
        if request.url.path == "/gone.mp4":
            return httpx.Response(404)
        return httpx.Response(200)

    data_dir = tmp_path / "app_state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_community_entries(
        [
            CommunitySubmission(
                id="c_yt_ok",
                url="https://www.youtube.com/watch?v=aliveYT1111",
                title="Alive YT",
            ),
            CommunitySubmission(
                id="c_yt_dead",
                url="https://www.youtube.com/watch?v=deadYT22222",
                title="Dead YT",
            ),
            CommunitySubmission(
                id="c_direct_range",
                url="https://cdn.example.com/range-only.mp3",
                title="Range MP3",
                mediaType="audio",
            ),
            CommunitySubmission(
                id="c_direct_dead",
                url="https://cdn.example.com/gone.mp4",
                title="Gone MP4",
            ),
        ]
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater, fail_urls={"https://www.youtube.com/watch?v=deadYT22222"})
    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(link_handler))
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        http_client=mock_http,
        enable_background_tasks=False,
    )

    with TestClient(app) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        auth_headers = {"X-VRVideo-Internal-Token": token}

        # Unauthorized access rejected with 403
        assert client.get("/api/v1/internal/analytics").status_code == 403
        assert client.post("/api/v1/internal/community/check-links").status_code == 403
        assert client.post("/api/v1/internal/community/prune-dead").status_code == 403

        # Trigger 1 resolve success, 1 cache hit, 1 ytdlp error, 1 room enqueue
        assert client.get("/api/v1/m/pc/0", follow_redirects=False).status_code == 302
        assert client.get("/api/v1/m/pc/0", follow_redirects=False).status_code == 302
        assert client.get("/api/v1/m/pc/1", follow_redirects=False).status_code == 502
        assert (
            client.post(
                "/api/v1/rooms/0/enqueue",
                json={"url": "https://cdn.example.com/range-only.mp3", "title": "Song"},
            ).status_code
            == 201
        )

        an_resp = client.get("/api/v1/internal/analytics", headers=auth_headers)
        assert an_resp.status_code == 200
        an = an_resp.json()
        assert an["today"]["totalResolves"] == 3
        assert an["today"]["cacheHits"] == 1
        assert an["today"]["cacheMisses"] == 1
        assert an["today"]["ytdlpErrors"] == 1
        assert an["today"]["roomEnqueues"] == 1
        assert an["cacheHitRatePct"] == 50.0
        assert an["ytdlpErrorRatePct"] == 33.3
        assert an["sources"]["youtube"] == 3

        # Dead-link check
        chk = client.post("/api/v1/internal/community/check-links", headers=auth_headers)
        assert chk.status_code == 200
        assert chk.json() == {"ok": True, "checked": 4, "alive": 2, "dead": 2, "unknown": 0}

        comm_after_check = client.get("/api/v1/community").json()
        status_by_id = {it["id"]: it["linkStatus"] for it in comm_after_check["items"]}
        assert status_by_id == {
            "c_yt_ok": "ok",
            "c_yt_dead": "dead",
            "c_direct_range": "ok",
            "c_direct_dead": "dead",
        }

        # Prune dead links
        pruned = client.post("/api/v1/internal/community/prune-dead", headers=auth_headers)
        assert pruned.status_code == 200
        assert pruned.json() == {"ok": True, "removed": 2, "remaining": 2}

        comm_after_prune = client.get("/api/v1/community").json()
        assert [it["id"] for it in comm_after_prune["items"]] == ["c_yt_ok", "c_direct_range"]


# ---------------------------------------------------------------------------
# 6. Opt-In Vocal Reduction Transcoder & Fail-Open Routing
# ---------------------------------------------------------------------------


def test_vocal_reduction_command_semaphore_and_fail_open_endpoint(tmp_path: Path) -> None:
    tc = TranscodeManager(
        work_dir=tmp_path / "tc",
        max_concurrent_transcodes=1,
        dns_resolver=lambda _: ["93.184.216.34"],
        ffmpeg_path="/usr/bin/ffmpeg",
        ffprobe_path="/usr/bin/ffprobe",
    )
    cmd = tc.build_vocal_reduced_hls_command("https://cdn.example.com/song.mp3", tmp_path / "out")
    assert cmd[0] == "/usr/bin/ffmpeg"
    assert "-protocol_whitelist" in cmd
    assert SAFE_FFMPEG_PROTOCOL_WHITELIST in cmd
    assert "-rw_timeout" in cmd
    assert SAFE_FFMPEG_RW_TIMEOUT_US in cmd
    assert "-vn" in cmd
    assert "-af" in cmd
    assert VOCAL_REDUCTION_AUDIO_FILTER in cmd
    assert "-c:a" in cmd and "aac" in cmd
    assert "-b:a" in cmd and "192k" in cmd
    assert "-ac" in cmd and "2" in cmd
    assert str(tmp_path / "out" / "index.m3u8") == cmd[-1]

    # Verify semaphore limit triggers TranscodeBusyError when all slots occupied
    async def _test_busy():
        await tc._transcode_semaphore.acquire()
        try:
            with pytest.raises(TranscodeBusyError):
                await tc.ensure_vocal_reduced_audio_job(
                    "https://cdn.example.com/song.mp3",
                    settings=ServerSettings(),
                    acquire_timeout_seconds=0.05,
                )
        finally:
            tc._transcode_semaphore.release()

    asyncio.run(_test_busy())

    # End-to-end API: opt-in vocalReduce enabled vs disabled vs fail-open
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    StateStore(data_dir).save_settings(
        ServerSettings(enableMobileTranscode=False, enableVocalReduction=True)
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater)
    tc_app = TranscodeManager(
        work_dir=tmp_path / "tc_app",
        dns_resolver=lambda _: ["93.184.216.34"],
        ffmpeg_path="/usr/bin/ffmpeg",
    )

    fake_key = TranscodeManager.compute_vocal_reduce_job_key("https://cdn.example.com/karaoke.mp3")
    job_dir = tc_app.work_dir / fake_key
    job_dir.mkdir(parents=True, exist_ok=True)
    playlist_file = job_dir / "index.m3u8"
    playlist_file.write_text("#EXTM3U\n#EXT-X-VERSION:3\nseg_00000.ts\n", encoding="utf-8")
    fake_job = TranscodeJob(
        job_key=fake_key,
        source_url="https://cdn.example.com/karaoke.mp3",
        output_dir=job_dir,
        playlist_path=playlist_file,
        target_height=0,
        audio_lang="auto",
        created_at=time.monotonic(),
        last_accessed=time.monotonic(),
    )

    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        transcode_manager=tc_app,
        enable_background_tasks=False,
    )

    with TestClient(app, base_url="https://relay.example.com") as client:
        enq = client.post(
            "/api/v1/rooms/0/enqueue",
            json={
                "url": "https://cdn.example.com/karaoke.mp3",
                "title": "Karaoke Track",
                "mediaType": "audio",
                "vocalReduce": True,
            },
        )
        assert enq.status_code == 201
        dyn_slot = enq.json()["dynSlot"]
        assert enq.json()["item"]["vocalReduce"] is True

        # Enabled -> 302 to /api/v1/transcode/{job_key}/index.m3u8 with X-VRVideo-Transcode: vocal-reduce
        with patch.object(tc_app, "ensure_vocal_reduced_audio_job", new=AsyncMock(return_value=fake_job)):
            r_vr = client.get(f"/api/v1/dyn/pc/{dyn_slot}", follow_redirects=False)
            assert r_vr.status_code == 302
            assert r_vr.headers["x-vrvideo-transcode"] == "vocal-reduce"
            assert r_vr.headers["location"] == f"https://relay.example.com/api/v1/transcode/{fake_key}/index.m3u8"

        # Transcode HLS asset endpoint MUST work when enableVocalReduction=True even if enableMobileTranscode=False
        r_m3u8 = client.get(f"/api/v1/transcode/{fake_key}/index.m3u8")
        assert r_m3u8.status_code == 200
        assert "#EXTM3U" in r_m3u8.text

        # Fail-open on TranscodeBusyError -> redirects to original audio stream!
        with patch.object(
            tc_app,
            "ensure_vocal_reduced_audio_job",
            new=AsyncMock(side_effect=TranscodeBusyError()),
        ):
            r_fo = client.get(f"/api/v1/dyn/pc/{dyn_slot}", follow_redirects=False)
            assert r_fo.status_code == 302
            assert r_fo.headers["location"] == "https://cdn.example.com/karaoke.mp3"
            assert "x-vrvideo-transcode" not in r_fo.headers

        # Disabled -> redirects directly & transcode asset returns 403
        app.state.runtime.settings.enableVocalReduction = False
        r_off = client.get(f"/api/v1/dyn/pc/{dyn_slot}", follow_redirects=False)
        assert r_off.status_code == 302
        assert r_off.headers["location"] == "https://cdn.example.com/karaoke.mp3"
        assert client.get(f"/api/v1/transcode/{fake_key}/index.m3u8").status_code == 403


# ---------------------------------------------------------------------------
# 7. Swappable Idle Branding Image API
# ---------------------------------------------------------------------------


def test_idle_branding_upload_validation_serving_and_delete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Verify minimal JPEG passthrough works when neither Pillow nor ffmpeg is available
    raw_jpg = _make_minimal_jpeg()
    assert raw_jpg.startswith(b"\xff\xd8\xff")
    assert raw_jpg.endswith(b"\xff\xd9")
    assert len(raw_jpg) > 64
    with monkeypatch.context() as mp:
        mp.setitem(sys.modules, "PIL", None)
        pass_jpg = asyncio.run(_normalize_branding_image_to_jpeg(raw_jpg, ffmpeg_path=None))
    assert pass_jpg == raw_jpg

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )
    cfg_validator = _validator("config")

    with TestClient(app) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}

        # Absent initially -> 404
        assert client.get("/api/v1/branding/idle.jpg").status_code == 404

        # Unauthorized -> 403
        assert (
            client.post("/api/v1/internal/branding/idle", json={"imageBase64": base64.b64encode(raw_jpg).decode()}).status_code
            == 403
        )
        assert client.delete("/api/v1/internal/branding/idle").status_code == 403

        # Invalid base64 -> 400
        assert (
            client.post("/api/v1/internal/branding/idle", headers=auth, json={"imageBase64": "!!!not-b64!!!"}).status_code
            == 400
        )

        # Non-image (HTML/text) -> 400
        html_b64 = base64.b64encode(b"<html><body>not an image</body></html>").decode("ascii")
        assert (
            client.post("/api/v1/internal/branding/idle", headers=auth, json={"imageBase64": html_b64}).status_code
            == 400
        )

        # >2 MB payload -> 413
        oversized_b64 = base64.b64encode(b"\xff\xd8\xff" + (b"\x00" * (2 * 1024 * 1024 + 10))).decode("ascii")
        assert (
            client.post("/api/v1/internal/branding/idle", headers=auth, json={"imageBase64": oversized_b64}).status_code
            == 413
        )

        # Valid JPEG (with data-URI prefix!) -> succeeds unconditionally even on minimal runners without ffmpeg/Pillow
        jpeg_data_uri = "data:image/jpeg;base64," + base64.b64encode(raw_jpg).decode("ascii")
        up_resp = client.post(
            "/api/v1/internal/branding/idle",
            headers=auth,
            json={"imageBase64": jpeg_data_uri},
        )
        assert up_resp.status_code == 200
        up_json = up_resp.json()
        assert up_json["ok"] is True
        assert up_json["hasIdleBranding"] is True
        version = up_json["idleBrandingVersion"]
        assert len(version) == 16
        assert (data_dir / "idle-branding.jpg").is_file()
        saved_bytes = (data_dir / "idle-branding.jpg").read_bytes()
        assert saved_bytes.startswith(b"\xff\xd8\xff")
        assert saved_bytes.endswith(b"\xff\xd9")

        # Public GET serves JPEG with ETag, Cache-Control, nosniff, and supports 304
        img_resp = client.get("/api/v1/branding/idle.jpg")
        assert img_resp.status_code == 200
        assert img_resp.headers["content-type"] == "image/jpeg"
        assert img_resp.headers["cache-control"] == "public, max-age=300"
        assert img_resp.headers["x-content-type-options"] == "nosniff"
        etag = img_resp.headers["etag"]
        assert version in etag
        assert img_resp.content.startswith(b"\xff\xd8\xff")
        assert img_resp.content.endswith(b"\xff\xd9")

        not_mod = client.get("/api/v1/branding/idle.jpg", headers={"If-None-Match": etag})
        assert not_mod.status_code == 304

        # Health & config.json reflect active branding
        health = client.get("/api/v1/health").json()
        assert health["hasIdleBranding"] is True
        cfg = client.get("/api/v1/config.json").json()
        cfg_validator.validate(cfg)
        assert cfg["hasIdleBranding"] is True
        assert cfg["idleBrandingVersion"] == version

        # Delete branding -> 404 again
        del_resp = client.delete("/api/v1/internal/branding/idle", headers=auth)
        assert del_resp.status_code == 200
        assert del_resp.json() == {"ok": True, "hasIdleBranding": False}
        assert not (data_dir / "idle-branding.jpg").exists()
        assert client.get("/api/v1/branding/idle.jpg").status_code == 404
        assert client.get("/api/v1/health").json()["hasIdleBranding"] is False


def test_idle_branding_png_normalization_ffmpeg_and_host(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    png_bytes = _make_minimal_png(4, 4)
    png_data_uri = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
    expected_jpeg = _make_minimal_jpeg()

    # (a) Deterministic ffmpeg fallback path (always exercised, even without ffmpeg/Pillow on CI)
    captured: dict[str, object] = {}
    ffmpeg_mode = {"fail": False}

    class _FakeFfmpegProc:
        def __init__(self, fail: bool) -> None:
            self.returncode = 1 if fail else 0
            self._fail = fail

        async def communicate(self, input: bytes | None = None) -> tuple[bytes, bytes]:
            captured["stdin"] = input
            if self._fail:
                return b"", b"simulated ffmpeg decode failure"
            return expected_jpeg, b""

        def kill(self) -> None:
            self.returncode = -9

        async def wait(self) -> int:
            return self.returncode

    async def _fake_create_subprocess_exec(*cmd: str, **kwargs: object) -> _FakeFfmpegProc:
        captured["cmd"] = list(cmd)
        return _FakeFfmpegProc(fail=ffmpeg_mode["fail"])

    with monkeypatch.context() as mp:
        mp.setitem(sys.modules, "PIL", None)
        mp.setattr(
            "app.transcoder.shutil.which",
            lambda name: "/fake/bin/ffmpeg" if name == "ffmpeg" else None,
        )
        mp.setattr(
            "app.main.shutil.which",
            lambda name: "/fake/bin/ffmpeg" if name == "ffmpeg" else None,
        )
        mp.setattr(asyncio, "create_subprocess_exec", _fake_create_subprocess_exec)

        data_dir = tmp_path / "state_mock"
        ytdlp_dir = tmp_path / "ytdlp_mock"
        updater = YtdlpUpdater(ytdlp_dir)
        app = create_app(
            data_dir=data_dir,
            ytdlp_dir=ytdlp_dir,
            resolver=_MockResolver(updater),
            updater=updater,
            enable_background_tasks=False,
        )
        with TestClient(app) as client:
            token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
            auth = {"X-VRVideo-Internal-Token": token}

            resp = client.post(
                "/api/v1/internal/branding/idle",
                headers=auth,
                json={"imageBase64": png_data_uri},
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["ok"] is True
            assert body["hasIdleBranding"] is True
            assert body["sizeBytes"] == len(expected_jpeg)
            assert captured["stdin"] == png_bytes
            cmd = captured["cmd"]
            assert isinstance(cmd, list)
            assert cmd[0] == "/fake/bin/ffmpeg"
            assert "mjpeg" in cmd
            assert "image2pipe" in cmd
            assert "pipe:0" in cmd
            assert "pipe:1" in cmd
            assert (data_dir / "idle-branding.jpg").read_bytes() == expected_jpeg

            served = client.get("/api/v1/branding/idle.jpg")
            assert served.status_code == 200
            assert served.headers["content-type"] == "image/jpeg"
            assert served.content == expected_jpeg

            # Non-zero ffmpeg exit -> 400
            ffmpeg_mode["fail"] = True
            fail_resp = client.post(
                "/api/v1/internal/branding/idle",
                headers=auth,
                json={"imageBase64": png_data_uri},
            )
            assert fail_resp.status_code == 400

            # Neither Pillow nor ffmpeg available -> 400 with clear error message
            app.state.runtime.transcode_manager._ffmpeg_path = None
            no_conv_resp = client.post(
                "/api/v1/internal/branding/idle",
                headers=auth,
                json={"imageBase64": png_data_uri},
            )
            assert no_conv_resp.status_code == 400
            assert "Pillow or ffmpeg" in no_conv_resp.json()["error"]["message"]

    # (b) Real unmocked PNG upload when ffmpeg or Pillow is available on the host
    has_host_converter = (
        shutil.which("ffmpeg") is not None or importlib.util.find_spec("PIL") is not None
    )
    real_data_dir = tmp_path / "state_real"
    real_ytdlp_dir = tmp_path / "ytdlp_real"
    real_updater = YtdlpUpdater(real_ytdlp_dir)
    real_app = create_app(
        data_dir=real_data_dir,
        ytdlp_dir=real_ytdlp_dir,
        resolver=_MockResolver(real_updater),
        updater=real_updater,
        enable_background_tasks=False,
    )
    with TestClient(real_app) as real_client:
        real_token = (real_data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        real_resp = real_client.post(
            "/api/v1/internal/branding/idle",
            headers={"X-VRVideo-Internal-Token": real_token},
            json={"imageBase64": png_data_uri},
        )
        if has_host_converter:
            assert real_resp.status_code == 200
            real_json = real_resp.json()
            assert real_json["ok"] is True
            assert real_json["hasIdleBranding"] is True
            saved = (real_data_dir / "idle-branding.jpg").read_bytes()
            assert saved.startswith(b"\xff\xd8\xff")
            assert saved.endswith(b"\xff\xd9")
            real_get = real_client.get("/api/v1/branding/idle.jpg")
            assert real_get.status_code == 200
            assert real_get.headers["content-type"] == "image/jpeg"
            assert real_get.content == saved
        else:
            assert real_resp.status_code == 400
            assert "Pillow or ffmpeg" in real_resp.json()["error"]["message"]
