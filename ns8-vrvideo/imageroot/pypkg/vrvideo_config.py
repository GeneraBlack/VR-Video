"""Shared helpers for reading/writing VR-Video NS8 state JSON files."""
import hashlib
import json
import os
import secrets
import tempfile
from pathlib import Path

STATE_DATA_DIR = Path.home() / ".config" / "state" / "data"
SETTINGS_FILE = STATE_DATA_DIR / "settings.json"
PLAYLISTS_FILE = STATE_DATA_DIR / "playlists.json"
SERVER_LISTS_FILE = STATE_DATA_DIR / "server-lists.json"
COMMUNITY_FILE = STATE_DATA_DIR / "community.json"
IDLE_BRANDING_FILE = STATE_DATA_DIR / "idle-branding.jpg"
YTDLP_COOKIES_FILE = STATE_DATA_DIR / "ytdlp-cookies.txt"
PBKDF2_ITERATIONS = 210_000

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
    "communityEnabled": True,
    "communityPlaylistTitle": "Community (Global)",
    "communityMaxEntries": 0,
    "communityRateLimitPerHour": 10,
    "communityBurstLimitPerMinute": 5,
    "communityGlobalRateLimitPerHour": 120,
    "communityPasscodeHash": "",
    "enableSubtitles": True,
    "enableSponsorBlock": False,
    "enableMobileTranscode": False,
    "maxConcurrentTranscodes": 2,
    "preferredAudioLang": "auto",
    "enablePublicSearch": True,
    "enableWebRemoteRooms": True,
    "abandonedRoomClearMinutes": 15,
    "enableRoomBranding": True,
    "roomBrandingRequirePin": False,
    "enableSpotifyBridge": True,
    "enableKaraokeLyrics": True,
    "twitchPreferMasterHls": False,
    "enableRadioDirectory": True,
    "enableVocalReduction": False,
    "enableLiveIngest": True,
    "enableAudioDsp": False,
    "enableAutoLoudnessNorm": False,
    "enableAutoDj": False,
    "autoDjDefaultUrl": "",
    "autoDjDefaultTitle": "24/7 Auto-DJ",
    "ytdlpPoTokenProviderUrl": "",
    "ytdlpProxyUrl": "",
    "discordWebhookUrl": "",
    "discordNotifyEvents": True,
    "discordNotifyCommunity": False,
    "discordNotifyAlerts": True,
}


def hash_community_passcode(passcode: str) -> str:
    raw = str(passcode or "").strip()
    if not raw:
        return ""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", raw.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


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


def read_community_entries() -> list:
    if not COMMUNITY_FILE.exists():
        return []
    try:
        raw = json.loads(COMMUNITY_FILE.read_text(encoding="utf-8-sig"))
        if isinstance(raw, dict):
            return list(raw.get("entries", []))
        if isinstance(raw, list):
            return raw
    except (OSError, ValueError):
        return []
    return []


def write_community_entries(entries: list) -> None:
    atomic_write_json(COMMUNITY_FILE, {"entries": entries})
