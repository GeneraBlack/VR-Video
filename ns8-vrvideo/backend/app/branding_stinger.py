from __future__ import annotations

import base64
import binascii
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .branding_atlas import (
    FONT_STYLES,
    SlotTransform,
    _blend_rgb,
    _draw_studio_gradient,
    _draw_text_centered,
    _fit_font_for_width,
    _load_pil,
    _paste_transformed_rgba,
    load_studio_font,
    resolve_surface_rgb,
    resolve_theme_palette,
)
from .community import sanitize_text

STINGER_WIDTH = 1280
STINGER_HEIGHT = 720
STINGER_FPS = 30
STINGER_DURATION_SECONDS = 6.0
STINGER_TOTAL_FRAMES = int(round(STINGER_DURATION_SECONDS * STINGER_FPS))
MAX_STINGER_JINGLE_BYTES = 1 * 1024 * 1024  # 1 MB ceiling
MAX_STINGER_JINGLE_SECONDS = 8.0
STINGER_RENDER_TIMEOUT_SECONDS = 25.0
STINGER_PROBE_TIMEOUT_SECONDS = 8.0
STINGER_MAX_CACHE_CLIPS = 8
STINGER_MAX_CACHE_BYTES = 24 * 1024 * 1024  # 24 MB LRU cap

STINGER_DEFAULT_CACHE_DIR: Path = (
    Path("/tmp/vrvideo-stingers")
    if os.name != "nt"
    else (Path(tempfile.gettempdir()) / "vrvideo-stingers")
)

_DATA_URI_AUDIO_RE = re.compile(r"^data:audio/[a-z0-9.+-]+;base64,", re.IGNORECASE)
_AUDIO_EXT_FOR_MEDIA_TYPE: dict[str, str] = {
    "audio/mpeg": ".mp3",
    "audio/ogg": ".ogg",
    "audio/wav": ".wav",
    "audio/mp4": ".m4a",
    "audio/flac": ".flac",
}


