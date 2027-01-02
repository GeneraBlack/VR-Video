from __future__ import annotations

import colorsys
import io
import math
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .community import sanitize_text
from .thumbnails import detect_image_magic

ATLAS_WIDTH = 2048
ATLAS_HEIGHT = 2048
ATLAS_JPEG_QUALITY = 88
MAX_SLOT_INPUT_BYTES = 2 * 1024 * 1024  # 2 MB ceiling per slot payload
ATLAS_FFMPEG_TIMEOUT_SECONDS = 20.0

LOGO_BOX: tuple[int, int, int, int] = (0, 0, 1024, 1024)
POSTER_BOX: tuple[int, int, int, int] = (1024, 0, 2048, 1024)
BANNER_BOX: tuple[int, int, int, int] = (0, 1024, 2048, 2048)

PRIMARY_BRANDING_SLOTS: tuple[str, ...] = ("logo", "poster", "banner")
PARTNER_BRANDING_SLOTS: tuple[str, ...] = ("partner1", "partner2", "partner3")
CAROUSEL_BRANDING_SLOTS: tuple[str, ...] = ("slide1", "slide2", "slide3", "slide4")
ALL_BRANDING_SLOTS: tuple[str, ...] = (
    PRIMARY_BRANDING_SLOTS + PARTNER_BRANDING_SLOTS + CAROUSEL_BRANDING_SLOTS
)
VALID_BRANDING_SLOTS: tuple[str, ...] = ALL_BRANDING_SLOTS

SLOT_MAX_DIMENSIONS: dict[str, tuple[int, int]] = {
    "logo": (1024, 1024),
    "poster": (1024, 1024),
    "banner": (2048, 1024),
    "partner1": (512, 512),
    "partner2": (512, 512),
    "partner3": (512, 512),
    "slide1": (512, 512),
    "slide2": (512, 512),
    "slide3": (512, 512),
    "slide4": (512, 512),
}

VENUE_DEFAULT_PALETTES: dict[str, tuple[str, str]] = {
    "default": ("#00E5FF", "#FF1FAD"),
    "club": ("#00E5FF", "#FF1FAD"),
    "bar": ("#F59E0B", "#FB7185"),
    "cinema": ("#E11D48", "#F59E0B"),
    "karaoke": ("#EC4899", "#38BDF8"),
    "panel": ("#38BDF8", "#818CF8"),
    "expo": ("#10B981", "#06B6D4"),
}

VENUE_DEFAULT_SURFACES: dict[str, str] = {
    "default": "#101624",
    "club": "#0D1120",
    "bar": "#1A1310",
    "cinema": "#160D12",
    "karaoke": "#180E1E",
    "panel": "#0E1624",
    "expo": "#0D1A18",
}

SIGNAGE_EFFECTS: tuple[str, ...] = ("static", "pulse", "scanline", "sweep", "audiolink")
FRAME_STYLES: tuple[str, ...] = ("neon", "minimal", "none")
FONT_STYLES: tuple[str, ...] = ("modern", "cyber", "lounge", "bold")
LOGO_BG_MODES: tuple[str, ...] = ("studio", "transparent", "solid_dark", "color_glow")
SLOT_FIT_MODES: tuple[str, ...] = ("contain", "cover", "blur_backdrop")
POSTER_MODES: tuple[str, ...] = ("image", "lineup", "info_qr", "hybrid_qr", "carousel")
BANNER_MODES: tuple[str, ...] = ("image", "auto_stage", "partners")
BRAND_DROP_KINDS: tuple[str, ...] = ("confetti", "spark", "burst")
CAROUSEL_INTERVALS: tuple[int, ...] = (10, 15, 20, 30)
PHOTO_WALL_TILE_COUNTS: tuple[int, ...] = (3, 2, 4, 5)
CAROUSEL_SOURCE_KINDS: tuple[str, ...] = (
    "auto",
    "poster",
    "lineup",
    "info_qr",
    "hybrid_qr",
    "partners",
    "slide1",
    "slide2",
    "slide3",
    "slide4",
)

# Shared bit-packing defaults (MUST match C# VRVideoRules bit-for-bit!)
BRANDING_FX_DEFAULT: int = (127 << 6) | (127 << 13) | (127 << 20)  # 134217664
BRANDING_EXTRAS_DEFAULT: int = 0

_SIGNAGE_EFFECT_TO_IDX: dict[str, int] = {name: i for i, name in enumerate(SIGNAGE_EFFECTS)}
_FRAME_STYLE_TO_IDX: dict[str, int] = {name: i for i, name in enumerate(FRAME_STYLES)}
_BRAND_DROP_TO_IDX: dict[str, int] = {name: i for i, name in enumerate(BRAND_DROP_KINDS)}
_PHOTO_WALL_TO_IDX: dict[int, int] = {3: 0, 2: 1, 4: 2, 5: 3}
_SLOT_FIT_TO_IDX: dict[str, int] = {name: i for i, name in enumerate(SLOT_FIT_MODES)}

_HEX6_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_SAFE_QR_URL_RE = re.compile(r"^https?://[^\s<>\"']+$", re.IGNORECASE)

_FONT_CANDIDATES: dict[tuple[str, bool], tuple[str, ...]] = {
    ("modern", True): (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        "C:\\Windows\\Fonts\\segoeuib.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf",
    ),
    ("modern", False): (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        "C:\\Windows\\Fonts\\segoeui.ttf",
        "C:\\Windows\\Fonts\\arial.ttf",
    ),
    ("cyber", True): (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationMono-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeMonoBold.ttf",
        "C:\\Windows\\Fonts\\consolab.ttf",
        "C:\\Windows\\Fonts\\courbd.ttf",
    ),
    ("cyber", False): (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationMono-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeMono.ttf",
        "C:\\Windows\\Fonts\\consola.ttf",
        "C:\\Windows\\Fonts\\cour.ttf",
    ),
    ("lounge", True): (
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerifBold.ttf",
        "C:\\Windows\\Fonts\\georgiab.ttf",
        "C:\\Windows\\Fonts\\timesbd.ttf",
    ),
    ("lounge", False): (
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSerif-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",
        "C:\\Windows\\Fonts\\georgia.ttf",
        "C:\\Windows\\Fonts\\times.ttf",
    ),
    ("bold", True): (
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:\\Windows\\Fonts\\impact.ttf",
        "C:\\Windows\\Fonts\\ariblk.ttf",
        "C:\\Windows\\Fonts\\segoeuib.ttf",
    ),
    ("bold", False): (
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        "C:\\Windows\\Fonts\\segoeuib.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf",
    ),
}
_FONT_PATH_CACHE: dict[tuple[str, bool], str | None] = {}


