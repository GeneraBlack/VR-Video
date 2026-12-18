from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import stat
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app import (
    MAX_COOKIES_BYTES,
    MAX_LIVE_CHANNELS,
    MAX_SCHEDULE_ENTRIES,
    MAX_WORLD_PROFILES,
    PROTOCOL_VERSION,
    SERVER_VERSION,
)
from app.live_ingest import (
    LiveChannelManager,
    LiveIngestError,
    hash_stream_key,
    verify_stream_key_hash,
)
from app.main import create_app
from app.models import ServerListSourceConfig, ServerSettings
from app.profiles import WorldProfile, WorldProfileManager
from app.resolver import (
    ExtractionError,
    MediaResolver,
    ResolvedStream,
    infer_media_type_hint,
    redact_secrets,
    validate_netscape_cookies,
)
from app.rooms import RoomManager
from app.scheduler import EventScheduler, ScheduleEntry
from app.server_lists import ServerListManager
from app.store import StateStore
from app.thumbnails import extract_image_dimensions
from app.transcoder import (
    DSP_LOUDNORM_FILTER,
    DSP_VOCAL_REDUCTION_FILTER,
    SAFE_FFMPEG_PROTOCOL_WHITELIST,
    SAFE_FFMPEG_RW_TIMEOUT_US,
    TranscodeBusyError,
    TranscodeError,
    TranscodeJob,
    TranscodeManager,
    build_dsp_filter_chain,
)
from app.updater import YtdlpUpdater
from app.webhooks import (
    DiscordWebhookDispatcher,
    WebhookError,
    validate_discord_webhook_url,
)

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _make_minimal_jpeg(*, variant: str = "global") -> bytes:
    """Valid minimal 4x4 baseline JPEGs with distinct pixel colors across Pillow, ffmpeg, and passthrough."""
    if variant == "profile":
        return base64.b64decode(
            "/9j//gAQTGF2YzYzLjI0LjEwMAD/2wBDAAgKCgsKCw0NDQ0NDRAPEBAQEBAQEBAQEBASEhIVFRUSEhIQEBISFBQVFRcXFxUVFRUXFxkZGR4eHBwjIyQrKzP/xABNAAEBAAAAAAAAAAAAAAAAAAAABQEBAQEAAAAAAAAAAAAAAAAAAAYHEAEAAAAAAAAAAAAAAAAAAAAAEQEAAAAAAAAAAAAAAAAAAAAA/8AAEQgABAAEAwESAAISAAMSAP/aAAwDAQACEQMRAD8ArjPBfj//2Q=="
        )
    return base64.b64decode(
        "/9j//gAQTGF2YzYzLjI0LjEwMAD/2wBDAAgKCgsKCw0NDQ0NDRAPEBAQEBAQEBAQEBASEhIVFRUSEhIQEBISFBQVFRcXFxUVFRUXFxkZGR4eHBwjIyQrKzP/xABMAAEBAAAAAAAAAAAAAAAAAAAABwEBAQAAAAAAAAAAAAAAAAAAAAQQAQAAAAAAAAAAAAAAAAAAAAARAQAAAAAAAAAAAAAAAAAAAAD/wAARCAAEAAQDARIAAhIAAxIA/9oADAMBAAIRAxEAPwCOCoSj/9k="
    )


class _MockResolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater, *, data_dir: Path | None = None) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"], data_dir=data_dir)

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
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


# ---------------------------------------------------------------------------
# 1. Version, Constants, Settings, Health & Config (v2.0.0)
# ---------------------------------------------------------------------------


def test_v200_version_constants_settings_health_and_config(tmp_path: Path) -> None:
    assert SERVER_VERSION == "2.10.0"
    assert PROTOCOL_VERSION == 1
    assert MAX_LIVE_CHANNELS == 8
    assert MAX_WORLD_PROFILES == 16
    assert MAX_SCHEDULE_ENTRIES == 64
    assert MAX_COOKIES_BYTES == 512 * 1024

    # Backwards-compatible loading of legacy settings JSON
    legacy = ServerSettings.model_validate({"notice": "Legacy v1.9", "enableVocalReduction": True})
    assert legacy.enableLiveIngest is True
    assert legacy.enableAudioDsp is False
    assert legacy.enableAutoLoudnessNorm is False
    assert legacy.enableAutoDj is False
    assert legacy.autoDjDefaultTitle == "24/7 Auto-DJ"
    assert legacy.discordNotifyEvents is True
    assert legacy.discordNotifyCommunity is False
    assert legacy.discordNotifyAlerts is True

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    secret_hook = "https://discord.com/api/webhooks/123456789012345678/super-secret-token-xyz"
    StateStore(data_dir).save_settings(
        ServerSettings(
            enableLiveIngest=True,
            enableAudioDsp=True,
            enableAutoLoudnessNorm=True,
            enableAutoDj=True,
            ytdlpProxyUrl="http://user:topsecret@proxy.example.com:8080",
            ytdlpPoTokenProviderUrl="http://127.0.0.1:4416",
            discordWebhookUrl=secret_hook,
        )
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater, data_dir=data_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )

    with TestClient(app) as client:
        health_resp = client.get("/api/v1/health")
        assert health_resp.status_code == 200
        health_text = health_resp.text
        assert "super-secret-token-xyz" not in health_text
        assert "topsecret" not in health_text

        health = health_resp.json()
        assert health["serverVersion"] == "2.10.0"
        assert health["liveIngestEnabled"] is True
        assert health["audioDspEnabled"] is True
        assert health["autoLoudnessNormEnabled"] is True
        assert health["autoDjEnabled"] is True
        assert health["hasYtdlpCookies"] is False
        assert health["hasDiscordWebhook"] is True

        cfg = client.get("/api/v1/config.json").json()
        _validator("config").validate(cfg)
        assert cfg["serverVersion"] == "2.10.0"
        assert cfg["liveIngestEnabled"] is True
        assert cfg["audioDspEnabled"] is True
        assert cfg["worldProfileSlug"] == ""
        assert cfg["profileDefaultServerListId"] == ""


# ---------------------------------------------------------------------------
# 2. Self-Hosted DJ Live-HLS Ingest & Pull Channels
# ---------------------------------------------------------------------------


