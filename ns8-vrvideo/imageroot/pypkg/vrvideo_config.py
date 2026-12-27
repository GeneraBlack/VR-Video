"""Shared helpers for reading/writing VR-Video NS8 state JSON files."""
from __future__ import annotations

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
    "maintenanceActive": False,
    "maintenanceMessage": (
        "Scheduled maintenance: VR-Video backend is updating (~2-5 min brief interruption). "
        "Currently playing videos continue; new links will work again shortly."
    ),
    "maintenanceStartedAtUnix": 0.0,
    "maintenanceExpiresAtUnix": 0.0,
    "maintenanceAutoClearOnUpdate": True,
    "maintenanceAutoExpireMinutes": 30,
    "relayEnabled": True,
    "proxyMode": False,
    "enableCrossPlatformPrewarm": True,
    "maxVideoHeightPc": 1080,
    "maxVideoHeightMobile": 720,
    "streamCacheTtlSeconds": 900,
    "playlistRefreshMinutes": 120,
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
    "enableRoomBrandKits": True,
    "enableBrandStinger": True,
    "defaultSceneLayerLabels": [],
    "requirePinForHostControls": False,
    "enableAudienceReactions": True,
    "enableSpotifyBridge": True,
    "enableKaraokeLyrics": True,
    "twitchPreferMasterHls": False,
    "enableRadioDirectory": True,
    "publishRadioCatalog": True,
    "radioCatalogTitle": "Web Radio (24/7)",
    "radioCatalogMaxItems": 24,
    "radioCustomStations": [],
    "enableVocalReduction": False,
    "enableLiveIngest": True,
    "enableProgramMixer": True,
    "maxProgramMixerRooms": 2,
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
    "donationUrl": "https://www.paypal.com/donate/?hosted_button_id=55M7ZPQVFKV76",
    "validatorEnabled": True,
    "validatorWorkers": 2,
    "validatorHardTimeoutSeconds": 45,
    "validatorStallThresholdSeconds": 120,
    "validatorCheckDelayMs": 250,
}

VALIDATOR_INT_FIELDS: dict[str, tuple[int, int, int]] = {
    "validatorWorkers": (1, 8, 2),
    "validatorHardTimeoutSeconds": (15, 300, 45),
    "validatorStallThresholdSeconds": (30, 900, 120),
    "validatorCheckDelayMs": (0, 5000, 250),
}

PROGRAM_MIXER_MAX_ROOMS_RANGE: tuple[int, int, int] = (1, 4, 2)


def clamp_int_setting(value: object, minimum: int, maximum: int, default: int) -> int:
    """Coerce an integer setting value and clamp it within [minimum, maximum]."""
    if value is None or isinstance(value, bool):
        return default
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, parsed))


def clamp_program_mixer_rooms(value: object) -> int:
    """Coerce and clamp maxProgramMixerRooms within [1, 4] (default 2)."""
    minimum, maximum, default = PROGRAM_MIXER_MAX_ROOMS_RANGE
    return clamp_int_setting(value, minimum, maximum, default)


def sanitize_scene_layer_labels(
    raw_list: object,
    max_items: int = 8,
    max_len: int = 32,
) -> list[str]:
    """Sanitize up to 8 named scene layer labels (max 32 chars each), trimming trailing blanks."""
    if not isinstance(raw_list, list):
        return []
    cleaned = [str(item or "").strip()[:max_len] for item in raw_list[:max_items]]
    while cleaned and not cleaned[-1]:
        cleaned.pop()
    return cleaned


def sanitize_radio_custom_stations(raw_list: object, max_items: int = 32) -> list:
    if not isinstance(raw_list, list):
        return []
    out = []
    seen_urls = set()
    for item in raw_list:
        if len(out) >= max_items:
            break
        if not isinstance(item, dict):
            continue
        url = str(item.get("url", "") or "").strip()[:2048]
        if not (url.lower().startswith("https://") or url.lower().startswith("http://")):
            continue
        url_key = url.lower()
        if url_key in seen_urls:
            continue
        name = str(item.get("name", "") or "").strip()[:120]
        if not name:
            continue
        seen_urls.add(url_key)
        entry = {
            "name": name,
            "url": url,
            "genre": str(item.get("genre", "") or "").strip()[:48],
            "country": str(item.get("country", "") or "").strip()[:48],
        }
        favicon = str(item.get("favicon", "") or "").strip()[:2048]
        if favicon.lower().startswith("https://"):
            entry["favicon"] = favicon
        out.append(entry)
    return out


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
        raw_mixer = merged.get("enableProgramMixer", True)
        merged["enableProgramMixer"] = True if raw_mixer is None else bool(raw_mixer)
        merged["maxProgramMixerRooms"] = clamp_program_mixer_rooms(
            merged.get("maxProgramMixerRooms", 2)
        )
        raw_kits = merged.get("enableRoomBrandKits", True)
        merged["enableRoomBrandKits"] = True if raw_kits is None else bool(raw_kits)
        raw_stinger = merged.get("enableBrandStinger", True)
        merged["enableBrandStinger"] = True if raw_stinger is None else bool(raw_stinger)
        merged["defaultSceneLayerLabels"] = sanitize_scene_layer_labels(
            merged.get("defaultSceneLayerLabels", [])
        )
        return merged
    except (OSError, ValueError):
        return dict(DEFAULT_SETTINGS)


def write_settings(data: dict) -> None:
    merged = dict(DEFAULT_SETTINGS)
    merged.update(data)
    raw_mixer = merged.get("enableProgramMixer", True)
    merged["enableProgramMixer"] = True if raw_mixer is None else bool(raw_mixer)
    merged["maxProgramMixerRooms"] = clamp_program_mixer_rooms(
        merged.get("maxProgramMixerRooms", 2)
    )
    raw_kits = merged.get("enableRoomBrandKits", True)
    merged["enableRoomBrandKits"] = True if raw_kits is None else bool(raw_kits)
    raw_stinger = merged.get("enableBrandStinger", True)
    merged["enableBrandStinger"] = True if raw_stinger is None else bool(raw_stinger)
    merged["defaultSceneLayerLabels"] = sanitize_scene_layer_labels(
        merged.get("defaultSceneLayerLabels", [])
    )
    atomic_write_json(SETTINGS_FILE, merged)


def clear_maintenance_on_update(settings_file: Path | None = None) -> bool:
    """Clear active maintenance state on module update when auto-clear is enabled, preserving notice."""
    target = settings_file if settings_file is not None else SETTINGS_FILE
    if not target.exists():
        return False
    try:
        raw = json.loads(target.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False
    if not isinstance(raw, dict):
        return False
    if not bool(raw.get("maintenanceActive", False)):
        return False
    if not bool(raw.get("maintenanceAutoClearOnUpdate", True)):
        return False
    updated = dict(raw)
    updated["maintenanceActive"] = False
    updated["maintenanceStartedAtUnix"] = 0.0
    updated["maintenanceExpiresAtUnix"] = 0.0
    atomic_write_json(target, updated)
    return True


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
