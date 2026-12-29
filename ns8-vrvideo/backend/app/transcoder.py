from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import logging
import os
import re
import shutil
import tempfile
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode, urlparse

from . import DEFAULT_RELAY_USER_AGENT
from .models import Platform, ServerSettings
from .security import DnsResolver, LIVE_STREAM_SCHEMES, UnsafeUrlError, validate_external_url_async

logger = logging.getLogger(__name__)

DEFAULT_PROBE_CACHE_TTL_SECONDS = 6 * 3600  # 6 hours
DEFAULT_MAX_PROBE_CACHE_ENTRIES = 512
DEFAULT_MAX_CONCURRENT_TRANSCODES = 2
MIN_CONCURRENT_TRANSCODES = 1
MAX_CONCURRENT_TRANSCODES = 4
DEFAULT_MAX_DISK_BYTES = 500 * 1024 * 1024  # 500 MB /tmp LRU cap
DEFAULT_TARGET_HEIGHT = 720
HLS_SEGMENT_SECONDS = 4
FFPROBE_TIMEOUT_SECONDS = 12.0
HLS_READY_TIMEOUT_SECONDS = 20.0
HLS_ACQUIRE_TIMEOUT_SECONDS = 1.0
DEFAULT_MAX_JOB_RUNTIME_SECONDS = 3600.0
SAFE_FFMPEG_PROTOCOL_WHITELIST = "http,https,tcp,tls,crypto"
SAFE_FFMPEG_LIVE_PROTOCOL_WHITELIST = "http,https,rtmp,rtmps,rtmpt,rtmpts,rtsp,rtsps,srt,mms,mmsh,rtp,udp,tcp,tls,crypto"
SAFE_FFMPEG_RW_TIMEOUT_US = "15000000"
LIVE_HLS_SEGMENT_SECONDS = 2
LIVE_HLS_LIST_SIZE = 6
LIVE_RESTREAM_IDLE_TIMEOUT_SECONDS = 90.0
DEFAULT_LIVE_PLAYLIST_STALE_SECONDS = 25.0
DEFAULT_VOD_IDLE_TIMEOUT_SECONDS = 180.0


def _posix_nice_preexec(niceness: int) -> Callable[[], None] | None:
    """Lower subprocess CPU scheduling priority on Linux so live Uvicorn HLS proxy never starves."""
    if os.name != "posix":
        return None

    def _lower_prio() -> None:
        try:
            os.nice(niceness)
        except OSError:
            pass

    return _lower_prio
VOCAL_REDUCTION_AUDIO_FILTER = "stereotools=mlev=0.05:slev=1.0,highpass=f=80,dynaudnorm"
DSP_VOCAL_REDUCTION_FILTER = "stereotools=mlev=0.05:slev=1.0,highpass=f=80"
DSP_LOUDNORM_FILTER = "loudnorm=I=-14:TP=-1.5:LRA=11"
ALLOWED_DSP_SPEEDS: tuple[float, ...] = (0.75, 1.0, 1.25, 1.5)

COMPATIBLE_MOBILE_VIDEO_CODECS: frozenset[str] = frozenset({"h264", "avc1"})
COMPATIBLE_MOBILE_AUDIO_CODECS: frozenset[str] = frozenset({"aac", "mp3", ""})
COMPATIBLE_MOBILE_CONTAINERS: frozenset[str] = frozenset({"mp4", "mov", "m4v", "m4a", "hls", "applehttp"})
SAFE_STATIC_AUDIO_CONTAINERS: frozenset[str] = frozenset({"mp3", "m4a", "aac", "mp4"})
SAFE_STATIC_AUDIO_CODECS: frozenset[str] = frozenset({"mp3", "aac", "mp4a", ""})
INCOMPATIBLE_CONTAINERS: frozenset[str] = frozenset(
    {"mkv", "matroska", "avi", "wmv", "flv", "ts", "mpegts", "webm", "ogv", "ogg", "3gp", "mka", "wma", "aiff", "asf"}
)
INCOMPATIBLE_VIDEO_CODECS: frozenset[str] = frozenset(
    {"hevc", "h265", "vp9", "vp8", "av1", "mpeg2video", "mpeg4", "vc1", "wmv3", "theora"}
)
INCOMPATIBLE_AUDIO_CODECS: frozenset[str] = frozenset(
    {
        "ac3",
        "eac3",
        "dts",
        "dca",
        "truehd",
        "mlp",
        "flac",
        "vorbis",
        "opus",
        "pcm_s16le",
        "pcm_s24le",
        "pcm_s32le",
        "pcm_s16be",
        "pcm_s24be",
        "wmav1",
        "wmav2",
        "wmalossless",
        "wmavoice",
        "alac",
    }
)

_SAFE_JOB_KEY_RE = re.compile(r"^[a-f0-9]{16,64}$")
_SAFE_HLS_FILENAME_RE = re.compile(r"^(?:index\.m3u8|seg_\d{5}\.ts)$")

_LANG_ALIAS_MAP: dict[str, str] = {
    "de": "deu",
    "deu": "deu",
    "ger": "deu",
    "german": "deu",
    "en": "eng",
    "eng": "eng",
    "english": "eng",
    "ja": "jpn",
    "jpn": "jpn",
    "fr": "fra",
    "fra": "fra",
    "fre": "fra",
    "es": "spa",
    "spa": "spa",
    "auto": "auto",
}