def test_live_ingest_auth_ring_buffer_traversal_stale_offline_and_pull(tmp_path: Path) -> None:
    # PBKDF2 hashing & constant-time verification
    h = hash_stream_key("dj-secret-key-42")
    assert h.startswith("pbkdf2_sha256$")
    assert "dj-secret-key-42" not in h
    assert verify_stream_key_hash("dj-secret-key-42", h) is True
    assert verify_stream_key_hash("wrong-key", h) is False

    # Unit test global cache cap & sliding 12-segment retention
    mono = [1000.0]
    lm = LiveChannelManager(
        tmp_path / "unit_live",
        max_segments_per_channel=12,
        max_global_cache_bytes=20_000,
        max_segment_bytes=4096,
        stale_seconds=20.0,
        clock=lambda: mono[0],
    )
    _ch, key1, cmd1 = lm.create_channel(slug="club-main", title="Main Stage", base_url="https://dj.example.com")
    assert key1 in cmd1
    assert "Authorization: Bearer " in cmd1
    persisted = (tmp_path / "unit_live" / "live-channels.json").read_text(encoding="utf-8")
    assert key1 not in persisted
    assert "pbkdf2_sha256$" in persisted

    # Upload manifest + init + 15 segments -> sliding window keeps last 12
    lm.ingest_asset("club-main", "index.m3u8", b"#EXTM3U\n#EXT-X-VERSION:3\n")
    lm.ingest_asset("club-main", "init.mp4", b"ftyp" + b"\x00" * 100)
    for i in range(1, 16):
        lm.ingest_asset("club-main", f"seg_{i:05d}.ts", b"A" * 512)
    ch_dir = tmp_path / "unit_live" / "live-cache" / "club-main"
    segs = sorted(p.name for p in ch_dir.iterdir() if p.name.startswith("seg_"))
    assert len(segs) == 12
    assert segs[0] == "seg_00004.ts"
    assert segs[-1] == "seg_00015.ts"
    assert (ch_dir / "index.m3u8").exists()
    assert (ch_dir / "init.mp4").exists()

    # Global cache cap enforcement across 2nd channel
    lm.create_channel(slug="lounge", title="Lounge", base_url="https://dj.example.com")
    for i in range(1, 12):
        lm.ingest_asset("lounge", f"seg_{i:05d}.ts", b"B" * 2048)
    assert lm.total_cache_bytes() <= 20_000

    # Oversized segment -> 413; traversal filename -> 400
    with pytest.raises(LiveIngestError) as exc_413:
        lm.ingest_asset("club-main", "seg_huge.ts", b"X" * 5000)
    assert exc_413.value.status_code == 413

    with pytest.raises(LiveIngestError) as exc_bad_name:
        lm.ingest_asset("club-main", "../evil.ts", b"data")
    assert exc_bad_name.value.status_code == 400

    # End-to-end API tests
    api_mono = [500.0]
    data_dir = tmp_path / "api_state"
    ytdlp_dir = tmp_path / "ytdlp"
    live_mgr = LiveChannelManager(data_dir, stale_seconds=20.0, clock=lambda: api_mono[0])
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater, data_dir=data_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        live_manager=live_mgr,
        enable_background_tasks=False,
    )

    with TestClient(app, base_url="https://relay.example.com") as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}

        # Unauthorized internal routes -> 403
        assert client.get("/api/v1/internal/live/channels").status_code == 403
        assert client.post("/api/v1/internal/live/channels", json={"slug": "dj-1", "title": "DJ"}).status_code == 403

        # Create push channel
        r_create = client.post(
            "/api/v1/internal/live/channels",
            headers=auth,
            json={"slug": "club-dj", "title": "Club DJ Live"},
        )
        assert r_create.status_code == 201
        created = r_create.json()
        stream_key = created["streamKey"]
        assert len(stream_key) >= 16
        assert stream_key in created["ffmpegPushCommand"]

        # Admin GET must NEVER return plaintext key
        admin_list = client.get("/api/v1/internal/live/channels", headers=auth).json()
        assert admin_list["ok"] is True
        assert stream_key not in json.dumps(admin_list)
        assert "<STREAM_KEY>" in admin_list["channels"][0]["ffmpegPushCommand"]

        # Offline before any ingest -> 404 on playback
        assert client.get("/api/v1/live/club-dj/index.m3u8").status_code == 404

        # Ingest auth checks: missing -> 401, wrong -> 403
        assert client.put("/api/v1/live/ingest/club-dj/index.m3u8", content=b"#EXTM3U\n").status_code == 401
        assert (
            client.put(
                "/api/v1/live/ingest/club-dj/index.m3u8",
                headers={"Authorization": "Bearer wrong-key"},
                content=b"#EXTM3U\n",
            ).status_code
            == 403
        )

        # Bad filename -> 400
        assert (
            client.put(
                "/api/v1/live/ingest/club-dj/evil.html",
                headers={"Authorization": f"Bearer {stream_key}"},
                content=b"<html></html>",
            ).status_code
            == 400
        )

        # Valid Bearer ingest + ?key= ingest
        m3u8_body = b"#EXTM3U\n#EXT-X-VERSION:3\n#EXTINF:2.0,\nseg_00001.ts\n"
        r_put1 = client.put(
            "/api/v1/live/ingest/club-dj/index.m3u8",
            headers={"Authorization": f"Bearer {stream_key}"},
            content=m3u8_body,
        )
        assert r_put1.status_code == 200
        assert r_put1.json()["isLive"] is True

        r_put2 = client.put(
            f"/api/v1/live/ingest/club-dj/seg_00001.ts?key={stream_key}",
            content=b"\x47" * 188,
        )
        assert r_put2.status_code == 200

        # Public listing shows ON AIR without secrets
        pub = client.get("/api/v1/live/channels").json()
        assert pub["enabled"] is True
        assert len(pub["channels"]) == 1
        assert pub["channels"][0]["slug"] == "club-dj"
        assert pub["channels"][0]["isLive"] is True
        assert pub["channels"][0]["mode"] == "push"
        assert pub["channels"][0]["playbackUrl"] == "https://relay.example.com/api/v1/live/club-dj/index.m3u8"
        assert stream_key not in json.dumps(pub)

        # Public playback rewrites relative segment URIs to absolute HTTPS URLs & sets no-store Cache-Control
        r_m3u8 = client.get("/api/v1/live/club-dj/index.m3u8")
        assert r_m3u8.status_code == 200
        assert r_m3u8.text == (
            "#EXTM3U\n#EXT-X-VERSION:3\n#EXTINF:2.0,\n"
            "https://relay.example.com/api/v1/live/club-dj/seg_00001.ts\n"
        )
        assert "no-store" in r_m3u8.headers["cache-control"]
        assert "max-age=0" in r_m3u8.headers["cache-control"]

        r_seg = client.get("/api/v1/live/club-dj/seg_00001.ts")
        assert r_seg.status_code == 200
        assert r_seg.content == b"\x47" * 188

        # Staleness > 20s -> flips offline & playback 404
        api_mono[0] += 25.0
        assert client.get("/api/v1/live/club-dj/index.m3u8").status_code == 404
        pub_stale = client.get("/api/v1/live/channels").json()
        assert pub_stale["channels"][0]["isLive"] is False

        # Rotate key: old rejected, new accepted
        r_rot = client.post("/api/v1/internal/live/channels/club-dj/rotate", headers=auth)
        assert r_rot.status_code == 200
        new_key = r_rot.json()["streamKey"]
        assert new_key != stream_key
        assert (
            client.put(
                "/api/v1/live/ingest/club-dj/index.m3u8",
                headers={"Authorization": f"Bearer {stream_key}"},
                content=m3u8_body,
            ).status_code
            == 403
        )
        assert (
            client.put(
                "/api/v1/live/ingest/club-dj/index.m3u8",
                headers={"Authorization": f"Bearer {new_key}"},
                content=m3u8_body,
            ).status_code
            == 200
        )

        # Pull channel: SSRF blocked, valid pull redirects 302
        assert (
            client.post(
                "/api/v1/internal/live/channels",
                headers=auth,
                json={"slug": "bad-pull", "title": "Bad", "pullUrl": "http://127.0.0.1:8080/live.m3u8"},
            ).status_code
            == 400
        )
        r_pull = client.post(
            "/api/v1/internal/live/channels",
            headers=auth,
            json={
                "slug": "ext-radio",
                "title": "External HLS",
                "pullUrl": "https://cdn.example.com/radio/live.m3u8",
            },
        )
        assert r_pull.status_code == 201
        r_pull_play = client.get("/api/v1/live/ext-radio/index.m3u8", follow_redirects=False)
        assert r_pull_play.status_code == 302
        assert r_pull_play.headers["location"] == "https://cdn.example.com/radio/live.m3u8"
        assert "no-store" in r_pull_play.headers["cache-control"]

        # Delete channel
        assert client.delete("/api/v1/internal/live/channels/club-dj", headers=auth).status_code == 200
        assert client.get("/api/v1/live/club-dj/index.m3u8").status_code == 404


