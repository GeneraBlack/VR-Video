from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import shutil
import tempfile
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import MAX_LIVE_CHANNELS
from .community import sanitize_text
from .models import utc_now_iso

logger = logging.getLogger(__name__)

LIVE_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,31}$")
LIVE_FILENAME_RE = re.compile(r"^(?:index\.m3u8|init\.mp4|seg_[A-Za-z0-9_-]{1,32}\.(?:ts|m4s))$")
LIVE_SEGMENT_FILE_RE = re.compile(r"^seg_[A-Za-z0-9_-]{1,32}\.(?:ts|m4s)$")

MAX_SEGMENT_BYTES = 8 * 1024 * 1024  # 8 MB per segment / manifest
MAX_SEGMENTS_PER_CHANNEL = 12
MAX_GLOBAL_LIVE_CACHE_BYTES = 128 * 1024 * 1024  # 128 MB global ring-buffer cap
LIVE_STALE_SECONDS = 20.0
PBKDF2_ITERATIONS = 100_000


class LiveIngestError(RuntimeError):
    """Error raised during Live-HLS channel administration or segment ingest."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def validate_live_slug(slug: str) -> str:
    clean = (slug or "").strip().lower()
    if not LIVE_SLUG_RE.match(clean):
        raise LiveIngestError(
            "Channel slug must be 2..32 lowercase alphanumeric characters or hyphens (starting with a-z or 0-9).",
            status_code=400,
        )
    return clean


def validate_live_filename(filename: str) -> str:
    clean = (filename or "").strip()
    if not LIVE_FILENAME_RE.match(clean):
        raise LiveIngestError(
            "Invalid HLS filename. Allowed: index.m3u8, init.mp4, or seg_<name>.ts/.m4s.",
            status_code=400,
        )
    return clean


def live_content_type_for_filename(filename: str) -> str:
    low = (filename or "").lower()
    if low.endswith(".m3u8"):
        return "application/vnd.apple.mpegurl"
    if low.endswith(".ts"):
        return "video/mp2t"
    return "video/mp4"


def hash_stream_key(stream_key: str, *, iterations: int = PBKDF2_ITERATIONS) -> str:
    """Hash a DJ live stream key with PBKDF2-HMAC-SHA256 and a 128-bit random salt."""
    raw = (stream_key or "").strip()
    if not raw:
        raise LiveIngestError("Stream key cannot be empty.", status_code=400)
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", raw.encode("utf-8"), salt, int(iterations))
    return f"pbkdf2_sha256${int(iterations)}${salt.hex()}${digest.hex()}"


def verify_stream_key_hash(candidate: str, stored_hash: str) -> bool:
    """Verify a candidate stream key against a PBKDF2-HMAC-SHA256 hash in constant time."""
    cand = (candidate or "").strip()
    stored = (stored_hash or "").strip()
    if not cand or not stored:
        return False
    parts = stored.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected = bytes.fromhex(parts[3])
    except ValueError:
        return False
    if iterations < 1000 or not salt or not expected:
        return False
    derived = hashlib.pbkdf2_hmac("sha256", cand.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(derived, expected)


def build_ffmpeg_push_command(base_url: str, slug: str, stream_key: str = "<STREAM_KEY>") -> str:
    """Build a ready-to-paste HTTPS-PUT HLS push command for OBS / FFmpeg DJs."""
    clean_base = (base_url or "https://your-ns8-host.example").strip().rstrip("/")
    ingest_base = f"{clean_base}/api/v1/live/ingest/{slug}"
    return (
        f'ffmpeg -re -i "<INPUT_OR_OBS_STREAM>" '
        f"-c:v libx264 -preset veryfast -pix_fmt yuv420p -g 60 -c:a aac -b:a 192k -ac 2 "
        f"-f hls -hls_time 2 -hls_list_size 6 -hls_flags independent_segments "
        f'-method PUT -headers "Authorization: Bearer {stream_key}\\r\\n" '
        f'-hls_segment_filename "{ingest_base}/seg_%05d.ts" '
        f'"{ingest_base}/index.m3u8"'
    )


@dataclass
class LiveChannelRecord:
    id: str
    slug: str
    title: str
    stream_key_hash: str
    pull_url: str = ""
    created_at: str = ""

    @property
    def mode(self) -> str:
        return "pull" if self.pull_url else "push"

    def to_persisted_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "slug": self.slug,
            "title": self.title,
            "streamKeyHash": self.stream_key_hash,
            "pullUrl": self.pull_url,
            "createdAt": self.created_at,
        }


class LiveChannelManager:
    """Manages up to 8 Self-Hosted DJ Live-HLS Push & Pull channels with ring-buffer eviction."""

    def __init__(
        self,
        data_dir: Path,
        *,
        cache_dir: Path | None = None,
        max_channels: int = MAX_LIVE_CHANNELS,
        max_segment_bytes: int = MAX_SEGMENT_BYTES,
        max_segments_per_channel: int = MAX_SEGMENTS_PER_CHANNEL,
        max_global_cache_bytes: int = MAX_GLOBAL_LIVE_CACHE_BYTES,
        stale_seconds: float = LIVE_STALE_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.data_dir = data_dir
        self.channels_path = self.data_dir / "live-channels.json"
        self.cache_dir = cache_dir or (self.data_dir / "live-cache")
        self.max_channels = max(1, min(int(max_channels), MAX_LIVE_CHANNELS))
        self.max_segment_bytes = max(1024, int(max_segment_bytes))
        self.max_segments_per_channel = max(1, int(max_segments_per_channel))
        self.max_global_cache_bytes = max(4096, int(max_global_cache_bytes))
        self.stale_seconds = max(1.0, float(stale_seconds))
        self._clock = clock

        self._channels: dict[str, LiveChannelRecord] = {}
        self._last_ingest_mono: dict[str, float] = {}
        self._segment_seq: dict[tuple[str, str], int] = {}
        self._seq_counter: int = 0
        self.load()

    def load(self) -> None:
        """Load persisted channels from `data_dir/live-channels.json`."""
        self._channels.clear()
        if not self.channels_path.exists():
            return
        try:
            raw = json.loads(self.channels_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return
        raw_list = raw.get("channels", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
        if not isinstance(raw_list, list):
            return
        for item in raw_list[: self.max_channels]:
            if not isinstance(item, dict):
                continue
            slug = str(item.get("slug") or "").strip().lower()
            if not LIVE_SLUG_RE.match(slug) or slug in self._channels:
                continue
            key_hash = str(item.get("streamKeyHash") or "").strip()
            if not key_hash:
                continue
            self._channels[slug] = LiveChannelRecord(
                id=str(item.get("id") or uuid.uuid4().hex[:12])[:64],
                slug=slug,
                title=sanitize_text(str(item.get("title") or slug), 120) or slug,
                stream_key_hash=key_hash,
                pull_url=str(item.get("pullUrl") or "").strip()[:2048],
                created_at=str(item.get("createdAt") or utc_now_iso()),
            )

    def _save(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "channels": [rec.to_persisted_dict() for rec in self._channels.values()],
        }
        fd, tmp_name = tempfile.mkstemp(dir=str(self.data_dir), prefix=".tmp-live-", suffix=".json")
        try:
            if os.name == "posix":
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
            os.replace(tmp_name, self.channels_path)
            if os.name == "posix":
                os.chmod(self.channels_path, 0o600)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

    def get_channel(self, slug: str) -> LiveChannelRecord | None:
        clean = (slug or "").strip().lower()
        if not LIVE_SLUG_RE.match(clean):
            return None
        return self._channels.get(clean)

    def _liveness(self, rec: LiveChannelRecord) -> tuple[bool, int | None]:
        last_mono = self._last_ingest_mono.get(rec.slug)
        if last_mono is not None:
            age = max(0.0, self._clock() - last_mono)
            if age <= self.stale_seconds:
                return True, int(round(age))
            if rec.pull_url:
                return True, None
            return False, int(round(age))
        if rec.pull_url:
            return True, None
        return False, None

    def _format_public_channel(self, rec: LiveChannelRecord, base_url: str) -> dict[str, Any]:
        is_live, ago = self._liveness(rec)
        clean_base = (base_url or "").strip().rstrip("/")
        playback_url = f"{clean_base}/api/v1/live/{rec.slug}/index.m3u8" if clean_base else f"/api/v1/live/{rec.slug}/index.m3u8"
        return {
            "slug": rec.slug,
            "title": rec.title,
            "isLive": is_live,
            "mode": rec.mode,
            "playbackUrl": playback_url,
            "lastSegmentAgoSeconds": ago,
        }

    def _format_admin_channel(
        self,
        rec: LiveChannelRecord,
        base_url: str,
        *,
        plaintext_key: str | None = None,
    ) -> dict[str, Any]:
        pub = self._format_public_channel(rec, base_url)
        clean_base = (base_url or "").strip().rstrip("/")
        ingest_base = f"{clean_base}/api/v1/live/ingest/{rec.slug}" if clean_base else f"/api/v1/live/ingest/{rec.slug}"
        key_for_cmd = plaintext_key if plaintext_key else "<STREAM_KEY>"
        return {
            "id": rec.id,
            **pub,
            "pullUrl": rec.pull_url,
            "ingestBaseUrl": ingest_base,
            "ffmpegPushCommand": build_ffmpeg_push_command(base_url, rec.slug, key_for_cmd),
            "createdAt": rec.created_at,
        }

    def list_public_channels(self, base_url: str = "") -> list[dict[str, Any]]:
        out = [self._format_public_channel(rec, base_url) for rec in self._channels.values()]
        out.sort(key=lambda c: (not c["isLive"], c["slug"]))
        return out

    def list_admin_channels(self, base_url: str = "") -> list[dict[str, Any]]:
        out = [self._format_admin_channel(rec, base_url) for rec in self._channels.values()]
        out.sort(key=lambda c: c["slug"])
        return out

    def create_channel(
        self,
        *,
        slug: str,
        title: str,
        pull_url: str = "",
        base_url: str = "",
    ) -> tuple[dict[str, Any], str, str]:
        """Create a new live channel and return `(admin_channel, plaintext_key_once, ffmpeg_cmd)`."""
        clean_slug = validate_live_slug(slug)
        if clean_slug in self._channels:
            raise LiveIngestError(f"Live channel '{clean_slug}' already exists.", status_code=409)
        if len(self._channels) >= self.max_channels:
            raise LiveIngestError(
                f"Maximum number of live channels ({self.max_channels}) reached.",
                status_code=400,
            )

        clean_title = sanitize_text(title, 120) or clean_slug
        clean_pull = (pull_url or "").strip()[:2048]
        if clean_pull and not clean_pull.lower().startswith(
            ("http://", "https://", "rtsp://", "rtsps://", "rtmp://", "rtmps://")
        ):
            raise LiveIngestError(
                "pullUrl must use http://, https://, rtsp://, rtsps://, rtmp://, or rtmps:// scheme.",
                status_code=400,
            )

        stream_key = secrets.token_urlsafe(24)
        rec = LiveChannelRecord(
            id=uuid.uuid4().hex[:12],
            slug=clean_slug,
            title=clean_title,
            stream_key_hash=hash_stream_key(stream_key),
            pull_url=clean_pull,
            created_at=utc_now_iso(),
        )
        self._channels[clean_slug] = rec
        self._save()
        ffmpeg_cmd = build_ffmpeg_push_command(base_url, clean_slug, stream_key)
        admin_item = self._format_admin_channel(rec, base_url, plaintext_key=stream_key)
        return admin_item, stream_key, ffmpeg_cmd

    def rotate_key(self, slug: str, *, base_url: str = "") -> tuple[dict[str, Any], str, str]:
        """Rotate a channel's stream key, returning `(admin_channel, new_key_once, ffmpeg_cmd)`."""
        clean_slug = validate_live_slug(slug)
        rec = self._channels.get(clean_slug)
        if rec is None:
            raise LiveIngestError(f"Live channel '{clean_slug}' not found.", status_code=404)

        new_key = secrets.token_urlsafe(24)
        rec.stream_key_hash = hash_stream_key(new_key)
        self._save()
        ffmpeg_cmd = build_ffmpeg_push_command(base_url, clean_slug, new_key)
        admin_item = self._format_admin_channel(rec, base_url, plaintext_key=new_key)
        return admin_item, new_key, ffmpeg_cmd

    def delete_channel(self, slug: str) -> bool:
        clean_slug = validate_live_slug(slug)
        if clean_slug not in self._channels:
            return False
        self._channels.pop(clean_slug, None)
        self._last_ingest_mono.pop(clean_slug, None)
        stale_seq_keys = [k for k in self._segment_seq if k[0] == clean_slug]
        for k in stale_seq_keys:
            self._segment_seq.pop(k, None)
        self._save()
        ch_dir = self._safe_channel_dir(clean_slug)
        if ch_dir is not None and ch_dir.exists():
            shutil.rmtree(ch_dir, ignore_errors=True)
        return True

    def verify_key(self, slug: str, candidate_key: str) -> bool:
        rec = self.get_channel(slug)
        if rec is None:
            return False
        return verify_stream_key_hash(candidate_key, rec.stream_key_hash)

    def _safe_channel_dir(self, slug: str) -> Path | None:
        if not LIVE_SLUG_RE.match(slug):
            return None
        root = self.cache_dir.resolve()
        candidate = (self.cache_dir / slug).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            return None
        return candidate

    def _safe_asset_path(self, slug: str, filename: str) -> Path | None:
        if not LIVE_SLUG_RE.match(slug) or not LIVE_FILENAME_RE.match(filename):
            return None
        root = self.cache_dir.resolve()
        candidate = (self.cache_dir / slug / filename).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            return None
        return candidate

    def ingest_asset(self, slug: str, filename: str, data: bytes) -> dict[str, Any]:
        """Persist an uploaded HLS manifest or segment into the bounded ring buffer."""
        clean_slug = validate_live_slug(slug)
        clean_file = validate_live_filename(filename)
        rec = self._channels.get(clean_slug)
        if rec is None:
            raise LiveIngestError(f"Live channel '{clean_slug}' not found.", status_code=404)
        if not data:
            raise LiveIngestError("Uploaded HLS payload is empty.", status_code=400)
        if len(data) > self.max_segment_bytes:
            raise LiveIngestError(
                f"Uploaded HLS asset exceeds maximum {self.max_segment_bytes} byte limit.",
                status_code=413,
            )

        was_live, _ = self._liveness(rec)
        ch_dir = self._safe_channel_dir(clean_slug)
        target_path = self._safe_asset_path(clean_slug, clean_file)
        if ch_dir is None or target_path is None:
            raise LiveIngestError("Invalid channel cache path.", status_code=400)

        ch_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(ch_dir), prefix=".tmp-seg-")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.replace(tmp_name, target_path)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

        self._last_ingest_mono[clean_slug] = self._clock()
        if LIVE_SEGMENT_FILE_RE.match(clean_file):
            self._seq_counter += 1
            self._segment_seq[(clean_slug, clean_file)] = self._seq_counter

        self._prune_channel_segments(clean_slug, ch_dir)
        self._enforce_global_cache_cap()

        return {
            "ok": True,
            "slug": clean_slug,
            "filename": clean_file,
            "sizeBytes": len(data),
            "isLive": True,
            "becameLive": not was_live,
            "title": rec.title,
        }

    def _prune_channel_segments(self, slug: str, ch_dir: Path) -> None:
        if not ch_dir.exists():
            return
        seg_files: list[tuple[int, float, Path]] = []
        for child in ch_dir.iterdir():
            if not child.is_file() or not LIVE_SEGMENT_FILE_RE.match(child.name):
                continue
            try:
                mtime = child.stat().st_mtime
            except OSError:
                continue
            seq = self._segment_seq.get((slug, child.name), 0)
            seg_files.append((seq, mtime, child))

        if len(seg_files) <= self.max_segments_per_channel:
            return

        seg_files.sort(key=lambda item: (item[0], item[1], item[2].name))
        excess = len(seg_files) - self.max_segments_per_channel
        for _seq, _mtime, path in seg_files[:excess]:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
            self._segment_seq.pop((slug, path.name), None)

    def total_cache_bytes(self) -> int:
        if not self.cache_dir.exists():
            return 0
        total = 0
        for item in self.cache_dir.rglob("*"):
            if item.is_file():
                try:
                    total += item.stat().st_size
                except OSError:
                    continue
        return total

    def _enforce_global_cache_cap(self) -> None:
        if not self.cache_dir.exists():
            return
        entries: list[tuple[int, int, float, str, Path, int]] = []
        total_bytes = 0
        for ch_dir in self.cache_dir.iterdir():
            if not ch_dir.is_dir():
                continue
            slug = ch_dir.name
            for child in ch_dir.iterdir():
                if not child.is_file():
                    continue
                try:
                    st = child.stat()
                except OSError:
                    continue
                total_bytes += st.st_size
                # Evict media segments before manifests/init segments
                priority = 0 if LIVE_SEGMENT_FILE_RE.match(child.name) else 1
                seq = self._segment_seq.get((slug, child.name), 0)
                entries.append((priority, seq, st.st_mtime, slug, child, st.st_size))

        if total_bytes <= self.max_global_cache_bytes:
            return

        entries.sort(key=lambda item: (item[0], item[1], item[2], item[4].name))
        for _prio, _seq, _mtime, slug, path, size in entries:
            if total_bytes <= self.max_global_cache_bytes:
                break
            try:
                path.unlink(missing_ok=True)
            except OSError:
                continue
            self._segment_seq.pop((slug, path.name), None)
            total_bytes = max(0, total_bytes - size)

    def get_playback_file(self, slug: str, filename: str) -> Path | None:
        """Resolve an active live channel HLS asset safely (returns None when offline or missing)."""
        rec = self.get_channel(slug)
        if rec is None:
            return None
        is_live, _ = self._liveness(rec)
        if not is_live:
            return None
        path = self._safe_asset_path(rec.slug, filename)
        if path is None or not path.is_file():
            return None
        return path
