"""v2.6.0 tests: 2048x2048 Room Branding Atlas Compositor, Slot Previews & Venue Theme Engine."""

from __future__ import annotations

import base64
import io
import json
import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from PIL import Image

from app import (
    PROTOCOL_VERSION,
    ROOM_BRANDING_UPLOAD_LIMIT_PER_10MIN,
    SERVER_VERSION,
)
from app.branding_atlas import (
    ATLAS_HEIGHT,
    ATLAS_WIDTH,
    BrandingAtlasError,
    compose_branding_atlas,
    normalize_atlas_slot_image,
)
from app.main import create_app
from app.models import ServerSettings
from app.resolver import MediaResolver, ResolvedStream
from app.rooms import RoomManager, compute_room_pin_tag
from app.store import StateStore
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]
NS8_ROOT = REPO_ROOT / "ns8-vrvideo"
SCHEMAS_DIR = REPO_ROOT / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _make_solid_png(width: int, height: int, rgba: tuple[int, int, int, int]) -> bytes:
    img = Image.new("RGBA", (width, height), rgba)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_solid_jpeg(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    img = Image.new("RGB", (width, height), rgb)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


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


def _make_app(
    tmp_path: Path,
    *,
    settings: ServerSettings | None = None,
    room_manager: RoomManager | None = None,
    rate_limit: int = 40,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    if settings is not None:
        StateStore(data_dir).save_settings(settings)
    updater = YtdlpUpdater(ytdlp_dir)
    return create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_StubResolver(updater),
        updater=updater,
        room_manager=room_manager,
        room_branding_rate_limit_per_10min=rate_limit,
        enable_background_tasks=False,
    )


# ---------------------------------------------------------------------------
# 1. Version 2.6.0 & Pillow Requirement
# ---------------------------------------------------------------------------


def test_v260_version_and_pillow_requirement(tmp_path: Path) -> None:
    assert SERVER_VERSION == "2.11.3"
    assert PROTOCOL_VERSION == 1

    ui_pkg = json.loads((NS8_ROOT / "ui" / "package.json").read_text(encoding="utf-8"))
    assert ui_pkg["version"] == "2.11.3"

    reqs = (NS8_ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8")
    assert "Pillow>=10.4.0,<12.0.0" in reqs

    app = _make_app(tmp_path)
    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        assert client.get("/api/v1/health").json()["serverVersion"] == "2.11.3"
        assert client.get("/api/v1/config.json").json()["serverVersion"] == "2.11.3"
        sw = client.get("/sw.js")
        assert sw.status_code == 200
        assert "VR-Video v2.11.3" in sw.text
        assert "vrvideo-shell-v2113" in sw.text


# ---------------------------------------------------------------------------
# 2. 2048x2048 Atlas Compositor Layout, Alpha & Fallback Tests
# ---------------------------------------------------------------------------


def test_compose_branding_atlas_pillow_uv_regions_and_alpha() -> None:
    # Transparent center-square logo with red core + green poster + blue banner
    logo_img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    for y in range(64, 192):
        for x in range(64, 192):
            logo_img.putpixel((x, y), (240, 30, 30, 255))
    logo_buf = io.BytesIO()
    logo_img.save(logo_buf, format="PNG")
    logo_bytes = normalize_atlas_slot_image(logo_buf.getvalue(), "logo")
    assert logo_bytes.startswith(b"\x89PNG\r\n\x1a\n")

    poster_bytes = normalize_atlas_slot_image(_make_solid_jpeg(400, 400, (25, 220, 60)), "poster")
    banner_bytes = normalize_atlas_slot_image(_make_solid_jpeg(800, 400, (30, 90, 245)), "banner")

    atlas_bytes = compose_branding_atlas(
        slots={"logo": logo_bytes, "poster": poster_bytes, "banner": banner_bytes},
        venue_mode="club",
        brand_color_a="#00E5FF",
        brand_color_b="#FF1FAD",
        event_title="Club Atlas Test",
        event_ticker="Live DJs all night",
    )
    assert atlas_bytes.startswith(b"\xff\xd8\xff")
    assert atlas_bytes.endswith(b"\xff\xd9")

    with Image.open(io.BytesIO(atlas_bytes)) as atlas:
        assert atlas.size == (ATLAS_WIDTH, ATLAS_HEIGHT)
        assert atlas.mode == "RGB"

        # LOGO region (0..1024, 0..1024): center (512, 512) is red, outer transparent area (120, 120) is dark studio
        lr, lg, lb = atlas.getpixel((512, 512))
        assert lr > 180 and lg < 80 and lb < 80
        or_, og, ob = atlas.getpixel((120, 120))
        assert or_ < 80 and og < 90 and ob < 110

        # POSTER region (1024..2048, 0..1024): center (1536, 512) is green
        pr, pg, pb = atlas.getpixel((1536, 512))
        assert pg > 180 and pr < 80 and pb < 90

        # BANNER region (0..2048, 1024..2048): center (1024, 1536) is blue
        br, bg, bb = atlas.getpixel((1024, 1536))
        assert bb > 180 and br < 80 and bg < 130


def test_compose_branding_atlas_fallbacks_and_no_pillow_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    # Omitted slots -> renders stylized fallback emblem, poster tile, and banner badge
    fallback_atlas = compose_branding_atlas(
        slots={},
        venue_mode="cinema",
        brand_color_a="#E11D48",
        brand_color_b="#F59E0B",
        event_title="Premiere Screening",
        event_ticker="Doors open 20:00",
    )
    with Image.open(io.BytesIO(fallback_atlas)) as img:
        assert img.size == (2048, 2048)

    fake_jpeg = _make_solid_jpeg(16, 16, (10, 20, 30))
    slot_jpeg = _make_solid_jpeg(64, 64, (255, 0, 0))

    # Without Pillow AND without ffmpeg -> clear BrandingAtlasError
    with monkeypatch.context() as mp:
        mp.setitem(sys.modules, "PIL", None)
        with pytest.raises(BrandingAtlasError, match="Pillow or ffmpeg"):
            compose_branding_atlas(slots={}, ffmpeg_path=None)

        # Mocked ffmpeg fallback produces 2048x2048 JPEG cleanly
        class _Proc:
            returncode = 0
            stdout = fake_jpeg
            stderr = b""

        def _fake_run(cmd, **kwargs):
            out_file = Path(cmd[-1])
            out_file.write_bytes(fake_jpeg)
            return _Proc()

        with patch("app.branding_atlas.subprocess.run", side_effect=_fake_run):
            composed = compose_branding_atlas(
                slots={"logo": slot_jpeg},
                ffmpeg_path="/usr/bin/ffmpeg",
            )
            assert composed == fake_jpeg


# ---------------------------------------------------------------------------
# 3. Atlas Upload, Slot Previews, Partial Updates & Legacy Reset
# ---------------------------------------------------------------------------


def test_atlas_upload_partial_updates_slot_previews_and_legacy_reset(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    room_validator = _validator("room_state")
    logo_b64 = "data:image/png;base64," + base64.b64encode(
        _make_solid_png(128, 128, (220, 40, 80, 255))
    ).decode("ascii")
    poster_b64 = base64.b64encode(_make_solid_jpeg(256, 256, (30, 200, 90))).decode("ascii")
    banner_b64 = base64.b64encode(_make_solid_jpeg(512, 256, (40, 120, 240))).decode("ascii")

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        # Step 1: Upload logo + theme only
        r1 = client.post(
            "/api/v1/rooms/3/branding/atlas",
            json={
                "logoBase64": logo_b64,
                "venueMode": "club",
                "brandColorA": "#00e5ff",
                "brandColorB": "#ff1fad",
                "eventTitle": "Saturday Rave",
                "eventTicker": "Main Floor Live",
            },
        )
        assert r1.status_code == 200
        j1 = r1.json()
        assert j1["ok"] is True
        assert j1["room"] == 3
        assert j1["brandingMode"] == "custom"
        assert j1["brandingLayout"] == "atlas2048"
        assert j1["brandingSeq"] == 1
        assert j1["brandingUrl"] == "/api/v1/rooms/3/branding/idle.jpg"
        assert j1["sizeBytes"] > 0
        room_validator.validate(j1["state"])
        assert j1["state"]["brandingLayout"] == "atlas2048"
        assert j1["state"]["venueMode"] == "club"
        assert j1["state"]["brandColorA"] == "#00E5FF"
        assert j1["state"]["brandColorB"] == "#FF1FAD"
        assert j1["state"]["eventTitle"] == "Saturday Rave"
        assert j1["state"]["eventTicker"] == "Main Floor Live"

        # idle.jpg and atlas.jpg serve identical 2048x2048 JPEG
        idle_resp = client.get("/api/v1/rooms/3/branding/idle.jpg")
        atlas_resp = client.get("/api/v1/rooms/3/branding/atlas.jpg")
        assert idle_resp.status_code == 200
        assert atlas_resp.status_code == 200
        assert idle_resp.content == atlas_resp.content
        assert client.head("/api/v1/rooms/3/branding/atlas.jpg").status_code == 200
        with Image.open(io.BytesIO(atlas_resp.content)) as atlas_img:
            assert atlas_img.size == (2048, 2048)

        # Slot previews: logo=200 PNG with ETag/304, poster/banner=404, invalid slot=404
        logo_slot = client.get("/api/v1/rooms/3/branding/slot/logo")
        assert logo_slot.status_code == 200
        assert logo_slot.headers["content-type"] == "image/png"
        assert logo_slot.headers["cache-control"] == "no-cache"
        etag = logo_slot.headers["etag"]
        assert client.get("/api/v1/rooms/3/branding/slot/logo", headers={"If-None-Match": etag}).status_code == 304
        assert client.head("/api/v1/rooms/3/branding/slot/logo").status_code == 200
        assert client.get("/api/v1/rooms/3/branding/slot/poster").status_code == 404
        assert client.get("/api/v1/rooms/3/branding/slot/banner").status_code == 404
        assert client.get("/api/v1/rooms/3/branding/slot/unknown").status_code == 404

        # Step 2: Upload poster + banner individually -> logo & theme MUST be preserved!
        r2 = client.post(
            "/api/v1/rooms/3/branding/atlas",
            json={"posterBase64": poster_b64, "bannerBase64": banner_b64},
        )
        assert r2.status_code == 200
        j2 = r2.json()
        assert j2["brandingSeq"] == 2
        assert j2["state"]["venueMode"] == "club"
        assert j2["state"]["eventTitle"] == "Saturday Rave"
        assert client.get("/api/v1/rooms/3/branding/slot/logo").status_code == 200
        assert client.get("/api/v1/rooms/3/branding/slot/poster").status_code == 200
        assert client.get("/api/v1/rooms/3/branding/slot/banner").status_code == 200

        # Step 3: clearSlots removes only logo while keeping poster & banner
        r3 = client.post(
            "/api/v1/rooms/3/branding/atlas",
            json={"clearSlots": ["logo"]},
        )
        assert r3.status_code == 200
        assert r3.json()["brandingSeq"] == 3
        assert client.get("/api/v1/rooms/3/branding/slot/logo").status_code == 404
        assert client.get("/api/v1/rooms/3/branding/slot/poster").status_code == 200
        assert client.get("/api/v1/rooms/3/branding/slot/banner").status_code == 200

        # Step 4: Legacy single-image POST /branding switches brandingLayout back to "single" & clears slots
        legacy_up = client.post("/api/v1/rooms/3/branding", json={"imageBase64": poster_b64})
        assert legacy_up.status_code == 200
        assert legacy_up.json()["state"]["brandingLayout"] == "single"
        assert client.get("/api/v1/rooms/3/branding/slot/poster").status_code == 404
        assert client.get("/api/v1/rooms/3/branding/slot/banner").status_code == 404


# ---------------------------------------------------------------------------
# 4. /meta Venue Theme Toggle, PIN Protection, Rate Limit & Size Guard
# ---------------------------------------------------------------------------


def test_meta_venue_theme_toggle_pin_and_validation(tmp_path: Path) -> None:
    app = _make_app(tmp_path, rate_limit=ROOM_BRANDING_UPLOAD_LIMIT_PER_10MIN)
    room_validator = _validator("room_state")

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        # Instant theme update via /meta without uploading images
        m1 = client.post(
            "/api/v1/rooms/5/meta",
            json={
                "venueMode": "karaoke",
                "brandColorA": "#ec4899",
                "brandColorB": "#38bdf8",
                "eventTitle": "Karaoke Friday",
                "eventTicker": "Queue your tracks now!",
                "pin": "1357",
            },
        )
        assert m1.status_code == 200
        j1 = m1.json()
        assert j1["ok"] is True
        assert j1["venueMode"] == "karaoke"
        assert j1["brandColorA"] == "#EC4899"
        assert j1["brandColorB"] == "#38BDF8"
        assert j1["eventTitle"] == "Karaoke Friday"
        assert j1["eventTicker"] == "Queue your tracks now!"
        assert j1["brandingSeq"] == 1
        assert j1["brandingPinTag"] == compute_room_pin_tag(5, 1, "1357")
        assert "1357" not in m1.text
        room_validator.validate(j1["state"])

        # Reject invalid theme values
        assert client.post("/api/v1/rooms/5/meta", json={"venueMode": "invalid"}).status_code == 400
        assert client.post("/api/v1/rooms/5/meta", json={"brandColorA": "nothex"}).status_code == 400
        assert client.post("/api/v1/rooms/5/meta", json={"eventTitle": "x" * 81}).status_code == 400
        assert client.post("/api/v1/rooms/5/meta", json={"eventTicker": "x" * 161}).status_code == 400

        # Lock room 9 with PIN and verify /branding/atlas + /meta enforce PIN
        assert client.post("/api/v1/rooms/9/pin", json={"pin": "9876"}).status_code == 200
        assert client.post("/api/v1/rooms/9/branding/atlas", json={"venueMode": "expo"}).status_code == 403
        assert client.post("/api/v1/rooms/9/meta", json={"venueMode": "expo", "pin": "0000"}).status_code == 403
        ok_atlas = client.post("/api/v1/rooms/9/branding/atlas", json={"venueMode": "expo", "pin": "9876"})
        assert ok_atlas.status_code == 200
        assert ok_atlas.json()["state"]["venueMode"] == "expo"

        # Oversized >2 MB slot payload -> 413
        oversized = base64.b64encode(b"\xff\xd8\xff" + (b"\x00" * (2 * 1024 * 1024 + 32))).decode("ascii")
        assert client.post("/api/v1/rooms/2/branding/atlas", json={"posterBase64": oversized}).status_code == 413

        # Upload rate limit (6 per 10 min -> 7th returns 429)
        headers = {"X-Forwarded-For": "203.0.113.77"}
        for i in range(ROOM_BRANDING_UPLOAD_LIMIT_PER_10MIN):
            r = client.post(
                f"/api/v1/rooms/{10 + i}/branding/atlas",
                json={"venueMode": "bar"},
                headers=headers,
            )
            assert r.status_code == 200
        r_limit = client.post(
            "/api/v1/rooms/20/branding/atlas",
            json={"venueMode": "bar"},
            headers=headers,
        )
        assert r_limit.status_code == 429
        assert r_limit.json()["error"]["code"] == "RATE_LIMITED"


# ---------------------------------------------------------------------------
# 5. Bounded LRU Cache Accounting (Atlas + Slots), DELETE & Expiry
# ---------------------------------------------------------------------------


def test_atlas_lru_accounting_delete_and_expiry(tmp_path: Path) -> None:
    now = [2000.0]
    logo_bytes = _make_solid_png(64, 64, (255, 0, 0, 255))
    fake_atlas_a = _make_solid_jpeg(32, 32, (1, 2, 3)) + (b"\x00" * 500)
    fake_atlas_b = _make_solid_jpeg(32, 32, (4, 5, 6)) + (b"\x00" * 500)
    single_room_total = len(fake_atlas_a) + len(logo_bytes)

    mgr = RoomManager(
        max_rooms=8,
        inactivity_ttl_seconds=1800.0,
        abandoned_clear_seconds=600.0,
        max_branding_cache_bytes=single_room_total + 100,  # Fits only 1 atlas+slot room at a time
        clock=lambda: now[0],
    )

    mgr.set_room_branding_atlas(
        0,
        slot_updates={"logo": logo_bytes},
        venue_mode="club",
        brand_color_a="#00E5FF",
        event_title="Room 0 Party",
        compose_fn=lambda **_kw: fake_atlas_a,
    )
    assert mgr.branding_cache_bytes == single_room_total
    assert mgr.get_room_branding_slot(0, "logo") is not None

    # Adding room 1 evicts room 0's atlas AND slots cleanly
    mgr.set_room_branding_atlas(
        1,
        slot_updates={"logo": logo_bytes},
        venue_mode="bar",
        compose_fn=lambda **_kw: fake_atlas_b,
    )
    assert mgr.branding_cache_bytes == len(fake_atlas_b) + len(logo_bytes)
    assert mgr.get_room_branding(0) is None
    assert mgr.get_room_branding_slot(0, "logo") is None
    st0 = mgr.get_state(0, mark_polled=False)
    assert st0["brandingMode"] == "global"
    assert st0["brandingLayout"] == "single"

    # Inactivity expiry resets atlas, slots, and theme fields
    now[0] += 1805.0
    expired = mgr.cleanup_expired()
    assert 1 in expired
    assert mgr.branding_cache_bytes == 0
    st1 = mgr.get_state(1, mark_polled=False)
    assert st1["brandingLayout"] == "single"
    assert st1["venueMode"] == "default"
    assert st1["brandColorA"] == ""
    assert st1["eventTitle"] == ""

    # DELETE /branding resets brandingLayout="single" & slots; ?resetTheme=true clears theme too
    app = _make_app(tmp_path)
    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        logo_b64 = base64.b64encode(logo_bytes).decode("ascii")
        assert client.post(
            "/api/v1/rooms/2/branding/atlas",
            json={
                "logoBase64": logo_b64,
                "venueMode": "panel",
                "brandColorA": "#38BDF8",
                "eventTitle": "Creator Talk",
            },
        ).status_code == 200

        del1 = client.delete("/api/v1/rooms/2/branding")
        assert del1.status_code == 200
        assert del1.json()["brandingLayout"] == "single"
        assert del1.json()["state"]["brandingLayout"] == "single"
        assert client.get("/api/v1/rooms/2/branding/slot/logo").status_code == 404
        assert del1.json()["state"]["venueMode"] == "panel"

        del2 = client.delete("/api/v1/rooms/2/branding?resetTheme=true")
        assert del2.status_code == 200
        assert del2.json()["state"]["venueMode"] == "default"
        assert del2.json()["state"]["brandColorA"] == ""
        assert del2.json()["state"]["eventTitle"] == ""