# ---------------------------------------------------------------------------
# 3. Democratic Upvote Queue & DSP Room Metadata
# ---------------------------------------------------------------------------


def test_democratic_upvote_queue_and_dsp_room_metadata(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater, data_dir=data_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )
    room_validator = _validator("room_state")

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        # Reject invalid pitch or speed
        assert (
            client.post(
                "/api/v1/rooms/0/enqueue",
                json={"url": "https://cdn.example.com/a.mp3", "pitchSemitones": 6},
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/api/v1/rooms/0/enqueue",
                json={"url": "https://cdn.example.com/a.mp3", "playbackSpeed": 1.75},
            ).status_code
            == 400
        )

        # Enqueue 4 tracks (seq 1..4) with DSP metadata
        for idx in range(1, 5):
            r = client.post(
                "/api/v1/rooms/0/enqueue",
                json={
                    "url": f"https://cdn.example.com/track{idx}.mp3",
                    "title": f"Track {idx}",
                    "mediaType": "audio",
                    "pitchSemitones": -2 if idx == 2 else 0,
                    "playbackSpeed": 1.25 if idx == 3 else 1.0,
                    "normalizeAudio": idx == 4,
                },
            )
            assert r.status_code == 201

        # Reject SSRF autoDjUrl on /meta
        assert (
            client.post(
                "/api/v1/rooms/0/meta",
                json={"autoDjUrl": "http://127.0.0.1/internal.mp3"},
            ).status_code
            == 400
        )

        # Enable upvoteQueueEnabled & set Auto-DJ override
        meta = client.post(
            "/api/v1/rooms/0/meta",
            json={
                "upvoteQueueEnabled": True,
                "autoDjUrl": "https://cdn.example.com/chill.mp3",
                "autoDjTitle": "Lounge Radio",
            },
        )
        assert meta.status_code == 200
        assert meta.json()["upvoteQueueEnabled"] is True
        assert meta.json()["autoDjTitle"] == "Lounge Radio"

        # Vote seq 3 from two distinct clients (plus duplicate from client A -> stays 2)
        v1 = client.post(
            "/api/v1/rooms/0/items/3/vote",
            json={"vote": 1},
            headers={"X-Forwarded-For": "198.51.100.1"},
        )
        assert v1.status_code == 200
        assert v1.json()["votes"] == 1
        assert v1.json()["voted"] is True

        v_dup = client.post(
            "/api/v1/rooms/0/items/3/vote",
            json={"vote": 1},
            headers={"X-Forwarded-For": "198.51.100.1"},
        )
        assert v_dup.json()["votes"] == 1  # Deduplicated per client!

        v2 = client.post(
            "/api/v1/rooms/0/items/3/vote",
            json={"vote": 1},
            headers={"X-Forwarded-For": "198.51.100.2"},
        )
        assert v2.json()["votes"] == 2

        # Vote seq 4 once -> order must pin seq 1 at index 0, then [3 (2 votes), 4 (1 vote), 2 (0 votes)]
        v3 = client.post(
            "/api/v1/rooms/0/items/4/vote",
            json={"vote": 1},
            headers={"X-Forwarded-For": "198.51.100.1"},
        )
        assert v3.status_code == 200
        state = v3.json()["state"]
        room_validator.validate(state)
        assert [it["seq"] for it in state["items"]] == [1, 3, 4, 2]
        assert "voter_keys" not in json.dumps(state)

        # Verify DSP metadata persisted on items
        by_seq = {it["seq"]: it for it in state["items"]}
        assert by_seq[2]["pitchSemitones"] == -2
        assert by_seq[3]["playbackSpeed"] == 1.25
        assert by_seq[4]["normalizeAudio"] is True

        # Remove vote on seq 3 twice -> drops below seq 4 -> order becomes [1, 4, 2, 3]
        client.post(
            "/api/v1/rooms/0/items/3/vote",
            json={"vote": 0},
            headers={"X-Forwarded-For": "198.51.100.1"},
        )
        v_rem = client.post(
            "/api/v1/rooms/0/items/3/vote",
            json={"vote": 0},
            headers={"X-Forwarded-For": "198.51.100.2"},
        )
        assert v_rem.json()["votes"] == 0
        assert [it["seq"] for it in v_rem.json()["state"]["items"]] == [1, 4, 2, 3]

        # Clear room resets upvoteQueueEnabled & autoDj fields
        assert client.delete("/api/v1/rooms/0").status_code == 200
        cleared_state = client.get("/api/v1/rooms/0/state.json?peek=true").json()
        assert cleared_state["upvoteQueueEnabled"] is False
        assert cleared_state["autoDjUrl"] == ""
        assert cleared_state["autoDjTitle"] == ""


