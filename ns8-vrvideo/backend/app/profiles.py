from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator

from . import MAX_WORLD_PROFILES
from .community import sanitize_text
from .models import utc_now_iso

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
        self._branding_cache: dict[str, tuple[tuple[int, int], str]] = {}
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

    def get_branding_path(self, slug: str) -> Path | None:
        clean = (slug or "").strip().lower()
        pdir = self._safe_profile_dir(clean)
        if pdir is None:
            return None
        return pdir / "idle-branding.jpg"

    def get_branding_info(self, slug: str) -> tuple[bool, str]:
        clean = (slug or "").strip().lower()
        path = self.get_branding_path(clean)
        if path is None:
            return False, ""
        try:
            st = path.stat()
            if not path.is_file() or st.st_size <= 0:
                self._branding_cache.pop(clean, None)
                return False, ""
            sig = (st.st_mtime_ns, st.st_size)
            cached = self._branding_cache.get(clean)
            if cached is not None and cached[0] == sig and cached[1]:
                return True, cached[1]
            ver = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
            self._branding_cache[clean] = (sig, ver)
            return True, ver
        except OSError:
            self._branding_cache.pop(clean, None)
            return False, ""

    def _format_profile(self, prof: WorldProfile) -> dict[str, Any]:
        has_b, b_ver = self.get_branding_info(prof.slug)
        return {
            **prof.model_dump(mode="json"),
            "hasIdleBranding": has_b,
            "idleBrandingVersion": b_ver,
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
        self._branding_cache.pop(clean, None)
        self._save()
        pdir = self._safe_profile_dir(clean)
        if pdir is not None and pdir.exists():
            shutil.rmtree(pdir, ignore_errors=True)
        return True

    def save_branding_bytes(self, slug: str, jpeg_bytes: bytes) -> str:
        clean = validate_profile_slug(slug)
        if clean not in self._profiles:
            raise ProfileError(f"World profile '{clean}' not found.", status_code=404)
        pdir = self._safe_profile_dir(clean)
        if pdir is None:
            raise ProfileError("Invalid profile path.", status_code=400)
        pdir.mkdir(parents=True, exist_ok=True)
        target = pdir / "idle-branding.jpg"
        fd, tmp_name = tempfile.mkstemp(dir=str(pdir), prefix=".tmp-pbrand-", suffix=".jpg")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(jpeg_bytes)
            os.replace(tmp_name, target)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
        self._branding_cache.pop(clean, None)
        _, ver = self.get_branding_info(clean)
        return ver

    def delete_branding(self, slug: str) -> None:
        clean = validate_profile_slug(slug)
        if clean not in self._profiles:
            raise ProfileError(f"World profile '{clean}' not found.", status_code=404)
        path = self.get_branding_path(clean)
        if path is not None:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        self._branding_cache.pop(clean, None)
