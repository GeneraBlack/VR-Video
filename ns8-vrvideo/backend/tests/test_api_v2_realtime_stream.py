"""Comprehensive tests for VR-Video API v2 Real-Time Stream (Dual-Bucket JSON + Lossless RGB PNG,
Multi-Player Burst Relay FIFO Waiter Pool, Compact Schema, v2 Bootstrap & Telemetry)."""
from __future__ import annotations

import asyncio
import json
import struct
import time
import zlib
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import create_app
from app.models import ServerSettings
from app.profiles import WorldProfile
from app.store import StateStore
from app.v2_stream import (
    FNV1A_32_OFFSET,
    MAX_CONCURRENT_V2_STREAMS,
    V2_PNG_HEADER_SIZE,
    V2_PNG_MAX_LARGE_PAYLOAD,
    V2_PNG_MAX_SMALL_PAYLOAD,
    V2RoomStreamHub,
    build_v2_heartbeat_payload,
    build_v2_world_payload,
    compute_fnv1a_32,
    decode_v2_data_png,
    encode_v2_data_png,
    serialize_v2_json_bytes,
)


def _make_app(
    tmp_path: Path,
    *,
    enable_room_long_poll: bool = True,
    v2_long_poll_seconds: float = 2.0,
):
    data_dir = tmp_path / "data"
    ytdlp_dir = tmp_path / "ytdlp"
    data_dir.mkdir(parents=True, exist_ok=True)
    ytdlp_dir.mkdir(parents=True, exist_ok=True)
    store = StateStore(data_dir)
    settings = store.load_settings()
    settings.roomV2LongPollSeconds = v2_long_poll_seconds
    settings.enableWebRemoteRooms = True
    store.save_settings(settings)
    return create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        enable_background_tasks=False,
        enable_room_long_poll=enable_room_long_poll,
    )


def _extract_png_chunks_and_rows(png_bytes: bytes) -> tuple[int, int, list[bytes], list[bytes]]:
    """Independent low-level PNG parser for verifying exact pixel layout & chunk hygiene."""
    assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    pos = 8
    width = height = 0
    chunks: list[bytes] = []
    idat = bytearray()
    while pos < len(png_bytes):
        length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
        ctype = png_bytes[pos + 4 : pos + 8]
        cdata = png_bytes[pos + 8 : pos + 8 + length]
        chunks.append(ctype)
        if ctype == b"IHDR":
            width, height, depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", cdata)
            assert (depth, color_type, comp, filt, interlace) == (8, 2, 0, 0, 0)
        elif ctype == b"IDAT":
            idat.extend(cdata)
        pos += 12 + length
    raw = zlib.decompress(bytes(idat))
    row_stride = width * 3
    rows: list[bytes] = []
    for y in range(height):
        off = y * (1 + row_stride)
        assert raw[off] == 0
        rows.append(raw[off + 1 : off + 1 + row_stride])
    return width, height, chunks, rows


def test_fnv1a_32_known_vectors() -> None:
    assert compute_fnv1a_32(b"") == 2166136261 == FNV1A_32_OFFSET
    assert compute_fnv1a_32(b"a") == 0xE40C292C
    assert compute_fnv1a_32(b"foobar") == 0xBF9CF968
    utf8_sample = '{"ti":"DJ Über 🔥 音楽"}'.encode("utf-8")
    expected = 2166136261
    for b in utf8_sample:
        expected = ((expected ^ b) * 16777619) & 0xFFFFFFFF
    assert compute_fnv1a_32(utf8_sample) == expected


