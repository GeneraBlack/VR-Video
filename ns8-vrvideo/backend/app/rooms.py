from __future__ import annotations

import hmac
import io
import re
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import segno
from pydantic import BaseModel, Field

from .community import default_title_from_url, sanitize_text
from .models import MediaType, PreferredBackend, utc_now_iso
from .search import redact_api_key

MAX_ROOMS = 16
SLOTS_PER_ROOM = 16
TOTAL_ROOM_SLOTS = MAX_ROOMS * SLOTS_PER_ROOM  # 256 baked slots per platform
DEFAULT_INACTIVITY_TTL_SECONDS = 12 * 3600  # 12 hours
MAX_QR_CACHE_ENTRIES = 64

_PIN_PATTERN = re.compile(r"^\d{4}$")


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
        super().__init__(
            f"Room {room_id} slot {slot} is not assigned or out of range 0..{SLOTS_PER_ROOM - 1}.",
            status_code=404,
        )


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


class RoomPinRequest(BaseModel):
    pin: str = Field(default="", max_length=16)
    currentPin: str = Field(default="", max_length=16)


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

    def to_state_item(self) -> dict[str, Any]:
        return {
            "slot": self.slot,
            "globalSlot": self.global_slot,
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
            "sourceUrl": self.public_source_url,
        }


@dataclass
class _RoomChannel:
    room_id: int
    revision: int = 0
    next_seq: int = 1
    pin: str = ""
    updated_at: str = field(default_factory=utc_now_iso)
    last_activity_mono: float = 0.0
    has_activity: bool = False
    slots: dict[int, RoomMediaTarget] = field(default_factory=dict)


def generate_room_qr_png(url: str, *, scale: int = 8, border: int = 2) -> bytes:
    """Generate a crisp high-contrast PNG QR code for VRChat VRCImageDownloader using segno."""
    clean_url = (url or "").strip()
    if not clean_url or len(clean_url) > 512 or not clean_url.lower().startswith(("http://", "https://")):
        raise RoomError("QR target URL must be a valid http:// or https:// URL (<= 512 chars).", status_code=400)
    clamped_scale = max(2, min(int(scale), 16))
    clamped_border = max(1, min(int(border), 8))
    qr = segno.make(clean_url, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="png", scale=clamped_scale, border=clamped_border, dark="#000000", light="#ffffff")
    return buf.getvalue()