# ---------------------------------------------------------------------------
# 4. 24/7 Auto-DJ Fallback & Event Timetable Scheduler
# ---------------------------------------------------------------------------


def test_event_scheduler_and_auto_dj_deterministic_ticks(tmp_path: Path) -> None:
    mono = [100.0]
    wall = [1760000000.0]
    rm = RoomManager(max_rooms=16, clock=lambda: mono[0], wall_clock=lambda: wall[0])
    sched = EventScheduler(tmp_path / "sched_state", auto_dj_cooldown_seconds=60.0)

    # Create Monday (0) 20:00 UTC schedule for room 2 with Event-Sync
    rule = sched.upsert_schedule(
        ScheduleEntry(
            name="Monday Cinema Night",
            enabled=True,
            dayOfWeek=0,
            startTime="20:00",
            roomId=2,
            sourceUrl="https://cdn.example.com/cinema.mp4",
            title="Feature Film",
            mediaType="video",
            enableEventSync=True,
        )
    )
    assert rule.id
    assert len(sched.list_schedules()) == 1

    settings = ServerSettings(
        enableAutoDj=True,
        autoDjDefaultUrl="https://cdn.example.com/autodj.mp3",
        autoDjDefaultTitle="Club 24/7 Radio",
    )

    # Mark room 0 & room 1 as connected via VRChat poll; room 1 has custom room Auto-DJ override
    rm.get_state(0, mark_polled=True)
    rm.get_state(1, mark_polled=True)
    rm.configure_room_policy(1, auto_dj_url="https://cdn.example.com/room1-dj.mp3", auto_dj_title="Room 1 Synth")

    # 2026-12-14 is a Monday (weekday == 0)
    t_before = datetime(2026, 12, 14, 19, 59, 0, tzinfo=timezone.utc)
    res_before = sched.tick_once(t_before, settings=settings, room_manager=rm)
    assert res_before["scheduledTriggered"] == []
    assert len(res_before["autoDjTriggered"]) == 2
    st0 = rm.get_state(0, mark_polled=False)
    st1 = rm.get_state(1, mark_polled=False)
    assert st0["items"][0]["title"] == "Club 24/7 Radio"
    assert st1["items"][0]["title"] == "Room 1 Synth"

    # Clear room 0 and tick 30s later -> blocked by 60s Auto-DJ cooldown!
    rm.clear_room(0)
    t_cool = datetime(2026, 12, 14, 19, 59, 30, tzinfo=timezone.utc)
    res_cool = sched.tick_once(t_cool, settings=settings, room_manager=rm)
    assert res_cool["autoDjTriggered"] == []
    assert len(rm.get_state(0, mark_polled=False)["items"]) == 0

    # Tick at Monday 20:00:05 UTC (>60s since 19:59:00) -> fires BOTH schedule on room 2 AND Auto-DJ on room 0!
    t_event = datetime(2026, 12, 14, 20, 0, 5, tzinfo=timezone.utc)
    res_ev = sched.tick_once(t_event, settings=settings, room_manager=rm)
    assert len(res_ev["scheduledTriggered"]) == 1
    assert res_ev["scheduledTriggered"][0]["rooms"] == [2]
    st2 = rm.get_state(2, mark_polled=False)
    assert st2["eventSyncEnabled"] is True
    assert st2["items"][0]["title"] == "Feature Film"
    assert len(res_ev["autoDjTriggered"]) == 1
    assert res_ev["autoDjTriggered"][0]["room"] == 0

    # Second tick in same minute (20:00:35) MUST be idempotent (zero duplicate scheduled enqueues)
    t_event_dup = datetime(2026, 12, 14, 20, 0, 35, tzinfo=timezone.utc)
    res_dup = sched.tick_once(t_event_dup, settings=settings, room_manager=rm)
    assert res_dup["scheduledTriggered"] == []
    assert len(rm.get_state(2, mark_polled=False)["items"]) == 1

    # Internal schedules API CRUD & zero-trust auth
    data_dir = tmp_path / "api_sched"
    ytdlp_dir = tmp_path / "ytdlp_sched"
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater, data_dir=data_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )
    with TestClient(app) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}
        assert client.get("/api/v1/internal/schedules").status_code == 403
        assert (
            client.post(
                "/api/v1/internal/schedules",
                headers=auth,
                json={
                    "name": "Bad SSRF",
                    "dayOfWeek": "*",
                    "startTime": "12:00",
                    "roomId": 0,
                    "sourceUrl": "http://127.0.0.1/secret.mp4",
                },
            ).status_code
            == 400
        )
        r_save = client.post(
            "/api/v1/internal/schedules",
            headers=auth,
            json={
                "name": "Daily Opening",
                "enabled": True,
                "dayOfWeek": "*",
                "startTime": "18:30",
                "roomId": -1,
                "sourceUrl": "https://cdn.example.com/opening.mp3",
                "title": "Opening Set",
                "mediaType": "auto",
                "enableEventSync": False,
            },
        )
        assert r_save.status_code == 200
        assert r_save.json()["schedule"]["mediaType"] == "audio"
        sched_id = r_save.json()["schedule"]["id"]

        # Regression: mediaType="auto" infers live for Twitch channels and rejects invalid strings
        r_live_auto = client.post(
            "/api/v1/internal/schedules",
            headers=auth,
            json={
                "name": "Live DJ Auto",
                "enabled": True,
                "dayOfWeek": "0",
                "startTime": "21:00",
                "roomId": 0,
                "sourceUrl": "https://www.twitch.tv/monstercat",
                "title": "Live Stream",
                "mediaType": "auto",
                "enableEventSync": True,
            },
        )
        assert r_live_auto.status_code == 200
        assert r_live_auto.json()["schedule"]["mediaType"] == "live"
        live_sched_id = r_live_auto.json()["schedule"]["id"]

        assert (
            client.post(
                "/api/v1/internal/schedules",
                headers=auth,
                json={
                    "name": "Invalid Type",
                    "dayOfWeek": "*",
                    "startTime": "12:00",
                    "roomId": 0,
                    "sourceUrl": "https://cdn.example.com/a.mp4",
                    "mediaType": "invalid_kind",
                },
            ).status_code
            == 400
        )

        assert len(client.get("/api/v1/internal/schedules", headers=auth).json()["schedules"]) == 2
        assert client.delete(f"/api/v1/internal/schedules/{sched_id}", headers=auth).status_code == 200
        assert client.delete(f"/api/v1/internal/schedules/{live_sched_id}", headers=auth).status_code == 200
        assert client.get("/api/v1/internal/schedules", headers=auth).json()["schedules"] == []


