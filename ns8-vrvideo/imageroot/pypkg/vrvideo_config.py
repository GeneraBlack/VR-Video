"""Shared helpers for reading/writing VR-Video NS8 state JSON files."""
import json
import os
import tempfile
from pathlib import Path

STATE_DATA_DIR = Path.home() / ".config" / "state" / "data"
SETTINGS_FILE = STATE_DATA_DIR / "settings.json"
PLAYLISTS_FILE = STATE_DATA_DIR / "playlists.json"
SERVER_LISTS_FILE = STATE_DATA_DIR / "server-lists.json"

DEFAULT_SETTINGS = {
    "notice": "",
    "relayEnabled": True,
    "proxyMode": False,
    "maxVideoHeightPc": 1080,
    "maxVideoHeightMobile": 720,
    "streamCacheTtlSeconds": 900,
    "playlistRefreshMinutes": 30,
    "autoUpdateYtdlp": True,
    "ytdlpUpdateIntervalHours": 12,
    "allowedDomains": [],
    "blockedDomains": [],
}


def atomic_write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def read_settings() -> dict:
    if not SETTINGS_FILE.exists():
        return dict(DEFAULT_SETTINGS)
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8-sig"))
        merged = dict(DEFAULT_SETTINGS)
        merged.update(data)
        return merged
    except (OSError, ValueError):
        return dict(DEFAULT_SETTINGS)


def write_settings(data: dict) -> None:
    merged = dict(DEFAULT_SETTINGS)
    merged.update(data)
    atomic_write_json(SETTINGS_FILE, merged)


def read_playlists() -> list:
    if not PLAYLISTS_FILE.exists():
        return []
    try:
        raw = json.loads(PLAYLISTS_FILE.read_text(encoding="utf-8-sig"))
        if isinstance(raw, dict):
            return list(raw.get("playlists", []))
        if isinstance(raw, list):
            return raw
    except (OSError, ValueError):
        return []
    return []


def write_playlists(playlists: list) -> None:
    atomic_write_json(PLAYLISTS_FILE, {"playlists": playlists})


def read_server_lists() -> list:
    if not SERVER_LISTS_FILE.exists():
        return []
    try:
        raw = json.loads(SERVER_LISTS_FILE.read_text(encoding="utf-8-sig"))
        if isinstance(raw, dict):
            return list(raw.get("serverLists", []))
        if isinstance(raw, list):
            return raw
    except (OSError, ValueError):
        return []
    return []


def write_server_lists(server_lists: list) -> None:
    atomic_write_json(SERVER_LISTS_FILE, {"serverLists": server_lists})