class BrandingAtlasError(RuntimeError):
    """Raised when room branding slot validation or atlas composition fails."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def detect_atlas_media_type(data: bytes) -> str:
    """Detect whether an atlas payload is PNG or JPEG from magic bytes."""
    if data and data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return "image/jpeg"


def _clamp_pct_or_inherit(value: int | float | None) -> int:
    if value is None:
        return 127
    if isinstance(value, bool):
        return 100 if value else 0
    try:
        iv = int(round(float(value)))
    except (TypeError, ValueError):
        return 127
    if iv < 0 or iv >= 127:
        return 127
    return max(0, min(100, iv))


def _encode_signage_effect(value: str | int | None) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value if 0 <= value < len(SIGNAGE_EFFECTS) else 0
    key = str(value or "static").strip().lower()
    return _SIGNAGE_EFFECT_TO_IDX.get(key, 0)


def _encode_frame_style(value: str | int | None) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value if 0 <= value < len(FRAME_STYLES) else 0
    key = str(value or "neon").strip().lower()
    return _FRAME_STYLE_TO_IDX.get(key, 0)


def _encode_carousel_slides(slides: int | None) -> int:
    if slides is None or isinstance(slides, bool):
        return 0
    try:
        n = int(slides)
    except (TypeError, ValueError):
        return 0
    if n <= 1:
        return 0
    if n == 2:
        return 1
    if n == 3:
        return 2
    return 3


def _encode_carousel_interval(interval_sec: int | float | None) -> int:
    if interval_sec is None or isinstance(interval_sec, bool):
        return 1  # 15s default
    try:
        sec = int(round(float(interval_sec)))
    except (TypeError, ValueError):
        return 1
    if sec <= 12:
        return 0  # 10s
    if sec <= 17:
        return 1  # 15s
    if sec <= 25:
        return 2  # 20s
    return 3  # 30s


def _encode_brand_drop_kind(kind: str | int | None) -> int:
    if isinstance(kind, int) and not isinstance(kind, bool):
        return kind if 0 <= kind < len(BRAND_DROP_KINDS) else 0
    key = str(kind or "confetti").strip().lower()
    return _BRAND_DROP_TO_IDX.get(key, 0)


def _encode_photo_wall_tiles(tile_count: int | None) -> int:
    if tile_count is None or isinstance(tile_count, bool):
        return 0  # 3x default
    try:
        n = int(tile_count)
    except (TypeError, ValueError):
        return 0
    if n in _PHOTO_WALL_TO_IDX:
        return _PHOTO_WALL_TO_IDX[n]
    if n <= 2:
        return 1  # 2x
    if n >= 5:
        return 3  # 5x
    return 0  # 3x


def pack_branding_fx(
    signage_effect: str | int = "static",
    frame_style: str | int = "neon",
    logo_transparent: bool = False,
    room_brightness_pct: int | None = 127,
    neon_intensity_pct: int | None = 127,
    fog_density_pct: int | None = 127,
    gobo_enabled: bool = False,
    gobo_rotate: bool = False,
    carousel_slides: int = 0,
) -> int:
    """Pack v2 Branding FX & atmosphere parameters into a strictly 31-bit non-negative int.

    Bit layout (MUST match C# VRVideoRules.PackBrandingFx bit-for-bit):
      - bits 0..2:   signage_effect (0=static, 1=pulse, 2=scanline, 3=sweep, 4=audiolink)
      - bits 3..4:   frame_style (0=neon, 1=minimal, 2=none)
      - bit 5:       logo_transparent (0/1)
      - bits 6..12:  room_brightness_pct (0..100 or 127=inherit)
      - bits 13..19: neon_intensity_pct (0..100 or 127=inherit)
      - bits 20..26: fog_density_pct (0..100 or 127=inherit)
      - bit 27:      gobo_enabled (0/1)
      - bit 28:      gobo_rotate (0/1)
      - bits 29..30: carousel_slides (0=off/1, 1=2, 2=3, 3=4)
    """
    eff = _encode_signage_effect(signage_effect) & 0x07
    frm = _encode_frame_style(frame_style) & 0x03
    tr = 1 if logo_transparent else 0
    bright = _clamp_pct_or_inherit(room_brightness_pct) & 0x7F
    neon = _clamp_pct_or_inherit(neon_intensity_pct) & 0x7F
    fog = _clamp_pct_or_inherit(fog_density_pct) & 0x7F
    gobo = 1 if gobo_enabled else 0
    grot = 1 if gobo_rotate else 0
    cslides = _encode_carousel_slides(carousel_slides) & 0x03

    packed = (
        eff
        | (frm << 3)
        | (tr << 5)
        | (bright << 6)
        | (neon << 13)
        | (fog << 20)
        | (gobo << 27)
        | (grot << 28)
        | (cslides << 29)
    )
    return packed & 0x7FFFFFFF


def unpack_branding_fx(packed: int) -> dict[str, Any]:
    """Decode a 31-bit branding FX packed int into structured fields."""
    val = max(0, int(packed)) & 0x7FFFFFFF
    eff_idx = val & 0x07
    frm_idx = (val >> 3) & 0x03
    cslides_code = (val >> 29) & 0x03
    return {
        "signageEffect": SIGNAGE_EFFECTS[eff_idx] if eff_idx < len(SIGNAGE_EFFECTS) else "static",
        "frameStyle": FRAME_STYLES[frm_idx] if frm_idx < len(FRAME_STYLES) else "neon",
        "logoTransparent": bool((val >> 5) & 0x01),
        "roomBrightnessPct": (val >> 6) & 0x7F,
        "neonIntensityPct": (val >> 13) & 0x7F,
        "fogDensityPct": (val >> 20) & 0x7F,
        "goboEnabled": bool((val >> 27) & 0x01),
        "goboRotate": bool((val >> 28) & 0x01),
        "carouselSlides": 0 if cslides_code == 0 else (cslides_code + 1),
    }


def _encode_slot_fit(value: str | int | None) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value if 0 <= value < len(SLOT_FIT_MODES) else 0
    return _SLOT_FIT_TO_IDX.get(str(value or "contain").strip().lower(), 0)


def pack_branding_extras(
    scene_layer_mask: int = 0,
    scene_layer_override_mask: int = 0,
    carousel_interval_sec: int = 15,
    welcome_banner_enabled: bool = False,
    brand_drop_kind: str | int = "confetti",
    photo_wall_tile_count: int = 3,
    logo_fit: str | int = "contain",
    poster_fit: str | int = "contain",
    banner_fit: str | int = "contain",
) -> int:
    """Pack v2 Branding Extras into a strictly 30-bit non-negative int.

    Bit layout (MUST match C# VRVideoRules.PackBrandingExtras bit-for-bit):
      - bits 0..7:   scene_layer_mask & 0xFF
      - bits 8..15:  scene_layer_override_mask & 0xFF
      - bits 16..17: carousel_interval_idx (0=10s, 1=15s, 2=20s, 3=30s)
      - bit 18:      welcome_banner_enabled (0/1)
      - bits 19..20: brand_drop_kind (0=confetti, 1=spark, 2=burst)
      - bits 21..23: photo_wall_tile_idx (0=3x, 1=2x, 2=4x, 3=5x)
      - bits 24..25: logo_fit (0=contain, 1=cover, 2=blur_backdrop)
      - bits 26..27: poster_fit (0=contain, 1=cover, 2=blur_backdrop)
      - bits 28..29: banner_fit (0=contain, 1=cover, 2=blur_backdrop)
    """
    mask = int(scene_layer_mask or 0) & 0xFF
    override = int(scene_layer_override_mask or 0) & 0xFF
    interval_idx = _encode_carousel_interval(carousel_interval_sec) & 0x03
    welcome = 1 if welcome_banner_enabled else 0
    drop_idx = _encode_brand_drop_kind(brand_drop_kind) & 0x03
    tile_idx = _encode_photo_wall_tiles(photo_wall_tile_count) & 0x07
    l_fit = _encode_slot_fit(logo_fit) & 0x03
    p_fit = _encode_slot_fit(poster_fit) & 0x03
    b_fit = _encode_slot_fit(banner_fit) & 0x03

    packed = (
        mask
        | (override << 8)
        | (interval_idx << 16)
        | (welcome << 18)
        | (drop_idx << 19)
        | (tile_idx << 21)
        | (l_fit << 24)
        | (p_fit << 26)
        | (b_fit << 28)
    )
    return packed & 0x3FFFFFFF


def unpack_branding_extras(packed: int) -> dict[str, Any]:
    """Decode a 30-bit branding extras packed int into structured fields."""
    val = max(0, int(packed)) & 0x3FFFFFFF
    interval_idx = (val >> 16) & 0x03
    drop_idx = (val >> 19) & 0x03
    tile_idx = (val >> 21) & 0x07
    logo_fit_idx = (val >> 24) & 0x03
    poster_fit_idx = (val >> 26) & 0x03
    banner_fit_idx = (val >> 28) & 0x03
    return {
        "sceneLayerMask": val & 0xFF,
        "sceneLayerOverrideMask": (val >> 8) & 0xFF,
        "carouselIntervalSec": CAROUSEL_INTERVALS[interval_idx],
        "welcomeBannerEnabled": bool((val >> 18) & 0x01),
        "brandDropKind": BRAND_DROP_KINDS[drop_idx] if drop_idx < len(BRAND_DROP_KINDS) else "confetti",
        "photoWallTileCount": (
            PHOTO_WALL_TILE_COUNTS[tile_idx] if tile_idx < len(PHOTO_WALL_TILE_COUNTS) else 3
        ),
        "logoFit": SLOT_FIT_MODES[logo_fit_idx] if logo_fit_idx < len(SLOT_FIT_MODES) else "contain",
        "posterFit": SLOT_FIT_MODES[poster_fit_idx] if poster_fit_idx < len(SLOT_FIT_MODES) else "contain",
        "bannerFit": SLOT_FIT_MODES[banner_fit_idx] if banner_fit_idx < len(SLOT_FIT_MODES) else "contain",
    }


def _slot_default_padding(slot: str) -> int:
    if slot == "logo":
        return 36
    if slot in PARTNER_BRANDING_SLOTS:
        return 20
    if slot == "poster":
        return 32
    if slot == "banner":
        return 24
    return 16


def _slot_default_auto_trim(slot: str) -> bool:
    return slot == "logo" or slot in PARTNER_BRANDING_SLOTS


@dataclass(frozen=True)
class SlotTransform:
    """Smart scaling & alignment transform for an atlas image slot."""

    fit: str = "contain"
    zoom: float = 1.0
    offset_x: float = 0.0
    offset_y: float = 0.0
    padding: int = 36
    auto_trim: bool = True

    @classmethod
    def default_for_slot(cls, slot: str) -> SlotTransform:
        return cls(
            fit="contain",
            zoom=1.0,
            offset_x=0.0,
            offset_y=0.0,
            padding=_slot_default_padding(slot),
            auto_trim=_slot_default_auto_trim(slot),
        )

    @classmethod
    def from_any(cls, raw: SlotTransform | dict[str, Any] | None, *, slot: str = "logo") -> SlotTransform:
        defaults = cls.default_for_slot(slot)
        if raw is None:
            return defaults
        if isinstance(raw, SlotTransform):
            fit = raw.fit if raw.fit in SLOT_FIT_MODES else defaults.fit
            return cls(
                fit=fit,
                zoom=max(0.6, min(1.5, float(raw.zoom))),
                offset_x=max(-0.5, min(0.5, float(raw.offset_x))),
                offset_y=max(-0.5, min(0.5, float(raw.offset_y))),
                padding=max(0, min(120, int(raw.padding))),
                auto_trim=bool(raw.auto_trim),
            )
        if not isinstance(raw, dict):
            return defaults

        fit_raw = str(raw.get("fit", defaults.fit) or defaults.fit).strip().lower()
        fit = fit_raw if fit_raw in SLOT_FIT_MODES else defaults.fit

        def _f(key: str, alt: str, fallback: float, lo: float, hi: float) -> float:
            val = raw.get(key, raw.get(alt, fallback))
            try:
                num = float(val)
                if not math.isfinite(num):
                    return fallback
                return max(lo, min(hi, num))
            except (TypeError, ValueError):
                return fallback

        zoom = _f("zoom", "zoom", defaults.zoom, 0.6, 1.5)
        offset_x = _f("offsetX", "offset_x", defaults.offset_x, -0.5, 0.5)
        offset_y = _f("offsetY", "offset_y", defaults.offset_y, -0.5, 0.5)

        pad_raw = raw.get("padding", defaults.padding)
        try:
            padding = max(0, min(120, int(round(float(pad_raw)))))
        except (TypeError, ValueError):
            padding = defaults.padding

        if "autoTrim" in raw:
            auto_trim = bool(raw["autoTrim"])
        elif "auto_trim" in raw:
            auto_trim = bool(raw["auto_trim"])
        else:
            auto_trim = defaults.auto_trim

        return cls(
            fit=fit,
            zoom=round(zoom, 3),
            offset_x=round(offset_x, 3),
            offset_y=round(offset_y, 3),
            padding=padding,
            auto_trim=auto_trim,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "fit": self.fit,
            "zoom": self.zoom,
            "offsetX": self.offset_x,
            "offsetY": self.offset_y,
            "padding": self.padding,
            "autoTrim": self.auto_trim,
        }


def default_branding_studio_config() -> dict[str, Any]:
    """Return canonical default v2 Branding Studio configuration dictionary."""
    return {
        "fontStyle": "modern",
        "frameStyle": "neon",
        "logoBgMode": "studio",
        "posterMode": "image",
        "bannerMode": "image",
        "slotTransforms": {
            slot: SlotTransform.default_for_slot(slot).to_dict()
            for slot in PRIMARY_BRANDING_SLOTS
        },
        "boardConfig": {
            "lineupHeading": "",
            "lineup": [],
            "rulesHeading": "",
            "rulesLines": [],
            "qrUrl": "",
            "qrLabel": "",
            "partnersHeading": "",
            "carouselSources": ["auto", "auto", "auto", "auto"],
        },
        "atmosphere": {
            "signageEffect": "static",
            "roomBrightnessPct": 127,
            "neonIntensityPct": 127,
            "fogDensityPct": 127,
            "goboEnabled": False,
            "goboRotate": False,
        },
        "sceneLayerMask": 0,
        "sceneLayerOverrideMask": 0,
        "carouselSlides": 0,
        "carouselIntervalSec": 15,
        "welcomeBannerEnabled": False,
        "brandDropKind": "confetti",
        "photoWallTileCount": 3,
    }


def _sanitize_qr_url(raw: Any) -> str:
    clean = sanitize_text(str(raw or ""), 512).strip()
    if not clean:
        return ""
    if _SAFE_QR_URL_RE.match(clean):
        return clean
    return ""


def normalize_branding_studio_config(
    raw: dict[str, Any] | None,
    *,
    base: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate, sanitize, and merge a v2 Branding Studio configuration dict safely."""
    merged = default_branding_studio_config()
    if isinstance(base, dict):
        merged = _apply_studio_patch(merged, base)
    if isinstance(raw, dict):
        merged = _apply_studio_patch(merged, raw)
    return merged


def _apply_studio_patch(current: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    out = {
        **current,
        "slotTransforms": dict(current.get("slotTransforms") or {}),
        "boardConfig": dict(current.get("boardConfig") or {}),
        "atmosphere": dict(current.get("atmosphere") or {}),
    }

    if "fontStyle" in patch and patch["fontStyle"] is not None:
        val = str(patch["fontStyle"]).strip().lower()
        if val in FONT_STYLES:
            out["fontStyle"] = val

    if "frameStyle" in patch and patch["frameStyle"] is not None:
        val = str(patch["frameStyle"]).strip().lower()
        if val in FRAME_STYLES:
            out["frameStyle"] = val

    if "logoBgMode" in patch and patch["logoBgMode"] is not None:
        val = str(patch["logoBgMode"]).strip().lower()
        if val in LOGO_BG_MODES:
            out["logoBgMode"] = val
    elif "logoTransparent" in patch and patch["logoTransparent"] is not None:
        out["logoBgMode"] = "transparent" if bool(patch["logoTransparent"]) else "studio"

    if "posterMode" in patch and patch["posterMode"] is not None:
        val = str(patch["posterMode"]).strip().lower()
        if val in POSTER_MODES:
            out["posterMode"] = val

    if "bannerMode" in patch and patch["bannerMode"] is not None:
        val = str(patch["bannerMode"]).strip().lower()
        if val in BANNER_MODES:
            out["bannerMode"] = val

    raw_transforms = patch.get("slotTransforms")
    if isinstance(raw_transforms, dict):
        for slot_key, tf_raw in raw_transforms.items():
            clean_slot = str(slot_key or "").strip().lower()
            if clean_slot not in ALL_BRANDING_SLOTS:
                continue
            existing_tf = out["slotTransforms"].get(clean_slot)
            combined_tf = {**(existing_tf if isinstance(existing_tf, dict) else {}), **(tf_raw if isinstance(tf_raw, dict) else {})}
            out["slotTransforms"][clean_slot] = SlotTransform.from_any(
                combined_tf if isinstance(tf_raw, dict) else tf_raw,
                slot=clean_slot,
            ).to_dict()

    raw_board = patch.get("boardConfig")
    if isinstance(raw_board, dict):
        bc = out["boardConfig"]
        if "lineupHeading" in raw_board:
            bc["lineupHeading"] = sanitize_text(str(raw_board.get("lineupHeading") or ""), 48)
        raw_lineup = raw_board.get("lineup")
        if not isinstance(raw_lineup, list) and isinstance(raw_board.get("lineupEntries"), list):
            raw_lineup = raw_board.get("lineupEntries")
        if isinstance(raw_lineup, list):
            cleaned_lineup: list[dict[str, Any]] = []
            for item in raw_lineup[:8]:
                if not isinstance(item, dict):
                    continue
                t_val = sanitize_text(str(item.get("time") or ""), 24)
                act_val = sanitize_text(str(item.get("act") or ""), 64)
                if not t_val and not act_val:
                    continue
                cleaned_lineup.append(
                    {
                        "time": t_val,
                        "act": act_val,
                        "active": bool(item.get("active", False)),
                    }
                )
            bc["lineup"] = cleaned_lineup
        if "rulesHeading" in raw_board:
            bc["rulesHeading"] = sanitize_text(str(raw_board.get("rulesHeading") or ""), 48)
        if "rulesLines" in raw_board and isinstance(raw_board["rulesLines"], list):
            bc["rulesLines"] = [
                line
                for line in (sanitize_text(str(x or ""), 84) for x in raw_board["rulesLines"][:6])
                if line
            ]
        if "qrUrl" in raw_board:
            bc["qrUrl"] = _sanitize_qr_url(raw_board.get("qrUrl"))
        if "qrLabel" in raw_board:
            bc["qrLabel"] = sanitize_text(str(raw_board.get("qrLabel") or ""), 48)
        if "partnersHeading" in raw_board:
            bc["partnersHeading"] = sanitize_text(str(raw_board.get("partnersHeading") or ""), 48)
        raw_sources = raw_board.get("carouselSources", raw_board.get("carouselSlides"))
        if isinstance(raw_sources, list):
            sources: list[str] = []
            for entry in raw_sources[:4]:
                clean_src = str(entry or "auto").strip().lower()
                sources.append(clean_src if clean_src in CAROUSEL_SOURCE_KINDS else "auto")
            while len(sources) < 4:
                sources.append("auto")
            bc["carouselSources"] = sources

    raw_atmo = patch.get("atmosphere")
    if isinstance(raw_atmo, dict):
        atmo = out["atmosphere"]
        if "signageEffect" in raw_atmo and raw_atmo["signageEffect"] is not None:
            eff = str(raw_atmo["signageEffect"]).strip().lower()
            if eff in SIGNAGE_EFFECTS:
                atmo["signageEffect"] = eff
        if "roomBrightnessPct" in raw_atmo:
            atmo["roomBrightnessPct"] = _clamp_pct_or_inherit(raw_atmo.get("roomBrightnessPct"))
        if "neonIntensityPct" in raw_atmo:
            atmo["neonIntensityPct"] = _clamp_pct_or_inherit(raw_atmo.get("neonIntensityPct"))
        if "fogDensityPct" in raw_atmo:
            atmo["fogDensityPct"] = _clamp_pct_or_inherit(raw_atmo.get("fogDensityPct"))
        if "goboEnabled" in raw_atmo and raw_atmo["goboEnabled"] is not None:
            atmo["goboEnabled"] = bool(raw_atmo["goboEnabled"])
        if "goboRotate" in raw_atmo and raw_atmo["goboRotate"] is not None:
            atmo["goboRotate"] = bool(raw_atmo["goboRotate"])

    if "sceneLayerMask" in patch and patch["sceneLayerMask"] is not None:
        try:
            out["sceneLayerMask"] = int(patch["sceneLayerMask"]) & 0xFF
        except (TypeError, ValueError):
            pass

    if "sceneLayerOverrideMask" in patch and patch["sceneLayerOverrideMask"] is not None:
        try:
            out["sceneLayerOverrideMask"] = int(patch["sceneLayerOverrideMask"]) & 0xFF
        except (TypeError, ValueError):
            pass

    if "carouselSlides" in patch and patch["carouselSlides"] is not None:
        raw_cs = patch["carouselSlides"]
        if isinstance(raw_cs, list):
            sources: list[str] = []
            for entry in raw_cs[:4]:
                clean_src = str(entry or "auto").strip().lower()
                sources.append(clean_src if clean_src in CAROUSEL_SOURCE_KINDS else "auto")
            non_empty = len(sources)
            while len(sources) < 4:
                sources.append("auto")
            out["boardConfig"]["carouselSources"] = sources
            out["carouselSlides"] = 0 if non_empty <= 1 else max(2, min(4, non_empty))
        else:
            try:
                cs = int(raw_cs)
                out["carouselSlides"] = 0 if cs <= 1 else max(2, min(4, cs))
            except (TypeError, ValueError):
                pass

    if "carouselIntervalSec" in patch and patch["carouselIntervalSec"] is not None:
        idx = _encode_carousel_interval(patch["carouselIntervalSec"])
        out["carouselIntervalSec"] = CAROUSEL_INTERVALS[idx]

    if "welcomeBannerEnabled" in patch and patch["welcomeBannerEnabled"] is not None:
        out["welcomeBannerEnabled"] = bool(patch["welcomeBannerEnabled"])

    if "brandDropKind" in patch and patch["brandDropKind"] is not None:
        dk = str(patch["brandDropKind"]).strip().lower()
        if dk in BRAND_DROP_KINDS:
            out["brandDropKind"] = dk

    if "photoWallTileCount" in patch and patch["photoWallTileCount"] is not None:
        tidx = _encode_photo_wall_tiles(patch["photoWallTileCount"])
        out["photoWallTileCount"] = PHOTO_WALL_TILE_COUNTS[tidx]

    return out


def pack_branding_studio(studio: dict[str, Any] | None) -> tuple[int, int]:
    """Pack a normalized v2 brandingStudio dict into `(brandingFxPacked, brandingExtrasPacked)`."""
    if not studio:
        return (BRANDING_FX_DEFAULT, BRANDING_EXTRAS_DEFAULT)
    norm = normalize_branding_studio_config(studio)
    atmo = norm["atmosphere"]
    poster_mode = norm["posterMode"]
    raw_slides = int(norm.get("carouselSlides", 0) or 0)
    effective_slides = (
        (raw_slides if raw_slides >= 2 else 4)
        if poster_mode == "carousel"
        else 0
    )

    fx_packed = pack_branding_fx(
        signage_effect=atmo["signageEffect"],
        frame_style=norm["frameStyle"],
        logo_transparent=(norm["logoBgMode"] == "transparent"),
        room_brightness_pct=atmo["roomBrightnessPct"],
        neon_intensity_pct=atmo["neonIntensityPct"],
        fog_density_pct=atmo["fogDensityPct"],
        gobo_enabled=atmo["goboEnabled"],
        gobo_rotate=atmo["goboRotate"],
        carousel_slides=effective_slides,
    )
    tfs = norm.get("slotTransforms") or {}
    logo_fit = (tfs.get("logo") or {}).get("fit", "contain")
    poster_fit = (tfs.get("poster") or {}).get("fit", "contain")
    banner_fit = (tfs.get("banner") or {}).get("fit", "contain")
    extras_packed = pack_branding_extras(
        scene_layer_mask=norm["sceneLayerMask"],
        scene_layer_override_mask=norm["sceneLayerOverrideMask"],
        carousel_interval_sec=norm["carouselIntervalSec"],
        welcome_banner_enabled=norm["welcomeBannerEnabled"],
        brand_drop_kind=norm["brandDropKind"],
        photo_wall_tile_count=norm["photoWallTileCount"],
        logo_fit=logo_fit,
        poster_fit=poster_fit,
        banner_fit=banner_fit,
    )
    return (fx_packed, extras_packed)


def parse_hex_rgb(hex_color: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    """Parse a `#RRGGBB` string into an `(R, G, B)` tuple, returning `fallback` if empty/invalid."""
    clean = (hex_color or "").strip()
    if not _HEX6_RE.match(clean):
        return fallback
    return (
        int(clean[1:3], 16),
        int(clean[3:5], 16),
        int(clean[5:7], 16),
    )


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    r = max(0, min(255, int(round(rgb[0]))))
    g = max(0, min(255, int(round(rgb[1]))))
    b = max(0, min(255, int(round(rgb[2]))))
    return f"#{r:02X}{g:02X}{b:02X}"


def resolve_theme_palette(
    venue_mode: str,
    brand_color_a: str,
    brand_color_b: str,
) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    """Resolve effective `(color_a, color_b)` RGB tuples from custom hex colors or venue defaults."""
    mode_key = (venue_mode or "default").strip().lower()
    default_a_hex, default_b_hex = VENUE_DEFAULT_PALETTES.get(
        mode_key,
        VENUE_DEFAULT_PALETTES["default"],
    )
    default_a = parse_hex_rgb(default_a_hex, (0, 229, 255))
    default_b = parse_hex_rgb(default_b_hex, (255, 31, 173))
    return (
        parse_hex_rgb(brand_color_a, default_a),
        parse_hex_rgb(brand_color_b, default_b),
    )


def resolve_surface_rgb(venue_mode: str, brand_color_surface: str) -> tuple[int, int, int]:
    mode_key = (venue_mode or "default").strip().lower()
    default_hex = VENUE_DEFAULT_SURFACES.get(mode_key, VENUE_DEFAULT_SURFACES["default"])
    default_rgb = parse_hex_rgb(default_hex, (16, 22, 36))
    return parse_hex_rgb(brand_color_surface, default_rgb)


def _blend_rgb(
    c1: tuple[int, int, int],
    c2: tuple[int, int, int],
    t: float,
) -> tuple[int, int, int]:
    clamped = max(0.0, min(1.0, t))
    return (
        int(round(c1[0] + (c2[0] - c1[0]) * clamped)),
        int(round(c1[1] + (c2[1] - c1[1]) * clamped)),
        int(round(c1[2] + (c2[2] - c1[2]) * clamped)),
    )


def _load_pil() -> tuple[Any, Any, Any, Any, Any] | None:
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps  # type: ignore[import-not-found]
    except ImportError:
        return None
    if Image is None:
        return None
    return (Image, ImageDraw, ImageFont, ImageOps, ImageFilter)


def _resolve_font_path(font_style: str, *, bold: bool = True) -> str | None:
    style = font_style if font_style in FONT_STYLES else "modern"
    cache_key = (style, bold)
    if cache_key in _FONT_PATH_CACHE:
        return _FONT_PATH_CACHE[cache_key]
    for candidate in _FONT_CANDIDATES.get(cache_key, ()):
        if os.path.isfile(candidate):
            _FONT_PATH_CACHE[cache_key] = candidate
            return candidate
    # Fallback to modern style if specific style font unavailable
    for candidate in _FONT_CANDIDATES.get(("modern", bold), ()):
        if os.path.isfile(candidate):
            _FONT_PATH_CACHE[cache_key] = candidate
            return candidate
    _FONT_PATH_CACHE[cache_key] = None
    return None


def load_studio_font(
    image_font_mod: Any,
    size: int,
    *,
    font_style: str = "modern",
    bold: bool = True,
) -> Any:
    """Load a styled TTF font with Debian/Windows/Pillow fallbacks."""
    px = max(8, int(size))
    font_path = _resolve_font_path(font_style, bold=bold)
    if font_path:
        try:
            return image_font_mod.truetype(font_path, size=px)
        except OSError:
            pass
    try:
        return image_font_mod.load_default(size=px)
    except TypeError:
        return image_font_mod.load_default()


def _fit_font_for_width(
    draw: Any,
    image_font_mod: Any,
    text: str,
    max_width: int,
    max_size: int,
    min_size: int,
    *,
    font_style: str = "modern",
    bold: bool = True,
) -> Any:
    if not text:
        return load_studio_font(image_font_mod, max_size, font_style=font_style, bold=bold)
    size = max_size
    while size > min_size:
        font = load_studio_font(image_font_mod, size, font_style=font_style, bold=bold)
        bbox = draw.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            return font
        size = max(min_size, int(size * 0.88) if size - min_size > 6 else size - 2)
    return load_studio_font(image_font_mod, min_size, font_style=font_style, bold=bold)


def _trim_transparent_margins(img: Any, *, alpha_threshold: int = 8) -> Any:
    """Trim transparent outer borders (alpha <= alpha_threshold) using Pillow getbbox()."""
    rgba = img.convert("RGBA") if img.mode != "RGBA" else img
    alpha = rgba.getchannel("A")
    mask = alpha.point(lambda a: 255 if a > alpha_threshold else 0)
    bbox = mask.getbbox()
    if bbox is None:
        return rgba
    x0, y0, x1, y1 = bbox
    if x1 <= x0 or y1 <= y0:
        return rgba
    if (x0, y0, x1, y1) == (0, 0, rgba.width, rgba.height):
        return rgba
    return rgba.crop(bbox)


def extract_dominant_palette(image_bytes: bytes) -> dict[str, str]:
    """Extract a dark-venue-ready `{colorA, colorB, surfaceColor}` palette from logo/image bytes.

    Uses Pillow MEDIANCUT quantization with saturation/luminance filtering and hue separation.
    """
    if not image_bytes:
        raise BrandingAtlasError("Image payload is empty.", status_code=400)
    if len(image_bytes) > MAX_SLOT_INPUT_BYTES:
        raise BrandingAtlasError("Image exceeds the 2 MB maximum size limit.", status_code=413)
    detected = detect_image_magic(image_bytes)
    if detected not in ("image/jpeg", "image/png", "image/webp"):
        raise BrandingAtlasError(
            "Unsupported image format. Only JPEG, PNG, and WebP images are accepted.",
            status_code=400,
        )

    pil = _load_pil()
    if pil is None:
        raise BrandingAtlasError("Color extraction requires Pillow on this server.", status_code=500)
    Image, _ImageDraw, _ImageFont, ImageOps, _ImageFilter = pil

    try:
        with Image.open(io.BytesIO(image_bytes)) as opened:
            opened.load()
            img = ImageOps.exif_transpose(opened).convert("RGBA")
            img.thumbnail((160, 160), Image.Resampling.LANCZOS)
    except Exception as exc:
        raise BrandingAtlasError("Invalid or corrupt image file.", status_code=400) from exc

    opaque_pixels = [(r, g, b) for (r, g, b, a) in img.getdata() if a >= 96]
    if len(opaque_pixels) < 8:
        return {
            "colorA": "#00E5FF",
            "colorB": "#FF1FAD",
            "surfaceColor": "#101624",
        }

    # Build compact RGB sample image for MEDIANCUT quantization
    side = max(1, int(math.ceil(math.sqrt(len(opaque_pixels)))))
    padded = opaque_pixels + [opaque_pixels[-1]] * (side * side - len(opaque_pixels))
    sample = Image.new("RGB", (side, side))
    sample.putdata(padded)
    quantized = sample.quantize(
        colors=16,
        method=Image.Quantize.MEDIANCUT,
        dither=Image.Dither.NONE,
    )
    palette_raw = quantized.getpalette() or []
    counts = quantized.getcolors(maxcolors=32) or []
    total_px = max(1, sum(c for c, _ in counts))

    clusters: list[tuple[float, int, tuple[int, int, int], tuple[float, float, float]]] = []
    for count, idx in counts:
        base = idx * 3
        if base + 2 >= len(palette_raw):
            continue
        rgb = (palette_raw[base], palette_raw[base + 1], palette_raw[base + 2])
        h, s, v = colorsys.rgb_to_hsv(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
        lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
        # Dark-venue readability score: reward vibrant, visible hues; penalize near-black/flat gray
        weight = math.sqrt(count / total_px)
        sat_bonus = 0.25 + (s * 1.65)
        val_bonus = 0.2 if lum < 36 else (0.75 if lum > 240 and s < 0.15 else (0.5 + 0.7 * v))
        score = weight * sat_bonus * val_bonus
        clusters.append((score, count, rgb, (h, s, v)))

    if not clusters:
        return {
            "colorA": "#00E5FF",
            "colorB": "#FF1FAD",
            "surfaceColor": "#101624",
        }

    clusters.sort(key=lambda item: item[0], reverse=True)

    # Pick Color A: prefer vibrant & bright cluster
    vibrant = [c for c in clusters if c[3][1] >= 0.22 and c[3][2] >= 0.28]
    chosen_a = vibrant[0] if vibrant else clusters[0]
    ha, sa, va = chosen_a[3]
    if va < 0.58:
        va = 0.78
    if sa < 0.18:
        # Monochrome logo: pick clean crisp icy-white/cyan-tinted neon accent
        sa = 0.22
        va = max(0.84, va)
    ra, ga, ba = colorsys.hsv_to_rgb(ha, sa, min(1.0, va))
    color_a_rgb = (int(round(ra * 255)), int(round(ga * 255)), int(round(ba * 255)))

    # Pick Color B: hue-separated cluster (>= 50 deg hue delta and perceptual RGB delta)
    chosen_b = None
    for cand in (vibrant[1:] if vibrant else clusters[1:]):
        hc, sc, vc = cand[3]
        hue_dist = min(abs(hc - ha), 1.0 - abs(hc - ha))
        rgb_dist = math.sqrt(
            (cand[2][0] - color_a_rgb[0]) ** 2
            + (cand[2][1] - color_a_rgb[1]) ** 2
            + (cand[2][2] - color_a_rgb[2]) ** 2
        )
        if hue_dist >= 0.14 and rgb_dist >= 65.0 and vc >= 0.28:
            chosen_b = cand
            break

    if chosen_b is not None:
        hb, sb, vb = chosen_b[3]
        if vb < 0.58:
            vb = 0.80
        rb, gb, bb = colorsys.hsv_to_rgb(hb, max(0.35, sb), min(1.0, vb))
        color_b_rgb = (int(round(rb * 255)), int(round(gb * 255)), int(round(bb * 255)))
    else:
        # Synthesize harmonious split-complement accent (137 deg golden angle)
        hb = (ha + 0.38) % 1.0
        sb = max(0.68, min(0.95, sa if sa >= 0.3 else 0.78))
        vb = max(0.84, min(0.98, va))
        rb, gb, bb = colorsys.hsv_to_rgb(hb, sb, vb)
        color_b_rgb = (int(round(rb * 255)), int(round(gb * 255)), int(round(bb * 255)))

    # Pick Surface Color: dark architectural tone derived from dark logo cluster or Color A hue
    dark_cands = [c for c in clusters if 0.08 <= c[3][2] <= 0.30 and c[3][1] <= 0.65]
    if dark_cands:
        hs, ss, vs = dark_cands[0][3]
        rs, gs, bs = colorsys.hsv_to_rgb(hs, min(0.45, max(0.16, ss)), min(0.22, max(0.11, vs)))
    else:
        rs, gs, bs = colorsys.hsv_to_rgb(ha, min(0.42, max(0.18, sa * 0.5)), 0.16)
    surface_rgb = (int(round(rs * 255)), int(round(gs * 255)), int(round(bs * 255)))

    return {
        "colorA": rgb_to_hex(color_a_rgb),
        "colorB": rgb_to_hex(color_b_rgb),
        "surfaceColor": rgb_to_hex(surface_rgb),
    }


def normalize_atlas_slot_image(
    raw_bytes: bytes,
    slot: str,
    *,
    ffmpeg_path: str | None = "auto",
) -> bytes:
    """Validate and normalize a branding slot image (`logo`, `poster`, `banner`, `partner1..3`, `slide1..4`).

    Preserves alpha transparency as PNG when appropriate (especially for logos/partners),
    strips EXIF metadata, and clamps dimensions to the slot's atlas cell bounds.
    """
    if slot not in SLOT_MAX_DIMENSIONS:
        raise BrandingAtlasError(
            f"Unsupported branding slot '{slot}'. Allowed: {', '.join(ALL_BRANDING_SLOTS)}.",
            status_code=400,
        )
    if not raw_bytes:
        raise BrandingAtlasError("Image payload is empty.", status_code=400)
    if len(raw_bytes) > MAX_SLOT_INPUT_BYTES:
        raise BrandingAtlasError("Image exceeds the 2 MB maximum size limit.", status_code=413)

    detected = detect_image_magic(raw_bytes)
    if detected not in ("image/jpeg", "image/png"):
        raise BrandingAtlasError(
            "Unsupported image format. Only JPEG and PNG images are accepted.",
            status_code=400,
        )

    max_w, max_h = SLOT_MAX_DIMENSIONS[slot]
    is_logo_slot = slot == "logo" or slot in PARTNER_BRANDING_SLOTS
    pil = _load_pil()
    if pil is not None:
        Image, _ImageDraw, _ImageFont, ImageOps, _ImageFilter = pil
        try:
            with Image.open(io.BytesIO(raw_bytes)) as opened:
                opened.load()
                img = ImageOps.exif_transpose(opened)
                has_alpha = (
                    img.mode in ("RGBA", "LA")
                    or (img.mode == "P" and "transparency" in img.info)
                )
                keep_png = (is_logo_slot and (has_alpha or detected == "image/png")) or has_alpha
                if keep_png:
                    rgba = img.convert("RGBA")
                    rgba.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
                    buf = io.BytesIO()
                    rgba.save(buf, format="PNG", optimize=True)
                    out = buf.getvalue()
                    if out.startswith(b"\x89PNG\r\n\x1a\n"):
                        return out
                else:
                    rgb = img.convert("RGB")
                    rgb.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
                    buf = io.BytesIO()
                    rgb.save(buf, format="JPEG", quality=88, optimize=True)
                    out = buf.getvalue()
                    if out.startswith(b"\xff\xd8\xff"):
                        return out
        except BrandingAtlasError:
            raise
        except Exception as exc:
            raise BrandingAtlasError("Invalid or corrupt image file.", status_code=400) from exc

    resolved_ffmpeg = shutil.which("ffmpeg") if ffmpeg_path == "auto" else ffmpeg_path
    if resolved_ffmpeg:
        vf = (
            f"scale='min({max_w},iw)':'min({max_h},ih)'"
            ":force_original_aspect_ratio=decrease"
        )
        cmd = [
            resolved_ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            "pipe:0",
            "-vf",
            vf,
            "-frames:v",
            "1",
            "-q:v",
            "3",
            "-f",
            "image2pipe",
            "-vcodec",
            "mjpeg",
            "pipe:1",
        ]
        try:
            proc = subprocess.run(
                cmd,
                input=raw_bytes,
                capture_output=True,
                timeout=ATLAS_FFMPEG_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise BrandingAtlasError("Image processing timed out.", status_code=504) from exc
        except OSError:
            proc = None
        if proc is not None:
            if proc.returncode == 0 and proc.stdout and proc.stdout.startswith(b"\xff\xd8\xff"):
                return proc.stdout
            raise BrandingAtlasError("Invalid or corrupt image payload.", status_code=400)

    if detected == "image/jpeg":
        return raw_bytes
    raise BrandingAtlasError(
        "PNG conversion requires Pillow or ffmpeg on this server; upload a JPEG image instead.",
        status_code=400,
    )


def _draw_studio_gradient(
    Image_mod: Any,
    width: int,
    height: int,
    top_rgb: tuple[int, int, int],
    bot_rgb: tuple[int, int, int],
    *,
    rgba: bool = False,
) -> Any:
    """Build a smooth vertical gradient image efficiently using a 1px-wide column scaled up."""
    strip = Image_mod.new("RGB", (1, height))
    pixels = [
        _blend_rgb(top_rgb, bot_rgb, y / max(1, height - 1))
        for y in range(height)
    ]
    strip.putdata(pixels)
    grad = strip.resize((width, height), Image_mod.Resampling.BILINEAR)
    return grad.convert("RGBA") if rgba else grad


def _paste_transformed_rgba(
    canvas: Any,
    src_bytes: bytes,
    box: tuple[int, int, int, int],
    *,
    transform: SlotTransform,
    pil: tuple[Any, Any, Any, Any, Any],
) -> bool:
    """Open `src_bytes`, apply `SlotTransform` (autoTrim/fit/zoom/offset/padding), and composite.

    Modes are deliberately distinct even when source aspect matches the target slot:
    - `contain`: uncut full image inside the padded safe area (`box - 2*padding`).
    - `cover`: true edge-to-edge full-bleed across the entire `box` (ignores outer padding).
    - `blur_backdrop`: full-bleed glowing blurred backdrop across the entire `box`, with the
      sharp foreground floating cleanly inset with a soft drop shadow & subtle edge rim.
    """
    Image_mod, ImageDraw_mod, _ImageFont, ImageOps_mod, ImageFilter_mod = pil
    x0, y0, x1, y1 = box
    box_w = max(16, x1 - x0)
    box_h = max(16, y1 - y0)
    pad = max(0, min(120, int(transform.padding)))

    try:
        with Image_mod.open(io.BytesIO(src_bytes)) as opened:
            opened.load()
            oriented = ImageOps_mod.exif_transpose(opened).convert("RGBA")
            if transform.auto_trim:
                oriented = _trim_transparent_margins(oriented, alpha_threshold=8)
            src_w = max(1, oriented.width)
            src_h = max(1, oriented.height)

            if transform.fit == "cover":
                # True edge-to-edge full-bleed across the full cell box (ignores outer padding)
                cell = Image_mod.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
                base_scale = max(box_w / src_w, box_h / src_h)
                scale = max(0.05, base_scale * transform.zoom)
                sw = max(1, int(round(src_w * scale)))
                sh = max(1, int(round(src_h * scale)))
                resized = oriented.resize((sw, sh), Image_mod.Resampling.LANCZOS)
                dest_x = (box_w - sw) // 2 + int(round(transform.offset_x * box_w))
                dest_y = (box_h - sh) // 2 + int(round(transform.offset_y * box_h))
                fg_layer = Image_mod.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
                fg_layer.paste(resized, (dest_x, dest_y), mask=resized.getchannel("A"))
                cell = Image_mod.alpha_composite(cell, fg_layer)
                if canvas.mode == "RGBA":
                    canvas.alpha_composite(cell, dest=(x0, y0))
                else:
                    canvas.paste(cell, (x0, y0), mask=cell.getchannel("A"))
                return True

            if transform.fit == "blur_backdrop":
                # Full-bleed glowing blurred backdrop across the ENTIRE box + sharp floating card
                backdrop_src = oriented.convert("RGB")
                backdrop = ImageOps_mod.fit(
                    backdrop_src,
                    (box_w, box_h),
                    method=Image_mod.Resampling.BILINEAR,
                )
                try:
                    from PIL import ImageEnhance  # type: ignore[import-not-found]

                    backdrop = ImageEnhance.Color(backdrop).enhance(1.35)
                    backdrop = ImageEnhance.Brightness(backdrop).enhance(1.12)
                except Exception:
                    pass
                blur_radius = max(14, min(box_w, box_h) // 18)
                backdrop = backdrop.filter(ImageFilter_mod.GaussianBlur(radius=blur_radius))
                # Soft darkening veil so the floating sharp foreground pops crisply
                veil = Image_mod.new("RGBA", (box_w, box_h), (10, 12, 22, 82))
                cell = Image_mod.alpha_composite(backdrop.convert("RGBA"), veil)

                # Guarantee visible ambient aura (>= 9.5% inset) even on 1:1-in-1:1 or 2:1-in-2:1 slots
                min_blur_pad = max(12, int(round(min(box_w, box_h) * 0.095)))
                eff_pad = min(max(pad, min_blur_pad), min(box_w, box_h) // 3)
                fg_box_w = max(16, box_w - eff_pad * 2)
                fg_box_h = max(16, box_h - eff_pad * 2)

                base_scale = min(fg_box_w / src_w, fg_box_h / src_h)
                scale = max(0.05, base_scale * transform.zoom)
                sw = max(1, int(round(src_w * scale)))
                sh = max(1, int(round(src_h * scale)))
                resized = oriented.resize((sw, sh), Image_mod.Resampling.LANCZOS)

                dest_x = (box_w - sw) // 2 + int(round(transform.offset_x * fg_box_w))
                dest_y = (box_h - sh) // 2 + int(round(transform.offset_y * fg_box_h))

                # Soft drop shadow underneath the floating sharp foreground
                alpha_ch = resized.getchannel("A")
                shadow_layer = Image_mod.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
                shadow_fill = Image_mod.new("RGBA", (sw, sh), (0, 0, 0, 155))
                shadow_offset_y = max(4, min(box_w, box_h) // 90)
                shadow_layer.paste(shadow_fill, (dest_x, dest_y + shadow_offset_y), mask=alpha_ch)
                shadow_layer = shadow_layer.filter(
                    ImageFilter_mod.GaussianBlur(radius=max(8, min(box_w, box_h) // 48))
                )
                cell = Image_mod.alpha_composite(cell, shadow_layer)

                fg_layer = Image_mod.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
                fg_layer.paste(resized, (dest_x, dest_y), mask=alpha_ch)
                # Subtle translucent rim around opaque cards to accentuate the floating stage look
                a_min, _a_max = alpha_ch.getextrema()
                if a_min >= 245 and sw >= 32 and sh >= 32:
                    fg_draw = ImageDraw_mod.Draw(fg_layer, "RGBA")
                    fg_draw.rectangle(
                        (dest_x, dest_y, dest_x + sw - 1, dest_y + sh - 1),
                        outline=(255, 255, 255, 58),
                        width=max(2, min(box_w, box_h) // 320),
                    )
                cell = Image_mod.alpha_composite(cell, fg_layer)

                if canvas.mode == "RGBA":
                    canvas.alpha_composite(cell, dest=(x0, y0))
                else:
                    canvas.paste(cell, (x0, y0), mask=cell.getchannel("A"))
                return True

            # Default `contain`: uncut full image centered inside padded safe area
            inner_w = max(16, box_w - pad * 2)
            inner_h = max(16, box_h - pad * 2)
            inner_x0 = x0 + (box_w - inner_w) // 2
            inner_y0 = y0 + (box_h - inner_h) // 2

            cell = Image_mod.new("RGBA", (inner_w, inner_h), (0, 0, 0, 0))
            base_scale = min(inner_w / src_w, inner_h / src_h)
            scale = max(0.05, base_scale * transform.zoom)
            sw = max(1, int(round(src_w * scale)))
            sh = max(1, int(round(src_h * scale)))
            resized = oriented.resize((sw, sh), Image_mod.Resampling.LANCZOS)

            dest_x = (inner_w - sw) // 2 + int(round(transform.offset_x * inner_w))
            dest_y = (inner_h - sh) // 2 + int(round(transform.offset_y * inner_h))

            fg_layer = Image_mod.new("RGBA", (inner_w, inner_h), (0, 0, 0, 0))
            fg_layer.paste(resized, (dest_x, dest_y), mask=resized.getchannel("A"))
            cell = Image_mod.alpha_composite(cell, fg_layer)

            if canvas.mode == "RGBA":
                canvas.alpha_composite(cell, dest=(inner_x0, inner_y0))
            else:
                canvas.paste(cell, (inner_x0, inner_y0), mask=cell.getchannel("A"))
            return True
    except Exception:
        return False


def _draw_text_centered(
    draw: Any,
    center_x: int,
    center_y: int,
    text: str,
    font: Any,
    fill: tuple[int, ...],
) -> None:
    if not text:
        return
    draw.text((center_x, center_y), text, font=font, fill=fill, anchor="mm")


def _make_qr_image(url: str, target_px: int, Image_mod: Any) -> Any | None:
    clean = _sanitize_qr_url(url)
    if not clean:
        return None
    try:
        import segno  # type: ignore[import-not-found]
    except ImportError:
        return None
    try:
        qr = segno.make(clean, error="m")
        matrix = qr.matrix
        mod_count = len(matrix)
        border = 2
        total_mods = mod_count + border * 2
        scale = max(2, target_px // max(1, total_mods))
        raw_size = total_mods * scale
        img = Image_mod.new("RGB", (raw_size, raw_size), (255, 255, 255))
        pixels = img.load()
        for r_idx, row in enumerate(matrix):
            y_base = (r_idx + border) * scale
            for c_idx, cell in enumerate(row):
                if cell:
                    x_base = (c_idx + border) * scale
                    for dy in range(scale):
                        for dx in range(scale):
                            pixels[x_base + dx, y_base + dy] = (10, 14, 24)
        if raw_size != target_px:
            # Pad cleanly on white background to preserve exact integer module sharpness
            padded = Image_mod.new("RGB", (target_px, target_px), (255, 255, 255))
            if raw_size > target_px:
                img = img.resize((target_px, target_px), Image_mod.Resampling.NEAREST)
                return img
            ox = (target_px - raw_size) // 2
            oy = (target_px - raw_size) // 2
            padded.paste(img, (ox, oy))
            return padded
        return img
    except Exception:
        return None


def _draw_poster_frame(
    draw: Any,
    box: tuple[int, int, int, int],
    *,
    frame_style: str,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int],
    scale: float = 1.0,
) -> None:
    if frame_style == "none":
        return
    px0, py0, px1, py1 = box
    inset = max(4, int(round(14 * scale)))
    if frame_style == "minimal":
        draw.rectangle(
            (px0 + inset, py0 + inset, px1 - inset - 1, py1 - inset - 1),
            outline=(*color_a, 75),
            width=max(1, int(round(2 * scale))),
        )
        return
    # "neon"
    draw.rectangle(
        (px0 + inset, py0 + inset, px1 - inset - 1, py1 - inset - 1),
        fill=(12, 16, 28, 220),
        outline=(*color_b, 120),
        width=max(2, int(round(4 * scale))),
    )
    bar_w = max(32, int(round(166 * scale)))
    bar_h = max(4, int(round(10 * scale)))
    draw.rectangle((px0 + inset, py0 + inset, px0 + inset + bar_w, py0 + inset + bar_h), fill=(*color_a, 230))
    draw.rectangle((px1 - inset - bar_w, py1 - inset - bar_h, px1 - inset, py1 - inset), fill=(*color_b, 230))


def _render_poster_card(
    kind: str,
    *,
    width: int,
    height: int,
    slots: dict[str, bytes],
    slot_transforms: dict[str, SlotTransform],
    venue_mode: str,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int],
    surface_rgb: tuple[int, int, int],
    clean_title: str,
    clean_ticker: str,
    font_style: str,
    frame_style: str,
    board_config: dict[str, Any],
    pil: tuple[Any, Any, Any, Any, Any],
    explicit_slot_key: str | None = None,
) -> Any:
    """Render a single poster/carousel card (width x height, opaque RGB)."""
    Image, ImageDraw, ImageFont, _ImageOps, _ImageFilter = pil
    s = width / 1024.0
    top_rgb = _blend_rgb(surface_rgb, color_a, 0.12)
    bot_rgb = _blend_rgb((7, 9, 16), color_b, 0.10)
    card = _draw_studio_gradient(Image, width, height, top_rgb, bot_rgb, rgba=False)
    draw = ImageDraw.Draw(card, "RGBA")
    box = (0, 0, width, height)

    logo_bytes = slots.get("logo")

    if kind == "lineup":
        _draw_poster_frame(draw, box, frame_style=frame_style, color_a=color_a, color_b=color_b, scale=s)
        pad = int(round(44 * s))
        header_h = int(round(144 * s))
        # Header gradient accent bar
        draw.rounded_rectangle(
            (pad, pad, width - pad, pad + header_h),
            radius=int(round(20 * s)),
            fill=(18, 24, 42, 230),
            outline=(*color_a, 145),
            width=max(1, int(round(3 * s))),
        )
        title_x0 = pad + int(round(28 * s))
        if logo_bytes:
            mini_size = int(round(104 * s))
            mini_box = (
                pad + int(round(20 * s)),
                pad + (header_h - mini_size) // 2,
                pad + int(round(20 * s)) + mini_size,
                pad + (header_h + mini_size) // 2,
            )
            if _paste_transformed_rgba(
                card,
                logo_bytes,
                mini_box,
                transform=SlotTransform(fit="contain", zoom=1.0, padding=4, auto_trim=True),
                pil=pil,
            ):
                title_x0 = mini_box[2] + int(round(22 * s))

        heading = (
            str(board_config.get("lineupHeading") or "").strip()
            or clean_title
            or "TONIGHT'S LINEUP"
        )
        avail_w = max(80, width - pad - title_x0 - int(round(18 * s)))
        h_font = _fit_font_for_width(
            draw, ImageFont, heading, avail_w, int(round(52 * s)), int(round(22 * s)),
            font_style=font_style, bold=True,
        )
        draw.text((title_x0, pad + int(round(34 * s))), heading, font=h_font, fill=(248, 250, 252, 255))
        sub_lbl = clean_ticker[:48] if clean_ticker else f"{venue_mode.upper()} LIVE SCHEDULE"
        sub_font = _fit_font_for_width(
            draw, ImageFont, sub_lbl, avail_w, int(round(26 * s)), int(round(14 * s)),
            font_style=font_style, bold=False,
        )
        draw.text((title_x0, pad + int(round(94 * s))), sub_lbl, font=sub_font, fill=(*color_a, 235))

        entries = board_config.get("lineup") or []
        list_top = pad + header_h + int(round(28 * s))
        list_bot = height - pad - int(round(20 * s))
        if entries:
            count = min(8, len(entries))
            gap = int(round(14 * s))
            row_h = min(int(round(92 * s)), max(int(round(48 * s)), (list_bot - list_top - gap * (count - 1)) // max(1, count)))
            time_w = int(round(190 * s))
            for idx, entry in enumerate(entries[:8]):
                ry0 = list_top + idx * (row_h + gap)
                ry1 = ry0 + row_h
                is_active = bool(entry.get("active", False))
                row_fill = (*_blend_rgb((18, 26, 46), color_a, 0.28), 240) if is_active else (16, 22, 38, 210 if idx % 2 == 0 else 175)
                row_outline = (*color_a, 240) if is_active else (*color_b, 65)
                draw.rounded_rectangle(
                    (pad, ry0, width - pad, ry1),
                    radius=int(round(16 * s)),
                    fill=row_fill,
                    outline=row_outline,
                    width=max(1, int(round((3 if is_active else 1) * s))),
                )
                if is_active:
                    draw.rounded_rectangle(
                        (pad, ry0, pad + int(round(12 * s)), ry1),
                        radius=int(round(6 * s)),
                        fill=(*color_a, 255),
                    )
                t_text = str(entry.get("time") or "")
                a_text = str(entry.get("act") or "")
                mid_y = (ry0 + ry1) // 2
                t_font = _fit_font_for_width(
                    draw, ImageFont, t_text, time_w - int(round(24 * s)),
                    int(round(34 * s)), int(round(15 * s)),
                    font_style="cyber", bold=True,
                )
                draw.text(
                    (pad + int(round(28 * s)), mid_y),
                    t_text,
                    font=t_font,
                    fill=(*color_a, 255) if not is_active else (255, 255, 255, 255),
                    anchor="lm",
                )
                badge_space = int(round(115 * s)) if is_active else int(round(24 * s))
                act_x = pad + time_w + int(round(14 * s))
                act_max_w = max(60, width - pad - act_x - badge_space)
                a_font = _fit_font_for_width(
                    draw, ImageFont, a_text, act_max_w,
                    int(round(36 * s)), int(round(16 * s)),
                    font_style=font_style, bold=is_active,
                )
                draw.text(
                    (act_x, mid_y),
                    a_text,
                    font=a_font,
                    fill=(248, 250, 252, 255),
                    anchor="lm",
                )
                if is_active:
                    bx1 = width - pad - int(round(18 * s))
                    bx0 = bx1 - int(round(88 * s))
                    by0 = mid_y - int(round(20 * s))
                    by1 = mid_y + int(round(20 * s))
                    draw.rounded_rectangle(
                        (bx0, by0, bx1, by1),
                        radius=int(round(10 * s)),
                        fill=(*color_b, 245),
                    )
                    live_font = load_studio_font(ImageFont, max(11, int(round(22 * s))), font_style="bold", bold=True)
                    _draw_text_centered(draw, (bx0 + bx1) // 2, mid_y, "LIVE", live_font, (255, 255, 255, 255))
        else:
            empty_font = load_studio_font(ImageFont, int(round(40 * s)), font_style=font_style, bold=True)
            _draw_text_centered(
                draw, width // 2, (list_top + list_bot) // 2,
                clean_title or "LINEUP COMING SOON",
                empty_font, (226, 232, 240, 230),
            )
        return card

    if kind == "info_qr":
        _draw_poster_frame(draw, box, frame_style=frame_style, color_a=color_a, color_b=color_b, scale=s)
        pad = int(round(44 * s))
        heading = (
            str(board_config.get("rulesHeading") or "").strip()
            or clean_title
            or "WORLD INFO & RULES"
        )
        # Top heading strip
        header_y = pad + int(round(44 * s))
        h_font = _fit_font_for_width(
            draw, ImageFont, heading, width - pad * 2 - int(round(24 * s)),
            int(round(52 * s)), int(round(22 * s)),
            font_style=font_style, bold=True,
        )
        _draw_text_centered(draw, width // 2, header_y, heading, h_font, (248, 250, 252, 255))
        rule_div_y = pad + int(round(88 * s))
        draw.rectangle((pad, rule_div_y, width - pad, rule_div_y + max(2, int(round(4 * s)))), fill=(*color_a, 180))

        qr_url = str(board_config.get("qrUrl") or "").strip()
        qr_label = str(board_config.get("qrLabel") or "").strip() or "SCAN QR CODE"
        rules_lines = [str(line) for line in (board_config.get("rulesLines") or [])[:6] if str(line).strip()]

        qr_px = int(round(340 * s))
        qr_img = _make_qr_image(qr_url, qr_px, Image) if qr_url else None

        body_top = rule_div_y + int(round(32 * s))
        if qr_img is not None:
            # Place rules on top half, QR card centered on bottom half (crisp even at 512x512!)
            qr_card_h = qr_px + int(round(92 * s))
            qr_card_w = max(qr_px + int(round(56 * s)), int(round(460 * s)))
            qr_card_y0 = height - pad - qr_card_h
            rules_bot = qr_card_y0 - int(round(24 * s))
        else:
            rules_bot = height - pad - int(round(24 * s))
            qr_card_y0 = height

        if rules_lines:
            avail_h = max(int(round(120 * s)), rules_bot - body_top)
            line_step = min(int(round(72 * s)), avail_h // max(1, len(rules_lines)))
            dot_r = max(4, int(round(8 * s)))
            text_x = pad + int(round(36 * s))
            max_line_w = width - pad - text_x - int(round(12 * s))
            for idx, line in enumerate(rules_lines):
                cy = body_top + idx * line_step + line_step // 2
                draw.ellipse(
                    (pad + int(round(8 * s)) - dot_r, cy - dot_r, pad + int(round(8 * s)) + dot_r, cy + dot_r),
                    fill=(*(color_a if idx % 2 == 0 else color_b), 240),
                )
                l_font = _fit_font_for_width(
                    draw, ImageFont, line, max_line_w,
                    int(round(34 * s)), int(round(15 * s)),
                    font_style=font_style, bold=False,
                )
                draw.text((text_x, cy), line, font=l_font, fill=(238, 242, 250, 250), anchor="lm")
        elif qr_img is None:
            sub_font = load_studio_font(ImageFont, int(round(36 * s)), font_style=font_style, bold=False)
            _draw_text_centered(
                draw, width // 2, (body_top + rules_bot) // 2,
                clean_ticker or "WELCOME TO THE EVENT",
                sub_font, (226, 232, 240, 225),
            )

        if qr_img is not None:
            qx0 = (width - qr_card_w) // 2
            qx1 = qx0 + qr_card_w
            qy1 = height - pad
            draw.rounded_rectangle(
                (qx0, qr_card_y0, qx1, qy1),
                radius=int(round(22 * s)),
                fill=(14, 19, 34, 240),
                outline=(*color_a, 210),
                width=max(2, int(round(3 * s))),
            )
            img_x = (width - qr_img.width) // 2
            img_y = qr_card_y0 + int(round(22 * s))
            card.paste(qr_img, (img_x, img_y))
            lbl_font = _fit_font_for_width(
                draw, ImageFont, qr_label, qr_card_w - int(round(32 * s)),
                int(round(30 * s)), int(round(14 * s)),
                font_style=font_style, bold=True,
            )
            _draw_text_centered(
                draw, width // 2, img_y + qr_img.height + int(round(34 * s)),
                qr_label, lbl_font, (*color_a, 255),
            )
        return card

    if kind == "partners":
        _draw_poster_frame(draw, box, frame_style=frame_style, color_a=color_a, color_b=color_b, scale=s)
        pad = int(round(44 * s))
        heading = (
            str(board_config.get("partnersHeading") or "").strip()
            or clean_title
            or "PARTNERS & CO-HOSTS"
        )
        h_font = _fit_font_for_width(
            draw, ImageFont, heading, width - pad * 2,
            int(round(46 * s)), int(round(20 * s)),
            font_style=font_style, bold=True,
        )
        _draw_text_centered(draw, width // 2, pad + int(round(44 * s)), heading, h_font, (248, 250, 252, 255))

        partner_items = [
            (k, slots[k])
            for k in ("logo", "partner1", "partner2", "partner3")
            if slots.get(k)
        ]
        grid_top = pad + int(round(108 * s))
        grid_bot = height - pad - int(round(20 * s))
        if partner_items:
            cols = 1 if len(partner_items) == 1 else 2
            rows = 1 if len(partner_items) <= 2 else 2
            cell_w = (width - pad * 2) // cols
            cell_h = (grid_bot - grid_top) // rows
            for idx, (slot_k, img_b) in enumerate(partner_items[:4]):
                c_idx = idx % cols
                r_idx = idx // cols
                cx0 = pad + c_idx * cell_w + int(round(12 * s))
                cy0 = grid_top + r_idx * cell_h + int(round(12 * s))
                cx1 = pad + (c_idx + 1) * cell_w - int(round(12 * s))
                cy1 = grid_top + (r_idx + 1) * cell_h - int(round(12 * s))
                draw.rounded_rectangle(
                    (cx0, cy0, cx1, cy1),
                    radius=int(round(18 * s)),
                    fill=(16, 22, 38, 210),
                    outline=(*color_a, 110),
                    width=max(1, int(round(2 * s))),
                )
                tf = slot_transforms.get(slot_k, SlotTransform.default_for_slot(slot_k))
                scaled_tf = SlotTransform(
                    fit=tf.fit,
                    zoom=tf.zoom,
                    offset_x=tf.offset_x,
                    offset_y=tf.offset_y,
                    padding=max(8, int(round(tf.padding * s))),
                    auto_trim=tf.auto_trim,
                )
                _paste_transformed_rgba(card, img_b, (cx0, cy0, cx1, cy1), transform=scaled_tf, pil=pil)
        else:
            sub_font = load_studio_font(ImageFont, int(round(36 * s)), font_style=font_style, bold=False)
            _draw_text_centered(
                draw, width // 2, (grid_top + grid_bot) // 2,
                clean_ticker or "CO-HOST SHOWCASE",
                sub_font, (*color_a, 235),
            )
        return card

    # Default / "image" / "hybrid_qr" / explicit slide image
    _draw_poster_frame(draw, box, frame_style=frame_style, color_a=color_a, color_b=color_b, scale=s)
    src_key = explicit_slot_key or "poster"
    poster_bytes = slots.get(src_key)
    poster_tf = slot_transforms.get(src_key, SlotTransform.default_for_slot(src_key))
    scaled_tf = SlotTransform(
        fit=poster_tf.fit,
        zoom=poster_tf.zoom,
        offset_x=poster_tf.offset_x,
        offset_y=poster_tf.offset_y,
        padding=max(0, int(round(poster_tf.padding * s))),
        auto_trim=poster_tf.auto_trim,
    )
    poster_drawn = bool(
        poster_bytes
        and _paste_transformed_rgba(card, poster_bytes, box, transform=scaled_tf, pil=pil)
    )
    if not poster_drawn:
        pcx = width // 2
        if logo_bytes and _paste_transformed_rgba(
            card,
            logo_bytes,
            (int(round(120 * s)), int(round(90 * s)), width - int(round(120 * s)), height - int(round(280 * s))),
            transform=SlotTransform(fit="contain", zoom=1.0, padding=max(6, int(round(24 * s))), auto_trim=True),
            pil=pil,
        ):
            pass
        else:
            draw.rounded_rectangle(
                (int(round(160 * s)), int(round(180 * s)), width - int(round(160 * s)), int(round(560 * s))),
                radius=int(round(36 * s)),
                fill=(18, 24, 42, 235),
                outline=(*color_a, 190),
                width=max(2, int(round(6 * s))),
            )
            _draw_text_centered(
                draw, pcx, int(round(370 * s)),
                venue_mode.upper(),
                load_studio_font(ImageFont, int(round(76 * s)), font_style=font_style, bold=True),
                color_a,
            )

        poster_heading = clean_title or "VR-VIDEO LIVE"
        h_font = _fit_font_for_width(
            draw, ImageFont, poster_heading[:28], width - int(round(120 * s)),
            int(round(54 * s)), int(round(22 * s)),
            font_style=font_style, bold=True,
        )
        _draw_text_centered(draw, pcx, int(round(730 * s)), poster_heading[:28], h_font, (248, 250, 252))
        poster_sub = clean_ticker[:44] if clean_ticker else f"VENUE MODE: {venue_mode.upper()}"
        s_font = _fit_font_for_width(
            draw, ImageFont, poster_sub, width - int(round(120 * s)),
            int(round(32 * s)), int(round(15 * s)),
            font_style=font_style, bold=False,
        )
        _draw_text_centered(
            draw, pcx, int(round(820 * s)),
            poster_sub, s_font, _blend_rgb(color_a, (220, 230, 245), 0.45),
        )

    if kind == "hybrid_qr":
        qr_url = str(board_config.get("qrUrl") or "").strip()
        qr_label = str(board_config.get("qrLabel") or "").strip() or "SCAN QR"
        qr_px = int(round(204 * s))
        qr_img = _make_qr_image(qr_url, qr_px, Image) if qr_url else None
        if qr_img is not None:
            margin = int(round(32 * s))
            pad_in = int(round(16 * s))
            lbl_h = int(round(40 * s))
            bw = qr_img.width + pad_in * 2
            bh = qr_img.height + pad_in * 2 + lbl_h
            bx1 = width - margin
            by1 = height - margin
            bx0 = bx1 - bw
            by0 = by1 - bh
            draw.rounded_rectangle(
                (bx0, by0, bx1, by1),
                radius=int(round(18 * s)),
                fill=(10, 14, 26, 238),
                outline=(*color_a, 235),
                width=max(2, int(round(3 * s))),
            )
            card.paste(qr_img, (bx0 + pad_in, by0 + pad_in))
            lbl_font = _fit_font_for_width(
                draw, ImageFont, qr_label, bw - pad_in,
                int(round(24 * s)), int(round(12 * s)),
                font_style=font_style, bold=True,
            )
            _draw_text_centered(
                draw, (bx0 + bx1) // 2, by0 + pad_in + qr_img.height + lbl_h // 2 + int(round(2 * s)),
                qr_label, lbl_font, (*color_a, 255),
            )
    return card


def _resolve_carousel_tile_spec(
    idx: int,
    source_pref: str,
    *,
    slots: dict[str, bytes],
    board_config: dict[str, Any],
) -> tuple[str, str | None]:
    """Resolve `(card_kind, explicit_slot_key)` for carousel tile `idx` (0..3)."""
    pref = (source_pref or "auto").strip().lower()
    if pref in CAROUSEL_BRANDING_SLOTS:
        if slots.get(pref):
            return ("image", pref)
        return ("image", "poster")
    if pref in ("poster", "lineup", "info_qr", "hybrid_qr", "partners"):
        return ("image" if pref == "poster" else pref, "poster" if pref == "poster" else None)

    # "auto": uploaded slide{idx+1} wins first
    slide_key = f"slide{idx + 1}"
    if slots.get(slide_key):
        return ("image", slide_key)

    has_lineup = bool(board_config.get("lineup"))
    has_qr = bool(board_config.get("qrUrl") or board_config.get("rulesLines"))
    has_partners = any(slots.get(k) for k in PARTNER_BRANDING_SLOTS)

    if idx == 0:
        return ("image", "poster")
    if idx == 1:
        if has_lineup:
            return ("lineup", None)
        if has_qr:
            return ("info_qr", None)
        if has_partners:
            return ("partners", None)
        return ("image", "poster")
    if idx == 2:
        if has_qr:
            return ("info_qr", None)
        if has_partners:
            return ("partners", None)
        if has_lineup:
            return ("lineup", None)
        return ("image", "poster")
    # idx == 3
    if has_partners:
        return ("partners", None)
    if has_lineup:
        return ("lineup", None)
    if has_qr:
        return ("info_qr", None)
    return ("image", "poster")


def _draw_banner_frame(
    draw: Any,
    box: tuple[int, int, int, int],
    *,
    frame_style: str,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int],
) -> None:
    if frame_style == "none":
        return
    bx0, by0, bx1, by1 = box
    if frame_style == "minimal":
        draw.rectangle((bx0 + 14, by0 + 14, bx1 - 15, by1 - 15), outline=(*color_a, 75), width=2)
        return
    # "neon": studio light bars along top and bottom of banner region
    for x_step in range(bx0, bx1, 32):
        frac = (x_step - bx0) / max(1, (bx1 - bx0) - 32)
        bar_rgb = _blend_rgb(color_a, color_b, frac)
        draw.rectangle((x_step, by0 + 8, min(bx1, x_step + 32), by0 + 18), fill=(*bar_rgb, 235))
        draw.rectangle((x_step, by1 - 18, min(bx1, x_step + 32), by1 - 8), fill=(*bar_rgb, 235))


def _render_auto_stage_banner(
    canvas: Any,
    draw: Any,
    *,
    logo_bytes: bytes | None,
    venue_mode: str,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int],
    clean_title: str,
    clean_ticker: str,
    font_style: str,
    frame_style: str,
    pil: tuple[Any, Any, Any, Any, Any],
) -> None:
    _Image, _ImageDraw, ImageFont, _ImageOps, _ImageFilter = pil
    bx0, by0, bx1, by1 = BANNER_BOX
    bcx = (bx0 + bx1) // 2
    bcy = (by0 + by1) // 2
    if frame_style != "none":
        draw.rounded_rectangle(
            (bx0 + 72, by0 + 72, bx1 - 72, by1 - 72),
            radius=36,
            fill=(14, 19, 34, 210),
            outline=(*color_a, 140 if frame_style == "neon" else 75),
            width=5 if frame_style == "neon" else 2,
        )

    title_text = clean_title or "VR-VIDEO LIVE STAGE"
    sub_text = clean_ticker or f"{venue_mode.upper()} VENUE THEME"

    if logo_bytes and _paste_transformed_rgba(
        canvas,
        logo_bytes,
        (bx0 + 130, by0 + 190, bx0 + 570, by1 - 190),
        transform=SlotTransform(fit="contain", zoom=1.0, padding=16, auto_trim=True),
        pil=pil,
    ):
        text_cx = (bx0 + 600 + bx1 - 110) // 2
        max_w = (bx1 - 110) - (bx0 + 600) - 24
        t_font = _fit_font_for_width(draw, ImageFont, title_text[:36], max_w, 88, 36, font_style=font_style, bold=True)
        _draw_text_centered(draw, text_cx, bcy - 54, title_text[:36], t_font, (248, 250, 252, 255))
        s_font = _fit_font_for_width(draw, ImageFont, sub_text[:68], max_w, 42, 22, font_style=font_style, bold=False)
        _draw_text_centered(draw, text_cx, bcy + 88, sub_text[:68], s_font, (*color_b, 255))
    else:
        max_w = (bx1 - bx0) - 220
        t_font = _fit_font_for_width(draw, ImageFont, title_text[:36], max_w, 88, 36, font_style=font_style, bold=True)
        _draw_text_centered(draw, bcx, bcy - 54, title_text[:36], t_font, (248, 250, 252, 255))
        s_font = _fit_font_for_width(draw, ImageFont, sub_text[:68], max_w, 42, 22, font_style=font_style, bold=False)
        _draw_text_centered(draw, bcx, bcy + 90, sub_text[:68], s_font, (*color_b, 255))


def _render_partners_banner(
    canvas: Any,
    draw: Any,
    *,
    slots: dict[str, bytes],
    slot_transforms: dict[str, SlotTransform],
    venue_mode: str,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int],
    clean_title: str,
    clean_ticker: str,
    font_style: str,
    frame_style: str,
    board_config: dict[str, Any],
    pil: tuple[Any, Any, Any, Any, Any],
) -> None:
    _Image, _ImageDraw, ImageFont, _ImageOps, _ImageFilter = pil
    bx0, by0, bx1, by1 = BANNER_BOX
    heading = str(board_config.get("partnersHeading") or "").strip() or clean_title
    partner_items = [
        (k, slots[k])
        for k in ("logo", "partner1", "partner2", "partner3")
        if slots.get(k)
    ]
    if not partner_items:
        _render_auto_stage_banner(
            canvas, draw,
            logo_bytes=None,
            venue_mode=venue_mode,
            color_a=color_a,
            color_b=color_b,
            clean_title=heading or "PARTNER SHOWCASE",
            clean_ticker=clean_ticker,
            font_style=font_style,
            frame_style=frame_style,
            pil=pil,
        )
        return

    top_pad = by0 + (170 if heading else 78)
    bot_pad = by1 - 78
    if heading:
        h_font = _fit_font_for_width(
            draw, ImageFont, heading[:48], (bx1 - bx0) - 200,
            52, 24, font_style=font_style, bold=True,
        )
        _draw_text_centered(draw, (bx0 + bx1) // 2, by0 + 104, heading[:48], h_font, (248, 250, 252, 255))

    margin_x = 96
    usable_w = (bx1 - bx0) - margin_x * 2
    n = len(partner_items)
    cell_w = usable_w // n
    for idx, (slot_k, img_b) in enumerate(partner_items):
        cx0 = bx0 + margin_x + idx * cell_w
        cx1 = cx0 + cell_w
        if idx > 0:
            div_rgb = _blend_rgb(color_a, color_b, idx / max(1, n))
            draw.rectangle(
                (cx0 - 2, top_pad + 60, cx0 + 2, bot_pad - 60),
                fill=(*div_rgb, 110),
            )
        tf = slot_transforms.get(slot_k, SlotTransform.default_for_slot(slot_k))
        _paste_transformed_rgba(
            canvas,
            img_b,
            (cx0 + 18, top_pad, cx1 - 18, bot_pad),
            transform=tf,
            pil=pil,
        )


def _compose_atlas_pillow(
    *,
    slots: dict[str, bytes],
    venue_mode: str,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int],
    surface_rgb: tuple[int, int, int],
    clean_title: str,
    clean_ticker: str,
    font_style: str,
    frame_style: str,
    logo_bg_mode: str,
    poster_mode: str,
    banner_mode: str,
    slot_transforms: dict[str, SlotTransform],
    board_config: dict[str, Any],
    pil: tuple[Any, Any, Any, Any, Any],
) -> bytes:
    Image, ImageDraw, ImageFont, _ImageOps, _ImageFilter = pil

    transparent_logo = logo_bg_mode == "transparent"
    base_top = _blend_rgb(surface_rgb, color_a, 0.10)
    base_bot = _blend_rgb((7, 9, 16), color_b, 0.08)

    if transparent_logo:
        # RGBA canvas: alpha 0 in LOGO_BOX, opaque 255 in POSTER_BOX & BANNER_BOX
        canvas = Image.new("RGBA", (ATLAS_WIDTH, ATLAS_HEIGHT), (0, 0, 0, 0))
        poster_bg = _draw_studio_gradient(Image, 1024, 1024, base_top, base_bot, rgba=True)
        banner_bg = _draw_studio_gradient(Image, 2048, 1024, base_top, base_bot, rgba=True)
        canvas.paste(poster_bg, (POSTER_BOX[0], POSTER_BOX[1]))
        canvas.paste(banner_bg, (BANNER_BOX[0], BANNER_BOX[1]))
    else:
        canvas = _draw_studio_gradient(Image, ATLAS_WIDTH, ATLAS_HEIGHT, base_top, base_bot, rgba=False)

    draw = ImageDraw.Draw(canvas, "RGBA")

    # ------------------------------------------------------------------
    # Region 1: LOGO (0, 0, 1024, 1024) -> Unity UV (0.0, 0.5, 0.5, 0.5)
    # ------------------------------------------------------------------
    lx0, ly0, lx1, ly1 = LOGO_BOX
    if logo_bg_mode == "solid_dark":
        draw.rectangle(LOGO_BOX, fill=(*surface_rgb, 255))
    elif logo_bg_mode == "color_glow":
        draw.ellipse((lx0 + 40, ly0 + 40, lx1 - 40, ly1 - 40), fill=(*color_a, 52))
        draw.ellipse((lx0 + 140, ly0 + 140, lx1 - 140, ly1 - 140), fill=(*color_b, 44))
    elif logo_bg_mode == "studio":
        draw.ellipse((lx0 + 70, ly0 + 70, lx1 - 70, ly1 - 70), fill=(*color_a, 18))
        draw.ellipse((lx0 + 160, ly0 + 160, lx1 - 160, ly1 - 160), fill=(*color_b, 16))

    if not transparent_logo and frame_style != "none":
        draw.rectangle(
            (lx0 + 16, ly0 + 16, lx1 - 17, ly1 - 17),
            outline=(*color_a, 110 if frame_style == "neon" else 70),
            width=4 if frame_style == "neon" else 2,
        )

    logo_bytes = slots.get("logo")
    logo_tf = slot_transforms.get("logo", SlotTransform.default_for_slot("logo"))
    logo_drawn = bool(
        logo_bytes
        and _paste_transformed_rgba(
            canvas,
            logo_bytes,
            LOGO_BOX,
            transform=logo_tf,
            pil=pil,
        )
    )
    if not logo_drawn:
        cx, cy = 512, 512
        draw.ellipse((cx - 260, cy - 260, cx + 260, cy + 260), outline=(*color_a, 220), width=16)
        draw.ellipse((cx - 210, cy - 210, cx + 210, cy + 210), outline=(*color_b, 180), width=8)
        draw.polygon(
            [(cx - 72, cy - 110), (cx - 72, cy + 110), (cx + 124, cy)],
            fill=(242, 246, 255, 235),
        )
        badge_text = clean_title[:16] if clean_title else f"{venue_mode.upper()} LIVE"
        _draw_text_centered(
            draw,
            cx,
            cy + 335,
            badge_text,
            load_studio_font(ImageFont, 44, font_style=font_style, bold=True),
            (226, 232, 240, 255),
        )

    # ------------------------------------------------------------------
    # Region 2: POSTER (1024, 0, 2048, 1024) -> Unity UV (0.5, 0.5, 0.5, 0.5)
    # ------------------------------------------------------------------
    px0, py0, px1, py1 = POSTER_BOX
    if poster_mode == "carousel":
        raw_sources = board_config.get("carouselSources") or ["auto", "auto", "auto", "auto"]
        tile_boxes = (
            (px0, py0, px0 + 512, py0 + 512),
            (px0 + 512, py0, px1, py0 + 512),
            (px0, py0 + 512, px0 + 512, py1),
            (px0 + 512, py0 + 512, px1, py1),
        )
        for idx, tbox in enumerate(tile_boxes):
            pref = raw_sources[idx] if idx < len(raw_sources) else "auto"
            card_kind, explicit_slot = _resolve_carousel_tile_spec(
                idx, pref, slots=slots, board_config=board_config
            )
            tile_img = _render_poster_card(
                card_kind,
                width=512,
                height=512,
                slots=slots,
                slot_transforms=slot_transforms,
                venue_mode=venue_mode,
                color_a=color_a,
                color_b=color_b,
                surface_rgb=surface_rgb,
                clean_title=clean_title,
                clean_ticker=clean_ticker,
                font_style=font_style,
                frame_style=frame_style,
                board_config=board_config,
                pil=pil,
                explicit_slot_key=explicit_slot,
            )
            if canvas.mode == "RGBA":
                canvas.paste(tile_img.convert("RGBA"), (tbox[0], tbox[1]))
            else:
                canvas.paste(tile_img, (tbox[0], tbox[1]))
    else:
        poster_card = _render_poster_card(
            poster_mode,
            width=1024,
            height=1024,
            slots=slots,
            slot_transforms=slot_transforms,
            venue_mode=venue_mode,
            color_a=color_a,
            color_b=color_b,
            surface_rgb=surface_rgb,
            clean_title=clean_title,
            clean_ticker=clean_ticker,
            font_style=font_style,
            frame_style=frame_style,
            board_config=board_config,
            pil=pil,
        )
        if canvas.mode == "RGBA":
            canvas.paste(poster_card.convert("RGBA"), (px0, py0))
        else:
            canvas.paste(poster_card, (px0, py0))

    # ------------------------------------------------------------------
    # Region 3: BANNER (0, 1024, 2048, 2048) -> Unity UV (0.0, 0.0, 1.0, 0.5)
    # ------------------------------------------------------------------
    _draw_banner_frame(
        draw, BANNER_BOX, frame_style=frame_style, color_a=color_a, color_b=color_b
    )

    if banner_mode == "partners":
        _render_partners_banner(
            canvas, draw,
            slots=slots,
            slot_transforms=slot_transforms,
            venue_mode=venue_mode,
            color_a=color_a,
            color_b=color_b,
            clean_title=clean_title,
            clean_ticker=clean_ticker,
            font_style=font_style,
            frame_style=frame_style,
            board_config=board_config,
            pil=pil,
        )
    elif banner_mode == "auto_stage":
        _render_auto_stage_banner(
            canvas, draw,
            logo_bytes=logo_bytes,
            venue_mode=venue_mode,
            color_a=color_a,
            color_b=color_b,
            clean_title=clean_title,
            clean_ticker=clean_ticker,
            font_style=font_style,
            frame_style=frame_style,
            pil=pil,
        )
    else:
        banner_bytes = slots.get("banner")
        banner_tf = slot_transforms.get("banner", SlotTransform.default_for_slot("banner"))
        banner_drawn = bool(
            banner_bytes
            and _paste_transformed_rgba(
                canvas,
                banner_bytes,
                BANNER_BOX,
                transform=banner_tf,
                pil=pil,
            )
        )
        if not banner_drawn:
            _render_auto_stage_banner(
                canvas, draw,
                logo_bytes=None,
                venue_mode=venue_mode,
                color_a=color_a,
                color_b=color_b,
                clean_title=clean_title,
                clean_ticker=clean_ticker,
                font_style=font_style,
                frame_style=frame_style,
                pil=pil,
            )

    out_buf = io.BytesIO()
    if transparent_logo:
        canvas.save(out_buf, format="PNG", optimize=True)
        out_bytes = out_buf.getvalue()
        if not out_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            raise BrandingAtlasError("Failed to encode 2048x2048 transparent atlas PNG.", status_code=500)
        return out_bytes

    canvas.convert("RGB").save(out_buf, format="JPEG", quality=ATLAS_JPEG_QUALITY, optimize=True)
    out_bytes = out_buf.getvalue()
    if not out_bytes.startswith(b"\xff\xd8\xff"):
        raise BrandingAtlasError("Failed to encode 2048x2048 atlas JPEG.", status_code=500)
    return out_bytes


def _compose_atlas_ffmpeg(
    *,
    slots: dict[str, bytes],
    color_a: tuple[int, int, int],
    ffmpeg_path: str,
) -> bytes:
    """Fallback 2048x2048 atlas compositor using ffmpeg when Pillow is unavailable."""
    bg_hex = (
        f"0x{_blend_rgb((11, 15, 24), color_a, 0.12)[0]:02x}"
        f"{_blend_rgb((11, 15, 24), color_a, 0.12)[1]:02x}"
        f"{_blend_rgb((11, 15, 24), color_a, 0.12)[2]:02x}"
    )

    with tempfile.TemporaryDirectory(prefix="vrv-atlas-") as tmp_dir:
        tmp_root = Path(tmp_dir)
        inputs: list[str] = ["-f", "lavfi", "-i", f"color=c={bg_hex}:s={ATLAS_WIDTH}x{ATLAS_HEIGHT}:d=1"]
        filter_parts: list[str] = []
        current_label = "[0:v]"
        input_idx = 1

        slot_specs = (
            ("logo", 952, 952, 1024, 1024, 0, 0),
            ("poster", 960, 960, 1024, 1024, 1024, 0),
            ("banner", 2000, 976, 2048, 1024, 0, 1024),
        )
        for slot_name, max_w, max_h, cell_w, cell_h, ox, oy in slot_specs:
            slot_data = slots.get(slot_name)
            if not slot_data:
                continue
            ext = ".png" if slot_data.startswith(b"\x89PNG") else ".jpg"
            slot_path = tmp_root / f"{slot_name}{ext}"
            slot_path.write_bytes(slot_data)
            inputs.extend(["-i", str(slot_path)])
            scaled_lbl = f"[s{input_idx}]"
            next_lbl = f"[v{input_idx}]"
            filter_parts.append(
                f"[{input_idx}:v]scale={max_w}:{max_h}:force_original_aspect_ratio=decrease{scaled_lbl}"
            )
            filter_parts.append(
                f"{current_label}{scaled_lbl}overlay="
                f"x={ox}+({cell_w}-overlay_w)/2:y={oy}+({cell_h}-overlay_h)/2{next_lbl}"
            )
            current_label = next_lbl
            input_idx += 1

        out_path = tmp_root / "atlas.jpg"
        cmd = [ffmpeg_path, "-hide_banner", "-loglevel", "error", "-y", *inputs]
        if filter_parts:
            cmd.extend(["-filter_complex", ";".join(filter_parts), "-map", current_label])
        cmd.extend(["-frames:v", "1", "-q:v", "3", str(out_path)])

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                timeout=ATLAS_FFMPEG_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise BrandingAtlasError("Atlas composition timed out.", status_code=504) from exc
        except OSError as exc:
            raise BrandingAtlasError("Failed to execute ffmpeg for atlas composition.", status_code=500) from exc

        if proc.returncode != 0 or not out_path.is_file():
            raise BrandingAtlasError("Failed to compose branding atlas.", status_code=400)
        out_bytes = out_path.read_bytes()
        if not out_bytes.startswith(b"\xff\xd8\xff"):
            raise BrandingAtlasError("Failed to encode branding atlas JPEG.", status_code=400)
        return out_bytes


def compose_branding_atlas(
    *,
    slots: dict[str, bytes] | None = None,
    venue_mode: str = "default",
    brand_color_a: str = "",
    brand_color_b: str = "",
    brand_color_surface: str = "",
    event_title: str = "",
    event_ticker: str = "",
    branding_studio: dict[str, Any] | None = None,
    slot_transforms: dict[str, SlotTransform | dict[str, Any]] | None = None,
    font_style: str | None = None,
    frame_style: str | None = None,
    logo_bg_mode: str | None = None,
    poster_mode: str | None = None,
    banner_mode: str | None = None,
    board_config: dict[str, Any] | None = None,
    ffmpeg_path: str | None = "auto",
) -> bytes:
    """Compose a deterministic `2048x2048` branding atlas (JPEG opaque or RGBA PNG cutout).

    100% backwards-compatible with v1 keyword arguments while unlocking v2 Smart Scaling,
    Transparent Cutout Logo PNG, 4 TTF Font Styles, 3 Frame Styles, Dynamic Poster/Banner
    Boards, and 4-Slide GPU Signage Carousels.
    """
    clean_slots = {k: v for k, v in (slots or {}).items() if k in ALL_BRANDING_SLOTS and v}
    clean_mode = (venue_mode or "default").strip().lower()
    if clean_mode not in VENUE_DEFAULT_PALETTES:
        clean_mode = "default"
    color_a, color_b = resolve_theme_palette(clean_mode, brand_color_a, brand_color_b)
    surface_rgb = resolve_surface_rgb(clean_mode, brand_color_surface)
    clean_title = sanitize_text(event_title, 80)
    clean_ticker = sanitize_text(event_ticker, 160)

    has_v2_args = any(
        x is not None
        for x in (
            branding_studio,
            slot_transforms,
            font_style,
            frame_style,
            logo_bg_mode,
            poster_mode,
            banner_mode,
            board_config,
        )
    ) or bool(brand_color_surface) or any(
        k in clean_slots for k in (PARTNER_BRANDING_SLOTS + CAROUSEL_BRANDING_SLOTS)
    )

    studio_norm = normalize_branding_studio_config(branding_studio)
    eff_font = (font_style or studio_norm["fontStyle"]).strip().lower()
    if eff_font not in FONT_STYLES:
        eff_font = "modern"
    eff_frame = (frame_style or studio_norm["frameStyle"]).strip().lower()
    if eff_frame not in FRAME_STYLES:
        eff_frame = "neon"
    eff_logo_bg = (logo_bg_mode or studio_norm["logoBgMode"]).strip().lower()
    if eff_logo_bg not in LOGO_BG_MODES:
        eff_logo_bg = "studio"
    eff_poster_mode = (poster_mode or studio_norm["posterMode"]).strip().lower()
    if eff_poster_mode not in POSTER_MODES:
        eff_poster_mode = "image"
    eff_banner_mode = (banner_mode or studio_norm["bannerMode"]).strip().lower()
    if eff_banner_mode not in BANNER_MODES:
        eff_banner_mode = "image"

    eff_board = dict(studio_norm["boardConfig"])
    if isinstance(board_config, dict):
        eff_board = normalize_branding_studio_config(
            {"boardConfig": board_config}, base={"boardConfig": eff_board}
        )["boardConfig"]

    resolved_transforms: dict[str, SlotTransform] = {}
    studio_tfs = studio_norm.get("slotTransforms") or {}
    for slot_k in ALL_BRANDING_SLOTS:
        if slot_transforms and slot_k in slot_transforms:
            resolved_transforms[slot_k] = SlotTransform.from_any(slot_transforms[slot_k], slot=slot_k)
        elif slot_k in studio_tfs:
            tf = SlotTransform.from_any(studio_tfs[slot_k], slot=slot_k)
            if not has_v2_args and slot_k == "logo":
                # Preserve exact legacy v1 transparent-margin geometry when called without v2 args
                tf = SlotTransform(
                    fit=tf.fit,
                    zoom=tf.zoom,
                    offset_x=tf.offset_x,
                    offset_y=tf.offset_y,
                    padding=tf.padding,
                    auto_trim=False,
                )
            resolved_transforms[slot_k] = tf
        else:
            tf = SlotTransform.default_for_slot(slot_k)
            if not has_v2_args and slot_k == "logo":
                tf = SlotTransform(
                    fit=tf.fit,
                    zoom=tf.zoom,
                    offset_x=tf.offset_x,
                    offset_y=tf.offset_y,
                    padding=tf.padding,
                    auto_trim=False,
                )
            resolved_transforms[slot_k] = tf

    pil = _load_pil()
    if pil is not None:
        return _compose_atlas_pillow(
            slots=clean_slots,
            venue_mode=clean_mode,
            color_a=color_a,
            color_b=color_b,
            surface_rgb=surface_rgb,
            clean_title=clean_title,
            clean_ticker=clean_ticker,
            font_style=eff_font,
            frame_style=eff_frame,
            logo_bg_mode=eff_logo_bg,
            poster_mode=eff_poster_mode,
            banner_mode=eff_banner_mode,
            slot_transforms=resolved_transforms,
            board_config=eff_board,
            pil=pil,
        )

    resolved_ffmpeg = shutil.which("ffmpeg") if ffmpeg_path == "auto" else ffmpeg_path
    if resolved_ffmpeg:
        return _compose_atlas_ffmpeg(
            slots=clean_slots,
            color_a=color_a,
            ffmpeg_path=resolved_ffmpeg,
        )

    raise BrandingAtlasError(
        "Atlas composition requires Pillow or ffmpeg on this server.",
        status_code=400,
    )