# ---------------------------------------------------------------------------
# 5. Opt-In Audio DSP (loudnorm, playback speed, karaoke pitch-shift)
# ---------------------------------------------------------------------------


def test_audio_dsp_filter_chain_transcoder_and_fail_open(tmp_path: Path) -> None:
    af_all, vf_all = build_dsp_filter_chain(
        vocal_reduce=True,
        pitch_semitones=2,
        playback_speed=1.25,
        normalize_audio=True,
        is_video=False,
    )
    assert DSP_VOCAL_REDUCTION_FILTER in af_all
    assert "asetrate=48000*" in af_all
    assert "aresample=48000" in af_all
    assert "atempo=1.25" in af_all
    assert DSP_LOUDNORM_FILTER in af_all
    assert vf_all is None

    af_vid, vf_vid = build_dsp_filter_chain(
        vocal_reduce=False,
        pitch_semitones=-3,
        playback_speed=1.5,
        normalize_audio=False,
        is_video=True,
    )
    assert "atempo=1.5" in af_vid
    assert vf_vid == "setpts=PTS/1.5"

    with pytest.raises(TranscodeError):
        build_dsp_filter_chain(pitch_semitones=5)
    with pytest.raises(TranscodeError):
        build_dsp_filter_chain(playback_speed=2.0)

    tc = TranscodeManager(
        work_dir=tmp_path / "tc",
        max_concurrent_transcodes=1,
        dns_resolver=lambda _: ["93.184.216.34"],
        ffmpeg_path="/usr/bin/ffmpeg",
    )
    cmd_vid = tc.build_audio_dsp_hls_command(
        "https://cdn.example.com/movie.mp4",
        tmp_path / "out",
        playback_speed=1.25,
        normalize_audio=True,
        is_video=True,
    )
    assert "-protocol_whitelist" in cmd_vid and SAFE_FFMPEG_PROTOCOL_WHITELIST in cmd_vid
    assert "-rw_timeout" in cmd_vid and SAFE_FFMPEG_RW_TIMEOUT_US in cmd_vid
    assert "-vf" in cmd_vid and "setpts=PTS/1.25" in cmd_vid
    assert "-af" in cmd_vid

    # Distinct DSP tuples produce distinct cache keys
    k1 = tc.compute_audio_dsp_job_key("https://cdn.example.com/a.mp3", pitch_semitones=1)
    k2 = tc.compute_audio_dsp_job_key("https://cdn.example.com/a.mp3", pitch_semitones=2)
    assert k1 != k2

    # End-to-end API DSP routing + fail-open + auto loudness norm
    data_dir = tmp_path / "dsp_state"
    ytdlp_dir = tmp_path / "dsp_ytdlp"
    StateStore(data_dir).save_settings(
        ServerSettings(
            enableMobileTranscode=False,
            enableVocalReduction=False,
            enableAudioDsp=True,
            enableAutoLoudnessNorm=False,
        )
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater, data_dir=data_dir)
    tc_app = TranscodeManager(
        work_dir=tmp_path / "tc_app",
        dns_resolver=lambda _: ["93.184.216.34"],
        ffmpeg_path="/usr/bin/ffmpeg",
    )

    job_key = tc_app.compute_audio_dsp_job_key(
        "https://cdn.example.com/song.mp3",
        pitch_semitones=2,
        playback_speed=1.25,
        normalize_audio=True,
        is_video=False,
    )
    job_dir = tc_app.work_dir / job_key
    job_dir.mkdir(parents=True, exist_ok=True)
    m3u8 = job_dir / "index.m3u8"
    m3u8.write_text("#EXTM3U\n#EXT-X-VERSION:3\nseg_00000.ts\n", encoding="utf-8")
    fake_job = TranscodeJob(
        job_key=job_key,
        source_url="https://cdn.example.com/song.mp3",
        output_dir=job_dir,
        playlist_path=m3u8,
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
                "url": "https://cdn.example.com/song.mp3",
                "title": "Pitch Shifted",
                "mediaType": "audio",
                "pitchSemitones": 2,
                "playbackSpeed": 1.25,
                "normalizeAudio": True,
            },
        )
        assert enq.status_code == 201
        dyn_slot = enq.json()["dynSlot"]

        with patch.object(tc_app, "ensure_audio_dsp_job", new=AsyncMock(return_value=fake_job)) as mock_dsp:
            r = client.get(f"/api/v1/dyn/pc/{dyn_slot}", follow_redirects=False)
            assert r.status_code == 302
            assert r.headers["x-vrvideo-transcode"] == "audio-dsp"
            assert r.headers["location"] == f"https://relay.example.com/api/v1/transcode/{job_key}/index.m3u8"
            mock_dsp.assert_awaited_once()

        # Transcode endpoint serves asset when enableAudioDsp=True
        assert client.get(f"/api/v1/transcode/{job_key}/index.m3u8").status_code == 200

        # Fail-open when transcoder busy
        with patch.object(tc_app, "ensure_audio_dsp_job", new=AsyncMock(side_effect=TranscodeBusyError())):
            r_busy = client.get(f"/api/v1/dyn/pc/{dyn_slot}", follow_redirects=False)
            assert r_busy.status_code == 302
            assert r_busy.headers["location"] == "https://cdn.example.com/song.mp3"
            assert "x-vrvideo-transcode" not in r_busy.headers

        # Disabled -> direct redirect & 403 on transcode asset
        app.state.runtime.settings.enableAudioDsp = False
        r_off = client.get(f"/api/v1/dyn/pc/{dyn_slot}", follow_redirects=False)
        assert r_off.status_code == 302
        assert r_off.headers["location"] == "https://cdn.example.com/song.mp3"
        assert client.get(f"/api/v1/transcode/{job_key}/index.m3u8").status_code == 403


# ---------------------------------------------------------------------------
# 6. YouTube Anti-Bot Diagnostics, Cookies, PO-Token & Platform Hints
# ---------------------------------------------------------------------------


