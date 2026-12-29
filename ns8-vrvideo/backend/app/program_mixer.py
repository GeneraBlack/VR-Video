from __future__ import annotations

import asyncio
import logging
import math
import re
import shutil
import tempfile
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

from . import DEFAULT_RELAY_USER_AGENT
from .models import ServerSettings
from .security import DnsResolver, LIVE_STREAM_SCHEMES, UnsafeUrlError, validate_external_url_async
from .transcoder import (
    SAFE_FFMPEG_LIVE_PROTOCOL_WHITELIST,
    SAFE_FFMPEG_PROTOCOL_WHITELIST,
    SAFE_FFMPEG_RW_TIMEOUT_US,
    MediaProbeResult,
)

logger = logging.getLogger(__name__)

MIN_MIXER_ROOMS = 1
MAX_MIXER_ROOMS = 4
DEFAULT_MAX_MIXER_ROOMS = 2
LIVE_HLS_SEGMENT_SECONDS = 2
LIVE_HLS_LIST_SIZE = 8
DEFAULT_IDLE_TIMEOUT_SECONDS = 120.0
DEFAULT_PREVIEW_CACHE_TTL_SECONDS = 2.0
PREVIEW_FFMPEG_TIMEOUT_SECONDS = 10.0
DEFAULT_TARGET_HEIGHT = 720
MIN_TRANSITION_SECONDS = 0.0
MAX_TRANSITION_SECONDS = 6.0
MIN_AUDIO_GAIN = 0.0
MAX_AUDIO_GAIN = 1.5
MIC_DUCKING_MULTIPLIER = 0.25  # -12 dB

DeckId = Literal["A", "B"]
DeckStatus = Literal["empty", "probing", "ready", "live", "error"]
TransitionStyle = Literal["cut", "crossfade", "dip"]
MixMode = Literal["fade", "pip_br", "pip_bl", "split"]

VALID_DECKS: tuple[DeckId, ...] = ("A", "B")
VALID_TRANSITION_STYLES: tuple[TransitionStyle, ...] = ("cut", "crossfade", "dip")
VALID_MIX_MODES: tuple[MixMode, ...] = ("fade", "pip_br", "pip_bl", "split")
SAFE_PROGRAM_SEGMENT_RE = re.compile(r"^seg_\d{6}\.ts$")
_SEG_NUM_RE = re.compile(r"seg_(\d+)\.ts$")


