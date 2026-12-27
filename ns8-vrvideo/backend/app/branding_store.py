from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

from .branding_atlas import (
    ALL_BRANDING_SLOTS,
    MAX_SLOT_INPUT_BYTES,
    BrandingAtlasError,
    compose_branding_atlas,
    default_branding_studio_config,
    detect_atlas_media_type,
    normalize_atlas_slot_image,
    normalize_branding_studio_config,
    pack_branding_studio,
)
from .branding_stinger import (
    MAX_STINGER_JINGLE_BYTES,
    BrandStingerError,
    decode_base64_audio_payload,
    detect_audio_magic,
    validate_stinger_jingle,
)
from .community import sanitize_text
from .models import BrandingLayout, utc_now_iso
from .rooms import RoomError, normalize_hex_color, normalize_venue_mode

_DATA_URI_IMAGE_RE = re.compile(r"^data:image/[a-z0-9.+-]+;base64,", re.IGNORECASE)


def decode_base64_image_payload(
    raw_value: str,
    *,
    max_bytes: int = MAX_SLOT_INPUT_BYTES,
) -> bytes:
    """Decode and size-check a raw or data-URI base64 image payload (<= 2 MB)."""
    raw_b64 = re.sub(r"\s+", "", _DATA_URI_IMAGE_RE.sub("", (raw_value or "").strip()))
    if not raw_b64:
        raise BrandingAtlasError("Invalid base64 image payload.", status_code=400)
    if len(raw_b64) > int(max_bytes * 4 / 3) + 64:
        raise BrandingAtlasError("Image exceeds the 2 MB maximum size limit.", status_code=413)
    try:
        decoded = base64.b64decode(raw_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BrandingAtlasError("Invalid base64 image payload.", status_code=400) from exc
    if not decoded:
        raise BrandingAtlasError("Image payload is empty.", status_code=400)
    if len(decoded) > max_bytes:
        raise BrandingAtlasError("Image exceeds the 2 MB maximum size limit.", status_code=413)
    return decoded


def _atomic_write_bytes(target: Path, data: bytes, *, prefix: str, suffix: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix=prefix, suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _atomic_write_json(target: Path, payload: dict[str, Any], *, prefix: str) -> None:
    encoded = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    _atomic_write_bytes(target, encoded, prefix=prefix, suffix=".json")


class DiskBrandingStore:
    """Shared disk-backed branding studio persistence for Global and World Profile defaults.

    Stores:
      - ``store_dir/meta.json``: layout, venue theme metadata, v2 brandingStudio config, and slot hashes
      - ``store_dir/slots/{logo,poster,banner,partner1..3,slide1..4}.{png|jpg}``: normalized slot images
      - ``store_dir/jingle.bin``: optional stinger audio jingle (<= 1 MB)
      - ``image_path``: rendered 16:9 single poster or 2048x2048 studio atlas (JPEG or RGBA PNG)
    """

    def __init__(
        self,
        store_dir: Path,
        *,
        image_path: Path,
        allow_inherit_venue: bool = False,
    ) -> None:
        self.store_dir = store_dir
        self.meta_path = store_dir / "meta.json"
        self.slots_dir = store_dir / "slots"
        self.jingle_path = store_dir / "jingle.bin"
        self.image_path = image_path
        self.allow_inherit_venue = allow_inherit_venue
        self._image_cache_sig: tuple[int, int] | None = None
        self._image_cache_ver: str = ""
        self._image_cache_media_type: str = "image/jpeg"

    def _default_venue_mode(self) -> str:
        return "" if self.allow_inherit_venue else "default"

    def _normalize_venue(self, value: str | None) -> str:
        clean = (value or "").strip().lower()
        if not clean:
            return self._default_venue_mode()
        try:
            return normalize_venue_mode(clean)
        except RoomError as exc:
            raise BrandingAtlasError(str(exc), status_code=exc.status_code) from exc

    def _normalize_color(self, value: str | None) -> str:
        try:
            return normalize_hex_color(value)
        except RoomError as exc:
            raise BrandingAtlasError(str(exc), status_code=exc.status_code) from exc

    def _default_meta(self) -> dict[str, Any]:
        return {
            "brandingLayout": "single",
            "venueMode": self._default_venue_mode(),
            "brandColorA": "",
            "brandColorB": "",
            "brandColorSurface": "",
            "eventTitle": "",
            "eventTicker": "",
            "brandingStudio": default_branding_studio_config(),
            "hasCustomStudio": False,
            "slotVersions": {},
            "jingleMediaType": "",
            "jingleVersion": "",
            "updatedAt": "",
        }

    def _read_meta(self) -> dict[str, Any]:
        defaults = self._default_meta()
        if not self.meta_path.is_file():
            return defaults
        try:
            raw = json.loads(self.meta_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return defaults
        if not isinstance(raw, dict):
            return defaults

        raw_layout = str(raw.get("brandingLayout", "single") or "single").strip()
        layout: BrandingLayout = "atlas2048" if raw_layout == "atlas2048" else "single"

        try:
            venue_mode = self._normalize_venue(
                str(raw.get("venueMode", defaults["venueMode"]) or "")
            )
        except BrandingAtlasError:
            venue_mode = defaults["venueMode"]

        try:
            color_a = self._normalize_color(str(raw.get("brandColorA", "") or ""))
        except BrandingAtlasError:
            color_a = ""

        try:
            color_b = self._normalize_color(str(raw.get("brandColorB", "") or ""))
        except BrandingAtlasError:
            color_b = ""

        try:
            color_surface = self._normalize_color(str(raw.get("brandColorSurface", "") or ""))
        except BrandingAtlasError:
            color_surface = ""

        raw_versions = raw.get("slotVersions")
        slot_versions: dict[str, str] = {}
        if isinstance(raw_versions, dict):
            for k in ALL_BRANDING_SLOTS:
                val = raw_versions.get(k)
                if isinstance(val, str) and val.strip():
                    slot_versions[k] = val.strip()[:32]

        raw_studio = raw.get("brandingStudio")
        has_custom_studio = bool(raw.get("hasCustomStudio", False)) or isinstance(raw_studio, dict)
        studio = normalize_branding_studio_config(
            raw_studio if isinstance(raw_studio, dict) else None
        )

        return {
            "brandingLayout": layout,
            "venueMode": venue_mode,
            "brandColorA": color_a,
            "brandColorB": color_b,
            "brandColorSurface": color_surface,
            "eventTitle": sanitize_text(str(raw.get("eventTitle", "") or ""), 80),
            "eventTicker": sanitize_text(str(raw.get("eventTicker", "") or ""), 160),
            "brandingStudio": studio,
            "hasCustomStudio": has_custom_studio,
            "slotVersions": slot_versions,
            "jingleMediaType": str(raw.get("jingleMediaType", "") or "").strip(),
            "jingleVersion": str(raw.get("jingleVersion", "") or "").strip()[:32],
            "updatedAt": str(raw.get("updatedAt", "") or "").strip(),
        }

    def _find_slot_file(self, slot_key: str) -> Path | None:
        if not self.slots_dir.is_dir():
            return None
        for ext in (".png", ".jpg"):
            candidate = self.slots_dir / f"{slot_key}{ext}"
            if candidate.is_file():
                return candidate
        return None

    def _read_existing_slots(self) -> dict[str, bytes]:
        found: dict[str, bytes] = {}
        for slot_key in ALL_BRANDING_SLOTS:
            path = self._find_slot_file(slot_key)
            if path is None:
                continue
            try:
                data = path.read_bytes()
            except OSError:
                continue
            if data:
                found[slot_key] = data
        return found

    def _write_slots(self, slots: dict[str, bytes]) -> dict[str, str]:
        if not slots:
            if self.slots_dir.exists():
                shutil.rmtree(self.slots_dir, ignore_errors=True)
            return {}

        self.slots_dir.mkdir(parents=True, exist_ok=True)
        versions: dict[str, str] = {}
        for slot_key in ALL_BRANDING_SLOTS:
            data = slots.get(slot_key)
            if not data:
                for ext in (".png", ".jpg"):
                    (self.slots_dir / f"{slot_key}{ext}").unlink(missing_ok=True)
                continue
            is_png = data.startswith(b"\x89PNG\r\n\x1a\n")
            ext = ".png" if is_png else ".jpg"
            other_ext = ".jpg" if is_png else ".png"
            target = self.slots_dir / f"{slot_key}{ext}"
            _atomic_write_bytes(target, data, prefix=f".tmp-{slot_key}-", suffix=ext)
            (self.slots_dir / f"{slot_key}{other_ext}").unlink(missing_ok=True)
            versions[slot_key] = hashlib.sha256(data).hexdigest()[:16]
        return versions

    def _invalidate_image_cache(self) -> None:
        self._image_cache_sig = None
        self._image_cache_ver = ""
        self._image_cache_media_type = "image/jpeg"

    def _refresh_image_cache(self) -> tuple[bool, str, str]:
        try:
            st = self.image_path.stat()
            if not self.image_path.is_file() or st.st_size <= 0:
                self._invalidate_image_cache()
                return False, "", "image/jpeg"
            sig = (st.st_mtime_ns, st.st_size)
            if self._image_cache_sig == sig and self._image_cache_ver:
                return True, self._image_cache_ver, self._image_cache_media_type
            data = self.image_path.read_bytes()
            ver = hashlib.sha256(data).hexdigest()[:16]
            media_type = detect_atlas_media_type(data)
            self._image_cache_sig = sig
            self._image_cache_ver = ver
            self._image_cache_media_type = media_type
            return True, ver, media_type
        except OSError:
            self._invalidate_image_cache()
            return False, "", "image/jpeg"

    def get_info(self) -> tuple[bool, str]:
        """Return ``(has_image, short_sha256_version)`` for ``self.image_path``."""
        has_image, ver, _ = self._refresh_image_cache()
        return has_image, ver

    def get_media_type(self) -> str:
        """Return ``'image/png'`` or ``'image/jpeg'`` detected from ``self.image_path``."""
        _, _, media_type = self._refresh_image_cache()
        return media_type

    def get_slot(self, slot_name: str) -> tuple[bytes, str, str] | None:
        """Return ``(bytes, version, media_type)`` for a slot, or ``None`` if absent."""
        slot_key = (slot_name or "").strip().lower()
        if slot_key not in ALL_BRANDING_SLOTS:
            raise BrandingAtlasError(
                f"Branding slot must be one of: {', '.join(ALL_BRANDING_SLOTS)}.",
                status_code=404,
            )
        path = self._find_slot_file(slot_key)
        if path is None:
            return None
        try:
            data = path.read_bytes()
        except OSError:
            return None
        if not data:
            return None
        meta = self._read_meta()
        version = meta["slotVersions"].get(slot_key) or hashlib.sha256(data).hexdigest()[:16]
        media_type = "image/png" if data.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
        return (data, version, media_type)

    def get_all_slots(self) -> dict[str, bytes]:
        """Return raw bytes for all persisted branding slots."""
        return self._read_existing_slots()

    def get_jingle(self) -> tuple[bytes, str, str] | None:
        """Return ``(bytes, version, media_type)`` for optional stinger audio jingle."""
        if not self.jingle_path.is_file():
            return None
        try:
            data = self.jingle_path.read_bytes()
        except OSError:
            return None
        if not data:
            return None
        meta = self._read_meta()
        version = meta["jingleVersion"] or hashlib.sha256(data).hexdigest()[:16]
        media_type = meta["jingleMediaType"] or (detect_audio_magic(data) or "audio/mpeg")
        return (data, version, media_type)

    def save_jingle(
        self,
        raw_payload: bytes | str,
        *,
        ffprobe_path: str | None = "auto",
        ffmpeg_path: str | None = "auto",
    ) -> dict[str, Any]:
        """Validate and persist optional stinger audio jingle (<= 1 MB, <= 8 s)."""
        try:
            if isinstance(raw_payload, str):
                raw_bytes = decode_base64_audio_payload(
                    raw_payload, max_bytes=MAX_STINGER_JINGLE_BYTES
                )
            elif isinstance(raw_payload, (bytes, bytearray)):
                raw_bytes = bytes(raw_payload)
            else:
                raise BrandingAtlasError("Unsupported audio jingle payload type.", status_code=400)
            j_data, j_mt, _ = validate_stinger_jingle(
                raw_bytes, ffprobe_path=ffprobe_path, ffmpeg_path=ffmpeg_path
            )
        except BrandStingerError as exc:
            raise BrandingAtlasError(str(exc), status_code=exc.status_code) from exc

        _atomic_write_bytes(self.jingle_path, j_data, prefix=".tmp-jingle-", suffix=".bin")
        meta = self._read_meta()
        meta["jingleMediaType"] = j_mt
        meta["jingleVersion"] = hashlib.sha256(j_data).hexdigest()[:16]
        meta["updatedAt"] = utc_now_iso()
        _atomic_write_json(self.meta_path, meta, prefix=".tmp-meta-")
        return self.get_state()

    def clear_jingle(self) -> dict[str, Any]:
        """Remove persisted stinger audio jingle if present."""
        self.jingle_path.unlink(missing_ok=True)
        meta = self._read_meta()
        meta["jingleMediaType"] = ""
        meta["jingleVersion"] = ""
        meta["updatedAt"] = utc_now_iso()
        _atomic_write_json(self.meta_path, meta, prefix=".tmp-meta-")
        return self.get_state()

    def get_state(self) -> dict[str, Any]:
        """Return compact metadata, v2 studio config, packed FX/Extras, and slot status."""
        has_image, version, media_type = self._refresh_image_cache()
        meta = self._read_meta()
        existing_slots = self._read_existing_slots()
        slot_versions = {
            slot_key: (
                meta["slotVersions"].get(slot_key)
                or hashlib.sha256(existing_slots[slot_key]).hexdigest()[:16]
            )
            for slot_key in sorted(existing_slots.keys())
        }
        layout: BrandingLayout = (
            "atlas2048"
            if (has_image and meta["brandingLayout"] == "atlas2048")
            else "single"
        )
        studio = meta["brandingStudio"]
        fx_packed, extras_packed = pack_branding_studio(
            studio if meta["hasCustomStudio"] else None
        )

        has_jingle = self.jingle_path.is_file() and self.jingle_path.stat().st_size > 0
        jingle_ver = meta["jingleVersion"] if has_jingle else ""
        jingle_mt = meta["jingleMediaType"] if has_jingle else ""

        return {
            "hasIdleBranding": has_image,
            "idleBrandingVersion": version,
            "brandingLayout": layout,
            "brandingMediaType": media_type if has_image else "image/jpeg",
            "venueMode": meta["venueMode"],
            "brandColorA": meta["brandColorA"],
            "brandColorB": meta["brandColorB"],
            "brandColorSurface": meta["brandColorSurface"],
            "eventTitle": meta["eventTitle"],
            "eventTicker": meta["eventTicker"],
            "brandingFxPacked": fx_packed,
            "brandingExtrasPacked": extras_packed,
            "brandingStudio": studio,
            "hasCustomStudio": meta["hasCustomStudio"],
            "hasStingerJingle": has_jingle,
            "stingerJingleVersion": jingle_ver,
            "stingerJingleMediaType": jingle_mt,
            "slots": sorted(existing_slots.keys()),
            "slotVersions": slot_versions,
            "updatedAt": meta["updatedAt"],
        }

    def save_single_image(self, jpeg_bytes: bytes) -> str:
        """Persist a single 16:9 ``idle-branding.jpg``, clear studio slots, keep theme defaults."""
        if not jpeg_bytes:
            raise BrandingAtlasError("Image payload is empty.", status_code=400)
        _atomic_write_bytes(self.image_path, jpeg_bytes, prefix=".tmp-brand-", suffix=".jpg")
        self._invalidate_image_cache()
        if self.slots_dir.exists():
            shutil.rmtree(self.slots_dir, ignore_errors=True)
        meta = self._read_meta()
        meta["brandingLayout"] = "single"
        meta["slotVersions"] = {}
        meta["updatedAt"] = utc_now_iso()
        _atomic_write_json(self.meta_path, meta, prefix=".tmp-meta-")
        _, ver = self.get_info()
        return ver

    def save_atlas(
        self,
        *,
        slot_updates: dict[str, bytes | str | None] | None = None,
        clear_slots: list[str] | tuple[str, ...] | set[str] | None = None,
        venue_mode: str | None = None,
        brand_color_a: str | None = None,
        brand_color_b: str | None = None,
        brand_color_surface: str | None = None,
        event_title: str | None = None,
        event_ticker: str | None = None,
        branding_studio: dict[str, Any] | None = None,
        jingle_bytes: bytes | str | None = None,
        clear_jingle: bool = False,
        ffmpeg_path: str | None = "auto",
        ffprobe_path: str | None = "auto",
    ) -> dict[str, Any]:
        """Normalize uploaded slots, merge/clear slots & v2 studio, compose 2048x2048 atlas, and save state."""
        clean_clear: set[str] = set()
        for raw_slot in clear_slots or ():
            slot_key = str(raw_slot or "").strip().lower()
            if slot_key not in ALL_BRANDING_SLOTS:
                raise BrandingAtlasError(
                    f"clearSlots entries must be one of: {', '.join(ALL_BRANDING_SLOTS)}.",
                    status_code=400,
                )
            clean_clear.add(slot_key)

        normalized_updates: dict[str, bytes] = {}
        for slot_key, raw_payload in (slot_updates or {}).items():
            if slot_key not in ALL_BRANDING_SLOTS:
                raise BrandingAtlasError(
                    f"Atlas slot must be one of: {', '.join(ALL_BRANDING_SLOTS)}.",
                    status_code=400,
                )
            if raw_payload is None:
                continue
            if isinstance(raw_payload, str):
                if not raw_payload.strip():
                    continue
                raw_bytes = decode_base64_image_payload(raw_payload)
            elif isinstance(raw_payload, (bytes, bytearray)):
                raw_bytes = bytes(raw_payload)
                if not raw_bytes:
                    raise BrandingAtlasError(
                        f"Atlas slot '{slot_key}' payload must not be empty.",
                        status_code=400,
                    )
            else:
                raise BrandingAtlasError(
                    f"Atlas slot '{slot_key}' payload has unsupported type.",
                    status_code=400,
                )
            normalized_updates[slot_key] = normalize_atlas_slot_image(
                raw_bytes,
                slot_key,
                ffmpeg_path=ffmpeg_path,
            )

        validated_jingle: tuple[bytes, str] | None = None
        if jingle_bytes is not None and not clear_jingle:
            try:
                if isinstance(jingle_bytes, str):
                    if jingle_bytes.strip():
                        raw_j = decode_base64_audio_payload(
                            jingle_bytes, max_bytes=MAX_STINGER_JINGLE_BYTES
                        )
                        j_data, j_mt, _ = validate_stinger_jingle(
                            raw_j, ffprobe_path=ffprobe_path, ffmpeg_path=ffmpeg_path
                        )
                        validated_jingle = (j_data, j_mt)
                elif isinstance(jingle_bytes, (bytes, bytearray)):
                    raw_j = bytes(jingle_bytes)
                    if raw_j:
                        j_data, j_mt, _ = validate_stinger_jingle(
                            raw_j, ffprobe_path=ffprobe_path, ffmpeg_path=ffmpeg_path
                        )
                        validated_jingle = (j_data, j_mt)
                else:
                    raise BrandingAtlasError("Audio jingle payload has unsupported type.", status_code=400)
            except BrandStingerError as exc:
                raise BrandingAtlasError(str(exc), status_code=exc.status_code) from exc

        meta = self._read_meta()
        next_venue_mode = (
            self._normalize_venue(venue_mode)
            if venue_mode is not None
            else meta["venueMode"]
        )
        next_color_a = (
            self._normalize_color(brand_color_a)
            if brand_color_a is not None
            else meta["brandColorA"]
        )
        next_color_b = (
            self._normalize_color(brand_color_b)
            if brand_color_b is not None
            else meta["brandColorB"]
        )
        next_color_surface = (
            self._normalize_color(brand_color_surface)
            if brand_color_surface is not None
            else meta["brandColorSurface"]
        )
        next_title = (
            sanitize_text(event_title, 80)
            if event_title is not None
            else meta["eventTitle"]
        )
        next_ticker = (
            sanitize_text(event_ticker, 160)
            if event_ticker is not None
            else meta["eventTicker"]
        )
        next_has_custom_studio = meta["hasCustomStudio"] or (branding_studio is not None)
        next_studio = (
            normalize_branding_studio_config(branding_studio, base=meta["brandingStudio"])
            if branding_studio is not None
            else meta["brandingStudio"]
        )

        next_slots = self._read_existing_slots()
        for slot_key in clean_clear:
            next_slots.pop(slot_key, None)
        next_slots.update(normalized_updates)

        atlas_bytes = compose_branding_atlas(
            slots=next_slots,
            venue_mode=next_venue_mode or "default",
            brand_color_a=next_color_a,
            brand_color_b=next_color_b,
            brand_color_surface=next_color_surface,
            event_title=next_title,
            event_ticker=next_ticker,
            branding_studio=next_studio,
            ffmpeg_path=ffmpeg_path,
        )
        _atomic_write_bytes(self.image_path, atlas_bytes, prefix=".tmp-atlas-", suffix=".jpg")
        self._invalidate_image_cache()

        slot_versions = self._write_slots(next_slots)

        jingle_media_type = meta["jingleMediaType"]
        jingle_version = meta["jingleVersion"]
        if clear_jingle:
            self.jingle_path.unlink(missing_ok=True)
            jingle_media_type = ""
            jingle_version = ""
        elif validated_jingle is not None:
            j_data, j_mt = validated_jingle
            _atomic_write_bytes(self.jingle_path, j_data, prefix=".tmp-jingle-", suffix=".bin")
            jingle_media_type = j_mt
            jingle_version = hashlib.sha256(j_data).hexdigest()[:16]

        next_meta = {
            "brandingLayout": "atlas2048",
            "venueMode": next_venue_mode,
            "brandColorA": next_color_a,
            "brandColorB": next_color_b,
            "brandColorSurface": next_color_surface,
            "eventTitle": next_title,
            "eventTicker": next_ticker,
            "brandingStudio": next_studio,
            "hasCustomStudio": next_has_custom_studio,
            "slotVersions": slot_versions,
            "jingleMediaType": jingle_media_type,
            "jingleVersion": jingle_version,
            "updatedAt": utc_now_iso(),
        }
        _atomic_write_json(self.meta_path, next_meta, prefix=".tmp-meta-")

        state = self.get_state()
        state["sizeBytes"] = len(atlas_bytes)
        return state

    def save_meta(
        self,
        *,
        venue_mode: str | None = None,
        brand_color_a: str | None = None,
        brand_color_b: str | None = None,
        brand_color_surface: str | None = None,
        event_title: str | None = None,
        event_ticker: str | None = None,
        branding_studio: dict[str, Any] | None = None,
        ffmpeg_path: str | None = "auto",
    ) -> dict[str, Any]:
        """Update theme & studio metadata and automatically recompose atlas2048 if active or slots exist."""
        meta = self._read_meta()
        next_venue_mode = (
            self._normalize_venue(venue_mode)
            if venue_mode is not None
            else meta["venueMode"]
        )
        next_color_a = (
            self._normalize_color(brand_color_a)
            if brand_color_a is not None
            else meta["brandColorA"]
        )
        next_color_b = (
            self._normalize_color(brand_color_b)
            if brand_color_b is not None
            else meta["brandColorB"]
        )
        next_color_surface = (
            self._normalize_color(brand_color_surface)
            if brand_color_surface is not None
            else meta["brandColorSurface"]
        )
        next_title = (
            sanitize_text(event_title, 80)
            if event_title is not None
            else meta["eventTitle"]
        )
        next_ticker = (
            sanitize_text(event_ticker, 160)
            if event_ticker is not None
            else meta["eventTicker"]
        )
        next_has_custom_studio = meta["hasCustomStudio"] or (branding_studio is not None)
        next_studio = (
            normalize_branding_studio_config(branding_studio, base=meta["brandingStudio"])
            if branding_studio is not None
            else meta["brandingStudio"]
        )

        existing_slots = self._read_existing_slots()
        has_image, _ = self.get_info()
        should_recompose = (
            (meta["brandingLayout"] == "atlas2048" and has_image)
            or bool(existing_slots)
        )

        slot_versions = dict(meta["slotVersions"])
        next_layout: BrandingLayout = meta["brandingLayout"]
        if should_recompose:
            atlas_bytes = compose_branding_atlas(
                slots=existing_slots,
                venue_mode=next_venue_mode or "default",
                brand_color_a=next_color_a,
                brand_color_b=next_color_b,
                brand_color_surface=next_color_surface,
                event_title=next_title,
                event_ticker=next_ticker,
                branding_studio=next_studio,
                ffmpeg_path=ffmpeg_path,
            )
            _atomic_write_bytes(self.image_path, atlas_bytes, prefix=".tmp-atlas-", suffix=".jpg")
            self._invalidate_image_cache()
            slot_versions = {
                k: hashlib.sha256(v).hexdigest()[:16] for k, v in existing_slots.items()
            }
            next_layout = "atlas2048"

        next_meta = {
            "brandingLayout": next_layout,
            "venueMode": next_venue_mode,
            "brandColorA": next_color_a,
            "brandColorB": next_color_b,
            "brandColorSurface": next_color_surface,
            "eventTitle": next_title,
            "eventTicker": next_ticker,
            "brandingStudio": next_studio,
            "hasCustomStudio": next_has_custom_studio,
            "slotVersions": slot_versions,
            "jingleMediaType": meta["jingleMediaType"],
            "jingleVersion": meta["jingleVersion"],
            "updatedAt": utc_now_iso(),
        }
        _atomic_write_json(self.meta_path, next_meta, prefix=".tmp-meta-")
        return self.get_state()

    def clear_all(self, *, keep_theme: bool = False) -> dict[str, Any]:
        """Remove ``idle-branding.jpg`` and ``slots/``, resetting ``meta.json`` (and jingle if full reset)."""
        try:
            self.image_path.unlink(missing_ok=True)
        except OSError:
            pass
        self._invalidate_image_cache()
        if self.slots_dir.exists():
            shutil.rmtree(self.slots_dir, ignore_errors=True)

        if keep_theme:
            meta = self._read_meta()
            meta["brandingLayout"] = "single"
            meta["slotVersions"] = {}
            meta["updatedAt"] = utc_now_iso()
        else:
            self.jingle_path.unlink(missing_ok=True)
            meta = self._default_meta()
            meta["updatedAt"] = utc_now_iso()
        _atomic_write_json(self.meta_path, meta, prefix=".tmp-meta-")
        return self.get_state()