def test_ytdlp_cookies_diagnostics_redaction_and_platform_hints(tmp_path: Path) -> None:
    # Platform hints
    assert infer_media_type_hint("https://vimeo.com/123456789") == "video"
    assert infer_media_type_hint("https://vimeo.com/event/99999") == "live"
    assert infer_media_type_hint("https://peertube.example.org/w/abc123XYZ") == "video"
    assert infer_media_type_hint("https://peertube.example.org/videos/watch/abcd-1234-efgh") == "video"
    assert infer_media_type_hint("https://www.bilibili.com/video/BV1xx411c7mD") == "video"
    assert infer_media_type_hint("https://live.bilibili.com/12345") == "live"
    assert infer_media_type_hint("https://www.nicovideo.jp/watch/sm9") == "video"
    assert infer_media_type_hint("https://live.nicovideo.jp/watch/lv123") == "live"
    assert infer_media_type_hint("https://clips.twitch.tv/FunnyClip") == "video"
    assert infer_media_type_hint("https://www.twitch.tv/videos/123456") == "video"
    assert infer_media_type_hint("https://www.twitch.tv/djchannel") == "live"

    # Netscape cookie validator
    valid_cookies = (
        "# Netscape HTTP Cookie File\n"
        ".youtube.com\tTRUE\t/\tTRUE\t1893456000\tSID\tvalue123\n"
        "#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t1893456000\tHSID\tvalue456\n"
    )
    norm, count = validate_netscape_cookies(valid_cookies)
    assert count == 2
    assert "SID\tvalue123" in norm

    with pytest.raises(ValueError):
        validate_netscape_cookies("not a valid cookie file at all")

    # Secret redaction
    s_cfg = ServerSettings(
        ytdlpProxyUrl="http://alice:superpass@proxy.example.com:8888",
        ytdlpPoTokenProviderUrl="http://127.0.0.1:4416/pot?token=mysecret",
    )
    redacted = redact_secrets(
        "ERROR via http://alice:superpass@proxy.example.com:8888 and http://127.0.0.1:4416/pot?token=mysecret",
        s_cfg,
    )
    assert "superpass" not in redacted
    assert "mysecret" not in redacted

    # API tests: upload cookies, check health, build_auth_args, diagnostic probe, delete cookies
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    StateStore(data_dir).save_settings(s_cfg)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"], data_dir=data_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )

    with TestClient(app) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}

        assert client.post("/api/v1/internal/ytdlp/cookies", json={"cookies": valid_cookies}).status_code == 403
        assert (
            client.post("/api/v1/internal/ytdlp/cookies", headers=auth, json={"cookies": "garbage"}).status_code == 400
        )

        r_up = client.post("/api/v1/internal/ytdlp/cookies", headers=auth, json={"cookies": valid_cookies})
        assert r_up.status_code == 200
        assert r_up.json()["hasYtdlpCookies"] is True
        assert r_up.json()["cookieCount"] == 2

        cookie_path = data_dir / "ytdlp-cookies.txt"
        assert cookie_path.exists()
        if os.name == "posix":
            assert stat.S_IMODE(cookie_path.stat().st_mode) == 0o600

        assert client.get("/api/v1/health").json()["hasYtdlpCookies"] is True

        cli_args = resolver.build_auth_args(s_cfg)
        assert "--cookies" in cli_args
        assert "--proxy" in cli_args
        assert "--extractor-args" in cli_args
        assert any("youtubepot-bgutilhttp:base_url=" in a for a in cli_args)

        # Diagnostic probe success
        fake_info = {"title": "Test Video", "duration": 215, "formats": [{"id": "1"}, {"id": "2"}]}
        with patch.object(resolver, "_run_ytdlp_json", new=AsyncMock(return_value=fake_info)):
            r_ok = client.post(
                "/api/v1/internal/ytdlp/test",
                headers=auth,
                json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
            )
            assert r_ok.status_code == 200
            pj = r_ok.json()
            assert pj["ok"] is True
            assert pj["title"] == "Test Video"
            assert pj["formatCount"] == 2
            assert pj["hasCookies"] is True
            assert pj["botDetectionSuspected"] is False

        # Diagnostic probe bot-check detection + redaction
        bot_err = ExtractionError(
            "Upstream platform requested verification (bot check).",
            stderr="ERROR: Sign in to confirm you're not a bot via http://alice:superpass@proxy.example.com:8888",
        )
        with patch.object(resolver, "_run_ytdlp_json", new=AsyncMock(side_effect=bot_err)):
            r_bot = client.post(
                "/api/v1/internal/ytdlp/test",
                headers=auth,
                json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
            )
            assert r_bot.status_code == 200
            bj = r_bot.json()
            assert bj["ok"] is False
            assert bj["botDetectionSuspected"] is True
            assert "superpass" not in bj["errorSummary"]

        # SSRF blocked on test probe
        assert (
            client.post(
                "/api/v1/internal/ytdlp/test",
                headers=auth,
                json={"url": "http://127.0.0.1/private"},
            ).status_code
            == 400
        )

        # Delete cookies
        r_del = client.delete("/api/v1/internal/ytdlp/cookies", headers=auth)
        assert r_del.status_code == 200
        assert r_del.json()["hasYtdlpCookies"] is False
        assert client.get("/api/v1/health").json()["hasYtdlpCookies"] is False


# ---------------------------------------------------------------------------
# 7. Discord Webhooks Validation, Debounce, Spike Alerts & Test Endpoint
# ---------------------------------------------------------------------------


def test_discord_webhooks_validation_debounce_and_test_endpoint(tmp_path: Path) -> None:
    valid_hook = "https://discord.com/api/webhooks/123456789012345678/abcDEF_123456"
    assert validate_discord_webhook_url(valid_hook) == valid_hook
    assert (
        validate_discord_webhook_url("https://discordapp.com/api/webhooks/12345/token-1")
        == "https://discordapp.com/api/webhooks/12345/token-1"
    )
    for bad in (
        "http://discord.com/api/webhooks/123/abc",
        "https://evil.example.com/api/webhooks/123/abc",
        "https://discord.com.evil.com/api/webhooks/123/abc",
        "https://discord.com/api/v10/channels/123",
    ):
        with pytest.raises(WebhookError):
            validate_discord_webhook_url(bad)

    sent_payloads: list[dict] = []

    def handler(req: httpx.Request) -> httpx.Response:
        sent_payloads.append(json.loads(req.content.decode("utf-8")))
        return httpx.Response(204)

    mono = [100.0]
    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    dispatcher = DiscordWebhookDispatcher(
        http_client=mock_http,
        dns_resolver=lambda _: ["162.159.135.232"],
        clock=lambda: mono[0],
    )
    settings = ServerSettings(
        discordWebhookUrl=valid_hook,
        discordNotifyEvents=True,
        discordNotifyCommunity=True,
        discordNotifyAlerts=True,
    )

    async def _exercise_debounce() -> None:
        assert await dispatcher.notify("events", title="Ev 1", description="A", settings=settings) is True
        # Within 30s debounce -> suppressed
        mono[0] += 10.0
        assert await dispatcher.notify("events", title="Ev 2", description="B", settings=settings) is False
        # Past 30s debounce -> delivered
        mono[0] += 25.0
        assert await dispatcher.notify("events", title="Ev 3", description="C", settings=settings) is True
        # Rolling 5-error spike triggers alerts webhook
        for _ in range(4):
            assert dispatcher.record_ytdlp_error(settings, error_message="generic fail") is False
        assert dispatcher.record_ytdlp_error(settings, error_message="generic fail") is True
        await asyncio.sleep(0.05)

    asyncio.run(_exercise_debounce())
    assert len(sent_payloads) == 3  # Ev 1, Ev 3, and 5-error spike Alert

    # Internal webhook test endpoint
    data_dir = tmp_path / "wh_state"
    ytdlp_dir = tmp_path / "wh_ytdlp"
    StateStore(data_dir).save_settings(settings)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater, data_dir=data_dir)
    mock_http2 = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        http_client=mock_http2,
        enable_background_tasks=False,
    )
    with TestClient(app) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}
        assert client.post("/api/v1/internal/webhooks/test").status_code == 403
        assert (
            client.post(
                "/api/v1/internal/webhooks/test",
                headers=auth,
                json={"webhookUrl": "https://evil.example.com/api/webhooks/1/2"},
            ).status_code
            == 400
        )
        r_test = client.post("/api/v1/internal/webhooks/test", headers=auth, json={})
        assert r_test.status_code == 200
        assert r_test.json()["ok"] is True
        assert r_test.json()["statusCode"] == 204