class ProgramMixerError(RuntimeError):
    """Base error for server-side A/B Program-Out HLS Mixer operations."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class ProgramMixerCapacityError(ProgramMixerError):
    """Raised when maxProgramMixerRooms active mixer capacity is reached."""

    def __init__(self, message: str = "Program mixer capacity reached; disable another room first.") -> None:
        super().__init__(message, status_code=503)


def _clamp_finite(value: Any, low: float, high: float, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ProgramMixerError(f"{field_name} must be a number.", status_code=400)
    val = float(value)
    if not math.isfinite(val):
        raise ProgramMixerError(f"{field_name} must be finite.", status_code=400)
    return max(low, min(high, val))


def normalize_deck_id(deck: str | None) -> DeckId:
    clean = (deck or "").strip().upper()
    if clean not in VALID_DECKS:
        raise ProgramMixerError("Deck must be 'A' or 'B'.", status_code=400)
    return clean  # type: ignore[return-value]


def normalize_transition_style(style: str | None) -> TransitionStyle:
    clean = (style or "crossfade").strip().lower()
    if clean not in VALID_TRANSITION_STYLES:
        raise ProgramMixerError("transitionStyle must be 'cut', 'crossfade', or 'dip'.", status_code=400)
    return clean  # type: ignore[return-value]


def normalize_mix_mode(mode: str | None) -> MixMode:
    clean = (mode or "fade").strip().lower()
    if clean not in VALID_MIX_MODES:
        raise ProgramMixerError("mixMode must be 'fade', 'pip_br', 'pip_bl', or 'split'.", status_code=400)
    return clean  # type: ignore[return-value]


def _protocol_whitelist_for_url(url: str) -> str:
    scheme = urlparse((url or "").strip()).scheme.lower()
    if scheme in LIVE_STREAM_SCHEMES:
        return SAFE_FFMPEG_LIVE_PROTOCOL_WHITELIST
    return SAFE_FFMPEG_LIVE_PROTOCOL_WHITELIST if ".m3u8" in url.lower() else SAFE_FFMPEG_PROTOCOL_WHITELIST


@dataclass
class DeckState:
    status: DeckStatus = "empty"
    url: str = ""
    resolvedUrl: str = ""
    title: str = ""
    mediaType: str = "video"
    duration: float = 0.0
    videoCodec: str = ""
    audioCodec: str = ""
    resolution: str = ""
    error: str = ""
    http_headers: dict[str, str] = field(default_factory=dict, repr=False)

    def effective_url(self) -> str:
        return (self.resolvedUrl or self.url or "").strip()

    def reset(self) -> None:
        self.status = "empty"
        self.url = ""
        self.resolvedUrl = ""
        self.title = ""
        self.mediaType = "video"
        self.duration = 0.0
        self.videoCodec = ""
        self.audioCodec = ""
        self.resolution = ""
        self.error = ""
        self.http_headers.clear()

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "url": self.url,
            "resolvedUrl": self.resolvedUrl,
            "title": self.title,
            "mediaType": self.mediaType,
            "duration": self.duration,
            "videoCodec": self.videoCodec,
            "audioCodec": self.audioCodec,
            "resolution": self.resolution,
            "error": self.error,
        }


@dataclass
class RoomMixerState:
    room_id: int
    enabled: bool = False
    active_deck: DeckId = "A"
    deck_a: DeckState = field(default_factory=DeckState)
    deck_b: DeckState = field(default_factory=DeckState)
    transition_style: TransitionStyle = "crossfade"
    transition_seconds: float = 2.0
    mix_ratio: float = 0.0
    mix_mode: MixMode = "fade"
    afv: bool = True
    audio_gain_a: float = 1.0
    audio_gain_b: float = 1.0
    mute_a: bool = False
    mute_b: bool = False
    mic_ducking: bool = False
    in_transition: bool = False
    last_switched_at: float = 0.0
    last_accessed: float = 0.0
    hls_seq: int = 0
    discontinuity_seqs: list[int] = field(default_factory=list)
    last_error: str = ""

    def get_deck(self, deck: DeckId) -> DeckState:
        return self.deck_a if deck == "A" else self.deck_b

    def to_dict(self) -> dict[str, Any]:
        return {
            "room": self.room_id,
            "enabled": self.enabled,
            "activeDeck": self.active_deck,
            "deckA": self.deck_a.to_dict(),
            "deckB": self.deck_b.to_dict(),
            "transitionStyle": self.transition_style,
            "transitionSeconds": self.transition_seconds,
            "mixRatio": self.mix_ratio,
            "mixMode": self.mix_mode,
            "afv": self.afv,
            "audioGainA": self.audio_gain_a,
            "audioGainB": self.audio_gain_b,
            "muteA": self.mute_a,
            "muteB": self.mute_b,
            "micDucking": self.mic_ducking,
            "inTransition": self.in_transition,
            "lastSwitchedAt": self.last_switched_at,
            "hlsSeq": self.hls_seq,
            "discontinuitySeqs": list(self.discontinuity_seqs),
            "lastError": self.last_error,
        }


class ProgramMixerManager:
    """Manages bounded per-room FFmpeg A/B Program-Out HLS Mixers with seamless continuity."""

    def __init__(
        self,
        *,
        work_dir: Path | None = None,
        max_rooms: int = DEFAULT_MAX_MIXER_ROOMS,
        idle_timeout_seconds: float = DEFAULT_IDLE_TIMEOUT_SECONDS,
        preview_cache_ttl_seconds: float = DEFAULT_PREVIEW_CACHE_TTL_SECONDS,
        segment_seconds: int = LIVE_HLS_SEGMENT_SECONDS,
        list_size: int = LIVE_HLS_LIST_SIZE,
        target_height: int = DEFAULT_TARGET_HEIGHT,
        dns_resolver: DnsResolver | None = None,
        resolve_dns: bool = True,
        ffprobe_path: str | None = "auto",
        ffmpeg_path: str | None = "auto",
        resolve_fn: Callable[[str, ServerSettings], Awaitable[tuple[str, str, str, dict[str, str]]]] | None = None,
        probe_fn: Callable[[str, ServerSettings], Awaitable[MediaProbeResult]] | None = None,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], float] = time.time,
    ) -> None:
        self.work_dir = work_dir or (Path(tempfile.gettempdir()) / "vrvideo-program-mixer")
        self._max_rooms = max(MIN_MIXER_ROOMS, min(int(max_rooms), MAX_MIXER_ROOMS))
        self._idle_timeout_seconds = max(1.0, float(idle_timeout_seconds))
        self._preview_cache_ttl_seconds = max(0.1, float(preview_cache_ttl_seconds))
        self.segment_seconds = max(1, int(segment_seconds))
        self.list_size = max(3, int(list_size))
        self.target_height = max(240, min(int(target_height), 1080))
        self._dns_resolver = dns_resolver
        self._resolve_dns = resolve_dns
        self._ffprobe_path = shutil.which("ffprobe") if ffprobe_path == "auto" else ffprobe_path
        self._ffmpeg_path = shutil.which("ffmpeg") if ffmpeg_path == "auto" else ffmpeg_path
        self._resolve_fn = resolve_fn
        self._probe_fn = probe_fn
        self._clock = clock
        self._wall_clock = wall_clock

        self._rooms: dict[int, RoomMixerState] = {}
        self._active_procs: dict[int, asyncio.subprocess.Process] = {}
        self._reaper_tasks: dict[int, asyncio.Task[None]] = {}
        self._transition_tasks: dict[int, asyncio.Task[None]] = {}
        self._preview_cache: dict[tuple[int, DeckId], tuple[float, bytes]] = {}

    @property
    def max_rooms(self) -> int:
        return self._max_rooms

    def configure_max_rooms(self, max_rooms: int) -> None:
        self._max_rooms = max(MIN_MIXER_ROOMS, min(int(max_rooms), MAX_MIXER_ROOMS))

    def room_dir(self, room_id: int) -> Path:
        return self.work_dir / "program" / f"room_{int(room_id)}"

    def _get_or_create_state(self, room_id: int) -> RoomMixerState:
        rid = int(room_id)
        state = self._rooms.get(rid)
        if state is None:
            state = RoomMixerState(room_id=rid, last_accessed=self._clock())
            self._rooms[rid] = state
        return state

    def is_room_enabled(self, room_id: int) -> bool:
        state = self._rooms.get(int(room_id))
        return bool(state and state.enabled)

    def active_room_count(self) -> int:
        return sum(1 for st in self._rooms.values() if st.enabled)

    def get_state_dict(self, room_id: int) -> dict[str, Any]:
        return self._get_or_create_state(room_id).to_dict()

    def enable_room(self, room_id: int) -> dict[str, Any]:
        """Enable program mixer for `room_id`, enforcing `max_rooms` active cap."""
        rid = int(room_id)
        state = self._get_or_create_state(rid)
        now = self._clock()
        if state.enabled:
            state.last_accessed = now
            return state.to_dict()

        active_others = sum(1 for k, st in self._rooms.items() if k != rid and st.enabled)
        if active_others >= self._max_rooms:
            raise ProgramMixerCapacityError(
                f"Program mixer capacity reached (max {self._max_rooms} active rooms)."
            )

        self.room_dir(rid).mkdir(parents=True, exist_ok=True)
        state.enabled = True
        state.last_accessed = now
        state.last_error = ""
        return state.to_dict()

    async def disable_room(self, room_id: int, *, clear_dir: bool = True) -> dict[str, Any]:
        """Stop running FFmpeg jobs and disable the program mixer for `room_id`."""
        rid = int(room_id)
        state = self._get_or_create_state(rid)

        t_task = self._transition_tasks.pop(rid, None)
        if t_task is not None and not t_task.done():
            t_task.cancel()
            await asyncio.gather(t_task, return_exceptions=True)

        await self._stop_room_process(rid)

        state.enabled = False
        state.in_transition = False
        for deck in (state.deck_a, state.deck_b):
            if deck.status == "live":
                deck.status = "ready" if deck.effective_url() else "empty"
        self._preview_cache.pop((rid, "A"), None)
        self._preview_cache.pop((rid, "B"), None)

        if clear_dir:
            shutil.rmtree(self.room_dir(rid), ignore_errors=True)
        return state.to_dict()

    @staticmethod
    async def _terminate_proc(proc: asyncio.subprocess.Process) -> None:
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

    async def _stop_room_process(self, room_id: int) -> None:
        rid = int(room_id)
        proc = self._active_procs.pop(rid, None)
        reaper = self._reaper_tasks.pop(rid, None)
        if proc is not None and proc.returncode is None:
            await self._terminate_proc(proc)
        if reaper is not None and not reaper.done():
            reaper.cancel()
            await asyncio.gather(reaper, return_exceptions=True)

    async def reap_idle_rooms(self) -> list[int]:
        """Disable and terminate any enabled mixer rooms idle beyond `idle_timeout_seconds`."""
        now = self._clock()
        reaped: list[int] = []
        for rid, state in list(self._rooms.items()):
            if not state.enabled:
                continue
            if (now - state.last_accessed) > self._idle_timeout_seconds:
                await self.disable_room(rid)
                reaped.append(rid)
        return reaped

    async def reset_active_rooms(
        self,
        *,
        settings: ServerSettings | None = None,
        resolver_fn: Callable[[str, ServerSettings], Awaitable[tuple[str, str, str, dict[str, str]]]] | None = None,
    ) -> int:
        """Restart enabled mixer room encoders (e.g. after WAN IP change) with HLS discontinuity continuity."""
        active_settings = settings or ServerSettings()
        eff_resolver = resolver_fn or self._resolve_fn
        restarted = 0
        for rid, state in list(self._rooms.items()):
            if not state.enabled:
                continue
            t_task = self._transition_tasks.pop(rid, None)
            if t_task is not None and not t_task.done():
                t_task.cancel()
                await asyncio.gather(t_task, return_exceptions=True)
            state.in_transition = False
            await self._stop_room_process(rid)
            self._preview_cache.pop((rid, "A"), None)
            self._preview_cache.pop((rid, "B"), None)

            if eff_resolver is not None:
                for deck_state in (state.deck_a, state.deck_b):
                    raw_url = (deck_state.url or "").strip()
                    if not raw_url:
                        continue
                    try:
                        res_url, _res_title, _res_mt, res_headers = await eff_resolver(raw_url, active_settings)
                        validated_res = await validate_external_url_async(
                            res_url,
                            allowed_domains=active_settings.allowedDomains or None,
                            blocked_domains=active_settings.blockedDomains or None,
                            dns_resolver=self._dns_resolver,
                            resolve_dns=self._resolve_dns,
                            allow_live_schemes=True,
                        )
                        deck_state.resolvedUrl = validated_res
                        deck_state.http_headers = dict(res_headers or {})
                        deck_state.error = ""
                    except Exception as exc:
                        logger.warning(
                            "Program mixer room %d deck re-resolve skipped during network recovery: %s",
                            rid,
                            exc,
                        )

            state.last_accessed = self._clock()
            state.last_error = ""
            restarted += 1

            if self._ffmpeg_path:
                if self.is_composite_active(state):
                    start_seq = self._allocate_next_hls_start(state, mark_discontinuity=True)
                    comp_cmd = self.build_composite_hls_command(
                        rid,
                        state.deck_a.effective_url(),
                        state.deck_b.effective_url(),
                        state,
                        start_number=start_seq,
                    )
                    await self._spawn_room_encoder(state, comp_cmd)
                else:
                    target_url = state.get_deck(state.active_deck).effective_url()
                    if target_url:
                        start_seq = self._allocate_next_hls_start(state, mark_discontinuity=True)
                        single_cmd = self.build_single_deck_hls_command(
                            rid,
                            target_url,
                            start_number=start_seq,
                            audio_gain=state.audio_gain_a if state.active_deck == "A" else state.audio_gain_b,
                            mute=state.mute_a if state.active_deck == "A" else state.mute_b,
                            mic_ducking=state.mic_ducking,
                        )
                        await self._spawn_room_encoder(state, single_cmd)
        return restarted

    async def shutdown(self) -> None:
        """Terminate all running FFmpeg mixer jobs and background tasks cleanly."""
        for rid in list(self._rooms.keys()):
            await self.disable_room(rid, clear_dir=False)

    # ------------------------------------------------------------------
    # Audio Weight & Deterministic FFmpeg Filtergraph / Command Builders
    # ------------------------------------------------------------------

    @staticmethod
    def compute_audio_weights(state: RoomMixerState) -> tuple[float, float]:
        """Compute effective `(weight_a, weight_b)` honoring `afv`, gains, mutes, and `mic_ducking`."""
        eff_a = 0.0 if state.mute_a else max(MIN_AUDIO_GAIN, min(MAX_AUDIO_GAIN, float(state.audio_gain_a)))
        eff_b = 0.0 if state.mute_b else max(MIN_AUDIO_GAIN, min(MAX_AUDIO_GAIN, float(state.audio_gain_b)))

        if state.afv:
            ratio = max(0.0, min(1.0, float(state.mix_ratio)))
            w_a = eff_a * (1.0 - ratio)
            w_b = eff_b * ratio
        else:
            w_a = eff_a
            w_b = eff_b

        if state.mic_ducking:
            w_a *= MIC_DUCKING_MULTIPLIER
            w_b *= MIC_DUCKING_MULTIPLIER

        return (round(w_a, 4), round(w_b, 4))

    @staticmethod
    def is_composite_active(state: RoomMixerState) -> bool:
        """Return True when dual-input composite FFmpeg mode should run."""
        has_both = bool(state.deck_a.effective_url() and state.deck_b.effective_url())
        if not has_both:
            return False
        if state.mix_mode in ("pip_br", "pip_bl", "split"):
            return True
        if 0.02 < float(state.mix_ratio) < 0.98:
            return True
        if not state.afv:
            a_on = (not state.mute_a) and float(state.audio_gain_a) > 0.0
            b_on = (not state.mute_b) and float(state.audio_gain_b) > 0.0
            if a_on and b_on:
                return True
        return False

    def _ffmpeg_bin(self) -> str:
        return self._ffmpeg_path or "ffmpeg"

    def _require_ffmpeg_bin(self) -> str:
        if not self._ffmpeg_path:
            raise ProgramMixerError("ffmpeg binary is not available.", status_code=503)
        return self._ffmpeg_path

    def _canvas_dimensions(self, target_height: int | None = None) -> tuple[int, int]:
        h = max(240, min(int(target_height or self.target_height), 1080))
        h = h - (h % 2)
        w = int(round(h * 16 / 9))
        w = w - (w % 2)
        return (max(320, w), max(240, h))

    def _observe_disk_hls_max_seq(self, room_id: int) -> int:
        rdir = self.room_dir(room_id)
        max_seg = -1
        playlist = rdir / "index.m3u8"
        if playlist.is_file():
            try:
                for line in playlist.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                    m = _SEG_NUM_RE.search(line.strip())
                    if m:
                        max_seg = max(max_seg, int(m.group(1)))
            except OSError:
                pass
        if rdir.is_dir():
            try:
                for item in rdir.iterdir():
                    m = SAFE_PROGRAM_SEGMENT_RE.match(item.name)
                    if m:
                        num_m = _SEG_NUM_RE.search(item.name)
                        if num_m:
                            max_seg = max(max_seg, int(num_m.group(1)))
            except OSError:
                pass
        return max_seg

    def _allocate_next_hls_start(self, state: RoomMixerState, *, mark_discontinuity: bool = False) -> int:
        observed = self._observe_disk_hls_max_seq(state.room_id)
        next_seq = max(int(state.hls_seq), observed + 1, 0)
        if mark_discontinuity and next_seq > 0 and next_seq not in state.discontinuity_seqs:
            state.discontinuity_seqs.append(next_seq)
            if len(state.discontinuity_seqs) > 32:
                state.discontinuity_seqs = state.discontinuity_seqs[-32:]
        state.hls_seq = next_seq
        return next_seq

    def _hls_output_args(self, room_dir: Path, *, start_number: int = 0) -> list[str]:
        seg_pattern = str(room_dir / "seg_%06d.ts")
        playlist_path = str(room_dir / "index.m3u8")
        flags = "delete_segments+append_list+independent_segments+omit_endlist"
        if start_number > 0:
            flags += "+discont_start"
        return [
            "-f",
            "hls",
            "-hls_time",
            str(self.segment_seconds),
            "-hls_list_size",
            str(self.list_size),
            "-hls_start_number",
            str(max(0, int(start_number))),
            "-hls_flags",
            flags,
            "-hls_segment_filename",
            seg_pattern,
            playlist_path,
        ]

    @staticmethod
    def _input_args_for_url(url: str) -> list[str]:
        scheme = urlparse((url or "").strip()).scheme.lower()
        args = [
            "-protocol_whitelist",
            SAFE_FFMPEG_LIVE_PROTOCOL_WHITELIST if scheme in LIVE_STREAM_SCHEMES else _protocol_whitelist_for_url(url),
            "-rw_timeout",
            SAFE_FFMPEG_RW_TIMEOUT_US,
        ]
        if scheme in ("http", "https"):
            args.extend(["-user_agent", DEFAULT_RELAY_USER_AGENT])
            if ".m3u8" not in (url or "").lower():
                args.extend(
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
            args.extend(["-tls_verify", "0"])
        elif scheme in ("rtsp", "rtsps"):
            args.extend(["-rtsp_transport", "tcp"])
        args.extend(["-fflags", "+genpts", "-i", url])
        return args

    def build_single_deck_hls_command(
        self,
        room_id: int,
        input_url: str,
        *,
        start_number: int = 0,
        target_height: int | None = None,
        audio_gain: float = 1.0,
        mute: bool = False,
        mic_ducking: bool = False,
        copy_video: bool = False,
        copy_audio: bool = False,
        has_video: bool = True,
        has_audio: bool = True,
    ) -> list[str]:
        """Build a deterministic FFmpeg command for continuous single-deck HLS output."""
        rdir = self.room_dir(room_id)
        w, h = self._canvas_dimensions(target_height)
        cmd: list[str] = [
            self._ffmpeg_bin(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
        ]
        cmd.extend(self._input_args_for_url(input_url))

        eff_gain = 0.0 if mute else max(MIN_AUDIO_GAIN, min(MAX_AUDIO_GAIN, float(audio_gain)))
        if mic_ducking:
            eff_gain *= MIC_DUCKING_MULTIPLIER
        eff_gain = round(eff_gain, 4)

        will_copy_video = has_video and copy_video
        will_copy_audio = has_audio and copy_audio and abs(eff_gain - 1.0) < 1e-6
        both_transcoded = has_video and has_audio and (not will_copy_video) and (not will_copy_audio)

        if has_video:
            if will_copy_video:
                cmd.extend(["-c:v", "copy"])
            else:
                vf_prefix = "setpts=PTS-STARTPTS," if both_transcoded else ""
                cmd.extend(
                    [
                        "-c:v",
                        "libx264",
                        "-preset",
                        "veryfast",
                        "-tune",
                        "zerolatency",
                        "-threads",
                        "2",
                        "-profile:v",
                        "main",
                        "-pix_fmt",
                        "yuv420p",
                        "-vf",
                        f"{vf_prefix}scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1",
                        "-g",
                        "48",
                    ]
                )
        else:
            cmd.append("-vn")

        if has_audio:
            if will_copy_audio:
                cmd.extend(["-c:a", "copy"])
            else:
                af_parts: list[str] = []
                if both_transcoded:
                    af_parts.append("asetpts=PTS-STARTPTS")
                af_parts.append("aresample=async=1:first_pts=0")
                if abs(eff_gain - 1.0) >= 1e-6:
                    af_parts.append(f"volume={eff_gain:g}")
                cmd.extend(["-af", ",".join(af_parts)])
                cmd.extend(["-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "128k"])
        else:
            cmd.append("-an")

        cmd.extend(["-avoid_negative_ts", "make_zero", "-max_interleave_delta", "0"])
        cmd.extend(self._hls_output_args(rdir, start_number=start_number))
        return cmd

    def build_transition_hls_command(
        self,
        room_id: int,
        source_a_url: str,
        source_b_url: str,
        *,
        style: TransitionStyle = "crossfade",
        duration: float = 2.0,
        start_number: int = 0,
        target_height: int | None = None,
        mic_ducking: bool = False,
    ) -> list[str]:
        """Build a deterministic FFmpeg transition bridge (`xfade` + `acrossfade` or `dip`)."""
        norm_style = normalize_transition_style(style)
        dur = max(0.25, min(MAX_TRANSITION_SECONDS, float(duration)))
        if norm_style == "cut":
            return self.build_single_deck_hls_command(
                room_id,
                source_b_url,
                start_number=start_number,
                target_height=target_height,
                mic_ducking=mic_ducking,
            )

        rdir = self.room_dir(room_id)
        w, h = self._canvas_dimensions(target_height)
        xfade_name = "fadeblack" if norm_style == "dip" else "fade"
        duck_filter = f",volume={MIC_DUCKING_MULTIPLIER:g}" if mic_ducking else ""
        filter_complex = (
            f"[0:v]setpts=PTS-STARTPTS,scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[v0];"
            f"[1:v]setpts=PTS-STARTPTS,scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[v1];"
            f"[v0][v1]xfade=transition={xfade_name}:duration={dur:g}:offset=0[vout];"
            f"[0:a]asetpts=PTS-STARTPTS,aresample=48000:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo[a0];"
            f"[1:a]asetpts=PTS-STARTPTS,aresample=48000:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo[a1];"
            f"[a0][a1]acrossfade=d={dur:g}{duck_filter}[aout]"
        )

        cmd: list[str] = [
            self._ffmpeg_bin(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
        ]
        cmd.extend(self._input_args_for_url(source_a_url))
        cmd.extend(self._input_args_for_url(source_b_url))
        cmd.extend(
            [
                "-filter_complex",
                filter_complex,
                "-map",
                "[vout]",
                "-map",
                "[aout]",
                "-t",
                f"{dur:g}",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-tune",
                "zerolatency",
                "-threads",
                "2",
                "-profile:v",
                "main",
                "-pix_fmt",
                "yuv420p",
                "-g",
                "48",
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
                "-max_interleave_delta",
                "0",
            ]
        )
        cmd.extend(self._hls_output_args(rdir, start_number=start_number))
        return cmd

    def build_composite_hls_command(
        self,
        room_id: int,
        source_a_url: str,
        source_b_url: str,
        state: RoomMixerState,
        *,
        start_number: int = 0,
        target_height: int | None = None,
    ) -> list[str]:
        """Build a deterministic dual-input FFmpeg composite (`pip_br`, `pip_bl`, `split`, `fade`) + decoupled audio."""
        rdir = self.room_dir(room_id)
        w, h = self._canvas_dimensions(target_height)
        ratio = max(0.0, min(1.0, float(state.mix_ratio)))
        mode = normalize_mix_mode(state.mix_mode)
        w_a, w_b = self.compute_audio_weights(state)

        pip_w = max(160, (w // 3) - ((w // 3) % 2))
        pip_h = max(90, (h // 3) - ((h // 3) % 2))
        half_w = max(160, (w // 2) - ((w // 2) % 2))

        if mode == "pip_br":
            video_graph = (
                f"[0:v]setpts=PTS-STARTPTS,scale={w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[va];"
                f"[1:v]setpts=PTS-STARTPTS,scale={pip_w}:{pip_h}:force_original_aspect_ratio=decrease,"
                f"pad={pip_w}:{pip_h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[vb];"
                "[va][vb]overlay=W-w-24:H-h-24[vout]"
            )
        elif mode == "pip_bl":
            video_graph = (
                f"[0:v]setpts=PTS-STARTPTS,scale={w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[va];"
                f"[1:v]setpts=PTS-STARTPTS,scale={pip_w}:{pip_h}:force_original_aspect_ratio=decrease,"
                f"pad={pip_w}:{pip_h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[vb];"
                "[va][vb]overlay=24:H-h-24[vout]"
            )
        elif mode == "split":
            video_graph = (
                f"[0:v]setpts=PTS-STARTPTS,scale={half_w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={half_w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[va];"
                f"[1:v]setpts=PTS-STARTPTS,scale={half_w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={half_w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[vb];"
                "[va][vb]hstack=inputs=2[vout]"
            )
        else:
            inv_ratio = round(1.0 - ratio, 4)
            r_clean = round(ratio, 4)
            video_graph = (
                f"[0:v]setpts=PTS-STARTPTS,scale={w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[va];"
                f"[1:v]setpts=PTS-STARTPTS,scale={w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[vb];"
                f"[va][vb]blend=all_expr='A*{inv_ratio:g}+B*{r_clean:g}'[vout]"
            )

        audio_graph = (
            "[0:a]asetpts=PTS-STARTPTS,aresample=48000:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo[aa];"
            "[1:a]asetpts=PTS-STARTPTS,aresample=48000:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo[ab];"
            f"[aa][ab]amix=inputs=2:duration=longest:weights='{w_a:g} {w_b:g}':normalize=0[aout]"
        )
        filter_complex = f"{video_graph};{audio_graph}"

        cmd: list[str] = [
            self._ffmpeg_bin(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
        ]
        cmd.extend(self._input_args_for_url(source_a_url))
        cmd.extend(self._input_args_for_url(source_b_url))
        cmd.extend(
            [
                "-filter_complex",
                filter_complex,
                "-map",
                "[vout]",
                "-map",
                "[aout]",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-tune",
                "zerolatency",
                "-threads",
                "2",
                "-profile:v",
                "main",
                "-pix_fmt",
                "yuv420p",
                "-g",
                "48",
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
                "-max_interleave_delta",
                "0",
            ]
        )
        cmd.extend(self._hls_output_args(rdir, start_number=start_number))
        return cmd

    # ------------------------------------------------------------------
    # Preload / Probe, Transition, Manual Composite & Preview Capture
    # ------------------------------------------------------------------

    async def preload_deck(
        self,
        room_id: int,
        deck: DeckId,
        url: str,
        *,
        title: str = "",
        media_type: str = "video",
        settings: ServerSettings | None = None,
        resolver_fn: Callable[[str, ServerSettings], Awaitable[tuple[str, str, str, dict[str, str]]]] | None = None,
        probe_fn: Callable[[str, ServerSettings], Awaitable[MediaProbeResult]] | None = None,
    ) -> dict[str, Any]:
        """SSRF-validate, optionally resolve & ffprobe a stream into Deck A or Deck B (`ready` / `error`)."""
        rid = int(room_id)
        norm_deck = normalize_deck_id(deck)
        state = self._get_or_create_state(rid)
        state.last_accessed = self._clock()
        deck_state = state.get_deck(norm_deck)
        active_settings = settings or ServerSettings()

        try:
            validated_url = await validate_external_url_async(
                url,
                allowed_domains=active_settings.allowedDomains or None,
                blocked_domains=active_settings.blockedDomains or None,
                dns_resolver=self._dns_resolver,
                resolve_dns=self._resolve_dns,
                allow_live_schemes=True,
            )
        except UnsafeUrlError as exc:
            deck_state.status = "error"
            deck_state.url = (url or "").strip()[:2048]
            deck_state.error = str(exc)
            raise ProgramMixerError(str(exc), status_code=400) from exc

        deck_state.status = "probing"
        deck_state.url = validated_url
        deck_state.resolvedUrl = validated_url
        deck_state.title = (title or "").strip()[:160]
        deck_state.mediaType = media_type or "video"
        deck_state.error = ""
        deck_state.videoCodec = ""
        deck_state.audioCodec = ""
        deck_state.resolution = ""
        deck_state.duration = 0.0
        self._preview_cache.pop((rid, norm_deck), None)

        eff_resolver = resolver_fn or self._resolve_fn
        if eff_resolver is not None:
            try:
                res_url, res_title, res_media_type, res_headers = await eff_resolver(validated_url, active_settings)
                validated_res = await validate_external_url_async(
                    res_url,
                    allowed_domains=active_settings.allowedDomains or None,
                    blocked_domains=active_settings.blockedDomains or None,
                    dns_resolver=self._dns_resolver,
                    resolve_dns=self._resolve_dns,
                    allow_live_schemes=True,
                )
                deck_state.resolvedUrl = validated_res
                if not deck_state.title and res_title:
                    deck_state.title = res_title[:160]
                if res_media_type:
                    deck_state.mediaType = res_media_type
                deck_state.http_headers = dict(res_headers or {})
            except Exception as exc:
                deck_state.status = "error"
                deck_state.error = str(exc)
                return state.to_dict()

        eff_probe = probe_fn or self._probe_fn
        if eff_probe is not None:
            try:
                probe = await eff_probe(deck_state.effective_url(), active_settings)
                deck_state.duration = max(0.0, float(probe.duration or 0.0))
                deck_state.videoCodec = (probe.video_codec or "").strip().lower()
                deck_state.audioCodec = (probe.audio_codec or "").strip().lower()
                if probe.width > 0 and probe.height > 0:
                    deck_state.resolution = f"{int(probe.width)}x{int(probe.height)}"
                elif probe.height > 0:
                    deck_state.resolution = f"{int(probe.height)}p"
            except Exception as exc:
                deck_state.status = "error"
                deck_state.error = str(exc)
                return state.to_dict()

        deck_state.status = "ready"
        return state.to_dict()

    async def _spawn_room_encoder(self, state: RoomMixerState, cmd: list[str]) -> None:
        rid = state.room_id
        self.room_dir(rid).mkdir(parents=True, exist_ok=True)
        await self._stop_room_process(rid)
        if not self._ffmpeg_path:
            return
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError as exc:
            state.last_error = str(exc)
            logger.warning("Failed to spawn program mixer ffmpeg for room %d: %s", rid, exc)
            return

        self._active_procs[rid] = proc

        async def _watch() -> None:
            try:
                _out, err = await proc.communicate()
                if proc.returncode not in (0, None) and self._active_procs.get(rid) is proc:
                    tail = err.decode("utf-8", errors="replace").strip()[-240:]
                    state.last_error = f"ffmpeg exited ({proc.returncode}): {tail}"
            except asyncio.CancelledError:
                await self._terminate_proc(proc)
                raise
            finally:
                if self._active_procs.get(rid) is proc:
                    self._active_procs.pop(rid, None)

        self._reaper_tasks[rid] = asyncio.create_task(_watch(), name=f"mixer-ffmpeg-{rid}")

    async def transition_to(
        self,
        room_id: int,
        target_deck: DeckId,
        *,
        style: TransitionStyle | None = None,
        duration: float | None = None,
        start_encoder: bool = True,
    ) -> dict[str, Any]:
        """Switch program output to `target_deck` (`cut`, `crossfade`, or `dip`) with `#EXT-X-DISCONTINUITY`."""
        rid = int(room_id)
        state = self._get_or_create_state(rid)
        if not state.enabled:
            raise ProgramMixerError("Program mixer is not enabled for this room.", status_code=400)
        norm_target = normalize_deck_id(target_deck)
        target = state.get_deck(norm_target)
        if not target.effective_url():
            raise ProgramMixerError(f"Deck {norm_target} has no loaded stream URL.", status_code=400)

        if style is not None:
            state.transition_style = normalize_transition_style(style)
        if duration is not None:
            state.transition_seconds = round(
                _clamp_finite(duration, MIN_TRANSITION_SECONDS, MAX_TRANSITION_SECONDS, "duration"),
                2,
            )

        state.last_accessed = self._clock()
        prev_deck = state.active_deck
        source_a = state.get_deck(prev_deck).effective_url()
        source_b = target.effective_url()
        had_prior_live = state.hls_seq > 0 or self._observe_disk_hls_max_seq(rid) >= 0 or (prev_deck != norm_target and bool(source_a))
        start_seq = self._allocate_next_hls_start(state, mark_discontinuity=had_prior_live)

        state.active_deck = norm_target
        state.mix_ratio = 0.0 if norm_target == "A" else 1.0
        state.last_switched_at = round(float(self._wall_clock()), 3)
        target.status = "live"
        other = state.get_deck("B" if norm_target == "A" else "A")
        if other.effective_url():
            other.status = "ready"

        eff_gain = state.audio_gain_a if norm_target == "A" else state.audio_gain_b
        eff_mute = state.mute_a if norm_target == "A" else state.mute_b

        if start_encoder and self._ffmpeg_path:
            if (
                state.transition_style in ("crossfade", "dip")
                and prev_deck != norm_target
                and source_a
                and state.transition_seconds > 0.0
            ):
                state.in_transition = True
                bridge_cmd = self.build_transition_hls_command(
                    rid,
                    source_a,
                    source_b,
                    style=state.transition_style,
                    duration=state.transition_seconds,
                    start_number=start_seq,
                    mic_ducking=state.mic_ducking,
                )
                await self._spawn_room_encoder(state, bridge_cmd)
                state.in_transition = False
            else:
                single_cmd = self.build_single_deck_hls_command(
                    rid,
                    source_b,
                    start_number=start_seq,
                    audio_gain=eff_gain,
                    mute=eff_mute,
                    mic_ducking=state.mic_ducking,
                )
                await self._spawn_room_encoder(state, single_cmd)

        return state.to_dict()

    async def set_manual_mix(
        self,
        room_id: int,
        *,
        mix_ratio: float | None = None,
        mix_mode: MixMode | None = None,
        afv: bool | None = None,
        audio_gain_a: float | None = None,
        audio_gain_b: float | None = None,
        mute_a: bool | None = None,
        mute_b: bool | None = None,
        mic_ducking: bool | None = None,
        start_encoder: bool = True,
    ) -> dict[str, Any]:
        """Update manual T-bar mix, PiP/split layout, AFV audio decoupling, and mic ducking."""
        rid = int(room_id)
        state = self._get_or_create_state(rid)
        if not state.enabled:
            raise ProgramMixerError("Program mixer is not enabled for this room.", status_code=400)

        if mix_ratio is not None:
            state.mix_ratio = round(_clamp_finite(mix_ratio, 0.0, 1.0, "mixRatio"), 4)
        if mix_mode is not None:
            state.mix_mode = normalize_mix_mode(mix_mode)
        if afv is not None:
            state.afv = bool(afv)
        if audio_gain_a is not None:
            state.audio_gain_a = round(
                _clamp_finite(audio_gain_a, MIN_AUDIO_GAIN, MAX_AUDIO_GAIN, "audioGainA"),
                3,
            )
        if audio_gain_b is not None:
            state.audio_gain_b = round(
                _clamp_finite(audio_gain_b, MIN_AUDIO_GAIN, MAX_AUDIO_GAIN, "audioGainB"),
                3,
            )
        if mute_a is not None:
            state.mute_a = bool(mute_a)
        if mute_b is not None:
            state.mute_b = bool(mute_b)
        if mic_ducking is not None:
            state.mic_ducking = bool(mic_ducking)

        state.last_accessed = self._clock()

        if start_encoder and self._ffmpeg_path:
            if self.is_composite_active(state):
                start_seq = self._allocate_next_hls_start(state, mark_discontinuity=True)
                comp_cmd = self.build_composite_hls_command(
                    rid,
                    state.deck_a.effective_url(),
                    state.deck_b.effective_url(),
                    state,
                    start_number=start_seq,
                )
                await self._spawn_room_encoder(state, comp_cmd)
            else:
                target_deck: DeckId = "B" if state.mix_ratio >= 0.98 and state.deck_b.effective_url() else state.active_deck
                if state.mix_ratio <= 0.02 and state.deck_a.effective_url():
                    target_deck = "A"
                target_url = state.get_deck(target_deck).effective_url()
                if target_url:
                    start_seq = self._allocate_next_hls_start(state, mark_discontinuity=False)
                    single_cmd = self.build_single_deck_hls_command(
                        rid,
                        target_url,
                        start_number=start_seq,
                        audio_gain=state.audio_gain_a if target_deck == "A" else state.audio_gain_b,
                        mute=state.mute_a if target_deck == "A" else state.mute_b,
                        mic_ducking=state.mic_ducking,
                    )
                    await self._spawn_room_encoder(state, single_cmd)

        return state.to_dict()

    def build_preview_jpeg_command(self, input_url: str) -> list[str]:
        """Build a deterministic FFmpeg single-frame JPEG preview extraction command."""
        scheme = urlparse((input_url or "").strip()).scheme.lower()
        cmd = [
            self._ffmpeg_bin(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-protocol_whitelist",
            _protocol_whitelist_for_url(input_url),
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
                "-frames:v",
                "1",
                "-q:v",
                "6",
                "-f",
                "image2pipe",
                "-vcodec",
                "mjpeg",
                "pipe:1",
            ]
        )
        return cmd

    async def capture_preview_jpeg(
        self,
        room_id: int,
        deck: DeckId = "A",
        *,
        settings: ServerSettings | None = None,
    ) -> bytes:
        """Capture an SSRF-validated 1-frame JPEG keyframe for Deck A or B with 2.0s cache TTL."""
        rid = int(room_id)
        norm_deck = normalize_deck_id(deck)
        state = self._get_or_create_state(rid)
        now = self._clock()
        state.last_accessed = now

        cached = self._preview_cache.get((rid, norm_deck))
        if cached is not None and cached[0] > now:
            return cached[1]

        deck_state = state.get_deck(norm_deck)
        raw_url = deck_state.effective_url()
        if not raw_url:
            raise ProgramMixerError(f"Deck {norm_deck} has no loaded URL.", status_code=404)

        active_settings = settings or ServerSettings()
        try:
            validated_url = await validate_external_url_async(
                raw_url,
                allowed_domains=active_settings.allowedDomains or None,
                blocked_domains=active_settings.blockedDomains or None,
                dns_resolver=self._dns_resolver,
                resolve_dns=self._resolve_dns,
                allow_live_schemes=True,
            )
        except UnsafeUrlError as exc:
            raise ProgramMixerError(str(exc), status_code=400) from exc

        ffmpeg_bin = self._require_ffmpeg_bin()
        cmd = self.build_preview_jpeg_command(validated_url)
        cmd[0] = ffmpeg_bin
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError as exc:
            raise ProgramMixerError("Failed to start ffmpeg preview capture.", status_code=503) from exc

        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=PREVIEW_FFMPEG_TIMEOUT_SECONDS)
        except asyncio.TimeoutError as exc:
            await self._terminate_proc(proc)
            raise ProgramMixerError("Preview frame capture timed out.", status_code=504) from exc

        if proc.returncode != 0 or not stdout:
            tail = (stderr or b"").decode("utf-8", errors="replace").strip()[-200:]
            raise ProgramMixerError(f"Preview frame capture failed: {tail or 'empty output'}", status_code=502)

        self._preview_cache[(rid, norm_deck)] = (self._clock() + self._preview_cache_ttl_seconds, stdout)
        return stdout

    # ------------------------------------------------------------------
    # HLS Playlist & Segment Serving (with Discontinuity & Traversal Guard)
    # ------------------------------------------------------------------

    def get_program_playlist(self, room_id: int) -> str | None:
        """Read `index.m3u8`, inject `#EXT-X-DISCONTINUITY` at transition boundaries, and touch activity."""
        rid = int(room_id)
        state = self._rooms.get(rid)
        if state is not None:
            state.last_accessed = self._clock()
        playlist_path = self.room_dir(rid) / "index.m3u8"
        if not playlist_path.is_file():
            return None
        try:
            raw_text = playlist_path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            return None
        if not raw_text.strip():
            return None

        discont_set = set(state.discontinuity_seqs) if state is not None else set()
        lines = raw_text.splitlines()
        out_lines: list[str] = []
        max_seg = -1
        min_seg: int | None = None
        i = 0
        saw_discont = False
        while i < len(lines):
            stripped = lines[i].strip()
            if not stripped:
                i += 1
                continue
            if stripped == "#EXT-X-DISCONTINUITY":
                saw_discont = True
                out_lines.append(stripped)
                i += 1
                continue
            if stripped.startswith("#EXTINF:"):
                seg_line = ""
                if i + 1 < len(lines):
                    candidate = lines[i + 1].strip()
                    if candidate and not candidate.startswith("#"):
                        seg_line = candidate
                seg_num = None
                if seg_line:
                    m = _SEG_NUM_RE.search(seg_line)
                    if m:
                        seg_num = int(m.group(1))
                        max_seg = max(max_seg, seg_num)
                        min_seg = seg_num if min_seg is None else min(min_seg, seg_num)
                if seg_num is not None and seg_num in discont_set and not saw_discont:
                    out_lines.append("#EXT-X-DISCONTINUITY")
                out_lines.append(stripped)
                if seg_line:
                    out_lines.append(seg_line)
                    i += 2
                else:
                    i += 1
                saw_discont = False
                continue
            saw_discont = False
            out_lines.append(stripped)
            i += 1

        if state is not None:
            if max_seg >= 0:
                state.hls_seq = max(state.hls_seq, max_seg + 1)
            if min_seg is not None and state.discontinuity_seqs:
                state.discontinuity_seqs = [s for s in state.discontinuity_seqs if s >= min_seg]

        return "\n".join(out_lines) + "\n"

    def get_program_segment(self, room_id: int, filename: str) -> Path | None:
        """Resolve a `seg_XXXXXX.ts` segment safely inside `room_{id}`, blocking path traversal."""
        if not SAFE_PROGRAM_SEGMENT_RE.match(filename or ""):
            return None
        rid = int(room_id)
        rdir = self.room_dir(rid)
        try:
            root = rdir.resolve()
            candidate = (rdir / filename).resolve()
            candidate.relative_to(root)
        except (OSError, ValueError):
            return None
        if not candidate.is_file():
            return None
        state = self._rooms.get(rid)
        if state is not None:
            state.last_accessed = self._clock()
        return candidate
