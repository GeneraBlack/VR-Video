from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import re
import secrets
import shutil
import tempfile
from pathlib import Path
from typing import Any

from .branding_atlas import (
    ALL_BRANDING_SLOTS,
    MAX_SLOT_INPUT_BYTES,
    VENUE_DEFAULT_PALETTES,
    BrandingAtlasError,
    default_branding_studio_config,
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
from .models import utc_now_iso

BRAND_KIT_SCHEMA = "vrvideo-brand-kit/v1"
MAX_BRAND_KITS = 32
MAX_IMPORT_BUNDLE_BYTES = 6 * 1024 * 1024  # 6 MB ceiling for .vrbrand.json imports
MAX_KIT_NAME_LEN = 64
MAX_KIT_DESCRIPTION_LEN = 160

KIT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,47}$")
_HEX6_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_DATA_URI_IMAGE_RE = re.compile(r"^data:image/[a-z0-9.+-]+;base64,", re.IGNORECASE)


class BrandKitError(RuntimeError):
    """Raised on invalid Brand-Kit input, quota limit, or import/export failure."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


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


def _normalize_kit_color(value: str | None) -> str:
    clean = (value or "").strip()
    if not clean:
        return ""
    if not _HEX6_RE.match(clean):
        raise BrandKitError(
            "Brand color must be empty or a 6-digit hex color (e.g. #00E5FF).",
            status_code=400,
        )
    return clean.upper()


def _normalize_kit_venue(value: str | None) -> str:
    clean = (value or "default").strip().lower() or "default"
    if clean not in VENUE_DEFAULT_PALETTES:
        raise BrandKitError(
            "venueMode must be one of default, club, bar, cinema, karaoke, panel, expo.",
            status_code=400,
        )
    return clean


def _decode_slot_b64(raw_value: str) -> bytes:
    raw_b64 = re.sub(r"\s+", "", _DATA_URI_IMAGE_RE.sub("", (raw_value or "").strip()))
    if not raw_b64:
        raise BrandKitError("Invalid base64 image payload.", status_code=400)
    if len(raw_b64) > int(MAX_SLOT_INPUT_BYTES * 4 / 3) + 64:
        raise BrandKitError("Slot image exceeds the 2 MB maximum size limit.", status_code=413)
    try:
        decoded = base64.b64decode(raw_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BrandKitError("Invalid base64 image payload.", status_code=400) from exc
    if not decoded:
        raise BrandKitError("Slot image payload is empty.", status_code=400)
    if len(decoded) > MAX_SLOT_INPUT_BYTES:
        raise BrandKitError("Slot image exceeds the 2 MB maximum size limit.", status_code=413)
    return decoded


def validate_kit_id(kit_id: str) -> str:
    clean = (kit_id or "").strip().lower()
    if not KIT_ID_RE.match(clean):
        raise BrandKitError(
            "Kit ID must be 2..48 lowercase alphanumeric characters, hyphens, or underscores.",
            status_code=400,
        )
    return clean


def slugify_kit_name(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", (name or "").strip().lower()).strip("-")
    if len(base) < 2:
        base = "kit"
    base = base[:36].rstrip("-")
    if not base or not base[0].isalnum():
        base = "kit"
    return base


class DiskBrandKitStore:
    """Disk-backed Group Brand-Kit store (<= 32 kits) with atomic writes & .vrbrand.json portability.

    Directory layout under ``kits_dir`` (typically ``data_dir / "brand-kits"``):
      - ``<kits_dir>/<kit_id>/kit.json``: kit metadata, colors, venueMode, brandingStudio, versions
      - ``<kits_dir>/<kit_id>/slots/<slot>.{png|jpg}``: normalized slot images
      - ``<kits_dir>/<kit_id>/jingle.bin``: optional audio jingle (<= 1 MB)
    """

    def __init__(
        self,
        kits_dir: Path,
        *,
        max_kits: int = MAX_BRAND_KITS,
    ) -> None:
        self.kits_dir = Path(kits_dir)
        self.max_kits = max(1, min(int(max_kits), MAX_BRAND_KITS))

    def _safe_kit_dir(self, kit_id: str) -> Path | None:
        clean = (kit_id or "").strip().lower()
        if not KIT_ID_RE.match(clean):
            return None
        root = self.kits_dir.resolve()
        candidate = (self.kits_dir / clean).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            return None
        return candidate

    def _existing_kit_ids(self) -> list[str]:
        if not self.kits_dir.is_dir():
            return []
        ids: list[str] = []
        try:
            for child in self.kits_dir.iterdir():
                if not child.is_dir():
                    continue
                if KIT_ID_RE.match(child.name) and (child / "kit.json").is_file():
                    ids.append(child.name)
        except OSError:
            return []
        return sorted(ids)

    def _find_slot_file(self, kit_dir: Path, slot_key: str) -> Path | None:
        slots_dir = kit_dir / "slots"
        if not slots_dir.is_dir():
            return None
        for ext in (".png", ".jpg"):
            candidate = slots_dir / f"{slot_key}{ext}"
            if candidate.is_file():
                return candidate
        return None

    def _read_kit_slots(self, kit_dir: Path) -> dict[str, bytes]:
        found: dict[str, bytes] = {}
        for slot_key in ALL_BRANDING_SLOTS:
            path = self._find_slot_file(kit_dir, slot_key)
            if path is None:
                continue
            try:
                data = path.read_bytes()
            except OSError:
                continue
            if data:
                found[slot_key] = data
        return found

    def _write_kit_slots(self, kit_dir: Path, slots: dict[str, bytes]) -> dict[str, str]:
        slots_dir = kit_dir / "slots"
        if not slots:
            if slots_dir.exists():
                shutil.rmtree(slots_dir, ignore_errors=True)
            return {}
        slots_dir.mkdir(parents=True, exist_ok=True)
        versions: dict[str, str] = {}
        for slot_key in ALL_BRANDING_SLOTS:
            data = slots.get(slot_key)
            if not data:
                for ext in (".png", ".jpg"):
                    (slots_dir / f"{slot_key}{ext}").unlink(missing_ok=True)
                continue
            is_png = data.startswith(b"\x89PNG\r\n\x1a\n")
            ext = ".png" if is_png else ".jpg"
            other_ext = ".jpg" if is_png else ".png"
            target = slots_dir / f"{slot_key}{ext}"
            _atomic_write_bytes(target, data, prefix=f".tmp-{slot_key}-", suffix=ext)
            (slots_dir / f"{slot_key}{other_ext}").unlink(missing_ok=True)
            versions[slot_key] = hashlib.sha256(data).hexdigest()[:16]
        return versions

    def _read_kit_meta(self, kit_id: str) -> dict[str, Any] | None:
        kdir = self._safe_kit_dir(kit_id)
        if kdir is None:
            return None
        meta_path = kdir / "kit.json"
        if not meta_path.is_file():
            return None
        try:
            raw = json.loads(meta_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return None
        if not isinstance(raw, dict):
            return None

        clean_id = kit_id.strip().lower()
        name = sanitize_text(str(raw.get("name") or clean_id), MAX_KIT_NAME_LEN) or clean_id
        description = sanitize_text(str(raw.get("description") or ""), MAX_KIT_DESCRIPTION_LEN)
        try:
            venue_mode = _normalize_kit_venue(str(raw.get("venueMode") or "default"))
        except BrandKitError:
            venue_mode = "default"
        try:
            color_a = _normalize_kit_color(str(raw.get("brandColorA") or ""))
        except BrandKitError:
            color_a = ""
        try:
            color_b = _normalize_kit_color(str(raw.get("brandColorB") or ""))
        except BrandKitError:
            color_b = ""
        try:
            color_surface = _normalize_kit_color(str(raw.get("brandColorSurface") or ""))
        except BrandKitError:
            color_surface = ""

        studio = normalize_branding_studio_config(
            raw.get("brandingStudio") if isinstance(raw.get("brandingStudio"), dict) else None
        )
        fx_packed, extras_packed = pack_branding_studio(studio)

        existing_slots = self._read_kit_slots(kdir)
        raw_versions = raw.get("slotVersions") if isinstance(raw.get("slotVersions"), dict) else {}
        slot_versions = {
            slot_key: (
                str(raw_versions.get(slot_key) or "").strip()[:32]
                or hashlib.sha256(existing_slots[slot_key]).hexdigest()[:16]
            )
            for slot_key in sorted(existing_slots.keys())
        }

        jingle_path = kdir / "jingle.bin"
        has_jingle = jingle_path.is_file() and jingle_path.stat().st_size > 0
        jingle_media_type = str(raw.get("jingleMediaType") or "").strip() if has_jingle else ""
        jingle_version = str(raw.get("jingleVersion") or "").strip()[:32] if has_jingle else ""
        if has_jingle and (not jingle_media_type or not jingle_version):
            try:
                j_bytes = jingle_path.read_bytes()
                jingle_media_type = jingle_media_type or (detect_audio_magic(j_bytes) or "audio/mpeg")
                jingle_version = jingle_version or hashlib.sha256(j_bytes).hexdigest()[:16]
            except OSError:
                has_jingle = False
                jingle_media_type = ""
                jingle_version = ""

        return {
            "id": clean_id,
            "name": name,
            "description": description,
            "venueMode": venue_mode,
            "brandColorA": color_a,
            "brandColorB": color_b,
            "brandColorSurface": color_surface,
            "eventTitle": sanitize_text(str(raw.get("eventTitle") or ""), 80),
            "eventTicker": sanitize_text(str(raw.get("eventTicker") or ""), 160),
            "brandingStudio": studio,
            "brandingFxPacked": fx_packed,
            "brandingExtrasPacked": extras_packed,
            "slots": sorted(existing_slots.keys()),
            "slotVersions": slot_versions,
            "hasLogo": "logo" in existing_slots,
            "hasJingle": has_jingle,
            "jingleMediaType": jingle_media_type,
            "jingleVersion": jingle_version,
            "createdAt": str(raw.get("createdAt") or "").strip(),
            "updatedAt": str(raw.get("updatedAt") or "").strip(),
        }

    def list_kits(self) -> list[dict[str, Any]]:
        """Return compact summaries of all saved Brand-Kits sorted by updatedAt descending."""
        rows: list[dict[str, Any]] = []
        for kit_id in self._existing_kit_ids():
            meta = self._read_kit_meta(kit_id)
            if meta is None:
                continue
            rows.append(
                {
                    "id": meta["id"],
                    "name": meta["name"],
                    "description": meta["description"],
                    "venueMode": meta["venueMode"],
                    "brandColorA": meta["brandColorA"],
                    "brandColorB": meta["brandColorB"],
                    "brandColorSurface": meta["brandColorSurface"],
                    "eventTitle": meta["eventTitle"],
                    "eventTicker": meta["eventTicker"],
                    "hasLogo": meta["hasLogo"],
                    "hasJingle": meta["hasJingle"],
                    "slots": meta["slots"],
                    "slotVersions": meta["slotVersions"],
                    "createdAt": meta["createdAt"],
                    "updatedAt": meta["updatedAt"],
                }
            )
        rows.sort(key=lambda r: (r["updatedAt"], r["id"]), reverse=True)
        return rows

    def get_kit(self, kit_id: str) -> dict[str, Any] | None:
        clean = (kit_id or "").strip().lower()
        if not KIT_ID_RE.match(clean):
            return None
        return self._read_kit_meta(clean)

    def get_kit_payload(self, kit_id: str) -> dict[str, Any] | None:
        """Return full kit metadata alongside raw ``slotBytes`` and ``jingleBytes`` for room apply."""
        clean = (kit_id or "").strip().lower()
        meta = self.get_kit(clean)
        if meta is None:
            return None
        kdir = self._safe_kit_dir(clean)
        if kdir is None:
            return None
        slot_bytes = self._read_kit_slots(kdir)
        jingle_bytes: bytes | None = None
        jingle_path = kdir / "jingle.bin"
        if jingle_path.is_file():
            try:
                raw_j = jingle_path.read_bytes()
                if raw_j:
                    jingle_bytes = raw_j
            except OSError:
                jingle_bytes = None
        return {
            **meta,
            "slotBytes": slot_bytes,
            "jingleBytes": jingle_bytes,
        }

    def get_kit_slot(self, kit_id: str, slot_name: str) -> tuple[bytes, str, str] | None:
        """Return ``(data, version, media_type)`` for a Brand-Kit slot, or ``None`` if absent."""
        clean_id = (kit_id or "").strip().lower()
        slot_key = (slot_name or "").strip().lower()
        if slot_key not in ALL_BRANDING_SLOTS:
            raise BrandKitError(
                f"Unsupported branding slot '{slot_name}'.",
                status_code=404,
            )
        kdir = self._safe_kit_dir(clean_id)
        if kdir is None or not (kdir / "kit.json").is_file():
            return None
        path = self._find_slot_file(kdir, slot_key)
        if path is None:
            return None
        try:
            data = path.read_bytes()
        except OSError:
            return None
        if not data:
            return None
        meta = self._read_kit_meta(clean_id)
        version = (
            (meta["slotVersions"].get(slot_key) if meta else None)
            or hashlib.sha256(data).hexdigest()[:16]
        )
        media_type = "image/png" if data.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
        return (data, version, media_type)

    def get_kit_jingle(self, kit_id: str) -> tuple[bytes, str, str] | None:
        clean_id = (kit_id or "").strip().lower()
        kdir = self._safe_kit_dir(clean_id)
        if kdir is None or not (kdir / "kit.json").is_file():
            return None
        jingle_path = kdir / "jingle.bin"
        if not jingle_path.is_file():
            return None
        try:
            data = jingle_path.read_bytes()
        except OSError:
            return None
        if not data:
            return None
        meta = self._read_kit_meta(clean_id)
        version = (meta["jingleVersion"] if meta else "") or hashlib.sha256(data).hexdigest()[:16]
        media_type = (meta["jingleMediaType"] if meta else "") or (detect_audio_magic(data) or "audio/mpeg")
        return (data, version, media_type)

    def _allocate_kit_id(self, name: str, requested_id: str | None, *, overwrite: bool) -> str:
        existing = set(self._existing_kit_ids())
        if requested_id is not None and requested_id.strip():
            clean = validate_kit_id(requested_id)
            if clean in existing and not overwrite:
                # Generate unique non-colliding derivative
                for idx in range(2, 100):
                    cand = f"{clean[:42]}-{idx}"
                    if cand not in existing:
                        return cand
                return f"{clean[:39]}-{secrets.token_hex(4)}"
            return clean

        base = slugify_kit_name(name)
        if base not in existing:
            return base
        for idx in range(2, 100):
            cand = f"{base[:42]}-{idx}"
            if cand not in existing:
                return cand
        return f"{base[:39]}-{secrets.token_hex(4)}"

    def save_kit(
        self,
        *,
        name: str,
        description: str = "",
        kit_id: str | None = None,
        overwrite: bool = True,
        venue_mode: str | None = None,
        brand_color_a: str | None = None,
        brand_color_b: str | None = None,
        brand_color_surface: str | None = None,
        event_title: str | None = None,
        event_ticker: str | None = None,
        branding_studio: dict[str, Any] | None = None,
        slots: dict[str, bytes | str | None] | None = None,
        clear_slots: list[str] | tuple[str, ...] | set[str] | None = None,
        replace_slots: bool = False,
        jingle_bytes: bytes | str | None = None,
        clear_jingle: bool = False,
        ffmpeg_path: str | None = "auto",
        ffprobe_path: str | None = "auto",
    ) -> dict[str, Any]:
        """Create or update a persistent Brand-Kit atomically."""
        clean_name = sanitize_text(name, MAX_KIT_NAME_LEN)
        if not clean_name:
            raise BrandKitError("Brand-Kit name must not be empty.", status_code=400)
        clean_desc = sanitize_text(description, MAX_KIT_DESCRIPTION_LEN)

        target_id = self._allocate_kit_id(clean_name, kit_id, overwrite=overwrite)
        existing_ids = set(self._existing_kit_ids())
        is_new = target_id not in existing_ids
        if is_new and len(existing_ids) >= self.max_kits:
            raise BrandKitError(
                f"Maximum number of saved Brand-Kits ({self.max_kits}) reached.",
                status_code=400,
            )

        kdir = self._safe_kit_dir(target_id)
        if kdir is None:
            raise BrandKitError("Invalid Brand-Kit path.", status_code=400)

        prev_meta = self._read_kit_meta(target_id) if not is_new else None

        next_venue = (
            _normalize_kit_venue(venue_mode)
            if venue_mode is not None
            else (prev_meta["venueMode"] if prev_meta else "default")
        )
        next_color_a = (
            _normalize_kit_color(brand_color_a)
            if brand_color_a is not None
            else (prev_meta["brandColorA"] if prev_meta else "")
        )
        next_color_b = (
            _normalize_kit_color(brand_color_b)
            if brand_color_b is not None
            else (prev_meta["brandColorB"] if prev_meta else "")
        )
        next_color_surface = (
            _normalize_kit_color(brand_color_surface)
            if brand_color_surface is not None
            else (prev_meta["brandColorSurface"] if prev_meta else "")
        )
        next_title = (
            sanitize_text(event_title, 80)
            if event_title is not None
            else (prev_meta["eventTitle"] if prev_meta else "")
        )
        next_ticker = (
            sanitize_text(event_ticker, 160)
            if event_ticker is not None
            else (prev_meta["eventTicker"] if prev_meta else "")
        )

        base_studio = prev_meta["brandingStudio"] if prev_meta else default_branding_studio_config()
        next_studio = (
            normalize_branding_studio_config(branding_studio, base=base_studio)
            if branding_studio is not None
            else base_studio
        )

        clean_clear: set[str] = set()
        for raw_slot in clear_slots or ():
            s_key = str(raw_slot or "").strip().lower()
            if s_key not in ALL_BRANDING_SLOTS:
                raise BrandKitError(f"Unsupported branding slot '{raw_slot}'.", status_code=400)
            clean_clear.add(s_key)

        normalized_updates: dict[str, bytes] = {}
        for raw_key, raw_payload in (slots or {}).items():
            s_key = str(raw_key or "").strip().lower()
            if s_key not in ALL_BRANDING_SLOTS:
                raise BrandKitError(f"Unsupported branding slot '{raw_key}'.", status_code=400)
            if raw_payload is None:
                continue
            if isinstance(raw_payload, str):
                if not raw_payload.strip():
                    continue
                raw_bytes = _decode_slot_b64(raw_payload)
            elif isinstance(raw_payload, (bytes, bytearray)):
                raw_bytes = bytes(raw_payload)
                if not raw_bytes:
                    raise BrandKitError(f"Slot '{s_key}' payload must not be empty.", status_code=400)
            else:
                raise BrandKitError(f"Slot '{s_key}' payload has unsupported type.", status_code=400)
            try:
                normalized_updates[s_key] = normalize_atlas_slot_image(
                    raw_bytes,
                    s_key,
                    ffmpeg_path=ffmpeg_path,
                )
            except BrandingAtlasError as exc:
                raise BrandKitError(str(exc), status_code=exc.status_code) from exc

        validated_jingle: tuple[bytes, str] | None = None
        if jingle_bytes is not None and not clear_jingle:
            try:
                if isinstance(jingle_bytes, str):
                    if jingle_bytes.strip():
                        decoded_j = decode_base64_audio_payload(
                            jingle_bytes, max_bytes=MAX_STINGER_JINGLE_BYTES
                        )
                        j_data, j_mt, _ = validate_stinger_jingle(
                            decoded_j, ffprobe_path=ffprobe_path, ffmpeg_path=ffmpeg_path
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
                    raise BrandKitError("Audio jingle has unsupported payload type.", status_code=400)
            except BrandStingerError as exc:
                raise BrandKitError(str(exc), status_code=exc.status_code) from exc

        kdir.mkdir(parents=True, exist_ok=True)
        next_slots = {} if replace_slots else self._read_kit_slots(kdir)
        for s_key in clean_clear:
            next_slots.pop(s_key, None)
        next_slots.update(normalized_updates)
        slot_versions = self._write_kit_slots(kdir, next_slots)

        jingle_path = kdir / "jingle.bin"
        jingle_media_type = prev_meta["jingleMediaType"] if prev_meta else ""
        jingle_version = prev_meta["jingleVersion"] if prev_meta else ""
        if clear_jingle:
            jingle_path.unlink(missing_ok=True)
            jingle_media_type = ""
            jingle_version = ""
        elif validated_jingle is not None:
            j_data, j_mt = validated_jingle
            _atomic_write_bytes(jingle_path, j_data, prefix=".tmp-jingle-", suffix=".bin")
            jingle_media_type = j_mt
            jingle_version = hashlib.sha256(j_data).hexdigest()[:16]

        now = utc_now_iso()
        meta_doc = {
            "id": target_id,
            "name": clean_name,
            "description": clean_desc,
            "venueMode": next_venue,
            "brandColorA": next_color_a,
            "brandColorB": next_color_b,
            "brandColorSurface": next_color_surface,
            "eventTitle": next_title,
            "eventTicker": next_ticker,
            "brandingStudio": next_studio,
            "slotVersions": slot_versions,
            "jingleMediaType": jingle_media_type,
            "jingleVersion": jingle_version,
            "createdAt": (prev_meta["createdAt"] if prev_meta and prev_meta["createdAt"] else now),
            "updatedAt": now,
        }
        _atomic_write_json(kdir / "kit.json", meta_doc, prefix=".tmp-kit-")
        saved = self._read_kit_meta(target_id)
        if saved is None:
            raise BrandKitError("Failed to read back saved Brand-Kit.", status_code=500)
        return saved

    def delete_kit(self, kit_id: str) -> bool:
        clean = validate_kit_id(kit_id)
        kdir = self._safe_kit_dir(clean)
        if kdir is None or not kdir.exists():
            return False
        shutil.rmtree(kdir, ignore_errors=True)
        return True

    def export_kit(self, kit_id: str) -> dict[str, Any]:
        """Export a saved Brand-Kit as a portable `.vrbrand.json` bundle."""
        clean = validate_kit_id(kit_id)
        payload = self.get_kit_payload(clean)
        if payload is None:
            raise BrandKitError(f"Brand-Kit '{clean}' not found.", status_code=404)

        slots_encoded: dict[str, dict[str, str]] = {}
        for slot_key, data in sorted(payload["slotBytes"].items()):
            media_type = "image/png" if data.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
            slots_encoded[slot_key] = {
                "mediaType": media_type,
                "dataBase64": base64.b64encode(data).decode("ascii"),
            }

        jingle_encoded: dict[str, str] | None = None
        if payload["jingleBytes"]:
            jingle_encoded = {
                "mediaType": payload["jingleMediaType"] or "audio/mpeg",
                "dataBase64": base64.b64encode(payload["jingleBytes"]).decode("ascii"),
            }

        return {
            "schema": BRAND_KIT_SCHEMA,
            "exportedAt": utc_now_iso(),
            "kit": {
                "id": payload["id"],
                "name": payload["name"],
                "description": payload["description"],
                "venueMode": payload["venueMode"],
                "brandColorA": payload["brandColorA"],
                "brandColorB": payload["brandColorB"],
                "brandColorSurface": payload["brandColorSurface"],
                "eventTitle": payload["eventTitle"],
                "eventTicker": payload["eventTicker"],
                "brandingStudio": payload["brandingStudio"],
            },
            "slots": slots_encoded,
            "jingle": jingle_encoded,
        }

    def import_kit(
        self,
        bundle: dict[str, Any] | bytes | str,
        *,
        kit_id: str | None = None,
        name_override: str | None = None,
        overwrite: bool = False,
        ffmpeg_path: str | None = "auto",
        ffprobe_path: str | None = "auto",
    ) -> dict[str, Any]:
        """Strictly validate and import a portable `.vrbrand.json` bundle (<= 6 MB)."""
        if isinstance(bundle, (bytes, bytearray)):
            if len(bundle) > MAX_IMPORT_BUNDLE_BYTES:
                raise BrandKitError("Brand-Kit bundle exceeds the 6 MB maximum size limit.", status_code=413)
            try:
                parsed = json.loads(bundle.decode("utf-8-sig"))
            except (UnicodeDecodeError, ValueError) as exc:
                raise BrandKitError("Invalid JSON in Brand-Kit bundle.", status_code=400) from exc
        elif isinstance(bundle, str):
            raw_bytes = bundle.encode("utf-8")
            if len(raw_bytes) > MAX_IMPORT_BUNDLE_BYTES:
                raise BrandKitError("Brand-Kit bundle exceeds the 6 MB maximum size limit.", status_code=413)
            try:
                parsed = json.loads(bundle)
            except ValueError as exc:
                raise BrandKitError("Invalid JSON in Brand-Kit bundle.", status_code=400) from exc
        elif isinstance(bundle, dict):
            try:
                serialized = json.dumps(bundle, ensure_ascii=False).encode("utf-8")
            except (TypeError, ValueError) as exc:
                raise BrandKitError("Brand-Kit bundle is not JSON-serializable.", status_code=400) from exc
            if len(serialized) > MAX_IMPORT_BUNDLE_BYTES:
                raise BrandKitError("Brand-Kit bundle exceeds the 6 MB maximum size limit.", status_code=413)
            parsed = bundle
        else:
            raise BrandKitError("Brand-Kit bundle must be a JSON object.", status_code=400)

        if not isinstance(parsed, dict):
            raise BrandKitError("Brand-Kit bundle must be a JSON object.", status_code=400)

        schema = str(parsed.get("schema") or "").strip()
        if schema != BRAND_KIT_SCHEMA:
            raise BrandKitError(
                f"Unsupported Brand-Kit schema '{schema}'. Expected '{BRAND_KIT_SCHEMA}'.",
                status_code=400,
            )

        kit_obj = parsed.get("kit")
        if not isinstance(kit_obj, dict):
            raise BrandKitError("Brand-Kit bundle is missing a valid 'kit' object.", status_code=400)

        raw_name = name_override if (name_override is not None and name_override.strip()) else str(kit_obj.get("name") or "")
        clean_name = sanitize_text(raw_name, MAX_KIT_NAME_LEN)
        if not clean_name:
            raise BrandKitError("Imported Brand-Kit must include a non-empty name.", status_code=400)

        raw_slots = parsed.get("slots")
        if raw_slots is not None and not isinstance(raw_slots, dict):
            raise BrandKitError("Brand-Kit 'slots' field must be an object.", status_code=400)

        slot_inputs: dict[str, bytes] = {}
        for slot_key, entry in (raw_slots or {}).items():
            clean_slot = str(slot_key or "").strip().lower()
            if clean_slot not in ALL_BRANDING_SLOTS:
                raise BrandKitError(
                    f"Brand-Kit bundle contains unsupported slot '{slot_key}'.",
                    status_code=400,
                )
            if isinstance(entry, dict):
                b64_str = str(entry.get("dataBase64") or "").strip()
            elif isinstance(entry, str):
                b64_str = entry.strip()
            else:
                raise BrandKitError(
                    f"Brand-Kit slot '{clean_slot}' entry has invalid structure.",
                    status_code=400,
                )
            if not b64_str:
                continue
            slot_inputs[clean_slot] = _decode_slot_b64(b64_str)

        raw_jingle = parsed.get("jingle")
        jingle_input: bytes | None = None
        if raw_jingle is not None:
            if isinstance(raw_jingle, dict):
                jb64 = str(raw_jingle.get("dataBase64") or "").strip()
            elif isinstance(raw_jingle, str):
                jb64 = raw_jingle.strip()
            else:
                raise BrandKitError("Brand-Kit 'jingle' entry has invalid structure.", status_code=400)
            if jb64:
                try:
                    jingle_input = decode_base64_audio_payload(jb64, max_bytes=MAX_STINGER_JINGLE_BYTES)
                except BrandStingerError as exc:
                    raise BrandKitError(str(exc), status_code=exc.status_code) from exc

        requested_id = kit_id if (kit_id is not None and kit_id.strip()) else (
            str(kit_obj.get("id") or "").strip() if overwrite else None
        )
        raw_studio = kit_obj.get("brandingStudio")
        if raw_studio is not None and not isinstance(raw_studio, dict):
            raise BrandKitError("Brand-Kit 'brandingStudio' must be an object.", status_code=400)

        return self.save_kit(
            name=clean_name,
            description=str(kit_obj.get("description") or ""),
            kit_id=requested_id,
            overwrite=overwrite,
            venue_mode=str(kit_obj.get("venueMode") or "default"),
            brand_color_a=str(kit_obj.get("brandColorA") or ""),
            brand_color_b=str(kit_obj.get("brandColorB") or ""),
            brand_color_surface=str(kit_obj.get("brandColorSurface") or ""),
            event_title=str(kit_obj.get("eventTitle") or ""),
            event_ticker=str(kit_obj.get("eventTicker") or ""),
            branding_studio=normalize_branding_studio_config(raw_studio),
            slots=slot_inputs,
            replace_slots=True,
            jingle_bytes=jingle_input,
            clear_jingle=(jingle_input is None),
            ffmpeg_path=ffmpeg_path,
            ffprobe_path=ffprobe_path,
        )