# ---------------------------------------------------------------------------
# 8. Plex & Subsonic / Navidrome Server List Adapters & Redaction
# ---------------------------------------------------------------------------


def test_plex_and_subsonic_server_list_adapters_and_redaction(tmp_path: Path) -> None:
    subsonic_auth_seen: list[dict[str, str]] = []
    plex_headers_seen: list[str] = []

    def media_handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "plex.example.com":
            plex_headers_seen.append(req.headers.get("x-plex-token", ""))
            return httpx.Response(
                200,
                json={
                    "MediaContainer": {
                        "Metadata": [
                            {
                                "type": "movie",
                                "title": "Cyber Horizon",
                                "year": 2025,
                                "duration": 5400000,
                                "thumb": "/library/metadata/10/thumb/1",
                                "Genre": [{"tag": "Sci-Fi"}],
                                "Media": [{"Part": [{"key": "/library/parts/10/1/cyber.mp4"}]}],
                            },
                            {
                                "type": "episode",
                                "title": "Pilot",
                                "grandparentTitle": "Star Voyage",
                                "parentIndex": 1,
                                "index": 1,
                                "duration": 2700000,
                                "Media": [{"Part": [{"key": "/library/parts/11/1/s01e01.mp4"}]}],
                            },
                            {
                                "type": "track",
                                "title": "Neon Pulse",
                                "grandparentTitle": "Synth Artist",
                                "parentTitle": "Night Drive",
                                "duration": 210000,
                                "Media": [{"Part": [{"key": "/library/parts/12/1/neon.mp3"}]}],
                            },
                        ]
                    }
                },
            )
        if req.url.host == "navidrome.example.com":
            q = dict(req.url.params)
            subsonic_auth_seen.append(q)
            if req.url.path == "/rest/getAlbumList2":
                return httpx.Response(
                    200,
                    json={
                        "subsonic-response": {
                            "status": "ok",
                            "albumList2": {
                                "album": [
                                    {"id": "alb1", "name": "Vapor Dreams", "artist": "DJ Wave", "coverArt": "al-1"}
                                ]
                            },
                        }
                    },
                )
            if req.url.path == "/rest/getAlbum":
                return httpx.Response(
                    200,
                    json={
                        "subsonic-response": {
                            "status": "ok",
                            "album": {
                                "id": "alb1",
                                "name": "Vapor Dreams",
                                "artist": "DJ Wave",
                                "song": [
                                    {
                                        "id": "tr1",
                                        "title": "Midnight Drive",
                                        "artist": "DJ Wave",
                                        "album": "Vapor Dreams",
                                        "duration": 195,
                                        "coverArt": "tr-1",
                                    }
                                ],
                            },
                        }
                    },
                )
        return httpx.Response(404)

    # Confirm normal YouTube URLs keep ?t= intact while Subsonic/Plex creds are stripped
    assert ServerListManager._strip_api_key("https://www.youtube.com/watch?v=abc123&t=42") == (
        "https://www.youtube.com/watch?v=abc123&t=42"
    )

    data_dir = tmp_path / "sl_state"
    ytdlp_dir = tmp_path / "sl_ytdlp"
    store = StateStore(data_dir)
    store.save_server_list_sources(
        [
            ServerListSourceConfig(
                id="plex-lib",
                title="Plex Library",
                kind="plex",
                baseUrl="https://plex.example.com",
                apiKey="PLEX_SECRET_999",
                sectionId="2",
            ),
            ServerListSourceConfig(
                id="navi-music",
                title="Navidrome Music",
                kind="subsonic",
                baseUrl="https://navidrome.example.com",
                username="djadmin",
                apiKey="SUBSONIC_PASS_777",
            ),
        ]
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater, data_dir=data_dir)
    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(media_handler))
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        http_client=mock_http,
        enable_background_tasks=False,
    )

    with TestClient(app) as client:
        idx = client.get("/api/v1/server-lists/index.json").json()
        _validator("server_lists_index").validate(idx)
        assert [lst["kind"] for lst in idx["lists"]] == ["plex", "subsonic"]
        assert idx["totalItems"] == 4

        page0_resp = client.get("/api/v1/server-lists/p/0.json")
        assert page0_resp.status_code == 200
        # ZERO credential leakage in public JSON!
        assert "PLEX_SECRET_999" not in page0_resp.text
        assert "SUBSONIC_PASS_777" not in page0_resp.text
        assert "djadmin" not in page0_resp.text

        items = page0_resp.json()["items"]
        by_title = {it["title"]: it for it in items}
        assert by_title["Cyber Horizon (2025)"]["mediaType"] == "video"
        assert by_title["Cyber Horizon (2025)"]["hasThumbnail"] is True
        assert by_title["Star Voyage S01E01 - Pilot"]["seriesName"] == "Star Voyage"
        assert by_title["Neon Pulse"]["mediaType"] == "audio"
        assert by_title["Midnight Drive"]["mediaType"] == "audio"
        assert by_title["Midnight Drive"]["hasThumbnail"] is True

        # Verify OpenSubsonic salted MD5 auth was sent upstream
        assert plex_headers_seen == ["PLEX_SECRET_999"]
        assert subsonic_auth_seen
        first_q = subsonic_auth_seen[0]
        assert first_q["u"] == "djadmin"
        assert first_q["v"] == "1.16.1"
        assert first_q["c"] == "vrvideo"
        assert first_q["t"] == hashlib.md5(f"SUBSONIC_PASS_777{first_q['s']}".encode("utf-8")).hexdigest()

        # Direct passthrough on /api/v1/s/pc/{slot} (never hits yt-dlp)
        navi_slot = by_title["Midnight Drive"]["slot"]
        r_play = client.get(f"/api/v1/s/pc/{navi_slot}", follow_redirects=False)
        assert r_play.status_code == 302
        assert r_play.headers["location"].startswith("https://navidrome.example.com/rest/stream?")
        assert r_play.headers["x-vrvideo-media-type"] == "audio"