class TranscodeError(RuntimeError):
    """Base error for probing or mobile transcoding."""

    def __init__(self, message: str, *, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


class TranscodeBusyError(TranscodeError):
    """Raised when all concurrent ffmpeg transcode slots are occupied."""

    def __init__(self, message: str = "Transcoder capacity reached; please retry shortly.") -> None:
        super().__init__(message, status_code=503)


def normalize_audio_lang(lang: str | None) -> str:
    raw = (lang or "").strip().lower().split("-", 1)[0].split("_", 1)[0]
    if not raw:
        return "auto"
    return _LANG_ALIAS_MAP.get(raw, raw[:3])


def _normalize_dsp_speed(speed: float) -> float:
    if isinstance(speed, bool) or not isinstance(speed, (int, float)):
        raise TranscodeError("playback_speed must be one of 0.75, 1.0, 1.25, 1.5.", status_code=400)
    val = float(speed)
    for allowed in ALLOWED_DSP_SPEEDS:
        if abs(val - allowed) < 1e-6:
            return allowed
    raise TranscodeError("playback_speed must be one of 0.75, 1.0, 1.25, 1.5.", status_code=400)


def build_dsp_filter_chain(
    *,
    vocal_reduce: bool = False,
    pitch_semitones: int = 0,
    playback_speed: float = 1.0,
    normalize_audio: bool = False,
    is_video: bool = False,
) -> tuple[str, str | None]:
    """Compose an ffmpeg audio/video DSP filter graph `(af_chain, vf_chain_or_none)`."""
    if isinstance(pitch_semitones, bool) or not isinstance(pitch_semitones, int) or not (-4 <= pitch_semitones <= 4):
        raise TranscodeError("pitch_semitones must be an integer between -4 and 4.", status_code=400)
    speed = _normalize_dsp_speed(playback_speed)

    af_parts: list[str] = []
    vf_chain: str | None = None

    if vocal_reduce:
        af_parts.append(DSP_VOCAL_REDUCTION_FILTER)

    if pitch_semitones != 0:
        factor = 2.0 ** (pitch_semitones / 12.0)
        inv_factor = 2.0 ** (-pitch_semitones / 12.0)
        af_parts.append(f"asetrate=48000*{factor:.6f},aresample=48000,atempo={inv_factor:.6f}")

    if abs(speed - 1.0) >= 1e-6:
        speed_str = f"{speed:g}"
        af_parts.append(f"atempo={speed_str}")
        if is_video and not vocal_reduce:
            vf_chain = f"setpts=PTS/{speed_str}"

    if normalize_audio:
        af_parts.append(DSP_LOUDNORM_FILTER)

    if not af_parts:
        raise TranscodeError("At least one DSP option must be enabled.", status_code=400)

    return ",".join(af_parts), vf_chain


@dataclass(frozen=True)
class AudioTrackInfo:
    index: int
    codec: str
    lang: str
    is_default: bool = False


@dataclass(frozen=True)
class MediaProbeResult:
    container: str
    video_codec: str
    video_profile: str
    pix_fmt: str
    width: int
    height: int
    audio_codec: str
    audio_channels: int
    duration: float = 0.0
    audio_streams: tuple[AudioTrackInfo, ...] = ()


@dataclass(frozen=True)
class JellyfinTranscodeDecision:
    use_hls: bool
    hls_url: str | None
    audio_stream_index: int | None
    reason: str


@dataclass(frozen=True)
class TranscodeDecision:
    needs_transcode: bool
    reason: str
    audio_stream_index: int | None = None
    probe: MediaProbeResult | None = None


@dataclass
class TranscodeJob:
    job_key: str
    source_url: str
    output_dir: Path
    playlist_path: Path
    target_height: int
    audio_lang: str
    created_at: float
    last_accessed: float
    ready_event: asyncio.Event = field(default_factory=asyncio.Event)
    completed: bool = False
    error: str = ""
    is_live: bool = False
    last_playlist_mtime: float = 0.0
    last_playlist_change_at: float = 0.0


def _container_tokens(container: str) -> set[str]:
    return {tok.strip().lower() for tok in (container or "").split(",") if tok.strip()}


def is_mobile_compatible_probe(probe: MediaProbeResult, *, max_height: int = 1080) -> bool:
    """Return True if a probed stream can play on Quest/Android/iOS with 0% CPU passthrough."""
    tokens = _container_tokens(probe.container)
    incompat_tokens = tokens & INCOMPATIBLE_CONTAINERS
    if tokens & COMPATIBLE_MOBILE_CONTAINERS:
        # ffprobe reports all MP4/MOV/M4A files as "mov,mp4,m4a,3gp,3g2,mj2"
        incompat_tokens.discard("3gp")
    if incompat_tokens:
        return False
    if tokens and not (tokens & COMPATIBLE_MOBILE_CONTAINERS):
        return False

    vcodec = (probe.video_codec or "").strip().lower()
    if vcodec:
        if vcodec not in COMPATIBLE_MOBILE_VIDEO_CODECS:
            return False
        if "10" in (probe.pix_fmt or "").lower() or "10" in (probe.video_profile or "").lower():
            return False
        if probe.height > 0 and max_height > 0 and probe.height > max_height:
            return False

    acodec = (probe.audio_codec or "").strip().lower()
    if acodec and acodec not in COMPATIBLE_MOBILE_AUDIO_CODECS:
        return False

    return True


def select_jellyfin_audio_stream_index(
    media_streams: list[dict[str, Any]],
    preferred_lang: str = "auto",
) -> tuple[int | None, bool]:
    """Return (AudioStreamIndex, requires_switch) for the desired audio language in Jellyfin MediaStreams."""
    target_lang = normalize_audio_lang(preferred_lang)
    audio_streams = [
        s for s in media_streams
        if isinstance(s, dict)
        and str(s.get("Type") or "").lower() == "audio"
        and isinstance(s.get("Index"), int)
    ]
    if not audio_streams or target_lang == "auto":
        return None, False

    default_stream = next((s for s in audio_streams if s.get("IsDefault")), audio_streams[0])
    default_idx = int(default_stream["Index"])

    for stream in audio_streams:
        if normalize_audio_lang(stream.get("Language")) == target_lang:
            matched_idx = int(stream["Index"])
            return matched_idx, (matched_idx != default_idx)

    return None, False


def build_jellyfin_hls_url(
    base_url: str,
    item_id: str,
    *,
    media_source_id: str = "",
    audio_stream_index: int | None = None,
    max_height: int = DEFAULT_TARGET_HEIGHT,
    max_width: int = 1280,
    api_key: str = "",
    video_bitrate: int = 4_000_000,
    audio_bitrate: int = 128_000,
) -> str:
    """Build Jellyfin's native master.m3u8 HLS transcoding URL (uses Jellyfin CPU, 0% NS8 CPU)."""
    clean_base = base_url.strip().rstrip("/")
    safe_id = quote(item_id.strip(), safe="")
    params: dict[str, str | int] = {
        "VideoCodec": "h264",
        "AudioCodec": "aac",
        "MaxWidth": max(320, int(max_width)),
        "MaxHeight": max(240, int(max_height)),
        "VideoBitrate": max(500_000, int(video_bitrate)),
        "AudioBitrate": max(64_000, int(audio_bitrate)),
        "TranscodingMaxAudioChannels": 2,
        "SegmentContainer": "ts",
        "BreakOnNonKeyFrames": "true",
    }
    if media_source_id:
        params["MediaSourceId"] = media_source_id.strip()
    if audio_stream_index is not None:
        params["AudioStreamIndex"] = int(audio_stream_index)
    if api_key:
        params["api_key"] = api_key
    return f"{clean_base}/Videos/{safe_id}/master.m3u8?{urlencode(params)}"


def build_jellyfin_audio_stream_url(
    jellyfin_base_url: str,
    item_id: str,
    media_source: dict[str, Any] | None = None,
    *,
    api_key: str = "",
    bitrate: int = 320000,
) -> str:
    """Build a universally playable Jellyfin audio stream URL for VRChat AVPro/Unity.

    Uses direct static passthrough (0% Jellyfin CPU) ONLY when container and audio codec
    are natively supported across PC AVPro MediaFoundation, Android/Quest ExoPlayer, and
    iOS AVFoundation (MP3/M4A/AAC/MP4 with MP3/AAC codec). Otherwise instructs Jellyfin
    to transcode on-the-fly to 320kbps stereo MP3 (audio/mpeg, 0% NS8 CPU).
    """
    base = jellyfin_base_url.strip().rstrip("/")
    safe_id = quote(item_id.strip(), safe="")
    api_suffix = f"&api_key={quote(api_key, safe='')}" if api_key else ""

    container = ""
    audio_codec = ""
    if isinstance(media_source, dict):
        container = str(media_source.get("Container") or "").strip().lower().split(",", 1)[0].strip()
        streams = media_source.get("MediaStreams")
        if isinstance(streams, list):
            first_audio = next(
                (s for s in streams if isinstance(s, dict) and str(s.get("Type") or "").strip().lower() == "audio"),
                None,
            )
            if first_audio is not None:
                audio_codec = str(first_audio.get("Codec") or "").strip().lower()

    if container in SAFE_STATIC_AUDIO_CONTAINERS and audio_codec in SAFE_STATIC_AUDIO_CODECS:
        return f"{base}/Audio/{safe_id}/stream.{container}?Static=true{api_suffix}"

    safe_bitrate = max(64_000, int(bitrate))
    return (
        f"{base}/Audio/{safe_id}/stream.mp3"
        f"?audioCodec=mp3&audioBitRate={safe_bitrate}&maxAudioChannels=2{api_suffix}"
    )


def decide_jellyfin_mobile_strategy(
    base_url: str,
    item_id: str,
    media_source: dict[str, Any],
    *,
    platform: Platform,
    preferred_audio_lang: str = "auto",
    max_height: int = DEFAULT_TARGET_HEIGHT,
    api_key: str = "",
) -> JellyfinTranscodeDecision:
    """Stage 1: Decide whether Jellyfin's native HLS endpoint should be used (0% NS8 CPU)."""
    streams = media_source.get("MediaStreams")
    stream_list = streams if isinstance(streams, list) else []
    media_source_id = str(media_source.get("Id") or item_id).strip()
    container = str(media_source.get("Container") or "").strip().lower()

    audio_idx, audio_switch_needed = select_jellyfin_audio_stream_index(stream_list, preferred_audio_lang)

    video_stream = next(
        (s for s in stream_list if isinstance(s, dict) and str(s.get("Type") or "").lower() == "video"),
        None,
    )
    active_audio = next(
        (
            s for s in stream_list
            if isinstance(s, dict)
            and str(s.get("Type") or "").lower() == "audio"
            and (audio_idx is None or s.get("Index") == audio_idx)
        ),
        None,
    )

    vcodec = str(video_stream.get("Codec") or "").strip().lower() if video_stream else ""
    vprofile = str(video_stream.get("Profile") or "").strip().lower() if video_stream else ""
    vpixfmt = str(video_stream.get("PixelFormat") or "").strip().lower() if video_stream else ""
    vheight = int(video_stream.get("Height") or 0) if video_stream else 0
    acodec = str(active_audio.get("Codec") or "").strip().lower() if active_audio else ""

    reasons: list[str] = []
    if audio_switch_needed:
        reasons.append(f"audio_lang:{normalize_audio_lang(preferred_audio_lang)}")

    if platform in ("android", "ios"):
        tokens = _container_tokens(container)
        incompat_tokens = tokens & INCOMPATIBLE_CONTAINERS
        if tokens & COMPATIBLE_MOBILE_CONTAINERS:
            incompat_tokens.discard("3gp")
        if incompat_tokens:
            reasons.append(f"container:{container}")
        if vcodec and (vcodec in INCOMPATIBLE_VIDEO_CODECS or vcodec not in COMPATIBLE_MOBILE_VIDEO_CODECS):
            reasons.append(f"vcodec:{vcodec}")
        if "10" in vprofile or "10" in vpixfmt:
            reasons.append("10bit_video")
        if acodec and (acodec in INCOMPATIBLE_AUDIO_CODECS or acodec not in COMPATIBLE_MOBILE_AUDIO_CODECS):
            reasons.append(f"acodec:{acodec}")
        if vheight > 0 and max_height > 0 and vheight > max_height:
            reasons.append(f"height:{vheight}>{max_height}")

    if not reasons:
        return JellyfinTranscodeDecision(
            use_hls=False,
            hls_url=None,
            audio_stream_index=None,
            reason="direct_passthrough",
        )

    max_w = int(round(max_height * 16 / 9)) if max_height > 0 else 1280
    hls_url = build_jellyfin_hls_url(
        base_url,
        item_id,
        media_source_id=media_source_id,
        audio_stream_index=audio_idx,
        max_height=max_height,
        max_width=max_w,
        api_key=api_key,
    )
    return JellyfinTranscodeDecision(
        use_hls=True,
        hls_url=hls_url,
        audio_stream_index=audio_idx,
        reason=",".join(reasons),
    )


def parse_ffprobe_json(payload: dict[str, Any]) -> MediaProbeResult:
    """Convert raw ffprobe JSON output into a typed MediaProbeResult."""
    fmt = payload.get("format") if isinstance(payload.get("format"), dict) else {}
    raw_streams = payload.get("streams") if isinstance(payload.get("streams"), list) else []

    container = str(fmt.get("format_name") or "").strip().lower()
    dur_raw = fmt.get("duration")
    try:
        duration = max(0.0, float(dur_raw)) if dur_raw is not None else 0.0
    except (ValueError, TypeError):
        duration = 0.0

    video_codec = ""
    video_profile = ""
    pix_fmt = ""
    width = 0
    height = 0
    audio_codec = ""
    audio_channels = 0
    audio_tracks: list[AudioTrackInfo] = []

    for idx, st in enumerate(raw_streams):
        if not isinstance(st, dict):
            continue
        codec_type = str(st.get("codec_type") or "").lower()
        codec_name = str(st.get("codec_name") or "").strip().lower()
        if codec_type == "video" and not video_codec:
            # Skip attached cover art pictures (mjpeg/png)
            disp = st.get("disposition") if isinstance(st.get("disposition"), dict) else {}
            if disp.get("attached_pic"):
                continue
            video_codec = codec_name
            video_profile = str(st.get("profile") or "").strip()
            pix_fmt = str(st.get("pix_fmt") or "").strip().lower()
            width = int(st.get("width") or 0)
            height = int(st.get("height") or 0)
        elif codec_type == "audio":
            tags = st.get("tags") if isinstance(st.get("tags"), dict) else {}
            disp = st.get("disposition") if isinstance(st.get("disposition"), dict) else {}
            st_lang = normalize_audio_lang(tags.get("language"))
            st_idx = int(st.get("index")) if isinstance(st.get("index"), int) else idx
            is_def = bool(disp.get("default"))
            audio_tracks.append(
                AudioTrackInfo(index=st_idx, codec=codec_name, lang=st_lang, is_default=is_def)
            )
            if not audio_codec:
                audio_codec = codec_name
                audio_channels = int(st.get("channels") or 0)

    return MediaProbeResult(
        container=container,
        video_codec=video_codec,
        video_profile=video_profile,
        pix_fmt=pix_fmt,
        width=width,
        height=height,
        audio_codec=audio_codec,
        audio_channels=audio_channels,
        duration=duration,
        audio_streams=tuple(audio_tracks),
    )


class TranscodeManager:
    """Stage 2 opt-in ffprobe (6h cache) + bounded ffmpeg HLS transcoder with 500MB /tmp LRU cap."""

    def __init__(
        self,
        *,
        work_dir: Path | None = None,
        max_concurrent_transcodes: int = DEFAULT_MAX_CONCURRENT_TRANSCODES,
        max_disk_bytes: int = DEFAULT_MAX_DISK_BYTES,
        probe_cache_ttl_seconds: float = DEFAULT_PROBE_CACHE_TTL_SECONDS,
        max_probe_cache_entries: int = DEFAULT_MAX_PROBE_CACHE_ENTRIES,
        dns_resolver: DnsResolver | None = None,
        resolve_dns: bool = True,
        ffprobe_path: str | None = "auto",
        ffmpeg_path: str | None = "auto",
        max_job_runtime_seconds: float = DEFAULT_MAX_JOB_RUNTIME_SECONDS,
        live_idle_timeout_seconds: float = LIVE_RESTREAM_IDLE_TIMEOUT_SECONDS,
        live_playlist_stale_seconds: float = DEFAULT_LIVE_PLAYLIST_STALE_SECONDS,
        vod_idle_timeout_seconds: float = DEFAULT_VOD_IDLE_TIMEOUT_SECONDS,
        probe_cache_path: Path | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.work_dir = work_dir or (Path(tempfile.gettempdir()) / "vrvideo-transcode")
        self._probe_cache_path: Path | None = probe_cache_path
        self._last_probe_flush_mono: float = 0.0
        self._probe_cache_dirty: bool = False
        self._max_concurrent = max(
            MIN_CONCURRENT_TRANSCODES,
            min(int(max_concurrent_transcodes), MAX_CONCURRENT_TRANSCODES),
        )
        self._max_disk_bytes = max(1024 * 1024, int(max_disk_bytes))
        self._probe_ttl_seconds = max(10.0, float(probe_cache_ttl_seconds))
        self._max_probe_entries = max(16, int(max_probe_cache_entries))
        self._dns_resolver = dns_resolver
        self._resolve_dns = resolve_dns
        self._ffprobe_path = shutil.which("ffprobe") if ffprobe_path == "auto" else ffprobe_path
        self._ffmpeg_path = shutil.which("ffmpeg") if ffmpeg_path == "auto" else ffmpeg_path
        self._max_job_runtime_seconds = max(0.2, float(max_job_runtime_seconds))
        self._live_idle_timeout_seconds = max(0.1, float(live_idle_timeout_seconds))
        self._live_playlist_stale_seconds = max(1.0, float(live_playlist_stale_seconds))
        self._vod_idle_timeout_seconds = max(0.1, float(vod_idle_timeout_seconds))
        self._clock = clock

        self._probe_semaphore = asyncio.Semaphore(4)
        self._transcode_semaphore = asyncio.Semaphore(self._max_concurrent)
        self._probe_cache: OrderedDict[str, tuple[float, MediaProbeResult]] = OrderedDict()
        self._probe_inflight: dict[str, asyncio.Task[MediaProbeResult]] = {}

        self._jobs: OrderedDict[str, TranscodeJob] = OrderedDict()
        self._job_inflight: dict[str, asyncio.Task[TranscodeJob]] = {}
        self._active_procs: dict[str, asyncio.subprocess.Process] = {}
        self._reaper_tasks: set[asyncio.Task[None]] = set()
        self._reaper_tasks_by_key: dict[str, asyncio.Task[None]] = {}

    @property
    def max_concurrent_transcodes(self) -> int:
        return self._max_concurrent

    def configure_concurrency(self, max_concurrent: int) -> None:
        clamped = max(MIN_CONCURRENT_TRANSCODES, min(int(max_concurrent), MAX_CONCURRENT_TRANSCODES))
        if clamped != self._max_concurrent and not self._active_procs:
            self._max_concurrent = clamped
            self._transcode_semaphore = asyncio.Semaphore(clamped)

    def clear_probe_cache(self) -> None:
        self._probe_cache.clear()
        self._probe_cache_dirty = False
        if self._probe_cache_path is not None:
            try:
                self._probe_cache_path.unlink(missing_ok=True)
            except OSError:
                pass

    @staticmethod
    def _is_persistable_probe_key(key: str) -> bool:
        low = (key or "").lower()
        return not any(
            secret in low
            for secret in ("api_key=", "apikey=", "x-emby-token", "x-plex-token", "password=", "token=")
        )

    def load_probe_cache_from_disk(self) -> int:
        """Load non-expired persisted ffprobe results from gzipped JSON on startup."""
        path = self._probe_cache_path
        if path is None or not path.is_file():
            return 0
        try:
            with gzip.open(path, "rb") as gz:
                payload = json.loads(gz.read().decode("utf-8"))
        except (OSError, ValueError, EOFError):
            return 0
        if not isinstance(payload, dict) or payload.get("version") != 1:
            return 0
        raw_entries = payload.get("entries")
        if not isinstance(raw_entries, dict):
            return 0
        now_unix = time.time()
        now_mono = self._clock()
        loaded = 0
        for key, item in raw_entries.items():
            if not isinstance(key, str) or not isinstance(item, dict):
                continue
            try:
                exp_unix = float(item.get("exp") or 0.0)
            except (TypeError, ValueError):
                continue
            remaining = exp_unix - now_unix
            if remaining <= 5.0:
                continue
            raw_streams = item.get("as")
            tracks: list[AudioTrackInfo] = []
            if isinstance(raw_streams, list):
                for st in raw_streams:
                    if isinstance(st, dict) and isinstance(st.get("i"), int):
                        tracks.append(
                            AudioTrackInfo(
                                index=int(st["i"]),
                                codec=str(st.get("c") or ""),
                                lang=str(st.get("l") or ""),
                                is_default=bool(st.get("d")),
                            )
                        )
            probe = MediaProbeResult(
                container=str(item.get("ct") or ""),
                video_codec=str(item.get("vc") or ""),
                video_profile=str(item.get("vp") or ""),
                pix_fmt=str(item.get("pf") or ""),
                width=int(item.get("w") or 0),
                height=int(item.get("h") or 0),
                audio_codec=str(item.get("ac") or ""),
                audio_channels=int(item.get("ch") or 0),
                duration=float(item.get("dur") or 0.0),
                audio_streams=tuple(tracks),
            )
            self._probe_cache[key] = (now_mono + min(remaining, self._probe_ttl_seconds), probe)
            loaded += 1
        self._prune_probe_cache(now_mono)
        return loaded

    def save_probe_cache_to_disk(self, *, force: bool = False) -> bool:
        """Atomically persist non-secret ffprobe entries to gzipped JSON with debounce."""
        path = self._probe_cache_path
        if path is None or (not force and not self._probe_cache_dirty):
            return False
        now_mono = self._clock()
        if not force and (now_mono - self._last_probe_flush_mono) < 15.0:
            return False
        self._prune_probe_cache(now_mono)
        now_unix = time.time()
        serialized: dict[str, dict[str, Any]] = {}
        for key, (exp_mono, probe) in self._probe_cache.items():
            if exp_mono <= now_mono or not self._is_persistable_probe_key(key):
                continue
            serialized[key] = {
                "exp": round(now_unix + (exp_mono - now_mono), 1),
                "ct": probe.container,
                "vc": probe.video_codec,
                "vp": probe.video_profile,
                "pf": probe.pix_fmt,
                "w": probe.width,
                "h": probe.height,
                "ac": probe.audio_codec,
                "ch": probe.audio_channels,
                "dur": round(probe.duration, 2),
                "as": [
                    {"i": a.index, "c": a.codec, "l": a.lang, "d": int(a.is_default)}
                    for a in probe.audio_streams
                ],
            }
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-ffprobe-", suffix=".json.gz")
            try:
                with os.fdopen(fd, "wb") as raw_h:
                    with gzip.GzipFile(fileobj=raw_h, mode="wb", compresslevel=6) as gz:
                        gz.write(
                            json.dumps(
                                {"version": 1, "entries": serialized},
                                separators=(",", ":"),
                                ensure_ascii=False,
                            ).encode("utf-8")
                        )
                os.replace(tmp_name, path)
            except Exception:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
                raise
            self._probe_cache_dirty = False
            self._last_probe_flush_mono = now_mono
            return True
        except OSError as exc:
            logger.debug("Failed to persist ffprobe disk cache: %s", exc)
            return False

    def _prune_probe_cache(self, now: float) -> None:
        expired = [k for k, (exp, _) in self._probe_cache.items() if exp <= now]
        for k in expired:
            self._probe_cache.pop(k, None)
        while len(self._probe_cache) > self._max_probe_entries:
            self._probe_cache.popitem(last=False)

    @staticmethod
    def _format_safe_probe_headers(http_headers: dict[str, str] | None) -> str:
        if not http_headers:
            return ""
        allowed = {"user-agent", "referer", "origin", "x-emby-token", "x-plex-token"}
        lines: list[str] = []
        for k, v in http_headers.items():
            key_clean = str(k or "").strip()
            if key_clean.lower() not in allowed:
                continue
            val_clean = str(v or "").replace("\r", " ").replace("\n", " ").strip()[:512]
            if val_clean:
                lines.append(f"{key_clean}: {val_clean}")
        return ("\r\n".join(lines) + "\r\n") if lines else ""

    async def probe_url(
        self,
        url: str,
        settings: ServerSettings | None = None,
        *,
        allow_live_schemes: bool = False,
        http_headers: dict[str, str] | None = None,
    ) -> MediaProbeResult:
        """Inspect container/codecs of an external media URL via ffprobe with 6h LRU cache."""
        active_settings = settings or ServerSettings()
        try:
            validated = await validate_external_url_async(
                url,
                allowed_domains=active_settings.allowedDomains or None,
                blocked_domains=active_settings.blockedDomains or None,
                dns_resolver=self._dns_resolver,
                resolve_dns=self._resolve_dns,
                allow_live_schemes=allow_live_schemes,
            )
        except UnsafeUrlError as exc:
            raise TranscodeError(str(exc), status_code=400) from exc

        formatted_headers = self._format_safe_probe_headers(http_headers)
        cache_key = f"{validated}\n{formatted_headers}" if formatted_headers else validated

        now = self._clock()
        self._prune_probe_cache(now)
        hit = self._probe_cache.get(cache_key)
        if hit is not None and hit[0] > now:
            self._probe_cache.move_to_end(cache_key)
            return hit[1]

        existing = self._probe_inflight.get(cache_key)
        if existing is not None:
            return await asyncio.shield(existing)

        async def _run() -> MediaProbeResult:
            async with self._probe_semaphore:
                raw = await self._run_ffprobe_json(
                    validated,
                    allow_live_schemes=allow_live_schemes,
                    formatted_headers=formatted_headers,
                )
            parsed = parse_ffprobe_json(raw)
            self._prune_probe_cache(self._clock())
            self._probe_cache[cache_key] = (self._clock() + self._probe_ttl_seconds, parsed)
            self._probe_cache.move_to_end(cache_key)
            self._probe_cache_dirty = True
            self.save_probe_cache_to_disk(force=False)
            return parsed

        task = asyncio.create_task(_run())
        self._probe_inflight[cache_key] = task
        try:
            return await asyncio.shield(task)
        finally:
            if self._probe_inflight.get(cache_key) is task:
                self._probe_inflight.pop(cache_key, None)

    async def _run_ffprobe_json(
        self,
        validated_url: str,
        *,
        allow_live_schemes: bool = False,
        formatted_headers: str = "",
    ) -> dict[str, Any]:
        if not self._ffprobe_path:
            raise TranscodeError("ffprobe binary is not available.", status_code=503)
        parsed = urlparse(validated_url)
        scheme = parsed.scheme.lower()
        path_low = (parsed.path or "").lower()
        is_live_proto = scheme in LIVE_STREAM_SCHEMES
        is_ts_path = path_low.endswith((".ts", ".m2ts", ".mts"))
        use_live_wl = allow_live_schemes or is_live_proto or is_ts_path
        whitelist = SAFE_FFMPEG_LIVE_PROTOCOL_WHITELIST if use_live_wl else SAFE_FFMPEG_PROTOCOL_WHITELIST

        cmd = [
            self._ffprobe_path,
            "-v",
            "quiet",
            "-protocol_whitelist",
            whitelist,
        ]
        if scheme in ("rtsp", "rtsps"):
            cmd.extend(["-rtsp_transport", "tcp"])
        if scheme in ("http", "https"):
            if formatted_headers:
                cmd.extend(["-headers", formatted_headers])
            if "user-agent:" not in formatted_headers.lower():
                cmd.extend(["-user_agent", DEFAULT_RELAY_USER_AGENT])
        if scheme == "https":
            cmd.extend(["-tls_verify", "0"])
        if use_live_wl:
            cmd.extend(["-analyzeduration", "3000000", "-probesize", "3000000"])
        cmd.extend(
            [
                "-rw_timeout",
                SAFE_FFMPEG_RW_TIMEOUT_US,
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                validated_url,
            ]
        )
        try:
            probe_kwargs: dict[str, Any] = {
                "stdout": asyncio.subprocess.PIPE,
                "stderr": asyncio.subprocess.PIPE,
            }
            probe_nice = _posix_nice_preexec(12)
            if probe_nice is not None:
                probe_kwargs["preexec_fn"] = probe_nice
            proc = await asyncio.create_subprocess_exec(*cmd, **probe_kwargs)
        except OSError as exc:
            raise TranscodeError("Failed to spawn ffprobe.", status_code=503) from exc

        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=FFPROBE_TIMEOUT_SECONDS)
        except (asyncio.TimeoutError, asyncio.CancelledError) as exc:
            proc.kill()
            await proc.wait()
            if isinstance(exc, asyncio.TimeoutError):
                raise TranscodeError("ffprobe media inspection timed out.", status_code=504) from exc
            raise

        if proc.returncode != 0:
            err_tail = stderr.decode("utf-8", errors="replace").strip()[-200:]
            raise TranscodeError(f"ffprobe failed (rc={proc.returncode}): {err_tail}", status_code=502)

        try:
            data = json.loads(stdout.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise TranscodeError("ffprobe returned malformed JSON.", status_code=502) from exc
        if not isinstance(data, dict):
            raise TranscodeError("ffprobe returned unexpected JSON structure.", status_code=502)
        return data

    @staticmethod
    def _select_probe_audio_stream(probe: MediaProbeResult, preferred_lang: str) -> tuple[int | None, bool]:
        target = normalize_audio_lang(preferred_lang)
        if target == "auto" or len(probe.audio_streams) <= 1:
            return None, False
        default_track = next((a for a in probe.audio_streams if a.is_default), probe.audio_streams[0])
        for track in probe.audio_streams:
            if track.lang == target:
                return track.index, (track.index != default_track.index)
        return None, False

    async def evaluate_mobile_stream(
        self,
        url: str,
        *,
        platform: Platform,
        enable_mobile_transcode: bool = False,
        preferred_audio_lang: str = "auto",
        max_height: int = DEFAULT_TARGET_HEIGHT,
        settings: ServerSettings | None = None,
    ) -> TranscodeDecision:
        """Evaluate whether a non-Jellyfin stream needs ffmpeg transcoding or stays 0%-CPU passthrough."""
        if platform == "pc" or not enable_mobile_transcode:
            return TranscodeDecision(needs_transcode=False, reason="disabled_or_pc")

        probe = await self.probe_url(url, settings=settings)
        audio_idx, audio_switch = self._select_probe_audio_stream(probe, preferred_audio_lang)

        if is_mobile_compatible_probe(probe, max_height=max_height) and not audio_switch:
            return TranscodeDecision(
                needs_transcode=False,
                reason="compatible_passthrough",
                audio_stream_index=None,
                probe=probe,
            )

        reasons: list[str] = []
        if not is_mobile_compatible_probe(probe, max_height=max_height):
            reasons.append(f"incompatible:{probe.container}/{probe.video_codec}/{probe.audio_codec}")
        if audio_switch:
            reasons.append(f"audio_lang:{normalize_audio_lang(preferred_audio_lang)}")
        return TranscodeDecision(
            needs_transcode=True,
            reason=",".join(reasons) or "mobile_transcode",
            audio_stream_index=audio_idx,
            probe=probe,
        )

    def build_ffmpeg_hls_command(
        self,
        input_url: str,
        output_dir: Path,
        *,
        target_height: int = DEFAULT_TARGET_HEIGHT,
        audio_stream_index: int | None = None,
    ) -> list[str]:
        if not self._ffmpeg_path:
            raise TranscodeError("ffmpeg binary is not available.", status_code=503)
        clamped_h = max(240, min(int(target_height), 1080))
        seg_pattern = str(output_dir / "seg_%05d.ts")
        playlist_path = str(output_dir / "index.m3u8")

        scheme = urlparse((input_url or "").strip()).scheme.lower()
        cmd = [
            self._ffmpeg_path,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-protocol_whitelist",
            SAFE_FFMPEG_PROTOCOL_WHITELIST,
            "-rw_timeout",
            SAFE_FFMPEG_RW_TIMEOUT_US,
            "-fflags",
            "+genpts",
        ]
        if scheme in ("http", "https"):
            cmd.extend(["-user_agent", DEFAULT_RELAY_USER_AGENT])
        if scheme == "https":
            cmd.extend(["-tls_verify", "0"])
        cmd.extend(["-i", input_url])
        if audio_stream_index is not None:
            cmd.extend(["-map", "0:v:0", "-map", f"0:{int(audio_stream_index)}"])
        cmd.extend(
            [
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-threads",
                "2",
                "-profile:v",
                "main",
                "-pix_fmt",
                "yuv420p",
                "-vf",
                f"scale=-2:{clamped_h}",
                "-af",
                "aresample=async=1:first_pts=0",
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-b:a",
                "128k",
                "-avoid_negative_ts",
                "make_zero",
                "-f",
                "hls",
                "-hls_time",
                str(HLS_SEGMENT_SECONDS),
                "-hls_list_size",
                "0",
                "-hls_segment_filename",
                seg_pattern,
                playlist_path,
            ]
        )
        return cmd

    @staticmethod
    def compute_job_key(url: str, *, target_height: int = DEFAULT_TARGET_HEIGHT, audio_lang: str = "auto", audio_stream_index: int | None = None) -> str:
        raw = f"{url}|{int(target_height)}|{normalize_audio_lang(audio_lang)}|{audio_stream_index}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    @staticmethod
    def compute_vocal_reduce_job_key(url: str) -> str:
        raw = f"vocal-reduce-v2|{url}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    @staticmethod
    def compute_audio_dsp_job_key(
        url: str,
        *,
        vocal_reduce: bool = False,
        pitch_semitones: int = 0,
        playback_speed: float = 1.0,
        normalize_audio: bool = False,
        is_video: bool = False,
    ) -> str:
        speed = _normalize_dsp_speed(playback_speed)
        raw = (
            f"audio-dsp-v2|{url}|vr={int(bool(vocal_reduce))}|pitch={int(pitch_semitones)}"
            f"|speed={speed:g}|norm={int(bool(normalize_audio))}|vid={int(bool(is_video))}"
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    def build_audio_dsp_hls_command(
        self,
        input_url: str,
        output_dir: Path,
        *,
        vocal_reduce: bool = False,
        pitch_semitones: int = 0,
        playback_speed: float = 1.0,
        normalize_audio: bool = False,
        is_video: bool = False,
    ) -> list[str]:
        if not self._ffmpeg_path:
            raise TranscodeError("ffmpeg binary is not available.", status_code=503)
        af_chain, vf_chain = build_dsp_filter_chain(
            vocal_reduce=vocal_reduce,
            pitch_semitones=pitch_semitones,
            playback_speed=playback_speed,
            normalize_audio=normalize_audio,
            is_video=is_video,
        )
        seg_pattern = str(output_dir / "seg_%05d.ts")
        playlist_path = str(output_dir / "index.m3u8")

        scheme = urlparse((input_url or "").strip()).scheme.lower()
        cmd = [
            self._ffmpeg_path,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-protocol_whitelist",
            SAFE_FFMPEG_PROTOCOL_WHITELIST,
            "-rw_timeout",
            SAFE_FFMPEG_RW_TIMEOUT_US,
        ]
        if scheme in ("http", "https"):
            cmd.extend(["-user_agent", DEFAULT_RELAY_USER_AGENT])
        if scheme == "https":
            cmd.extend(["-tls_verify", "0"])
        cmd.extend(["-i", input_url])
        if is_video and not vocal_reduce:
            if vf_chain:
                cmd.extend(
                    [
                        "-c:v",
                        "libx264",
                        "-preset",
                        "veryfast",
                        "-threads",
                        "2",
                        "-profile:v",
                        "main",
                        "-pix_fmt",
                        "yuv420p",
                        "-vf",
                        vf_chain,
                    ]
                )
            else:
                cmd.extend(["-c:v", "copy"])
        else:
            cmd.append("-vn")

        eff_af_chain = f"{af_chain},aresample=async=1:first_pts=0" if (is_video and not vocal_reduce) else af_chain
        cmd.extend(
            [
                "-af",
                eff_af_chain,
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-b:a",
                "192k",
                "-ac",
                "2",
                "-avoid_negative_ts",
                "make_zero",
                "-f",
                "hls",
                "-hls_time",
                str(HLS_SEGMENT_SECONDS),
                "-hls_list_size",
                "0",
                "-hls_segment_filename",
                seg_pattern,
                playlist_path,
            ]
        )
        return cmd

    def build_vocal_reduced_hls_command(
        self,
        input_url: str,
        output_dir: Path,
    ) -> list[str]:
        if not self._ffmpeg_path:
            raise TranscodeError("ffmpeg binary is not available.", status_code=503)
        seg_pattern = str(output_dir / "seg_%05d.ts")
        playlist_path = str(output_dir / "index.m3u8")
        scheme = urlparse((input_url or "").strip()).scheme.lower()
        cmd = [
            self._ffmpeg_path,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-protocol_whitelist",
            SAFE_FFMPEG_PROTOCOL_WHITELIST,
            "-rw_timeout",
            SAFE_FFMPEG_RW_TIMEOUT_US,
        ]
        if scheme in ("http", "https"):
            cmd.extend(["-user_agent", DEFAULT_RELAY_USER_AGENT])
        if scheme == "https":
            cmd.extend(["-tls_verify", "0"])
        cmd.extend(
            [
                "-i",
                input_url,
                "-vn",
                "-af",
                VOCAL_REDUCTION_AUDIO_FILTER,
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-b:a",
                "192k",
                "-ac",
                "2",
                "-f",
                "hls",
                "-hls_time",
                str(HLS_SEGMENT_SECONDS),
                "-hls_list_size",
                "0",
                "-hls_segment_filename",
                seg_pattern,
                playlist_path,
            ]
        )
        return cmd

    @staticmethod
    def compute_live_restream_job_key(
        url: str,
        *,
        target_height: int = DEFAULT_TARGET_HEIGHT,
        is_vod: bool = False,
    ) -> str:
        raw = f"live-restream-v1|{url}|{int(target_height)}|vod={int(bool(is_vod))}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    def build_live_restream_hls_command(
        self,
        input_url: str,
        output_dir: Path,
        *,
        probe: MediaProbeResult | None = None,
        target_height: int = DEFAULT_TARGET_HEIGHT,
        is_vod: bool = False,
    ) -> list[str]:
        """Build an ffmpeg HLS restream/remux command for RTSP/RTMP/TS/HTTP-live sources."""
        if not self._ffmpeg_path:
            raise TranscodeError("ffmpeg binary is not available.", status_code=503)
        clamped_h = max(240, min(int(target_height), 1080))
        seg_pattern = str(output_dir / "seg_%05d.ts")
        playlist_path = str(output_dir / "index.m3u8")
        scheme = urlparse((input_url or "").strip()).scheme.lower()

        cmd: list[str] = [
            self._ffmpeg_path,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-protocol_whitelist",
            SAFE_FFMPEG_LIVE_PROTOCOL_WHITELIST,
            "-rw_timeout",
            SAFE_FFMPEG_RW_TIMEOUT_US,
        ]
        if scheme in ("rtsp", "rtsps"):
            cmd.extend(["-rtsp_transport", "tcp"])
        if scheme in ("http", "https"):
            cmd.extend(["-user_agent", DEFAULT_RELAY_USER_AGENT])
            if not is_vod:
                cmd.extend(
                    [
                        "-reconnect",
                        "1",
                        "-reconnect_streamed",
                        "1",
                        "-reconnect_on_network_error",
                        "1",
                        "-reconnect_delay_max",
                        "5",
                    ]
                )
        if scheme == "https":
            cmd.extend(["-tls_verify", "0"])
        if not is_vod:
            cmd.extend(["-fflags", "+genpts"])
        cmd.extend(["-i", input_url])

        can_copy_video = (
            probe is not None
            and (probe.video_codec or "").strip().lower() in COMPATIBLE_MOBILE_VIDEO_CODECS
            and (probe.pix_fmt or "").strip().lower() in ("", "yuv420p", "yuvj420p")
            and "10" not in (probe.video_profile or "").lower()
            and (probe.height <= 0 or probe.height <= clamped_h)
        )
        if can_copy_video:
            cmd.extend(["-c:v", "copy"])
        elif probe is not None and not (probe.video_codec or "").strip() and (probe.audio_codec or "").strip():
            cmd.append("-vn")
        else:
            x264_args = [
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-threads",
                "2",
            ]
            if not is_vod:
                x264_args.extend(["-tune", "zerolatency"])
            x264_args.extend(
                [
                    "-profile:v",
                    "main",
                    "-pix_fmt",
                    "yuv420p",
                    "-vf",
                    f"scale=-2:{clamped_h}",
                    "-g",
                    "48",
                ]
            )
            cmd.extend(x264_args)

        acodec = (probe.audio_codec or "").strip().lower() if probe is not None else ""
        if probe is not None and not acodec:
            cmd.append("-an")
        elif probe is not None and acodec in ("aac", "mp3"):
            cmd.extend(["-c:a", "copy"])
        else:
            cmd.extend(
                [
                    "-af",
                    "aresample=async=1:first_pts=0",
                    "-c:a",
                    "aac",
                    "-ar",
                    "48000",
                    "-ac",
                    "2",
                    "-b:a",
                    "128k",
                ]
            )

        cmd.extend(["-avoid_negative_ts", "make_zero"])
        if not is_vod:
            cmd.extend(["-max_interleave_delta", "0"])

        if is_vod:
            cmd.extend(
                [
                    "-f",
                    "hls",
                    "-hls_time",
                    str(HLS_SEGMENT_SECONDS),
                    "-hls_list_size",
                    "0",
                    "-hls_playlist_type",
                    "vod",
                    "-hls_segment_filename",
                    seg_pattern,
                    playlist_path,
                ]
            )
        else:
            cmd.extend(
                [
                    "-f",
                    "hls",
                    "-hls_time",
                    str(LIVE_HLS_SEGMENT_SECONDS),
                    "-hls_list_size",
                    str(LIVE_HLS_LIST_SIZE),
                    "-hls_flags",
                    "delete_segments+append_list+independent_segments+omit_endlist",
                    "-hls_segment_filename",
                    seg_pattern,
                    playlist_path,
                ]
            )
        return cmd

    async def _ensure_managed_hls_job(
        self,
        *,
        validated_url: str,
        job_key: str,
        target_height: int,
        audio_lang: str,
        build_cmd: Callable[[Path], list[str]],
        wait_for_playlist_seconds: float,
        acquire_timeout_seconds: float,
        is_live: bool = False,
    ) -> TranscodeJob:
        existing_inflight = self._job_inflight.get(job_key)
        if existing_inflight is not None:
            return await asyncio.shield(existing_inflight)

        existing = self._jobs.get(job_key)
        if existing is not None:
            existing.last_accessed = self._clock()
            self._jobs.move_to_end(job_key)
            if existing.playlist_path.exists():
                if not existing.is_live:
                    return existing
                if job_key in self._active_procs:
                    if not self._is_live_job_stalled(existing):
                        return existing
                    logger.warning(
                        "Live restream job %s playlist stopped updating (> %.1fs); terminating frozen FFmpeg and restarting.",
                        job_key,
                        self._live_playlist_stale_seconds,
                    )
                    await self._terminate_and_purge_job(job_key, existing, reason="Live restream stalled (playlist stopped updating).")
            elif job_key in self._active_procs:
                await self._wait_for_job_ready(existing, wait_for_playlist_seconds)
                return existing
            # Previous failed, stalled, or evicted job -> recreate cleanly
            self._jobs.pop(job_key, None)

        async def _spawn_and_wait() -> TranscodeJob:
            self.work_dir.mkdir(parents=True, exist_ok=True)
            self.enforce_disk_cap()

            try:
                await asyncio.wait_for(
                    self._transcode_semaphore.acquire(),
                    timeout=max(0.05, acquire_timeout_seconds),
                )
            except asyncio.TimeoutError as exc:
                raise TranscodeBusyError() from exc

            job_dir = self.work_dir / job_key
            job_dir.mkdir(parents=True, exist_ok=True)
            playlist_path = job_dir / "index.m3u8"
            now = self._clock()
            job = TranscodeJob(
                job_key=job_key,
                source_url=validated_url,
                output_dir=job_dir,
                playlist_path=playlist_path,
                target_height=target_height,
                audio_lang=normalize_audio_lang(audio_lang),
                created_at=now,
                last_accessed=now,
                is_live=is_live,
            )

            try:
                cmd = build_cmd(job_dir)
                ff_kwargs: dict[str, Any] = {
                    "stdout": asyncio.subprocess.PIPE,
                    "stderr": asyncio.subprocess.PIPE,
                }
                ff_nice = _posix_nice_preexec(10)
                if ff_nice is not None:
                    ff_kwargs["preexec_fn"] = ff_nice
                proc = await asyncio.create_subprocess_exec(*cmd, **ff_kwargs)
            except Exception as exc:
                self._transcode_semaphore.release()
                shutil.rmtree(job_dir, ignore_errors=True)
                if isinstance(exc, TranscodeError):
                    raise
                raise TranscodeError("Failed to start ffmpeg transcoder.", status_code=503) from exc

            self._jobs[job_key] = job
            self._jobs.move_to_end(job_key)
            self._active_procs[job_key] = proc

            reaper = asyncio.create_task(self._reap_ffmpeg_process(job, proc), name=f"transcode-{job_key[:8]}")
            self._reaper_tasks.add(reaper)
            self._reaper_tasks_by_key[job_key] = reaper
            reaper.add_done_callback(self._reaper_tasks.discard)

            await self._wait_for_job_ready(job, wait_for_playlist_seconds)
            return job

        task = asyncio.create_task(_spawn_and_wait())
        self._job_inflight[job_key] = task
        try:
            return await asyncio.shield(task)
        finally:
            if self._job_inflight.get(job_key) is task:
                self._job_inflight.pop(job_key, None)

    async def ensure_hls_job(
        self,
        url: str,
        *,
        target_height: int = DEFAULT_TARGET_HEIGHT,
        audio_lang: str = "auto",
        audio_stream_index: int | None = None,
        settings: ServerSettings | None = None,
        wait_for_playlist_seconds: float = HLS_READY_TIMEOUT_SECONDS,
        acquire_timeout_seconds: float = HLS_ACQUIRE_TIMEOUT_SECONDS,
    ) -> TranscodeJob:
        """Start or reuse a bounded ffmpeg HLS transcode job under work_dir."""
        active_settings = settings or ServerSettings()
        try:
            validated = await validate_external_url_async(
                url,
                allowed_domains=active_settings.allowedDomains or None,
                blocked_domains=active_settings.blockedDomains or None,
                dns_resolver=self._dns_resolver,
                resolve_dns=self._resolve_dns,
            )
        except UnsafeUrlError as exc:
            raise TranscodeError(str(exc), status_code=400) from exc

        job_key = self.compute_job_key(
            validated,
            target_height=target_height,
            audio_lang=audio_lang,
            audio_stream_index=audio_stream_index,
        )
        return await self._ensure_managed_hls_job(
            validated_url=validated,
            job_key=job_key,
            target_height=target_height,
            audio_lang=audio_lang,
            build_cmd=lambda job_dir: self.build_ffmpeg_hls_command(
                validated,
                job_dir,
                target_height=target_height,
                audio_stream_index=audio_stream_index,
            ),
            wait_for_playlist_seconds=wait_for_playlist_seconds,
            acquire_timeout_seconds=acquire_timeout_seconds,
        )

    async def ensure_audio_dsp_job(
        self,
        stream_url: str,
        *,
        vocal_reduce: bool = False,
        pitch_semitones: int = 0,
        playback_speed: float = 1.0,
        normalize_audio: bool = False,
        is_video: bool = False,
        settings: ServerSettings | None = None,
        wait_for_playlist_seconds: float = HLS_READY_TIMEOUT_SECONDS,
        acquire_timeout_seconds: float = HLS_ACQUIRE_TIMEOUT_SECONDS,
    ) -> TranscodeJob:
        """Start or reuse a bounded opt-in Audio DSP HLS job under work_dir."""
        # Validate filter graph up front so bad parameters fail fast with 400
        build_dsp_filter_chain(
            vocal_reduce=vocal_reduce,
            pitch_semitones=pitch_semitones,
            playback_speed=playback_speed,
            normalize_audio=normalize_audio,
            is_video=is_video,
        )
        active_settings = settings or ServerSettings()
        try:
            validated = await validate_external_url_async(
                stream_url,
                allowed_domains=active_settings.allowedDomains or None,
                blocked_domains=active_settings.blockedDomains or None,
                dns_resolver=self._dns_resolver,
                resolve_dns=self._resolve_dns,
            )
        except UnsafeUrlError as exc:
            raise TranscodeError(str(exc), status_code=400) from exc

        job_key = self.compute_audio_dsp_job_key(
            validated,
            vocal_reduce=vocal_reduce,
            pitch_semitones=pitch_semitones,
            playback_speed=playback_speed,
            normalize_audio=normalize_audio,
            is_video=is_video,
        )
        return await self._ensure_managed_hls_job(
            validated_url=validated,
            job_key=job_key,
            target_height=0,
            audio_lang="auto",
            build_cmd=lambda job_dir: self.build_audio_dsp_hls_command(
                validated,
                job_dir,
                vocal_reduce=vocal_reduce,
                pitch_semitones=pitch_semitones,
                playback_speed=playback_speed,
                normalize_audio=normalize_audio,
                is_video=is_video,
            ),
            wait_for_playlist_seconds=wait_for_playlist_seconds,
            acquire_timeout_seconds=acquire_timeout_seconds,
        )

    async def ensure_vocal_reduced_audio_job(
        self,
        stream_url: str,
        *,
        settings: ServerSettings | None = None,
        wait_for_playlist_seconds: float = HLS_READY_TIMEOUT_SECONDS,
        acquire_timeout_seconds: float = HLS_ACQUIRE_TIMEOUT_SECONDS,
    ) -> TranscodeJob:
        """Start or reuse a bounded opt-in vocal-reduction HLS audio job under work_dir."""
        active_settings = settings or ServerSettings()
        try:
            validated = await validate_external_url_async(
                stream_url,
                allowed_domains=active_settings.allowedDomains or None,
                blocked_domains=active_settings.blockedDomains or None,
                dns_resolver=self._dns_resolver,
                resolve_dns=self._resolve_dns,
            )
        except UnsafeUrlError as exc:
            raise TranscodeError(str(exc), status_code=400) from exc

        job_key = self.compute_vocal_reduce_job_key(validated)
        return await self._ensure_managed_hls_job(
            validated_url=validated,
            job_key=job_key,
            target_height=0,
            audio_lang="auto",
            build_cmd=lambda job_dir: self.build_vocal_reduced_hls_command(validated, job_dir),
            wait_for_playlist_seconds=wait_for_playlist_seconds,
            acquire_timeout_seconds=acquire_timeout_seconds,
        )

    async def ensure_live_restream_job(
        self,
        url: str,
        *,
        target_height: int = DEFAULT_TARGET_HEIGHT,
        is_ts_source: bool = False,
        is_dash_source: bool = False,
        settings: ServerSettings | None = None,
        wait_for_playlist_seconds: float = HLS_READY_TIMEOUT_SECONDS,
        acquire_timeout_seconds: float = HLS_ACQUIRE_TIMEOUT_SECONDS,
    ) -> TranscodeJob:
        """Start or reuse a live rolling HLS restream (or VOD HLS for finite `.ts`/`.mpd` files)."""
        active_settings = settings or ServerSettings()
        try:
            validated = await validate_external_url_async(
                url,
                allowed_domains=active_settings.allowedDomains or None,
                blocked_domains=active_settings.blockedDomains or None,
                dns_resolver=self._dns_resolver,
                resolve_dns=self._resolve_dns,
                allow_live_schemes=True,
            )
        except UnsafeUrlError as exc:
            raise TranscodeError(str(exc), status_code=400) from exc

        probe: MediaProbeResult | None = None
        if self._ffprobe_path:
            try:
                probe = await self.probe_url(
                    validated,
                    settings=active_settings,
                    allow_live_schemes=True,
                )
            except TranscodeError as exc:
                if exc.status_code == 400:
                    raise
                logger.debug("Live restream probe failed (falling back to libx264/aac): %s", exc)

        parsed = urlparse(validated)
        scheme = parsed.scheme.lower()
        path_low = (parsed.path or "").lower()
        is_ts_vod_candidate = scheme in ("http", "https") and (
            is_ts_source or path_low.endswith((".ts", ".m2ts", ".mts"))
        )
        is_dash_vod_candidate = scheme in ("http", "https") and (
            is_dash_source or path_low.endswith(".mpd") or "/manifest(format=mpd" in validated.lower()
        )
        is_vod = bool((is_ts_vod_candidate or is_dash_vod_candidate) and probe is not None and probe.duration > 0.0)

        job_key = self.compute_live_restream_job_key(
            validated,
            target_height=target_height,
            is_vod=is_vod,
        )
        return await self._ensure_managed_hls_job(
            validated_url=validated,
            job_key=job_key,
            target_height=target_height,
            audio_lang="auto",
            build_cmd=lambda job_dir: self.build_live_restream_hls_command(
                validated,
                job_dir,
                probe=probe,
                target_height=target_height,
                is_vod=is_vod,
            ),
            wait_for_playlist_seconds=wait_for_playlist_seconds,
            acquire_timeout_seconds=acquire_timeout_seconds,
            is_live=(not is_vod),
        )

    @staticmethod
    async def _terminate_ffmpeg_process(proc: asyncio.subprocess.Process) -> None:
        """Gracefully terminate an ffmpeg subprocess, escalating to kill if needed."""
        if proc.returncode is not None:
            return
        try:
            if hasattr(proc, "terminate"):
                proc.terminate()
            else:
                proc.kill()
        except ProcessLookupError:
            return
        try:
            await asyncio.wait_for(proc.wait(), timeout=1.0)
        except asyncio.TimeoutError:
            if proc.returncode is None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    return
                await proc.wait()

    def _is_live_job_stalled(self, job: TranscodeJob) -> bool:
        """Return True when a live FFmpeg HLS playlist has stopped updating beyond `live_playlist_stale_seconds`."""
        if not job.is_live:
            return False
        now = self._clock()
        try:
            if not job.playlist_path.exists():
                return (now - job.created_at) > self._live_playlist_stale_seconds
            mtime = job.playlist_path.stat().st_mtime
        except OSError:
            return False
        if job.last_playlist_mtime == 0.0:
            job.last_playlist_mtime = mtime
            job.last_playlist_change_at = now
            if self._clock is time.monotonic and (time.time() - mtime) > self._live_playlist_stale_seconds:
                return True
            return False
        if mtime != job.last_playlist_mtime:
            job.last_playlist_mtime = mtime
            job.last_playlist_change_at = now
            if self._clock is time.monotonic and (time.time() - mtime) > self._live_playlist_stale_seconds:
                return True
            return False
        if (now - job.last_playlist_change_at) > self._live_playlist_stale_seconds:
            return True
        if self._clock is time.monotonic and (time.time() - mtime) > self._live_playlist_stale_seconds:
            return True
        return False

    async def _terminate_and_purge_job(self, job_key: str, job: TranscodeJob, *, reason: str) -> None:
        proc = self._active_procs.get(job_key)
        reaper_task = self._reaper_tasks_by_key.get(job_key)
        job.error = reason
        if proc is not None and proc.returncode is None:
            await self._terminate_ffmpeg_process(proc)
        if reaper_task is not None and not reaper_task.done():
            await asyncio.gather(reaper_task, return_exceptions=True)
        self._jobs.pop(job_key, None)
        shutil.rmtree(job.output_dir, ignore_errors=True)

    async def reset_live_jobs(self) -> int:
        """Terminate and purge all live restream FFmpeg jobs (e.g. after WAN IP change)."""
        reset_count = 0
        for job_key, job in list(self._jobs.items()):
            if not job.is_live:
                continue
            await self._terminate_and_purge_job(
                job_key,
                job,
                reason="Live restream reset for network recovery.",
            )
            reset_count += 1
        self.clear_probe_cache()
        return reset_count

    async def _reap_idle_live_restreams(self) -> list[str]:
        """Terminate any live restream jobs idle beyond `live_idle_timeout_seconds`."""
        now = self._clock()
        reaped: list[str] = []
        for job_key, job in list(self._jobs.items()):
            if not job.is_live:
                continue
            if (now - job.last_accessed) <= self._live_idle_timeout_seconds:
                continue
            await self._terminate_and_purge_job(
                job_key,
                job,
                reason="Live restream stopped due to inactivity.",
            )
            reaped.append(job_key)
        return reaped

    async def _reap_ffmpeg_process(self, job: TranscodeJob, proc: asyncio.subprocess.Process) -> None:
        try:
            if job.is_live:
                comm_task = asyncio.create_task(proc.communicate())
                poll_interval = max(
                    0.05,
                    min(5.0, self._live_idle_timeout_seconds / 2.0, self._live_playlist_stale_seconds / 2.0),
                )
                try:
                    while not comm_task.done():
                        done, _ = await asyncio.wait({comm_task}, timeout=poll_interval)
                        if done:
                            break
                        if (self._clock() - job.last_accessed) > self._live_idle_timeout_seconds:
                            await self._terminate_ffmpeg_process(proc)
                            job.error = "Live restream stopped due to inactivity."
                            break
                        if self._is_live_job_stalled(job):
                            logger.warning(
                                "Live restream job %s stalled (> %.1fs without playlist update); terminating FFmpeg.",
                                job.job_key,
                                self._live_playlist_stale_seconds,
                            )
                            await self._terminate_ffmpeg_process(proc)
                            job.error = "Live restream stalled (playlist stopped updating)."
                            break
                    _stdout, stderr = await comm_task
                except asyncio.CancelledError:
                    comm_task.cancel()
                    await self._terminate_ffmpeg_process(proc)
                    await asyncio.gather(comm_task, return_exceptions=True)
                    raise
            else:
                comm_task = asyncio.create_task(proc.communicate())
                started_at = self._clock()
                poll_interval = max(0.05, min(5.0, self._vod_idle_timeout_seconds / 2.0, self._max_job_runtime_seconds / 2.0))
                try:
                    while not comm_task.done():
                        done, _ = await asyncio.wait({comm_task}, timeout=poll_interval)
                        if done:
                            break
                        now_c = self._clock()
                        if (now_c - started_at) > self._max_job_runtime_seconds:
                            await self._terminate_ffmpeg_process(proc)
                            job.error = "Transcode exceeded maximum runtime limit."
                            logger.warning(
                                "Transcode job %s killed after %.1fs runtime cap.",
                                job.job_key,
                                self._max_job_runtime_seconds,
                            )
                            await asyncio.gather(comm_task, return_exceptions=True)
                            return
                        if (now_c - job.last_accessed) > self._vod_idle_timeout_seconds:
                            await self._terminate_ffmpeg_process(proc)
                            job.error = "VOD transcode stopped due to inactivity."
                            logger.info(
                                "Stopped idle VOD transcode job %s after %.1fs without client reads.",
                                job.job_key,
                                now_c - job.last_accessed,
                            )
                            await asyncio.gather(comm_task, return_exceptions=True)
                            return
                    _stdout, stderr = await comm_task
                except asyncio.CancelledError:
                    comm_task.cancel()
                    await self._terminate_ffmpeg_process(proc)
                    await asyncio.gather(comm_task, return_exceptions=True)
                    raise

            if proc.returncode != 0:
                err_tail = stderr.decode("utf-8", errors="replace").strip()[-240:]
                if not job.error:
                    job.error = f"ffmpeg exited with code {proc.returncode}: {err_tail}"
                logger.warning("Transcode job %s failed: %s", job.job_key, job.error)
            else:
                job.completed = True
        except asyncio.CancelledError:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
            job.error = "Transcode cancelled."
            raise
        finally:
            job.ready_event.set()
            self._active_procs.pop(job.job_key, None)
            self._reaper_tasks_by_key.pop(job.job_key, None)
            self._transcode_semaphore.release()
            if (
                job.is_live
                and job.error
                in (
                    "Live restream stopped due to inactivity.",
                    "Live restream stalled (playlist stopped updating).",
                    "Live restream reset for network recovery.",
                )
            ) or (not job.is_live and job.error == "VOD transcode stopped due to inactivity."):
                self._jobs.pop(job.job_key, None)
                shutil.rmtree(job.output_dir, ignore_errors=True)
            self.enforce_disk_cap()

    async def _wait_for_job_ready(self, job: TranscodeJob, timeout_s: float) -> None:
        deadline = time.monotonic() + max(0.2, float(timeout_s))
        while time.monotonic() < deadline:
            if job.playlist_path.exists() and job.playlist_path.stat().st_size > 0:
                job.ready_event.set()
                return
            if job.ready_event.is_set():
                break
            await asyncio.sleep(0.05)

        if job.playlist_path.exists() and job.playlist_path.stat().st_size > 0:
            return

        # Timed out or exited without producing HLS playlist -> clean up process
        proc = self._active_procs.get(job.job_key)
        if proc is not None and proc.returncode is None:
            proc.kill()
            await proc.wait()
        raise TranscodeError(job.error or "Timed out waiting for HLS playlist generation.", status_code=502)

    @staticmethod
    def _dir_size_bytes(path: Path) -> int:
        total = 0
        try:
            for item in path.rglob("*"):
                if item.is_file():
                    try:
                        total += item.stat().st_size
                    except OSError:
                        continue
        except OSError:
            return 0
        return total

    def total_disk_bytes(self) -> int:
        if not self.work_dir.exists():
            return 0
        return self._dir_size_bytes(self.work_dir)

    def enforce_disk_cap(self) -> list[str]:
        """Evict least-recently-used inactive job directories so work_dir stays <= max_disk_bytes."""
        if not self.work_dir.exists():
            return []

        entries: list[tuple[float, str, Path, int]] = []
        total_bytes = 0
        for child in self.work_dir.iterdir():
            if not child.is_dir():
                continue
            key = child.name
            size = self._dir_size_bytes(child)
            total_bytes += size
            job = self._jobs.get(key)
            if job is not None:
                last_used = job.last_accessed
            else:
                try:
                    last_used = child.stat().st_mtime
                except OSError:
                    last_used = 0.0
            entries.append((last_used, key, child, size))

        if total_bytes <= self._max_disk_bytes:
            return []

        # Oldest accessed first; never delete an actively running transcode directory
        entries.sort(key=lambda e: e[0])
        deleted: list[str] = []
        for _ts, key, child_path, size in entries:
            if total_bytes <= self._max_disk_bytes:
                break
            if key in self._active_procs:
                continue
            shutil.rmtree(child_path, ignore_errors=True)
            self._jobs.pop(key, None)
            total_bytes = max(0, total_bytes - size)
            deleted.append(key)
        return deleted

    def get_hls_file(self, job_key: str, filename: str) -> Path | None:
        """Safely resolve an HLS playlist or TS segment file inside work_dir (anti-traversal)."""
        if not _SAFE_JOB_KEY_RE.match(job_key or ""):
            return None
        if not _SAFE_HLS_FILENAME_RE.match(filename or ""):
            return None

        candidate = (self.work_dir / job_key / filename).resolve()
        root = self.work_dir.resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            return None
        if not candidate.is_file():
            return None

        job = self._jobs.get(job_key)
        if job is not None:
            job.last_accessed = self._clock()
            self._jobs.move_to_end(job_key)
        return candidate

    async def shutdown(self) -> None:
        """Cleanly terminate all running ffmpeg processes, flush probe cache, and await reapers."""
        self.save_probe_cache_to_disk(force=True)
        procs = list(self._active_procs.values())
        for proc in procs:
            if proc.returncode is None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
        tasks = list(self._reaper_tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._active_procs.clear()
        self._reaper_tasks.clear()
