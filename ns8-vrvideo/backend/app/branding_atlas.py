from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .community import sanitize_text
from .thumbnails import detect_image_magic

ATLAS_WIDTH = 2048
ATLAS_HEIGHT = 2048
ATLAS_JPEG_QUALITY = 86
MAX_SLOT_INPUT_BYTES = 2 * 1024 * 1024  # 2 MB ceiling per slot payload
ATLAS_FFMPEG_TIMEOUT_SECONDS = 20.0

LOGO_BOX: tuple[int, int, int, int] = (0, 0, 1024, 1024)
POSTER_BOX: tuple[int, int, int, int] = (1024, 0, 2048, 1024)
BANNER_BOX: tuple[int, int, int, int] = (0, 1024, 2048, 2048)

VALID_BRANDING_SLOTS: tuple[str, ...] = ("logo", "poster", "banner")
SLOT_MAX_DIMENSIONS: dict[str, tuple[int, int]] = {
    "logo": (1024, 1024),
    "poster": (1024, 1024),
    "banner": (2048, 1024),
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

_HEX6_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


class BrandingAtlasError(RuntimeError):
    """Raised when room branding slot validation or atlas composition fails."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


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


def _load_pil() -> tuple[Any, Any, Any, Any] | None:
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageOps  # type: ignore[import-not-found]
    except ImportError:
        return None
    if Image is None:
        return None
    return (Image, ImageDraw, ImageFont, ImageOps)


def _load_font(image_font_mod: Any, size: int) -> Any:
    try:
        return image_font_mod.load_default(size=size)
    except TypeError:
        return image_font_mod.load_default()


def normalize_atlas_slot_image(
    raw_bytes: bytes,
    slot: str,
    *,
    ffmpeg_path: str | None = "auto",
) -> bytes:
    """Validate and normalize a branding slot image (`logo`, `poster`, or `banner`).

    Preserves alpha transparency as PNG when appropriate (especially for `logo`),
    strips EXIF metadata, and clamps dimensions to the slot's atlas cell bounds.
    """
    if slot not in SLOT_MAX_DIMENSIONS:
        raise BrandingAtlasError(
            "Slot must be 'logo', 'poster', or 'banner'.",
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
    pil = _load_pil()
    if pil is not None:
        Image, _ImageDraw, _ImageFont, ImageOps = pil
        try:
            with Image.open(io.BytesIO(raw_bytes)) as opened:
                opened.load()
                img = ImageOps.exif_transpose(opened)
                has_alpha = (
                    img.mode in ("RGBA", "LA")
                    or (img.mode == "P" and "transparency" in img.info)
                )
                keep_png = (slot == "logo" and (has_alpha or detected == "image/png")) or has_alpha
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
) -> Any:
    """Build a smooth vertical gradient image efficiently using a 1px-wide column scaled up."""
    strip = Image_mod.new("RGB", (1, height))
    pixels = [
        _blend_rgb(top_rgb, bot_rgb, y / max(1, height - 1))
        for y in range(height)
    ]
    strip.putdata(pixels)
    return strip.resize((width, height), Image_mod.Resampling.BILINEAR)


def _paste_contained_rgba(
    canvas_rgb: Any,
    src_bytes: bytes,
    box: tuple[int, int, int, int],
    *,
    padding: int,
    Image_mod: Any,
    ImageOps_mod: Any,
) -> bool:
    """Open `src_bytes`, fit proportionally inside `box` with `padding`, and alpha-composite."""
    x0, y0, x1, y1 = box
    target_w = max(16, (x1 - x0) - padding * 2)
    target_h = max(16, (y1 - y0) - padding * 2)
    try:
        with Image_mod.open(io.BytesIO(src_bytes)) as opened:
            opened.load()
            oriented = ImageOps_mod.exif_transpose(opened).convert("RGBA")
            fitted = ImageOps_mod.contain(
                oriented,
                (target_w, target_h),
                method=Image_mod.Resampling.LANCZOS,
            )
            dest_x = x0 + ((x1 - x0) - fitted.width) // 2
            dest_y = y0 + ((y1 - y0) - fitted.height) // 2
            canvas_rgb.paste(fitted, (dest_x, dest_y), mask=fitted.split()[-1])
            return True
    except Exception:
        return False


def _draw_text_centered(
    draw: Any,
    center_x: int,
    center_y: int,
    text: str,
    font: Any,
    fill: tuple[int, int, int],
) -> None:
    if not text:
        return
    draw.text((center_x, center_y), text, font=font, fill=fill, anchor="mm")


def _compose_atlas_pillow(
    *,
    slots: dict[str, bytes],
    venue_mode: str,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int],
    clean_title: str,
    clean_ticker: str,
    pil: tuple[Any, Any, Any, Any],
) -> bytes:
    Image, ImageDraw, ImageFont, ImageOps = pil

    base_top = _blend_rgb((10, 14, 24), color_a, 0.10)
    base_bot = _blend_rgb((7, 9, 16), color_b, 0.08)
    canvas = _draw_studio_gradient(Image, ATLAS_WIDTH, ATLAS_HEIGHT, base_top, base_bot)
    draw = ImageDraw.Draw(canvas, "RGBA")

    # ------------------------------------------------------------------
    # Region 1: LOGO (0, 0, 1024, 1024) -> Unity UV (0.0, 0.5, 0.5, 0.5)
    # ------------------------------------------------------------------
    lx0, ly0, lx1, ly1 = LOGO_BOX
    # Soft studio radial accent glow in top-left/bottom-right corners
    draw.ellipse((lx0 + 70, ly0 + 70, lx1 - 70, ly1 - 70), fill=(*color_a, 18))
    draw.ellipse((lx0 + 160, ly0 + 160, lx1 - 160, ly1 - 160), fill=(*color_b, 16))
    draw.rectangle(
        (lx0 + 16, ly0 + 16, lx1 - 17, ly1 - 17),
        outline=(*color_a, 110),
        width=4,
    )
    logo_bytes = slots.get("logo")
    logo_drawn = bool(
        logo_bytes
        and _paste_contained_rgba(
            canvas,
            logo_bytes,
            LOGO_BOX,
            padding=84,
            Image_mod=Image,
            ImageOps_mod=ImageOps,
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
        badge_text = (clean_title[:16] if clean_title else f"{venue_mode.upper()} LIVE")
        _draw_text_centered(
            draw,
            cx,
            cy + 335,
            badge_text,
            _load_font(ImageFont, 44),
            (226, 232, 240),
        )

    # ------------------------------------------------------------------
    # Region 2: POSTER (1024, 0, 2048, 1024) -> Unity UV (0.5, 0.5, 0.5, 0.5)
    # ------------------------------------------------------------------
    px0, py0, px1, py1 = POSTER_BOX
    draw.rectangle(
        (px0 + 14, py0 + 14, px1 - 15, py1 - 15),
        fill=(12, 16, 28, 220),
        outline=(*color_b, 120),
        width=4,
    )
    # Subtle corner accents
    draw.rectangle((px0 + 14, py0 + 14, px0 + 180, py0 + 24), fill=(*color_a, 230))
    draw.rectangle((px1 - 180, py1 - 24, px1 - 14, py1 - 14), fill=(*color_b, 230))

    poster_bytes = slots.get("poster")
    poster_drawn = bool(
        poster_bytes
        and _paste_contained_rgba(
            canvas,
            poster_bytes,
            POSTER_BOX,
            padding=32,
            Image_mod=Image,
            ImageOps_mod=ImageOps,
        )
    )
    if not poster_drawn:
        pcx = (px0 + px1) // 2
        if logo_bytes and _paste_contained_rgba(
            canvas,
            logo_bytes,
            (px0 + 120, py0 + 90, px1 - 120, py1 - 280),
            padding=24,
            Image_mod=Image,
            ImageOps_mod=ImageOps,
        ):
            pass
        else:
            draw.rounded_rectangle(
                (px0 + 160, py0 + 180, px1 - 160, py0 + 560),
                radius=36,
                fill=(18, 24, 42, 235),
                outline=(*color_a, 190),
                width=6,
            )
            _draw_text_centered(
                draw,
                pcx,
                py0 + 370,
                venue_mode.upper(),
                _load_font(ImageFont, 76),
                color_a,
            )

        poster_heading = clean_title or "VR-VIDEO LIVE"
        _draw_text_centered(
            draw,
            pcx,
            py0 + 730,
            poster_heading[:28],
            _load_font(ImageFont, 54),
            (248, 250, 252),
        )
        poster_sub = clean_ticker[:44] if clean_ticker else f"VENUE MODE: {venue_mode.upper()}"
        _draw_text_centered(
            draw,
            pcx,
            py0 + 820,
            poster_sub,
            _load_font(ImageFont, 32),
            _blend_rgb(color_a, (220, 230, 245), 0.45),
        )

    # ------------------------------------------------------------------
    # Region 3: BANNER (0, 1024, 2048, 2048) -> Unity UV (0.0, 0.0, 1.0, 0.5)
    # ------------------------------------------------------------------
    bx0, by0, bx1, by1 = BANNER_BOX
    # Horizontal studio light bars along top and bottom of banner region
    for x_step in range(0, ATLAS_WIDTH, 32):
        frac = x_step / max(1, ATLAS_WIDTH - 32)
        bar_rgb = _blend_rgb(color_a, color_b, frac)
        draw.rectangle((x_step, by0 + 8, min(ATLAS_WIDTH, x_step + 32), by0 + 18), fill=(*bar_rgb, 235))
        draw.rectangle((x_step, by1 - 18, min(ATLAS_WIDTH, x_step + 32), by1 - 8), fill=(*bar_rgb, 235))

    banner_bytes = slots.get("banner")
    banner_drawn = bool(
        banner_bytes
        and _paste_contained_rgba(
            canvas,
            banner_bytes,
            BANNER_BOX,
            padding=24,
            Image_mod=Image,
            ImageOps_mod=ImageOps,
        )
    )
    if not banner_drawn:
        bcx = (bx0 + bx1) // 2
        bcy = (by0 + by1) // 2
        draw.rounded_rectangle(
            (bx0 + 72, by0 + 72, bx1 - 72, by1 - 72),
            radius=36,
            fill=(14, 19, 34, 210),
            outline=(*color_a, 140),
            width=5,
        )
        title_text = clean_title or "VR-VIDEO LIVE STAGE"
        _draw_text_centered(
            draw,
            bcx,
            bcy - 54,
            title_text[:36],
            _load_font(ImageFont, 88),
            (248, 250, 252),
        )
        sub_text = clean_ticker or f"{venue_mode.upper()} VENUE THEME"
        _draw_text_centered(
            draw,
            bcx,
            bcy + 90,
            sub_text[:68],
            _load_font(ImageFont, 42),
            color_b,
        )

    out_buf = io.BytesIO()
    canvas.save(out_buf, format="JPEG", quality=ATLAS_JPEG_QUALITY, optimize=True)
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
    bg_hex = f"0x{_blend_rgb((11, 15, 24), color_a, 0.12)[0]:02x}" \
             f"{_blend_rgb((11, 15, 24), color_a, 0.12)[1]:02x}" \
             f"{_blend_rgb((11, 15, 24), color_a, 0.12)[2]:02x}"

    with tempfile.TemporaryDirectory(prefix="vrv-atlas-") as tmp_dir:
        tmp_root = Path(tmp_dir)
        inputs: list[str] = ["-f", "lavfi", "-i", f"color=c={bg_hex}:s={ATLAS_WIDTH}x{ATLAS_HEIGHT}:d=1"]
        filter_parts: list[str] = []
        current_label = "[0:v]"
        input_idx = 1

        slot_specs = (
            ("logo", 860, 860, 1024, 1024, 0, 0),
            ("poster", 976, 976, 1024, 1024, 1024, 0),
            ("banner", 2008, 976, 2048, 1024, 0, 1024),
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
    event_title: str = "",
    event_ticker: str = "",
    ffmpeg_path: str | None = "auto",
) -> bytes:
    """Compose a deterministic `2048x2048` JPEG branding atlas (Logo, Poster, Banner + Venue Theme)."""
    clean_slots = {k: v for k, v in (slots or {}).items() if k in VALID_BRANDING_SLOTS and v}
    clean_mode = (venue_mode or "default").strip().lower()
    if clean_mode not in VENUE_DEFAULT_PALETTES:
        clean_mode = "default"
    color_a, color_b = resolve_theme_palette(clean_mode, brand_color_a, brand_color_b)
    clean_title = sanitize_text(event_title, 80)
    clean_ticker = sanitize_text(event_ticker, 160)

    pil = _load_pil()
    if pil is not None:
        return _compose_atlas_pillow(
            slots=clean_slots,
            venue_mode=clean_mode,
            color_a=color_a,
            color_b=color_b,
            clean_title=clean_title,
            clean_ticker=clean_ticker,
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
