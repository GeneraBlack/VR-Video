from __future__ import annotations

import json
import logging
import os
import re
import tempfile
import time
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

ANALYTICS_RETENTION_DAYS = 7
DEFAULT_FLUSH_INTERVAL_SECONDS = 60.0

ALLOWED_SOURCES: tuple[str, ...] = (
    "youtube",
    "twitch",
    "jellyfin",
    "soundcloud",
    "spotify",
    "radio",
    "direct",
    "peertube",
    "bandcamp",
    "mixcloud",
    "archive_org",
    "podcast",
    "kick",
    "live_restream",
)
_ALLOWED_SOURCES_SET: frozenset[str] = frozenset(ALLOWED_SOURCES)
_PEERTUBE_WATCH_PATH_RE = re.compile(r"^/(?:w/[A-Za-z0-9]{6,32}|videos/watch/[A-Za-z0-9-]{6,64})(?:/|$)")
_PEERTUBE_KNOWN_HOSTS: frozenset[str] = frozenset(
    {"video.blender.org", "framatube.org", "peertube.tv", "tilvids.com"}
)
_PODCAST_KNOWN_HOSTS: frozenset[str] = frozenset(
    {
        "podcasts.apple.com",
        "anchor.fm",
        "podbean.com",
        "buzzsprout.com",
        "transistor.fm",
        "spreaker.com",
        "feeds.simplecast.com",
        "feeds.megaphone.fm",
    }
)
_LIVE_RESTREAM_SCHEMES: frozenset[str] = frozenset(
    {"rtsp", "rtsps", "rtmp", "rtmps", "srt", "udp", "rtp", "mms", "mmsh"}
)

_COUNTER_KEYS: tuple[str, ...] = (
    "totalResolves",
    "cacheHits",
    "cacheMisses",
    "ytdlpErrors",
    "transcodeJobs",
    "vocalReduceJobs",
    "roomEnqueues",
)


def _utc_today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _empty_sources() -> dict[str, int]:
    return {src: 0 for src in ALLOWED_SOURCES}


def _empty_day_bucket() -> dict[str, Any]:
    bucket: dict[str, Any] = {k: 0 for k in _COUNTER_KEYS}
    bucket["sources"] = _empty_sources()
    return bucket


def _sanitize_day_bucket(raw: Any) -> dict[str, Any]:
    """Strictly sanitize a loaded day bucket so ONLY integer counters and allowlisted source counts survive."""
    clean = _empty_day_bucket()
    if not isinstance(raw, dict):
        return clean
    for key in _COUNTER_KEYS:
        val = raw.get(key)
        if isinstance(val, int) and not isinstance(val, bool) and val >= 0:
            clean[key] = val
    raw_sources = raw.get("sources")
    if isinstance(raw_sources, dict):
        for src in ALLOWED_SOURCES:
            sval = raw_sources.get(src)
            if isinstance(sval, int) and not isinstance(sval, bool) and sval >= 0:
                clean["sources"][src] = sval
    return clean


