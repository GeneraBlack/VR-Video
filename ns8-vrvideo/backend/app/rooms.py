from __future__ import annotations

import hashlib
import hmac
import io
import json
import math
import os
import random
import re
import secrets
import tempfile
import time
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import segno
from pydantic import BaseModel, Field, field_validator

from . import MAX_ROOM_BRANDING_CACHE_BYTES
from .branding_atlas import (
    ALL_BRANDING_SLOTS,
    BRAND_DROP_KINDS,
    BRANDING_EXTRAS_DEFAULT,
    BRANDING_FX_DEFAULT,
    VALID_BRANDING_SLOTS,
    default_branding_studio_config,
    detect_atlas_media_type,
    normalize_branding_studio_config,
    pack_branding_studio,
)
from .community import canonical_dedupe_key, default_title_from_url, sanitize_text
from .models import (
    DEFAULT_SCENE_LAYER_LABELS,
    AutoDjMode,
    BrandingLayout,
    MediaType,
    ModerationMatchMode,
    PreferredBackend,
    RemoteAmbilightPreset,
    RemoteAspectMode,
    RemoteLightshowPreset,
    RemoteStereoMode,
    RemoteVisualizerMode,
    RoomBrandingMode,
    RoomGroupControlMode,
    RoomModerationToggle,
    VenueMode,
    normalize_scene_layer_labels,
    utc_now_iso,
)
from .moderation_store import (
    MAX_ADMIN_ROOM_STAFF,
    MAX_BLOCKED_USERS,
    MAX_SHUTDOWN_MESSAGE_LEN,
    MAX_VIP_AUTO_APPROVE,
    ModerationError,
    encode_moderation_tokens,
    normalize_match_mode,
    normalize_moderation_names,
)
from .search import redact_api_key
from .security import ALLOWED_LIVE_SCHEMES

MAX_ROOMS = 512
SLOTS_PER_ROOM = 16
TOTAL_ROOM_SLOTS = MAX_ROOMS * SLOTS_PER_ROOM  # 8192 legacy room-slot addresses
MAX_DYNAMIC_SLOTS = 512
DEFAULT_INACTIVITY_TTL_SECONDS = 12 * 3600  # 12 hours
DEFAULT_ABANDONED_CLEAR_SECONDS = 15 * 60  # 15 minutes without VRChat poll
DEFAULT_ACTIVE_POLL_WINDOW_SECONDS = 90.0
MAX_ROOM_LABEL_LENGTH = 60
MAX_QR_CACHE_ENTRIES = 128
MAX_ROOM_STAFF = 32
MAX_BROADCAST_TEXT_LEN = 120
MAX_SESSION_HISTORY_ITEMS = 100
MAX_DEDICATION_LENGTH = 80
MAX_SAVED_SETLISTS_PER_ROOM = 3
MAX_SETLIST_ITEMS = 25
MIN_POLL_OPTIONS = 2
MAX_POLL_OPTIONS = 4
MAX_POLL_QUESTION_LENGTH = 120
MAX_POLL_OPTION_LENGTH = 60
MAX_RECENT_PLAYED = 8
ALLOWED_PLAYBACK_SPEEDS: tuple[float, ...] = (0.75, 1.0, 1.25, 1.5)
ALLOWED_REACTIONS: tuple[str, ...] = ("applause", "heart", "star", "fire", "cheer")

_PIN_PATTERN = re.compile(r"^[A-Za-z0-9]{4,8}$")
_HEX_COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")
_SETLIST_REDACT_QUERY_KEYS: frozenset[str] = frozenset(
    {"api_key", "apikey", "token", "x-emby-token", "x-plex-token", "password", "username"}
)
_SETLIST_SUBSONIC_AUTH_KEYS: frozenset[str] = frozenset({"u", "t", "s", "p"})
VALID_MOD_TOGGLES: tuple[str, ...] = ("inherit", "on", "off")
VALID_GROUP_CONTROL_MODES: tuple[str, ...] = ("inherit", "open", "staff_only", "lead_only")
VALID_VENUE_MODES: tuple[str, ...] = (
    "default",
    "club",
    "bar",
    "cinema",
    "karaoke",
    "panel",
    "expo",
)
VALID_VISUALIZER_MODES: tuple[str, ...] = (
    "inherit",
    "spectrum",
    "radial",
    "wave",
    "synthwave",
    "plasma",
)
VALID_LIGHTSHOW_PRESETS: tuple[str, ...] = (
    "inherit",
    "auto",
    "rave",
    "laser",
    "chill",
    "strobe",
    "off",
)
VALID_STEREO_MODES: tuple[str, ...] = (
    "inherit",
    "2d",
    "sbs",
    "over_under",
)
VALID_ASPECT_MODES: tuple[str, ...] = (
    "inherit",
    "auto",
    "16:9",
    "21:9",
    "4:3",
    "9:16",
    "fill",
)
VALID_AMBILIGHT_PRESETS: tuple[str, ...] = (
    "inherit",
    "off",
    "subtle",
    "vivid",
)
_STEREO_ALIASES: dict[str, RemoteStereoMode] = {
    "ou": "over_under",
    "over-under": "over_under",
    "overunder": "over_under",
}
_ASPECT_ALIASES: dict[str, RemoteAspectMode] = {
    "16_9": "16:9",
    "21_9": "21:9",
    "4_3": "4:3",
    "9_16": "9:16",
}


def normalize_hex_color(value: str | None) -> str:
    """Validate and normalize an optional `#RRGGBB` color string (empty string clears it)."""
    clean = (value or "").strip()
    if not clean:
        return ""
    if not _HEX_COLOR_PATTERN.match(clean):
        raise RoomError(
            "Brand color must be empty or a 6-digit hex color (e.g. #00E5FF).",
            status_code=400,
        )
    return clean.upper()


def normalize_venue_mode(value: str | None) -> VenueMode:
    """Validate and normalize a venue mode enum string."""
    clean = (value or "default").strip().lower()
    if clean not in VALID_VENUE_MODES:
        raise RoomError(
            "venueMode must be one of default, club, bar, cinema, karaoke, panel, expo.",
            status_code=400,
        )
    return clean  # type: ignore[return-value]


def normalize_brand_drop_kind(value: str | None) -> str:
    """Validate and normalize a Brand-Drop particle kind ('confetti', 'spark', 'burst')."""
    clean = (value or "confetti").strip().lower() or "confetti"
    if clean not in BRAND_DROP_KINDS:
        raise RoomError(
            "brandDropKind must be one of confetti, spark, burst.",
            status_code=400,
        )
    return clean


def normalize_visualizer_mode(value: str | None) -> RemoteVisualizerMode:
    """Validate and normalize a visualizerMode enum string."""
    clean = (value or "inherit").strip().lower() or "inherit"
    if clean not in VALID_VISUALIZER_MODES:
        raise RoomError(
            "visualizerMode must be one of inherit, spectrum, radial, wave, synthwave, plasma.",
            status_code=400,
        )
    return clean  # type: ignore[return-value]


def normalize_lightshow_preset(value: str | None) -> RemoteLightshowPreset:
    """Validate and normalize a lightshowPreset enum string."""
    clean = (value or "inherit").strip().lower() or "inherit"
    if clean not in VALID_LIGHTSHOW_PRESETS:
        raise RoomError(
            "lightshowPreset must be one of inherit, auto, rave, laser, chill, strobe, off.",
            status_code=400,
        )
    return clean  # type: ignore[return-value]


def normalize_stereo_mode(value: str | None) -> RemoteStereoMode:
    """Validate and normalize a stereoMode enum string (accepting ou/over-under aliases)."""
    clean = (value or "inherit").strip().lower() or "inherit"
    clean = _STEREO_ALIASES.get(clean, clean)
    if clean not in VALID_STEREO_MODES:
        raise RoomError(
            "stereoMode must be one of inherit, 2d, sbs, over_under.",
            status_code=400,
        )
    return clean  # type: ignore[return-value]


def normalize_aspect_mode(value: str | None) -> RemoteAspectMode:
    """Validate and normalize an aspectMode enum string (accepting underscore aliases)."""
    clean = (value or "inherit").strip().lower() or "inherit"
    clean = _ASPECT_ALIASES.get(clean, clean)
    if clean not in VALID_ASPECT_MODES:
        raise RoomError(
            "aspectMode must be one of inherit, auto, 16:9, 21:9, 4:3, 9:16, fill.",
            status_code=400,
        )
    return clean  # type: ignore[return-value]


def normalize_ambilight_preset(value: str | None) -> RemoteAmbilightPreset:
    """Validate and normalize an ambilightPreset enum string."""
    clean = (value or "inherit").strip().lower() or "inherit"
    if clean not in VALID_AMBILIGHT_PRESETS:
        raise RoomError(
            "ambilightPreset must be one of inherit, off, subtle, vivid.",
            status_code=400,
        )
    return clean  # type: ignore[return-value]


def normalize_mod_toggle(value: str | None) -> RoomModerationToggle:
    """Validate and normalize a tri-state room moderation toggle (inherit|on|off)."""
    clean = (value or "inherit").strip().lower() or "inherit"
    if clean not in VALID_MOD_TOGGLES:
        raise RoomError(
            "Moderation toggle must be one of inherit, on, off.",
            status_code=400,
        )
    return clean  # type: ignore[return-value]


def normalize_group_control_mode(value: str | None) -> RoomGroupControlMode:
    """Validate and normalize roomGroupControlMode (inherit|open|staff_only|lead_only)."""
    clean = (value or "inherit").strip().lower() or "inherit"
    if clean not in VALID_GROUP_CONTROL_MODES:
        raise RoomError(
            "roomGroupControlMode must be one of inherit, open, staff_only, lead_only.",
            status_code=400,
        )
    return clean  # type: ignore[return-value]


def normalize_playback_speed(speed: float) -> float:
    """Validate and snap playbackSpeed against allowed discrete steps (0.75, 1.0, 1.25, 1.5)."""
    if isinstance(speed, bool) or not isinstance(speed, (int, float)):
        raise ValueError("playbackSpeed must be one of 0.75, 1.0, 1.25, 1.5.")
    val = float(speed)
    for allowed in ALLOWED_PLAYBACK_SPEEDS:
        if abs(val - allowed) < 1e-6:
            return allowed
    raise ValueError("playbackSpeed must be one of 0.75, 1.0, 1.25, 1.5.")


def fnv1a_32(text: str) -> int:
    """Compute 32-bit FNV-1a hash over UTF-8 bytes (matches C# VRVideoRules bit-for-bit)."""
    h = 0x811C9DC5
    for b in text.encode("utf-8"):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def compute_room_pin_tag(room_id: int, seq: int, pin: str) -> str:
    """Derive a deterministic non-reversible 8-hex pinTag matching C# VRVideoRules.ComputeRoomPinTag."""
    clean = (pin or "").strip()
    if not clean:
        return ""
    payload = f"vrv-pin-v1:{room_id}:{seq}:{clean}"
    h = fnv1a_32(payload)
    for _ in range(3):
        h = fnv1a_32(f"{h:08x}:{payload}")
    return f"{h:08x}"


def _redact_public_url(url: str) -> str:
    """Strip userinfo, API keys, tokens, and passwords from a URL before exposing it publicly."""
    raw = redact_api_key((url or "").replace("\r", "").replace("\n", "").strip())
    if not raw:
        return ""
    try:
        parts = urlsplit(raw)
    except ValueError:
        return ""
    netloc = parts.netloc
    if "@" in netloc:
        netloc = netloc.rsplit("@", 1)[-1]
    query_str = ""
    if parts.query:
        params = parse_qsl(parts.query, keep_blank_values=True)
        lower_keys = {k.lower() for k, _ in params}
        is_subsonic_rest = "/rest/" in (parts.path or "").lower() and (
            "u" in lower_keys and ("t" in lower_keys or "p" in lower_keys)
        )
        redact_keys = _SETLIST_REDACT_QUERY_KEYS | (
            _SETLIST_SUBSONIC_AUTH_KEYS if is_subsonic_rest else frozenset()
        )
        kept = [(k, v) for k, v in params if k.lower() not in redact_keys]
        query_str = urlencode(kept, doseq=True)
    return urlunsplit((parts.scheme, netloc, parts.path, query_str, parts.fragment))[:2048]