# ---------------------------------------------------------------------------
# 9. Multi-Tenant World Profiles & Per-Profile Branding
# ---------------------------------------------------------------------------


def test_multi_tenant_world_profiles_and_branding_fallback(tmp_path: Path) -> None:
    data_dir = tmp_path / "prof_state"
    ytdlp_dir = tmp_path / "prof_ytdlp"
    StateStore(data_dir).save_settings(ServerSettings(notice="Global Default Notice"))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater, data_dir=data_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )

    global_jpg = _make_minimal_jpeg(variant="global")
    profile_jpg = _make_minimal_jpeg(variant="profile")

    with TestClient(app) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}

        assert client.get("/api/v1/internal/profiles").status_code == 403
        assert client.get("/api/v1/profiles/club-vr/config.json").status_code == 404

        # Create profile
        r_save = client.post(
            "/api/v1/internal/profiles",
            headers=auth,
            json={
                "slug": "club-vr",
                "name": "Club VR World",
                "notice": "Welcome to Club VR!",
                "defaultServerListId": "navi-music",
                "autoDjUrl": "https://cdn.example.com/club-dj.mp3",
            },
        )
        assert r_save.status_code == 200
        assert r_save.json()["profile"]["slug"] == "club-vr"

        # Profile config overlays notice & slug and validates against config.schema.json
        pcfg = client.get("/api/v1/profiles/club-vr/config.json").json()
        _validator("config").validate(pcfg)
        assert pcfg["notice"] == "Welcome to Club VR!"
        assert pcfg["worldProfileSlug"] == "club-vr"
        assert pcfg["profileDefaultServerListId"] == "navi-music"
        assert pcfg["hasIdleBranding"] is False

        # Neither profile nor global branding -> 404
        assert client.get("/api/v1/profiles/club-vr/branding/idle.jpg").status_code == 404

        # Upload global branding -> profile falls back to global branding + ETag/304
        r_gb = client.post(
            "/api/v1/internal/branding/idle",
            headers=auth,
            json={"imageBase64": base64.b64encode(global_jpg).decode("ascii")},
        )
        assert r_gb.status_code == 200
        r_fb = client.get("/api/v1/profiles/club-vr/branding/idle.jpg")
        assert r_fb.status_code == 200
        assert r_fb.content.startswith(b"\xff\xd8\xff")
        fb_etag = r_fb.headers["etag"]
        assert (
            client.get(
                "/api/v1/profiles/club-vr/branding/idle.jpg",
                headers={"If-None-Match": fb_etag},
            ).status_code
            == 304
        )

        # Upload profile-specific branding -> overrides global with distinct ETag
        r_pb = client.post(
            "/api/v1/internal/profiles/club-vr/branding",
            headers=auth,
            json={"imageBase64": base64.b64encode(profile_jpg).decode("ascii")},
        )
        assert r_pb.status_code == 200
        assert r_pb.json()["hasIdleBranding"] is True
        r_pimg = client.get("/api/v1/profiles/club-vr/branding/idle.jpg")
        assert r_pimg.status_code == 200
        assert r_pimg.headers["etag"] != fb_etag

        # Delete profile branding -> reverts to global fallback
        assert client.delete("/api/v1/internal/profiles/club-vr/branding", headers=auth).status_code == 200
        r_reverted = client.get("/api/v1/profiles/club-vr/branding/idle.jpg")
        assert r_reverted.status_code == 200
        assert r_reverted.headers["etag"] == fb_etag

        # Delete profile
        assert client.delete("/api/v1/internal/profiles/club-vr", headers=auth).status_code == 200
        assert client.get("/api/v1/profiles/club-vr/config.json").status_code == 404

    # Enforce MAX_WORLD_PROFILES = 16 cap cleanly
    pm = WorldProfileManager(tmp_path / "cap_profiles")
    for i in range(MAX_WORLD_PROFILES):
        pm.upsert_profile(WorldProfile(slug=f"world-{i:02d}", name=f"World {i}"))
    assert len(pm.list_profiles()) == MAX_WORLD_PROFILES
    with pytest.raises(Exception):
        pm.upsert_profile(WorldProfile(slug="world-99", name="Overflow"))


# ---------------------------------------------------------------------------
# 10. PWA Manifest, Service Worker & Pure-Python PNG Icons
# ---------------------------------------------------------------------------


def test_pwa_manifest_service_worker_and_png_icons(tmp_path: Path) -> None:
    data_dir = tmp_path / "pwa_state"
    ytdlp_dir = tmp_path / "pwa_ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater, data_dir=data_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )

    with TestClient(app) as client:
        r_man = client.get("/manifest.webmanifest")
        assert r_man.status_code == 200
        assert "application/manifest+json" in r_man.headers["content-type"]
        man = r_man.json()
        assert man["start_url"] == "/"
        assert man["display"] == "standalone"
        assert man["share_target"]["action"] == "/"
        assert man["share_target"]["params"]["url"] == "shared_url"
        assert man["share_target"]["params"]["text"] == "shared_text"
        assert man["share_target"]["params"]["title"] == "shared_title"

        r_sw = client.get("/sw.js")
        assert r_sw.status_code == 200
        assert "javascript" in r_sw.headers["content-type"]
        assert "/api/" in r_sw.text
        assert "caches" in r_sw.text

        for dim in (192, 512):
            r_head = client.head(f"/static/icon-{dim}.png")
            assert r_head.status_code == 200
            r_img = client.get(f"/static/icon-{dim}.png")
            assert r_img.status_code == 200
            assert r_img.headers["content-type"] == "image/png"
            assert r_img.content[:8] == b"\x89PNG\r\n\x1a\n"
            assert extract_image_dimensions(r_img.content, "image/png") == (dim, dim)
