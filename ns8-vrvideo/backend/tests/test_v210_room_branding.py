from __future__ import annotations

import asyncio
import base64
import hashlib
import importlib.util
import json
import shutil
import struct
import sys
import time
import zlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app import (
    MAX_ROOM_BRANDING_CACHE_BYTES,
    PROTOCOL_VERSION,
    ROOM_BRANDING_UPLOAD_LIMIT_PER_10MIN,
    SERVER_VERSION,
)
from app.main import create_app
from app.models import ServerSettings
from app.resolver import MediaResolver, ResolvedStream
from app.rooms import RoomError, RoomManager, RoomPinError, compute_room_pin_tag
from app.store import StateStore
from app.updater import YtdlpUpdater

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _make_minimal_png(width: int = 4, height: int = 4) -> bytes:
    """Build a valid minimal RGB PNG image purely in stdlib (no Pillow required)."""

    def _chunk(chunk_type: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)

    raw_rows = b"".join(b"\x00" + (b"\x18\x30\x60" * width) for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw_rows))
        + _chunk(b"IEND", b"")
    )


def _make_minimal_jpeg(comment: bytes = b"") -> bytes:
    """Valid minimal 2x2 baseline JPEG (FF D8 FF ... FF D9), optionally padded with a COM segment."""
    base = base64.b64decode(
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
    if not comment:
        return base
    # Insert valid JPEG COM (FF FE) marker right after SOI (FF D8)
    com_seg = b"\xff\xfe" + struct.pack(">H", len(comment) + 2) + comment
    return base[:2] + com_seg + base[2:]


class _MockResolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        return ResolvedStream(
            stream_url=f"https://cdn.example.com/{platform}/resolved.mp4",
            media_type="audio" if audio_only else "video",
            content_type="audio/mpeg" if audio_only else "video/mp4",
            is_live=False,
            title="Resolved Stream",
            expires_at=time.monotonic() + 300,
            http_headers={},
        )


def _make_app(
    tmp_path: Path,
    *,
    settings: ServerSettings | None = None,
    room_manager: RoomManager | None = None,
    room_branding_rate_limit_per_10min: int = ROOM_BRANDING_UPLOAD_LIMIT_PER_10MIN,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    if settings is not None:
        StateStore(data_dir).save_settings(settings)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _MockResolver(updater)
    return create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        room_manager=room_manager,
        room_branding_rate_limit_per_10min=room_branding_rate_limit_per_10min,
        enable_background_tasks=False,
    )


# ---------------------------------------------------------------------------
# 1. Version, Constants, Settings, Health & Config (v2.1.0)
# ---------------------------------------------------------------------------


def test_v210_version_constants_settings_health_and_config(tmp_path: Path) -> None:
    assert SERVER_VERSION == "2.13.6"
    assert PROTOCOL_VERSION == 1
    assert MAX_ROOM_BRANDING_CACHE_BYTES == 64 * 1024 * 1024
    assert ROOM_BRANDING_UPLOAD_LIMIT_PER_10MIN == 6

    # Backwards-compatible settings loading from pre-v2.1 JSON
    legacy = ServerSettings.model_validate({"notice": "v2.0 legacy config"})
    assert legacy.enableRoomBranding is True
    assert legacy.roomBrandingRequirePin is False

    app = _make_app(
        tmp_path,
        settings=ServerSettings(enableRoomBranding=True, roomBrandingRequirePin=True),
    )
    cfg_validator = _validator("config")

    with TestClient(app) as client:
        health = client.get("/api/v1/health").json()
        assert health["serverVersion"] == "2.13.6"
        assert health["protocolVersion"] == 1
        assert health["roomBrandingEnabled"] is True
        assert health["roomBrandingRequirePin"] is True

        cfg = client.get("/api/v1/config.json").json()
        cfg_validator.validate(cfg)
        assert cfg["serverVersion"] == "2.13.6"
        assert cfg["roomBrandingEnabled"] is True
        assert cfg["roomBrandingRequirePin"] is True

        # Live setting toggle reflected in both /health and /config.json
        app.state.runtime.settings.enableRoomBranding = False
        app.state.runtime.settings.roomBrandingRequirePin = False
        health_off = client.get("/api/v1/health").json()
        assert health_off["roomBrandingEnabled"] is False
        assert health_off["roomBrandingRequirePin"] is False
        cfg_off = client.get("/api/v1/config.json").json()
        cfg_validator.validate(cfg_off)
        assert cfg_off["roomBrandingEnabled"] is False
        assert cfg_off["roomBrandingRequirePin"] is False


# ---------------------------------------------------------------------------
# 2. JPEG Upload, GET/HEAD 200/ETag/304/404, Ephemeral Storage & Schema
# ---------------------------------------------------------------------------


def test_room_branding_jpeg_upload_get_head_etag_304_404_and_schema(tmp_path: Path) -> None:
    raw_jpg = _make_minimal_jpeg()
    app = _make_app(tmp_path, room_branding_rate_limit_per_10min=20)
    room_validator = _validator("room_state")

    with TestClient(app) as client:
        # Initially absent -> 404 on GET & HEAD; out-of-range room -> 404
        assert client.get("/api/v1/rooms/0/branding/idle.jpg").status_code == 404
        assert client.head("/api/v1/rooms/0/branding/idle.jpg").status_code == 404
        assert client.get("/api/v1/rooms/512/branding/idle.jpg").status_code == 404

        init_state = client.get("/api/v1/rooms/0/state.json?peek=true").json()
        room_validator.validate(init_state)
        assert init_state["brandingMode"] == "global"
        assert init_state["brandingVersion"] == ""
        assert init_state["brandingSeq"] == 0
        assert init_state["brandingPinTag"] == ""
        assert init_state["hasRoomBranding"] is False

        # Reject invalid base64 (400), non-image (400), >2 MB payload (413), out-of-range room (404)
        assert (
            client.post("/api/v1/rooms/0/branding", json={"imageBase64": "!!!not-b64!!!"}).status_code
            == 400
        )
        html_b64 = base64.b64encode(b"<html><body>nope</body></html>").decode("ascii")
        assert client.post("/api/v1/rooms/0/branding", json={"imageBase64": html_b64}).status_code == 400
        oversized_b64 = base64.b64encode(b"\xff\xd8\xff" + (b"\x00" * (2 * 1024 * 1024 + 16))).decode("ascii")
        assert (
            client.post("/api/v1/rooms/0/branding", json={"imageBase64": oversized_b64}).status_code
            == 413
        )
        assert (
            client.post(
                "/api/v1/rooms/512/branding",
                json={"imageBase64": base64.b64encode(raw_jpg).decode("ascii")},
            ).status_code
            == 404
        )

        # Valid JPEG upload with data-URI prefix
        data_uri = "data:image/jpeg;base64," + base64.b64encode(raw_jpg).decode("ascii")
        up = client.post("/api/v1/rooms/0/branding", json={"imageBase64": data_uri})
        assert up.status_code == 200
        up_json = up.json()
        assert up_json["ok"] is True
        assert up_json["room"] == 0
        assert up_json["brandingMode"] == "custom"
        version = up_json["brandingVersion"]
        assert len(version) == 16
        assert up_json["brandingSeq"] == 1
        assert up_json["sizeBytes"] > 0
        assert up_json["brandingUrl"] == "/api/v1/rooms/0/branding/idle.jpg"
        room_validator.validate(up_json["state"])
        assert up_json["state"]["brandingMode"] == "custom"
        assert up_json["state"]["brandingVersion"] == version
        assert up_json["state"]["brandingSeq"] == 1
        assert up_json["state"]["hasRoomBranding"] is True

        # Strictly ephemeral in RAM: no room branding image persisted in data_dir
        state_files = list((tmp_path / "state").glob("*branding*"))
        assert state_files == []

        # GET returns 200 image/jpeg with ETag, Cache-Control: no-cache, nosniff
        get_resp = client.get("/api/v1/rooms/0/branding/idle.jpg")
        assert get_resp.status_code == 200
        assert get_resp.headers["content-type"] == "image/jpeg"
        assert get_resp.headers["cache-control"] == "no-cache"
        assert get_resp.headers["x-content-type-options"] == "nosniff"
        etag = get_resp.headers["etag"]
        assert etag == f'"{version}"'
        assert get_resp.content.startswith(b"\xff\xd8\xff")
        assert get_resp.content.endswith(b"\xff\xd9")
        assert len(get_resp.content) == up_json["sizeBytes"]
        assert hashlib.sha256(get_resp.content).hexdigest()[:16] == version

        # HEAD returns 200 image/jpeg with ETag & empty body
        head_resp = client.head("/api/v1/rooms/0/branding/idle.jpg")
        assert head_resp.status_code == 200
        assert head_resp.headers["content-type"] == "image/jpeg"
        assert head_resp.headers["etag"] == etag
        assert head_resp.headers["cache-control"] == "no-cache"
        assert head_resp.headers["x-content-type-options"] == "nosniff"
        assert head_resp.content == b""

        # Conditional GET & HEAD -> 304 Not Modified
        not_mod = client.get("/api/v1/rooms/0/branding/idle.jpg", headers={"If-None-Match": etag})
        assert not_mod.status_code == 304
        assert not_mod.content == b""
        head_not_mod = client.head("/api/v1/rooms/0/branding/idle.jpg", headers={"If-None-Match": etag})
        assert head_not_mod.status_code == 304

        # Another room remains isolated (404)
        assert client.get("/api/v1/rooms/1/branding/idle.jpg").status_code == 404


# ---------------------------------------------------------------------------
# 3. PNG Upload Normalization (Mocked ffmpeg + Real Host Converter)
# ---------------------------------------------------------------------------


def test_room_branding_png_upload_mocked_and_host(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    png_bytes = _make_minimal_png(6, 6)
    png_data_uri = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
    expected_jpeg = _make_minimal_jpeg(b"ffmpeg-mock-room")

    # (a) Deterministic mocked ffmpeg fallback path (always runs even without Pillow/ffmpeg)
    captured: dict[str, object] = {}
    ffmpeg_mode = {"fail": False}

    class _FakeFfmpegProc:
        def __init__(self, fail: bool) -> None:
            self.returncode = 1 if fail else 0
            self._fail = fail

        async def communicate(self, input: bytes | None = None) -> tuple[bytes, bytes]:
            captured["stdin"] = input
            if self._fail:
                return b"", b"simulated ffmpeg error"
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
        mp.setattr("app.transcoder.shutil.which", lambda name: "/fake/bin/ffmpeg" if name == "ffmpeg" else None)
        mp.setattr("app.main.shutil.which", lambda name: "/fake/bin/ffmpeg" if name == "ffmpeg" else None)
        mp.setattr(asyncio, "create_subprocess_exec", _fake_create_subprocess_exec)

        app = _make_app(tmp_path / "mock", room_branding_rate_limit_per_10min=20)
        with TestClient(app) as client:
            resp = client.post("/api/v1/rooms/2/branding", json={"imageBase64": png_data_uri})
            assert resp.status_code == 200
            body = resp.json()
            assert body["ok"] is True
            assert body["brandingMode"] == "custom"
            assert body["sizeBytes"] == len(expected_jpeg)
            assert captured["stdin"] == png_bytes
            assert isinstance(captured["cmd"], list)
            assert captured["cmd"][0] == "/fake/bin/ffmpeg"

            served = client.get("/api/v1/rooms/2/branding/idle.jpg")
            assert served.status_code == 200
            assert served.headers["content-type"] == "image/jpeg"
            assert served.content == expected_jpeg

            # Failed ffmpeg -> 400
            ffmpeg_mode["fail"] = True
            assert client.post("/api/v1/rooms/2/branding", json={"imageBase64": png_data_uri}).status_code == 400

            # Neither Pillow nor ffmpeg -> 400 with clear message
            app.state.runtime.transcode_manager._ffmpeg_path = None
            no_conv = client.post("/api/v1/rooms/2/branding", json={"imageBase64": png_data_uri})
            assert no_conv.status_code == 400
            assert "Pillow or ffmpeg" in no_conv.json()["error"]["message"]

    # (b) Real unmocked PNG upload against host environment (works with OR without ffmpeg/Pillow)
    has_host_converter = (
        shutil.which("ffmpeg") is not None or importlib.util.find_spec("PIL") is not None
    )
    real_app = _make_app(tmp_path / "host", room_branding_rate_limit_per_10min=20)
    with TestClient(real_app) as client:
        real_resp = client.post("/api/v1/rooms/3/branding", json={"imageBase64": png_data_uri})
        if has_host_converter:
            assert real_resp.status_code == 200
            real_json = real_resp.json()
            assert real_json["brandingMode"] == "custom"
            img = client.get("/api/v1/rooms/3/branding/idle.jpg")
            assert img.status_code == 200
            assert img.headers["content-type"] == "image/jpeg"
            assert img.content.startswith(b"\xff\xd8\xff")
            assert img.content.endswith(b"\xff\xd9")
        else:
            assert real_resp.status_code == 400
            assert "Pillow or ffmpeg" in real_resp.json()["error"]["message"]


# ---------------------------------------------------------------------------
# 4. Mode Switching (global / custom / none) & DELETE Variants
# ---------------------------------------------------------------------------


def test_room_branding_mode_switching_and_delete_variants(tmp_path: Path) -> None:
    jpg_b64 = base64.b64encode(_make_minimal_jpeg()).decode("ascii")
    app = _make_app(tmp_path, room_branding_rate_limit_per_10min=20)
    room_validator = _validator("room_state")

    with TestClient(app) as client:
        # Cannot switch to "custom" before uploading a poster -> 400
        no_custom = client.post("/api/v1/rooms/4/meta", json={"brandingMode": "custom"})
        assert no_custom.status_code == 400
        assert "No custom room branding" in no_custom.json()["error"]["message"]

        # Switch to "none" via /meta -> hides global branding
        m_none = client.post("/api/v1/rooms/4/meta", json={"brandingMode": "none"})
        assert m_none.status_code == 200
        assert m_none.json()["brandingMode"] == "none"
        assert m_none.json()["brandingSeq"] == 1
        assert client.get("/api/v1/rooms/4/branding/idle.jpg").status_code == 404

        # Upload custom poster -> mode becomes "custom", seq increments to 2
        up = client.post("/api/v1/rooms/4/branding", json={"imageBase64": jpg_b64})
        assert up.status_code == 200
        ver = up.json()["brandingVersion"]
        assert up.json()["brandingSeq"] == 2
        assert client.get("/api/v1/rooms/4/branding/idle.jpg").status_code == 200

        # Switch to "global" via /meta -> image stays cached (hasRoomBranding=True) but GET returns 404
        m_global = client.post("/api/v1/rooms/4/meta", json={"brandingMode": "global"})
        assert m_global.status_code == 200
        assert m_global.json()["brandingMode"] == "global"
        assert m_global.json()["hasRoomBranding"] is True
        assert m_global.json()["brandingVersion"] == ""
        assert client.get("/api/v1/rooms/4/branding/idle.jpg").status_code == 404

        # Switch back to "custom" via /meta -> serves cached image again with same version!
        m_custom = client.post("/api/v1/rooms/4/meta", json={"brandingMode": "custom"})
        assert m_custom.status_code == 200
        assert m_custom.json()["brandingMode"] == "custom"
        assert m_custom.json()["brandingVersion"] == ver
        assert client.get("/api/v1/rooms/4/branding/idle.jpg").status_code == 200

        # DELETE default -> clears image & resets mode to "global"
        d_global = client.delete("/api/v1/rooms/4/branding")
        assert d_global.status_code == 200
        dg_json = d_global.json()
        assert dg_json["ok"] is True
        assert dg_json["room"] == 4
        assert dg_json["brandingMode"] == "global"
        assert dg_json["brandingVersion"] == ""
        assert dg_json["state"]["hasRoomBranding"] is False
        room_validator.validate(dg_json["state"])
        assert client.get("/api/v1/rooms/4/branding/idle.jpg").status_code == 404
        assert client.post("/api/v1/rooms/4/meta", json={"brandingMode": "custom"}).status_code == 400

        # Upload then DELETE with ?mode=none
        assert client.post("/api/v1/rooms/4/branding", json={"imageBase64": jpg_b64}).status_code == 200
        d_none = client.delete("/api/v1/rooms/4/branding?mode=none")
        assert d_none.status_code == 200
        assert d_none.json()["brandingMode"] == "none"
        assert d_none.json()["brandingVersion"] == ""
        assert d_none.json()["state"]["hasRoomBranding"] is False
        assert client.get("/api/v1/rooms/4/branding/idle.jpg").status_code == 404

        # Upload then DELETE with JSON body { "mode": "none" }
        assert client.post("/api/v1/rooms/4/branding", json={"imageBase64": jpg_b64}).status_code == 200
        d_body = client.request("DELETE", "/api/v1/rooms/4/branding", json={"mode": "none"})
        assert d_body.status_code == 200
        assert d_body.json()["brandingMode"] == "none"
        assert d_body.json()["state"]["hasRoomBranding"] is False

        # Reject invalid DELETE mode
        assert client.delete("/api/v1/rooms/4/branding?mode=custom").status_code == 400


# ---------------------------------------------------------------------------
# 5. PIN Protection, roomBrandingRequirePin & enableRoomBranding=False
# ---------------------------------------------------------------------------


def test_room_branding_pin_protection_require_pin_and_disable_flag(tmp_path: Path) -> None:
    jpg_b64 = base64.b64encode(_make_minimal_jpeg()).decode("ascii")
    app = _make_app(tmp_path, room_branding_rate_limit_per_10min=20)

    with TestClient(app) as client:
        # Lock room 6 with server PIN "2468"
        assert client.post("/api/v1/rooms/6/pin", json={"pin": "2468"}).status_code == 200

        # Upload/meta/delete fail with 403 when PIN missing or wrong
        assert client.post("/api/v1/rooms/6/branding", json={"imageBase64": jpg_b64}).status_code == 403
        assert (
            client.post("/api/v1/rooms/6/branding", json={"imageBase64": jpg_b64, "pin": "0000"}).status_code
            == 403
        )
        assert client.post("/api/v1/rooms/6/meta", json={"brandingMode": "none", "pin": "1111"}).status_code == 403
        assert client.delete("/api/v1/rooms/6/branding?pin=9999").status_code == 403

        # Correct PIN succeeds across POST /branding, POST /meta, and DELETE (query, header, body)
        up = client.post("/api/v1/rooms/6/branding", json={"imageBase64": jpg_b64, "pin": "2468"})
        assert up.status_code == 200
        assert client.post("/api/v1/rooms/6/meta", json={"brandingMode": "none", "pin": "2468"}).status_code == 200
        assert client.post("/api/v1/rooms/6/meta", json={"brandingMode": "custom", "pin": "2468"}).status_code == 200

        # DELETE with query ?pin=...
        assert client.delete("/api/v1/rooms/6/branding?pin=2468").status_code == 200

        # Re-upload and DELETE with X-Room-Pin header
        assert client.post("/api/v1/rooms/6/branding", json={"imageBase64": jpg_b64, "pin": "2468"}).status_code == 200
        assert client.delete("/api/v1/rooms/6/branding", headers={"X-Room-Pin": "2468"}).status_code == 200

        # Re-upload and DELETE with JSON body {"pin": ..., "mode": "none"}
        assert client.post("/api/v1/rooms/6/branding", json={"imageBase64": jpg_b64, "pin": "2468"}).status_code == 200
        d_json = client.request("DELETE", "/api/v1/rooms/6/branding", json={"pin": "2468", "mode": "none"})
        assert d_json.status_code == 200
        assert d_json.json()["brandingMode"] == "none"

        # Enable roomBrandingRequirePin -> unlocked room 7 rejected with 403 and clear message
        app.state.runtime.settings.roomBrandingRequirePin = True
        r_req_up = client.post("/api/v1/rooms/7/branding", json={"imageBase64": jpg_b64, "pin": "1234"})
        assert r_req_up.status_code == 403
        assert r_req_up.json()["error"]["message"] == "Room PIN required for room branding."

        r_req_meta = client.post("/api/v1/rooms/7/meta", json={"brandingMode": "none", "pin": "1234"})
        assert r_req_meta.status_code == 403
        assert r_req_meta.json()["error"]["message"] == "Room PIN required for room branding."

        r_req_del = client.delete("/api/v1/rooms/7/branding?pin=1234")
        assert r_req_del.status_code == 403
        assert r_req_del.json()["error"]["message"] == "Room PIN required for room branding."

        # Setting a 4-digit PIN on room 7 unlocks branding with that PIN
        assert client.post("/api/v1/rooms/7/pin", json={"pin": "7391"}).status_code == 200
        assert client.post("/api/v1/rooms/7/branding", json={"imageBase64": jpg_b64, "pin": "7391"}).status_code == 200
        assert client.post("/api/v1/rooms/7/meta", json={"brandingMode": "none", "pin": "7391"}).status_code == 200
        assert client.delete("/api/v1/rooms/7/branding?pin=7391").status_code == 200

        # Disable enableRoomBranding -> 403 on write/meta(brandingMode)/delete, 404 on GET
        app.state.runtime.settings.roomBrandingRequirePin = False
        assert client.post("/api/v1/rooms/8/branding", json={"imageBase64": jpg_b64}).status_code == 200
        app.state.runtime.settings.enableRoomBranding = False
        assert client.post("/api/v1/rooms/8/branding", json={"imageBase64": jpg_b64}).status_code == 403
        assert client.post("/api/v1/rooms/8/meta", json={"brandingMode": "none"}).status_code == 403
        assert client.delete("/api/v1/rooms/8/branding").status_code == 403
        assert client.get("/api/v1/rooms/8/branding/idle.jpg").status_code == 404
        # Non-branding /meta calls remain unaffected when room branding is disabled
        assert client.post("/api/v1/rooms/8/meta", json={"label": "Open Lounge"}).status_code == 200


# ---------------------------------------------------------------------------
# 6. In-World PIN Lock brandingPinTag FNV-1a Parity & Zero Raw PIN Leak
# ---------------------------------------------------------------------------


def test_room_branding_pin_tag_fnv1a_parity_and_no_raw_pin_leak(tmp_path: Path) -> None:
    jpg_b64 = base64.b64encode(_make_minimal_jpeg()).decode("ascii")
    app = _make_app(tmp_path, room_branding_rate_limit_per_10min=20)

    with TestClient(app) as client:
        # Room 12 has NO server PIN, but caller supplies In-World PIN "4242"
        up = client.post("/api/v1/rooms/12/branding", json={"imageBase64": jpg_b64, "pin": "4242"})
        assert up.status_code == 200
        st1 = client.get("/api/v1/rooms/12/state.json?peek=true")
        assert st1.status_code == 200
        assert "4242" not in st1.text
        st1_json = st1.json()
        assert st1_json["brandingSeq"] == 1
        assert st1_json["brandingPinTag"] == compute_room_pin_tag(12, 1, "4242")
        assert len(st1_json["brandingPinTag"]) == 8

        # Mode switch via /meta with In-World PIN updates brandingSeq & brandingPinTag deterministically
        meta = client.post("/api/v1/rooms/12/meta", json={"brandingMode": "none", "pin": "4242"})
        assert meta.status_code == 200
        st2 = client.get("/api/v1/rooms/12/state.json?peek=true")
        assert "4242" not in st2.text
        st2_json = st2.json()
        assert st2_json["brandingSeq"] == 2
        assert st2_json["brandingPinTag"] == compute_room_pin_tag(12, 2, "4242")
        assert st2_json["brandingPinTag"] != st1_json["brandingPinTag"]

        # Without PIN, brandingPinTag is empty string
        meta_nopin = client.post("/api/v1/rooms/12/meta", json={"brandingMode": "global"})
        assert meta_nopin.status_code == 200
        st3_json = client.get("/api/v1/rooms/12/state.json?peek=true").json()
        assert st3_json["brandingSeq"] == 3
        assert st3_json["brandingPinTag"] == ""


# ---------------------------------------------------------------------------
# 7. Per-IP Upload Rate Limiting (6 per 10 min -> 429)
# ---------------------------------------------------------------------------


def test_room_branding_ip_rate_limit_429(tmp_path: Path) -> None:
    jpg_b64 = base64.b64encode(_make_minimal_jpeg()).decode("ascii")
    app = _make_app(tmp_path)  # default ROOM_BRANDING_UPLOAD_LIMIT_PER_10MIN == 6

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        headers_a = {"X-Forwarded-For": "198.51.100.10"}
        for i in range(ROOM_BRANDING_UPLOAD_LIMIT_PER_10MIN):
            r = client.post(
                f"/api/v1/rooms/{i}/branding",
                json={"imageBase64": jpg_b64},
                headers=headers_a,
            )
            assert r.status_code == 200, f"Upload {i + 1} unexpectedly returned {r.status_code}"

        # 7th upload from same IP -> 429 RATE_LIMITED
        r_limited = client.post(
            "/api/v1/rooms/10/branding",
            json={"imageBase64": jpg_b64},
            headers=headers_a,
        )
        assert r_limited.status_code == 429
        assert r_limited.json()["error"]["code"] == "RATE_LIMITED"

        # Different IP still allowed
        r_other = client.post(
            "/api/v1/rooms/10/branding",
            json={"imageBase64": jpg_b64},
            headers={"X-Forwarded-For": "198.51.100.20"},
        )
        assert r_other.status_code == 200


# ---------------------------------------------------------------------------
# 8. Bounded LRU Cache Eviction & Auto-Purge on Clear / Abandonment / Expiry
# ---------------------------------------------------------------------------


def test_room_branding_lru_eviction_and_auto_purge() -> None:
    now = [1000.0]
    img0 = _make_minimal_jpeg(b"room-zero-payload")
    img1 = _make_minimal_jpeg(b"room-one--payload")
    img2 = _make_minimal_jpeg(b"room-two--payload")
    img3 = _make_minimal_jpeg(b"room-tre--payload")
    assert len(img0) == len(img1) == len(img2) == len(img3)
    cap = len(img0) * 2  # Exactly fits 2 rooms

    mgr = RoomManager(
        max_rooms=16,
        inactivity_ttl_seconds=3600.0,
        abandoned_clear_seconds=900.0,
        max_branding_cache_bytes=cap,
        clock=lambda: now[0],
    )

    # Oversized single image beyond cache cap -> 413
    with pytest.raises(RoomError) as exc_big:
        mgr.set_room_branding_image(0, b"\xff\xd8\xff" + (b"\x00" * (cap + 10)))
    assert exc_big.value.status_code == 413

    # Upload room 0 and room 1 -> both cached
    mgr.set_room_branding_image(0, img0)
    mgr.set_room_branding_image(1, img1)
    assert mgr.branding_cache_bytes == cap
    assert list(mgr._branding_lru.keys()) == [0, 1]

    # Upload room 2 -> oldest (room 0) evicted cleanly back to "global"
    mgr.set_room_branding_image(2, img2)
    assert mgr.branding_cache_bytes == cap
    assert list(mgr._branding_lru.keys()) == [1, 2]
    assert mgr.get_room_branding(0) is None
    st0 = mgr.get_state(0, mark_polled=False)
    assert st0["brandingMode"] == "global"
    assert st0["brandingVersion"] == ""
    assert st0["hasRoomBranding"] is False

    # Reading room 1 refreshes its LRU position -> uploading room 3 evicts room 2 instead!
    got1 = mgr.get_room_branding(1)
    assert got1 is not None and got1[0] == img1
    mgr.set_room_branding_image(3, img3)
    assert list(mgr._branding_lru.keys()) == [1, 3]
    assert mgr.get_room_branding(2) is None
    assert mgr.get_room_branding(1) is not None
    assert mgr.get_room_branding(3) is not None

    # clear_room(1) evicts from LRU & wipes all branding fields
    mgr.clear_room(1)
    assert 1 not in mgr._branding_lru
    assert mgr.branding_cache_bytes == len(img3)
    assert mgr.get_room_branding(1) is None
    st1 = mgr.get_state(1, mark_polled=False)
    assert st1["brandingMode"] == "global"
    assert st1["brandingVersion"] == ""
    assert st1["brandingSeq"] == 0
    assert st1["brandingPinTag"] == ""
    assert st1["hasRoomBranding"] is False

    # Abandonment auto-purge: poll room 3, then advance beyond abandoned_clear_seconds (900s)
    mgr.get_state(3, mark_polled=True)
    now[0] += 905.0
    assert mgr.get_room_branding(3) is None
    assert 3 not in mgr._branding_lru
    assert mgr.branding_cache_bytes == 0
    st3 = mgr.get_state(3, mark_polled=False)
    assert st3["brandingMode"] == "global"
    assert st3["brandingVersion"] == ""
    assert st3["brandingSeq"] == 0
    assert st3["brandingPinTag"] == ""
    assert st3["hasRoomBranding"] is False

    # Inactivity TTL auto-purge (unpolled room with branding only)
    mgr.set_room_branding_image(4, img0)
    assert mgr.branding_cache_bytes == len(img0)
    now[0] += 3605.0
    expired = mgr.cleanup_expired()
    assert 4 in expired
    assert mgr.branding_cache_bytes == 0
    assert 4 not in mgr._branding_lru
    assert mgr.get_room_branding(4) is None
    assert mgr.get_state(4, mark_polled=False)["brandingMode"] == "global"


# ---------------------------------------------------------------------------
# 9. Admin Active Rooms Summary Includes brandingMode
# ---------------------------------------------------------------------------


def test_list_active_rooms_summary_includes_branding_mode(tmp_path: Path) -> None:
    jpg_b64 = base64.b64encode(_make_minimal_jpeg()).decode("ascii")
    app = _make_app(tmp_path, room_branding_rate_limit_per_10min=20)

    with TestClient(app) as client:
        token = (tmp_path / "state" / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}

        # Room 0: custom branding only
        assert client.post("/api/v1/rooms/0/branding", json={"imageBase64": jpg_b64}).status_code == 200
        # Room 1: hidden ("none") branding only
        assert client.post("/api/v1/rooms/1/meta", json={"brandingMode": "none"}).status_code == 200
        # Room 2: queue item with default "global" branding
        assert (
            client.post(
                "/api/v1/rooms/2/enqueue",
                json={"url": "https://cdn.example.com/clip.mp4", "title": "Clip"},
            ).status_code
            == 201
        )

        resp = client.get("/api/v1/internal/rooms", headers=auth)
        assert resp.status_code == 200
        by_room = {row["room"]: row for row in resp.json()["rooms"]}
        assert by_room[0]["brandingMode"] == "custom"
        assert by_room[1]["brandingMode"] == "none"
        assert by_room[2]["brandingMode"] == "global"

        # Admin force-clear wipes branding cleanly from room 0
        clr = client.post("/api/v1/internal/rooms/0/clear", headers=auth)
        assert clr.status_code == 200
        assert client.get("/api/v1/rooms/0/branding/idle.jpg").status_code == 404
        assert app.state.runtime.room_manager.branding_cache_bytes == 0
