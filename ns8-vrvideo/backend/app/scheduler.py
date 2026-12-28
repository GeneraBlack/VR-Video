from __future__ import annotations

import json
import logging
import os
import re
import tempfile
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, ValidationInfo, field_validator

from . import MAX_ROOMS, MAX_SCHEDULE_ENTRIES
from .community import default_title_from_url, sanitize_text
from .models import MediaType, ServerSettings
from .radio import CURATED_RADIO_STATIONS, is_radio_audio_stream_url
from .resolver import infer_media_type_hint

logger = logging.getLogger(__name__)

_TIME_HHMM_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
_SCHEDULE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_DAY_NAME_MAP: dict[str, int] = {
    "mon": 0,
    "monday": 0,
    "tue": 1,
    "tuesday": 1,
    "wed": 2,
    "wednesday": 2,
    "thu": 3,
    "thursday": 3,
    "fri": 4,
    "friday": 4,
    "sat": 5,
    "saturday": 5,
    "sun": 6,
    "sunday": 6,
}

AUTO_DJ_COOLDOWN_SECONDS = 60.0
MAX_FIRED_WINDOW_CACHE = 512

_AUTO_DJ_VIDEO_HOSTS: tuple[str, ...] = (
    "youtube.com",
    "youtu.be",
    "twitch.tv",
    "kick.com",
    "vimeo.com",
    "bilibili.com",
    "b23.tv",
    "nicovideo.jp",
    "nico.ms",
)


def infer_auto_dj_media_type(url: str, settings: ServerSettings | None = None) -> MediaType:
    """Classify Auto-DJ stream URLs, defaulting radio/Icecast/Shoutcast/unknown streams to 'audio'.

    Only returns 'video' or 'live' when the URL explicitly targets YouTube/Twitch/Kick/Vimeo
    (or similar video platforms) or ends with a direct video file extension (.mp4/.m4v/.webm).
    """
    clean_url = (url or "").strip()
    if not clean_url:
        return "audio"

    active_settings = settings or ServerSettings()
    parsed = urlparse(clean_url)
    host = (parsed.hostname or "").lower().rstrip(".")
    path = (parsed.path or "").lower()

    if any(host == vh or host.endswith(f".{vh}") for vh in _AUTO_DJ_VIDEO_HOSTS):
        return infer_media_type_hint(clean_url, active_settings.defaults.audioExtensions)

    if path.endswith((".mp4", ".m4v", ".webm")):
        return "video"

    known_urls = {st.url.strip().lower() for st in CURATED_RADIO_STATIONS}
    known_urls.update(st.url.strip().lower() for st in active_settings.radioCustomStations)
    if is_radio_audio_stream_url(clean_url, known_radio_urls=known_urls):
        return "audio"

    return "audio"


def _resolve_room_auto_dj_target(
    room_info: dict[str, Any],
    settings: ServerSettings,
) -> tuple[str, str] | None:
    """Resolve effective `(url, title)` for a room honoring 3-mode Auto-DJ (`global`/`custom`/`off`)."""
    raw_mode = str(room_info.get("autoDjMode") or "").strip().lower()
    room_dj_url = str(room_info.get("autoDjUrl") or "").strip()
    room_dj_title = sanitize_text(str(room_info.get("autoDjTitle") or ""), 160)

    if raw_mode == "off":
        return None
    if raw_mode == "custom" or (not raw_mode and room_dj_url):
        if not room_dj_url:
            return None
        return (room_dj_url, room_dj_title or default_title_from_url(room_dj_url))

    if not settings.enableAutoDj:
        return None
    global_dj_url = settings.autoDjDefaultUrl.strip()
    if not global_dj_url:
        return None
    global_dj_title = sanitize_text(settings.autoDjDefaultTitle, 160) or "24/7 Auto-DJ"
    return (global_dj_url, global_dj_title)


