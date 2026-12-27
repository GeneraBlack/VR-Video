from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator

from . import MAX_WORLD_PROFILES
from .branding_atlas import (
    BRANDING_EXTRAS_DEFAULT,
    BRANDING_FX_DEFAULT,
    default_branding_studio_config,
)
from .branding_store import DiskBrandingStore
from .community import sanitize_text
from .models import (
    DEFAULT_SCENE_LAYER_LABELS,
    MAX_SCENE_LAYERS,
    normalize_scene_layer_labels,
    utc_now_iso,
)
from .moderation_store import (
    _UNSET,
    DiskModerationStore,
    ModerationError,
    resolve_effective_moderation,
)

PROFILE_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,31}$")


class ProfileError(RuntimeError):
    """Raised on invalid multi-tenant world profile input or limits."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def validate_profile_slug(slug: str) -> str:
    clean = (slug or "").strip().lower()
    if not PROFILE_SLUG_RE.match(clean):
        raise ProfileError(
            "Profile slug must be 2..32 lowercase alphanumeric characters or hyphens (starting with a-z or 0-9).",
            status_code=400,
        )
    return clean


class WorldProfile(BaseModel):
    slug: str
    name: str = Field(min_length=1, max_length=120)
    notice: str = Field(default="", max_length=240)
    defaultServerListId: str = Field(default="", max_length=64)
    autoDjUrl: str = Field(default="", max_length=2048)
    sceneLayerLabels: list[str] = Field(default_factory=list)
    updatedAt: str = Field(default_factory=utc_now_iso)

    @field_validator("slug", mode="before")
    @classmethod
    def _val_slug(cls, value: Any) -> str:
        clean = str(value or "").strip().lower()
        if not PROFILE_SLUG_RE.match(clean):
            raise ValueError("Invalid world profile slug.")
        return clean

    @field_validator("name", mode="before")
    @classmethod
    def _val_name(cls, value: Any) -> str:
        clean = sanitize_text(str(value or ""), 120)
        if not clean:
            raise ValueError("Profile name must not be empty.")
        return clean

    @field_validator("notice", mode="before")
    @classmethod
    def _val_notice(cls, value: Any) -> str:
        return sanitize_text(str(value or ""), 240)

    @field_validator("defaultServerListId", mode="before")
    @classmethod
    def _val_list_id(cls, value: Any) -> str:
        return sanitize_text(str(value or ""), 64)

    @field_validator("autoDjUrl", mode="before")
    @classmethod
    def _val_autodj(cls, value: Any) -> str:
        raw = str(value or "").strip()[:2048]
        if raw and not raw.lower().startswith(("http://", "https://")):
            raise ValueError("autoDjUrl must use http:// or https:// scheme.")
        return raw

    @field_validator("sceneLayerLabels", mode="before")
    @classmethod
    def _val_scene_layer_labels(cls, value: Any) -> list[str]:
        return normalize_scene_layer_labels(value, fallback_to_defaults=False)


class WorldProfileManager:
    """Manages up to 16 multi-tenant VRChat World Profiles and per-profile idle branding posters."""

    def __init__(
        self,
        data_dir: Path,
        *,
        max_profiles: int = MAX_WORLD_PROFILES,
    ) -> None:
        self.data_dir = data_dir
        self.profiles_path = self.data_dir / "world-profiles.json"
        self.profiles_dir = self.data_dir / "profiles"
        self.max_profiles = max(1, min(int(max_profiles), MAX_WORLD_PROFILES))
        self._profiles: dict[str, WorldProfile] = {}
        self._branding_stores: dict[str, DiskBrandingStore] = {}
        self._moderation_stores: dict[str, DiskModerationStore] = {}
        self.load()

    def load(self) -> None:
        self._profiles.clear()
        if not self.profiles_path.exists():
            return
        try:
            raw = json.loads(self.profiles_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return
        raw_list = raw.get("profiles", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
        if not isinstance(raw_list, list):
            return
        for item in raw_list:
            if len(self._profiles) >= self.max_profiles:
                break
            try:
                prof = WorldProfile.model_validate(item)
            except Exception:
                continue
            self._profiles[prof.slug] = prof

    def _save(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "profiles": [p.model_dump(mode="json") for p in self._profiles.values()],
        }
        fd, tmp_name = tempfile.mkstemp(dir=str(self.data_dir), prefix=".tmp-profiles-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
            os.replace(tmp_name, self.profiles_path)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

    def _safe_profile_dir(self, slug: str) -> Path | None:
        if not PROFILE_SLUG_RE.match(slug):
            return None
        root = self.profiles_dir.resolve()
        candidate = (self.profiles_dir / slug).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            return None
        return candidate

    def _get_or_create_branding_store(self, clean_slug: str) -> DiskBrandingStore | None:
        pdir = self._safe_profile_dir(clean_slug)
        if pdir is None:
            return None
        store = self._branding_stores.get(clean_slug)
        if store is None:
            store = DiskBrandingStore(
                pdir / "branding",
                image_path=pdir / "idle-branding.jpg",
                allow_inherit_venue=True,
            )
            self._branding_stores[clean_slug] = store
        return store

    def _require_branding_store(self, slug: str) -> DiskBrandingStore:
        clean = validate_profile_slug(slug)
        if clean not in self._profiles:
            raise ProfileError(f"World profile '{clean}' not found.", status_code=404)
        store = self._get_or_create_branding_store(clean)
        if store is None:
            raise ProfileError("Invalid profile path.", status_code=400)
        return store

    def _get_or_create_moderation_store(self, clean_slug: str) -> DiskModerationStore | None:
        pdir = self._safe_profile_dir(clean_slug)
        if pdir is None:
            return None
        store = self._moderation_stores.get(clean_slug)
        if store is None:
            store = DiskModerationStore(
                pdir / "moderation.json",
                is_profile=True,
                default_salt_prefix=f"vrv_{clean_slug[:8]}",
            )
            self._moderation_stores[clean_slug] = store
        return store

    def _require_moderation_store(self, slug: str) -> DiskModerationStore:
        clean = validate_profile_slug(slug)
        if clean not in self._profiles:
            raise ProfileError(f"World profile '{clean}' not found.", status_code=404)
        store = self._get_or_create_moderation_store(clean)
        if store is None:
            raise ProfileError("Invalid profile path.", status_code=400)
        return store

    def get_moderation_state(self, slug: str) -> dict[str, Any]:
        return self._require_moderation_store(slug).get_admin_state()

    def save_moderation(
        self,
        slug: str,
        *,
        inherit_global: bool | None = None,
        match_mode: Any = _UNSET,
        hash_salt: Any = _UNSET,
        policy: dict[str, Any] | None = None,
        lead_staff: Any = _UNSET,
        staff: Any = _UNSET,
        vip_auto_approve: Any = _UNSET,
        blocked_users: Any = _UNSET,
    ) -> dict[str, Any]:
        store = self._require_moderation_store(slug)
        try:
            return store.save(
                inherit_global=inherit_global,
                match_mode=match_mode,
                hash_salt=hash_salt,
                policy=policy,
                lead_staff=lead_staff,
                staff=staff,
                vip_auto_approve=vip_auto_approve,
                blocked_users=blocked_users,
            )
        except ModerationError as exc:
            raise ProfileError(str(exc), status_code=exc.status_code) from exc

    def clear_moderation(self, slug: str) -> dict[str, Any]:
        return self._require_moderation_store(slug).clear()

    def get_effective_moderation_bundle(
        self,
        slug: str,
        global_store: DiskModerationStore,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        clean = validate_profile_slug(slug)
        store = self._require_moderation_store(clean)
        return resolve_effective_moderation(global_store, store, profile_slug=clean)

    def get_branding_path(self, slug: str) -> Path | None:
        clean = (slug or "").strip().lower()
        pdir = self._safe_profile_dir(clean)
        if pdir is None:
            return None
        return pdir / "idle-branding.jpg"

    def get_branding_info(self, slug: str) -> tuple[bool, str]:
        clean = (slug or "").strip().lower()
        store = self._get_or_create_branding_store(clean)
        if store is None:
            return False, ""
        return store.get_info()

    def get_branding_state(self, slug: str) -> dict[str, Any]:
        return self._require_branding_store(slug).get_state()

    def get_branding_slot(self, slug: str, slot: str) -> tuple[bytes, str, str] | None:
        return self._require_branding_store(slug).get_slot(slot)

    def get_branding_jingle(self, slug: str) -> tuple[bytes, str, str] | None:
        return self._require_branding_store(slug).get_jingle()

    def save_branding_jingle(
        self,
        slug: str,
        raw_payload: bytes | str,
        *,
        ffprobe_path: str | None = "auto",
        ffmpeg_path: str | None = "auto",
    ) -> dict[str, Any]:
        return self._require_branding_store(slug).save_jingle(
            raw_payload,
            ffprobe_path=ffprobe_path,
            ffmpeg_path=ffmpeg_path,
        )

    def clear_branding_jingle(self, slug: str) -> dict[str, Any]:
        return self._require_branding_store(slug).clear_jingle()

    def get_effective_scene_layer_labels(
        self,
        slug: str,
        global_labels: list[str] | None = None,
    ) -> list[str]:
        """Resolve 8 positional scene-layer labels with profile -> global -> default fallback."""
        prof = self.get_profile(slug)
        p_labels = prof.sceneLayerLabels if prof is not None else []
        g_labels = normalize_scene_layer_labels(global_labels, fallback_to_defaults=True)
        resolved: list[str] = []
        for idx in range(MAX_SCENE_LAYERS):
            p_val = p_labels[idx] if idx < len(p_labels) else ""
            g_val = g_labels[idx] if idx < len(g_labels) else ""
            d_val = DEFAULT_SCENE_LAYER_LABELS[idx] if idx < len(DEFAULT_SCENE_LAYER_LABELS) else f"Layer {idx + 1}"
            resolved.append(p_val or g_val or d_val)
        return resolved

    def get_effective_branding_bundle(
        self,
        slug: str,
        global_store: DiskBrandingStore,
        *,
        global_scene_layer_labels: list[str] | None = None,
    ) -> dict[str, Any]:
        """Resolve effective idle branding & v2 theme/studio fields with field-level Global fallback."""
        store = self._require_branding_store(slug)
        p_state = store.get_state()
        g_state = global_store.get_state()
        if p_state["hasIdleBranding"]:
            has_branding = True
            branding_version = p_state["idleBrandingVersion"]
            branding_layout = p_state["brandingLayout"]
            branding_media_type = p_state["brandingMediaType"]
            image_path: Path | None = store.image_path
            image_from_profile = True
        else:
            has_branding = g_state["hasIdleBranding"]
            branding_version = g_state["idleBrandingVersion"]
            branding_layout = g_state["brandingLayout"]
            branding_media_type = g_state["brandingMediaType"]
            image_path = global_store.image_path if g_state["hasIdleBranding"] else None
            image_from_profile = False

        use_profile_studio = bool(p_state.get("hasCustomStudio")) or bool(p_state["hasIdleBranding"])
        eff_fx_packed = (
            p_state["brandingFxPacked"] if use_profile_studio else g_state["brandingFxPacked"]
        )
        eff_extras_packed = (
            p_state["brandingExtrasPacked"] if use_profile_studio else g_state["brandingExtrasPacked"]
        )
        eff_studio = (
            p_state["brandingStudio"] if use_profile_studio else g_state["brandingStudio"]
        )

        return {
            "hasIdleBranding": has_branding,
            "idleBrandingVersion": branding_version,
            "idleBrandingLayout": branding_layout,
            "idleBrandingMediaType": branding_media_type,
            "imagePath": image_path,
            "imageFromProfile": image_from_profile,
            "defaultVenueMode": p_state["venueMode"] or g_state["venueMode"] or "default",
            "defaultBrandColorA": p_state["brandColorA"] or g_state["brandColorA"],
            "defaultBrandColorB": p_state["brandColorB"] or g_state["brandColorB"],
            "defaultBrandColorSurface": p_state["brandColorSurface"] or g_state["brandColorSurface"],
            "defaultEventTitle": p_state["eventTitle"] or g_state["eventTitle"],
            "defaultEventTicker": p_state["eventTicker"] or g_state["eventTicker"],
            "defaultBrandingFxPacked": eff_fx_packed,
            "defaultBrandingExtrasPacked": eff_extras_packed,
            "defaultBrandingStudio": eff_studio,
            "hasStingerJingle": bool(p_state["hasStingerJingle"] or g_state["hasStingerJingle"]),
            "sceneLayerLabels": self.get_effective_scene_layer_labels(
                slug, global_labels=global_scene_layer_labels
            ),
        }

    def _format_profile(self, prof: WorldProfile) -> dict[str, Any]:
        store = self._get_or_create_branding_store(prof.slug)
        if store is not None:
            state = store.get_state()
        else:
            state = {
                "hasIdleBranding": False,
                "idleBrandingVersion": "",
                "brandingLayout": "single",
                "brandingMediaType": "image/jpeg",
                "venueMode": "",
                "brandColorA": "",
                "brandColorB": "",
                "brandColorSurface": "",
                "eventTitle": "",
                "eventTicker": "",
                "brandingFxPacked": BRANDING_FX_DEFAULT,
                "brandingExtrasPacked": BRANDING_EXTRAS_DEFAULT,
                "brandingStudio": default_branding_studio_config(),
                "hasStingerJingle": False,
                "slots": [],
                "slotVersions": {},
            }
        mod_store = self._get_or_create_moderation_store(prof.slug)
        mod_state = mod_store.get_admin_state() if mod_store is not None else None
        return {
            **prof.model_dump(mode="json"),
            "hasIdleBranding": state["hasIdleBranding"],
            "idleBrandingVersion": state["idleBrandingVersion"],
            "idleBrandingLayout": state["brandingLayout"],
            "brandingMediaType": state["brandingMediaType"],
            "venueMode": state["venueMode"],
            "brandColorA": state["brandColorA"],
            "brandColorB": state["brandColorB"],
            "brandColorSurface": state["brandColorSurface"],
            "eventTitle": state["eventTitle"],
            "eventTicker": state["eventTicker"],
            "brandingFxPacked": state["brandingFxPacked"],
            "brandingExtrasPacked": state["brandingExtrasPacked"],
            "brandingStudio": state["brandingStudio"],
            "hasStingerJingle": state["hasStingerJingle"],
            "brandingSlots": state["slots"],
            "slotVersions": state["slotVersions"],
            "moderation": mod_state,
        }

    def list_profiles(self) -> list[dict[str, Any]]:
        out = [self._format_profile(p) for p in self._profiles.values()]
        out.sort(key=lambda p: p["slug"])
        return out

    def get_profile(self, slug: str) -> WorldProfile | None:
        clean = (slug or "").strip().lower()
        if not PROFILE_SLUG_RE.match(clean):
            return None
        return self._profiles.get(clean)

    def upsert_profile(self, profile: WorldProfile) -> dict[str, Any]:
        clean_slug = validate_profile_slug(profile.slug)
        if clean_slug not in self._profiles and len(self._profiles) >= self.max_profiles:
            raise ProfileError(
                f"Maximum number of world profiles ({self.max_profiles}) reached.",
                status_code=400,
            )
        updated = profile.model_copy(update={"slug": clean_slug, "updatedAt": utc_now_iso()})
        self._profiles[clean_slug] = updated
        self._save()
        return self._format_profile(updated)

    def delete_profile(self, slug: str) -> bool:
        clean = validate_profile_slug(slug)
        if clean not in self._profiles:
            return False
        self._profiles.pop(clean, None)
        self._branding_stores.pop(clean, None)
        self._moderation_stores.pop(clean, None)
        self._save()
        pdir = self._safe_profile_dir(clean)
        if pdir is not None and pdir.exists():
            shutil.rmtree(pdir, ignore_errors=True)
        return True

    def save_branding_bytes(self, slug: str, jpeg_bytes: bytes) -> str:
        return self._require_branding_store(slug).save_single_image(jpeg_bytes)

    def save_branding_atlas(
        self,
        slug: str,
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
        return self._require_branding_store(slug).save_atlas(
            slot_updates=slot_updates,
            clear_slots=clear_slots,
            venue_mode=venue_mode,
            brand_color_a=brand_color_a,
            brand_color_b=brand_color_b,
            brand_color_surface=brand_color_surface,
            event_title=event_title,
            event_ticker=event_ticker,
            branding_studio=branding_studio,
            jingle_bytes=jingle_bytes,
            clear_jingle=clear_jingle,
            ffmpeg_path=ffmpeg_path,
            ffprobe_path=ffprobe_path,
        )

    def save_branding_meta(
        self,
        slug: str,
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
        return self._require_branding_store(slug).save_meta(
            venue_mode=venue_mode,
            brand_color_a=brand_color_a,
            brand_color_b=brand_color_b,
            brand_color_surface=brand_color_surface,
            event_title=event_title,
            event_ticker=event_ticker,
            branding_studio=branding_studio,
            ffmpeg_path=ffmpeg_path,
        )

    def delete_branding(self, slug: str) -> dict[str, Any]:
        return self._require_branding_store(slug).clear_all(keep_theme=False)