def classify_media_source(
    url: str,
    *,
    jellyfin_base_url: str = "",
    spotify_bridged: bool = False,
    is_radio: bool = False,
    is_live_restream: bool = False,
    is_podcast: bool = False,
    server_list_kind: str = "",
) -> str:
    """Classify a media request into one of the allowlisted aggregate source categories (never persists URLs)."""
    if spotify_bridged:
        return "spotify"
    if is_radio:
        return "radio"
    if is_live_restream:
        return "live_restream"
    kind = (server_list_kind or "").strip().lower()
    if is_podcast or kind == "rss_feed":
        return "podcast"
    if kind == "peertube":
        return "peertube"
    if kind == "archive_org":
        return "archive_org"
    raw = (url or "").strip()
    if jellyfin_base_url or any(marker in raw for marker in ("/Videos/", "/Audio/", "/Items/")):
        return "jellyfin"
    try:
        parsed = urlparse(raw)
        scheme = (parsed.scheme or "").lower()
        host = (parsed.hostname or "").lower().rstrip(".")
        path = (parsed.path or "").lower()
    except ValueError:
        return "direct"
    if scheme in _LIVE_RESTREAM_SCHEMES or path.endswith(".mpd") or "/manifest(format=mpd" in raw.lower():
        return "live_restream"
    if host in ("youtu.be", "www.youtu.be") or host == "youtube.com" or host.endswith(".youtube.com"):
        return "youtube"
    if (
        host in ("twitch.tv", "www.twitch.tv", "m.twitch.tv", "clips.twitch.tv")
        or host == "ttvnw.net"
        or host.endswith(".ttvnw.net")
    ):
        return "twitch"
    if host == "kick.com" or host.endswith(".kick.com"):
        return "kick"
    if host in ("soundcloud.com", "www.soundcloud.com", "m.soundcloud.com", "on.soundcloud.com"):
        return "soundcloud"
    if host == "bandcamp.com" or host.endswith(".bandcamp.com") or host == "bcbits.com" or host.endswith(".bcbits.com"):
        return "bandcamp"
    if host == "mixcloud.com" or host.endswith(".mixcloud.com"):
        return "mixcloud"
    if host == "archive.org" or host.endswith(".archive.org"):
        return "archive_org"
    if host == "open.spotify.com":
        return "spotify"
    if host.endswith(".api.radio-browser.info"):
        return "radio"
    if (
        host in _PEERTUBE_KNOWN_HOSTS
        or host.startswith("peertube.")
        or _PEERTUBE_WATCH_PATH_RE.match(parsed.path or "")
    ):
        return "peertube"
    if (
        host in _PODCAST_KNOWN_HOSTS
        or any(host.endswith(f".{dom}") for dom in _PODCAST_KNOWN_HOSTS)
        or path.endswith((".rss", "/feed.xml", "/podcast.xml"))
    ):
        return "podcast"
    return "direct"