class BrandStingerError(RuntimeError):
    """Raised when stinger jingle validation or MP4 rendering fails."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def detect_audio_magic(data: bytes) -> str | None:
    """Detect supported audio container formats purely via magic bytes."""
    if not data or len(data) < 4:
        return None
    if data[:3] == b"ID3":
        return "audio/mpeg"
    # Raw MPEG Audio frame sync: 11 leading 1-bits, valid version (!= 01), valid layer (!= 00)
    if (
        data[0] == 0xFF
        and (data[1] & 0xE0) == 0xE0
        and (data[1] & 0x18) != 0x08
        and (data[1] & 0x06) != 0x00
    ):
        return "audio/mpeg"
    if data[:4] == b"OggS":
        return "audio/ogg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav"
    if data[:4] == b"fLaC":
        return "audio/flac"
    if len(data) >= 12 and data[4:8] == b"ftyp":
        return "audio/mp4"
    return None


def decode_base64_audio_payload(
    raw_value: str,
    *,
    max_bytes: int = MAX_STINGER_JINGLE_BYTES,
) -> bytes:
    """Decode and size-check a raw or data-URI base64 audio payload (<= 1 MB)."""
    raw_b64 = re.sub(r"\s+", "", _DATA_URI_AUDIO_RE.sub("", (raw_value or "").strip()))
    if not raw_b64:
        raise BrandStingerError("Invalid base64 audio payload.", status_code=400)
    if len(raw_b64) > int(max_bytes * 4 / 3) + 64:
        raise BrandStingerError("Audio jingle exceeds the 1 MB maximum size limit.", status_code=413)
    try:
        decoded = base64.b64decode(raw_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BrandStingerError("Invalid base64 audio payload.", status_code=400) from exc
    if not decoded:
        raise BrandStingerError("Audio jingle payload is empty.", status_code=400)
    if len(decoded) > max_bytes:
        raise BrandStingerError("Audio jingle exceeds the 1 MB maximum size limit.", status_code=413)
    return decoded


def _probe_audio_duration_seconds(
    audio_path: Path,
    *,
    ffprobe_path: str | None = "auto",
    ffmpeg_path: str | None = "auto",
) -> float | None:
    """Probe duration (in seconds) of an audio file using ffprobe (or ffmpeg fallback)."""
    resolved_ffprobe = shutil.which("ffprobe") if ffprobe_path == "auto" else ffprobe_path
    if resolved_ffprobe:
        cmd = [
            resolved_ffprobe,
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "format=duration:stream=duration,codec_type",
            "-of",
            "json",
            str(audio_path),
        ]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=STINGER_PROBE_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise BrandStingerError("Audio jingle probe timed out.", status_code=504) from exc
        except OSError:
            proc = None
        if proc is not None:
            if proc.returncode != 0:
                raise BrandStingerError("Invalid or corrupt audio jingle.", status_code=400)
            try:
                parsed = json.loads(proc.stdout or "{}")
            except ValueError as exc:
                raise BrandStingerError("Invalid audio probe output.", status_code=400) from exc
            streams = parsed.get("streams") or []
            if not streams:
                raise BrandStingerError("Audio jingle contains no valid audio stream.", status_code=400)
            dur_raw = (parsed.get("format") or {}).get("duration") or streams[0].get("duration")
            if dur_raw is not None:
                try:
                    dur = float(dur_raw)
                    if dur > 0.0:
                        return dur
                except (TypeError, ValueError):
                    pass
            return 0.0

    resolved_ffmpeg = shutil.which("ffmpeg") if ffmpeg_path == "auto" else ffmpeg_path
    if resolved_ffmpeg:
        cmd = [resolved_ffmpeg, "-hide_banner", "-i", str(audio_path), "-f", "null", "-"]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=STINGER_PROBE_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise BrandStingerError("Audio jingle probe timed out.", status_code=504) from exc
        except OSError:
            return None
        if proc.returncode != 0:
            raise BrandStingerError("Invalid or corrupt audio jingle.", status_code=400)
        match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr or "")
        if match:
            hrs, mins, secs = int(match.group(1)), int(match.group(2)), float(match.group(3))
            return hrs * 3600.0 + mins * 60.0 + secs
    return None


def validate_stinger_jingle(
    raw_bytes: bytes,
    *,
    ffprobe_path: str | None = "auto",
    ffmpeg_path: str | None = "auto",
) -> tuple[bytes, str, float]:
    """Validate optional brand stinger audio jingle (<= 1 MB, <= 8s, valid audio stream).

    Returns ``(raw_bytes, media_type, duration_seconds)``.
    """
    if not raw_bytes:
        raise BrandStingerError("Audio jingle payload is empty.", status_code=400)
    if len(raw_bytes) > MAX_STINGER_JINGLE_BYTES:
        raise BrandStingerError("Audio jingle exceeds the 1 MB maximum size limit.", status_code=413)

    media_type = detect_audio_magic(raw_bytes)
    if media_type is None:
        raise BrandStingerError(
            "Unsupported audio format. Accepted formats: MP3, OGG, WAV, M4A, FLAC.",
            status_code=400,
        )

    ext = _AUDIO_EXT_FOR_MEDIA_TYPE.get(media_type, ".bin")
    duration = 0.0
    with tempfile.TemporaryDirectory(prefix="vrv-jingle-") as tmp_dir:
        jingle_path = Path(tmp_dir) / f"jingle{ext}"
        jingle_path.write_bytes(raw_bytes)
        probed = _probe_audio_duration_seconds(
            jingle_path,
            ffprobe_path=ffprobe_path,
            ffmpeg_path=ffmpeg_path,
        )
        if probed is not None:
            if probed <= 0.05:
                raise BrandStingerError("Audio jingle duration must be greater than 0 seconds.", status_code=400)
            if probed > MAX_STINGER_JINGLE_SECONDS + 0.25:
                raise BrandStingerError(
                    f"Audio jingle exceeds the {int(MAX_STINGER_JINGLE_SECONDS)}-second maximum duration.",
                    status_code=400,
                )
            duration = round(probed, 3)

    return (raw_bytes, media_type, duration)


def _render_stinger_hero_png(
    *,
    logo_bytes: bytes | None,
    venue_mode: str,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int],
    surface_rgb: tuple[int, int, int],
    clean_title: str,
    clean_ticker: str,
    font_style: str,
) -> bytes | None:
    """Compose a 1280x720 high-contrast hero frame PNG via Pillow for ffmpeg animation."""
    pil = _load_pil()
    if pil is None:
        return None
    Image, ImageDraw, ImageFont, _ImageOps, _ImageFilter = pil

    top_rgb = _blend_rgb(surface_rgb, color_a, 0.16)
    bot_rgb = _blend_rgb((6, 8, 16), color_b, 0.14)
    canvas = _draw_studio_gradient(Image, STINGER_WIDTH, STINGER_HEIGHT, top_rgb, bot_rgb, rgba=False)
    draw = ImageDraw.Draw(canvas, "RGBA")

    # Ambient stage glow halos behind the logo reveal
    cx, cy = STINGER_WIDTH // 2, STINGER_HEIGHT // 2 - 58
    draw.ellipse((cx - 420, cy - 260, cx + 420, cy + 260), fill=(*color_a, 34))
    draw.ellipse((cx - 280, cy - 180, cx + 280, cy + 180), fill=(*color_b, 30))

    # Sleek cinema top/bottom neon gradient accents
    for x in range(0, STINGER_WIDTH, 32):
        frac = x / max(1, STINGER_WIDTH - 32)
        bar_rgb = _blend_rgb(color_a, color_b, frac)
        draw.rectangle((x, 0, min(STINGER_WIDTH, x + 32), 8), fill=(*bar_rgb, 240))
        draw.rectangle((x, STINGER_HEIGHT - 8, min(STINGER_WIDTH, x + 32), STINGER_HEIGHT), fill=(*bar_rgb, 240))

    # Subtle corner framing brackets
    draw.rectangle((48, 42, 168, 48), fill=(*color_a, 190))
    draw.rectangle((48, 42, 54, 130), fill=(*color_a, 190))
    draw.rectangle((STINGER_WIDTH - 168, STINGER_HEIGHT - 48, STINGER_WIDTH - 48, STINGER_HEIGHT - 42), fill=(*color_b, 190))
    draw.rectangle((STINGER_WIDTH - 54, STINGER_HEIGHT - 130, STINGER_WIDTH - 48, STINGER_HEIGHT - 42), fill=(*color_b, 190))

    # Center logo or stylized venue emblem
    logo_box = (cx - 260, 82, cx + 260, 408)
    logo_drawn = bool(
        logo_bytes
        and _paste_transformed_rgba(
            canvas,
            logo_bytes,
            logo_box,
            transform=SlotTransform(fit="contain", zoom=1.0, padding=12, auto_trim=True),
            pil=pil,
        )
    )
    if not logo_drawn:
        emblem_y = 246
        draw.ellipse((cx - 122, emblem_y - 122, cx + 122, emblem_y + 122), outline=(*color_a, 230), width=10)
        draw.ellipse((cx - 96, emblem_y - 96, cx + 96, emblem_y + 96), outline=(*color_b, 190), width=5)
        draw.polygon(
            [(cx - 32, emblem_y - 52), (cx - 32, emblem_y + 52), (cx + 60, emblem_y)],
            fill=(245, 248, 255, 240),
        )

    # Divider accent line
    draw.rounded_rectangle((cx - 180, 442, cx + 180, 448), radius=3, fill=(*color_a, 220))

    # Event title & live ticker typography
    title_text = clean_title or "VR-VIDEO LIVE"
    t_font = _fit_font_for_width(
        draw, ImageFont, title_text, STINGER_WIDTH - 180, 68, 28,
        font_style=font_style, bold=True,
    )
    _draw_text_centered(draw, cx, 518, title_text, t_font, (248, 250, 252, 255))

    sub_text = clean_ticker or f"{venue_mode.upper()} LIVE PRESENTATION"
    s_font = _fit_font_for_width(
        draw, ImageFont, sub_text, STINGER_WIDTH - 220, 32, 18,
        font_style=font_style, bold=False,
    )
    _draw_text_centered(draw, cx, 594, sub_text, s_font, (*_blend_rgb(color_a, (235, 242, 255), 0.35), 245))

    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()


def render_brand_stinger_mp4(
    *,
    logo_bytes: bytes | None = None,
    brand_color_a: str = "",
    brand_color_b: str = "",
    brand_color_surface: str = "",
    venue_mode: str = "default",
    event_title: str = "",
    event_ticker: str = "",
    font_style: str = "modern",
    jingle_bytes: bytes | None = None,
    ffmpeg_path: str | None = "auto",
    ffprobe_path: str | None = "auto",
    timeout_seconds: float = STINGER_RENDER_TIMEOUT_SECONDS,
) -> bytes:
    """Render a 6s 1280x720@30fps H.264/AAC animated Brand Intro MP4 (+faststart)."""
    resolved_ffmpeg = shutil.which("ffmpeg") if ffmpeg_path == "auto" else ffmpeg_path
    if not resolved_ffmpeg:
        raise BrandStingerError(
            "HD Brand Intro Stinger rendering requires ffmpeg on this server.",
            status_code=503,
        )

    clean_mode = (venue_mode or "default").strip().lower()
    clean_font = (font_style or "modern").strip().lower()
    if clean_font not in FONT_STYLES:
        clean_font = "modern"
    clean_title = sanitize_text(event_title, 80)
    clean_ticker = sanitize_text(event_ticker, 160)

    color_a, color_b = resolve_theme_palette(clean_mode, brand_color_a, brand_color_b)
    surface_rgb = resolve_surface_rgb(clean_mode, brand_color_surface)

    jingle_media_type: str | None = None
    if jingle_bytes is not None:
        _, jingle_media_type, _ = validate_stinger_jingle(
            jingle_bytes,
            ffprobe_path=ffprobe_path,
            ffmpeg_path=resolved_ffmpeg,
        )

    hero_png = _render_stinger_hero_png(
        logo_bytes=logo_bytes,
        venue_mode=clean_mode,
        color_a=color_a,
        color_b=color_b,
        surface_rgb=surface_rgb,
        clean_title=clean_title,
        clean_ticker=clean_ticker,
        font_style=clean_font,
    )

    with tempfile.TemporaryDirectory(prefix="vrv-stinger-") as tmp_dir:
        tmp_root = Path(tmp_dir)
        out_path = tmp_root / "stinger.mp4"

        cmd: list[str] = [resolved_ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]

        if hero_png is not None:
            hero_path = tmp_root / "hero.png"
            hero_path.write_bytes(hero_png)
            cmd.extend(["-i", str(hero_path)])
            video_filter = (
                f"[0:v]zoompan=z='1+0.07*on/{STINGER_TOTAL_FRAMES}':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={STINGER_TOTAL_FRAMES}:s={STINGER_WIDTH}x{STINGER_HEIGHT}:fps={STINGER_FPS},"
                f"fade=t=in:st=0:d=0.6,fade=t=out:st=5.15:d=0.85,format=yuv420p[vout]"
            )
        else:
            bg_rgb = _blend_rgb(surface_rgb, color_a, 0.18)
            bg_hex = f"0x{bg_rgb[0]:02x}{bg_rgb[1]:02x}{bg_rgb[2]:02x}"
            cmd.extend(
                [
                    "-f",
                    "lavfi",
                    "-i",
                    f"color=c={bg_hex}:s={STINGER_WIDTH}x{STINGER_HEIGHT}:r={STINGER_FPS}:d={int(STINGER_DURATION_SECONDS)}",
                ]
            )
            video_filter = (
                "[0:v]fade=t=in:st=0:d=0.6,fade=t=out:st=5.15:d=0.85,format=yuv420p[vout]"
            )

        if jingle_bytes is not None and jingle_media_type is not None:
            ext = _AUDIO_EXT_FOR_MEDIA_TYPE.get(jingle_media_type, ".bin")
            jingle_path = tmp_root / f"jingle{ext}"
            jingle_path.write_bytes(jingle_bytes)
            cmd.extend(["-i", str(jingle_path)])
            audio_filter = (
                f"[1:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"apad=whole_dur={STINGER_DURATION_SECONDS:g},"
                f"atrim=0:{STINGER_DURATION_SECONDS:g},"
                f"afade=t=in:st=0:d=0.15,afade=t=out:st=5.2:d=0.8[aout]"
            )
        else:
            # Built-in synthesized stereo neon synth chord swell (zero external assets)
            synth_expr = (
                "aevalsrc="
                "0.16*sin(2*PI*220*t)+0.13*sin(2*PI*329.63*t)+0.11*sin(2*PI*440*t)"
                "+0.07*sin(2*PI*554.37*t)*(1-exp(-1.5*t))"
                "|"
                "0.16*sin(2*PI*220.4*t)+0.13*sin(2*PI*330.2*t)+0.11*sin(2*PI*440.8*t)"
                "+0.07*sin(2*PI*659.25*t)*(1-exp(-1.5*t))"
                f":s=48000:d={STINGER_DURATION_SECONDS:g}"
            )
            cmd.extend(["-f", "lavfi", "-i", synth_expr])
            audio_filter = "[1:a]afade=t=in:st=0:d=0.45,afade=t=out:st=4.8:d=1.2[aout]"

        cmd.extend(
            [
                "-filter_complex",
                f"{video_filter};{audio_filter}",
                "-map",
                "[vout]",
                "-map",
                "[aout]",
                "-c:v",
                "libx264",
                "-profile:v",
                "main",
                "-level",
                "3.1",
                "-pix_fmt",
                "yuv420p",
                "-preset",
                "ultrafast",
                "-crf",
                "23",
                "-maxrate",
                "1400k",
                "-bufsize",
                "2800k",
                "-r",
                str(STINGER_FPS),
                "-frames:v",
                str(STINGER_TOTAL_FRAMES),
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-t",
                f"{STINGER_DURATION_SECONDS:g}",
                "-movflags",
                "+faststart",
                str(out_path),
            ]
        )

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                timeout=max(1.0, float(timeout_seconds)),
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise BrandStingerError("Brand stinger video rendering timed out.", status_code=504) from exc
        except OSError as exc:
            raise BrandStingerError("Failed to invoke ffmpeg for brand stinger rendering.", status_code=500) from exc

        if proc.returncode != 0 or not out_path.is_file():
            err_tail = (proc.stderr or b"").decode("utf-8", errors="replace").strip()[-240:]
            raise BrandStingerError(
                f"Failed to render brand stinger MP4.{(' ' + err_tail) if err_tail else ''}",
                status_code=500,
            )

        mp4_bytes = out_path.read_bytes()
        if len(mp4_bytes) < 32 or b"ftyp" not in mp4_bytes[:24]:
            raise BrandStingerError("Rendered brand stinger is not a valid MP4 container.", status_code=500)
        return mp4_bytes


@dataclass
class _StingerCacheEntry:
    path: Path
    size: int
    etag: str
    updated_at: float


class BrandStingerManager:
    """Content-addressed SHA-256 LRU disk cache for 6s 720p30 HD Brand Intro Stinger MP4 clips."""

    def __init__(
        self,
        cache_dir: Path | None = None,
        *,
        max_clips: int = STINGER_MAX_CACHE_CLIPS,
        max_bytes: int = STINGER_MAX_CACHE_BYTES,
        ffmpeg_path: str | None = "auto",
        ffprobe_path: str | None = "auto",
        timeout_seconds: float = STINGER_RENDER_TIMEOUT_SECONDS,
    ) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir is not None else STINGER_DEFAULT_CACHE_DIR
        self.max_clips = max(1, int(max_clips))
        self.max_bytes = max(256 * 1024, int(max_bytes))
        self._ffmpeg_path = ffmpeg_path
        self._ffprobe_path = ffprobe_path
        self._timeout_seconds = max(1.0, float(timeout_seconds))
        self._lock = threading.Lock()
        self._entries: OrderedDict[str, _StingerCacheEntry] = OrderedDict()
        self._total_bytes: int = 0
        self._hydrate_cache()

    def _hydrate_cache(self) -> None:
        if not self.cache_dir.is_dir():
            return
        found: list[tuple[float, str, Path, int]] = []
        try:
            for item in self.cache_dir.iterdir():
                if not item.is_file() or item.suffix.lower() != ".mp4" or item.name.startswith("."):
                    continue
                key = item.stem
                if not re.fullmatch(r"[0-9a-f]{24}", key):
                    continue
                try:
                    st = item.stat()
                except OSError:
                    continue
                if st.st_size <= 0 or st.st_size > self.max_bytes:
                    item.unlink(missing_ok=True)
                    continue
                found.append((st.st_mtime, key, item, int(st.st_size)))
        except OSError:
            return

        # Newest entries kept up to max_clips / max_bytes
        found.sort(key=lambda row: row[0], reverse=True)
        kept: list[tuple[float, str, Path, int]] = []
        total = 0
        for row in found:
            mtime, key, path, size = row
            if len(kept) >= self.max_clips or (total + size) > self.max_bytes:
                path.unlink(missing_ok=True)
                continue
            kept.append(row)
            total += size

        for mtime, key, path, size in reversed(kept):
            self._entries[key] = _StingerCacheEntry(
                path=path,
                size=size,
                etag=f'"{key}"',
                updated_at=mtime,
            )
        self._total_bytes = total

    @staticmethod
    def compute_hash(
        *,
        logo_bytes: bytes | None = None,
        brand_color_a: str = "",
        brand_color_b: str = "",
        brand_color_surface: str = "",
        venue_mode: str = "default",
        event_title: str = "",
        event_ticker: str = "",
        font_style: str = "modern",
        jingle_bytes: bytes | None = None,
    ) -> str:
        """Compute deterministic 24-hex SHA-256 cache key for a brand stinger render."""
        h = hashlib.sha256()
        h.update(b"vrvideo-stinger-v1\x00")
        h.update((venue_mode or "default").strip().lower().encode("utf-8") + b"\x00")
        h.update((brand_color_a or "").strip().upper().encode("utf-8") + b"\x00")
        h.update((brand_color_b or "").strip().upper().encode("utf-8") + b"\x00")
        h.update((brand_color_surface or "").strip().upper().encode("utf-8") + b"\x00")
        h.update(sanitize_text(event_title, 80).encode("utf-8") + b"\x00")
        h.update(sanitize_text(event_ticker, 160).encode("utf-8") + b"\x00")
        h.update((font_style or "modern").strip().lower().encode("utf-8") + b"\x00")
        if logo_bytes:
            h.update(hashlib.sha256(logo_bytes).digest())
        h.update(b"\x00")
        if jingle_bytes:
            h.update(hashlib.sha256(jingle_bytes).digest())
        return h.hexdigest()[:24]

    def validate_jingle(self, raw_bytes: bytes) -> tuple[bytes, str, float]:
        return validate_stinger_jingle(
            raw_bytes,
            ffprobe_path=self._ffprobe_path,
            ffmpeg_path=self._ffmpeg_path,
        )

    def _evict_entry_locked(self, key: str) -> None:
        entry = self._entries.pop(key, None)
        if entry is None:
            return
        self._total_bytes = max(0, self._total_bytes - entry.size)
        entry.path.unlink(missing_ok=True)

    def _put_cached_locked(self, key: str, data: bytes) -> _StingerCacheEntry:
        size = len(data)
        if size > self.max_bytes:
            raise BrandStingerError("Rendered stinger exceeds cache byte limit.", status_code=500)

        self.cache_dir.mkdir(parents=True, exist_ok=True)
        if key in self._entries:
            self._evict_entry_locked(key)

        while self._entries and (
            len(self._entries) >= self.max_clips or (self._total_bytes + size) > self.max_bytes
        ):
            oldest_key = next(iter(self._entries))
            self._evict_entry_locked(oldest_key)

        target = self.cache_dir / f"{key}.mp4"
        fd, tmp_name = tempfile.mkstemp(dir=str(self.cache_dir), prefix=f".tmp-{key}-", suffix=".mp4")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.replace(tmp_name, target)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

        entry = _StingerCacheEntry(
            path=target,
            size=size,
            etag=f'"{key}"',
            updated_at=time.time(),
        )
        self._entries[key] = entry
        self._entries.move_to_end(key)
        self._total_bytes += size
        return entry

    def get_cached(self, cache_key: str) -> tuple[Path, int, str] | None:
        """Return ``(mp4_path, size_bytes, etag)`` if cached on disk, refreshing LRU."""
        key = (cache_key or "").strip().lower()
        if not re.fullmatch(r"[0-9a-f]{24}", key):
            return None
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            if not entry.path.is_file():
                self._evict_entry_locked(key)
                return None
            self._entries.move_to_end(key)
            return (entry.path, entry.size, entry.etag)

    def get_cached_bytes(self, cache_key: str) -> bytes | None:
        found = self.get_cached(cache_key)
        if found is None:
            return None
        try:
            return found[0].read_bytes()
        except OSError:
            return None

    def get_or_render(
        self,
        *,
        logo_bytes: bytes | None = None,
        brand_color_a: str = "",
        brand_color_b: str = "",
        brand_color_surface: str = "",
        venue_mode: str = "default",
        event_title: str = "",
        event_ticker: str = "",
        font_style: str = "modern",
        jingle_bytes: bytes | None = None,
    ) -> dict[str, Any]:
        """Return cached MP4 metadata or render + cache a fresh 6s 720p30 brand intro MP4."""
        key = self.compute_hash(
            logo_bytes=logo_bytes,
            brand_color_a=brand_color_a,
            brand_color_b=brand_color_b,
            brand_color_surface=brand_color_surface,
            venue_mode=venue_mode,
            event_title=event_title,
            event_ticker=event_ticker,
            font_style=font_style,
            jingle_bytes=jingle_bytes,
        )
        cached = self.get_cached(key)
        if cached is not None:
            path, size, etag = cached
            return {
                "hash": key,
                "path": path,
                "sizeBytes": size,
                "etag": etag,
                "cached": True,
                "durationSeconds": STINGER_DURATION_SECONDS,
            }

        mp4_bytes = render_brand_stinger_mp4(
            logo_bytes=logo_bytes,
            brand_color_a=brand_color_a,
            brand_color_b=brand_color_b,
            brand_color_surface=brand_color_surface,
            venue_mode=venue_mode,
            event_title=event_title,
            event_ticker=event_ticker,
            font_style=font_style,
            jingle_bytes=jingle_bytes,
            ffmpeg_path=self._ffmpeg_path,
            ffprobe_path=self._ffprobe_path,
            timeout_seconds=self._timeout_seconds,
        )
        with self._lock:
            entry = self._put_cached_locked(key, mp4_bytes)
        return {
            "hash": key,
            "path": entry.path,
            "sizeBytes": entry.size,
            "etag": entry.etag,
            "cached": False,
            "durationSeconds": STINGER_DURATION_SECONDS,
        }

    def clear_cache(self) -> None:
        with self._lock:
            for key in list(self._entries.keys()):
                self._evict_entry_locked(key)
            self._entries.clear()
            self._total_bytes = 0

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "clips": len(self._entries),
                "bytes": self._total_bytes,
                "maxClips": self.max_clips,
                "maxBytes": self.max_bytes,
                "cacheDir": str(self.cache_dir),
            }