def test_encode_decode_v2_png_heartbeat_sizes_and_unity_bottom_up() -> None:
    # 1. Heartbeat PNG -> 16x16, 0-byte payload, flags=1, header_ver=1, no color chunks
    hb_png = encode_v2_data_png(b"ignored-on-heartbeat", is_heartbeat=True)
    w, h, chunks, rows = _extract_png_chunks_and_rows(hb_png)
    assert (w, h) == (16, 16)
    assert chunks == [b"IHDR", b"IDAT", b"IEND"]
    for forbidden in (b"gAMA", b"sRGB", b"iCCP", b"cHRM"):
        assert forbidden not in chunks

    # Unity bottom-up: linear pixels 0..3 (header bytes 0..11) MUST be at bottom PNG row (row = H - 1 = 15), cols 0..3
    bottom_row = rows[15]
    assert bottom_row[0:4] == b"VRV2"
    assert struct.unpack_from("<H", bottom_row, 4)[0] == 0
    assert bottom_row[6] == 1  # flags bit 0 = heartbeat
    assert bottom_row[7] == 1  # header_ver = 1
    assert struct.unpack_from("<I", bottom_row, 8)[0] == 2166136261
    assert all(b == 0 for b in bottom_row[12:])
    assert all(all(b == 0 for b in rows[r]) for r in range(15))

    hb_payload, hb_meta = decode_v2_data_png(hb_png)
    assert hb_payload == b""
    assert hb_meta["isHeartbeat"] is True
    assert (hb_meta["width"], hb_meta["height"]) == (16, 16)
    assert hb_meta["checksum"] == 2166136261

    # 2. Small UTF-8 JSON payload -> 64x64, verify exact pixel coordinate mapping i -> (col=i%W, row=H-1-(i//W))
    sample_obj = {"v": 2, "r": 7, "ti": "Café ÄÖÜß 日本語 🎵🔥", "arr": list(range(80))}
    sample_bytes = serialize_v2_json_bytes(sample_obj)
    assert len(sample_bytes) > 64 * 3  # spans multiple rows!
    small_png = encode_v2_data_png(sample_bytes, is_heartbeat=False)
    sw, sh, schunks, srows = _extract_png_chunks_and_rows(small_png)
    assert (sw, sh) == (64, 64)
    assert schunks == [b"IHDR", b"IDAT", b"IEND"]

    # Check exact Unity bottom-up placement of linear pixel i = 64 (start of 2nd Unity row -> png_row = 62, col = 0)
    full_linear = (
        struct.pack("<4sHBBI", b"VRV2", len(sample_bytes), 0, 1, compute_fnv1a_32(sample_bytes))
        + sample_bytes
    )
    for pixel_idx in (0, 1, 2, 3, 4, 63, 64, 65, 100):
        col = pixel_idx % 64
        png_row = 64 - 1 - (pixel_idx // 64)
        expected_rgb = full_linear[pixel_idx * 3 : pixel_idx * 3 + 3].ljust(3, b"\x00")
        actual_rgb = srows[png_row][col * 3 : col * 3 + 3]
        assert actual_rgb == expected_rgb, f"Mismatch at pixel {pixel_idx}"

    dec_bytes, dec_meta = decode_v2_data_png(small_png)
    assert dec_bytes == sample_bytes
    assert json.loads(dec_bytes.decode("utf-8")) == sample_obj
    assert dec_meta["isHeartbeat"] is False
    assert dec_meta["headerVer"] == 1

    # 3. Exact boundary 12276 -> 64x64; 12277 and 49140 -> 128x128; 49141 -> ValueError
    b_max_64 = b"x" * V2_PNG_MAX_SMALL_PAYLOAD
    assert len(b_max_64) == 12276
    p64 = encode_v2_data_png(b_max_64)
    out64, m64 = decode_v2_data_png(p64)
    assert (m64["width"], m64["height"]) == (64, 64)
    assert out64 == b_max_64

    b_min_128 = b"y" * (V2_PNG_MAX_SMALL_PAYLOAD + 1)
    assert len(b_min_128) == 12277
    p128_min = encode_v2_data_png(b_min_128)
    out128_min, m128_min = decode_v2_data_png(p128_min)
    assert (m128_min["width"], m128_min["height"]) == (128, 128)
    assert out128_min == b_min_128

    b_max_128 = b"z" * V2_PNG_MAX_LARGE_PAYLOAD
    assert len(b_max_128) == 49140
    p128_max = encode_v2_data_png(b_max_128)
    out128_max, m128_max = decode_v2_data_png(p128_max)
    assert (m128_max["width"], m128_max["height"]) == (128, 128)
    assert out128_max == b_max_128

    with pytest.raises(ValueError):
        encode_v2_data_png(b"!" * (V2_PNG_MAX_LARGE_PAYLOAD + 1))

    # 4. Cross-check bottom-up pixel decode with PIL if installed
    try:
        from PIL import Image  # type: ignore
        import io

        im = Image.open(io.BytesIO(small_png))
        assert im.mode == "RGB"
        assert im.size == (64, 64)
        # Pixel i=0 is bottom-left (x=0, y=63) -> 'V', 'R', 'V'
        assert im.getpixel((0, 63)) == (0x56, 0x52, 0x56)
        # Pixel i=1 is (x=1, y=63) -> '2', len_lo, len_hi
        assert im.getpixel((1, 63)) == (0x32, len(sample_bytes) & 0xFF, (len(sample_bytes) >> 8) & 0xFF)
    except ImportError:
        pass


def test_compact_v2_world_payload_exact_schema_and_zero_bloat() -> None:
    full_v1_state: dict[str, Any] = {
        "protocolVersion": 1,
        "room": 4,
        "revision": 42,
        "serverNowUnix": 1735300000.125,
        "pinProtected": True,
        "worldConnected": True,
        "roomLabel": "Main Stage",
        "hostOnlyControl": True,
        "eventSyncEnabled": True,
        "upvoteQueueEnabled": True,
        "eventStartedAtUnix": 1735299500.5,
        "metaRevs": {"configRev": 1001, "catalogRev": 12, "serverListsRev": 5, "moderationRev": 9},
        "maintenanceActive": True,
        "maintenanceMessage": "Rolling update",
        "brandingMode": "custom",
        "brandingVersion": "deadbeef01020304",
        "brandingSeq": 7,
        "brandingPinTag": "btag",
        "brandingLayout": "atlas2048",
        "venueMode": "club",
        "brandColorA": "#00E5FF",
        "brandColorB": "#FF1FAD",
        "brandColorSurface": "#0D101C",
        "brandingFxPacked": 0,  # verify 0 is preserved, not overwritten with default!
        "brandingExtrasPacked": 12345,
        "brandDropSeq": 3,
        "eventTitle": "Friday Rave",
        "eventTicker": "Scan QR to queue!",
        "displaySeq": 11,
        "displayPinTag": "dtag",
        "visualizerMode": "radial",
        "lightshowPreset": "rave",
        "stereoMode": "sbs",
        "aspectMode": "16:9",
        "ambilightPreset": "vivid",
        "moderationSeq": 19,
        "moderationPinTag": "mtag",
        "moderationMatchMode": "hash",
        "moderationHashSalt": "vrv_salt123",
        "roomSpawnProtection": "on",
        "roomControlBoothLock": "off",
        "roomPanicLockdown": "off",  # MUST stay string "off", NOT bool!
        "roomGroupControlMode": "staff_only",
        "roomStaff": ["a1b2c3d4e5f60708"],
        "roomVipAutoApprove": ["1122334455667788"],
        "roomBlockedUsers": ["9988776655443322"],
        "adminRoomStaff": ["0011223344556677"],
        "roomBroadcastSeq": 6,
        "roomBroadcastText": "Welcome!",
        "roomShutdown": False,
        "roomShutdownReason": "",
        "reactionSeq": 8,
        "reactionPinTag": "rtag",
        "lastReactionKind": "fire",
        "cueSeq": 15,
        "cuePinTag": "ctag",
        "fadeSeconds": 0.75,
        "lightIntensity": 1.4,
        "lightSpeed": 1.8,
        "showBpm": 138.0,
        "fixtureMask": 21,
        "blackoutActive": False,
        "curtainActive": True,
        "screenBrightness": 0.65,
        "audioDucking": True,  # MUST stay bool!
        "countdownTitle": "Show Starts",
        "countdownUntilUnix": 1735300600.0,
        "nextSlot": 0,  # verify 0 is preserved, not turned into -1!
        "programMixerEnabled": True,
        "transportSeq": 22,
        "transportPaused": False,
        "transportPositionSec": 45.5,
        "transportUpdatedAtUnix": 1735299998.0,
        "transportSeekSeq": 4,
        "transportVolume": 0.0,  # verify muted 0.0 is preserved, not turned into -1.0!
        "transportPinTag": "ttag",
        "items": [
            {
                "slot": 0,
                "dynSlot": 17,
                "seq": 99,
                "title": "Daft Punk - Alive 🔥",
                "artist": "Daft Punk",
                "duration": 300.0,
                "mediaType": "video",
                "preferredBackend": "avpro",
                "hasThumbnail": True,
                "hasSubtitles": True,
                "submittedBy": "DJ_Max",
                "playNow": True,
                "pinTag": "ptag",
                "pitchSemitones": -2,
                "playbackSpeed": 1.25,
                "vocalReduce": True,
                "votes": 5,
                "sourceUrl": "https://secret.example.com/do-not-include",
                "chapters": [{"t": 0.0, "title": "Intro"}],
            }
        ],
        # Browser-only bloat that MUST NOT appear in v2 compact JSON:
        "recentPlayed": [{"url": "https://example.com/1", "title": "Old"}],
        "savedSetlists": [{"id": "s1", "name": "Club Set", "count": 10}],
        "brandingStudio": {"fontStyle": "cyber", "frameStyle": "neon"},
        "activePoll": {"id": "p1", "question": "Next?", "options": []},
        "cues": [{"id": "c1", "name": "Strobe"}],
        "activeListeners": 12,
    }

    compact = build_v2_world_payload(full_v1_state)

    # Exact top-level and nested key contracts
    assert set(compact.keys()) == {
        "v", "r", "rev", "t", "pin", "wc", "lbl", "ho", "es", "uv", "esa",
        "mr", "mt", "br", "dp", "md", "rx", "sh", "tr", "q",
    }
    assert set(compact["mr"].keys()) == {"cfg", "cat", "sl", "mod"}
    assert set(compact["mt"].keys()) == {"a", "m"}
    assert set(compact["br"].keys()) == {
        "m", "v", "s", "p", "l", "vm", "ca", "cb", "cs", "fx", "ex", "ds", "tt", "tk",
    }
    assert set(compact["dp"].keys()) == {"s", "p", "vis", "ls", "st", "as", "am"}
    assert set(compact["md"].keys()) == {
        "s", "p", "mm", "hs", "sp", "cb", "pl", "gc", "st", "vp", "bl", "as", "bs", "bt", "sh", "sr",
    }
    assert set(compact["rx"].keys()) == {"s", "k", "p"}
    assert set(compact["sh"].keys()) == {
        "s", "p", "f", "li", "ls", "bpm", "fm", "bo", "cu", "sb", "dk", "ct", "cuu", "ns", "mx",
    }
    assert compact["rx"]["p"] == "rtag"
    assert compact["sh"]["p"] == "ctag"
    assert set(compact["tr"].keys()) == {"s", "pa", "pos", "at", "ss", "vol", "p"}
    assert len(compact["q"]) == 1
    assert set(compact["q"][0].keys()) == {
        "sl", "ds", "sq", "ti", "mt", "pb", "ht", "hs", "by", "pn", "pt", "pi", "sp", "vr", "vo",
    }

    # Verify exact tricky values & types
    assert compact["v"] == 2
    assert compact["br"]["fx"] == 0
    assert compact["md"]["pl"] == "off"
    assert isinstance(compact["md"]["pl"], str)
    assert compact["sh"]["dk"] is True
    assert isinstance(compact["sh"]["dk"], bool)
    assert compact["sh"]["ns"] == 0
    assert compact["tr"]["vol"] == 0.0
    assert compact["q"][0]["pi"] == -2
    assert compact["q"][0]["sp"] == 1.25
    assert compact["q"][0]["vr"] is True

    # Ensure zero browser bloat strings leaked into serialized compact JSON
    raw_compact = serialize_v2_json_bytes(compact).decode("utf-8")
    for forbidden in (
        "recentPlayed",
        "savedSetlists",
        "brandingStudio",
        "activePoll",
        "activeListeners",
        "do-not-include",
    ):
        assert forbidden not in raw_compact

    # Heartbeat schema check
    hb = build_v2_heartbeat_payload(4, 42, 1735300000.125)
    assert hb == {"v": 2, "hb": 1, "r": 4, "rev": 42, "t": 1735300000.125}


def test_server_settings_v2_long_poll_field_validation() -> None:
    s = ServerSettings()
    assert s.roomV2LongPollSeconds == pytest.approx(4.1)
    assert ServerSettings(roomV2LongPollSeconds=0.0).roomV2LongPollSeconds == 0.0
    assert ServerSettings(roomV2LongPollSeconds=4.3).roomV2LongPollSeconds == pytest.approx(4.3)
    with pytest.raises(ValidationError):
        ServerSettings(roomV2LongPollSeconds=-0.1)
    with pytest.raises(ValidationError):
        ServerSettings(roomV2LongPollSeconds=4.31)


def test_v2_bootstrap_and_profile_bootstrap_gzip_etag_304(tmp_path: Path) -> None:
    app = _make_app(tmp_path, enable_room_long_poll=False, v2_long_poll_seconds=4.1)
    with TestClient(app) as client:
        # v1 bootstrap untouched
        v1_resp = client.get("/api/v1/bootstrap.json")
        assert v1_resp.status_code == 200
        v1_body = v1_resp.json()
        assert v1_body["protocolVersion"] == 1
        assert "v2StreamEnabled" not in v1_body

        # v2 bootstrap returns protocolVersion 2 + v2StreamEnabled + v2LongPollSeconds + gzip + ETag/304
        v2_resp = client.get("/api/v2/bootstrap.json", headers={"Accept-Encoding": "gzip"})
        assert v2_resp.status_code == 200
        assert v2_resp.headers.get("content-encoding") == "gzip"
        etag = v2_resp.headers.get("etag")
        assert etag
        v2_body = v2_resp.json()
        assert v2_body["protocolVersion"] == 2
        assert v2_body["v2StreamEnabled"] is True
        assert v2_body["v2LongPollSeconds"] == pytest.approx(4.1)
        assert v2_body["config"]["protocolVersion"] == 1
        assert v2_body["catalog"]["protocolVersion"] == 1
        assert v2_body["serverListsIndex"]["protocolVersion"] == 1

        not_mod = client.get("/api/v2/bootstrap.json", headers={"If-None-Match": etag})
        assert not_mod.status_code == 304

        # Unknown profile returns 404
        r404 = client.get("/api/v2/profiles/does-not-exist/bootstrap.json")
        assert r404.status_code == 404

        # Existing world profile returns v2 bootstrap with profile overrides + ETag/304
        rt = app.state.runtime
        rt.profile_manager.upsert_profile(
            WorldProfile(
                slug="neon-club",
                name="Neon Club",
                notice="Welcome to Neon Club!",
            )
        )
        p_resp = client.get(
            "/api/v2/profiles/neon-club/bootstrap.json",
            headers={"Accept-Encoding": "gzip"},
        )
        assert p_resp.status_code == 200
        assert p_resp.headers.get("content-encoding") == "gzip"
        p_etag = p_resp.headers.get("etag")
        assert p_etag
        p_body = p_resp.json()
        assert p_body["protocolVersion"] == 2
        assert p_body["v2StreamEnabled"] is True
        assert p_body["v2LongPollSeconds"] == pytest.approx(4.1)
        assert p_body["config"]["worldProfileSlug"] == "neon-club"
        assert p_body["config"]["notice"] == "Welcome to Neon Club!"

        p_304 = client.get(
            "/api/v2/profiles/neon-club/bootstrap.json",
            headers={"If-None-Match": p_etag},
        )
        assert p_304.status_code == 304


def test_v2_stream_four_channel_priority_wakeup_and_burst_clicks(tmp_path: Path) -> None:
    async def _run() -> None:
        app = _make_app(tmp_path, enable_room_long_poll=True, v2_long_poll_seconds=3.0)
        transport = httpx.ASGITransport(app=app)
        async with app.router.lifespan_context(app):
            rt = app.state.runtime
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                room = 3

                # 1. peek=true ALWAYS returns immediately on all 4 channels and never sets worldConnected
                for ep, is_png in (
                    (f"/api/v2/rooms/{room}/a.json?peek=true", False),
                    (f"/api/v2/rooms/{room}/a.png?peek=true", True),
                    (f"/api/v2/rooms/{room}/b.json?peek=true", False),
                    (f"/api/v2/rooms/{room}/b.png?peek=true", True),
                ):
                    t0 = time.monotonic()
                    resp = await client.get(ep)
                    assert resp.status_code == 200
                    assert (time.monotonic() - t0) < 0.35
                    assert "no-store" in (resp.headers.get("cache-control") or "")
                    if is_png:
                        assert resp.headers.get("content-type", "").startswith("image/png")
                        raw, meta = decode_v2_data_png(resp.content)
                        assert meta["isHeartbeat"] is False
                        data = json.loads(raw.decode("utf-8"))
                    else:
                        data = resp.json()
                    assert data["v"] == 2
                    assert "hb" not in data
                    assert data["r"] == room
                    assert data["wc"] is False

                # 2. First real poll on a.json returns immediately (0ms) and primes room + marks worldConnected
                t0 = time.monotonic()
                r_first = await client.get(f"/api/v2/rooms/{room}/a.json")
                assert r_first.status_code == 200
                assert (time.monotonic() - t0) < 0.35
                first_body = r_first.json()
                assert first_body["v"] == 2
                assert "hb" not in first_body
                assert first_body["wc"] is True

                # 3. Arm ALL 4 channels simultaneously (a.json, a.png, b.json, b.png)
                task_aj = asyncio.create_task(client.get(f"/api/v2/rooms/{room}/a.json?wait=3.0"))
                task_ap = asyncio.create_task(client.get(f"/api/v2/rooms/{room}/a.png?wait=3.0"))
                task_bj = asyncio.create_task(client.get(f"/api/v2/rooms/{room}/b.json?wait=3.0"))
                task_bp = asyncio.create_task(client.get(f"/api/v2/rooms/{room}/b.png?wait=3.0"))

                # Wait briefly until all 4 waiters are registered
                for _ in range(40):
                    if len(rt.v2_hub.get_armed_channels(room)) == 4:
                        break
                    await asyncio.sleep(0.01)
                assert rt.v2_hub.get_armed_channels(room) == ["a.json", "a.png", "b.json", "b.png"]
                assert rt.v2_hub.active_streams == 4

                # 4. Burst click #1 (show curtain) -> wakes ONLY a.json! Other 3 STAY ARMED!
                t1 = time.monotonic()
                m1 = await client.post(
                    f"/api/v1/rooms/{room}/show",
                    json={"curtainActive": True, "screenBrightness": 0.55},
                )
                assert m1.status_code == 200
                r_aj = await asyncio.wait_for(task_aj, timeout=1.0)
                assert (time.monotonic() - t1) < 0.6
                assert r_aj.status_code == 200
                d_aj = r_aj.json()
                assert "hb" not in d_aj
                assert d_aj["sh"]["cu"] is True
                assert abs(d_aj["sh"]["sb"] - 0.55) < 0.01
                assert not task_ap.done()
                assert not task_bj.done()
                assert not task_bp.done()
                assert rt.v2_hub.get_armed_channels(room) == ["a.png", "b.json", "b.png"]

                # 5. Burst click #2 (branding meta) -> wakes ONLY a.png! b.json & b.png STAY ARMED!
                t2 = time.monotonic()
                m2 = await client.post(
                    f"/api/v1/rooms/{room}/meta",
                    json={"brandColorA": "#11AAFF", "venueMode": "club"},
                )
                assert m2.status_code == 200
                r_ap = await asyncio.wait_for(task_ap, timeout=1.0)
                assert (time.monotonic() - t2) < 0.6
                assert r_ap.status_code == 200
                assert r_ap.headers.get("content-type", "").startswith("image/png")
                ap_raw, ap_meta = decode_v2_data_png(r_ap.content)
                assert ap_meta["isHeartbeat"] is False
                d_ap = json.loads(ap_raw.decode("utf-8"))
                assert d_ap["br"]["ca"].upper() == "#11AAFF"
                assert d_ap["br"]["vm"] == "club"
                assert not task_bj.done()
                assert not task_bp.done()
                assert rt.v2_hub.get_armed_channels(room) == ["b.json", "b.png"]

                # 6. Burst click #3 (transport volume) -> wakes ONLY b.json! b.png STAYS ARMED!
                t3 = time.monotonic()
                m3 = await client.post(
                    f"/api/v1/rooms/{room}/transport",
                    json={"action": "volume", "volume": 0.35},
                )
                assert m3.status_code == 200
                r_bj = await asyncio.wait_for(task_bj, timeout=1.0)
                assert (time.monotonic() - t3) < 0.6
                assert r_bj.status_code == 200
                d_bj = r_bj.json()
                assert "hb" not in d_bj
                assert abs(d_bj["tr"]["vol"] - 0.35) < 0.01
                assert not task_bp.done()
                assert rt.v2_hub.get_armed_channels(room) == ["b.png"]

                # 7. Burst click #4 (audience reaction) -> wakes b.png!
                t4 = time.monotonic()
                m4 = await client.post(
                    f"/api/v1/rooms/{room}/react",
                    json={"kind": "fire", "by": "Crowd"},
                )
                assert m4.status_code == 200
                r_bp = await asyncio.wait_for(task_bp, timeout=1.0)
                assert (time.monotonic() - t4) < 0.6
                assert r_bp.status_code == 200
                bp_raw, bp_meta = decode_v2_data_png(r_bp.content)
                assert bp_meta["isHeartbeat"] is False
                d_bp = json.loads(bp_raw.decode("utf-8"))
                assert d_bp["rx"]["k"] == "fire"
                assert d_bp["rx"]["s"] >= 1
                assert rt.v2_hub.active_streams == 0
                assert rt.v2_hub.get_armed_channels(room) == []

    asyncio.run(_run())


def test_v2_stream_timeout_heartbeats_same_channel_replace_and_sse_immunity(tmp_path: Path) -> None:
    async def _run() -> None:
        app = _make_app(tmp_path, enable_room_long_poll=True, v2_long_poll_seconds=2.0)
        transport = httpx.ASGITransport(app=app)
        async with app.router.lifespan_context(app):
            rt = app.state.runtime
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                room = 6
                # Prime room 6
                r0 = await client.get(f"/api/v2/rooms/{room}/a.json")
                assert r0.status_code == 200

                # 1. Timeout on unchanged a.json -> heartbeat JSON (hb: 1)
                t0 = time.monotonic()
                r_hb_json = await client.get(f"/api/v2/rooms/{room}/a.json?wait=0.22")
                assert (time.monotonic() - t0) >= 0.18
                assert r_hb_json.status_code == 200
                hb_j = r_hb_json.json()
                assert hb_j["v"] == 2
                assert hb_j["hb"] == 1
                assert hb_j["r"] == room
                assert isinstance(hb_j["rev"], int)
                assert isinstance(hb_j["t"], (int, float))

                # 2. Timeout on unchanged a.png -> 16x16 heartbeat PNG (flags=1, payloadLen=0)
                t1 = time.monotonic()
                r_hb_png = await client.get(f"/api/v2/rooms/{room}/a.png?wait=0.22")
                assert (time.monotonic() - t1) >= 0.18
                assert r_hb_png.status_code == 200
                assert r_hb_png.headers.get("content-type", "").startswith("image/png")
                hb_bytes, hb_meta = decode_v2_data_png(r_hb_png.content)
                assert hb_bytes == b""
                assert hb_meta["isHeartbeat"] is True
                assert (hb_meta["width"], hb_meta["height"]) == (16, 16)

                # 3. Same-channel reconnect wakes ONLY its own older waiter (never sibling a.png!)
                old_aj = asyncio.create_task(client.get(f"/api/v2/rooms/{room}/a.json?wait=2.5"))
                sib_ap = asyncio.create_task(client.get(f"/api/v2/rooms/{room}/a.png?wait=2.5"))
                for _ in range(40):
                    if set(rt.v2_hub.get_armed_channels(room)) == {"a.json", "a.png"}:
                        break
                    await asyncio.sleep(0.01)

                t_rep = time.monotonic()
                new_aj = await client.get(f"/api/v2/rooms/{room}/a.json?wait=0")
                r_old_aj = await asyncio.wait_for(old_aj, timeout=0.8)
                assert (time.monotonic() - t_rep) < 0.6
                assert new_aj.status_code == 200
                assert "hb" not in new_aj.json()
                assert r_old_aj.status_code == 200
                assert r_old_aj.json().get("hb") == 1
                # Sibling a.png MUST still be armed!
                assert not sib_ap.done()
                assert rt.v2_hub.get_armed_channels(room) == ["a.png"]

                # Cleanly wake sibling a.png via a real mutation
                await client.post(f"/api/v1/rooms/{room}/show", json={"blackoutActive": True})
                r_sib_ap = await asyncio.wait_for(sib_ap, timeout=1.0)
                sib_raw, sib_meta = decode_v2_data_png(r_sib_ap.content)
                assert sib_meta["isHeartbeat"] is False
                assert json.loads(sib_raw.decode("utf-8"))["sh"]["bo"] is True

                # 4. SSE browser listener churn does NOT wake v2 stream
                async def _toggle_sse() -> None:
                    await asyncio.sleep(0.06)
                    q = rt.subscribe_room_events(room, "127.0.0.1")
                    await asyncio.sleep(0.05)
                    rt.unsubscribe_room_events(room, "127.0.0.1", q)

                t_sse = time.monotonic()
                p_task = asyncio.create_task(client.get(f"/api/v2/rooms/{room}/a.json?wait=0.30"))
                s_task = asyncio.create_task(_toggle_sse())
                r_sse, _ = await asyncio.gather(p_task, s_task)
                assert (time.monotonic() - t_sse) >= 0.25
                assert r_sse.json().get("hb") == 1

                # 4b. When a.json delivers a mutation, idle sibling a.png times out with a 16x16 heartbeat (no duplicate!)
                aj_t = asyncio.create_task(client.get(f"/api/v2/rooms/{room}/a.json?wait=2.0"))
                ap_t = asyncio.create_task(client.get(f"/api/v2/rooms/{room}/a.png?wait=0.30"))
                for _ in range(40):
                    if set(rt.v2_hub.get_armed_channels(room)) == {"a.json", "a.png"}:
                        break
                    await asyncio.sleep(0.01)
                await client.post(f"/api/v1/rooms/{room}/show", json={"curtainActive": False})
                r_aj_deliv = await asyncio.wait_for(aj_t, timeout=0.8)
                assert "hb" not in r_aj_deliv.json()
                r_ap_idle = await asyncio.wait_for(ap_t, timeout=1.0)
                idle_bytes, idle_meta = decode_v2_data_png(r_ap_idle.content)
                assert idle_bytes == b""
                assert idle_meta["isHeartbeat"] is True
                assert (idle_meta["width"], idle_meta["height"]) == (16, 16)

                # 5. Mutation BEFORE next poll arrives -> instant 0ms full state return
                await client.post(
                    f"/api/v1/rooms/{room}/transport",
                    json={"action": "volume", "volume": 0.77},
                )
                t_inst = time.monotonic()
                r_inst = await client.get(f"/api/v2/rooms/{room}/b.json?wait=2.0")
                assert (time.monotonic() - t_inst) < 0.3
                assert "hb" not in r_inst.json()
                assert abs(r_inst.json()["tr"]["vol"] - 0.77) < 0.01

                # 6. Invalid room -> 404; disabled rooms -> 403
                r404 = await client.get("/api/v2/rooms/999/a.json")
                assert r404.status_code == 404
                rt.settings.enableWebRemoteRooms = False
                r403 = await client.get(f"/api/v2/rooms/{room}/a.png")
                assert r403.status_code == 403

    asyncio.run(_run())


def test_v2_stream_maintenance_shutdown_telemetry_and_prometheus(tmp_path: Path) -> None:
    async def _run() -> None:
        app = _make_app(tmp_path, enable_room_long_poll=True, v2_long_poll_seconds=3.0)
        transport = httpx.ASGITransport(app=app)
        async with app.router.lifespan_context(app):
            rt = app.state.runtime
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                room = 8
                r0 = await client.get(f"/api/v2/rooms/{room}/a.json")
                assert r0.status_code == 200
                rev0 = r0.json()["mr"]["cfg"]

                # Arm a.png and b.json
                t_ap = asyncio.create_task(client.get(f"/api/v2/rooms/{room}/a.png?wait=3.0"))
                t_bj = asyncio.create_task(client.get(f"/api/v2/rooms/{room}/b.json?wait=3.0"))
                for _ in range(40):
                    if rt.v2_hub.get_armed_channels(room) == ["a.png", "b.json"]:
                        break
                    await asyncio.sleep(0.01)

                # Maintenance start calls wake_all_room_long_polls -> wakes highest-priority waiter (a.png)
                t_m = time.monotonic()
                rt.apply_maintenance_action("start", message="Server upgrade")
                r_ap = await asyncio.wait_for(t_ap, timeout=1.0)
                assert (time.monotonic() - t_m) < 0.6
                ap_raw, ap_meta = decode_v2_data_png(r_ap.content)
                assert ap_meta["isHeartbeat"] is False
                d_ap = json.loads(ap_raw.decode("utf-8"))
                assert d_ap["mt"]["a"] is True
                assert d_ap["mt"]["m"] == "Server upgrade"
                assert d_ap["mr"]["cfg"] != rev0
                # b.json stays armed until shutdown!
                assert not t_bj.done()

                # Shutdown wakes ALL remaining waiters immediately (< 0.5s)
                t_sd = time.monotonic()
                rt.v2_hub.shutdown()
                r_bj = await asyncio.wait_for(t_bj, timeout=0.8)
                assert (time.monotonic() - t_sd) < 0.5
                assert r_bj.status_code == 200
                assert r_bj.json().get("hb") == 1

                # Telemetry + Prometheus checks
                tel = rt.build_live_telemetry()
                assert "v2Stream" in tel
                v2_t = tel["v2Stream"]
                assert v2_t["active"] == 0
                assert v2_t["wakeups"] >= 1
                assert v2_t["heartbeats"] >= 1
                assert v2_t["maxConcurrent"] == MAX_CONCURRENT_V2_STREAMS
                # Long-poll wait time must be subtracted from HTTP latency telemetry!
                assert tel["latency"]["other"]["p95Ms"] < 500.0

                prom = rt.build_prometheus_metrics()
                assert "vrvideo_v2_streams_active 0" in prom
                assert "vrvideo_v2_wakeups_total" in prom
                assert "vrvideo_v2_heartbeats_total" in prom

    asyncio.run(_run())


def test_v2_hub_recent_gap_and_max_concurrent_cap() -> None:
    async def _run() -> None:
        now = [100.0]
        hub = V2RoomStreamHub(
            max_concurrent=2,
            recent_window_seconds=12.0,
            coalesce_seconds=0.0,
            clock=lambda: now[0],
        )
        fp = (1, 10)

        # First poll primes fp and returns immediately
        o0 = await hub.wait_for_change(1, "a.json", fp, effective_wait=2.0)
        assert o0.held is False
        assert o0.is_heartbeat is False

        # Gap > 12s -> instant return (does not hold)
        now[0] = 113.0
        o_gap = await hub.wait_for_change(1, "a.json", fp, effective_wait=2.0)
        assert o_gap.held is False
        assert o_gap.is_heartbeat is False

        # Within 12s -> arm 2 concurrent streams (at cap)
        now[0] = 115.0
        t1 = asyncio.create_task(hub.wait_for_change(1, "a.json", fp, effective_wait=2.0))
        t2 = asyncio.create_task(hub.wait_for_change(1, "a.png", fp, effective_wait=2.0))
        await asyncio.sleep(0.02)
        assert hub.active_streams == 2

        # 3rd concurrent stream exceeds max_concurrent=2 -> returns immediately without blocking
        o_cap = await hub.wait_for_change(1, "b.json", fp, effective_wait=2.0)
        assert o_cap.held is False
        assert o_cap.is_heartbeat is False

        # Clean up waiters via shutdown
        hub.shutdown()
        await asyncio.gather(t1, t2)
        assert hub.active_streams == 0

    asyncio.run(_run())


def test_v2_respects_enable_room_long_poll_false_default(tmp_path: Path) -> None:
    app = _make_app(tmp_path, enable_room_long_poll=False, v2_long_poll_seconds=4.1)
    with TestClient(app) as client:
        # First + second poll both return immediately when enable_room_long_poll=False and wait omitted
        t0 = time.monotonic()
        r1 = client.get("/api/v2/rooms/1/a.json")
        r2 = client.get("/api/v2/rooms/1/a.json")
        r3 = client.get("/api/v2/rooms/1/a.png")
        assert (time.monotonic() - t0) < 0.8
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r3.status_code == 200
        assert "hb" not in r2.json()
        raw, meta = decode_v2_data_png(r3.content)
        assert meta["isHeartbeat"] is False
        assert json.loads(raw.decode("utf-8"))["v"] == 2


def test_v2_scheduler_auto_dj_wakes_armed_stream_and_sse(tmp_path: Path) -> None:
    async def _run() -> None:
        app = _make_app(tmp_path, enable_room_long_poll=True, v2_long_poll_seconds=2.0)
        rt = app.state.runtime
        rt.v2_hub.coalesce_seconds = 0.0

        transport = httpx.ASGITransport(app=app)
        async with app.router.lifespan_context(app):
            rt.settings.enableAutoDj = True
            rt.settings.autoDjDefaultUrl = "https://stream.nightride.fm/chillsynth.mp3"
            rt.settings.autoDjDefaultTitle = "Chillsynth FM"
            rt.sync_room_auto_dj_defaults()
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                # Poll #1 primes room 6 as connected and returns empty queue rev 0 immediately
                r0 = await client.get("/api/v2/rooms/6/a.json")
                assert r0.status_code == 200
                d0 = r0.json()
                assert d0["q"] == []
                assert d0["wc"] is True

                # Subscribe an SSE listener and arm v2 a.json long-poll
                sse_q = rt.subscribe_room_events(6, "203.0.113.10")
                try:
                    t_aj = asyncio.create_task(client.get("/api/v2/rooms/6/a.json?wait=2.0"))
                    await asyncio.sleep(0.05)
                    assert rt.v2_hub.get_armed_channels(6) == ["a.json"]

                    # Scheduler tick triggers Auto-DJ and MUST wake armed v2 channel & SSE immediately
                    t_tick = time.monotonic()
                    tick_res = rt.run_scheduler_tick()
                    assert [e["room"] for e in tick_res["autoDjTriggered"]] == [6]

                    r_aj = await asyncio.wait_for(t_aj, timeout=0.8)
                    assert (time.monotonic() - t_tick) < 0.6
                    assert r_aj.status_code == 200
                    d1 = r_aj.json()
                    assert "hb" not in d1
                    assert len(d1["q"]) == 1
                    assert d1["q"][0]["by"] == "Auto-DJ"
                    assert d1["q"][0]["pn"] is True
                    assert d1["q"][0]["ti"] == "Chillsynth FM"

                    sse_msg = sse_q.get_nowait()
                    assert sse_msg is not None
                    assert sse_msg["event"] == "state"
                    assert sse_msg["data"]["items"][0]["submittedBy"] == "Auto-DJ"
                finally:
                    rt.unsubscribe_room_events(6, "203.0.113.10", sse_q)

    asyncio.run(_run())


def test_v2_post_connect_auto_dj_kickoff_wakes_second_poll_and_respects_cooldown(tmp_path: Path) -> None:
    async def _run() -> None:
        data_dir = tmp_path / "data"
        ytdlp_dir = tmp_path / "ytdlp"
        data_dir.mkdir(parents=True, exist_ok=True)
        ytdlp_dir.mkdir(parents=True, exist_ok=True)
        store = StateStore(data_dir)
        settings = store.load_settings()
        settings.enableWebRemoteRooms = True
        settings.roomV2LongPollSeconds = 2.0
        settings.enableAutoDj = True
        settings.autoDjDefaultUrl = "https://stream.nightride.fm/chillsynth.mp3"
        settings.autoDjDefaultTitle = "Chillsynth FM"
        store.save_settings(settings)

        app = create_app(
            data_dir=data_dir,
            ytdlp_dir=ytdlp_dir,
            enable_background_tasks=False,
            enable_room_long_poll=True,
        )
        rt = app.state.runtime
        rt.enable_background_tasks = True
        rt.connect_auto_dj_delay_seconds = 0.08
        rt.v2_hub.coalesce_seconds = 0.0
        rt.sync_room_auto_dj_defaults()

        transport = httpx.ASGITransport(app=app)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                # Poll #1 MUST still return empty rev 0 (backwards-compatible with older world builds)
                # while scheduling the short post-connect Auto-DJ kickoff for Poll #2.
                r0 = await client.get("/api/v2/rooms/9/a.json")
                assert r0.status_code == 200
                assert r0.json()["q"] == []

                # Poll #2 arms and wakes immediately when post-connect kickoff fires Auto-DJ
                t0 = time.monotonic()
                r1 = await client.get("/api/v2/rooms/9/a.json?wait=2.0")
                elapsed = time.monotonic() - t0
                assert elapsed < 0.8
                assert r1.status_code == 200
                d1 = r1.json()
                assert "hb" not in d1
                assert len(d1["q"]) == 1
                assert d1["q"][0]["by"] == "Auto-DJ"
                assert d1["q"][0]["ti"] == "Chillsynth FM"

                # Clearing queue while already connected does NOT immediately re-fire inside cooldown
                rt.room_manager.clear_room(9)
                assert rt.scheduler.trigger_room_auto_dj_if_idle(
                    9,
                    settings=rt.settings,
                    room_manager=rt.room_manager,
                    respect_cooldown=True,
                ) is None

    asyncio.run(_run())