class AnalyticsTracker:
    """Privacy-safe aggregate analytics tracker persisted to `data_dir/analytics.json`.

    Strictly stores ONLY daily integer counters (last 7 days) and allowlisted source totals.
    ZERO IP addresses, ZERO usernames, ZERO URLs, ZERO PII are ever recorded or written to disk.
    """

    def __init__(
        self,
        file_path: Path,
        *,
        flush_interval_seconds: float = DEFAULT_FLUSH_INTERVAL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        date_provider: Callable[[], str] = _utc_today_str,
    ) -> None:
        self.file_path = file_path
        self._flush_interval = max(0.0, float(flush_interval_seconds))
        self._clock = clock
        self._date_provider = date_provider
        self._days: dict[str, dict[str, Any]] = {}
        self._dirty: bool = False
        self._last_flush_mono: float = self._clock()
        self._load()

    def _valid_date_window(self, today_str: str) -> set[str]:
        try:
            today_dt = datetime.strptime(today_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            today_dt = datetime.now(timezone.utc)
        return {
            (today_dt - timedelta(days=offset)).strftime("%Y-%m-%d")
            for offset in range(ANALYTICS_RETENTION_DAYS)
        }

    def _prune_old_days(self, today_str: str) -> None:
        keep = self._valid_date_window(today_str)
        stale = [d for d in self._days if d not in keep]
        for d in stale:
            self._days.pop(d, None)

    def _load(self) -> None:
        if not self.file_path.exists():
            return
        try:
            raw = json.loads(self.file_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return
        if not isinstance(raw, dict):
            return
        raw_days = raw.get("days")
        if not isinstance(raw_days, dict):
            return
        today_str = self._date_provider()
        keep = self._valid_date_window(today_str)
        for day_key, bucket in raw_days.items():
            if isinstance(day_key, str) and day_key in keep:
                self._days[day_key] = _sanitize_day_bucket(bucket)

    def _today_bucket(self) -> dict[str, Any]:
        today_str = self._date_provider()
        self._prune_old_days(today_str)
        bucket = self._days.get(today_str)
        if bucket is None:
            bucket = _empty_day_bucket()
            self._days[today_str] = bucket
        return bucket

    def _maybe_flush(self) -> None:
        if not self._dirty:
            return
        now = self._clock()
        if (now - self._last_flush_mono) >= self._flush_interval:
            self.flush(force=True)

    def flush(self, *, force: bool = False) -> bool:
        """Atomically persist aggregate daily counters to `analytics.json` (debounced unless `force=True`)."""
        if not self._dirty and not force:
            return False
        now = self._clock()
        if not force and (now - self._last_flush_mono) < self._flush_interval:
            return False

        today_str = self._date_provider()
        self._prune_old_days(today_str)
        payload = {
            "version": 1,
            "days": {
                day_key: _sanitize_day_bucket(self._days[day_key])
                for day_key in sorted(self._days.keys())
            },
        }
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(dir=str(self.file_path.parent), prefix=".tmp-analytics-", suffix=".json")
            try:
                with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                    json.dump(payload, handle, indent=2, ensure_ascii=False)
                    handle.write("\n")
                os.replace(tmp_name, self.file_path)
            except Exception:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
                raise
            self._dirty = False
            self._last_flush_mono = now
            return True
        except OSError as exc:
            logger.warning("Failed to persist analytics.json: %s", exc)
            return False

    def record_resolve(
        self,
        *,
        source: str = "direct",
        cache_hit: bool = False,
        ytdlp_error: bool = False,
    ) -> None:
        bucket = self._today_bucket()
        bucket["totalResolves"] += 1
        if ytdlp_error:
            bucket["ytdlpErrors"] += 1
        elif cache_hit:
            bucket["cacheHits"] += 1
        else:
            bucket["cacheMisses"] += 1

        norm_src = source if source in _ALLOWED_SOURCES_SET else "direct"
        bucket["sources"][norm_src] += 1
        self._dirty = True
        self._maybe_flush()

    def record_transcode(self, *, vocal_reduce: bool = False) -> None:
        bucket = self._today_bucket()
        if vocal_reduce:
            bucket["vocalReduceJobs"] += 1
        else:
            bucket["transcodeJobs"] += 1
        self._dirty = True
        self._maybe_flush()

    def record_room_enqueue(self, *, source: str = "") -> None:
        bucket = self._today_bucket()
        bucket["roomEnqueues"] += 1
        if source in ("spotify", "radio"):
            bucket["sources"][source] += 1
        self._dirty = True
        self._maybe_flush()

    def summary(self) -> dict[str, Any]:
        """Return aggregated today & 7-day analytics metrics with zero PII."""
        today_str = self._date_provider()
        self._prune_old_days(today_str)

        today_raw = self._days.get(today_str) or _empty_day_bucket()
        today_out: dict[str, Any] = {
            "date": today_str,
            **{k: int(today_raw[k]) for k in _COUNTER_KEYS},
            "sources": {src: int(today_raw["sources"][src]) for src in ALLOWED_SOURCES},
        }

        totals = _empty_day_bucket()
        for bucket in self._days.values():
            for key in _COUNTER_KEYS:
                totals[key] += int(bucket[key])
            for src in ALLOWED_SOURCES:
                totals["sources"][src] += int(bucket["sources"][src])

        cache_lookups = totals["cacheHits"] + totals["cacheMisses"]
        cache_hit_rate = round((totals["cacheHits"] / cache_lookups) * 100.0, 1) if cache_lookups > 0 else 0.0
        ytdlp_error_rate = (
            round((totals["ytdlpErrors"] / totals["totalResolves"]) * 100.0, 1)
            if totals["totalResolves"] > 0
            else 0.0
        )

        return {
            "today": today_out,
            "last7Days": {
                **{k: int(totals[k]) for k in _COUNTER_KEYS},
                "sources": {src: int(totals["sources"][src]) for src in ALLOWED_SOURCES},
            },
            "cacheHitRatePct": cache_hit_rate,
            "ytdlpErrorRatePct": ytdlp_error_rate,
            "sources": {src: int(totals["sources"][src]) for src in ALLOWED_SOURCES},
        }