class RoomManager:
    """Manages 16 isolated Web-Remote room channels (16 rotating slots each = 256/platform)."""

    def __init__(
        self,
        *,
        max_rooms: int = MAX_ROOMS,
        slots_per_room: int = SLOTS_PER_ROOM,
        inactivity_ttl_seconds: float = DEFAULT_INACTIVITY_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_rooms = max(1, min(int(max_rooms), MAX_ROOMS))
        self.slots_per_room = max(1, min(int(slots_per_room), SLOTS_PER_ROOM))
        self._inactivity_ttl_seconds = max(1.0, float(inactivity_ttl_seconds))
        self._clock = clock
        self._rooms: dict[int, _RoomChannel] = {
            rid: _RoomChannel(room_id=rid, last_activity_mono=self._clock())
            for rid in range(self.max_rooms)
        }
        self._qr_cache: OrderedDict[tuple[int, str, int, int], bytes] = OrderedDict()

    def validate_room_id(self, room_id: int) -> int:
        if not isinstance(room_id, int) or isinstance(room_id, bool) or room_id < 0 or room_id >= self.max_rooms:
            raise RoomNotFoundError(int(room_id) if isinstance(room_id, int) else -1)
        return room_id

    def validate_slot(self, room_id: int, slot: int) -> int:
        if not isinstance(slot, int) or isinstance(slot, bool) or slot < 0 or slot >= self.slots_per_room:
            raise RoomSlotNotFoundError(room_id, int(slot) if isinstance(slot, int) else -1)
        return slot

    def _check_expiry(self, room: _RoomChannel) -> bool:
        if not room.has_activity:
            return False
        now = self._clock()
        if (now - room.last_activity_mono) >= self._inactivity_ttl_seconds:
            room.slots.clear()
            room.pin = ""
            room.has_activity = False
            room.revision += 1
            room.updated_at = utc_now_iso()
            room.last_activity_mono = now
            return True
        return False

    def cleanup_expired(self) -> list[int]:
        """Expire all inactive rooms older than the 12h inactivity TTL and return expired room IDs."""
        expired_ids: list[int] = []
        for rid, room in self._rooms.items():
            if self._check_expiry(room):
                expired_ids.append(rid)
        return expired_ids

    def verify_pin(self, room_id: int, pin: str) -> bool:
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        if not room.pin:
            return True
        candidate = (pin or "").strip()
        return hmac.compare_digest(candidate, room.pin)

    def set_pin(self, room_id: int, new_pin: str, *, current_pin: str = "") -> bool:
        """Set a 4-digit room PIN or clear it (empty string). Returns True if PIN is now active."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)

        if room.pin and not hmac.compare_digest((current_pin or "").strip(), room.pin):
            raise RoomPinError("Invalid current room PIN.", status_code=403)

        cleaned = (new_pin or "").strip()
        if cleaned and not _PIN_PATTERN.match(cleaned):
            raise RoomPinError("Room PIN must be exactly 4 numeric digits (0000-9999).", status_code=400)

        room.pin = cleaned
        now = self._clock()
        room.last_activity_mono = now
        room.has_activity = bool(room.slots or room.pin)
        room.revision += 1
        room.updated_at = utc_now_iso()
        return bool(room.pin)

    def clear_room(self, room_id: int, *, pin: str = "") -> int:
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)
        if room.pin and not hmac.compare_digest((pin or "").strip(), room.pin):
            raise RoomPinError("Invalid room PIN.", status_code=403)
        cleared = len(room.slots)
        room.slots.clear()
        room.revision += 1
        room.updated_at = utc_now_iso()
        room.last_activity_mono = self._clock()
        room.has_activity = bool(room.pin)
        return cleared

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
    ) -> RoomMediaTarget:
        """Push a validated media URL into the room's next rotating slot (0..15) and bump revision."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)

        if room.pin and not hmac.compare_digest((pin or "").strip(), room.pin):
            raise RoomPinError("Invalid room PIN.", status_code=403)

        clean_source = (source_url or "").strip()
        if not clean_source or not clean_source.lower().startswith(("http://", "https://")):
            raise RoomError("Source URL must use http:// or https:// scheme.", status_code=400)

        clean_thumb = (thumbnail_url or "").strip()[:2048]
        if clean_thumb and not clean_thumb.lower().startswith(("http://", "https://")):
            raise RoomError("Thumbnail URL must use http:// or https:// scheme.", status_code=400)

        public_url = redact_api_key(public_source_url or clean_source)[:2048]
        clean_title = sanitize_text(title, 160) or default_title_from_url(public_url)
        clean_artist = sanitize_text(artist, 120)
        clean_by = sanitize_text(submitted_by, 40)

        seq = room.next_seq
        room.next_seq += 1
        slot = (seq - 1) % self.slots_per_room
        global_slot = rid * self.slots_per_room + slot
        now_iso = utc_now_iso()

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
        )

        room.slots[slot] = target
        room.revision += 1
        room.updated_at = now_iso
        room.last_activity_mono = self._clock()
        room.has_activity = True
        return target

    def get_slot(self, room_id: int, slot: int) -> RoomMediaTarget | None:
        rid = self.validate_room_id(room_id)
        sid = self.validate_slot(rid, slot)
        room = self._rooms[rid]
        self._check_expiry(room)
        return room.slots.get(sid)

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

    def get_state(self, room_id: int) -> dict[str, Any]:
        """Return Protocol v1 `room_state.schema.json` payload for the given room."""
        rid = self.validate_room_id(room_id)
        room = self._rooms[rid]
        self._check_expiry(room)

        ordered = sorted(room.slots.values(), key=lambda t: t.seq)
        remaining = max(0.0, self._inactivity_ttl_seconds - (self._clock() - room.last_activity_mono))
        expires_dt = datetime.now(timezone.utc) + timedelta(seconds=remaining)
        expires_iso = expires_dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")

        return {
            "protocolVersion": 1,
            "room": rid,
            "revision": room.revision,
            "updatedAt": room.updated_at,
            "expiresAt": expires_iso,
            "maxSlots": self.slots_per_room,
            "pinProtected": bool(room.pin),
            "items": [t.to_state_item() for t in ordered],
        }

    def active_room_count(self) -> int:
        self.cleanup_expired()
        return sum(1 for r in self._rooms.values() if r.slots)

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
        target_url = f"{clean_base}/remote/{rid}"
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