class ScheduleError(RuntimeError):
    """Raised when validating or persisting schedule rules fails."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class ScheduleEntry(BaseModel):
    id: str = Field(default="")
    name: str = Field(min_length=1, max_length=120)
    enabled: bool = True
    dayOfWeek: Literal["*"] | int = "*"
    startTime: str = Field(min_length=5, max_length=5)
    roomId: int = Field(default=-1, ge=-1, le=MAX_ROOMS - 1)
    sourceUrl: str = Field(min_length=8, max_length=2048)
    title: str = Field(default="", max_length=160)
    mediaType: MediaType = "video"
    enableEventSync: bool = False
    venueMode: Literal["", "default", "club", "bar", "cinema", "karaoke", "panel", "expo"] = ""
    lightshowPreset: Literal["", "inherit", "auto", "rave", "laser", "chill", "strobe", "off"] = ""
    brandColorA: str = Field(default="", max_length=7)
    brandColorB: str = Field(default="", max_length=7)
    eventTitle: str = Field(default="", max_length=80)
    eventTicker: str = Field(default="", max_length=160)
    broadcastText: str = Field(default="", max_length=120)

    @field_validator("id", mode="before")
    @classmethod
    def _norm_id(cls, value: Any) -> str:
        raw = str(value or "").strip()
        if not raw:
            return ""
        if not _SCHEDULE_ID_RE.match(raw):
            raise ValueError("Schedule id must match ^[A-Za-z0-9_-]{1,64}$.")
        return raw

    @field_validator("name", mode="before")
    @classmethod
    def _norm_name(cls, value: Any) -> str:
        clean = sanitize_text(str(value or ""), 120)
        if not clean:
            raise ValueError("Schedule name must not be empty.")
        return clean

    @field_validator("title", mode="before")
    @classmethod
    def _norm_title(cls, value: Any) -> str:
        return sanitize_text(str(value or ""), 160)

    @field_validator("dayOfWeek", mode="before")
    @classmethod
    def _norm_day(cls, value: Any) -> Literal["*"] | int:
        if value is None or str(value).strip() in ("", "*", "daily", "all"):
            return "*"
        if isinstance(value, bool):
            raise ValueError("dayOfWeek must be '*' or integer 0..6.")
        if isinstance(value, int):
            if 0 <= value <= 6:
                return value
            raise ValueError("dayOfWeek must be '*' or integer 0..6.")
        raw = str(value).strip().lower()
        if raw in _DAY_NAME_MAP:
            return _DAY_NAME_MAP[raw]
        if raw.isdigit():
            num = int(raw)
            if 0 <= num <= 6:
                return num
        raise ValueError("dayOfWeek must be '*' or integer 0..6 (0=Monday..6=Sunday).")

    @field_validator("startTime", mode="before")
    @classmethod
    def _norm_time(cls, value: Any) -> str:
        raw = str(value or "").strip()
        if not _TIME_HHMM_RE.match(raw):
            raise ValueError("startTime must be formatted as HH:MM (UTC 00:00..23:59).")
        return raw

    @field_validator("sourceUrl", mode="before")
    @classmethod
    def _norm_url(cls, value: Any) -> str:
        raw = str(value or "").strip()
        if not raw.lower().startswith(("http://", "https://")):
            raise ValueError("sourceUrl must use http:// or https:// scheme.")
        return raw

    @field_validator("mediaType", mode="before")
    @classmethod
    def _norm_media_type(cls, value: Any, info: ValidationInfo) -> str:
        raw = str(value or "").strip().lower()
        if raw in ("", "auto"):
            src = str(info.data.get("sourceUrl") or "").strip()
            return infer_media_type_hint(src) if src else "video"
        return raw

    @field_validator("venueMode", mode="before")
    @classmethod
    def _norm_venue_mode(cls, value: Any) -> str:
        return str(value or "").strip().lower()

    @field_validator("lightshowPreset", mode="before")
    @classmethod
    def _norm_lightshow_preset(cls, value: Any) -> str:
        return str(value or "").strip().lower()

    @field_validator("brandColorA", "brandColorB", mode="before")
    @classmethod
    def _norm_brand_color(cls, value: Any) -> str:
        clean = str(value or "").strip()
        if not clean:
            return ""
        if not _HEX_COLOR_RE.match(clean):
            raise ValueError("Brand color must be empty or #RRGGBB.")
        return clean.upper()

    @field_validator("eventTitle", mode="before")
    @classmethod
    def _norm_event_title(cls, value: Any) -> str:
        return sanitize_text(str(value or ""), 80)

    @field_validator("eventTicker", mode="before")
    @classmethod
    def _norm_event_ticker(cls, value: Any) -> str:
        return sanitize_text(str(value or ""), 160)

    @field_validator("broadcastText", mode="before")
    @classmethod
    def _norm_broadcast_text(cls, value: Any) -> str:
        return sanitize_text(str(value or ""), 120)


class EventScheduler:
    """Manages persisted UTC event timetables (max 64) and 24/7 Auto-DJ fallback for empty rooms."""

    def __init__(
        self,
        data_dir: Path,
        *,
        max_entries: int = MAX_SCHEDULE_ENTRIES,
        auto_dj_cooldown_seconds: float = AUTO_DJ_COOLDOWN_SECONDS,
    ) -> None:
        self.data_dir = data_dir
        self.schedules_path = self.data_dir / "schedules.json"
        self.max_entries = max(1, min(int(max_entries), MAX_SCHEDULE_ENTRIES))
        self.auto_dj_cooldown_seconds = max(1.0, float(auto_dj_cooldown_seconds))
        self._schedules: list[ScheduleEntry] = []
        self._fired_windows: dict[tuple[str, int, str], float] = {}
        self._autodj_last_epoch: dict[int, float] = {}
        self.load()

    def load(self) -> None:
        self._schedules.clear()
        if not self.schedules_path.exists():
            return
        try:
            raw = json.loads(self.schedules_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return
        raw_list = raw.get("schedules", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
        if not isinstance(raw_list, list):
            return
        seen: set[str] = set()
        for item in raw_list:
            if len(self._schedules) >= self.max_entries:
                break
            try:
                entry = ScheduleEntry.model_validate(item)
            except Exception:
                continue
            if not entry.id:
                entry.id = uuid.uuid4().hex[:12]
            if entry.id in seen:
                continue
            seen.add(entry.id)
            self._schedules.append(entry)

    def _save(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "schedules": [entry.model_dump(mode="json") for entry in self._schedules],
        }
        fd, tmp_name = tempfile.mkstemp(dir=str(self.data_dir), prefix=".tmp-sched-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
            os.replace(tmp_name, self.schedules_path)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

    def list_schedules(self) -> list[dict[str, Any]]:
        return [entry.model_dump(mode="json") for entry in self._schedules]

    def upsert_schedule(self, entry: ScheduleEntry) -> ScheduleEntry:
        norm = entry.model_copy()
        if not norm.id:
            norm.id = uuid.uuid4().hex[:12]

        for idx, existing in enumerate(self._schedules):
            if existing.id == norm.id:
                self._schedules[idx] = norm
                self._save()
                return norm

        if len(self._schedules) >= self.max_entries:
            raise ScheduleError(
                f"Maximum number of schedule rules ({self.max_entries}) reached.",
                status_code=400,
            )

        self._schedules.append(norm)
        self._save()
        return norm

    def delete_schedule(self, schedule_id: str) -> bool:
        clean_id = (schedule_id or "").strip()
        before = len(self._schedules)
        self._schedules = [s for s in self._schedules if s.id != clean_id]
        if len(self._schedules) == before:
            return False
        self._save()
        return True

    def _prune_fired_windows(self, current_minute_key: str) -> None:
        if len(self._fired_windows) <= MAX_FIRED_WINDOW_CACHE:
            stale = [k for k in self._fired_windows if k[2] != current_minute_key]
            if len(stale) > 64:
                for k in stale:
                    self._fired_windows.pop(k, None)
            return
        stale = [k for k in self._fired_windows if k[2] != current_minute_key]
        for k in stale:
            self._fired_windows.pop(k, None)

    def tick_once(
        self,
        now_utc: datetime | None = None,
        *,
        settings: ServerSettings,
        room_manager: Any,
        on_scheduled_event: Callable[[ScheduleEntry, list[int]], None] | None = None,
        on_enqueued: Callable[[str, MediaType], None] | None = None,
    ) -> dict[str, Any]:
        """Run one deterministic scheduler + Auto-DJ evaluation tick."""
        now = now_utc or datetime.now(timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        else:
            now = now.astimezone(timezone.utc)

        minute_key = now.strftime("%Y-%m-%d %H:%M")
        hhmm = now.strftime("%H:%M")
        weekday = now.weekday()
        now_epoch = now.timestamp()
        self._prune_fired_windows(minute_key)

        connected_rooms: list[dict[str, Any]] = room_manager.get_connected_rooms()
        connected_idle_ids = [r["room"] for r in connected_rooms if r["queueCount"] == 0]

        scheduled_triggered: list[dict[str, Any]] = []
        auto_dj_triggered: list[dict[str, Any]] = []

        # 1. Event Timetable rules
        for rule in list(self._schedules):
            if not rule.enabled:
                continue
            if rule.startTime != hhmm:
                continue
            if rule.dayOfWeek != "*" and int(rule.dayOfWeek) != weekday:
                continue

            if rule.roomId >= 0:
                target_rooms = [rule.roomId]
            else:
                target_rooms = list(connected_idle_ids)

            fired_rooms: list[int] = []
            for rid in target_rooms:
                dedupe_key = (rule.id, rid, minute_key)
                if dedupe_key in self._fired_windows:
                    continue
                try:
                    room_manager.system_enqueue(
                        rid,
                        source_url=rule.sourceUrl,
                        title=rule.title or rule.name,
                        media_type=rule.mediaType,
                        submitted_by="Schedule",
                        play_now=True,
                        enable_event_sync=rule.enableEventSync,
                    )
                    self._fired_windows[dedupe_key] = now_epoch
                    fired_rooms.append(rid)
                except Exception as exc:
                    logger.warning("Scheduled rule %s failed for room %s: %s", rule.id, rid, exc)

            if fired_rooms:
                scheduled_triggered.append(
                    {
                        "id": rule.id,
                        "name": rule.name,
                        "rooms": fired_rooms,
                        "enableEventSync": rule.enableEventSync,
                    }
                )
                if on_enqueued is not None:
                    try:
                        on_enqueued(rule.sourceUrl, rule.mediaType)
                    except Exception as exc:
                        logger.debug("Scheduled enqueue pre-warm callback failed: %s", exc)
                if on_scheduled_event is not None:
                    try:
                        on_scheduled_event(rule, fired_rooms)
                    except Exception as exc:
                        logger.debug("Scheduled event callback failed: %s", exc)

        # 2. 24/7 Auto-DJ fallback for connected rooms whose queue is still empty
        if settings.enableWebRemoteRooms:
            refreshed_connected: list[dict[str, Any]] = room_manager.get_connected_rooms()

            for room_info in refreshed_connected:
                if room_info["queueCount"] > 0:
                    continue
                rid = int(room_info["room"])
                resolved = _resolve_room_auto_dj_target(room_info, settings)
                if resolved is None:
                    continue
                dj_url, dj_title = resolved

                last_epoch = self._autodj_last_epoch.get(rid, -1e18)
                if (now_epoch - last_epoch) < self.auto_dj_cooldown_seconds:
                    continue

                dj_media_type = infer_auto_dj_media_type(dj_url, settings)
                try:
                    room_manager.system_enqueue(
                        rid,
                        source_url=dj_url,
                        title=dj_title,
                        media_type=dj_media_type,
                        submitted_by="Auto-DJ",
                        play_now=True,
                        enable_event_sync=False,
                    )
                    self._autodj_last_epoch[rid] = now_epoch
                    auto_dj_triggered.append(
                        {"room": rid, "title": dj_title, "mediaType": dj_media_type}
                    )
                    if on_enqueued is not None:
                        try:
                            on_enqueued(dj_url, dj_media_type)
                        except Exception as exc:
                            logger.debug("Auto-DJ enqueue pre-warm callback failed: %s", exc)
                except Exception as exc:
                    logger.warning("Auto-DJ enqueue failed for room %s: %s", rid, exc)

        return {
            "scheduledTriggered": scheduled_triggered,
            "autoDjTriggered": auto_dj_triggered,
        }

    def trigger_room_auto_dj_if_idle(
        self,
        room_id: int,
        *,
        settings: ServerSettings,
        room_manager: Any,
        now_utc: datetime | None = None,
        respect_cooldown: bool = False,
    ) -> dict[str, Any] | None:
        """Immediately enqueue effective Auto-DJ into a single empty room (zero 30s wait)."""
        if not settings.enableWebRemoteRooms:
            return None
        state = room_manager.get_state(room_id, mark_polled=False)
        if state.get("items"):
            return None

        resolved = _resolve_room_auto_dj_target(state, settings)
        if resolved is None:
            return None
        dj_url, dj_title = resolved
        dj_media_type = infer_auto_dj_media_type(dj_url, settings)

        now = now_utc or datetime.now(timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        else:
            now = now.astimezone(timezone.utc)
        now_epoch = now.timestamp()

        rid = int(room_id)
        if respect_cooldown:
            last_epoch = self._autodj_last_epoch.get(rid, -1e18)
            if (now_epoch - last_epoch) < self.auto_dj_cooldown_seconds:
                return None
        try:
            target = room_manager.system_enqueue(
                rid,
                source_url=dj_url,
                title=dj_title,
                media_type=dj_media_type,
                submitted_by="Auto-DJ",
                play_now=True,
                enable_event_sync=False,
            )
            self._autodj_last_epoch[rid] = now_epoch
            return {
                "room": rid,
                "slot": target.slot,
                "seq": target.seq,
                "title": target.title,
                "mediaType": target.media_type,
                "sourceUrl": target.public_source_url,
            }
        except Exception as exc:
            logger.warning("Immediate Auto-DJ kickoff failed for room %s: %s", rid, exc)
            return None
