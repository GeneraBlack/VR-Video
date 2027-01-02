"""v2.22.0 tests: Branding Engine v2 — Smart Atlas 2.0, Cutout PNG, Color Extraction,
Dynamic Boards & 4-Slide Carousel, Persistent Brand-Kits (.vrbrand.json), Brand-Drop,
HD Intro Stinger MP4 Range Streaming, Global/Profile Config v2, and Branded OBS Overlay.
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import math
import shutil
import struct
import time
import wave
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from PIL import Image

from app.brand_kits import BRAND_KIT_SCHEMA, MAX_IMPORT_BUNDLE_BYTES, BrandKitError, DiskBrandKitStore
from app.branding_atlas import (
    ATLAS_HEIGHT,
    ATLAS_WIDTH,
    BANNER_BOX,
    BRANDING_EXTRAS_DEFAULT,
    BRANDING_FX_DEFAULT,
    LOGO_BOX,
    POSTER_BOX,
    SlotTransform,
    compose_branding_atlas,
    detect_atlas_media_type,
    extract_dominant_palette,
    normalize_atlas_slot_image,
    pack_branding_extras,
    pack_branding_fx,
    pack_branding_studio,
    unpack_branding_extras,
    unpack_branding_fx,
)
from app.branding_stinger import BrandStingerManager
from app.main import create_app
from app.models import DEFAULT_SCENE_LAYER_LABELS, ServerSettings
from app.resolver import MediaResolver, ResolvedStream
from app.rooms import compute_room_pin_tag
from app.store import StateStore
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]
SCHEMAS_DIR = REPO_ROOT / "protocol" / "v1" / "schemas"
RULES_CS_PATH = REPO_ROOT / "packages" / "com.vrvideo.player" / "Runtime" / "Core" / "VRVideoRules.cs"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _make_solid_png(width: int, height: int, rgba: tuple[int, int, int, int]) -> bytes:
    img = Image.new("RGBA", (width, height), rgba)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_padded_logo_png(
    *,
    size: int = 256,
    core_margin: int = 88,
    core_rgba: tuple[int, int, int, int] = (0, 225, 255, 255),
    accent_rgba: tuple[int, int, int, int] = (255, 30, 175, 255),
) -> bytes:
    """Create a two-tone logo centered inside large transparent margins for auto-trim & palette tests."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    mid = size // 2
    for y in range(core_margin, size - core_margin):
        for x in range(core_margin, size - core_margin):
            img.putpixel((x, y), core_rgba if x < mid else accent_rgba)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_solid_jpeg(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    img = Image.new("RGB", (width, height), rgb)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def _make_wav_jingle(duration_sec: float = 0.6, sample_rate: int = 22050, freq_hz: float = 440.0) -> bytes:
    """Synthesize a small valid mono PCM WAV jingle purely in stdlib."""
    frame_count = max(1, int(sample_rate * duration_sec))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(frame_count):
            val = int(12000 * math.sin(2.0 * math.pi * freq_hz * (i / sample_rate)))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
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
    branding_rate_limit: int = 50,
    stinger_rate_limit: int = 4,
    color_extract_rate_limit: int = 30,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    stinger_dir = tmp_path / "stingers"
    if settings is not None:
        StateStore(data_dir).save_settings(settings)
    updater = YtdlpUpdater(ytdlp_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_StubResolver(updater),
        updater=updater,
        room_branding_rate_limit_per_10min=branding_rate_limit,
        stinger_rate_limit_per_5min=stinger_rate_limit,
        color_extract_rate_limit_per_min=color_extract_rate_limit,
        stinger_manager=BrandStingerManager(cache_dir=stinger_dir),
        enable_background_tasks=False,
    )
    return app, data_dir


# ---------------------------------------------------------------------------
# 1. Bit-Exact Parity: pack_branding_fx & pack_branding_extras vs C# VRVideoRules
# ---------------------------------------------------------------------------


def test_bit_packing_parity_with_csharp_rules() -> None:
    # Exact default constants matching VRVideoRules.cs
    assert BRANDING_FX_DEFAULT == 134217664
    assert BRANDING_EXTRAS_DEFAULT == 0
    assert pack_branding_fx() == BRANDING_FX_DEFAULT
    assert pack_branding_extras(carousel_interval_sec=10) == BRANDING_EXTRAS_DEFAULT
    assert pack_branding_extras() == (1 << 16)  # 15s default -> carousel_interval_idx=1
    assert pack_branding_studio(None) == (BRANDING_FX_DEFAULT, BRANDING_EXTRAS_DEFAULT)

    if RULES_CS_PATH.is_file():
        cs_text = RULES_CS_PATH.read_text(encoding="utf-8")
        assert "BRANDING_FX_DEFAULT = 134217664" in cs_text
        assert "BRANDING_EXTRAS_DEFAULT = 0" in cs_text

    # Full FX bit-layout verification (31-bit strictly non-negative)
    fx_val = pack_branding_fx(
        signage_effect="audiolink",  # 4 -> bits 0..2
        frame_style="none",          # 2 -> bits 3..4
        logo_transparent=True,       # 1 -> bit 5
        room_brightness_pct=65,      # 65 -> bits 6..12
        neon_intensity_pct=90,       # 90 -> bits 13..19
        fog_density_pct=42,          # 42 -> bits 20..26
        gobo_enabled=True,           # 1 -> bit 27
        gobo_rotate=True,            # 1 -> bit 28
        carousel_slides=4,           # 3 -> bits 29..30
    )
    expected_fx = (
        4
        | (2 << 3)
        | (1 << 5)
        | (65 << 6)
        | (90 << 13)
        | (42 << 20)
        | (1 << 27)
        | (1 << 28)
        | (3 << 29)
    )
    assert fx_val == expected_fx
    assert 0 <= fx_val <= 0x7FFFFFFF
    unpacked_fx = unpack_branding_fx(fx_val)
    assert unpacked_fx == {
        "signageEffect": "audiolink",
        "frameStyle": "none",
        "logoTransparent": True,
        "roomBrightnessPct": 65,
        "neonIntensityPct": 90,
        "fogDensityPct": 42,
        "goboEnabled": True,
        "goboRotate": True,
        "carouselSlides": 4,
    }

    # Full Extras bit-layout verification (24-bit strictly non-negative)
    extras_val = pack_branding_extras(
        scene_layer_mask=0b10100101,
        scene_layer_override_mask=0b11110011,
        carousel_interval_sec=20,    # idx 2 -> bits 16..17
        welcome_banner_enabled=True, # 1 -> bit 18
        brand_drop_kind="burst",     # idx 2 -> bits 19..20
        photo_wall_tile_count=5,     # idx 3 -> bits 21..23
    )
    expected_extras = (
        0b10100101
        | (0b11110011 << 8)
        | (2 << 16)
        | (1 << 18)
        | (2 << 19)
        | (3 << 21)
    )
    assert extras_val == expected_extras
    assert 0 <= extras_val <= 0xFFFFFF
    unpacked_extras = unpack_branding_extras(extras_val)
    assert unpacked_extras == {
        "sceneLayerMask": 0b10100101,
        "sceneLayerOverrideMask": 0b11110011,
        "carouselIntervalSec": 20,
        "welcomeBannerEnabled": True,
        "brandDropKind": "burst",
        "photoWallTileCount": 5,
        "logoFit": "contain",
        "posterFit": "contain",
        "bannerFit": "contain",
    }

    # Exact 30-bit per-slot Fit Mode parity (bits 24..29, must match C# VRVideoRules bit-for-bit)
    extras_with_fits = pack_branding_extras(
        scene_layer_mask=0xA5,
        scene_layer_override_mask=0xFF,
        carousel_interval_sec=20,
        welcome_banner_enabled=True,
        brand_drop_kind="burst",
        photo_wall_tile_count=5,
        logo_fit="cover",           # 1 -> bits 24..25
        poster_fit="blur_backdrop", # 2 -> bits 26..27
        banner_fit="cover",         # 1 -> bits 28..29
    )
    expected_fits_bits = (
        0xA5 | (0xFF << 8) | (2 << 16) | (1 << 18) | (2 << 19) | (3 << 21)
        | (1 << 24) | (2 << 26) | (1 << 28)
    )
    assert extras_with_fits == expected_fits_bits
    assert 0 <= extras_with_fits <= 0x3FFFFFFF
    unpacked_fits = unpack_branding_extras(extras_with_fits)
    assert unpacked_fits["logoFit"] == "cover"
    assert unpacked_fits["posterFit"] == "blur_backdrop"
    assert unpacked_fits["bannerFit"] == "cover"

    # pack_branding_studio end-to-end check (including per-slot fit modes)
    fx_s, ex_s = pack_branding_studio(
        {
            "frameStyle": "minimal",
            "logoBgMode": "transparent",
            "posterMode": "carousel",
            "carouselSlides": 3,
            "carouselIntervalSec": 30,
            "sceneLayerMask": 0x05,
            "sceneLayerOverrideMask": 0x0F,
            "welcomeBannerEnabled": True,
            "brandDropKind": "spark",
            "photoWallTileCount": 4,
            "slotTransforms": {
                "logo": {"fit": "cover"},
                "poster": {"fit": "blur_backdrop"},
                "banner": {"fit": "contain"},
            },
            "atmosphere": {
                "signageEffect": "sweep",
                "roomBrightnessPct": 80,
                "neonIntensityPct": 75,
                "fogDensityPct": 127,
                "goboEnabled": True,
                "goboRotate": False,
            },
        }
    )
    assert unpack_branding_fx(fx_s)["carouselSlides"] == 3
    assert unpack_branding_fx(fx_s)["logoTransparent"] is True
    assert unpack_branding_fx(fx_s)["signageEffect"] == "sweep"
    assert unpack_branding_extras(ex_s)["carouselIntervalSec"] == 30
    assert unpack_branding_extras(ex_s)["brandDropKind"] == "spark"
    assert unpack_branding_extras(ex_s)["photoWallTileCount"] == 4


# ---------------------------------------------------------------------------
# 2. Smart Scaling, Auto-Trim, Transparent PNG Cutout Atlas & Recomposition
# ---------------------------------------------------------------------------


def test_smart_scaling_clamping_and_auto_trim() -> None:
    clamped = SlotTransform.from_any(
        {
            "fit": "blur_backdrop",
            "zoom": 9.9,
            "offsetX": -5.0,
            "offsetY": 5.0,
            "padding": 999,
            "autoTrim": True,
        },
        slot="logo",
    )
    assert clamped.fit == "blur_backdrop"
    assert clamped.zoom == 1.5
    assert clamped.offset_x == -0.5
    assert clamped.offset_y == 0.5
    assert clamped.padding == 120
    assert clamped.auto_trim is True

    clamped_low = SlotTransform.from_any(
        {"fit": "invalid_fit", "zoom": 0.1, "padding": -10, "autoTrim": False},
        slot="poster",
    )
    assert clamped_low.fit == "contain"
    assert clamped_low.zoom == 0.6
    assert clamped_low.padding == 0
    assert clamped_low.auto_trim is False

    # Auto-trim expands the visible logo core well past pixel (220, 512) compared to autoTrim=False
    padded_logo = _make_padded_logo_png(size=256, core_margin=96, core_rgba=(240, 30, 30, 255), accent_rgba=(240, 30, 30, 255))
    no_trim_png = compose_branding_atlas(
        slots={"logo": padded_logo},
        branding_studio={
            "logoBgMode": "transparent",
            "slotTransforms": {"logo": {"fit": "contain", "zoom": 1.0, "padding": 32, "autoTrim": False}},
        },
    )
    trimmed_png = compose_branding_atlas(
        slots={"logo": padded_logo},
        branding_studio={
            "logoBgMode": "transparent",
            "slotTransforms": {"logo": {"fit": "contain", "zoom": 1.0, "padding": 32, "autoTrim": True}},
        },
    )
    with Image.open(io.BytesIO(no_trim_png)) as im_raw, Image.open(io.BytesIO(trimmed_png)) as im_trim:
        assert im_raw.getpixel((200, 512))[3] == 0
        assert im_trim.getpixel((200, 512))[3] > 200

    # Fit modes: contain, cover, blur_backdrop all produce valid 2048x2048 JPEGs AND are visually distinct
    # even on a 1:1 square image with padding (cover bleeds edge-to-edge; blur_backdrop floats card on blurred aura)
    wide_poster = _make_solid_jpeg(600, 200, (40, 180, 90))
    rendered_wide: dict[str, bytes] = {}
    for fit_mode in ("contain", "cover", "blur_backdrop"):
        out = compose_branding_atlas(
            slots={"poster": wide_poster},
            branding_studio={
                "fontStyle": "cyber",
                "frameStyle": "minimal",
                "slotTransforms": {"poster": {"fit": fit_mode, "zoom": 1.15, "padding": 40}},
            },
        )
        assert detect_atlas_media_type(out) == "image/jpeg"
        with Image.open(io.BytesIO(out)) as im:
            assert im.size == (ATLAS_WIDTH, ATLAS_HEIGHT)
        rendered_wide[fit_mode] = out

    # Corner pixel inside POSTER_BOX (offset by 6px from top-left):
    # - contain: dark background (green channel low)
    # - cover: full-bleed bright green (green channel high ~180)
    # - blur_backdrop: visibly tinted glowing blurred backdrop (clearly brighter green than contain, softer than pure cover)
    px0, py0, _px1, _py1 = POSTER_BOX
    with (
        Image.open(io.BytesIO(rendered_wide["contain"])) as im_c,
        Image.open(io.BytesIO(rendered_wide["cover"])) as im_v,
        Image.open(io.BytesIO(rendered_wide["blur_backdrop"])) as im_b,
    ):
        g_contain = im_c.getpixel((px0 + 6, py0 + 6))[1]
        g_cover = im_v.getpixel((px0 + 6, py0 + 6))[1]
        g_blur = im_b.getpixel((px0 + 6, py0 + 6))[1]
        assert g_contain < 50
        assert g_cover > 150
        assert g_blur > g_contain + 30
        assert g_blur < g_cover

    # Even for a 1:1 square poster with default padding=40, contain/cover/blur_backdrop produce distinct outputs
    sq_poster = _make_solid_jpeg(256, 256, (230, 140, 30))
    sq_outs = {}
    for fit_mode in ("contain", "cover", "blur_backdrop"):
        sq_outs[fit_mode] = compose_branding_atlas(
            slots={"poster": sq_poster},
            branding_studio={"slotTransforms": {"poster": {"fit": fit_mode, "padding": 40}}},
        )
    assert sq_outs["contain"] != sq_outs["cover"]
    assert sq_outs["cover"] != sq_outs["blur_backdrop"]
    assert sq_outs["contain"] != sq_outs["blur_backdrop"]


def test_transparent_png_cutout_atlas_http_content_type_and_meta_recompose(tmp_path: Path) -> None:
    app, data_dir = _make_app(tmp_path)
    room_validator = _validator("room_state")
    logo_png = _make_padded_logo_png(size=256, core_margin=80)
    logo_b64 = "data:image/png;base64," + base64.b64encode(logo_png).decode("ascii")
    poster_b64 = base64.b64encode(_make_solid_jpeg(256, 256, (25, 190, 80))).decode("ascii")

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        # 1. Default studio mode -> opaque JPEG
        r_jpg = client.post(
            "/api/v1/rooms/1/branding/atlas",
            json={
                "logoBase64": logo_b64,
                "posterBase64": poster_b64,
                "venueMode": "club",
                "brandColorSurface": "#121826",
                "brandingStudio": {"logoBgMode": "studio", "frameStyle": "neon", "fontStyle": "modern"},
            },
        )
        assert r_jpg.status_code == 200
        j_jpg = r_jpg.json()
        assert j_jpg["brandingMediaType"] == "image/jpeg"
        assert j_jpg["brandColorSurface"] == "#121826"
        room_validator.validate(j_jpg["state"])
        img_jpg = client.get("/api/v1/rooms/1/branding/idle.jpg")
        assert img_jpg.status_code == 200
        assert img_jpg.headers["content-type"] == "image/jpeg"
        assert img_jpg.content.startswith(b"\xff\xd8\xff")
        assert client.head("/api/v1/rooms/1/branding/idle.jpg").headers["content-type"] == "image/jpeg"

        # 2. Switch to Transparent Cutout via POST /meta -> auto-recomposes active atlas2048 as RGBA PNG!
        r_meta_png = client.post(
            "/api/v1/rooms/1/meta",
            json={
                "brandingStudio": {
                    "logoBgMode": "transparent",
                    "frameStyle": "none",
                    "slotTransforms": {"logo": {"padding": 80, "autoTrim": True}},
                }
            },
        )
        assert r_meta_png.status_code == 200
        j_png = r_meta_png.json()
        assert j_png["brandingMediaType"] == "image/png"
        assert j_png["brandingVersion"] != j_jpg["brandingVersion"]
        assert unpack_branding_fx(j_png["brandingFxPacked"])["logoTransparent"] is True
        assert unpack_branding_fx(j_png["brandingFxPacked"])["frameStyle"] == "none"

        img_png = client.get("/api/v1/rooms/1/branding/idle.jpg")
        assert img_png.status_code == 200
        assert img_png.headers["content-type"] == "image/png"
        assert img_png.content.startswith(b"\x89PNG\r\n\x1a\n")
        assert client.head("/api/v1/rooms/1/branding/atlas.jpg").headers["content-type"] == "image/png"

        # Verify pixel alpha: alpha=0 in outer LOGO_BOX, alpha=255 in center LOGO_BOX, POSTER_BOX, BANNER_BOX
        with Image.open(io.BytesIO(img_png.content)) as im:
            assert im.size == (ATLAS_WIDTH, ATLAS_HEIGHT)
            assert im.mode == "RGBA"
            lx0, ly0, lx1, ly1 = LOGO_BOX
            px0, py0, px1, py1 = POSTER_BOX
            bx0, by0, bx1, by1 = BANNER_BOX
            assert im.getpixel((lx0 + 16, ly0 + 16))[3] == 0
            assert im.getpixel(((lx0 + lx1) // 2, (ly0 + ly1) // 2))[3] == 255
            assert im.getpixel(((px0 + px1) // 2, (py0 + py1) // 2))[3] == 255
            assert im.getpixel(((bx0 + bx1) // 2, (by0 + by1) // 2))[3] == 255

        # 3. Verify Global & Profile /branding/idle.jpg ALSO serve image/png when transparent cutout is saved
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}
        r_glob = client.post(
            "/api/v1/internal/branding/studio",
            headers=auth,
            json={
                "logoBase64": logo_b64,
                "brandColorSurface": "#0A101C",
                "brandingStudio": {"logoBgMode": "transparent", "frameStyle": "minimal"},
            },
        )
        assert r_glob.status_code == 200
        assert r_glob.json()["brandingMediaType"] == "image/png"
        g_img = client.get("/api/v1/branding/idle.jpg")
        assert g_img.status_code == 200
        assert g_img.headers["content-type"] == "image/png"
        assert client.head("/api/v1/branding/idle.jpg").headers["content-type"] == "image/png"


# ---------------------------------------------------------------------------
# 3. Color Extraction Endpoint (/api/v1/branding/extract-colors)
# ---------------------------------------------------------------------------


def test_extract_colors_endpoint_and_rate_limit(tmp_path: Path) -> None:
    app, data_dir = _make_app(tmp_path, color_extract_rate_limit=2)
    logo_png = _make_padded_logo_png(
        core_rgba=(0, 225, 255, 255),
        accent_rgba=(255, 30, 175, 255),
    )
    logo_b64 = "data:image/png;base64," + base64.b64encode(logo_png).decode("ascii")

    # Direct helper check
    pal = extract_dominant_palette(logo_png)
    assert pal["colorA"].startswith("#") and len(pal["colorA"]) == 7
    assert pal["colorB"].startswith("#") and len(pal["colorB"]) == 7
    assert pal["surfaceColor"].startswith("#") and len(pal["surfaceColor"]) == 7
    assert pal["colorA"] != pal["colorB"]

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}

        # Public extraction from imageBase64
        r1 = client.post(
            "/api/v1/branding/extract-colors",
            json={"imageBase64": logo_b64},
            headers={"X-Forwarded-For": "198.51.100.10"},
        )
        assert r1.status_code == 200
        j1 = r1.json()
        assert j1["ok"] is True
        assert j1["colorA"] == pal["colorA"]
        assert j1["colorB"] == pal["colorB"]
        assert j1["surfaceColor"] == pal["surfaceColor"]

        # Missing payload -> 400
        assert (
            client.post(
                "/api/v1/branding/extract-colors",
                json={},
                headers={"X-Forwarded-For": "198.51.100.10"},
            ).status_code
            == 400
        )

        # 3rd public call exceeds rate limit (2 / 60s) -> 429
        r_lim = client.post(
            "/api/v1/branding/extract-colors",
            json={"imageBase64": logo_b64},
            headers={"X-Forwarded-For": "198.51.100.10"},
        )
        assert r_lim.status_code == 429
        assert r_lim.json()["error"]["code"] == "RATE_LIMITED"

        # Save global logo, then extract via useServerLogo=True (internal token bypasses public limiter)
        assert (
            client.post(
                "/api/v1/internal/branding/atlas",
                headers=auth,
                json={"logoBase64": logo_b64},
            ).status_code
            == 200
        )
        r_srv = client.post(
            "/api/v1/branding/extract-colors",
            headers={**auth, "X-Forwarded-For": "198.51.100.10"},
            json={"useServerLogo": True},
        )
        assert r_srv.status_code == 200
        assert r_srv.json()["colorA"].startswith("#")


# ---------------------------------------------------------------------------
# 4. Dynamic Boards (lineup, info_qr, hybrid_qr, partners) & 4-Slide Carousel (10 Slots)
# ---------------------------------------------------------------------------


def test_dynamic_boards_partners_and_carousel_10_slots(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path)
    logo_b64 = base64.b64encode(_make_solid_png(128, 128, (0, 229, 255, 255))).decode("ascii")
    p1_b64 = base64.b64encode(_make_solid_png(128, 128, (255, 190, 20, 255))).decode("ascii")
    p2_b64 = base64.b64encode(_make_solid_png(128, 128, (50, 220, 120, 255))).decode("ascii")
    p3_b64 = base64.b64encode(_make_solid_png(128, 128, (180, 90, 255, 255))).decode("ascii")
    s1_b64 = base64.b64encode(_make_solid_jpeg(256, 256, (230, 35, 35))).decode("ascii")
    s2_b64 = base64.b64encode(_make_solid_jpeg(256, 256, (35, 220, 60))).decode("ascii")
    s3_b64 = base64.b64encode(_make_solid_jpeg(256, 256, (35, 85, 235))).decode("ascii")
    s4_b64 = base64.b64encode(_make_solid_jpeg(256, 256, (235, 200, 35))).decode("ascii")

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        # Upload all 4 carousel slides + 3 partner logos + primary logo
        r_car = client.post(
            "/api/v1/rooms/4/branding/atlas",
            json={
                "logoBase64": logo_b64,
                "partner1Base64": p1_b64,
                "partner2Base64": p2_b64,
                "partner3Base64": p3_b64,
                "slide1Base64": s1_b64,
                "slide2Base64": s2_b64,
                "slide3Base64": s3_b64,
                "slide4Base64": s4_b64,
                "venueMode": "club",
                "eventTitle": "Carousel & Partners Fest",
                "brandingStudio": {
                    "posterMode": "carousel",
                    "bannerMode": "partners",
                    "carouselSlides": 4,
                    "carouselIntervalSec": 20,
                    "boardConfig": {
                        "partnersHeading": "CO-HOSTS",
                        "carouselSources": ["slide1", "slide2", "slide3", "slide4"],
                        "lineup": [
                            {"time": "21:00", "act": "DJ Alpha", "active": False},
                            {"time": "22:30", "act": "DJ Beta", "active": True},
                        ],
                        "qrUrl": "https://discord.gg/vrvideo-test",
                        "qrLabel": "Join Discord",
                        "rulesLines": ["Respect everyone", "Have fun!"],
                    },
                },
            },
        )
        assert r_car.status_code == 200
        j_car = r_car.json()
        assert set(j_car["slots"]) == {
            "logo",
            "partner1",
            "partner2",
            "partner3",
            "slide1",
            "slide2",
            "slide3",
            "slide4",
        }
        assert unpack_branding_fx(j_car["brandingFxPacked"])["carouselSlides"] == 4
        assert unpack_branding_extras(j_car["brandingExtrasPacked"])["carouselIntervalSec"] == 20

        # All extra slot previews are retrievable via GET /branding/slot/{slot}
        for slot_k in ("partner1", "partner2", "partner3", "slide1", "slide2", "slide3", "slide4"):
            sr = client.get(f"/api/v1/rooms/4/branding/slot/{slot_k}")
            assert sr.status_code == 200

        # Verify 2x2 carousel quadrants inside POSTER_BOX (1024..2048, 0..1024) show Red, Green, Blue, Yellow!
        atlas_raw = client.get("/api/v1/rooms/4/branding/idle.jpg").content
        with Image.open(io.BytesIO(atlas_raw)) as im:
            assert im.size == (2048, 2048)
            q1 = im.getpixel((1280, 256))  # Top-Left: Red
            q2 = im.getpixel((1792, 256))  # Top-Right: Green
            q3 = im.getpixel((1280, 768))  # Bottom-Left: Blue
            q4 = im.getpixel((1792, 768))  # Bottom-Right: Yellow
            assert q1[0] > 180 and q1[1] < 80
            assert q2[1] > 180 and q2[0] < 80
            assert q3[2] > 180 and q3[0] < 80
            assert q4[0] > 180 and q4[1] > 160 and q4[2] < 90

        # Dynamic poster modes (lineup, info_qr with segno, hybrid_qr) + auto_stage banner recompose via /meta
        for p_mode in ("lineup", "info_qr", "hybrid_qr"):
            rm = client.post(
                "/api/v1/rooms/4/meta",
                json={
                    "brandingStudio": {
                        "posterMode": p_mode,
                        "bannerMode": "auto_stage",
                    }
                },
            )
            assert rm.status_code == 200
            assert rm.json()["brandingStudio"]["posterMode"] == p_mode
            assert unpack_branding_fx(rm.json()["brandingFxPacked"])["carouselSlides"] == 0
            fetched = client.get("/api/v1/rooms/4/branding/idle.jpg")
            assert fetched.status_code == 200
            with Image.open(io.BytesIO(fetched.content)) as im:
                assert im.size == (2048, 2048)


# ---------------------------------------------------------------------------
# 5. Brand-Kits Store, Public/Internal REST CRUD, .vrbrand.json Export/Import & Room Apply
# ---------------------------------------------------------------------------


def test_brand_kits_crud_export_import_security_and_room_apply(tmp_path: Path) -> None:
    app, data_dir = _make_app(tmp_path)
    logo_b64 = base64.b64encode(_make_padded_logo_png()).decode("ascii")
    partner_b64 = base64.b64encode(_make_solid_png(96, 96, (250, 200, 30, 255))).decode("ascii")
    jingle_wav = _make_wav_jingle(0.5)
    jingle_b64 = base64.b64encode(jingle_wav).decode("ascii")

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}

        # Initially empty
        r_list0 = client.get("/api/v1/branding/kits")
        assert r_list0.status_code == 200
        assert r_list0.json()["kits"] == []

        # Configure room 2 with atlas + studio v2 + jingle
        assert (
            client.post(
                "/api/v1/rooms/2/branding/atlas",
                json={
                    "logoBase64": logo_b64,
                    "partner1Base64": partner_b64,
                    "venueMode": "club",
                    "brandColorA": "#00E5FF",
                    "brandColorB": "#FF1FAD",
                    "brandColorSurface": "#101624",
                    "eventTitle": "Neon Syndicate Night",
                    "eventTicker": "Mainstage Open",
                    "brandingStudio": {
                        "fontStyle": "cyber",
                        "frameStyle": "minimal",
                        "logoBgMode": "transparent",
                        "welcomeBannerEnabled": True,
                        "photoWallTileCount": 4,
                        "sceneLayerMask": 0b00000101,
                        "sceneLayerOverrideMask": 0b00000111,
                        "atmosphere": {
                            "signageEffect": "audiolink",
                            "roomBrightnessPct": 70,
                            "neonIntensityPct": 95,
                            "fogDensityPct": 30,
                            "goboEnabled": True,
                            "goboRotate": True,
                        },
                    },
                },
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/v1/rooms/2/branding/stinger/jingle",
                json={"audioBase64": jingle_b64},
            ).status_code
            == 200
        )

        # Save Brand-Kit directly from Room 2
        r_save = client.post(
            "/api/v1/branding/kits",
            json={
                "name": "Neon Syndicate",
                "description": "Saturday Rave Takeover",
                "roomId": 2,
            },
        )
        assert r_save.status_code == 200
        kit = r_save.json()["kit"]
        kit_id = kit["id"]
        assert kit_id == "neon-syndicate"
        assert kit["hasLogo"] is True
        assert kit["hasJingle"] is True
        assert set(kit["slots"]) == {"logo", "partner1"}
        assert kit["brandColorSurface"] == "#101624"

        # Fetch kit detail + slot preview + ETag 304
        r_detail = client.get(f"/api/v1/branding/kits/{kit_id}")
        assert r_detail.status_code == 200
        assert r_detail.json()["kit"]["eventTitle"] == "Neon Syndicate Night"

        r_slot = client.get(f"/api/v1/branding/kits/{kit_id}/slot/logo")
        assert r_slot.status_code == 200
        assert r_slot.headers["content-type"] == "image/png"
        etag = r_slot.headers["etag"]
        assert client.get(f"/api/v1/branding/kits/{kit_id}/slot/logo", headers={"If-None-Match": etag}).status_code == 304
        assert client.head(f"/api/v1/branding/kits/{kit_id}/slot/logo").status_code == 200

        # Export .vrbrand.json bundle
        r_exp = client.get(f"/api/v1/branding/kits/{kit_id}/export")
        assert r_exp.status_code == 200
        assert ".vrbrand.json" in r_exp.headers.get("content-disposition", "")
        bundle = r_exp.json()
        assert bundle["schema"] == BRAND_KIT_SCHEMA
        assert bundle["kit"]["name"] == "Neon Syndicate"
        assert "logo" in bundle["slots"]
        assert bundle["jingle"] is not None

        # Import bundle round-trip (creates distinct copy with name override)
        r_imp = client.post(
            "/api/v1/branding/kits/import",
            json={"bundle": bundle, "name": "Neon Syndicate Clone"},
        )
        assert r_imp.status_code == 200
        clone_kit = r_imp.json()["kit"]
        assert clone_kit["id"] != kit_id
        assert clone_kit["name"] == "Neon Syndicate Clone"
        assert clone_kit["hasLogo"] is True
        assert clone_kit["hasJingle"] is True

        # Reject invalid/malicious & oversized bundles
        assert client.post("/api/v1/branding/kits/import", json={"bundle": {"schema": "evil/v1", "kit": {"name": "X"}}}).status_code == 400
        bad_slot_bundle = {
            "schema": BRAND_KIT_SCHEMA,
            "kit": {"name": "Bad Slot"},
            "slots": {"../../etc/passwd": {"dataBase64": logo_b64}},
        }
        assert client.post("/api/v1/branding/kits/import", json={"bundle": bad_slot_bundle}).status_code == 400
        oversized_raw = b'{"schema":"' + (b"a" * (MAX_IMPORT_BUNDLE_BYTES + 100000)) + b'"}'
        assert (
            client.post(
                "/api/v1/branding/kits/import",
                content=oversized_raw,
                headers={"Content-Type": "application/json"},
            ).status_code
            == 413
        )

        # Lock Room 7 with PIN and test 1-click Brand-Kit Apply PIN gate!
        assert client.post("/api/v1/rooms/7/pin", json={"pin": "4321"}).status_code == 200
        assert (
            client.post(f"/api/v1/rooms/7/branding/kits/{kit_id}/apply", json={"pin": "0000"}).status_code
            == 403
        )
        r_apply = client.post(
            f"/api/v1/rooms/7/branding/kits/{kit_id}/apply",
            json={"pin": "4321"},
        )
        assert r_apply.status_code == 200
        j_ap = r_apply.json()
        assert j_ap["brandingMode"] == "custom"
        assert j_ap["brandingLayout"] == "atlas2048"
        assert j_ap["brandingMediaType"] == "image/png"
        assert j_ap["hasStingerJingle"] is True
        assert j_ap["brandColorSurface"] == "#101624"
        assert j_ap["brandingPinTag"] == compute_room_pin_tag(7, j_ap["brandingSeq"], "4321")
        assert unpack_branding_fx(j_ap["brandingFxPacked"])["signageEffect"] == "audiolink"
        assert unpack_branding_extras(j_ap["brandingExtrasPacked"])["sceneLayerMask"] == 0b00000101
        assert client.get("/api/v1/rooms/7/branding/idle.jpg").headers["content-type"] == "image/png"
        assert client.get("/api/v1/rooms/7/branding/slot/partner1").status_code == 200

        # Delete cloned kit via public DELETE (respecting room PIN when roomId passed)
        assert (
            client.delete(f"/api/v1/branding/kits/{clone_kit['id']}?roomId=7&pin=0000").status_code
            == 403
        )
        r_del = client.delete(f"/api/v1/branding/kits/{clone_kit['id']}?roomId=7&pin=4321")
        assert r_del.status_code == 200
        assert r_del.json()["deleted"] is True
        assert client.get(f"/api/v1/branding/kits/{clone_kit['id']}").status_code == 404

        # Internal admin Brand-Kit endpoints
        assert client.get("/api/v1/internal/branding/kits").status_code == 403
        assert len(client.get("/api/v1/internal/branding/kits", headers=auth).json()["kits"]) == 1
        assert client.get(f"/api/v1/internal/branding/kits/{kit_id}/export", headers=auth).status_code == 200
        r_int_save = client.post(
            "/api/v1/internal/branding/kits",
            headers=auth,
            json={"name": "Admin Preset", "fromGlobal": False, "venueMode": "expo", "brandColorA": "#10B981"},
        )
        assert r_int_save.status_code == 200
        admin_kit_id = r_int_save.json()["kit"]["id"]
        assert client.delete(f"/api/v1/internal/branding/kits/{admin_kit_id}", headers=auth).status_code == 200

        # Feature flag disable check
        app.state.runtime.settings.enableRoomBrandKits = False
        assert client.post(f"/api/v1/rooms/7/branding/kits/{kit_id}/apply", json={"pin": "4321"}).status_code == 403
        assert client.get("/api/v1/branding/kits").json()["enabled"] is False

    # Direct store quota check (max_kits cap)
    small_store = DiskBrandKitStore(tmp_path / "quota-kits", max_kits=2)
    small_store.save_kit(name="Kit One")
    small_store.save_kit(name="Kit Two")
    with pytest.raises(BrandKitError, match="Maximum number"):
        small_store.save_kit(name="Kit Three")


# ---------------------------------------------------------------------------
# 6. Brand-Drop Endpoint (/api/v1/rooms/{room}/branding/drop) + PIN + SSE
# ---------------------------------------------------------------------------


def test_room_brand_drop_pin_gate_and_sse_broadcast(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path)
    room_validator = _validator("room_state")

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        runtime = app.state.runtime
        assert client.post("/api/v1/rooms/6/pin", json={"pin": "2468"}).status_code == 200

        # Wrong PIN -> 403
        assert client.post("/api/v1/rooms/6/branding/drop", json={"kind": "spark", "pin": "9999"}).status_code == 403

        # Subscribe an SSE listener queue to verify live event broadcast
        sse_q = runtime.subscribe_room_events(6, "127.0.0.1")
        try:
            r_drop = client.post(
                "/api/v1/rooms/6/branding/drop",
                json={"kind": "burst", "pin": "2468"},
            )
            assert r_drop.status_code == 200
            j = r_drop.json()
            assert j["ok"] is True
            assert j["brandDropSeq"] == 1
            assert j["brandDropKind"] == "burst"
            assert j["brandingSeq"] == 1
            assert j["brandingPinTag"] == compute_room_pin_tag(6, 1, "2468")
            assert unpack_branding_extras(j["brandingExtrasPacked"])["brandDropKind"] == "burst"
            room_validator.validate(j["state"])
            assert j["state"]["brandDropSeq"] == 1
            assert j["state"]["brandDropKind"] == "burst"

            events = []
            while not sse_q.empty():
                events.append(sse_q.get_nowait())
            event_types = {ev["event"] for ev in events if isinstance(ev, dict)}
            assert "state" in event_types
            assert "show" in event_types
            assert any(ev["data"]["brandDropSeq"] == 1 for ev in events if isinstance(ev, dict))
        finally:
            runtime.unsubscribe_room_events(6, "127.0.0.1", sse_q)


# ---------------------------------------------------------------------------
# 7. HD Intro Stinger: Jingle, Render, Cache Hit, Range 206 MP4 & /dyn Redirect
# ---------------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed on host")
def test_stinger_jingle_render_cache_range_206_and_dyn_redirect(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path, stinger_rate_limit=3)
    logo_b64 = base64.b64encode(_make_padded_logo_png()).decode("ascii")
    jingle_wav = _make_wav_jingle(0.6)
    jingle_b64 = "data:audio/wav;base64," + base64.b64encode(jingle_wav).decode("ascii")

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        # Prepare branded room
        assert (
            client.post(
                "/api/v1/rooms/8/branding/atlas",
                json={
                    "logoBase64": logo_b64,
                    "venueMode": "club",
                    "brandColorA": "#00E5FF",
                    "brandColorB": "#FF1FAD",
                    "eventTitle": "Stinger Showcase",
                },
            ).status_code
            == 200
        )

        # Invalid & oversized jingle rejected
        bad_b64 = base64.b64encode(b"not-an-audio-file").decode("ascii")
        assert client.post("/api/v1/rooms/8/branding/stinger/jingle", json={"audioBase64": bad_b64}).status_code == 400
        huge_b64 = base64.b64encode(b"RIFF" + b"\x00" * (1024 * 1024 + 64)).decode("ascii")
        assert client.post("/api/v1/rooms/8/branding/stinger/jingle", json={"audioBase64": huge_b64}).status_code == 413

        # Upload valid WAV jingle
        r_j = client.post("/api/v1/rooms/8/branding/stinger/jingle", json={"audioBase64": jingle_b64})
        assert r_j.status_code == 200
        assert r_j.json()["hasStingerJingle"] is True
        assert r_j.json()["state"]["hasStingerJingle"] is True

        # 1st play -> renders fresh MP4 & enqueues playNow
        r_p1 = client.post("/api/v1/rooms/8/branding/stinger/play", json={})
        assert r_p1.status_code == 200, r_p1.text
        j1 = r_p1.json()
        assert j1["ok"] is True
        assert j1["cached"] is False
        assert j1["sizeBytes"] > 1024
        stinger_hash = j1["hash"]
        assert len(stinger_hash) == 24
        assert j1["item"]["playNow"] is True
        dyn_slot = j1["item"]["dynSlot"]
        assert dyn_slot >= 0

        # 2nd play -> instant cache hit with identical hash
        r_p2 = client.post("/api/v1/rooms/8/branding/stinger/play", json={})
        assert r_p2.status_code == 200
        j2 = r_p2.json()
        assert j2["cached"] is True
        assert j2["hash"] == stinger_hash

        # Stream full MP4 (with & without ?h=), verify ftyp box, ETag/304, HEAD, and Range 206 + 416!
        mp4_full = client.get(f"/api/v1/rooms/8/branding/stinger.mp4?h={stinger_hash}")
        assert mp4_full.status_code == 200
        assert mp4_full.headers["content-type"] == "video/mp4"
        assert mp4_full.headers["accept-ranges"] == "bytes"
        assert b"ftyp" in mp4_full.content[:24]
        total_len = len(mp4_full.content)
        etag = mp4_full.headers["etag"]

        assert client.get("/api/v1/rooms/8/branding/stinger.mp4").content == mp4_full.content
        assert client.head(f"/api/v1/rooms/8/branding/stinger.mp4?h={stinger_hash}").headers["content-length"] == str(total_len)
        assert client.get(f"/api/v1/rooms/8/branding/stinger.mp4?h={stinger_hash}", headers={"If-None-Match": etag}).status_code == 304

        r_206 = client.get(
            f"/api/v1/rooms/8/branding/stinger.mp4?h={stinger_hash}",
            headers={"Range": "bytes=0-1023"},
        )
        assert r_206.status_code == 206
        assert r_206.headers["content-type"] == "video/mp4"
        assert r_206.headers["content-range"] == f"bytes 0-1023/{total_len}"
        assert r_206.headers["content-length"] == "1024"
        assert r_206.content == mp4_full.content[:1024]

        r_416 = client.get(
            f"/api/v1/rooms/8/branding/stinger.mp4?h={stinger_hash}",
            headers={"Range": f"bytes={total_len + 100}-{total_len + 200}"},
        )
        assert r_416.status_code == 416

        # /api/v1/dyn/{pc,android}/{dynSlot} cleanly 302-redirects to self-hosted stinger.mp4!
        for plat in ("pc", "android"):
            redir = client.get(f"/api/v1/dyn/{plat}/{dyn_slot}", follow_redirects=False)
            assert redir.status_code == 302
            assert f"/api/v1/rooms/8/branding/stinger.mp4?h={stinger_hash}" in redir.headers["location"]
            assert redir.headers.get("x-vrvideo-brand-stinger") == "1"

        # Clear jingle cleanly
        r_clr = client.post("/api/v1/rooms/8/branding/stinger/jingle", json={"clear": True})
        assert r_clr.status_code == 200
        assert r_clr.json()["hasStingerJingle"] is False

        # Rate limit check (stinger_rate_limit=3 -> 3rd succeeds, 4th returns 429)
        assert client.post("/api/v1/rooms/8/branding/stinger/play", json={}).status_code == 200
        r_rl = client.post("/api/v1/rooms/8/branding/stinger/play", json={})
        assert r_rl.status_code == 429
        assert r_rl.json()["error"]["code"] == "RATE_LIMITED"

        # Feature flag disable check
        app.state.runtime.settings.enableBrandStinger = False
        assert client.post("/api/v1/rooms/8/branding/stinger/play", json={}).status_code == 403
        assert client.get(f"/api/v1/rooms/8/branding/stinger.mp4?h={stinger_hash}").status_code == 404


# ---------------------------------------------------------------------------
# 8. Global & Profile config.json v2 Fields, sceneLayerLabels & OBS Overlay ?branded=0|1
# ---------------------------------------------------------------------------


def test_global_and_profile_config_v2_fields_and_overlay_branded_toggle(tmp_path: Path) -> None:
    app, data_dir = _make_app(
        tmp_path,
        settings=ServerSettings(
            enableRoomBrandKits=True,
            enableBrandStinger=True,
            defaultSceneLayerLabels=["VIP Gate", "Fog Machine", "Bar Tables"],
        ),
    )
    cfg_validator = _validator("config")

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}

        # Save Global v2 meta with brandColorSurface, brandingStudio, sceneLayerLabels
        r_gmeta = client.post(
            "/api/v1/internal/branding/meta",
            headers=auth,
            json={
                "venueMode": "club",
                "brandColorSurface": "#141A2E",
                "brandingStudio": {
                    "frameStyle": "minimal",
                    "welcomeBannerEnabled": True,
                    "atmosphere": {"signageEffect": "pulse", "goboEnabled": True},
                },
                "sceneLayerLabels": ["VIP Gate", "Stage Haze", "Tables"],
            },
        )
        assert r_gmeta.status_code == 200

        cfg_global = client.get("/api/v1/config.json").json()
        cfg_validator.validate(cfg_global)
        assert cfg_global["defaultBrandColorSurface"] == "#141A2E"
        assert cfg_global["enableRoomBrandKits"] is True
        assert cfg_global["enableBrandStinger"] is True
        assert unpack_branding_fx(cfg_global["defaultBrandingFxPacked"])["signageEffect"] == "pulse"
        assert unpack_branding_fx(cfg_global["defaultBrandingFxPacked"])["goboEnabled"] is True
        assert unpack_branding_extras(cfg_global["defaultBrandingExtrasPacked"])["welcomeBannerEnabled"] is True
        assert cfg_global["sceneLayerLabels"][:3] == ["VIP Gate", "Stage Haze", "Tables"]

        # Create World Profile with custom sceneLayerLabels and partial studio override
        r_prof = client.post(
            "/api/v1/internal/profiles",
            headers=auth,
            json={
                "slug": "vip-club",
                "name": "VIP Club",
                "sceneLayerLabels": ["Velvet Rope", "", "Booths"],
            },
        )
        assert r_prof.status_code == 200
        assert (
            client.post(
                "/api/v1/internal/profiles/vip-club/branding/meta",
                headers=auth,
                json={
                    "brandColorSurface": "#1C1024",
                    "brandingStudio": {
                        "atmosphere": {"signageEffect": "audiolink", "roomBrightnessPct": 55}
                    },
                },
            ).status_code
            == 200
        )

        cfg_prof = client.get("/api/v1/profiles/vip-club/config.json").json()
        cfg_validator.validate(cfg_prof)
        assert cfg_prof["defaultBrandColorSurface"] == "#1C1024"
        assert unpack_branding_fx(cfg_prof["defaultBrandingFxPacked"])["signageEffect"] == "audiolink"
        assert unpack_branding_fx(cfg_prof["defaultBrandingFxPacked"])["roomBrightnessPct"] == 55
        # Positional fallback: index 0 -> profile, index 1 -> global, index 2 -> profile, index 3 -> default
        assert cfg_prof["sceneLayerLabels"][0] == "Velvet Rope"
        assert cfg_prof["sceneLayerLabels"][1] == "Stage Haze"
        assert cfg_prof["sceneLayerLabels"][2] == "Booths"
        assert cfg_prof["sceneLayerLabels"][3] == DEFAULT_SCENE_LAYER_LABELS[3]
        assert cfg_prof["enableRoomBrandKits"] is True
        assert cfg_prof["enableBrandStinger"] is True

        # Room state includes sceneLayerLabels from settings
        st = client.get("/api/v1/rooms/0/state.json?peek=true").json()
        assert st["sceneLayerLabels"][:3] == ["VIP Gate", "Stage Haze", "Tables"]

        # OBS Overlay ?branded=1 (default) vs ?branded=0
        ov_default = client.get("/overlay/1")
        assert ov_default.status_code == 200
        assert '"branded":true' in ov_default.text
        ov_off = client.get("/overlay/1?branded=0")
        assert ov_off.status_code == 200
        assert '"branded":false' in ov_off.text

        # Regression: legacy /meta without brandingStudio keeps brandingExtrasPacked=0 & omits v2 top-level keys
        r_lbl = client.post("/api/v1/rooms/12/meta", json={"label": "Legacy Room"})
        assert r_lbl.status_code == 200
        j_lbl = r_lbl.json()
        assert "brandingExtrasPacked" not in j_lbl
        assert j_lbl["state"]["brandingExtrasPacked"] == BRANDING_EXTRAS_DEFAULT
        r_theme = client.post("/api/v1/rooms/12/meta", json={"venueMode": "bar"})
        assert r_theme.status_code == 200
        assert r_theme.json()["state"]["brandingExtrasPacked"] == BRANDING_EXTRAS_DEFAULT
        snap = app.state.runtime.room_manager.export_snapshot()
        app.state.runtime.room_manager.import_snapshot(snap)
        assert (
            app.state.runtime.room_manager.get_state(12, mark_polled=False)["brandingExtrasPacked"]
            == BRANDING_EXTRAS_DEFAULT
        )


# ---------------------------------------------------------------------------
# 9. NS8 Cockpit manage-branding/10run v2 Actions E2E (extract-colors & kits)
# ---------------------------------------------------------------------------


def test_ns8_manage_branding_v2_actions_e2e(tmp_path: Path) -> None:
    import http.server
    import os
    import socketserver
    import subprocess
    import sys
    import threading

    imageroot = REPO_ROOT / "ns8-vrvideo" / "imageroot"
    tmp_home = tmp_path / "home"
    data_dir = tmp_home / ".config" / "state" / "data"
    ytdlp_dir = tmp_home / ".config" / "state" / "ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_StubResolver(updater),
        updater=updater,
        stinger_manager=BrandStingerManager(cache_dir=tmp_path / "stingers"),
        enable_background_tasks=False,
    )

    logo_b64 = base64.b64encode(_make_padded_logo_png()).decode("ascii")

    def _run_action(rel_path: str, stdin_data: dict, tcp_port: int) -> dict:
        env = os.environ.copy()
        env["HOME"] = str(tmp_home)
        env["USERPROFILE"] = str(tmp_home)
        env["TCP_PORT"] = str(tcp_port)
        env["PYTHONPATH"] = str(imageroot / "pypkg")
        proc = subprocess.run(
            [sys.executable, str(imageroot / "actions" / rel_path)],
            input=json.dumps(stdin_data),
            text=True,
            capture_output=True,
            env=env,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        return json.loads(proc.stdout)

    with TestClient(app) as client:
        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return

            def _forward(self, method: str) -> None:
                length = int(self.headers.get("Content-Length") or "0")
                body = self.rfile.read(length) if length > 0 else b""
                headers = {
                    k: v
                    for k, v in self.headers.items()
                    if k.lower() not in ("host", "content-length", "connection")
                }
                resp = client.request(method, self.path, content=body, headers=headers)
                self.send_response(resp.status_code)
                for hk, hv in resp.headers.items():
                    if hk.lower() in ("transfer-encoding", "content-length", "connection"):
                        continue
                    self.send_header(hk, hv)
                self.send_header("Content-Length", str(len(resp.content)))
                self.end_headers()
                self.wfile.write(resp.content)

            def do_GET(self) -> None:
                self._forward("GET")

            def do_POST(self) -> None:
                self._forward("POST")

            def do_DELETE(self) -> None:
                self._forward("DELETE")

        class _Server(http.server.ThreadingHTTPServer):
            allow_reuse_address = True

        srv = _Server(("127.0.0.1", 0), _Handler)
        port = int(srv.server_address[1])
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            # 1. save-studio with v2 fields (transparent cutout + surface color + sceneLayerLabels)
            res_save = _run_action(
                "manage-branding/10run",
                {
                    "action": "save-studio",
                    "logoBase64": logo_b64,
                    "venueMode": "club",
                    "brandColorA": "#00E5FF",
                    "brandColorB": "#FF1FAD",
                    "brandColorSurface": "#0F172A",
                    "eventTitle": "NS8 Cockpit Party",
                    "brandingStudio": {"logoBgMode": "transparent", "frameStyle": "minimal"},
                    "sceneLayerLabels": ["VIP Gate", "Fog FX"],
                },
                port,
            )
            assert res_save["ok"] is True
            assert res_save["brandingMediaType"] == "image/png"
            assert res_save["brandColorSurface"] == "#0F172A"
            assert res_save["sceneLayerLabels"][:2] == ["VIP Gate", "Fog FX"]

            # 2. extract-colors via useServerLogo=True
            res_ext = _run_action(
                "manage-branding/10run",
                {"action": "extract-colors", "useServerLogo": True},
                port,
            )
            assert res_ext["ok"] is True
            assert res_ext["colorA"].startswith("#")
            assert res_ext["surfaceColor"].startswith("#")

            # 3. save-kit fromGlobal -> list-kits -> export-kit -> import-kit -> delete-kit
            res_sk = _run_action(
                "manage-branding/10run",
                {"action": "save-kit", "name": "Cockpit Kit", "description": "Saved from UI"},
                port,
            )
            assert res_sk["ok"] is True
            kid = res_sk["kit"]["id"]
            assert res_sk["kit"]["hasLogo"] is True

            res_lk = _run_action("manage-branding/10run", {"action": "list-kits"}, port)
            assert res_lk["ok"] is True
            assert any(k["id"] == kid for k in res_lk["kits"])

            res_ek = _run_action("manage-branding/10run", {"action": "export-kit", "kitId": kid}, port)
            assert res_ek["ok"] is True
            assert res_ek["bundle"]["schema"] == BRAND_KIT_SCHEMA

            res_ik = _run_action(
                "manage-branding/10run",
                {"action": "import-kit", "bundle": res_ek["bundle"], "name": "Cockpit Kit Copy"},
                port,
            )
            assert res_ik["ok"] is True
            copy_id = res_ik["kit"]["id"]
            assert copy_id != kid

            res_dk = _run_action("manage-branding/10run", {"action": "delete-kit", "kitId": copy_id}, port)
            assert res_dk["ok"] is True
            assert res_dk["deleted"] is True
        finally:
            srv.shutdown()
            srv.server_close()
            t.join(timeout=2)