class RoomError(RuntimeError):
    """Base error for Web-Remote room operations."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class RoomNotFoundError(RoomError):
    def __init__(self, room_id: int) -> None:
        super().__init__(f"Room {room_id} is out of valid range 0..{MAX_ROOMS - 1}.", status_code=404)


class RoomSlotNotFoundError(RoomError):
    def __init__(self, room_id: int, slot: int) -> None:
        if room_id < 0:
            msg = f"Dynamic slot {slot} is not assigned or out of range 0..{MAX_DYNAMIC_SLOTS - 1}."
        else:
            msg = f"Room {room_id} slot {slot} is not assigned or out of range 0..{SLOTS_PER_ROOM - 1}."
        super().__init__(msg, status_code=404)


class RoomPinError(RoomError):
    def __init__(self, message: str = "Invalid room PIN.", *, status_code: int = 403) -> None:
        super().__init__(message, status_code=status_code)


class RoomEnqueueRequest(BaseModel):
    url: str = Field(min_length=8, max_length=2048)
    title: str = Field(default="", max_length=160)
    artist: str = Field(default="", max_length=120)
    duration: float = Field(default=0.0, ge=0.0)
    mediaType: Literal["auto", "video", "audio", "live"] = "auto"
    preferredBackend: PreferredBackend = "auto"
    submittedBy: str = Field(default="", max_length=40)
    pin: str = Field(default="", max_length=16)
    thumbnailUrl: str = Field(default="", max_length=2048)
    hasSubtitles: bool = False
    sourceId: str = Field(default="", max_length=64)
    jellyfinItemId: str = Field(default="", max_length=128)
    playNow: bool = False
    vocalReduce: bool = False
    pitchSemitones: int = Field(default=0, ge=-4, le=4)
    playbackSpeed: float = Field(default=1.0)
    normalizeAudio: bool = False
    allowDuplicate: bool = True
    dedication: str = Field(default="", max_length=120)

    @field_validator("playbackSpeed")
    @classmethod
    def _validate_speed(cls, value: float) -> float:
        return normalize_playback_speed(value)


class RoomPinRequest(BaseModel):
    pin: str = Field(default="", max_length=16)
    currentPin: str = Field(default="", max_length=16)


class RoomMetaRequest(BaseModel):
    label: str | None = Field(default=None, max_length=120)
    hostOnlyControl: bool | None = None
    guestMaxItems: int | None = Field(default=None, ge=0, le=16)
    eventSyncEnabled: bool | None = None
    upvoteQueueEnabled: bool | None = None
    autoDjMode: AutoDjMode | None = None
    autoDjUrl: str | None = Field(default=None, max_length=2048)
    autoDjTitle: str | None = Field(default=None, max_length=160)
    autoDjStartNow: bool = True
    brandingMode: RoomBrandingMode | None = None
    venueMode: VenueMode | None = None
    brandColorA: str | None = Field(default=None, max_length=7)
    brandColorB: str | None = Field(default=None, max_length=7)
    brandColorSurface: str | None = Field(default=None, max_length=7)
    eventTitle: str | None = Field(default=None, max_length=80)
    eventTicker: str | None = Field(default=None, max_length=160)
    brandingStudio: dict[str, Any] | None = None
    visualizerMode: str | None = Field(default=None, max_length=24)
    lightshowPreset: str | None = Field(default=None, max_length=24)
    stereoMode: str | None = Field(default=None, max_length=24)
    aspectMode: str | None = Field(default=None, max_length=24)
    ambilightPreset: str | None = Field(default=None, max_length=24)
    reactionsEnabled: bool | None = None
    guestDspAllowed: bool | None = None
    autoSkipOnError: bool | None = None
    repeatQueue: bool | None = None
    discordNotifyNowPlaying: bool | None = None
    voteSkipThreshold: int | None = Field(default=None, ge=0, le=10)
    pin: str = Field(default="", max_length=16)


RoomSettingsRequest = RoomMetaRequest


class RoomMoveItemRequest(BaseModel):
    direction: Literal["up", "down", "next"]
    pin: str = Field(default="", max_length=16)


class RoomVoteRequest(BaseModel):
    vote: Literal[0, 1]
    pin: str = Field(default="", max_length=16)


class RoomModerationRequest(BaseModel):
    pin: str = Field(default="", max_length=16)
    matchMode: ModerationMatchMode | None = None
    roomSpawnProtection: str | None = Field(default=None, max_length=16)
    roomControlBoothLock: str | None = Field(default=None, max_length=16)
    roomPanicLockdown: str | None = Field(default=None, max_length=16)
    roomGroupControlMode: str | None = Field(default=None, max_length=24)
    roomStaff: list[str] | str | None = None
    roomStaffNames: list[str] | str | None = None
    roomVipAutoApprove: list[str] | str | None = None
    roomVipNames: list[str] | str | None = None
    roomBlockedUsers: list[str] | str | None = None
    roomBlockedNames: list[str] | str | None = None
    broadcastText: str | None = Field(default=None, max_length=200)


class RoomModerationClearRequest(BaseModel):
    pin: str = Field(default="", max_length=16)


class RoomShowRequest(BaseModel):
    activeCueName: str | None = Field(default=None, max_length=60)
    fadeSeconds: float | None = None
    lightIntensity: float | None = None
    lightSpeed: float | None = None
    showBpm: float | None = None
    fixtureMask: int | None = None
    blackoutActive: bool | None = None
    curtainActive: bool | None = None
    screenBrightness: float | None = None
    audioDucking: bool | None = None
    countdownTitle: str | None = Field(default=None, max_length=60)
    countdownUntilUnix: float | None = None
    countdownSeconds: float | None = None
    cues: list[dict[str, Any]] | None = None
    pin: str = Field(default="", max_length=16)


class RoomTransportRequest(BaseModel):
    action: Literal["play", "pause", "toggle", "seek", "volume", "restart", "skip"]
    positionSec: float | None = None
    volume: float | None = None
    pin: str = Field(default="", max_length=16)


class RoomSetlistSaveRequest(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    pin: str = Field(default="", max_length=16)


class RoomPollCreateRequest(BaseModel):
    question: str = Field(min_length=1, max_length=160)
    options: list[str] = Field(min_length=2, max_length=4)
    pin: str = Field(default="", max_length=16)


class RoomPollVoteRequest(BaseModel):
    optionIndex: int = Field(ge=0, le=3)


@dataclass
class RoomPoll:
    id: str
    question: str
    options: list[str]
    votes_by_client: dict[str, int] = field(default_factory=dict, repr=False)
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        counts = [0] * len(self.options)
        for opt_idx in self.votes_by_client.values():
            if 0 <= opt_idx < len(counts):
                counts[opt_idx] += 1
        total = sum(counts)
        return {
            "id": self.id,
            "question": self.question,
            "options": [
                {"index": idx, "label": label, "votes": counts[idx]}
                for idx, label in enumerate(self.options)
            ],
            "totalVotes": total,
            "createdAt": self.created_at,
        }


@dataclass
class RoomMediaTarget:
    room: int
    slot: int
    global_slot: int
    seq: int
    source_url: str
    public_source_url: str
    title: str
    artist: str = ""
    duration: float = 0.0
    media_type: MediaType = "video"
    preferred_backend: PreferredBackend = "auto"
    submitted_by: str = ""
    added_at: str = field(default_factory=utc_now_iso)
    thumbnail_url: str = ""
    has_thumbnail: bool = False
    has_subtitles: bool = False
    play_now: bool = False
    dyn_slot: int = -1
    enqueued_mono: float = 0.0
    pin_tag: str = ""
    vocal_reduce: bool = False
    pitch_semitones: int = 0
    playback_speed: float = 1.0
    normalize_audio: bool = False
    client_key: str = ""
    voter_keys: set[str] = field(default_factory=set, repr=False)
    skip_voter_keys: set[str] = field(default_factory=set, repr=False)
    dedication: str = ""
    playback_status: Literal["pending", "ready", "error"] = "ready"
    error_code: str = ""
    error_message: str = ""
    error_at: str = ""
    chapters: list[dict[str, Any]] = field(default_factory=list)
    stinger_hash: str = ""

    def to_state_item(self) -> dict[str, Any]:
        return {
            "slot": self.slot,
            "globalSlot": self.global_slot,
            "dynSlot": self.dyn_slot,
            "seq": self.seq,
            "title": self.title,
            "artist": self.artist,
            "duration": self.duration,
            "mediaType": self.media_type,
            "preferredBackend": self.preferred_backend,
            "submittedBy": self.submitted_by,
            "addedAt": self.added_at,
            "hasThumbnail": self.has_thumbnail,
            "hasSubtitles": self.has_subtitles,
            "playNow": self.play_now,
            "pinTag": self.pin_tag,
            "vocalReduce": self.vocal_reduce,
            "votes": len(self.voter_keys),
            "skipVotes": len(self.skip_voter_keys),
            "dedication": self.dedication,
            "pitchSemitones": self.pitch_semitones,
            "playbackSpeed": self.playback_speed,
            "normalizeAudio": self.normalize_audio,
            "sourceUrl": self.public_source_url,
            "playbackStatus": self.playback_status,
            "errorCode": self.error_code,
            "errorMessage": self.error_message,
            "errorAt": self.error_at,
            "chapters": [dict(c) for c in self.chapters[:24]],
        }


@dataclass
class _RoomChannel:
    room_id: int
    revision: int = 0
    next_seq: int = 1
    pin: str = ""
    room_label: str = ""
    updated_at: str = field(default_factory=utc_now_iso)
    last_activity_mono: float = 0.0
    last_poll_mono: float = -1e9
    ever_polled: bool = False
    has_activity: bool = False
    slots: dict[int, RoomMediaTarget] = field(default_factory=dict)
    ordered_seqs: list[int] = field(default_factory=list)
    host_only_control: bool = False
    guest_max_items: int = 2
    event_sync_enabled: bool = False
    event_started_at_epoch: float = 0.0
    upvote_queue_enabled: bool = False
    auto_skip_on_error: bool = False
    last_auto_skip_notice: str = ""
    last_auto_skip_at: str = ""
    auto_dj_mode: AutoDjMode = "global"
    auto_dj_url: str = ""
    auto_dj_title: str = ""
    branding_mode: RoomBrandingMode = "global"
    branding_layout: BrandingLayout = "single"
    branding_bytes: bytes = field(default=b"", repr=False)
    branding_slots: dict[str, bytes] = field(default_factory=dict, repr=False)
    branding_slot_versions: dict[str, str] = field(default_factory=dict)
    branding_version: str = ""
    branding_seq: int = 0
    branding_pin_tag: str = ""
    branding_media_type: str = "image/jpeg"
    venue_mode: VenueMode = "default"
    brand_color_a: str = ""
    brand_color_b: str = ""
    brand_color_surface: str = ""
    event_title: str = ""
    event_ticker: str = ""
    branding_studio: dict[str, Any] = field(default_factory=default_branding_studio_config)
    branding_fx_packed: int = BRANDING_FX_DEFAULT
    branding_extras_packed: int = BRANDING_EXTRAS_DEFAULT
    brand_drop_seq: int = 0
    brand_drop_kind: str = "confetti"
    branding_jingle_bytes: bytes = field(default=b"", repr=False)
    branding_jingle_media_type: str = ""
    branding_stinger_hash: str = ""
    visualizer_mode: RemoteVisualizerMode = "inherit"
    lightshow_preset: RemoteLightshowPreset = "inherit"
    stereo_mode: RemoteStereoMode = "inherit"
    aspect_mode: RemoteAspectMode = "inherit"
    ambilight_preset: RemoteAmbilightPreset = "inherit"
    display_seq: int = 0
    display_pin_tag: str = ""
    moderation_seq: int = 0
    moderation_pin_tag: str = ""
    moderation_match_mode: ModerationMatchMode = "hash"
    moderation_hash_salt: str = ""
    room_spawn_protection: RoomModerationToggle = "inherit"
    room_control_booth_lock: RoomModerationToggle = "inherit"
    room_panic_lockdown: RoomModerationToggle = "inherit"
    room_group_control_mode: RoomGroupControlMode = "inherit"
    room_staff: list[str] = field(default_factory=list)
    room_vip_auto_approve: list[str] = field(default_factory=list)
    room_blocked_users: list[str] = field(default_factory=list)
    admin_room_staff: list[str] = field(default_factory=list)
    room_broadcast_seq: int = 0
    room_broadcast_text: str = ""
    room_shutdown: bool = False
    room_shutdown_reason: str = ""
    reactions_enabled: bool = True
    guest_dsp_allowed: bool = True
    reaction_seq: int = 0
    reaction_pin_tag: str = ""
    last_reaction_kind: str = ""
    last_reaction_by: str = ""
    last_reaction_at: str = ""
    cue_seq: int = 0
    cue_pin_tag: str = ""
    active_cue_name: str = ""
    fade_seconds: float = 1.5
    light_intensity: float = 1.0
    light_speed: float = 1.0
    show_bpm: float = 0.0
    fixture_mask: int = 31
    blackout_active: bool = False
    curtain_active: bool = False
    screen_brightness: float = 1.0
    audio_ducking: bool = False
    countdown_title: str = ""
    countdown_until_unix: float = 0.0
    program_mixer_enabled: bool = False
    program_mixer_url: str = ""
    playback_transport: Literal["playing", "paused", "stopped"] = "playing"
    transport_seq: int = 0
    transport_paused: bool = False
    transport_position_sec: float = 0.0
    transport_updated_at_unix: float = 0.0
    transport_seek_seq: int = 0
    transport_volume: float = -1.0
    transport_pin_tag: str = ""
    vote_skip_threshold: int = 0
    repeat_queue: bool = False
    discord_notify_now_playing: bool = False
    saved_setlists: list[dict[str, Any]] = field(default_factory=list)
    active_poll: RoomPoll | None = None
    cues: list[dict[str, Any]] = field(default_factory=list)
    session_history: deque[dict[str, Any]] = field(
        default_factory=lambda: deque(maxlen=MAX_SESSION_HISTORY_ITEMS),
        repr=False,
    )


def generate_room_qr_png(url: str, *, scale: int = 8, border: int = 2) -> bytes:
    """Generate a crisp 24-bit RGB PNG QR code for VRChat VRCImageDownloader.

    Explicitly encodes 8-bit Truecolor RGB (PNG color type 2) instead of 1-bit
    grayscale (color type 0), because Unity 2022's ImageConversion.LoadImage
    decodes 1-bit grayscale PNGs into single-channel TextureFormat.R8 (rendering
    white modules as pure red on RawImage UI/Default).
    """
    clean_url = (url or "").strip()
    if not clean_url or len(clean_url) > 512 or not clean_url.lower().startswith(("http://", "https://")):
        raise RoomError("QR target URL must be a valid http:// or https:// URL (<= 512 chars).", status_code=400)
    clamped_scale = max(2, min(int(scale), 16))
    clamped_border = max(1, min(int(border), 8))
    qr = segno.make(clean_url, error="m")
    try:
        from PIL import Image

        matrix = qr.matrix
        mod_count = len(matrix)
        total_mods = mod_count + clamped_border * 2
        img = Image.new("RGB", (total_mods, total_mods), (255, 255, 255))
        pixels = img.load()
        for y, row in enumerate(matrix):
            py = y + clamped_border
            for x, bit in enumerate(row):
                if bit:
                    pixels[x + clamped_border, py] = (0, 0, 0)
        size = total_mods * clamped_scale
        img = img.resize((size, size), resample=Image.Resampling.NEAREST)
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=False)
        return buf.getvalue()
    except ImportError:
        buf = io.BytesIO()
        qr.save(buf, kind="png", scale=clamped_scale, border=clamped_border, dark="#000000", light="#ffffff")
        return buf.getvalue()


class RoomManager:
    """Manages 512 isolated Web-Remote rooms backed by a shared 512-slot rotating media pool."""

    def __init__(
        self,
        *,
        max_rooms: int = MAX_ROOMS,
        slots_per_room: int = SLOTS_PER_ROOM,
        max_dynamic_slots: int = MAX_DYNAMIC_SLOTS,
        inactivity_ttl_seconds: float = DEFAULT_INACTIVITY_TTL_SECONDS,
        abandoned_clear_seconds: float = DEFAULT_ABANDONED_CLEAR_SECONDS,
        max_branding_cache_bytes: int = MAX_ROOM_BRANDING_CACHE_BYTES,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], float] = time.time,
    ) -> None:
        self.max_rooms = max(1, min(int(max_rooms), MAX_ROOMS))
        self.slots_per_room = max(1, min(int(slots_per_room), SLOTS_PER_ROOM))
        self.max_dynamic_slots = max(1, min(int(max_dynamic_slots), MAX_DYNAMIC_SLOTS))
        self._inactivity_ttl_seconds = max(1.0, float(inactivity_ttl_seconds))
        self._abandoned_clear_seconds = max(1.0, float(abandoned_clear_seconds))
        self._max_branding_cache_bytes = max(1, int(max_branding_cache_bytes))
        self._clock = clock
        self._wall_clock = wall_clock
        self._rooms: dict[int, _RoomChannel] = {
            rid: _RoomChannel(room_id=rid, last_activity_mono=self._clock())
            for rid in range(self.max_rooms)
        }
        self._dyn_slots: dict[int, RoomMediaTarget] = {}
        self._dyn_cursor: int = 0
        self._dyn_alloc_order: dict[int, int] = {}
        self._dyn_alloc_counter: int = 0
        self._qr_cache: OrderedDict[tuple[int, str, int, int], bytes] = OrderedDict()
        self._branding_lru: OrderedDict[int, int] = OrderedDict()
        self._branding_cache_bytes: int = 0
        self._global_auto_dj_enabled: bool = False
        self._global_auto_dj_url: str = ""
        self._global_auto_dj_title: str = "24/7 Auto-DJ"

    @property
    def branding_cache_bytes(self) -> int:
        return self._branding_cache_bytes

    def configure_global_auto_dj(
        self,
        *,
        enabled: bool,
        default_url: str = "",
        default_title: str = "24/7 Auto-DJ",
    ) -> None:
        """Update server-wide global Auto-DJ defaults used to compute effective room state."""
        self._global_auto_dj_enabled = bool(enabled)
        self._global_auto_dj_url = (default_url or "").strip()[:2048]
        self._global_auto_dj_title = sanitize_text(default_title, 160) or "24/7 Auto-DJ"

    @staticmethod
    def resolve_effective_auto_dj(
        room_mode: AutoDjMode,
        room_url: str,
        room_title: str,
        *,
        global_enabled: bool,
        global_url: str,
        global_title: str,
    ) -> tuple[bool, str, str]:
        """Return `(autoDjActive, effectiveUrl, effectiveTitle)` for a room given global defaults."""
        if room_mode == "off":
            return (False, "", "")
        if room_mode == "custom":
            clean_url = (room_url or "").strip()
            if not clean_url:
                return (False, "", "")
            clean_title = sanitize_text(room_title, 160) or default_title_from_url(clean_url)
            return (True, clean_url, clean_title)
        clean_global_url = (global_url or "").strip()
        if global_enabled and clean_global_url:
            clean_global_title = sanitize_text(global_title, 160) or "24/7 Auto-DJ"
            return (True, clean_global_url, clean_global_title)
        return (False, "", "")

    def _effective_auto_dj_for_room(
        self,
        room: _RoomChannel,
        *,
        global_auto_dj_enabled: bool | None = None,
        global_auto_dj_url: str | None = None,
        global_auto_dj_title: str | None = None,
    ) -> tuple[bool, str, str]:
        eff_enabled = (
            self._global_auto_dj_enabled
            if global_auto_dj_enabled is None
            else bool(global_auto_dj_enabled)
        )
        eff_url = (
            self._global_auto_dj_url
            if global_auto_dj_url is None
            else (global_auto_dj_url or "").strip()[:2048]
        )
        eff_title = (
            self._global_auto_dj_title
            if global_auto_dj_title is None
            else (sanitize_text(global_auto_dj_title, 160) or "24/7 Auto-DJ")
        )
        return self.resolve_effective_auto_dj(
            room.auto_dj_mode,
            room.auto_dj_url,
            room.auto_dj_title,
            global_enabled=eff_enabled,
            global_url=eff_url,
            global_title=eff_title,
        )

    def configure_abandoned_clear_minutes(self, minutes: int) -> None:
        """Update abandoned-room auto-clear timeout (5..720 minutes) live."""
        clamped = max(5, min(int(minutes), 720))
        self._abandoned_clear_seconds = float(clamped * 60)

    def validate_room_id(self, room_id: int) -> int:
        if not isinstance(room_id, int) or isinstance(room_id, bool) or room_id < 0 or room_id >= self.max_rooms:
            raise RoomNotFoundError(int(room_id) if isinstance(room_id, int) else -1)
        return room_id

    def validate_slot(self, room_id: int, slot: int) -> int:
        if not isinstance(slot, int) or isinstance(slot, bool) or slot < 0 or slot >= self.slots_per_room:
            raise RoomSlotNotFoundError(room_id, int(slot) if isinstance(slot, int) else -1)
        return slot

    def _release_room_dyn_slots(self, room_id: int) -> None:
        stale_keys = [ds for ds, tgt in self._dyn_slots.items() if tgt.room == room_id]
        for ds in stale_keys:
            del self._dyn_slots[ds]
            self._dyn_alloc_order.pop(ds, None)

    def _allocate_dyn_slot(self) -> int:
        if len(self._dyn_slots) >= self.max_dynamic_slots:
            self.cleanup_expired()

        if len(self._dyn_slots) < self.max_dynamic_slots:
            for offset in range(self.max_dynamic_slots):
                candidate = (self._dyn_cursor + offset) % self.max_dynamic_slots
                if candidate not in self._dyn_slots:
                    self._dyn_cursor = (candidate + 1) % self.max_dynamic_slots
                    return candidate

        # All dynamic slots occupied: evict the least-recently-enqueued track so actively
        # playing tracks across other rooms stay valid as long as possible.
        oldest = min(
            range(self.max_dynamic_slots),
            key=lambda s: (self._dyn_slots[s].enqueued_mono, self._dyn_alloc_order.get(s, 0)),
        )
        self._dyn_cursor = (oldest + 1) % self.max_dynamic_slots
        return oldest

    @staticmethod
    def _epoch_to_iso(epoch: float) -> str:
        return (
            datetime.fromtimestamp(float(epoch), tz=timezone.utc)
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z")
        )

    @staticmethod
    def _sync_ordered_seqs(room: _RoomChannel) -> list[RoomMediaTarget]:
        by_seq = {t.seq: t for t in room.slots.values()}
        cleaned: list[int] = []
        seen: set[int] = set()
        for s in room.ordered_seqs:
            if s in by_seq and s not in seen:
                cleaned.append(s)
                seen.add(s)
        missing = sorted(s for s in by_seq if s not in seen)
        cleaned.extend(missing)
        room.ordered_seqs = cleaned
        return [by_seq[s] for s in cleaned]

    @classmethod
    def _apply_upvote_sort(cls, room: _RoomChannel) -> None:
        if not room.upvote_queue_enabled:
            return
        cls._sync_ordered_seqs(room)
        if len(room.ordered_seqs) <= 2:
            return
        by_seq = {t.seq: t for t in room.slots.values()}
        pinned = room.ordered_seqs[0]
        rest = sorted(
            room.ordered_seqs[1:],
            key=lambda s: (-len(by_seq[s].voter_keys), s),
        )
        room.ordered_seqs = [pinned, *rest]

    @classmethod
    def _ordered_items(cls, room: _RoomChannel) -> list[RoomMediaTarget]:
        return cls._sync_ordered_seqs(room)

    @classmethod
    def _get_active_item(cls, room: _RoomChannel) -> RoomMediaTarget | None:
        ordered = cls._sync_ordered_seqs(room)
        if not ordered:
            return None
        play_now_items = [item for item in ordered if item.play_now]
        if play_now_items:
            return max(play_now_items, key=lambda it: it.seq)
        return ordered[0]

    def get_active_item(self, room_id: int) -> RoomMediaTarget | None:
        """Return the currently active Stage item for `room_id`, or None when idle."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        return self._get_active_item(room)

    def is_discord_now_playing_enabled(self, room_id: int) -> bool:
        """Return True when opt-in Now-Playing Discord embeds are enabled on `room_id`."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        return bool(room.discord_notify_now_playing)

    def _reset_track_transport(
        self,
        room: _RoomChannel,
        *,
        has_items: bool | None = None,
    ) -> None:
        active_present = bool(room.slots) if has_items is None else bool(has_items)
        room.transport_paused = False
        room.playback_transport = "playing"
        room.transport_position_sec = 0.0
        room.transport_updated_at_unix = round(float(self._wall_clock()), 3) if active_present else 0.0

    def _current_transport_position(self, room: _RoomChannel, now_unix: float) -> float:
        pos = max(0.0, float(room.transport_position_sec or 0.0))
        if not room.transport_paused and room.transport_updated_at_unix > 0.0:
            pos += max(0.0, float(now_unix) - float(room.transport_updated_at_unix))
        active = self._get_active_item(room)
        if active is not None and active.duration > 0.0:
            pos = min(pos, float(active.duration))
        return round(max(0.0, pos), 3)

    @staticmethod
    def _sanitize_chapters(raw_chapters: Any) -> list[dict[str, Any]]:
        if not isinstance(raw_chapters, list):
            return []
        cleaned: list[dict[str, Any]] = []
        for entry in raw_chapters:
            if isinstance(entry, dict):
                t_raw = entry.get("t")
                if t_raw is None:
                    t_raw = entry.get("start_time")
                title_raw = entry.get("title")
            else:
                t_raw = getattr(entry, "t", None)
                title_raw = getattr(entry, "title", "")
            if isinstance(t_raw, bool) or not isinstance(t_raw, (int, float)):
                continue
            t_val = float(t_raw)
            if not math.isfinite(t_val) or t_val < 0.0:
                continue
            title_clean = sanitize_text(str(title_raw or ""), 120)
            if not title_clean:
                continue
            cleaned.append({"t": round(t_val, 2), "title": title_clean})
        cleaned.sort(key=lambda item: item["t"])
        return cleaned[:24]

    @staticmethod
    def _compute_has_activity(room: _RoomChannel) -> bool:
        return bool(
            room.slots
            or room.pin
            or room.room_label
            or room.host_only_control
            or room.event_sync_enabled
            or room.upvote_queue_enabled
            or room.auto_skip_on_error
            or room.auto_dj_url
            or room.auto_dj_mode != "global"
            or room.branding_bytes
            or room.branding_slots
            or room.branding_mode != "global"
            or room.branding_layout != "single"
            or room.venue_mode != "default"
            or room.brand_color_a
            or room.brand_color_b
            or room.brand_color_surface
            or room.event_title
            or room.event_ticker
            or room.branding_fx_packed != BRANDING_FX_DEFAULT
            or room.branding_extras_packed != BRANDING_EXTRAS_DEFAULT
            or room.brand_drop_seq > 0
            or bool(room.branding_jingle_bytes)
            or bool(room.branding_stinger_hash)
            or room.visualizer_mode != "inherit"
            or room.lightshow_preset != "inherit"
            or room.stereo_mode != "inherit"
            or room.aspect_mode != "inherit"
            or room.ambilight_preset != "inherit"
            or room.room_spawn_protection != "inherit"
            or room.room_control_booth_lock != "inherit"
            or room.room_panic_lockdown != "inherit"
            or room.room_group_control_mode != "inherit"
            or room.room_staff
            or room.room_vip_auto_approve
            or room.room_blocked_users
            or room.admin_room_staff
            or room.room_broadcast_text
            or room.room_shutdown
            or (not room.reactions_enabled)
            or (not room.guest_dsp_allowed)
            or room.reaction_seq > 0
            or room.cue_seq > 0
            or room.active_cue_name
            or abs(room.fade_seconds - 1.5) > 1e-6
            or abs(room.light_intensity - 1.0) > 1e-6
            or abs(room.light_speed - 1.0) > 1e-6
            or room.show_bpm > 0.0
            or room.fixture_mask != 31
            or room.blackout_active
            or room.curtain_active
            or abs(room.screen_brightness - 1.0) > 1e-6
            or room.audio_ducking
            or room.countdown_title
            or room.countdown_until_unix > 0.0
            or room.program_mixer_enabled
            or room.playback_transport != "playing"
            or room.transport_paused
            or room.transport_seq > 0
            or room.transport_volume >= 0.0
            or room.vote_skip_threshold > 0
            or room.repeat_queue
            or room.discord_notify_now_playing
            or room.saved_setlists
            or (room.active_poll is not None)
            or room.cues
        )

    def _evict_room_branding_cache(self, room_id: int) -> None:
        old_size = self._branding_lru.pop(room_id, 0)
        if old_size:
            self._branding_cache_bytes = max(0, self._branding_cache_bytes - old_size)

    def _evict_lru_for_branding_size(self, room_id: int, new_size: int) -> None:
        if new_size > self._max_branding_cache_bytes:
            raise RoomError("Room branding image exceeds cache capacity.", status_code=413)
        self._evict_room_branding_cache(room_id)
        while self._branding_lru and (self._branding_cache_bytes + new_size) > self._max_branding_cache_bytes:
            evicted_rid, evicted_size = self._branding_lru.popitem(last=False)
            self._branding_cache_bytes = max(0, self._branding_cache_bytes - evicted_size)
            evicted_room = self._rooms.get(evicted_rid)
            if evicted_room is not None:
                evicted_room.branding_bytes = b""
                evicted_room.branding_slots.clear()
                evicted_room.branding_slot_versions.clear()
                evicted_room.branding_version = ""
                evicted_room.branding_layout = "single"
                evicted_room.branding_media_type = "image/jpeg"
                evicted_room.branding_stinger_hash = ""
                if evicted_room.branding_mode == "custom":
                    evicted_room.branding_mode = "global"
                evicted_room.revision += 1
                evicted_room.updated_at = utc_now_iso()
                evicted_room.has_activity = self._compute_has_activity(evicted_room)

    def _reset_room_branding(
        self,
        room: _RoomChannel,
        *,
        reset_seq_and_pin: bool = True,
        reset_theme: bool = True,
    ) -> None:
        self._evict_room_branding_cache(room.room_id)
        room.branding_bytes = b""
        room.branding_slots.clear()
        room.branding_slot_versions.clear()
        room.branding_version = ""
        room.branding_mode = "global"
        room.branding_layout = "single"
        room.branding_media_type = "image/jpeg"
        room.branding_jingle_bytes = b""
        room.branding_jingle_media_type = ""
        room.branding_stinger_hash = ""
        if reset_seq_and_pin:
            room.branding_seq = 0
            room.branding_pin_tag = ""
            room.brand_drop_seq = 0
            room.brand_drop_kind = "confetti"
        if reset_theme:
            room.venue_mode = "default"
            room.brand_color_a = ""
            room.brand_color_b = ""
            room.brand_color_surface = ""
            room.event_title = ""
            room.event_ticker = ""
            room.branding_studio = default_branding_studio_config()
            room.branding_fx_packed = BRANDING_FX_DEFAULT
            room.branding_extras_packed = BRANDING_EXTRAS_DEFAULT
            room.brand_drop_kind = "confetti"

    def _reset_room_policy_and_queue(
        self,
        room: _RoomChannel,
        *,
        reset_guest_limit: bool = True,
        clear_setlists: bool = True,
    ) -> None:
        room.slots.clear()
        room.ordered_seqs.clear()
        self._release_room_dyn_slots(room.room_id)
        room.host_only_control = False
        if reset_guest_limit:
            room.guest_max_items = 2
        room.event_sync_enabled = False
        room.event_started_at_epoch = 0.0
        room.upvote_queue_enabled = False
        room.auto_skip_on_error = False
        room.last_auto_skip_notice = ""
        room.last_auto_skip_at = ""
        room.auto_dj_mode = "global"
        room.auto_dj_url = ""
        room.auto_dj_title = ""
        room.visualizer_mode = "inherit"
        room.lightshow_preset = "inherit"
        room.stereo_mode = "inherit"
        room.aspect_mode = "inherit"
        room.ambilight_preset = "inherit"
        room.display_seq = 0
        room.display_pin_tag = ""
        room.reactions_enabled = True
        room.guest_dsp_allowed = True
        room.reaction_seq = 0
        room.reaction_pin_tag = ""
        room.last_reaction_kind = ""
        room.last_reaction_by = ""
        room.last_reaction_at = ""
        room.cue_seq = 0
        room.cue_pin_tag = ""
        room.active_cue_name = ""
        room.fade_seconds = 1.5
        room.light_intensity = 1.0
        room.light_speed = 1.0
        room.show_bpm = 0.0
        room.fixture_mask = 31
        room.blackout_active = False
        room.curtain_active = False
        room.screen_brightness = 1.0
        room.audio_ducking = False
        room.countdown_title = ""
        room.countdown_until_unix = 0.0
        room.program_mixer_enabled = False
        room.program_mixer_url = ""
        room.playback_transport = "playing"
        room.transport_seq = 0
        room.transport_paused = False
        room.transport_position_sec = 0.0
        room.transport_updated_at_unix = 0.0
        room.transport_seek_seq = 0
        room.transport_volume = -1.0
        room.transport_pin_tag = ""
        room.vote_skip_threshold = 0
        room.repeat_queue = False
        room.discord_notify_now_playing = False
        if clear_setlists:
            room.saved_setlists.clear()
        room.active_poll = None
        room.cues.clear()
        room.session_history.clear()
        self._reset_room_moderation(room, keep_admin=False)
        self._reset_room_branding(room, reset_seq_and_pin=True)

    @staticmethod
    def _reset_room_moderation(room: _RoomChannel, *, keep_admin: bool = True) -> None:
        room.room_spawn_protection = "inherit"
        room.room_control_booth_lock = "inherit"
        room.room_panic_lockdown = "inherit"
        room.room_group_control_mode = "inherit"
        room.room_staff.clear()
        room.room_vip_auto_approve.clear()
        room.room_blocked_users.clear()
        room.room_broadcast_text = ""
        if not keep_admin:
            room.moderation_seq = 0
            room.moderation_pin_tag = ""
            room.moderation_match_mode = "hash"
            room.moderation_hash_salt = ""
            room.admin_room_staff.clear()
            room.room_broadcast_seq = 0

    @staticmethod
    def _ensure_not_shutdown(room: _RoomChannel) -> None:
        if room.room_shutdown:
            reason = f" Reason: {room.room_shutdown_reason}" if room.room_shutdown_reason else ""
            raise RoomError(
                f"Room {room.room_id} is shut down by server administrator.{reason}",
                status_code=403,
            )

    def _check_expiry(self, room: _RoomChannel) -> bool:
        if room.room_shutdown:
            return False
        now = self._clock()
        has_state = bool(
            room.has_activity
            or room.auto_skip_on_error
            or room.branding_bytes
            or room.branding_slots
            or room.branding_mode != "global"
            or room.branding_layout != "single"
            or room.venue_mode != "default"
            or room.brand_color_a
            or room.brand_color_b
            or room.brand_color_surface
            or room.event_title
            or room.event_ticker
            or room.branding_fx_packed != BRANDING_FX_DEFAULT
            or room.branding_extras_packed != BRANDING_EXTRAS_DEFAULT
            or room.brand_drop_seq > 0
            or bool(room.branding_jingle_bytes)
            or bool(room.branding_stinger_hash)
            or room.auto_dj_mode != "global"
            or room.visualizer_mode != "inherit"
            or room.lightshow_preset != "inherit"
            or room.stereo_mode != "inherit"
            or room.aspect_mode != "inherit"
            or room.ambilight_preset != "inherit"
            or room.room_spawn_protection != "inherit"
            or room.room_control_booth_lock != "inherit"
            or room.room_panic_lockdown != "inherit"
            or room.room_group_control_mode != "inherit"
            or room.room_staff
            or room.room_vip_auto_approve
            or room.room_blocked_users
            or room.admin_room_staff
            or room.room_broadcast_text
            or (not room.reactions_enabled)
            or (not room.guest_dsp_allowed)
            or room.reaction_seq > 0
            or room.cue_seq > 0
            or room.active_cue_name
            or room.blackout_active
            or room.curtain_active
            or room.audio_ducking
            or room.countdown_title
            or room.countdown_until_unix > 0.0
            or room.program_mixer_enabled
            or room.playback_transport != "playing"
            or room.transport_paused
            or room.vote_skip_threshold > 0
            or room.repeat_queue
            or room.discord_notify_now_playing
            or room.saved_setlists
            or (room.active_poll is not None)
            or room.cues
        )
        if room.ever_polled and (now - room.last_poll_mono) < DEFAULT_ACTIVE_POLL_WINDOW_SECONDS:
            if has_state:
                room.last_activity_mono = now
            return False

        if room.ever_polled and (now - room.last_poll_mono) >= self._abandoned_clear_seconds:
            room.ever_polled = False
            room.last_poll_mono = -1e9
            if has_state:
                self._reset_room_policy_and_queue(room, reset_guest_limit=True)
                room.pin = ""
                room.room_label = ""
                room.has_activity = False
                room.revision += 1
                room.updated_at = utc_now_iso()
                room.last_activity_mono = now
                return True
            return False

        if not has_state:
            return False

        if (now - room.last_activity_mono) >= self._inactivity_ttl_seconds:
            self._reset_room_policy_and_queue(room, reset_guest_limit=True)
            room.pin = ""
            room.room_label = ""
            room.has_activity = False
            room.ever_polled = False
            room.last_poll_mono = -1e9
            room.revision += 1
            room.updated_at = utc_now_iso()
            room.last_activity_mono = now
            return True
        return False

    def cleanup_expired(self) -> list[int]:
        """Expire abandoned or inactive rooms and return the expired room IDs."""
        expired_ids: list[int] = []
        for rid, room in self._rooms.items():
            if self._check_expiry(room):
                expired_ids.append(rid)
        return expired_ids

    def is_host_only_control(self, room_id: int) -> bool:
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        return bool(room.host_only_control and room.pin)

    def verify_pin(self, room_id: int, pin: str) -> bool:
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        if not room.pin:
            return True
        candidate = (pin or "").strip()
        return hmac.compare_digest(candidate, room.pin)

    def verify_room_pin(
        self,
        room_id: int,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> bool:
        """Verify room PIN using constant-time comparison, optionally requiring a PIN on open rooms."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        if room.pin:
            candidate = (pin or "").strip()
            return hmac.compare_digest(candidate, room.pin)
        return not require_pin_for_host_controls

    @staticmethod
    def _check_host_pin(
        room: _RoomChannel,
        pin: str,
        require_pin_for_host_controls: bool,
        *,
        action_label: str = "host controls",
    ) -> None:
        candidate = (pin or "").strip()
        if room.pin:
            if not hmac.compare_digest(candidate, room.pin):
                raise RoomPinError("Invalid room PIN.", status_code=403)
            return
        if require_pin_for_host_controls:
            raise RoomPinError(f"Room PIN required for {action_label}.", status_code=403)

    def is_room_shutdown(self, room_id: int) -> tuple[bool, str]:
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        return (bool(room.room_shutdown), room.room_shutdown_reason)

    def has_pin(self, room_id: int) -> bool:
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        return bool(room.pin)

    @staticmethod
    def _check_branding_pin(room: _RoomChannel, pin: str, require_pin: bool) -> None:
        candidate = (pin or "").strip()
        if room.pin:
            if not hmac.compare_digest(candidate, room.pin):
                raise RoomPinError("Invalid room PIN.", status_code=403)
            return
        if require_pin:
            raise RoomPinError("Room PIN required for room branding.", status_code=403)

    def check_branding_pin(self, room_id: int, pin: str, *, require_pin: bool = False) -> None:
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._check_branding_pin(room, pin, require_pin)

    def set_room_branding_image(
        self,
        room_id: int,
        jpeg_bytes: bytes,
        *,
        pin: str = "",
        require_pin: bool = False,
    ) -> dict[str, Any]:
        """Store an ephemeral custom JPEG idle poster for a room inside the bounded LRU cache."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_branding_pin(room, pin, require_pin)

        if not isinstance(jpeg_bytes, (bytes, bytearray)) or len(jpeg_bytes) == 0:
            raise RoomError("Branding image payload must not be empty.", status_code=400)
        data = bytes(jpeg_bytes)
        new_size = len(data)
        self._evict_lru_for_branding_size(rid, new_size)

        room.branding_slots.clear()
        room.branding_slot_versions.clear()
        room.branding_layout = "single"
        room.branding_bytes = data
        room.branding_media_type = detect_atlas_media_type(data)
        room.branding_mode = "custom"
        room.branding_version = hashlib.sha256(data).hexdigest()[:16]
        room.branding_seq += 1
        room.branding_pin_tag = compute_room_pin_tag(rid, room.branding_seq, (pin or "").strip() or room.pin)
        self._branding_lru[rid] = new_size
        self._branding_lru.move_to_end(rid)
        self._branding_cache_bytes += new_size

        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = True
        return {
            "room": rid,
            "brandingMode": room.branding_mode,
            "brandingLayout": room.branding_layout,
            "brandingMediaType": room.branding_media_type,
            "brandingVersion": room.branding_version,
            "brandingSeq": room.branding_seq,
            "brandingPinTag": room.branding_pin_tag,
            "sizeBytes": new_size,
            "revision": room.revision,
        }

    def prepare_room_branding_atlas(
        self,
        room_id: int,
        *,
        slot_updates: dict[str, bytes] | None = None,
        clear_slots: list[str] | set[str] | tuple[str, ...] = (),
        venue_mode: VenueMode | None = None,
        brand_color_a: str | None = None,
        brand_color_b: str | None = None,
        brand_color_surface: str | None = None,
        event_title: str | None = None,
        event_ticker: str | None = None,
        branding_studio: dict[str, Any] | None = None,
        pin: str = "",
        require_pin: bool = False,
    ) -> dict[str, Any]:
        """Validate atlas update inputs and build an immutable snapshot for off-thread composition."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_branding_pin(room, pin, require_pin)

        clean_clear: set[str] = set()
        for raw_slot in clear_slots:
            slot_key = str(raw_slot or "").strip().lower()
            if slot_key not in ALL_BRANDING_SLOTS:
                raise RoomError(
                    f"clearSlots entries must be one of: {', '.join(ALL_BRANDING_SLOTS)}.",
                    status_code=400,
                )
            clean_clear.add(slot_key)

        clean_updates: dict[str, bytes] = {}
        for slot_key, payload in (slot_updates or {}).items():
            if slot_key not in ALL_BRANDING_SLOTS:
                raise RoomError(
                    f"Atlas slot must be one of: {', '.join(ALL_BRANDING_SLOTS)}.",
                    status_code=400,
                )
            if not isinstance(payload, (bytes, bytearray)) or len(payload) == 0:
                raise RoomError(f"Atlas slot '{slot_key}' payload must not be empty.", status_code=400)
            clean_updates[slot_key] = bytes(payload)

        next_venue_mode: VenueMode = (
            normalize_venue_mode(venue_mode) if venue_mode is not None else room.venue_mode
        )
        next_color_a = (
            normalize_hex_color(brand_color_a) if brand_color_a is not None else room.brand_color_a
        )
        next_color_b = (
            normalize_hex_color(brand_color_b) if brand_color_b is not None else room.brand_color_b
        )
        next_color_surface = (
            normalize_hex_color(brand_color_surface)
            if brand_color_surface is not None
            else room.brand_color_surface
        )
        next_title = (
            sanitize_text(event_title, 80) if event_title is not None else room.event_title
        )
        next_ticker = (
            sanitize_text(event_ticker, 160) if event_ticker is not None else room.event_ticker
        )
        next_studio = (
            normalize_branding_studio_config(branding_studio, base=room.branding_studio)
            if branding_studio is not None
            else normalize_branding_studio_config(room.branding_studio)
        )

        next_slots = dict(room.branding_slots)
        for s in clean_clear:
            next_slots.pop(s, None)
        next_slots.update(clean_updates)

        return {
            "slots": next_slots,
            "venue_mode": next_venue_mode,
            "brand_color_a": next_color_a,
            "brand_color_b": next_color_b,
            "brand_color_surface": next_color_surface,
            "event_title": next_title,
            "event_ticker": next_ticker,
            "branding_studio": next_studio,
        }

    def set_room_branding_atlas(
        self,
        room_id: int,
        *,
        slot_updates: dict[str, bytes] | None = None,
        clear_slots: list[str] | set[str] | tuple[str, ...] = (),
        venue_mode: VenueMode | None = None,
        brand_color_a: str | None = None,
        brand_color_b: str | None = None,
        brand_color_surface: str | None = None,
        event_title: str | None = None,
        event_ticker: str | None = None,
        branding_studio: dict[str, Any] | None = None,
        compose_fn: Callable[..., bytes],
        pin: str = "",
        require_pin: bool = False,
    ) -> dict[str, Any]:
        """Update individual atlas slots/theme/studio, recompose 2048x2048 JPEG/PNG, and cache in bounded LRU."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        prepared = self.prepare_room_branding_atlas(
            rid,
            slot_updates=slot_updates,
            clear_slots=clear_slots,
            venue_mode=venue_mode,
            brand_color_a=brand_color_a,
            brand_color_b=brand_color_b,
            brand_color_surface=brand_color_surface,
            event_title=event_title,
            event_ticker=event_ticker,
            branding_studio=branding_studio,
            pin=pin,
            require_pin=require_pin,
        )
        next_slots: dict[str, bytes] = prepared["slots"]
        next_venue_mode: VenueMode = prepared["venue_mode"]
        next_color_a: str = prepared["brand_color_a"]
        next_color_b: str = prepared["brand_color_b"]
        next_color_surface: str = prepared["brand_color_surface"]
        next_title: str = prepared["event_title"]
        next_ticker: str = prepared["event_ticker"]
        next_studio: dict[str, Any] = prepared["branding_studio"]

        atlas_bytes = bytes(
            compose_fn(
                slots=next_slots,
                venue_mode=next_venue_mode,
                brand_color_a=next_color_a,
                brand_color_b=next_color_b,
                brand_color_surface=next_color_surface,
                event_title=next_title,
                event_ticker=next_ticker,
                branding_studio=next_studio,
            )
        )
        if not atlas_bytes:
            raise RoomError("Composed atlas image must not be empty.", status_code=500)

        total_size = len(atlas_bytes) + sum(len(v) for v in next_slots.values())
        self._evict_lru_for_branding_size(rid, total_size)

        room.branding_slots = next_slots
        room.branding_slot_versions = {
            k: hashlib.sha256(v).hexdigest()[:16] for k, v in next_slots.items()
        }
        room.branding_bytes = atlas_bytes
        room.branding_media_type = detect_atlas_media_type(atlas_bytes)
        room.branding_layout = "atlas2048"
        room.branding_mode = "custom"
        room.branding_version = hashlib.sha256(atlas_bytes).hexdigest()[:16]
        room.branding_seq += 1
        room.branding_pin_tag = compute_room_pin_tag(rid, room.branding_seq, (pin or "").strip() or room.pin)
        room.venue_mode = next_venue_mode
        room.brand_color_a = next_color_a
        room.brand_color_b = next_color_b
        room.brand_color_surface = next_color_surface
        room.event_title = next_title
        room.event_ticker = next_ticker
        if branding_studio is not None:
            fx_packed, extras_packed = pack_branding_studio(next_studio)
            room.branding_studio = next_studio
            room.branding_fx_packed = fx_packed
            room.branding_extras_packed = extras_packed
            room.brand_drop_kind = str(next_studio.get("brandDropKind") or "confetti")

        self._branding_lru[rid] = total_size
        self._branding_lru.move_to_end(rid)
        self._branding_cache_bytes += total_size

        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = True
        return {
            "room": rid,
            "brandingMode": room.branding_mode,
            "brandingLayout": room.branding_layout,
            "brandingMediaType": room.branding_media_type,
            "brandingVersion": room.branding_version,
            "brandingSeq": room.branding_seq,
            "brandingPinTag": room.branding_pin_tag,
            "sizeBytes": len(atlas_bytes),
            "cacheBytes": total_size,
            "venueMode": room.venue_mode,
            "brandColorA": room.brand_color_a,
            "brandColorB": room.brand_color_b,
            "brandColorSurface": room.brand_color_surface,
            "eventTitle": room.event_title,
            "eventTicker": room.event_ticker,
            "brandingFxPacked": room.branding_fx_packed,
            "brandingExtrasPacked": room.branding_extras_packed,
            "brandingStudio": normalize_branding_studio_config(room.branding_studio),
            "slots": sorted(room.branding_slots.keys()),
            "revision": room.revision,
        }

    def update_room_branding_atlas_bytes(self, room_id: int, atlas_bytes: bytes) -> dict[str, Any]:
        """Atomically replace recomposed atlas bytes on an active atlas2048 room without re-bumping brandingSeq."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        data = bytes(atlas_bytes)
        if not data:
            raise RoomError("Composed atlas image must not be empty.", status_code=500)
        total_size = len(data) + sum(len(v) for v in room.branding_slots.values())
        self._evict_lru_for_branding_size(rid, total_size)
        room.branding_bytes = data
        room.branding_media_type = detect_atlas_media_type(data)
        room.branding_layout = "atlas2048"
        room.branding_version = hashlib.sha256(data).hexdigest()[:16]
        self._branding_lru[rid] = total_size
        self._branding_lru.move_to_end(rid)
        self._branding_cache_bytes += total_size
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "brandingVersion": room.branding_version,
            "brandingMediaType": room.branding_media_type,
            "sizeBytes": len(data),
            "revision": room.revision,
        }

    def set_room_venue_theme(
        self,
        room_id: int,
        *,
        venue_mode: VenueMode | None = None,
        brand_color_a: str | None = None,
        brand_color_b: str | None = None,
        brand_color_surface: str | None = None,
        event_title: str | None = None,
        event_ticker: str | None = None,
        branding_studio: dict[str, Any] | None = None,
        pin: str = "",
        require_pin: bool = False,
        bump_branding_seq: bool = True,
    ) -> dict[str, Any]:
        """Update venue theme & v2 studio fields without re-uploading images."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_branding_pin(room, pin, require_pin)

        next_venue_mode = (
            normalize_venue_mode(venue_mode) if venue_mode is not None else room.venue_mode
        )
        next_color_a = (
            normalize_hex_color(brand_color_a) if brand_color_a is not None else room.brand_color_a
        )
        next_color_b = (
            normalize_hex_color(brand_color_b) if brand_color_b is not None else room.brand_color_b
        )
        next_color_surface = (
            normalize_hex_color(brand_color_surface)
            if brand_color_surface is not None
            else room.brand_color_surface
        )
        next_title = (
            sanitize_text(event_title, 80) if event_title is not None else room.event_title
        )
        next_ticker = (
            sanitize_text(event_ticker, 160) if event_ticker is not None else room.event_ticker
        )
        room.venue_mode = next_venue_mode
        room.brand_color_a = next_color_a
        room.brand_color_b = next_color_b
        room.brand_color_surface = next_color_surface
        room.event_title = next_title
        room.event_ticker = next_ticker
        if branding_studio is not None:
            next_studio = normalize_branding_studio_config(branding_studio, base=room.branding_studio)
            fx_packed, extras_packed = pack_branding_studio(next_studio)
            room.branding_studio = next_studio
            room.branding_fx_packed = fx_packed
            room.branding_extras_packed = extras_packed
            room.brand_drop_kind = str(
                next_studio.get("brandDropKind") or room.brand_drop_kind or "confetti"
            )

        if bump_branding_seq:
            room.branding_seq += 1
            room.branding_pin_tag = compute_room_pin_tag(rid, room.branding_seq, (pin or "").strip() or room.pin)

        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "room": rid,
            "venueMode": room.venue_mode,
            "brandColorA": room.brand_color_a,
            "brandColorB": room.brand_color_b,
            "brandColorSurface": room.brand_color_surface,
            "eventTitle": room.event_title,
            "eventTicker": room.event_ticker,
            "brandingFxPacked": room.branding_fx_packed,
            "brandingExtrasPacked": room.branding_extras_packed,
            "brandingStudio": normalize_branding_studio_config(room.branding_studio),
            "brandingSeq": room.branding_seq,
            "brandingPinTag": room.branding_pin_tag,
            "revision": room.revision,
        }

    def get_room_branding_slot(self, room_id: int, slot: str) -> tuple[bytes, str, str] | None:
        """Return `(image_bytes, version, media_type)` for any cached branding slot."""
        rid = self.validate_room_id(room_id)
        slot_key = (slot or "").strip().lower()
        if slot_key not in ALL_BRANDING_SLOTS:
            raise RoomError(
                f"Branding slot must be one of: {', '.join(ALL_BRANDING_SLOTS)}.",
                status_code=404,
            )
        room = self._rooms[rid]
        self._check_expiry(room)
        data = room.branding_slots.get(slot_key)
        if not data:
            return None
        if rid in self._branding_lru:
            self._branding_lru.move_to_end(rid)
        version = room.branding_slot_versions.get(slot_key) or hashlib.sha256(data).hexdigest()[:16]
        media_type = "image/png" if data.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
        return (data, version, media_type)

    def set_room_branding_mode(
        self,
        room_id: int,
        mode: RoomBrandingMode,
        *,
        pin: str = "",
        clear_image: bool = False,
        reset_theme: bool = False,
        require_pin: bool = False,
    ) -> dict[str, Any]:
        """Switch a room's idle branding mode ('global', 'custom', 'none'), optionally purging its poster."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_branding_pin(room, pin, require_pin)

        if mode not in ("global", "custom", "none"):
            raise RoomError("brandingMode must be 'global', 'custom', or 'none'.", status_code=400)
        if mode == "custom" and (clear_image or not room.branding_bytes):
            raise RoomError("No custom room branding uploaded yet.", status_code=400)

        if clear_image:
            self._evict_room_branding_cache(rid)
            room.branding_bytes = b""
            room.branding_slots.clear()
            room.branding_slot_versions.clear()
            room.branding_version = ""
            room.branding_layout = "single"
            room.branding_media_type = "image/jpeg"
            room.branding_stinger_hash = ""

        if reset_theme:
            room.venue_mode = "default"
            room.brand_color_a = ""
            room.brand_color_b = ""
            room.brand_color_surface = ""
            room.event_title = ""
            room.event_ticker = ""
            room.branding_studio = default_branding_studio_config()
            room.branding_fx_packed = BRANDING_FX_DEFAULT
            room.branding_extras_packed = BRANDING_EXTRAS_DEFAULT
            room.brand_drop_kind = "confetti"
            room.branding_jingle_bytes = b""
            room.branding_jingle_media_type = ""

        room.branding_mode = mode
        room.branding_seq += 1
        room.branding_pin_tag = compute_room_pin_tag(rid, room.branding_seq, (pin or "").strip() or room.pin)
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "room": rid,
            "brandingMode": room.branding_mode,
            "brandingLayout": room.branding_layout,
            "brandingMediaType": room.branding_media_type if room.branding_mode == "custom" else "image/jpeg",
            "brandingVersion": room.branding_version if room.branding_mode == "custom" else "",
            "brandingSeq": room.branding_seq,
            "brandingPinTag": room.branding_pin_tag,
            "hasRoomBranding": bool(room.branding_bytes),
            "revision": room.revision,
        }

    def get_room_branding(self, room_id: int) -> tuple[bytes, str] | None:
        """Return (image_bytes, branding_version) only when the room is actively in 'custom' mode."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        if room.branding_mode != "custom" or not room.branding_bytes:
            return None
        if rid in self._branding_lru:
            self._branding_lru.move_to_end(rid)
        return (room.branding_bytes, room.branding_version)

    def get_room_branding_media_type(self, room_id: int) -> str:
        """Return detected media type ('image/png' or 'image/jpeg') for a room's active custom branding."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        if room.branding_mode == "custom" and room.branding_bytes:
            return detect_atlas_media_type(room.branding_bytes)
        return "image/jpeg"

    def get_room_branding_snapshot(self, room_id: int) -> dict[str, Any]:
        """Return an immutable snapshot of a room's branding state, slots, studio config, and jingle."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        return {
            "room": rid,
            "brandingMode": room.branding_mode,
            "brandingLayout": room.branding_layout,
            "brandingMediaType": room.branding_media_type,
            "hasRoomBranding": bool(room.branding_bytes),
            "venueMode": room.venue_mode,
            "brandColorA": room.brand_color_a,
            "brandColorB": room.brand_color_b,
            "brandColorSurface": room.brand_color_surface,
            "eventTitle": room.event_title,
            "eventTicker": room.event_ticker,
            "brandingStudio": normalize_branding_studio_config(room.branding_studio),
            "slots": dict(room.branding_slots),
            "jingleBytes": bytes(room.branding_jingle_bytes) if room.branding_jingle_bytes else b"",
            "jingleMediaType": room.branding_jingle_media_type,
            "stingerHash": room.branding_stinger_hash,
        }

    def trigger_room_brand_drop(
        self,
        room_id: int,
        *,
        kind: str | None = None,
        pin: str = "",
        require_pin: bool = False,
    ) -> dict[str, Any]:
        """Trigger a synced Brand-Drop particle burst, advancing brandDropSeq and brandingSeq+pinTag."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_branding_pin(room, pin, require_pin)

        eff_kind = normalize_brand_drop_kind(kind) if kind is not None else room.brand_drop_kind
        room.brand_drop_kind = eff_kind
        room.branding_studio = normalize_branding_studio_config(
            {"brandDropKind": eff_kind},
            base=room.branding_studio,
        )
        fx_packed, extras_packed = pack_branding_studio(room.branding_studio)
        room.branding_fx_packed = fx_packed
        room.branding_extras_packed = extras_packed
        room.brand_drop_seq += 1
        room.branding_seq += 1
        room.branding_pin_tag = compute_room_pin_tag(rid, room.branding_seq, (pin or "").strip() or room.pin)
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = True
        return {
            "room": rid,
            "brandDropSeq": room.brand_drop_seq,
            "brandDropKind": room.brand_drop_kind,
            "brandingSeq": room.branding_seq,
            "brandingPinTag": room.branding_pin_tag,
            "brandingExtrasPacked": room.branding_extras_packed,
            "revision": room.revision,
        }

    def set_room_stinger_jingle(
        self,
        room_id: int,
        jingle_bytes: bytes,
        *,
        media_type: str = "",
        pin: str = "",
        require_pin: bool = False,
    ) -> dict[str, Any]:
        """Store or clear an ephemeral stinger audio jingle on a room."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_branding_pin(room, pin, require_pin)

        data = bytes(jingle_bytes or b"")
        room.branding_jingle_bytes = data
        room.branding_jingle_media_type = (media_type or "").strip() if data else ""
        room.branding_stinger_hash = ""
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "room": rid,
            "hasStingerJingle": bool(data),
            "sizeBytes": len(data),
            "mediaType": room.branding_jingle_media_type,
            "revision": room.revision,
        }

    def get_room_stinger_jingle(self, room_id: int) -> bytes:
        """Return the room's ephemeral stinger audio jingle bytes (empty bytes when unset)."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        return bytes(room.branding_jingle_bytes) if room.branding_jingle_bytes else b""

    def set_room_stinger_hash(self, room_id: int, stinger_hash: str) -> None:
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        room.branding_stinger_hash = (stinger_hash or "").strip().lower()[:32]

    def get_room_stinger_hash(self, room_id: int) -> str:
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        return room.branding_stinger_hash

    def enqueue_room_stinger(
        self,
        room_id: int,
        *,
        stinger_url: str,
        stinger_hash: str,
        title: str = "Brand Intro",
        duration: float = 6.0,
        pin: str = "",
        require_pin: bool = False,
    ) -> RoomMediaTarget:
        """Record the active stinger hash and enqueue the 6s HD Brand Intro as playNow."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_branding_pin(room, pin, require_pin)

        clean_hash = (stinger_hash or "").strip().lower()[:32]
        room.branding_stinger_hash = clean_hash
        target = self.enqueue(
            rid,
            source_url=stinger_url,
            public_source_url=stinger_url,
            title=sanitize_text(title, 160) or "Brand Intro",
            duration=max(0.0, float(duration or 6.0)),
            media_type="video",
            preferred_backend="auto",
            submitted_by="Brand Studio",
            pin=room.pin or pin,
            play_now=True,
        )
        target.stinger_hash = clean_hash
        return target

    def apply_brand_kit_to_room(
        self,
        room_id: int,
        kit_payload: dict[str, Any],
        atlas_bytes: bytes,
        *,
        pin: str = "",
        require_pin: bool = False,
    ) -> dict[str, Any]:
        """Atomically load a saved Brand-Kit (slots, jingle, colors, studio, atlas) onto a room."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_branding_pin(room, pin, require_pin)

        data = bytes(atlas_bytes)
        if not data:
            raise RoomError("Composed Brand-Kit atlas must not be empty.", status_code=500)

        raw_slots = kit_payload.get("slotBytes") if isinstance(kit_payload, dict) else {}
        slot_bytes: dict[str, bytes] = {
            str(k).strip().lower(): bytes(v)
            for k, v in (raw_slots or {}).items()
            if str(k).strip().lower() in ALL_BRANDING_SLOTS and v
        }
        total_size = len(data) + sum(len(v) for v in slot_bytes.values())
        self._evict_lru_for_branding_size(rid, total_size)

        next_venue = normalize_venue_mode(str(kit_payload.get("venueMode") or "default"))
        next_color_a = normalize_hex_color(str(kit_payload.get("brandColorA") or ""))
        next_color_b = normalize_hex_color(str(kit_payload.get("brandColorB") or ""))
        next_color_surface = normalize_hex_color(str(kit_payload.get("brandColorSurface") or ""))
        next_title = sanitize_text(str(kit_payload.get("eventTitle") or ""), 80)
        next_ticker = sanitize_text(str(kit_payload.get("eventTicker") or ""), 160)
        next_studio = normalize_branding_studio_config(
            kit_payload.get("brandingStudio") if isinstance(kit_payload.get("brandingStudio"), dict) else None
        )
        fx_packed, extras_packed = pack_branding_studio(next_studio)
        jingle_raw = kit_payload.get("jingleBytes")
        jingle_data = bytes(jingle_raw) if isinstance(jingle_raw, (bytes, bytearray)) and jingle_raw else b""
        jingle_mt = str(kit_payload.get("jingleMediaType") or "").strip() if jingle_data else ""

        room.branding_slots = slot_bytes
        room.branding_slot_versions = {
            k: hashlib.sha256(v).hexdigest()[:16] for k, v in slot_bytes.items()
        }
        room.branding_bytes = data
        room.branding_media_type = detect_atlas_media_type(data)
        room.branding_layout = "atlas2048"
        room.branding_mode = "custom"
        room.branding_version = hashlib.sha256(data).hexdigest()[:16]
        room.venue_mode = next_venue
        room.brand_color_a = next_color_a
        room.brand_color_b = next_color_b
        room.brand_color_surface = next_color_surface
        room.event_title = next_title
        room.event_ticker = next_ticker
        room.branding_studio = next_studio
        room.branding_fx_packed = fx_packed
        room.branding_extras_packed = extras_packed
        room.brand_drop_kind = str(next_studio.get("brandDropKind") or "confetti")
        room.branding_jingle_bytes = jingle_data
        room.branding_jingle_media_type = jingle_mt
        room.branding_stinger_hash = ""
        room.branding_seq += 1
        room.branding_pin_tag = compute_room_pin_tag(rid, room.branding_seq, (pin or "").strip() or room.pin)

        self._branding_lru[rid] = total_size
        self._branding_lru.move_to_end(rid)
        self._branding_cache_bytes += total_size

        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = True
        return {
            "room": rid,
            "kitId": str(kit_payload.get("id") or ""),
            "kitName": str(kit_payload.get("name") or ""),
            "brandingMode": room.branding_mode,
            "brandingLayout": room.branding_layout,
            "brandingMediaType": room.branding_media_type,
            "brandingVersion": room.branding_version,
            "brandingSeq": room.branding_seq,
            "brandingPinTag": room.branding_pin_tag,
            "sizeBytes": len(data),
            "cacheBytes": total_size,
            "venueMode": room.venue_mode,
            "brandColorA": room.brand_color_a,
            "brandColorB": room.brand_color_b,
            "brandColorSurface": room.brand_color_surface,
            "eventTitle": room.event_title,
            "eventTicker": room.event_ticker,
            "brandingFxPacked": room.branding_fx_packed,
            "brandingExtrasPacked": room.branding_extras_packed,
            "brandingStudio": normalize_branding_studio_config(room.branding_studio),
            "hasStingerJingle": bool(room.branding_jingle_bytes),
            "slots": sorted(room.branding_slots.keys()),
            "revision": room.revision,
        }

    def set_pin(self, room_id: int, new_pin: str, *, current_pin: str = "") -> bool:
        """Set a 4-8 character alphanumeric room PIN or clear it (empty string). Returns True if PIN is now active."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)

        if room.pin and not hmac.compare_digest((current_pin or "").strip(), room.pin):
            raise RoomPinError("Invalid current room PIN.", status_code=403)

        cleaned = (new_pin or "").strip()
        if cleaned and not _PIN_PATTERN.match(cleaned):
            raise RoomPinError(
                "Room PIN must be 4 to 8 alphanumeric characters (A-Z, a-z, 0-9).",
                status_code=400,
            )

        room.pin = cleaned
        if not room.pin:
            room.host_only_control = False
        if room.branding_seq > 0:
            room.branding_pin_tag = compute_room_pin_tag(rid, room.branding_seq, room.pin)
        if room.display_seq > 0:
            room.display_pin_tag = compute_room_pin_tag(rid, room.display_seq, room.pin)
        if room.moderation_seq > 0:
            room.moderation_pin_tag = compute_room_pin_tag(rid, room.moderation_seq, room.pin)
        if room.transport_seq > 0:
            room.transport_pin_tag = compute_room_pin_tag(rid, room.transport_seq, room.pin)
        if room.cue_seq > 0:
            room.cue_pin_tag = compute_room_pin_tag(rid, room.cue_seq, room.pin)
        if room.reaction_seq > 0:
            room.reaction_pin_tag = compute_room_pin_tag(rid, room.reaction_seq, room.pin)
        now = self._clock()
        room.last_activity_mono = now
        room.has_activity = self._compute_has_activity(room)
        room.revision += 1
        room.updated_at = utc_now_iso()
        return bool(room.pin)

    def set_room_label(
        self,
        room_id: int,
        label: str,
        *,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> str:
        """Set or clear an optional human-readable room label (max 60 chars, PIN-protected if locked)."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="room label",
        )
        clean_label = sanitize_text(label, MAX_ROOM_LABEL_LENGTH)
        room.room_label = clean_label
        now = self._clock()
        room.last_activity_mono = now
        room.has_activity = self._compute_has_activity(room)
        room.revision += 1
        room.updated_at = utc_now_iso()
        return clean_label

    def configure_room_policy(
        self,
        room_id: int,
        *,
        host_only_control: bool | None = None,
        guest_max_items: int | None = None,
        event_sync_enabled: bool | None = None,
        upvote_queue_enabled: bool | None = None,
        auto_skip_on_error: bool | None = None,
        auto_dj_mode: AutoDjMode | None = None,
        auto_dj_url: str | None = None,
        auto_dj_title: str | None = None,
        reactions_enabled: bool | None = None,
        guest_dsp_allowed: bool | None = None,
        repeat_queue: bool | None = None,
        discord_notify_now_playing: bool | None = None,
        vote_skip_threshold: int | None = None,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> dict[str, Any]:
        """Configure Host/Guest policy, Watch-Party Event-Sync, Upvote Queue, Party Controls & 3-mode Auto-DJ on a room."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="room settings",
        )

        if host_only_control is True and not room.pin:
            raise RoomError(
                "Enabling host-only mode requires an active room PIN.",
                status_code=400,
            )

        if guest_max_items is not None:
            if isinstance(guest_max_items, bool) or not isinstance(guest_max_items, int):
                raise RoomError("guestMaxItems must be an integer between 0 and 16.", status_code=400)
            if guest_max_items < 0 or guest_max_items > self.slots_per_room:
                raise RoomError(
                    f"guestMaxItems must be between 0 and {self.slots_per_room}.",
                    status_code=400,
                )

        if vote_skip_threshold is not None:
            if isinstance(vote_skip_threshold, bool) or not isinstance(vote_skip_threshold, int):
                raise RoomError(
                    "voteSkipThreshold must be 0 (off) or an integer between 2 and 10.",
                    status_code=400,
                )
            if vote_skip_threshold != 0 and not (2 <= vote_skip_threshold <= 10):
                raise RoomError(
                    "voteSkipThreshold must be 0 (off) or an integer between 2 and 10.",
                    status_code=400,
                )

        # Validate Auto-DJ arguments before mutating any room fields
        clean_dj_url: str | None = None
        if auto_dj_url is not None:
            clean_dj_url = (auto_dj_url or "").strip()[:2048]
            if clean_dj_url and not clean_dj_url.lower().startswith(("http://", "https://")):
                raise RoomError("autoDjUrl must use http:// or https:// scheme.", status_code=400)

        if auto_dj_mode is not None:
            if auto_dj_mode not in ("global", "custom", "off"):
                raise RoomError("autoDjMode must be 'global', 'custom', or 'off'.", status_code=400)
            if auto_dj_mode == "custom":
                effective_custom_url = clean_dj_url if clean_dj_url is not None else room.auto_dj_url
                if not effective_custom_url:
                    raise RoomError("Custom Auto-DJ mode requires a stream URL.", status_code=400)
                if not effective_custom_url.lower().startswith(("http://", "https://")):
                    raise RoomError("autoDjUrl must use http:// or https:// scheme.", status_code=400)

        if guest_max_items is not None:
            room.guest_max_items = guest_max_items

        if host_only_control is not None:
            room.host_only_control = bool(host_only_control)

        if event_sync_enabled is not None:
            was_enabled = room.event_sync_enabled
            room.event_sync_enabled = bool(event_sync_enabled)
            if room.event_sync_enabled and not was_enabled and room.slots and room.event_started_at_epoch <= 0.0:
                room.event_started_at_epoch = float(self._wall_clock())
            elif not room.event_sync_enabled:
                room.event_started_at_epoch = 0.0

        if upvote_queue_enabled is not None:
            room.upvote_queue_enabled = bool(upvote_queue_enabled)
            if room.upvote_queue_enabled:
                self._apply_upvote_sort(room)

        if auto_skip_on_error is not None:
            room.auto_skip_on_error = bool(auto_skip_on_error)

        if reactions_enabled is not None:
            room.reactions_enabled = bool(reactions_enabled)
        if guest_dsp_allowed is not None:
            room.guest_dsp_allowed = bool(guest_dsp_allowed)
        if repeat_queue is not None:
            room.repeat_queue = bool(repeat_queue)
        if discord_notify_now_playing is not None:
            room.discord_notify_now_playing = bool(discord_notify_now_playing)
        if vote_skip_threshold is not None:
            room.vote_skip_threshold = int(vote_skip_threshold)

        if auto_dj_mode is not None:
            room.auto_dj_mode = auto_dj_mode
            if auto_dj_mode in ("global", "off"):
                room.auto_dj_url = ""
                room.auto_dj_title = ""
            else:
                if clean_dj_url is not None:
                    room.auto_dj_url = clean_dj_url
                if auto_dj_title is not None:
                    room.auto_dj_title = sanitize_text(auto_dj_title, 160)
        else:
            if clean_dj_url is not None:
                room.auto_dj_url = clean_dj_url
                if clean_dj_url:
                    room.auto_dj_mode = "custom"
                elif room.auto_dj_mode == "custom":
                    room.auto_dj_mode = "global"
                    if auto_dj_title is None:
                        room.auto_dj_title = ""
            if auto_dj_title is not None:
                room.auto_dj_title = sanitize_text(auto_dj_title, 160)

        now = self._clock()
        room.last_activity_mono = now
        room.has_activity = self._compute_has_activity(room)
        room.revision += 1
        room.updated_at = utc_now_iso()
        auto_dj_active, _eff_url, auto_dj_eff_title = self._effective_auto_dj_for_room(room)
        return {
            "roomLabel": room.room_label,
            "hostOnlyControl": room.host_only_control,
            "guestMaxItems": room.guest_max_items,
            "eventSyncEnabled": room.event_sync_enabled,
            "upvoteQueueEnabled": room.upvote_queue_enabled,
            "autoSkipOnError": room.auto_skip_on_error,
            "repeatQueue": room.repeat_queue,
            "discordNotifyNowPlaying": room.discord_notify_now_playing,
            "voteSkipThreshold": room.vote_skip_threshold,
            "autoDjMode": room.auto_dj_mode,
            "autoDjUrl": room.auto_dj_url,
            "autoDjTitle": room.auto_dj_title,
            "autoDjActive": auto_dj_active,
            "autoDjEffectiveTitle": auto_dj_eff_title,
            "reactionsEnabled": room.reactions_enabled,
            "guestDspAllowed": room.guest_dsp_allowed,
        }

    def set_room_settings(
        self,
        room_id: int,
        *,
        host_only_control: bool | None = None,
        guest_max_items: int | None = None,
        event_sync_enabled: bool | None = None,
        upvote_queue_enabled: bool | None = None,
        auto_skip_on_error: bool | None = None,
        auto_dj_mode: AutoDjMode | None = None,
        auto_dj_url: str | None = None,
        auto_dj_title: str | None = None,
        reactions_enabled: bool | None = None,
        guest_dsp_allowed: bool | None = None,
        repeat_queue: bool | None = None,
        discord_notify_now_playing: bool | None = None,
        vote_skip_threshold: int | None = None,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> dict[str, Any]:
        """Alias for `configure_room_policy()` exposing room policy, party & auto-skip toggles."""
        return self.configure_room_policy(
            room_id,
            host_only_control=host_only_control,
            guest_max_items=guest_max_items,
            event_sync_enabled=event_sync_enabled,
            upvote_queue_enabled=upvote_queue_enabled,
            auto_skip_on_error=auto_skip_on_error,
            auto_dj_mode=auto_dj_mode,
            auto_dj_url=auto_dj_url,
            auto_dj_title=auto_dj_title,
            reactions_enabled=reactions_enabled,
            guest_dsp_allowed=guest_dsp_allowed,
            repeat_queue=repeat_queue,
            discord_notify_now_playing=discord_notify_now_playing,
            vote_skip_threshold=vote_skip_threshold,
            pin=pin,
            require_pin_for_host_controls=require_pin_for_host_controls,
        )

    def set_room_display_controls(
        self,
        room_id: int,
        *,
        visualizer_mode: str | None = None,
        lightshow_preset: str | None = None,
        stereo_mode: str | None = None,
        aspect_mode: str | None = None,
        ambilight_preset: str | None = None,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> dict[str, Any]:
        """Update synced display/show controls on a room and bump `displaySeq` when changed."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="display controls",
        )

        next_vis = (
            normalize_visualizer_mode(visualizer_mode)
            if visualizer_mode is not None
            else room.visualizer_mode
        )
        next_light = (
            normalize_lightshow_preset(lightshow_preset)
            if lightshow_preset is not None
            else room.lightshow_preset
        )
        next_stereo = (
            normalize_stereo_mode(stereo_mode)
            if stereo_mode is not None
            else room.stereo_mode
        )
        next_aspect = (
            normalize_aspect_mode(aspect_mode)
            if aspect_mode is not None
            else room.aspect_mode
        )
        next_ambi = (
            normalize_ambilight_preset(ambilight_preset)
            if ambilight_preset is not None
            else room.ambilight_preset
        )

        changed = (
            next_vis != room.visualizer_mode
            or next_light != room.lightshow_preset
            or next_stereo != room.stereo_mode
            or next_aspect != room.aspect_mode
            or next_ambi != room.ambilight_preset
        )

        room.visualizer_mode = next_vis
        room.lightshow_preset = next_light
        room.stereo_mode = next_stereo
        room.aspect_mode = next_aspect
        room.ambilight_preset = next_ambi

        if changed:
            room.display_seq += 1
            room.display_pin_tag = compute_room_pin_tag(rid, room.display_seq, (pin or "").strip() or room.pin)
            room.revision += 1
            room.updated_at = utc_now_iso()

        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "room": rid,
            "visualizerMode": room.visualizer_mode,
            "lightshowPreset": room.lightshow_preset,
            "stereoMode": room.stereo_mode,
            "aspectMode": room.aspect_mode,
            "ambilightPreset": room.ambilight_preset,
            "displaySeq": room.display_seq,
            "displayPinTag": room.display_pin_tag,
            "revision": room.revision,
        }

    def check_host_pin(
        self,
        room_id: int,
        pin: str = "",
        *,
        require_pin_for_host_controls: bool = False,
        action_label: str = "host controls",
    ) -> None:
        """Validate room existence, active status, and host PIN for privileged room controls."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label=action_label,
        )

    @staticmethod
    def _clamp_finite_float(value: Any, low: float, high: float, field_name: str) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise RoomError(f"{field_name} must be a number.", status_code=400)
        val = float(value)
        if not math.isfinite(val):
            raise RoomError(f"{field_name} must be finite.", status_code=400)
        return max(low, min(high, val))

    @classmethod
    def _sanitize_cue_list(cls, raw_cues: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not isinstance(raw_cues, list):
            raise RoomError("cues must be a list of cue objects.", status_code=400)
        cleaned: list[dict[str, Any]] = []
        for idx, item in enumerate(raw_cues[:8]):
            if not isinstance(item, dict):
                continue
            name = sanitize_text(str(item.get("name") or f"Cue {idx + 1}"), 40) or f"Cue {idx + 1}"
            entry: dict[str, Any] = {"name": name}
            if "fadeSeconds" in item and isinstance(item["fadeSeconds"], (int, float)) and not isinstance(item["fadeSeconds"], bool):
                val = float(item["fadeSeconds"])
                if math.isfinite(val):
                    entry["fadeSeconds"] = round(max(0.0, min(8.0, val)), 2)
            if "lightIntensity" in item and isinstance(item["lightIntensity"], (int, float)) and not isinstance(item["lightIntensity"], bool):
                val = float(item["lightIntensity"])
                if math.isfinite(val):
                    entry["lightIntensity"] = round(max(0.0, min(2.0, val)), 3)
            if "lightSpeed" in item and isinstance(item["lightSpeed"], (int, float)) and not isinstance(item["lightSpeed"], bool):
                val = float(item["lightSpeed"])
                if math.isfinite(val):
                    entry["lightSpeed"] = round(max(0.25, min(3.0, val)), 3)
            if "showBpm" in item and isinstance(item["showBpm"], (int, float)) and not isinstance(item["showBpm"], bool):
                val = float(item["showBpm"])
                if math.isfinite(val):
                    entry["showBpm"] = 0.0 if val <= 0.0 else round(max(40.0, min(220.0, val)), 2)
            if "fixtureMask" in item and isinstance(item["fixtureMask"], int) and not isinstance(item["fixtureMask"], bool):
                entry["fixtureMask"] = max(0, min(31, int(item["fixtureMask"])))
            if "blackoutActive" in item:
                entry["blackoutActive"] = bool(item["blackoutActive"])
            if "curtainActive" in item:
                entry["curtainActive"] = bool(item["curtainActive"])
            if "screenBrightness" in item and isinstance(item["screenBrightness"], (int, float)) and not isinstance(item["screenBrightness"], bool):
                val = float(item["screenBrightness"])
                if math.isfinite(val):
                    entry["screenBrightness"] = round(max(0.1, min(1.5, val)), 3)
            if "audioDucking" in item:
                entry["audioDucking"] = bool(item["audioDucking"])
            for color_key in ("brandColorA", "brandColorB"):
                raw_col = str(item.get(color_key) or "").strip()
                if raw_col and _HEX_COLOR_PATTERN.match(raw_col):
                    entry[color_key] = raw_col.upper()
            cleaned.append(entry)
        return cleaned

    def set_show_state(
        self,
        room_id: int,
        *,
        active_cue_name: str | None = None,
        fade_seconds: float | None = None,
        light_intensity: float | None = None,
        light_speed: float | None = None,
        show_bpm: float | None = None,
        fixture_mask: int | None = None,
        blackout_active: bool | None = None,
        curtain_active: bool | None = None,
        screen_brightness: float | None = None,
        audio_ducking: bool | None = None,
        countdown_title: str | None = None,
        countdown_until_unix: float | None = None,
        countdown_seconds: float | None = None,
        cues: list[dict[str, Any]] | None = None,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> dict[str, Any]:
        """Update live Show-Design parameters on a room, bump `cueSeq`, and return updated state fields."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="show controls",
        )

        if active_cue_name is not None:
            room.active_cue_name = sanitize_text(active_cue_name, 60)
        if fade_seconds is not None:
            room.fade_seconds = round(self._clamp_finite_float(fade_seconds, 0.0, 8.0, "fadeSeconds"), 3)
        if light_intensity is not None:
            room.light_intensity = round(self._clamp_finite_float(light_intensity, 0.0, 2.0, "lightIntensity"), 3)
        if light_speed is not None:
            room.light_speed = round(self._clamp_finite_float(light_speed, 0.25, 3.0, "lightSpeed"), 3)
        if show_bpm is not None:
            if isinstance(show_bpm, bool) or not isinstance(show_bpm, (int, float)):
                raise RoomError("showBpm must be a number.", status_code=400)
            bpm_val = float(show_bpm)
            if not math.isfinite(bpm_val):
                raise RoomError("showBpm must be finite.", status_code=400)
            room.show_bpm = 0.0 if bpm_val <= 0.0 else round(max(40.0, min(220.0, bpm_val)), 2)
        if fixture_mask is not None:
            if isinstance(fixture_mask, bool) or not isinstance(fixture_mask, int):
                raise RoomError("fixtureMask must be an integer between 0 and 31.", status_code=400)
            room.fixture_mask = max(0, min(31, int(fixture_mask)))
        if blackout_active is not None:
            room.blackout_active = bool(blackout_active)
        if curtain_active is not None:
            room.curtain_active = bool(curtain_active)
        if screen_brightness is not None:
            room.screen_brightness = round(
                self._clamp_finite_float(screen_brightness, 0.1, 1.5, "screenBrightness"),
                3,
            )
        if audio_ducking is not None:
            room.audio_ducking = bool(audio_ducking)
        if countdown_title is not None:
            room.countdown_title = sanitize_text(countdown_title, 60)
        if countdown_until_unix is not None:
            if isinstance(countdown_until_unix, bool) or not isinstance(countdown_until_unix, (int, float)):
                raise RoomError("countdownUntilUnix must be a number.", status_code=400)
            ts_val = float(countdown_until_unix)
            if not math.isfinite(ts_val):
                raise RoomError("countdownUntilUnix must be finite.", status_code=400)
            room.countdown_until_unix = round(max(0.0, ts_val), 3)
        elif countdown_seconds is not None:
            sec_val = self._clamp_finite_float(countdown_seconds, 0.0, 86400.0, "countdownSeconds")
            room.countdown_until_unix = round(float(self._wall_clock()) + sec_val, 3) if sec_val > 0.0 else 0.0
        if cues is not None:
            room.cues = self._sanitize_cue_list(cues)

        room.cue_seq += 1
        room.cue_pin_tag = compute_room_pin_tag(rid, room.cue_seq, (pin or "").strip() or room.pin)
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "room": rid,
            "cueSeq": room.cue_seq,
            "cuePinTag": room.cue_pin_tag,
            "activeCueName": room.active_cue_name,
            "fadeSeconds": room.fade_seconds,
            "lightIntensity": room.light_intensity,
            "lightSpeed": room.light_speed,
            "showBpm": room.show_bpm,
            "fixtureMask": room.fixture_mask,
            "blackoutActive": room.blackout_active,
            "curtainActive": room.curtain_active,
            "screenBrightness": room.screen_brightness,
            "audioDucking": room.audio_ducking,
            "countdownTitle": room.countdown_title,
            "countdownUntilUnix": room.countdown_until_unix,
            "cues": [dict(c) for c in room.cues],
            "revision": room.revision,
        }

    def apply_transport_command(
        self,
        room_id: int,
        action: Literal["play", "pause", "toggle", "seek", "volume", "restart", "skip"],
        *,
        position_sec: float | None = None,
        volume: float | None = None,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> dict[str, Any]:
        """Apply PIN-protected Spotify-Connect transport command (`play`, `pause`, `toggle`, `seek`, `volume`, `restart`, `skip`)."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="transport controls",
        )
        clean_action = (action or "").strip().lower()
        if clean_action not in ("play", "pause", "toggle", "seek", "volume", "restart", "skip"):
            raise RoomError(
                "Transport action must be one of play, pause, toggle, seek, volume, restart, skip.",
                status_code=400,
            )

        wall_now = round(float(self._wall_clock()), 3)
        effective_action = clean_action
        if effective_action == "toggle":
            effective_action = "play" if room.transport_paused else "pause"

        skipped_seq: int | None = None
        active_item = self._get_active_item(room)

        if effective_action == "play":
            if position_sec is not None:
                if isinstance(position_sec, bool) or not isinstance(position_sec, (int, float)) or not math.isfinite(float(position_sec)):
                    raise RoomError("positionSec must be a finite number.", status_code=400)
                pos = max(0.0, float(position_sec))
                if active_item is not None and active_item.duration > 0.0:
                    pos = min(pos, float(active_item.duration))
                room.transport_position_sec = round(pos, 3)
            elif not room.transport_paused and room.transport_updated_at_unix > 0.0:
                room.transport_position_sec = self._current_transport_position(room, wall_now)
            room.transport_paused = False
            room.playback_transport = "playing"
            room.transport_updated_at_unix = wall_now
        elif effective_action == "pause":
            if position_sec is not None:
                if isinstance(position_sec, bool) or not isinstance(position_sec, (int, float)) or not math.isfinite(float(position_sec)):
                    raise RoomError("positionSec must be a finite number.", status_code=400)
                pos = max(0.0, float(position_sec))
                if active_item is not None and active_item.duration > 0.0:
                    pos = min(pos, float(active_item.duration))
                room.transport_position_sec = round(pos, 3)
            else:
                room.transport_position_sec = self._current_transport_position(room, wall_now)
            room.transport_paused = True
            room.playback_transport = "paused"
            room.transport_updated_at_unix = wall_now
        elif effective_action == "seek":
            if position_sec is None or isinstance(position_sec, bool) or not isinstance(position_sec, (int, float)) or not math.isfinite(float(position_sec)):
                raise RoomError("seek requires a finite positionSec value.", status_code=400)
            pos = max(0.0, float(position_sec))
            if active_item is not None and active_item.duration > 0.0:
                pos = min(pos, float(active_item.duration))
            room.transport_position_sec = round(pos, 3)
            room.transport_updated_at_unix = wall_now
            room.transport_seek_seq += 1
        elif effective_action == "volume":
            if volume is None or isinstance(volume, bool) or not isinstance(volume, (int, float)) or not math.isfinite(float(volume)):
                raise RoomError("volume requires a finite float (-1.0 or 0.0..1.0).", status_code=400)
            raw_vol = float(volume)
            room.transport_volume = -1.0 if raw_vol < 0.0 else round(min(1.0, raw_vol), 3)
        elif effective_action == "restart":
            room.transport_paused = False
            room.playback_transport = "playing"
            room.transport_position_sec = 0.0
            room.transport_updated_at_unix = wall_now
            room.transport_seek_seq += 1
            if room.event_sync_enabled and room.slots:
                room.event_started_at_epoch = wall_now
        elif effective_action == "skip":
            ordered = self._sync_ordered_seqs(room)
            if ordered:
                head = ordered[0]
                skipped_seq = head.seq
                room.slots.pop(head.slot, None)
                if head.dyn_slot >= 0 and self._dyn_slots.get(head.dyn_slot) is head:
                    del self._dyn_slots[head.dyn_slot]
                    self._dyn_alloc_order.pop(head.dyn_slot, None)
                room.ordered_seqs = [s for s in room.ordered_seqs if s != head.seq]
                if room.event_sync_enabled:
                    room.event_started_at_epoch = wall_now if room.slots else 0.0
            self._reset_track_transport(room)

        room.transport_seq += 1
        room.transport_pin_tag = compute_room_pin_tag(rid, room.transport_seq, (pin or "").strip() or room.pin)
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "room": rid,
            "action": clean_action,
            "playbackTransport": room.playback_transport,
            "transportSeq": room.transport_seq,
            "transportPaused": room.transport_paused,
            "transportPositionSec": room.transport_position_sec,
            "transportUpdatedAtUnix": room.transport_updated_at_unix,
            "transportSeekSeq": room.transport_seek_seq,
            "transportVolume": room.transport_volume,
            "transportPinTag": room.transport_pin_tag,
            "skippedSeq": skipped_seq,
            "revision": room.revision,
        }

    def apply_transport(
        self,
        room_id: int,
        action: Literal["play", "pause", "toggle", "seek", "volume", "restart", "skip"],
        *,
        position_sec: float | None = None,
        volume: float | None = None,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> dict[str, Any]:
        """Backwards-compatible alias for `apply_transport_command()`."""
        return self.apply_transport_command(
            room_id,
            action,
            position_sec=position_sec,
            volume=volume,
            pin=pin,
            require_pin_for_host_controls=require_pin_for_host_controls,
        )

    def get_upcoming_slot_targets(self, room_id: int, *, limit: int = 2) -> list[RoomMediaTarget]:
        """Return up to `limit` upcoming queue items starting at `ordered[1]`."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        ordered = self._sync_ordered_seqs(room)
        if len(ordered) <= 1:
            return []
        cap = max(0, int(limit))
        return ordered[1 : 1 + cap]

    def toggle_skip_vote(self, room_id: int, *, client_key: str) -> dict[str, Any]:
        """Toggle caller's democratic vote-to-skip on the active Stage track; auto-advance on threshold."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)

        active = self._get_active_item(room)
        if active is None:
            raise RoomError("No active track to vote-skip.", status_code=400)

        clean_key = (client_key or "anon").strip()[:32] or "anon"
        if clean_key in active.skip_voter_keys:
            active.skip_voter_keys.discard(clean_key)
            voted = False
        else:
            active.skip_voter_keys.add(clean_key)
            voted = True

        skip_votes = len(active.skip_voter_keys)
        threshold = int(room.vote_skip_threshold)
        triggered = False
        if voted and threshold >= 2 and skip_votes >= threshold:
            self.advance_queue(rid, bypass_pin=True)
            triggered = True
        else:
            room.revision += 1
            room.updated_at = utc_now_iso()
            room.last_activity_mono = self._clock()
            room.has_activity = self._compute_has_activity(room)

        return {
            "voted": voted,
            "skipVotes": skip_votes,
            "threshold": threshold,
            "triggered": triggered,
            "revision": room.revision,
        }

    def shuffle_queue(
        self,
        room_id: int,
        *,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> dict[str, Any]:
        """Shuffle upcoming queue entries while keeping the active Stage item fixed in place."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="shuffling the queue",
        )

        ordered = self._sync_ordered_seqs(room)
        if len(ordered) <= 2:
            return {"shuffled": 0, "revision": room.revision}

        active = self._get_active_item(room)
        active_seq = active.seq if active is not None else ordered[0].seq
        active_idx = room.ordered_seqs.index(active_seq) if active_seq in room.ordered_seqs else 0
        others = [s for s in room.ordered_seqs if s != active_seq]
        original = list(others)
        rng = random.SystemRandom()
        for _ in range(4):
            rng.shuffle(others)
            if others != original or len(others) < 2:
                break
        new_order = list(others)
        new_order.insert(min(active_idx, len(new_order)), active_seq)
        room.ordered_seqs = new_order

        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {"shuffled": len(others), "revision": room.revision}

    def remove_error_items(
        self,
        room_id: int,
        *,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> dict[str, Any]:
        """Remove all errored items (`playback_status == 'error'`) from the room queue."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="clearing error items",
        )

        active_before = self._get_active_item(room)
        error_slots = [
            (s, tgt)
            for s, tgt in list(room.slots.items())
            if tgt.playback_status == "error"
        ]
        if not error_slots:
            return {"removed": 0, "revision": room.revision}

        removed_seqs: set[int] = set()
        for s, tgt in error_slots:
            del room.slots[s]
            removed_seqs.add(tgt.seq)
            if tgt.dyn_slot >= 0 and self._dyn_slots.get(tgt.dyn_slot) is tgt:
                del self._dyn_slots[tgt.dyn_slot]
                self._dyn_alloc_order.pop(tgt.dyn_slot, None)

        room.ordered_seqs = [seq for seq in room.ordered_seqs if seq not in removed_seqs]
        active_after = self._get_active_item(room)
        if not room.slots:
            room.event_started_at_epoch = 0.0
            self._reset_track_transport(room, has_items=False)
        elif (active_before.seq if active_before else None) != (active_after.seq if active_after else None):
            self._reset_track_transport(room, has_items=True)
            if room.event_sync_enabled:
                room.event_started_at_epoch = float(self._wall_clock())

        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {"removed": len(error_slots), "revision": room.revision}

    def advance_queue(
        self,
        room_id: int,
        *,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
        bypass_pin: bool = False,
    ) -> dict[str, Any]:
        """Advance past the active Stage item, optionally repeating valid non-error items at tail."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        if not bypass_pin:
            self._check_host_pin(
                room,
                pin,
                require_pin_for_host_controls,
                action_label="advancing the queue",
            )

        active = self._get_active_item(room)
        if active is None:
            return {"advanced": False, "repeated": False, "skippedSeq": None, "revision": room.revision}

        room.slots.pop(active.slot, None)
        if active.dyn_slot >= 0 and self._dyn_slots.get(active.dyn_slot) is active:
            del self._dyn_slots[active.dyn_slot]
            self._dyn_alloc_order.pop(active.dyn_slot, None)
        room.ordered_seqs = [s for s in room.ordered_seqs if s != active.seq]

        repeated = False
        if room.repeat_queue and active.playback_status != "error" and active.source_url:
            seq = room.next_seq
            room.next_seq += 1
            preferred_slot = (seq - 1) % self.slots_per_room
            free_slot: int | None = None
            for offset in range(self.slots_per_room):
                cand_slot = (preferred_slot + offset) % self.slots_per_room
                if cand_slot not in room.slots:
                    free_slot = cand_slot
                    break
            slot = free_slot if free_slot is not None else active.slot
            global_slot = rid * self.slots_per_room + slot
            dyn_slot = self._allocate_dyn_slot()
            now_mono = self._clock()
            now_iso = utc_now_iso()
            pin_tag = compute_room_pin_tag(rid, seq, (pin or "").strip() or room.pin)

            requeued = RoomMediaTarget(
                room=rid,
                slot=slot,
                global_slot=global_slot,
                seq=seq,
                source_url=active.source_url,
                public_source_url=active.public_source_url,
                title=active.title,
                artist=active.artist,
                duration=active.duration,
                media_type=active.media_type,
                preferred_backend=active.preferred_backend,
                submitted_by=active.submitted_by,
                added_at=now_iso,
                thumbnail_url=active.thumbnail_url,
                has_thumbnail=active.has_thumbnail,
                has_subtitles=active.has_subtitles,
                play_now=False,
                dyn_slot=dyn_slot,
                enqueued_mono=now_mono,
                pin_tag=pin_tag,
                vocal_reduce=active.vocal_reduce,
                pitch_semitones=active.pitch_semitones,
                playback_speed=active.playback_speed,
                normalize_audio=active.normalize_audio,
                client_key=active.client_key,
                dedication=active.dedication,
                playback_status="ready",
                chapters=[dict(c) for c in active.chapters[:24]],
            )
            overwritten = room.slots.get(slot)
            if overwritten is not None:
                room.ordered_seqs = [s for s in room.ordered_seqs if s != overwritten.seq]
            room.slots[slot] = requeued
            room.ordered_seqs.append(seq)
            self._dyn_slots[dyn_slot] = requeued
            self._dyn_alloc_counter += 1
            self._dyn_alloc_order[dyn_slot] = self._dyn_alloc_counter
            repeated = True

        self._reset_track_transport(room)
        if room.event_sync_enabled:
            room.event_started_at_epoch = float(self._wall_clock()) if room.slots else 0.0

        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "advanced": True,
            "repeated": repeated,
            "skippedSeq": active.seq,
            "revision": room.revision,
        }

    def save_setlist(
        self,
        room_id: int,
        name: str,
        *,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> dict[str, Any]:
        """Save up to 25 current queue items into a named room setlist preset (max 3 presets/room)."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="saving setlists",
        )

        clean_name = sanitize_text(name, 48)
        if not clean_name:
            raise RoomError("Setlist name must not be empty.", status_code=400)

        ordered = self._sync_ordered_seqs(room)
        items_out: list[dict[str, Any]] = []
        for tgt in ordered[:MAX_SETLIST_ITEMS]:
            safe_url = _redact_public_url(tgt.public_source_url or tgt.source_url)
            if not safe_url:
                continue
            items_out.append(
                {
                    "url": safe_url,
                    "title": tgt.title,
                    "artist": tgt.artist,
                    "duration": round(max(0.0, float(tgt.duration or 0.0)), 2),
                    "mediaType": tgt.media_type,
                    "preferredBackend": tgt.preferred_backend,
                    "thumbnailUrl": _redact_public_url(tgt.thumbnail_url) if tgt.thumbnail_url else "",
                    "hasSubtitles": bool(tgt.has_subtitles),
                    "dedication": tgt.dedication,
                }
            )
        if not items_out:
            raise RoomError("Queue is empty; add at least one track before saving a setlist.", status_code=400)

        existing_idx: int | None = None
        for idx, existing in enumerate(room.saved_setlists):
            if str(existing.get("name") or "").lower() == clean_name.lower():
                existing_idx = idx
                break

        if existing_idx is None and len(room.saved_setlists) >= MAX_SAVED_SETLISTS_PER_ROOM:
            raise RoomError(
                f"Maximum {MAX_SAVED_SETLISTS_PER_ROOM} saved setlists per room reached.",
                status_code=400,
            )

        saved_at = utc_now_iso()
        preset_id = (
            str(room.saved_setlists[existing_idx]["id"])
            if existing_idx is not None
            else secrets.token_hex(6)
        )
        record: dict[str, Any] = {
            "id": preset_id,
            "name": clean_name,
            "savedAt": saved_at,
            "items": items_out,
        }
        if existing_idx is not None:
            room.saved_setlists[existing_idx] = record
        else:
            room.saved_setlists.append(record)

        room.revision += 1
        room.updated_at = saved_at
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "id": preset_id,
            "name": clean_name,
            "count": len(items_out),
            "savedAt": saved_at,
        }

    def get_setlist_items(
        self,
        room_id: int,
        preset_id: str,
        *,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """Return `(preset_summary, items)` for a saved setlist after host PIN check."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="loading setlists",
        )
        target_id = (preset_id or "").strip()
        for preset in room.saved_setlists:
            if str(preset.get("id") or "") == target_id:
                items = [dict(it) for it in (preset.get("items") or [])[:MAX_SETLIST_ITEMS] if isinstance(it, dict)]
                summary = {
                    "id": str(preset["id"]),
                    "name": str(preset.get("name") or ""),
                    "count": len(items),
                    "savedAt": str(preset.get("savedAt") or ""),
                }
                return summary, items
        raise RoomError(f"Saved setlist '{target_id}' not found.", status_code=404)

    def delete_setlist(
        self,
        room_id: int,
        preset_id: str,
        *,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> bool:
        """Delete a saved setlist preset by ID after host PIN check."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="deleting setlists",
        )
        target_id = (preset_id or "").strip()
        before = len(room.saved_setlists)
        room.saved_setlists = [p for p in room.saved_setlists if str(p.get("id") or "") != target_id]
        if len(room.saved_setlists) == before:
            return False
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return True

    def create_poll(
        self,
        room_id: int,
        question: str,
        options: list[str],
        *,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> dict[str, Any]:
        """Start a RAM-only live audience quick poll with 2..4 non-empty options."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="creating a poll",
        )
        clean_q = sanitize_text(question, MAX_POLL_QUESTION_LENGTH)
        if not clean_q:
            raise RoomError("Poll question must not be empty.", status_code=400)
        if not isinstance(options, list):
            raise RoomError("Poll options must be a list of 2 to 4 choices.", status_code=400)
        clean_opts = [
            opt
            for opt in (sanitize_text(str(raw or ""), MAX_POLL_OPTION_LENGTH) for raw in options)
            if opt
        ]
        if not (MIN_POLL_OPTIONS <= len(clean_opts) <= MAX_POLL_OPTIONS):
            raise RoomError(
                f"Poll must have between {MIN_POLL_OPTIONS} and {MAX_POLL_OPTIONS} non-empty options.",
                status_code=400,
            )

        now_iso = utc_now_iso()
        room.active_poll = RoomPoll(
            id=secrets.token_hex(6),
            question=clean_q,
            options=clean_opts,
            created_at=now_iso,
        )
        room.revision += 1
        room.updated_at = now_iso
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return room.active_poll.to_dict()

    def vote_poll(
        self,
        room_id: int,
        option_index: int,
        *,
        client_key: str,
    ) -> dict[str, Any]:
        """Cast or switch a guest's vote on the room's active quick poll."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        if room.active_poll is None:
            raise RoomError("No active poll in this room.", status_code=404)
        if isinstance(option_index, bool) or not isinstance(option_index, int) or not (0 <= option_index < len(room.active_poll.options)):
            raise RoomError("Invalid poll optionIndex.", status_code=400)

        clean_key = (client_key or "anon").strip()[:32] or "anon"
        room.active_poll.votes_by_client[clean_key] = option_index
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return room.active_poll.to_dict()

    def close_poll(
        self,
        room_id: int,
        *,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> bool:
        """Close and clear the room's active quick poll (host PIN-protected)."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="closing the poll",
        )
        had_poll = room.active_poll is not None
        room.active_poll = None
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return had_poll

    def set_program_mixer_status(self, room_id: int, *, enabled: bool, url: str = "") -> dict[str, Any]:
        """Update cached server Program-Mixer enabled flag and public HLS URL on a room."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        room.program_mixer_enabled = bool(enabled)
        room.program_mixer_url = (url or "").strip()[:2048] if room.program_mixer_enabled else ""
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "room": rid,
            "programMixerEnabled": room.program_mixer_enabled,
            "programMixerUrl": room.program_mixer_url,
            "revision": room.revision,
        }

    def is_program_mixer_enabled(self, room_id: int) -> bool:
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        return bool(room.program_mixer_enabled)

    def get_next_slot_target(self, room_id: int) -> RoomMediaTarget | None:
        """Return the upcoming queue entry (`ordered[1]`) when at least 2 items are queued."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        ordered = self._sync_ordered_seqs(room)
        if len(ordered) >= 2:
            return ordered[1]
        return None

    def toggle_item_vote(
        self,
        room_id: int,
        seq: int,
        client_key: str,
        vote: int,
        *,
        pin: str = "",
    ) -> dict[str, Any] | None:
        """Toggle a per-client RAM-only upvote (vote=1 add, vote=0 remove) and re-sort upcoming items."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        if room.pin and not room.host_only_control:
            if not hmac.compare_digest((pin or "").strip(), room.pin):
                raise RoomPinError("Invalid room PIN.", status_code=403)
        if isinstance(vote, bool) or vote not in (0, 1):
            raise RoomError("Vote must be 1 (upvote) or 0 (remove vote).", status_code=400)

        clean_key = (client_key or "anon").strip()[:32] or "anon"
        target_obj: RoomMediaTarget | None = None
        for tgt in room.slots.values():
            if tgt.seq == seq:
                target_obj = tgt
                break
        if target_obj is None:
            return None

        if vote == 1:
            target_obj.voter_keys.add(clean_key)
            voted = True
        else:
            target_obj.voter_keys.discard(clean_key)
            voted = False

        if room.upvote_queue_enabled:
            self._apply_upvote_sort(room)

        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "seq": seq,
            "votes": len(target_obj.voter_keys),
            "voted": voted,
            "revision": room.revision,
            "state": self.get_state(rid, mark_polled=False),
        }

    def remove_item(
        self,
        room_id: int,
        seq: int,
        *,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> bool:
        """Remove a single item by seq from the room queue, releasing its dynamic slot."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="queue removal",
        )

        active_before = self._get_active_item(room)
        target_slot: int | None = None
        target_obj: RoomMediaTarget | None = None
        for s, tgt in room.slots.items():
            if tgt.seq == seq:
                target_slot = s
                target_obj = tgt
                break
        if target_slot is None or target_obj is None:
            return False

        del room.slots[target_slot]
        if target_obj.dyn_slot >= 0 and self._dyn_slots.get(target_obj.dyn_slot) is target_obj:
            del self._dyn_slots[target_obj.dyn_slot]
            self._dyn_alloc_order.pop(target_obj.dyn_slot, None)
        room.ordered_seqs = [s for s in room.ordered_seqs if s != seq]
        active_after = self._get_active_item(room)
        if not room.slots:
            room.event_started_at_epoch = 0.0
            self._reset_track_transport(room, has_items=False)
        elif (active_before.seq if active_before else None) != (active_after.seq if active_after else None):
            self._reset_track_transport(room, has_items=True)
            if room.event_sync_enabled:
                room.event_started_at_epoch = float(self._wall_clock())

        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return True

    def system_remove_item(self, room_id: int, seq: int) -> RoomMediaTarget | None:
        """Trusted server-automated item removal (e.g. Auto-Skip on Error), bypassing PIN."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        if room.room_shutdown:
            return None

        active_before = self._get_active_item(room)
        was_head = bool(active_before and active_before.seq == seq)

        target_slot: int | None = None
        target_obj: RoomMediaTarget | None = None
        for s, tgt in room.slots.items():
            if tgt.seq == seq:
                target_slot = s
                target_obj = tgt
                break
        if target_slot is None or target_obj is None:
            return None

        del room.slots[target_slot]
        if target_obj.dyn_slot >= 0 and self._dyn_slots.get(target_obj.dyn_slot) is target_obj:
            del self._dyn_slots[target_obj.dyn_slot]
            self._dyn_alloc_order.pop(target_obj.dyn_slot, None)
        room.ordered_seqs = [s for s in room.ordered_seqs if s != seq]
        if not room.slots:
            room.event_started_at_epoch = 0.0
            self._reset_track_transport(room, has_items=False)
        elif was_head:
            self._reset_track_transport(room, has_items=True)
            if room.event_sync_enabled:
                room.event_started_at_epoch = float(self._wall_clock())

        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return target_obj

    def get_ordered_items(self, room_id: int) -> list[RoomMediaTarget]:
        """Return active queued items for `room_id` in display/playback order."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        return self._ordered_items(room)

    def get_item_by_seq(self, room_id: int, seq: int) -> RoomMediaTarget | None:
        """Return a queued room item matching `seq`, or None if absent."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        for tgt in room.slots.values():
            if tgt.seq == seq:
                return tgt
        return None

    def is_auto_skip_enabled(self, room_id: int) -> bool:
        """Return True when opt-in Auto-Skip on Error is enabled for `room_id`."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        return bool(room.auto_skip_on_error)

    def set_auto_skip_notice(self, room_id: int, notice: str) -> None:
        """Store a sanitized runtime auto-skip notice and timestamp on the room."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        clean_notice = sanitize_text(notice, 220)
        now_iso = utc_now_iso()
        room.last_auto_skip_notice = clean_notice
        room.last_auto_skip_at = now_iso if clean_notice else ""
        room.revision += 1
        room.updated_at = now_iso

    def find_duplicate_item(self, room_id: int, url: str) -> tuple[int, RoomMediaTarget] | None:
        """Return `(position_1_based, target)` if `url` matches an active queued item in `room_id`."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        raw_url = (url or "").strip()
        if not raw_url:
            return None
        target_key = canonical_dedupe_key(raw_url)
        if not target_key:
            return None
        for pos, item in enumerate(self._ordered_items(room), start=1):
            if (
                canonical_dedupe_key(item.public_source_url) == target_key
                or canonical_dedupe_key(item.source_url) == target_key
            ):
                return (pos, item)
        return None

    def enrich_item_metadata(
        self,
        room_id: int,
        *,
        dyn_slot: int,
        title: str = "",
        thumbnail_url: str = "",
        has_subtitles: bool | None = None,
        chapters: list[dict[str, Any]] | None = None,
        duration: float = 0.0,
    ) -> bool:
        """Enrich an active room item's metadata (title, thumbnail, subtitles, chapters, duration) after extraction.

        Bumps `room.revision` and `room.updated_at` ONLY when at least one field actually changes.
        """
        if (
            not isinstance(room_id, int)
            or isinstance(room_id, bool)
            or room_id < 0
            or room_id >= self.max_rooms
        ):
            return False
        if isinstance(dyn_slot, bool) or not isinstance(dyn_slot, int) or dyn_slot < 0:
            return False

        room = self._rooms[room_id]
        if self._check_expiry(room):
            return False

        target: RoomMediaTarget | None = None
        cand = self._dyn_slots.get(dyn_slot)
        if cand is not None and cand.room == room_id and room.slots.get(cand.slot) is cand:
            target = cand
        else:
            for item in room.slots.values():
                if item.dyn_slot == dyn_slot:
                    target = item
                    break
        if target is None:
            return False

        changed = False

        clean_new_title = sanitize_text(title, 160)
        if clean_new_title and clean_new_title != target.title:
            cur_title = (target.title or "").strip()
            pub_url = (target.public_source_url or "").strip()
            src_url = (target.source_url or "").strip()
            default_pub = default_title_from_url(pub_url) if pub_url else ""
            default_src = default_title_from_url(src_url) if src_url else ""
            is_replaceable_title = (
                not cur_title
                or cur_title.lower().startswith(("http://", "https://"))
                or cur_title == pub_url
                or cur_title == src_url
                or (bool(default_pub) and cur_title == default_pub)
                or (bool(default_src) and cur_title == default_src)
            )
            if is_replaceable_title:
                target.title = clean_new_title
                for hist in room.session_history:
                    if hist.get("seq") == target.seq:
                        hist["title"] = clean_new_title
                        break
                changed = True

        if not target.thumbnail_url:
            clean_thumb = (thumbnail_url or "").strip()[:2048]
            if (
                clean_thumb
                and clean_thumb.lower().startswith(("http://", "https://"))
                and not any(ord(ch) < 32 or ch.isspace() for ch in clean_thumb)
            ):
                target.thumbnail_url = clean_thumb
                target.has_thumbnail = True
                for hist in room.session_history:
                    if hist.get("seq") == target.seq:
                        hist["thumbnailUrl"] = _redact_public_url(clean_thumb)
                        break
                changed = True

        if has_subtitles is True and not target.has_subtitles:
            target.has_subtitles = True
            changed = True

        if chapters is not None and not target.chapters:
            sanitized_chapters = self._sanitize_chapters(chapters)
            if sanitized_chapters:
                target.chapters = sanitized_chapters
                changed = True

        if (
            target.duration <= 0.0
            and target.media_type != "live"
            and not isinstance(duration, bool)
            and isinstance(duration, (int, float))
        ):
            dur_val = float(duration)
            if math.isfinite(dur_val) and dur_val > 0.0:
                norm_dur = round(min(dur_val, 864000.0), 2)
                target.duration = norm_dur
                for hist in room.session_history:
                    if hist.get("seq") == target.seq:
                        hist["duration"] = norm_dur
                        break
                changed = True

        if not changed:
            return False

        room.revision += 1
        room.updated_at = utc_now_iso()
        return True

    def move_item(
        self,
        room_id: int,
        seq: int,
        direction: Literal["up", "down", "next"],
        *,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> bool:
        """Reorder an existing queue item ('up', 'down', or 'next' to top) and bump revision."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="queue reordering",
        )
        if direction not in ("up", "down", "next"):
            raise RoomError("Move direction must be 'up', 'down', or 'next'.", status_code=400)

        active_before = self._get_active_item(room)
        self._sync_ordered_seqs(room)
        if seq not in room.ordered_seqs:
            return False

        idx = room.ordered_seqs.index(seq)
        if direction == "up":
            if idx > 0:
                room.ordered_seqs[idx - 1], room.ordered_seqs[idx] = (
                    room.ordered_seqs[idx],
                    room.ordered_seqs[idx - 1],
                )
        elif direction == "down":
            if idx < len(room.ordered_seqs) - 1:
                room.ordered_seqs[idx + 1], room.ordered_seqs[idx] = (
                    room.ordered_seqs[idx],
                    room.ordered_seqs[idx + 1],
                )
        elif direction == "next":
            if idx > 0:
                val = room.ordered_seqs.pop(idx)
                room.ordered_seqs.insert(0, val)

        active_after = self._get_active_item(room)
        if (active_before.seq if active_before else None) != (active_after.seq if active_after else None):
            self._reset_track_transport(room, has_items=bool(room.slots))

        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        return True

    def set_room_moderation(
        self,
        room_id: int,
        *,
        match_mode: ModerationMatchMode | None = None,
        room_spawn_protection: str | None = None,
        room_control_booth_lock: str | None = None,
        room_panic_lockdown: str | None = None,
        room_group_control_mode: str | None = None,
        room_staff: Any = None,
        room_vip_auto_approve: Any = None,
        room_blocked_users: Any = None,
        broadcast_text: str | None = None,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> dict[str, Any]:
        """Update PIN-protected live room moderation, group control, rosters, and custom broadcast."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="room moderation",
        )

        try:
            next_mode = (
                normalize_match_mode(match_mode, default=room.moderation_match_mode)
                if match_mode is not None
                else room.moderation_match_mode
            )
            next_spawn = (
                normalize_mod_toggle(room_spawn_protection)
                if room_spawn_protection is not None
                else room.room_spawn_protection
            )
            next_booth = (
                normalize_mod_toggle(room_control_booth_lock)
                if room_control_booth_lock is not None
                else room.room_control_booth_lock
            )
            next_panic = (
                normalize_mod_toggle(room_panic_lockdown)
                if room_panic_lockdown is not None
                else room.room_panic_lockdown
            )
            next_group = (
                normalize_group_control_mode(room_group_control_mode)
                if room_group_control_mode is not None
                else room.room_group_control_mode
            )
            next_staff = (
                normalize_moderation_names(room_staff, max_items=MAX_ROOM_STAFF)
                if room_staff is not None
                else list(room.room_staff)
            )
            next_vip = (
                normalize_moderation_names(room_vip_auto_approve, max_items=MAX_VIP_AUTO_APPROVE)
                if room_vip_auto_approve is not None
                else list(room.room_vip_auto_approve)
            )
            next_blocked = (
                normalize_moderation_names(room_blocked_users, max_items=MAX_BLOCKED_USERS)
                if room_blocked_users is not None
                else list(room.room_blocked_users)
            )
        except ModerationError as exc:
            raise RoomError(str(exc), status_code=exc.status_code) from exc

        room.moderation_match_mode = next_mode
        room.room_spawn_protection = next_spawn
        room.room_control_booth_lock = next_booth
        room.room_panic_lockdown = next_panic
        room.room_group_control_mode = next_group
        room.room_staff = next_staff
        room.room_vip_auto_approve = next_vip
        room.room_blocked_users = next_blocked

        has_any_names = bool(next_staff or next_vip or next_blocked or room.admin_room_staff)
        if next_mode == "hash" and has_any_names and not room.moderation_hash_salt:
            room.moderation_hash_salt = f"room{rid}_{secrets.token_hex(4)}"

        if broadcast_text is not None:
            clean_bc = sanitize_text(broadcast_text, MAX_BROADCAST_TEXT_LEN)
            room.room_broadcast_text = clean_bc
            if clean_bc:
                room.room_broadcast_seq += 1

        room.moderation_seq += 1
        room.moderation_pin_tag = compute_room_pin_tag(rid, room.moderation_seq, (pin or "").strip() or room.pin)
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "room": rid,
            "moderationSeq": room.moderation_seq,
            "moderationPinTag": room.moderation_pin_tag,
            "moderationMatchMode": room.moderation_match_mode,
            "moderationHashSalt": room.moderation_hash_salt if room.moderation_match_mode == "hash" else "",
            "roomSpawnProtection": room.room_spawn_protection,
            "roomControlBoothLock": room.room_control_booth_lock,
            "roomPanicLockdown": room.room_panic_lockdown,
            "roomGroupControlMode": room.room_group_control_mode,
            "roomStaffNames": list(room.room_staff),
            "roomVipNames": list(room.room_vip_auto_approve),
            "roomBlockedNames": list(room.room_blocked_users),
            "roomBroadcastSeq": room.room_broadcast_seq,
            "roomBroadcastText": room.room_broadcast_text,
            "revision": room.revision,
        }

    def clear_room_moderation(
        self,
        room_id: int,
        *,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> dict[str, Any]:
        """Clear temporary event moderation overrides (PIN-checked). Cannot lift admin roomShutdown."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="clearing room moderation",
        )

        self._reset_room_moderation(room, keep_admin=True)
        room.moderation_seq += 1
        room.moderation_pin_tag = compute_room_pin_tag(rid, room.moderation_seq, (pin or "").strip() or room.pin)
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "room": rid,
            "moderationSeq": room.moderation_seq,
            "moderationPinTag": room.moderation_pin_tag,
            "revision": room.revision,
        }

    def admin_shutdown_room(self, room_id: int, *, reason: str = "") -> dict[str, Any]:
        """Authoritatively shut down a room (Creator/Admin kill-switch, cannot be bypassed by PIN)."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        room.room_shutdown = True
        room.room_shutdown_reason = sanitize_text(reason, MAX_SHUTDOWN_MESSAGE_LEN)
        room.moderation_seq += 1
        room.moderation_pin_tag = compute_room_pin_tag(rid, room.moderation_seq, room.pin)
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "room": rid,
            "roomShutdown": True,
            "roomShutdownReason": room.room_shutdown_reason,
            "revision": room.revision,
        }

    def admin_reopen_room(self, room_id: int) -> dict[str, Any]:
        """Lift an administrative room shutdown."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        now = self._clock()
        room.room_shutdown = False
        room.room_shutdown_reason = ""
        if room.ever_polled and (now - room.last_poll_mono) >= self._abandoned_clear_seconds:
            room.ever_polled = False
            room.last_poll_mono = -1e9
        room.moderation_seq += 1
        room.moderation_pin_tag = compute_room_pin_tag(rid, room.moderation_seq, room.pin)
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = now
        room.has_activity = self._compute_has_activity(room)
        return {
            "room": rid,
            "roomShutdown": False,
            "roomShutdownReason": "",
            "revision": room.revision,
        }

    def admin_set_room_staff(self, room_id: int, staff_names: Any) -> dict[str, Any]:
        """Assign server-authoritative adminRoomStaff for a specific lobby without needing Room PIN."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        try:
            names = normalize_moderation_names(staff_names, max_items=MAX_ADMIN_ROOM_STAFF)
        except ModerationError as exc:
            raise RoomError(str(exc), status_code=exc.status_code) from exc

        room.admin_room_staff = names
        if names and room.moderation_match_mode == "hash" and not room.moderation_hash_salt:
            room.moderation_hash_salt = f"room{rid}_{secrets.token_hex(4)}"
        room.moderation_seq += 1
        room.moderation_pin_tag = compute_room_pin_tag(rid, room.moderation_seq, room.pin)
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return {
            "room": rid,
            "adminRoomStaff": list(room.admin_room_staff),
            "revision": room.revision,
        }

    def clear_room(
        self,
        room_id: int,
        *,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> int:
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        self._check_host_pin(
            room,
            pin,
            require_pin_for_host_controls,
            action_label="clearing the room",
        )
        cleared = len(room.slots)
        self._reset_room_policy_and_queue(room, reset_guest_limit=False, clear_setlists=False)
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return cleared

    def admin_clear_room(self, room_id: int) -> int:
        """Admin force-clear a room without PIN (wipes queue, dynamic slots, PIN, label, poll state)."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        cleared = len(room.slots)
        self._reset_room_policy_and_queue(room, reset_guest_limit=True)
        room.pin = ""
        room.room_label = ""
        room.ever_polled = False
        room.last_poll_mono = -1e9
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = self._compute_has_activity(room)
        return cleared

    @staticmethod
    def _compute_clear_remaining_seconds(
        room: _RoomChannel,
        now: float,
        *,
        inactivity_ttl_seconds: float,
        abandoned_clear_seconds: float,
        world_connected: bool,
    ) -> tuple[float, Literal["connected", "abandoned", "web_only"]]:
        inactivity_remaining = max(0.0, inactivity_ttl_seconds - (now - room.last_activity_mono))
        if world_connected:
            return (inactivity_remaining, "connected")
        if room.ever_polled:
            abandoned_remaining = max(0.0, abandoned_clear_seconds - (now - room.last_poll_mono))
            return (min(inactivity_remaining, abandoned_remaining), "abandoned")
        return (inactivity_remaining, "web_only")

    def list_active_rooms_summary(
        self,
        *,
        active_poll_window_seconds: float = DEFAULT_ACTIVE_POLL_WINDOW_SECONDS,
        global_auto_dj_enabled: bool | None = None,
        global_auto_dj_url: str | None = None,
        global_auto_dj_title: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return admin summary of all rooms that have activity or an active VRChat world poll."""
        self.cleanup_expired()
        now = self._clock()
        window = max(0.0, float(active_poll_window_seconds))
        summaries: list[dict[str, Any]] = []
        for rid, room in self._rooms.items():
            world_connected = bool(room.ever_polled and (now - room.last_poll_mono) < window)
            if not (room.has_activity or world_connected):
                continue
            last_poll_ago = int(max(0, round(now - room.last_poll_mono))) if room.ever_polled else None
            remaining, clear_reason = self._compute_clear_remaining_seconds(
                room,
                now,
                inactivity_ttl_seconds=self._inactivity_ttl_seconds,
                abandoned_clear_seconds=self._abandoned_clear_seconds,
                world_connected=world_connected,
            )
            ordered = self._sync_ordered_seqs(room)
            latest_title = ordered[-1].title if ordered else ""
            auto_dj_active, _eff_url, auto_dj_eff_title = self._effective_auto_dj_for_room(
                room,
                global_auto_dj_enabled=global_auto_dj_enabled,
                global_auto_dj_url=global_auto_dj_url,
                global_auto_dj_title=global_auto_dj_title,
            )
            summaries.append(
                {
                    "room": rid,
                    "displayNumber": rid + 1,
                    "roomLabel": room.room_label,
                    "worldConnected": world_connected,
                    "everPolled": bool(room.ever_polled),
                    "lastPollAgoSeconds": last_poll_ago,
                    "autoClearInSeconds": int(max(0, round(remaining))),
                    "autoClearReason": clear_reason,
                    "abandonedClearMinutes": int(round(self._abandoned_clear_seconds / 60.0)),
                    "queueCount": len(room.slots),
                    "pinProtected": bool(room.pin),
                    "hostOnlyControl": room.host_only_control,
                    "eventSyncEnabled": room.event_sync_enabled,
                    "autoDjMode": room.auto_dj_mode,
                    "autoDjUrl": room.auto_dj_url,
                    "autoDjTitle": room.auto_dj_title,
                    "autoDjActive": auto_dj_active,
                    "autoDjEffectiveTitle": auto_dj_eff_title,
                    "brandingMode": room.branding_mode,
                    "brandingLayout": room.branding_layout,
                    "venueMode": room.venue_mode,
                    "eventTitle": room.event_title,
                    "latestTitle": latest_title,
                    "roomShutdown": room.room_shutdown,
                    "roomShutdownReason": room.room_shutdown_reason,
                    "adminRoomStaff": list(room.admin_room_staff),
                    "roomGroupControlMode": room.room_group_control_mode,
                    "roomSpawnProtection": room.room_spawn_protection,
                    "roomControlBoothLock": room.room_control_booth_lock,
                    "roomPanicLockdown": room.room_panic_lockdown,
                    "moderationSeq": room.moderation_seq,
                    "roomBroadcastSeq": room.room_broadcast_seq,
                    "roomBroadcastText": room.room_broadcast_text,
                    "updatedAt": room.updated_at,
                    "revision": room.revision,
                }
            )
        summaries.sort(key=lambda item: (not item["worldConnected"], item["room"]))
        return summaries

    def enqueue(
        self,
        room_id: int,
        *,
        source_url: str,
        public_source_url: str = "",
        title: str = "",
        artist: str = "",
        duration: float = 0.0,
        media_type: MediaType = "video",
        preferred_backend: PreferredBackend = "auto",
        submitted_by: str = "",
        pin: str = "",
        thumbnail_url: str = "",
        has_subtitles: bool = False,
        play_now: bool = False,
        vocal_reduce: bool = False,
        pitch_semitones: int = 0,
        playback_speed: float = 1.0,
        normalize_audio: bool = False,
        client_key: str = "",
        dedication: str = "",
        initial_playback_status: Literal["pending", "ready", "error"] = "ready",
    ) -> RoomMediaTarget:
        """Push a validated media URL into the room's next rotating slot (0..15) and bump revision."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)

        clean_by = sanitize_text(submitted_by, 40)
        clean_client_key = (client_key or "").strip()[:32]
        pin_ok = (not room.pin) or hmac.compare_digest((pin or "").strip(), room.pin)

        if room.host_only_control:
            if not pin_ok:
                if play_now:
                    raise RoomPinError(
                        "Host mode active: guests can only add to the queue.",
                        status_code=403,
                    )
                if room.guest_max_items > 0:
                    if clean_client_key:
                        guest_count = sum(
                            1 for t in room.slots.values() if t.client_key == clean_client_key
                        )
                    elif clean_by:
                        sub_low = clean_by.lower()
                        guest_count = sum(
                            1 for t in room.slots.values() if t.submitted_by.lower() == sub_low
                        )
                    else:
                        guest_count = sum(
                            1 for t in room.slots.values() if not t.client_key and not t.submitted_by
                        )
                    if guest_count >= room.guest_max_items:
                        raise RoomError(
                            f"Guest queue limit reached (max {room.guest_max_items} items).",
                            status_code=429,
                        )
        elif not pin_ok:
            raise RoomPinError("Invalid room PIN.", status_code=403)

        allowed_prefixes = tuple(f"{s}://" for s in ALLOWED_LIVE_SCHEMES)
        clean_source = (source_url or "").strip()
        if not clean_source or not clean_source.lower().startswith(allowed_prefixes):
            allowed_list = ", ".join(allowed_prefixes[:-1]) + f", or {allowed_prefixes[-1]}"
            raise RoomError(
                f"Source URL must use {allowed_list} scheme.",
                status_code=400,
            )

        clean_thumb = (thumbnail_url or "").strip()[:2048]
        if clean_thumb and not clean_thumb.lower().startswith(("http://", "https://")):
            raise RoomError("Thumbnail URL must use http:// or https:// scheme.", status_code=400)

        public_url = _redact_public_url(public_source_url or clean_source)[:2048]
        clean_title = sanitize_text(title, 160) or default_title_from_url(public_url)
        clean_artist = sanitize_text(artist, 120)
        clean_dedication = sanitize_text(dedication, MAX_DEDICATION_LENGTH)

        if isinstance(pitch_semitones, bool) or not isinstance(pitch_semitones, int) or not (-4 <= pitch_semitones <= 4):
            raise RoomError("pitchSemitones must be an integer between -4 and 4.", status_code=400)
        try:
            norm_speed = normalize_playback_speed(playback_speed)
        except ValueError as exc:
            raise RoomError(str(exc), status_code=400) from exc

        has_host_pin = bool(room.pin and hmac.compare_digest((pin or "").strip(), room.pin))
        if not room.guest_dsp_allowed and not has_host_pin:
            vocal_reduce = False
            pitch_semitones = 0
            norm_speed = 1.0
            normalize_audio = False

        was_empty = len(room.slots) == 0
        seq = room.next_seq
        room.next_seq += 1
        slot = (seq - 1) % self.slots_per_room
        global_slot = rid * self.slots_per_room + slot
        now_iso = utc_now_iso()
        now_mono = self._clock()
        dyn_slot = self._allocate_dyn_slot()
        pin_tag = compute_room_pin_tag(rid, seq, pin)

        raw_init_status = (initial_playback_status or "ready").strip().lower()
        norm_playback_status: Literal["pending", "ready", "error"] = (
            raw_init_status  # type: ignore[assignment]
            if raw_init_status in ("pending", "ready", "error")
            else "ready"
        )

        target = RoomMediaTarget(
            room=rid,
            slot=slot,
            global_slot=global_slot,
            seq=seq,
            source_url=clean_source[:2048],
            public_source_url=public_url,
            title=clean_title,
            artist=clean_artist,
            duration=max(0.0, float(duration or 0.0)),
            media_type=media_type,
            preferred_backend=preferred_backend,
            submitted_by=clean_by,
            added_at=now_iso,
            thumbnail_url=clean_thumb,
            has_thumbnail=bool(clean_thumb),
            has_subtitles=bool(has_subtitles),
            play_now=bool(play_now),
            dyn_slot=dyn_slot,
            enqueued_mono=now_mono,
            pin_tag=pin_tag,
            vocal_reduce=bool(vocal_reduce),
            pitch_semitones=pitch_semitones,
            playback_speed=norm_speed,
            normalize_audio=bool(normalize_audio),
            client_key=clean_client_key,
            dedication=clean_dedication,
            playback_status=norm_playback_status,
        )

        active_before = self._get_active_item(room)

        # Auto-DJ is an idle fallback: evict Auto-DJ filler items when a real track takes over
        is_auto_dj_enqueue = clean_by.strip().lower() == "auto-dj"
        if not is_auto_dj_enqueue and room.slots:
            auto_dj_slots = [
                (s_key, tgt)
                for s_key, tgt in room.slots.items()
                if tgt.submitted_by.strip().lower() == "auto-dj"
            ]
            if auto_dj_slots and (bool(play_now) or len(auto_dj_slots) == len(room.slots)):
                evicted_seqs: set[int] = set()
                for s_key, tgt in auto_dj_slots:
                    room.slots.pop(s_key, None)
                    evicted_seqs.add(tgt.seq)
                    if tgt.dyn_slot >= 0 and self._dyn_slots.get(tgt.dyn_slot) is tgt:
                        del self._dyn_slots[tgt.dyn_slot]
                        self._dyn_alloc_order.pop(tgt.dyn_slot, None)
                if evicted_seqs:
                    room.ordered_seqs = [s for s in room.ordered_seqs if s not in evicted_seqs]

        # Enforce single-active Play Now invariant so older items never shadow the new Stage track
        if bool(play_now):
            for existing_item in room.slots.values():
                if existing_item.play_now:
                    existing_item.play_now = False

        overwritten = room.slots.get(slot)
        if overwritten is not None:
            room.ordered_seqs = [s for s in room.ordered_seqs if s != overwritten.seq]

        room.slots[slot] = target
        room.ordered_seqs.append(seq)
        if room.upvote_queue_enabled:
            self._apply_upvote_sort(room)
        self._dyn_slots[dyn_slot] = target
        self._dyn_alloc_counter += 1
        self._dyn_alloc_order[dyn_slot] = self._dyn_alloc_counter
        active_after = self._get_active_item(room)
        if was_empty or bool(play_now) or (active_before is not active_after):
            self._reset_track_transport(room, has_items=True)
        if room.event_sync_enabled and (bool(play_now) or was_empty):
            room.event_started_at_epoch = float(self._wall_clock())
        room.session_history.append(
            {
                "seq": seq,
                "title": clean_title,
                "artist": clean_artist,
                "duration": max(0.0, float(duration or 0.0)),
                "mediaType": media_type,
                "thumbnailUrl": _redact_public_url(clean_thumb) if clean_thumb else "",
                "submittedBy": clean_by,
                "addedAt": now_iso,
                "publicSourceUrl": public_url,
            }
        )
        room.revision += 1
        room.updated_at = now_iso
        room.last_activity_mono = now_mono
        room.has_activity = True
        return target

    def add_reaction(
        self,
        room_id: int,
        kind: str,
        sender_name: str = "",
        *,
        pin: str = "",
        global_enabled: bool = True,
    ) -> dict[str, Any]:
        """Record an allowlisted audience reaction on a room and bump reactionSeq."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)

        if room.pin and not room.host_only_control:
            if not hmac.compare_digest((pin or "").strip(), room.pin):
                raise RoomPinError("Invalid room PIN.", status_code=403)

        if not global_enabled or not room.reactions_enabled:
            raise RoomError("Audience reactions are disabled in this room.", status_code=403)

        clean_kind = (kind or "").strip().lower()
        if clean_kind not in ALLOWED_REACTIONS:
            raise RoomError(
                f"Reaction kind must be one of: {', '.join(ALLOWED_REACTIONS)}.",
                status_code=400,
            )

        clean_by = sanitize_text(sender_name, 40)
        now_iso = utc_now_iso()
        room.reaction_seq += 1
        room.reaction_pin_tag = compute_room_pin_tag(rid, room.reaction_seq, (pin or "").strip() or room.pin)
        room.last_reaction_kind = clean_kind
        room.last_reaction_by = clean_by
        room.last_reaction_at = now_iso
        room.revision += 1
        room.updated_at = now_iso
        room.last_activity_mono = self._clock()
        room.has_activity = True
        return {
            "ok": True,
            "room": rid,
            "reactionSeq": room.reaction_seq,
            "reactionPinTag": room.reaction_pin_tag,
            "kind": room.last_reaction_kind,
            "by": room.last_reaction_by,
            "at": room.last_reaction_at,
            "revision": room.revision,
        }

    def export_session_setlist(
        self,
        room_id: int,
        pin: str = "",
        require_pin_for_host_controls: bool = False,
    ) -> dict[str, Any]:
        """Export sanitized session history (max 100 entries) as M3U and JSON without credentials."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)

        candidate = (pin or "").strip()
        if room.pin and not hmac.compare_digest(candidate, room.pin):
            raise RoomPinError("Invalid room PIN.", status_code=403)
        if room.host_only_control and require_pin_for_host_controls and not room.pin:
            raise RoomPinError("Room PIN required for setlist export.", status_code=403)

        entries: list[dict[str, Any]] = []
        lines: list[str] = ["#EXTM3U", f"#PLAYLIST:VR-Video Room {rid + 1}"]
        for item in room.session_history:
            safe_url = _redact_public_url(str(item.get("publicSourceUrl") or ""))
            if not safe_url:
                continue
            safe_title = sanitize_text(str(item.get("title") or ""), 160) or default_title_from_url(safe_url)
            safe_artist = sanitize_text(str(item.get("artist") or ""), 120)
            dur_val = max(0.0, float(item.get("duration") or 0.0))
            entries.append(
                {
                    "seq": int(item.get("seq") or 0),
                    "title": safe_title,
                    "artist": safe_artist,
                    "duration": dur_val,
                    "submittedBy": sanitize_text(str(item.get("submittedBy") or ""), 40),
                    "addedAt": str(item.get("addedAt") or ""),
                    "url": safe_url,
                }
            )
            dur_int = int(round(dur_val)) if dur_val > 0 else -1
            display_title = f"{safe_artist} - {safe_title}" if safe_artist else safe_title
            display_title = display_title.replace("\r", " ").replace("\n", " ").strip()
            lines.append(f"#EXTINF:{dur_int},{display_title}")
            lines.append(safe_url)

        return {
            "room": rid,
            "count": len(entries),
            "entries": entries,
            "m3u": "\n".join(lines) + "\n",
        }

    def system_apply_autopilot(
        self,
        room_id: int,
        *,
        venue_mode: str = "",
        lightshow_preset: str = "",
        brand_color_a: str = "",
        brand_color_b: str = "",
        event_title: str = "",
        event_ticker: str = "",
        broadcast_text: str = "",
    ) -> dict[str, Any]:
        """Trusted server-side Event-Autopilot update for scheduler rules (bypasses PIN)."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)

        changed_theme = False
        changed_display = False
        changed_mod = False

        clean_venue = (venue_mode or "").strip().lower()
        if clean_venue:
            room.venue_mode = normalize_venue_mode(clean_venue)
            changed_theme = True

        clean_color_a = (brand_color_a or "").strip()
        if clean_color_a:
            room.brand_color_a = normalize_hex_color(clean_color_a)
            changed_theme = True

        clean_color_b = (brand_color_b or "").strip()
        if clean_color_b:
            room.brand_color_b = normalize_hex_color(clean_color_b)
            changed_theme = True

        clean_title = sanitize_text(event_title or "", 80)
        if clean_title:
            room.event_title = clean_title
            changed_theme = True

        clean_ticker = sanitize_text(event_ticker or "", 160)
        if clean_ticker:
            room.event_ticker = clean_ticker
            changed_theme = True

        clean_light = (lightshow_preset or "").strip().lower()
        if clean_light:
            next_light = normalize_lightshow_preset(clean_light)
            if next_light != room.lightshow_preset:
                room.lightshow_preset = next_light
                changed_display = True

        clean_bc = sanitize_text(broadcast_text or "", MAX_BROADCAST_TEXT_LEN)
        if clean_bc:
            room.room_broadcast_text = clean_bc
            room.room_broadcast_seq += 1
            changed_mod = True

        if changed_theme:
            room.branding_seq += 1
            room.branding_pin_tag = compute_room_pin_tag(rid, room.branding_seq, room.pin)
        if changed_display:
            room.display_seq += 1
            room.display_pin_tag = compute_room_pin_tag(rid, room.display_seq, room.pin)
        if changed_mod:
            room.moderation_seq += 1
            room.moderation_pin_tag = compute_room_pin_tag(rid, room.moderation_seq, room.pin)

        if changed_theme or changed_display or changed_mod:
            room.revision += 1
            room.updated_at = utc_now_iso()
            room.last_activity_mono = self._clock()
            room.has_activity = self._compute_has_activity(room)

        return {
            "room": rid,
            "venueMode": room.venue_mode,
            "lightshowPreset": room.lightshow_preset,
            "brandColorA": room.brand_color_a,
            "brandColorB": room.brand_color_b,
            "eventTitle": room.event_title,
            "eventTicker": room.event_ticker,
            "roomBroadcastSeq": room.room_broadcast_seq,
            "roomBroadcastText": room.room_broadcast_text,
            "revision": room.revision,
        }

    def get_connected_rooms(
        self,
        *,
        active_poll_window_seconds: float = DEFAULT_ACTIVE_POLL_WINDOW_SECONDS,
        global_auto_dj_enabled: bool | None = None,
        global_auto_dj_url: str | None = None,
        global_auto_dj_title: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return currently connected (VRChat-polled) rooms for scheduler & Auto-DJ ticks."""
        self.cleanup_expired()
        now = self._clock()
        window = max(0.0, float(active_poll_window_seconds))
        connected: list[dict[str, Any]] = []
        for rid, room in self._rooms.items():
            if room.ever_polled and (now - room.last_poll_mono) < window:
                auto_dj_active, _eff_url, auto_dj_eff_title = self._effective_auto_dj_for_room(
                    room,
                    global_auto_dj_enabled=global_auto_dj_enabled,
                    global_auto_dj_url=global_auto_dj_url,
                    global_auto_dj_title=global_auto_dj_title,
                )
                connected.append(
                    {
                        "room": rid,
                        "queueCount": len(room.slots),
                        "autoDjMode": room.auto_dj_mode,
                        "autoDjUrl": room.auto_dj_url,
                        "autoDjTitle": room.auto_dj_title,
                        "autoDjActive": auto_dj_active,
                        "autoDjEffectiveTitle": auto_dj_eff_title,
                        "eventSyncEnabled": room.event_sync_enabled,
                    }
                )
        return connected

    def is_room_connected(
        self,
        room_id: int,
        *,
        active_poll_window_seconds: float = DEFAULT_ACTIVE_POLL_WINDOW_SECONDS,
    ) -> bool:
        """Return True when room_id has been polled by a VRChat world within the active window."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        if not room.ever_polled:
            return False
        window = max(0.0, float(active_poll_window_seconds))
        return (self._clock() - room.last_poll_mono) < window

    def system_enqueue(
        self,
        room_id: int,
        *,
        source_url: str,
        title: str = "",
        media_type: MediaType = "video",
        submitted_by: str = "Schedule",
        play_now: bool = True,
        enable_event_sync: bool = False,
    ) -> RoomMediaTarget:
        """Trusted server-side enqueue for EventScheduler & Auto-DJ (bypasses guest PIN limits)."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        self._ensure_not_shutdown(room)
        if enable_event_sync:
            room.event_sync_enabled = True
        target = self.enqueue(
            rid,
            source_url=source_url,
            title=title,
            media_type=media_type,
            submitted_by=submitted_by,
            pin=room.pin,
            play_now=play_now,
        )
        if enable_event_sync:
            room.event_started_at_epoch = float(self._wall_clock())
        return target

    def get_slot(self, room_id: int, slot: int) -> RoomMediaTarget | None:
        rid = self.validate_room_id(room_id)
        sid = self.validate_slot(rid, slot)
        room = self._rooms[rid]
        self._check_expiry(room)
        return room.slots.get(sid)

    def get_dynamic_slot(self, dyn_slot: int) -> RoomMediaTarget | None:
        if (
            not isinstance(dyn_slot, int)
            or isinstance(dyn_slot, bool)
            or dyn_slot < 0
            or dyn_slot >= self.max_dynamic_slots
        ):
            raise RoomSlotNotFoundError(
                -1,
                int(dyn_slot) if isinstance(dyn_slot, int) and not isinstance(dyn_slot, bool) else -1,
            )
        target = self._dyn_slots.get(dyn_slot)
        if target is None:
            return None
        owner_room = self._rooms.get(target.room)
        if owner_room is not None and self._check_expiry(owner_room):
            return self._dyn_slots.get(dyn_slot)
        return target

    def get_global_slot(self, global_slot: int) -> RoomMediaTarget | None:
        if (
            not isinstance(global_slot, int)
            or isinstance(global_slot, bool)
            or global_slot < 0
            or global_slot >= (self.max_rooms * self.slots_per_room)
        ):
            return None
        rid = global_slot // self.slots_per_room
        sid = global_slot % self.slots_per_room
        return self.get_slot(rid, sid)

    def set_item_playback_status(
        self,
        room_id: int,
        *,
        dyn_slot: int | None = None,
        slot: int | None = None,
        status: Literal["pending", "ready", "error"],
        error_code: str = "",
        error_message: str = "",
    ) -> bool:
        """Update runtime playback status/error on a queued room item and bump revision only on change."""
        if (
            not isinstance(room_id, int)
            or isinstance(room_id, bool)
            or room_id < 0
            or room_id >= self.max_rooms
        ):
            return False
        clean_status = (status or "").strip().lower()
        if clean_status not in ("pending", "ready", "error"):
            return False

        room = self._rooms[room_id]
        if self._check_expiry(room):
            return False

        target: RoomMediaTarget | None = None
        if dyn_slot is not None and not isinstance(dyn_slot, bool) and int(dyn_slot) >= 0:
            ds_int = int(dyn_slot)
            cand = self._dyn_slots.get(ds_int)
            if cand is not None and cand.room == room_id and room.slots.get(cand.slot) is cand:
                target = cand
            else:
                for item in room.slots.values():
                    if item.dyn_slot == ds_int:
                        target = item
                        break
        elif slot is not None and not isinstance(slot, bool):
            target = room.slots.get(int(slot))

        if target is None:
            return False

        if clean_status == "error":
            new_code = sanitize_text(error_code, 64)
            new_msg = sanitize_text(error_message, 200)
        else:
            new_code = ""
            new_msg = ""

        if (target.playback_status, target.error_code, target.error_message) == (
            clean_status,
            new_code,
            new_msg,
        ):
            return False

        now_iso = utc_now_iso()
        target.playback_status = clean_status  # type: ignore[assignment]
        target.error_code = new_code
        target.error_message = new_msg
        target.error_at = now_iso if clean_status == "error" else ""
        room.revision += 1
        room.updated_at = now_iso
        return True

    def reset_transient_errors_for_network_recovery(self) -> list[tuple[int, RoomMediaTarget]]:
        """Clear transient playback errors across active rooms after WAN IP / network recovery.

        Returns `(room_id, active_item)` pairs for all rooms that currently have an active item
        so the runtime can immediately re-prewarm them on the new egress IP and wake connected worlds.
        """
        permanent_codes = frozenset(
            {
                "GEO_BLOCKED",
                "PRIVATE_OR_UNAVAILABLE",
                "UNSUPPORTED_URL",
                "INVALID_URL",
                "DRM",
                "AGE_RESTRICTED",
            }
        )
        active_targets: list[tuple[int, RoomMediaTarget]] = []
        now_iso = utc_now_iso()
        for rid, room in self._rooms.items():
            if not room.slots:
                continue
            if self._check_expiry(room):
                continue
            room_changed = False
            for item in room.slots.values():
                if item.playback_status == "error" and item.error_code.upper() not in permanent_codes:
                    item.playback_status = "ready"
                    item.error_code = ""
                    item.error_message = ""
                    item.error_at = ""
                    room_changed = True
            if room_changed:
                room.revision += 1
                room.updated_at = now_iso
            active = self._get_active_item(room)
            if active is not None:
                active_targets.append((rid, active))
        return active_targets

    def get_state(
        self,
        room_id: int,
        *,
        mark_polled: bool = True,
        global_auto_dj_enabled: bool | None = None,
        global_auto_dj_url: str | None = None,
        global_auto_dj_title: str | None = None,
        maintenance_state: dict[str, Any] | None = None,
        global_reactions_enabled: bool = True,
        active_listeners: int = 0,
        scene_layer_labels: list[str] | None = None,
        meta_revs: dict[str, int] | None = None,
    ) -> dict[str, Any]:
        """Return Protocol v1 `room_state.schema.json` payload for the given room."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)

        now = self._clock()
        if mark_polled:
            room.last_poll_mono = now
            room.ever_polled = True
            if room.has_activity:
                room.last_activity_mono = now

        world_connected = bool(
            room.ever_polled and (now - room.last_poll_mono) < DEFAULT_ACTIVE_POLL_WINDOW_SECONDS
        )
        last_poll_ago = int(max(0, round(now - room.last_poll_mono))) if room.ever_polled else None

        ordered = self._sync_ordered_seqs(room)
        if len(ordered) >= 2:
            next_target = ordered[1]
            next_slot = next_target.slot
            next_title = next_target.title
            next_prewarm_hint: dict[str, Any] = {
                "slot": next_target.slot,
                "dynSlot": next_target.dyn_slot,
                "seq": next_target.seq,
                "title": next_target.title,
                "mediaType": next_target.media_type,
                "preferredBackend": next_target.preferred_backend,
            }
        else:
            next_slot = -1
            next_title = ""
            next_prewarm_hint = {}
        remaining, _ = self._compute_clear_remaining_seconds(
            room,
            now,
            inactivity_ttl_seconds=self._inactivity_ttl_seconds,
            abandoned_clear_seconds=self._abandoned_clear_seconds,
            world_connected=world_connected,
        )
        expires_dt = datetime.now(timezone.utc) + timedelta(seconds=remaining)
        expires_iso = expires_dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")

        wall_now = round(float(self._wall_clock()), 3)
        server_now_iso = self._epoch_to_iso(wall_now)
        if room.event_sync_enabled and room.event_started_at_epoch > 0.0:
            event_started_unix = round(float(room.event_started_at_epoch), 3)
            event_started_iso: str | None = self._epoch_to_iso(event_started_unix)
        else:
            event_started_unix = 0.0
            event_started_iso = None

        auto_dj_active, _eff_url, auto_dj_eff_title = self._effective_auto_dj_for_room(
            room,
            global_auto_dj_enabled=global_auto_dj_enabled,
            global_auto_dj_url=global_auto_dj_url,
            global_auto_dj_title=global_auto_dj_title,
        )

        mod_mode: ModerationMatchMode = room.moderation_match_mode
        mod_salt = room.moderation_hash_salt if mod_mode == "hash" else ""

        maint = maintenance_state if isinstance(maintenance_state, dict) else {}
        maint_active = bool(maint.get("active", maint.get("maintenanceActive", False)))
        maint_message = (
            str(maint.get("message", maint.get("maintenanceMessage", "")) or "").strip()[:240]
            if maint_active
            else ""
        )
        maint_started = (
            max(0.0, float(maint.get("startedAtUnix", maint.get("maintenanceStartedAtUnix", 0.0)) or 0.0))
            if maint_active
            else 0.0
        )
        maint_expires = (
            max(0.0, float(maint.get("expiresAtUnix", maint.get("maintenanceExpiresAtUnix", 0.0)) or 0.0))
            if maint_active
            else 0.0
        )

        recent_played: list[dict[str, Any]] = []
        seen_recent_urls: set[str] = set()
        for hist in reversed(list(room.session_history)):
            if not isinstance(hist, dict):
                continue
            safe_url = _redact_public_url(str(hist.get("publicSourceUrl") or hist.get("url") or ""))
            if not safe_url:
                continue
            dedupe_k = canonical_dedupe_key(safe_url) or safe_url.lower()
            if dedupe_k in seen_recent_urls:
                continue
            seen_recent_urls.add(dedupe_k)
            raw_mt = str(hist.get("mediaType") or "video").strip().lower()
            mt = raw_mt if raw_mt in ("video", "audio", "live") else "video"
            safe_thumb = _redact_public_url(str(hist.get("thumbnailUrl") or "")) if hist.get("thumbnailUrl") else ""
            recent_played.append(
                {
                    "url": safe_url,
                    "title": sanitize_text(str(hist.get("title") or ""), 160) or default_title_from_url(safe_url),
                    "artist": sanitize_text(str(hist.get("artist") or ""), 120),
                    "mediaType": mt,
                    "duration": round(max(0.0, float(hist.get("duration") or 0.0)), 2),
                    "thumbnailUrl": safe_thumb,
                }
            )
            if len(recent_played) >= MAX_RECENT_PLAYED:
                break

        saved_setlists_summary = [
            {
                "id": str(p.get("id") or ""),
                "name": str(p.get("name") or ""),
                "count": len(p.get("items") or ()),
                "savedAt": str(p.get("savedAt") or ""),
            }
            for p in room.saved_setlists[:MAX_SAVED_SETLISTS_PER_ROOM]
            if isinstance(p, dict) and p.get("id")
        ]

        return {
            "protocolVersion": 1,
            "room": rid,
            "revision": room.revision,
            "updatedAt": room.updated_at,
            "expiresAt": expires_iso,
            "maxSlots": self.slots_per_room,
            "pinProtected": bool(room.pin),
            "worldConnected": world_connected,
            "lastPollAgoSeconds": last_poll_ago,
            "roomLabel": room.room_label,
            "abandonedClearMinutes": int(round(self._abandoned_clear_seconds / 60.0)),
            "hostOnlyControl": room.host_only_control,
            "guestMaxItems": room.guest_max_items,
            "eventSyncEnabled": room.event_sync_enabled,
            "upvoteQueueEnabled": room.upvote_queue_enabled,
            "autoSkipOnError": room.auto_skip_on_error,
            "lastAutoSkipNotice": room.last_auto_skip_notice,
            "lastAutoSkipAt": room.last_auto_skip_at,
            "autoDjMode": room.auto_dj_mode,
            "autoDjUrl": room.auto_dj_url,
            "autoDjTitle": room.auto_dj_title,
            "autoDjActive": auto_dj_active,
            "autoDjEffectiveTitle": auto_dj_eff_title,
            "brandingMode": room.branding_mode,
            "brandingLayout": room.branding_layout,
            "brandingMediaType": (
                room.branding_media_type
                if (room.branding_mode == "custom" and room.branding_bytes)
                else "image/jpeg"
            ),
            "brandingVersion": room.branding_version if room.branding_mode == "custom" else "",
            "brandingSeq": room.branding_seq,
            "brandingPinTag": room.branding_pin_tag,
            "hasRoomBranding": bool(room.branding_bytes),
            "brandingSlots": sorted(room.branding_slots.keys()),
            "venueMode": room.venue_mode,
            "brandColorA": room.brand_color_a,
            "brandColorB": room.brand_color_b,
            "brandColorSurface": room.brand_color_surface,
            "eventTitle": room.event_title,
            "eventTicker": room.event_ticker,
            "brandingFxPacked": room.branding_fx_packed,
            "brandingExtrasPacked": room.branding_extras_packed,
            "brandDropSeq": room.brand_drop_seq,
            "brandDropKind": room.brand_drop_kind,
            "brandingStudio": normalize_branding_studio_config(room.branding_studio),
            "hasStingerJingle": bool(room.branding_jingle_bytes),
            "sceneLayerLabels": normalize_scene_layer_labels(
                scene_layer_labels, fallback_to_defaults=True
            ),
            "visualizerMode": room.visualizer_mode,
            "lightshowPreset": room.lightshow_preset,
            "stereoMode": room.stereo_mode,
            "aspectMode": room.aspect_mode,
            "ambilightPreset": room.ambilight_preset,
            "displaySeq": room.display_seq,
            "displayPinTag": room.display_pin_tag,
            "moderationSeq": room.moderation_seq,
            "moderationPinTag": room.moderation_pin_tag,
            "moderationMatchMode": mod_mode,
            "moderationHashSalt": mod_salt,
            "roomSpawnProtection": room.room_spawn_protection,
            "roomControlBoothLock": room.room_control_booth_lock,
            "roomPanicLockdown": room.room_panic_lockdown,
            "roomGroupControlMode": room.room_group_control_mode,
            "roomStaff": encode_moderation_tokens(
                room.room_staff,
                match_mode=mod_mode,
                hash_salt=mod_salt,
                max_items=MAX_ROOM_STAFF,
            ),
            "roomVipAutoApprove": encode_moderation_tokens(
                room.room_vip_auto_approve,
                match_mode=mod_mode,
                hash_salt=mod_salt,
                max_items=MAX_VIP_AUTO_APPROVE,
            ),
            "roomBlockedUsers": encode_moderation_tokens(
                room.room_blocked_users,
                match_mode=mod_mode,
                hash_salt=mod_salt,
                max_items=MAX_BLOCKED_USERS,
            ),
            "adminRoomStaff": encode_moderation_tokens(
                room.admin_room_staff,
                match_mode=mod_mode,
                hash_salt=mod_salt,
                max_items=MAX_ADMIN_ROOM_STAFF,
            ),
            "roomBroadcastSeq": room.room_broadcast_seq,
            "roomBroadcastText": room.room_broadcast_text,
            "roomShutdown": room.room_shutdown,
            "roomShutdownReason": room.room_shutdown_reason,
            "reactionsEnabled": bool(global_reactions_enabled and room.reactions_enabled),
            "guestDspAllowed": room.guest_dsp_allowed,
            "reactionSeq": room.reaction_seq,
            "reactionPinTag": room.reaction_pin_tag,
            "lastReactionKind": room.last_reaction_kind,
            "lastReactionBy": room.last_reaction_by,
            "cueSeq": room.cue_seq,
            "cuePinTag": room.cue_pin_tag,
            "activeCueName": room.active_cue_name,
            "fadeSeconds": room.fade_seconds,
            "lightIntensity": room.light_intensity,
            "lightSpeed": room.light_speed,
            "showBpm": room.show_bpm,
            "fixtureMask": room.fixture_mask,
            "blackoutActive": room.blackout_active,
            "curtainActive": room.curtain_active,
            "screenBrightness": room.screen_brightness,
            "audioDucking": room.audio_ducking,
            "countdownTitle": room.countdown_title,
            "countdownUntilUnix": room.countdown_until_unix,
            "programMixerEnabled": room.program_mixer_enabled,
            "programMixerUrl": room.program_mixer_url,
            "playbackTransport": room.playback_transport,
            "transportSeq": room.transport_seq,
            "transportPaused": room.transport_paused,
            "transportPositionSec": room.transport_position_sec,
            "transportUpdatedAtUnix": room.transport_updated_at_unix,
            "transportSeekSeq": room.transport_seek_seq,
            "transportVolume": room.transport_volume,
            "transportPinTag": room.transport_pin_tag,
            "activeListeners": max(0, int(active_listeners)),
            "voteSkipThreshold": room.vote_skip_threshold,
            "repeatQueue": room.repeat_queue,
            "discordNotifyNowPlaying": room.discord_notify_now_playing,
            "savedSetlists": saved_setlists_summary,
            "activePoll": room.active_poll.to_dict() if room.active_poll is not None else None,
            "recentPlayed": recent_played,
            "cues": [dict(c) for c in room.cues],
            "nextSlot": next_slot,
            "nextTitle": next_title,
            "nextPrewarmHint": next_prewarm_hint,
            "maintenanceActive": maint_active,
            "maintenanceMessage": maint_message,
            "maintenanceStartedAtUnix": maint_started,
            "maintenanceExpiresAtUnix": maint_expires,
            "eventStartedAt": event_started_iso,
            "eventStartedAtUnix": event_started_unix,
            "serverNow": server_now_iso,
            "serverNowUnix": wall_now,
            "metaRevs": {
                "configRev": int((meta_revs or {}).get("configRev", 0) or 0),
                "catalogRev": int((meta_revs or {}).get("catalogRev", 0) or 0),
                "serverListsRev": int((meta_revs or {}).get("serverListsRev", 0) or 0),
                "moderationRev": int((meta_revs or {}).get("moderationRev", 0) or 0),
            },
            "items": [t.to_state_item() for t in ordered],
        }

    def get_rooms_nearing_end(self, *, lead_seconds: float = 25.0) -> list[tuple[int, int]]:
        """Return `(room_id, active_seq)` for active connected VOD rooms nearing track end with a next item."""
        now = self._clock()
        wall_now = float(self._wall_clock())
        lead = max(5.0, float(lead_seconds))
        results: list[tuple[int, int]] = []
        for rid, room in self._rooms.items():
            if not room.has_activity or not room.slots:
                continue
            if not (room.ever_polled and (now - room.last_poll_mono) < DEFAULT_ACTIVE_POLL_WINDOW_SECONDS):
                continue
            if room.transport_paused:
                continue
            ordered = self._sync_ordered_seqs(room)
            if len(ordered) < 2:
                continue
            active = ordered[0]
            if active.media_type == "live" or active.duration <= 5.0:
                continue
            est_pos: float | None = None
            if room.transport_updated_at_unix > 0.0:
                elapsed = max(0.0, wall_now - room.transport_updated_at_unix)
                est_pos = max(0.0, float(room.transport_position_sec) + elapsed)
            elif room.event_sync_enabled and room.event_started_at_epoch > 0.0:
                est_pos = max(0.0, wall_now - room.event_started_at_epoch)
            if est_pos is None:
                continue
            remaining = float(active.duration) - est_pos
            if 0.0 < remaining <= lead:
                results.append((rid, active.seq))
        return results

    def is_room_busy(
        self,
        room_id: int,
        *,
        active_poll_window_seconds: float = DEFAULT_ACTIVE_POLL_WINDOW_SECONDS,
    ) -> bool:
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        if room.has_activity:
            return True
        window = max(0.0, float(active_poll_window_seconds))
        return bool(room.ever_polled and (self._clock() - room.last_poll_mono) < window)

    def active_polled_room_count(
        self,
        *,
        active_poll_window_seconds: float = DEFAULT_ACTIVE_POLL_WINDOW_SECONDS,
    ) -> int:
        self.cleanup_expired()
        now = self._clock()
        window = max(0.0, float(active_poll_window_seconds))
        return sum(
            1
            for r in self._rooms.values()
            if r.ever_polled and (now - r.last_poll_mono) < window
        )

    def suggest_free_rooms(
        self,
        count: int = 8,
        *,
        active_poll_window_seconds: float = DEFAULT_ACTIVE_POLL_WINDOW_SECONDS,
    ) -> list[int]:
        """Return up to `count` shuffled free rooms, gracefully falling back under extreme load."""
        self.cleanup_expired()
        target_count = max(0, min(int(count), self.max_rooms))
        if target_count == 0:
            return []

        now = self._clock()
        window = max(0.0, float(active_poll_window_seconds))
        rng = random.SystemRandom()

        free_rooms = [
            rid
            for rid in range(self.max_rooms)
            if not self.is_room_busy(rid, active_poll_window_seconds=window)
        ]
        if len(free_rooms) >= target_count:
            return rng.sample(free_rooms, target_count)

        chosen: list[int] = rng.sample(free_rooms, len(free_rooms)) if free_rooms else []
        chosen_set = set(chosen)

        # First fallback tier: rooms not actively polled within the window (least-recently-polled first)
        unpolled_busy = [
            rid
            for rid in range(self.max_rooms)
            if rid not in chosen_set and (now - self._rooms[rid].last_poll_mono) >= window
        ]
        unpolled_busy.sort(
            key=lambda rid: (self._rooms[rid].last_poll_mono, self._rooms[rid].last_activity_mono)
        )
        for rid in unpolled_busy:
            if len(chosen) >= target_count:
                break
            chosen.append(rid)
            chosen_set.add(rid)

        # Final fallback tier: extreme load (all rooms actively polled) -> oldest polled overall
        if len(chosen) < target_count:
            remaining = [rid for rid in range(self.max_rooms) if rid not in chosen_set]
            remaining.sort(
                key=lambda rid: (self._rooms[rid].last_poll_mono, self._rooms[rid].last_activity_mono)
            )
            for rid in remaining:
                if len(chosen) >= target_count:
                    break
                chosen.append(rid)

        return chosen

    def active_room_count(self) -> int:
        self.cleanup_expired()
        return sum(1 for r in self._rooms.values() if r.slots)

    def config_busy_fingerprint(
        self,
        *,
        active_poll_window_seconds: float = DEFAULT_ACTIVE_POLL_WINDOW_SECONDS,
    ) -> tuple[int, ...]:
        """Return sorted IDs of currently busy rooms for instant config.json cache invalidation."""
        window = max(0.0, float(active_poll_window_seconds))
        return tuple(
            rid
            for rid in range(self.max_rooms)
            if self.is_room_busy(rid, active_poll_window_seconds=window)
        )

    def state_fingerprint(self) -> tuple[int, int, int]:
        """Lightweight dirty-check fingerprint across all rooms for periodic snapshot persistence."""
        active_cnt = 0
        rev_sum = 0
        slot_sum = 0
        for r in self._rooms.values():
            if r.has_activity or r.slots or r.pin or r.room_label or r.room_shutdown or r.admin_room_staff:
                active_cnt += 1
                rev_sum += r.revision
                slot_sum += len(r.slots)
        return (active_cnt, rev_sum, slot_sum)

    def export_snapshot(self) -> dict[str, Any]:
        """Serialize all active rooms (queues, PINs, metadata, show state, moderation) for restart safety.

        Excludes ephemeral raw branding PNG/JPEG blobs and per-client voter hashes to keep snapshots tiny.
        """
        self.cleanup_expired()
        now_mono = self._clock()
        wall_now = float(self._wall_clock())
        rooms_out: list[dict[str, Any]] = []
        for r in self._rooms.values():
            is_interesting = bool(
                r.slots
                or r.has_activity
                or r.pin
                or r.room_label
                or r.room_shutdown
                or r.admin_room_staff
                or r.room_staff
                or r.room_vip_auto_approve
                or r.room_blocked_users
                or r.ever_polled
                or r.auto_dj_mode != "global"
                or r.branding_mode != "global"
                or r.venue_mode != "default"
                or r.event_sync_enabled
                or r.auto_skip_on_error
                or r.repeat_queue
                or r.discord_notify_now_playing
                or r.vote_skip_threshold > 0
                or r.saved_setlists
                or r.cues
            )
            if not is_interesting:
                continue
            last_act_age = max(0.0, now_mono - r.last_activity_mono)
            last_poll_age = max(0.0, now_mono - r.last_poll_mono) if r.ever_polled else -1.0
            slots_out: list[dict[str, Any]] = []
            for s_idx, t in sorted(r.slots.items()):
                slots_out.append(
                    {
                        "slot": s_idx,
                        "globalSlot": t.global_slot,
                        "dynSlot": t.dyn_slot,
                        "seq": t.seq,
                        "sourceUrl": t.source_url,
                        "publicSourceUrl": t.public_source_url,
                        "title": t.title,
                        "artist": t.artist,
                        "duration": t.duration,
                        "mediaType": t.media_type,
                        "preferredBackend": t.preferred_backend,
                        "submittedBy": t.submitted_by,
                        "addedAt": t.added_at,
                        "thumbnailUrl": t.thumbnail_url,
                        "hasThumbnail": t.has_thumbnail,
                        "hasSubtitles": t.has_subtitles,
                        "playNow": t.play_now,
                        "pinTag": t.pin_tag,
                        "vocalReduce": t.vocal_reduce,
                        "pitchSemitones": t.pitch_semitones,
                        "playbackSpeed": t.playback_speed,
                        "normalizeAudio": t.normalize_audio,
                        "dedication": t.dedication,
                        "chapters": [dict(c) for c in t.chapters[:24]],
                        "enqueuedAgeSeconds": round(max(0.0, now_mono - t.enqueued_mono), 3),
                    }
                )
            rooms_out.append(
                {
                    "roomId": r.room_id,
                    "revision": r.revision,
                    "nextSeq": r.next_seq,
                    "pin": r.pin,
                    "roomLabel": r.room_label,
                    "updatedAt": r.updated_at,
                    "lastActivityUnix": round(wall_now - last_act_age, 3),
                    "lastPollUnix": round(wall_now - last_poll_age, 3) if r.ever_polled else 0.0,
                    "everPolled": r.ever_polled,
                    "hasActivity": r.has_activity,
                    "orderedSeqs": list(r.ordered_seqs),
                    "slots": slots_out,
                    "hostOnlyControl": r.host_only_control,
                    "guestMaxItems": r.guest_max_items,
                    "eventSyncEnabled": r.event_sync_enabled,
                    "eventStartedAtEpoch": r.event_started_at_epoch,
                    "upvoteQueueEnabled": r.upvote_queue_enabled,
                    "autoSkipOnError": r.auto_skip_on_error,
                    "autoDjMode": r.auto_dj_mode,
                    "autoDjUrl": r.auto_dj_url,
                    "autoDjTitle": r.auto_dj_title,
                    "brandingMode": r.branding_mode if r.branding_mode != "custom" else "global",
                    "venueMode": r.venue_mode,
                    "brandColorA": r.brand_color_a,
                    "brandColorB": r.brand_color_b,
                    "brandColorSurface": r.brand_color_surface,
                    "eventTitle": r.event_title,
                    "eventTicker": r.event_ticker,
                    "brandingStudio": normalize_branding_studio_config(r.branding_studio),
                    "brandingFxPacked": r.branding_fx_packed,
                    "brandingExtrasPacked": r.branding_extras_packed,
                    "brandDropKind": r.brand_drop_kind,
                    "visualizerMode": r.visualizer_mode,
                    "lightshowPreset": r.lightshow_preset,
                    "stereoMode": r.stereo_mode,
                    "aspectMode": r.aspect_mode,
                    "ambilightPreset": r.ambilight_preset,
                    "displaySeq": r.display_seq,
                    "displayPinTag": r.display_pin_tag,
                    "moderationSeq": r.moderation_seq,
                    "moderationPinTag": r.moderation_pin_tag,
                    "moderationMatchMode": r.moderation_match_mode,
                    "moderationHashSalt": r.moderation_hash_salt,
                    "roomSpawnProtection": r.room_spawn_protection,
                    "roomControlBoothLock": r.room_control_booth_lock,
                    "roomPanicLockdown": r.room_panic_lockdown,
                    "roomGroupControlMode": r.room_group_control_mode,
                    "roomStaff": list(r.room_staff),
                    "roomVipAutoApprove": list(r.room_vip_auto_approve),
                    "roomBlockedUsers": list(r.room_blocked_users),
                    "adminRoomStaff": list(r.admin_room_staff),
                    "roomBroadcastSeq": r.room_broadcast_seq,
                    "roomBroadcastText": r.room_broadcast_text,
                    "roomShutdown": r.room_shutdown,
                    "roomShutdownReason": r.room_shutdown_reason,
                    "reactionsEnabled": r.reactions_enabled,
                    "guestDspAllowed": r.guest_dsp_allowed,
                    "cueSeq": r.cue_seq,
                    "cuePinTag": r.cue_pin_tag,
                    "activeCueName": r.active_cue_name,
                    "fadeSeconds": r.fade_seconds,
                    "lightIntensity": r.light_intensity,
                    "lightSpeed": r.light_speed,
                    "showBpm": r.show_bpm,
                    "fixtureMask": r.fixture_mask,
                    "blackoutActive": r.blackout_active,
                    "curtainActive": r.curtain_active,
                    "screenBrightness": r.screen_brightness,
                    "audioDucking": r.audio_ducking,
                    "countdownTitle": r.countdown_title,
                    "countdownUntilUnix": r.countdown_until_unix,
                    "playbackTransport": r.playback_transport,
                    "transportSeq": r.transport_seq,
                    "transportPaused": r.transport_paused,
                    "transportPositionSec": r.transport_position_sec,
                    "transportUpdatedAtUnix": r.transport_updated_at_unix,
                    "transportSeekSeq": r.transport_seek_seq,
                    "transportVolume": r.transport_volume,
                    "transportPinTag": r.transport_pin_tag,
                    "voteSkipThreshold": r.vote_skip_threshold,
                    "repeatQueue": r.repeat_queue,
                    "discordNotifyNowPlaying": r.discord_notify_now_playing,
                    "savedSetlists": [dict(p) for p in r.saved_setlists[:MAX_SAVED_SETLISTS_PER_ROOM]],
                    "cues": list(r.cues),
                    "sessionHistory": list(r.session_history)[-50:],
                }
            )
        return {
            "version": 1,
            "savedAtUnix": wall_now,
            "dynCursor": self._dyn_cursor,
            "rooms": rooms_out,
        }

    def import_snapshot(self, payload: dict[str, Any]) -> int:
        """Restore active rooms from a snapshot dictionary, purging any rooms expired while offline."""
        if not isinstance(payload, dict) or payload.get("version") != 1:
            return 0
        raw_rooms = payload.get("rooms")
        if not isinstance(raw_rooms, list):
            return 0
        now_mono = self._clock()
        wall_now = float(self._wall_clock())
        try:
            saved_at = float(payload.get("savedAtUnix", wall_now))
        except (TypeError, ValueError):
            saved_at = wall_now
        offline_elapsed = max(0.0, wall_now - saved_at)

        try:
            self._dyn_cursor = max(0, int(payload.get("dynCursor", 0))) % self.max_dynamic_slots
        except (TypeError, ValueError):
            self._dyn_cursor = 0

        restored = 0
        for raw in raw_rooms:
            if not isinstance(raw, dict):
                continue
            try:
                rid = int(raw.get("roomId", -1))
            except (TypeError, ValueError):
                continue
            if rid < 0 or rid >= self.max_rooms:
                continue

            room = self._rooms[rid]
            try:
                last_act_unix = float(raw.get("lastActivityUnix", wall_now))
            except (TypeError, ValueError):
                last_act_unix = wall_now
            room.last_activity_mono = now_mono - max(0.0, wall_now - last_act_unix)

            ever_polled = bool(raw.get("everPolled", False))
            room.ever_polled = ever_polled
            if ever_polled:
                try:
                    last_poll_unix = float(raw.get("lastPollUnix", 0.0))
                except (TypeError, ValueError):
                    last_poll_unix = 0.0
                if last_poll_unix > 0.0:
                    room.last_poll_mono = now_mono - max(0.0, wall_now - last_poll_unix)
                else:
                    room.last_poll_mono = now_mono - offline_elapsed
            else:
                room.last_poll_mono = -1e9

            room.revision = max(0, int(raw.get("revision", 0) or 0))
            room.next_seq = max(1, int(raw.get("nextSeq", 1) or 1))
            room.pin = str(raw.get("pin") or "")[:16]
            room.room_label = str(raw.get("roomLabel") or "")[:MAX_ROOM_LABEL_LENGTH]
            room.updated_at = str(raw.get("updatedAt") or utc_now_iso())
            room.has_activity = bool(raw.get("hasActivity", False))
            room.host_only_control = bool(raw.get("hostOnlyControl", False))
            room.guest_max_items = max(0, min(16, int(raw.get("guestMaxItems", 2) or 0)))
            room.event_sync_enabled = bool(raw.get("eventSyncEnabled", False))
            try:
                room.event_started_at_epoch = float(raw.get("eventStartedAtEpoch", 0.0) or 0.0)
            except (TypeError, ValueError):
                room.event_started_at_epoch = 0.0
            room.upvote_queue_enabled = bool(raw.get("upvoteQueueEnabled", False))
            room.auto_skip_on_error = bool(raw.get("autoSkipOnError", False))
            room.last_auto_skip_notice = ""
            room.last_auto_skip_at = ""
            adj_mode = str(raw.get("autoDjMode") or "global")
            room.auto_dj_mode = adj_mode if adj_mode in ("global", "custom", "off") else "global"  # type: ignore[assignment]
            room.auto_dj_url = str(raw.get("autoDjUrl") or "")[:2048]
            room.auto_dj_title = str(raw.get("autoDjTitle") or "")[:160]
            b_mode = str(raw.get("brandingMode") or "global")
            room.branding_mode = b_mode if b_mode in ("global", "none") else "global"  # type: ignore[assignment]
            v_mode = str(raw.get("venueMode") or "default")
            room.venue_mode = v_mode if v_mode in VALID_VENUE_MODES else "default"  # type: ignore[assignment]
            room.brand_color_a = str(raw.get("brandColorA") or "")[:7]
            room.brand_color_b = str(raw.get("brandColorB") or "")[:7]
            room.brand_color_surface = str(raw.get("brandColorSurface") or "")[:7]
            room.event_title = str(raw.get("eventTitle") or "")[:80]
            room.event_ticker = str(raw.get("eventTicker") or "")[:160]
            raw_studio = raw.get("brandingStudio")
            room.branding_studio = normalize_branding_studio_config(
                raw_studio if isinstance(raw_studio, dict) else None
            )
            raw_fx = raw.get("brandingFxPacked")
            raw_ex = raw.get("brandingExtrasPacked")
            if isinstance(raw_fx, int) and not isinstance(raw_fx, bool) and 0 <= raw_fx <= 0x7FFFFFFF:
                room.branding_fx_packed = raw_fx
            else:
                room.branding_fx_packed = BRANDING_FX_DEFAULT
            if isinstance(raw_ex, int) and not isinstance(raw_ex, bool) and 0 <= raw_ex <= 0x3FFFFFFF:
                room.branding_extras_packed = raw_ex
            else:
                room.branding_extras_packed = BRANDING_EXTRAS_DEFAULT
            dk = str(raw.get("brandDropKind") or room.branding_studio.get("brandDropKind") or "confetti").strip().lower()
            room.brand_drop_kind = dk if dk in BRAND_DROP_KINDS else "confetti"
            vis_m = str(raw.get("visualizerMode") or "inherit")
            room.visualizer_mode = vis_m if vis_m in VALID_VISUALIZER_MODES else "inherit"  # type: ignore[assignment]
            ls_p = str(raw.get("lightshowPreset") or "inherit")
            room.lightshow_preset = ls_p if ls_p in VALID_LIGHTSHOW_PRESETS else "inherit"  # type: ignore[assignment]
            st_m = str(raw.get("stereoMode") or "inherit")
            room.stereo_mode = st_m if st_m in VALID_STEREO_MODES else "inherit"  # type: ignore[assignment]
            as_m = str(raw.get("aspectMode") or "inherit")
            room.aspect_mode = as_m if as_m in VALID_ASPECT_MODES else "inherit"  # type: ignore[assignment]
            am_p = str(raw.get("ambilightPreset") or "inherit")
            room.ambilight_preset = am_p if am_p in VALID_AMBILIGHT_PRESETS else "inherit"  # type: ignore[assignment]
            room.display_seq = max(0, int(raw.get("displaySeq", 0) or 0))
            room.display_pin_tag = str(raw.get("displayPinTag") or "")[:32]
            room.moderation_seq = max(0, int(raw.get("moderationSeq", 0) or 0))
            room.moderation_pin_tag = str(raw.get("moderationPinTag") or "")[:32]
            m_mode = str(raw.get("moderationMatchMode") or "hash")
            room.moderation_match_mode = m_mode if m_mode in ("hash", "plain") else "hash"  # type: ignore[assignment]
            room.moderation_hash_salt = str(raw.get("moderationHashSalt") or "")[:64]
            for attr, key in (
                ("room_spawn_protection", "roomSpawnProtection"),
                ("room_control_booth_lock", "roomControlBoothLock"),
                ("room_panic_lockdown", "roomPanicLockdown"),
            ):
                val = str(raw.get(key) or "inherit")
                setattr(room, attr, val if val in VALID_MOD_TOGGLES else "inherit")
            gc_mode = str(raw.get("roomGroupControlMode") or "inherit")
            room.room_group_control_mode = gc_mode if gc_mode in VALID_GROUP_CONTROL_MODES else "inherit"  # type: ignore[assignment]
            room.room_staff = [str(x)[:64] for x in (raw.get("roomStaff") or [])[:MAX_ROOM_STAFF] if isinstance(x, str)]
            room.room_vip_auto_approve = [str(x)[:64] for x in (raw.get("roomVipAutoApprove") or [])[:MAX_VIP_AUTO_APPROVE] if isinstance(x, str)]
            room.room_blocked_users = [str(x)[:64] for x in (raw.get("roomBlockedUsers") or [])[:MAX_BLOCKED_USERS] if isinstance(x, str)]
            room.admin_room_staff = [str(x)[:64] for x in (raw.get("adminRoomStaff") or [])[:MAX_ADMIN_ROOM_STAFF] if isinstance(x, str)]
            room.room_broadcast_seq = max(0, int(raw.get("roomBroadcastSeq", 0) or 0))
            room.room_broadcast_text = str(raw.get("roomBroadcastText") or "")[:MAX_BROADCAST_TEXT_LEN]
            room.room_shutdown = bool(raw.get("roomShutdown", False))
            room.room_shutdown_reason = str(raw.get("roomShutdownReason") or "")[:MAX_SHUTDOWN_MESSAGE_LEN]
            room.reactions_enabled = bool(raw.get("reactionsEnabled", True))
            room.guest_dsp_allowed = bool(raw.get("guestDspAllowed", True))
            room.cue_seq = max(0, int(raw.get("cueSeq", 0) or 0))
            room.cue_pin_tag = str(raw.get("cuePinTag") or "")[:32]
            room.active_cue_name = str(raw.get("activeCueName") or "")[:60]
            room.fade_seconds = float(raw.get("fadeSeconds", 1.5) or 1.5)
            room.light_intensity = float(raw.get("lightIntensity", 1.0) or 1.0)
            room.light_speed = float(raw.get("lightSpeed", 1.0) or 1.0)
            room.show_bpm = float(raw.get("showBpm", 0.0) or 0.0)
            room.fixture_mask = int(raw.get("fixtureMask", 31) if raw.get("fixtureMask") is not None else 31)
            room.blackout_active = bool(raw.get("blackoutActive", False))
            room.curtain_active = bool(raw.get("curtainActive", False))
            room.screen_brightness = float(raw.get("screenBrightness", 1.0) or 1.0)
            room.audio_ducking = bool(raw.get("audioDucking", False))
            room.countdown_title = str(raw.get("countdownTitle") or "")[:60]
            room.countdown_until_unix = float(raw.get("countdownUntilUnix", 0.0) or 0.0)
            # Never restore active FFmpeg mixer state across restart — processes stop on shutdown
            room.program_mixer_enabled = False
            room.program_mixer_url = ""
            pt = str(raw.get("playbackTransport") or "playing")
            room.playback_transport = pt if pt in ("playing", "paused", "stopped") else "playing"  # type: ignore[assignment]
            room.transport_seq = max(0, int(raw.get("transportSeq", 0) or 0))
            room.transport_paused = bool(raw.get("transportPaused", room.playback_transport == "paused"))
            try:
                room.transport_position_sec = max(0.0, float(raw.get("transportPositionSec", 0.0) or 0.0))
            except (TypeError, ValueError):
                room.transport_position_sec = 0.0
            try:
                room.transport_updated_at_unix = max(0.0, float(raw.get("transportUpdatedAtUnix", 0.0) or 0.0))
            except (TypeError, ValueError):
                room.transport_updated_at_unix = 0.0
            room.transport_seek_seq = max(0, int(raw.get("transportSeekSeq", 0) or 0))
            try:
                raw_tvol = float(raw.get("transportVolume", -1.0))
                room.transport_volume = -1.0 if (not math.isfinite(raw_tvol) or raw_tvol < 0.0) else round(min(1.0, raw_tvol), 3)
            except (TypeError, ValueError):
                room.transport_volume = -1.0
            room.transport_pin_tag = str(raw.get("transportPinTag") or "")[:32]
            raw_vst = int(raw.get("voteSkipThreshold", 0) or 0)
            room.vote_skip_threshold = raw_vst if (raw_vst == 0 or 2 <= raw_vst <= 10) else 0
            room.repeat_queue = bool(raw.get("repeatQueue", False))
            room.discord_notify_now_playing = bool(raw.get("discordNotifyNowPlaying", False))
            room.active_poll = None
            raw_setlists = raw.get("savedSetlists")
            restored_setlists: list[dict[str, Any]] = []
            if isinstance(raw_setlists, list):
                for raw_preset in raw_setlists[:MAX_SAVED_SETLISTS_PER_ROOM]:
                    if not isinstance(raw_preset, dict):
                        continue
                    pid = sanitize_text(str(raw_preset.get("id") or ""), 24)
                    pname = sanitize_text(str(raw_preset.get("name") or ""), 48)
                    raw_items = raw_preset.get("items")
                    if not pid or not pname or not isinstance(raw_items, list):
                        continue
                    clean_items: list[dict[str, Any]] = []
                    for it in raw_items[:MAX_SETLIST_ITEMS]:
                        if not isinstance(it, dict):
                            continue
                        s_url = _redact_public_url(str(it.get("url") or ""))
                        if not s_url:
                            continue
                        raw_mt = str(it.get("mediaType") or "video").strip().lower()
                        raw_pb = str(it.get("preferredBackend") or "auto").strip().lower()
                        clean_items.append(
                            {
                                "url": s_url,
                                "title": sanitize_text(str(it.get("title") or ""), 160) or default_title_from_url(s_url),
                                "artist": sanitize_text(str(it.get("artist") or ""), 120),
                                "duration": round(max(0.0, float(it.get("duration") or 0.0)), 2),
                                "mediaType": raw_mt if raw_mt in ("video", "audio", "live") else "video",
                                "preferredBackend": raw_pb if raw_pb in ("auto", "avpro", "unity") else "auto",
                                "thumbnailUrl": _redact_public_url(str(it.get("thumbnailUrl") or "")) if it.get("thumbnailUrl") else "",
                                "hasSubtitles": bool(it.get("hasSubtitles", False)),
                                "dedication": sanitize_text(str(it.get("dedication") or ""), MAX_DEDICATION_LENGTH),
                            }
                        )
                    if clean_items:
                        restored_setlists.append(
                            {
                                "id": pid,
                                "name": pname,
                                "savedAt": str(raw_preset.get("savedAt") or utc_now_iso()),
                                "items": clean_items,
                            }
                        )
            room.saved_setlists = restored_setlists
            raw_cues = raw.get("cues")
            room.cues = [dict(c) for c in raw_cues[:16] if isinstance(c, dict)] if isinstance(raw_cues, list) else []
            raw_hist = raw.get("sessionHistory")
            room.session_history = deque(
                [dict(h) for h in raw_hist[-MAX_SESSION_HISTORY_ITEMS:] if isinstance(h, dict)]
                if isinstance(raw_hist, list)
                else [],
                maxlen=MAX_SESSION_HISTORY_ITEMS,
            )

            room.slots.clear()
            raw_slots = raw.get("slots")
            if isinstance(raw_slots, list):
                for rs in raw_slots:
                    if not isinstance(rs, dict):
                        continue
                    try:
                        s_idx = int(rs.get("slot", -1))
                        seq = int(rs.get("seq", 0))
                    except (TypeError, ValueError):
                        continue
                    if s_idx < 0 or s_idx >= self.slots_per_room or seq <= 0:
                        continue
                    src_url = str(rs.get("sourceUrl") or "").strip()[:2048]
                    if not src_url:
                        continue
                    pub_url = str(rs.get("publicSourceUrl") or src_url).strip()[:2048]
                    dyn_slot = int(rs.get("dynSlot", -1))
                    if dyn_slot < -1 or dyn_slot >= self.max_dynamic_slots:
                        dyn_slot = -1
                    mt = str(rs.get("mediaType") or "video")
                    typed_mt: MediaType = mt if mt in ("video", "audio", "live") else "video"  # type: ignore[assignment]
                    pb = str(rs.get("preferredBackend") or "auto")
                    typed_pb: PreferredBackend = pb if pb in ("auto", "avpro", "unity") else "auto"  # type: ignore[assignment]
                    enq_age = float(rs.get("enqueuedAgeSeconds", 0.0) or 0.0) + offline_elapsed
                    target = RoomMediaTarget(
                        room=rid,
                        slot=s_idx,
                        global_slot=int(rs.get("globalSlot", rid * self.slots_per_room + s_idx)),
                        seq=seq,
                        source_url=src_url,
                        public_source_url=pub_url,
                        title=str(rs.get("title") or "")[:160],
                        artist=str(rs.get("artist") or "")[:120],
                        duration=max(0.0, float(rs.get("duration", 0.0) or 0.0)),
                        media_type=typed_mt,
                        preferred_backend=typed_pb,
                        submitted_by=str(rs.get("submittedBy") or "")[:40],
                        added_at=str(rs.get("addedAt") or utc_now_iso()),
                        thumbnail_url=str(rs.get("thumbnailUrl") or "")[:2048],
                        has_thumbnail=bool(rs.get("hasThumbnail", False)),
                        has_subtitles=bool(rs.get("hasSubtitles", False)),
                        play_now=bool(rs.get("playNow", False)),
                        dyn_slot=dyn_slot,
                        enqueued_mono=now_mono - max(0.0, enq_age),
                        pin_tag=str(rs.get("pinTag") or "")[:32],
                        vocal_reduce=bool(rs.get("vocalReduce", False)),
                        pitch_semitones=max(-4, min(4, int(rs.get("pitchSemitones", 0) or 0))),
                        playback_speed=float(rs.get("playbackSpeed", 1.0) or 1.0),
                        normalize_audio=bool(rs.get("normalizeAudio", False)),
                        dedication=sanitize_text(str(rs.get("dedication") or ""), MAX_DEDICATION_LENGTH),
                        chapters=self._sanitize_chapters(rs.get("chapters")),
                    )
                    room.slots[s_idx] = target
                    if 0 <= dyn_slot < self.max_dynamic_slots:
                        self._dyn_slots[dyn_slot] = target
                        self._dyn_alloc_counter += 1
                        self._dyn_alloc_order[dyn_slot] = self._dyn_alloc_counter

            valid_seqs = {t.seq for t in room.slots.values()}
            raw_ord = raw.get("orderedSeqs")
            if isinstance(raw_ord, list):
                ord_seqs = [int(x) for x in raw_ord if isinstance(x, int) and x in valid_seqs]
            else:
                ord_seqs = []
            for t in sorted(room.slots.values(), key=lambda x: x.seq):
                if t.seq not in ord_seqs:
                    ord_seqs.append(t.seq)
            room.ordered_seqs = ord_seqs
            restored += 1

        # Purge any rooms whose inactivity or abandoned-poll TTL elapsed while container was stopped
        self.cleanup_expired()
        return restored

    def save_snapshot_atomic(self, path: Path) -> int:
        """Atomically persist active rooms (0600) or delete stale snapshot when no rooms are active."""
        snap = self.export_snapshot()
        rooms = snap["rooms"]
        if not rooms:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
            return 0
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(snap, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-rooms-snap-", suffix=".json")
        try:
            if os.name == "posix":
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(raw)
            os.replace(tmp_name, path)
            if os.name == "posix":
                os.chmod(path, 0o600)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
        return len(rooms)

    def load_snapshot(self, path: Path) -> int:
        """Fail-open restore of persisted active rooms from disk."""
        if not path.is_file():
            return 0
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return 0
        return self.import_snapshot(payload)

    def get_room_qr_png(
        self,
        room_id: int,
        base_url: str,
        *,
        scale: int = 8,
        border: int = 2,
    ) -> bytes:
        rid = self.validate_room_id(room_id)
        clean_base = (base_url or "").strip().rstrip("/")
        target_url = f"{clean_base}/r/{rid + 1}"
        key = (rid, target_url, scale, border)
        cached = self._qr_cache.get(key)
        if cached is not None:
            self._qr_cache.move_to_end(key)
            return cached

        png_bytes = generate_room_qr_png(target_url, scale=scale, border=border)
        while len(self._qr_cache) >= MAX_QR_CACHE_ENTRIES:
            self._qr_cache.popitem(last=False)
        self._qr_cache[key] = png_bytes
        self._qr_cache.move_to_end(key)
        return png_bytes
