from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from .models import CommunitySubmission, PlaylistSourceConfig, ServerListSourceConfig, ServerSettings


class StateStore:
    """File-backed state store watched by mtime for live NS8 Cockpit updates."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.settings_path = self.data_dir / "settings.json"
        self.playlists_path = self.data_dir / "playlists.json"
        self.server_lists_path = self.data_dir / "server-lists.json"
        self.community_path = self.data_dir / "community.json"
        self.slot_map_path = self.data_dir / "slot-map.json"
        self.revision_path = self.data_dir / "catalog-revision.json"
        self.server_lists_revision_path = self.data_dir / "server-lists-revision.json"
        self._last_mtimes: dict[Path, float] = {}

    def ensure_dir(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _safe_exists(path: Path) -> bool:
        try:
            return path.exists()
        except OSError:
            return False

    def load_settings(self) -> ServerSettings:
        if not self._safe_exists(self.settings_path):
            return ServerSettings()
        try:
            raw = json.loads(self.settings_path.read_text(encoding="utf-8-sig"))
            return ServerSettings.model_validate(raw)
        except Exception:
            return ServerSettings()

    def save_settings(self, settings: ServerSettings) -> None:
        self._atomic_write_json(self.settings_path, settings.model_dump(mode="json"))

    def load_playlist_sources(self) -> list[PlaylistSourceConfig]:
        if not self._safe_exists(self.playlists_path):
            return []
        try:
            raw = json.loads(self.playlists_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return []
        if isinstance(raw, dict):
            raw = raw.get("playlists", [])
        if not isinstance(raw, list):
            return []
        valid: list[PlaylistSourceConfig] = []
        for item in raw:
            try:
                valid.append(PlaylistSourceConfig.model_validate(item))
            except Exception:
                continue
        return valid

    def load_catalog_revision(self) -> int:
        if not self._safe_exists(self.revision_path):
            return 0
        try:
            raw = json.loads(self.revision_path.read_text(encoding="utf-8"))
            rev = int(raw.get("revision", 0))
            return rev if rev >= 0 else 0
        except (OSError, ValueError, TypeError, AttributeError):
            return 0

    def save_catalog_revision(self, revision: int) -> None:
        self._atomic_write_json(self.revision_path, {"revision": max(0, int(revision))})

    def save_playlist_sources(self, playlists: list[PlaylistSourceConfig]) -> None:
        payload = {"playlists": [p.model_dump(mode="json") for p in playlists]}
        self._atomic_write_json(self.playlists_path, payload)

    def load_server_list_sources(self) -> list[ServerListSourceConfig]:
        if not self._safe_exists(self.server_lists_path):
            return []
        try:
            raw = json.loads(self.server_lists_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return []
        if isinstance(raw, dict):
            raw = raw.get("serverLists", [])
        if not isinstance(raw, list):
            return []
        valid: list[ServerListSourceConfig] = []
        for item in raw:
            try:
                valid.append(ServerListSourceConfig.model_validate(item))
            except Exception:
                continue
        return valid

    def save_server_list_sources(self, server_lists: list[ServerListSourceConfig]) -> None:
        payload = {"serverLists": [s.model_dump(mode="json") for s in server_lists]}
        self._atomic_write_json(self.server_lists_path, payload)

    def load_server_lists_revision(self) -> int:
        if not self._safe_exists(self.server_lists_revision_path):
            return 0
        try:
            raw = json.loads(self.server_lists_revision_path.read_text(encoding="utf-8"))
            rev = int(raw.get("revision", 0))
            return rev if rev >= 0 else 0
        except (OSError, ValueError, TypeError, AttributeError):
            return 0

    def save_server_lists_revision(self, revision: int) -> None:
        self._atomic_write_json(self.server_lists_revision_path, {"revision": max(0, int(revision))})

    def load_community_entries(self) -> list[CommunitySubmission]:
        if not self._safe_exists(self.community_path):
            return []
        try:
            raw = json.loads(self.community_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return []
        if isinstance(raw, dict):
            raw = raw.get("entries", [])
        if not isinstance(raw, list):
            return []
        valid: list[CommunitySubmission] = []
        for item in raw:
            try:
                valid.append(CommunitySubmission.model_validate(item))
            except Exception:
                continue
        return valid

    def save_community_entries(self, entries: list[CommunitySubmission]) -> None:
        payload = {"entries": [e.model_dump(mode="json") for e in entries]}
        self._atomic_write_json(self.community_path, payload)

    def load_slot_assignments(self) -> dict[str, int]:
        """Persisted mapping of canonical sourceUrl -> slot index for slot stability."""
        if not self._safe_exists(self.slot_map_path):
            return {}
        try:
            raw = json.loads(self.slot_map_path.read_text(encoding="utf-8"))
            return {
                str(k): int(v)
                for k, v in raw.items()
                if isinstance(v, int) and 0 <= v <= 255
            }
        except (ValueError, TypeError, OSError):
            return {}

    def save_slot_assignments(self, assignments: dict[str, int]) -> None:
        self._atomic_write_json(self.slot_map_path, assignments)

    def has_config_changed(self) -> bool:
        changed = False
        for path in (self.settings_path, self.playlists_path, self.server_lists_path, self.community_path):
            try:
                mtime = path.stat().st_mtime if path.exists() else 0.0
            except OSError:
                mtime = 0.0
            if self._last_mtimes.get(path) != mtime:
                self._last_mtimes[path] = mtime
                changed = True
        return changed

    @staticmethod
    def _atomic_write_json(path: Path, data: object) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(data, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
            os.replace(tmp_name, path)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
