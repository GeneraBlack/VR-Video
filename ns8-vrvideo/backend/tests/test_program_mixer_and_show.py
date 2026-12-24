from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app.main import create_app
from app.models import RemoteConfigPayload, ServerSettings
from app.program_mixer import (
    ProgramMixerCapacityError,
    ProgramMixerError,
    ProgramMixerManager,
)
from app.resolver import MediaResolver, ResolvedStream
from app.rooms import RoomManager, RoomPinError
from app.store import StateStore
from app.transcoder import MediaProbeResult
from app.updater import YtdlpUpdater

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


class _StubResolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])
        self.calls: list[tuple[str, str, bool]] = []

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        self.calls.append((source_url, platform, bool(audio_only)))
        return ResolvedStream(
            stream_url=f"https://cdn.example.com/{platform}/stream.m3u8?src={source_url.rsplit('/', 1)[-1]}",
            media_type="audio" if audio_only else "video",
            content_type="application/vnd.apple.mpegurl",
            is_live=False,
            title=f"Resolved {source_url.rsplit('/', 1)[-1]}",
            expires_at=time.monotonic() + 300.0,
            http_headers={},
        )


def _make_app(
    tmp_path: Path,
    *,
    settings: ServerSettings | None = None,
    program_mixer: ProgramMixerManager | None = None,
    room_manager: RoomManager | None = None,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    if settings is not None:
        StateStore(data_dir).save_settings(settings)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _StubResolver(updater)
    mixer = program_mixer or ProgramMixerManager(
        work_dir=tmp_path / "mixer_work",
        max_rooms=(settings.maxProgramMixerRooms if settings else 2),
        dns_resolver=lambda _: ["93.184.216.34"],
        ffprobe_path=None,
        ffmpeg_path=None,
        probe_fn=lambda url, _s: _async_return(
            MediaProbeResult(
                container="hls",
                video_codec="h264",
                video_profile="High",
                pix_fmt="yuv420p",
                width=1920,
                height=1080,
                audio_codec="aac",
                audio_channels=2,
                duration=0.0,
            )
        ),
    )
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        room_manager=room_manager,
        program_mixer=mixer,
        enable_background_tasks=False,
        room_rate_limit_per_min=1000,
    )
    return app, resolver, mixer


async def _async_return(val: Any) -> Any:
    return val


# ---------------------------------------------------------------------------
# 1. ServerSettings & RemoteConfigPayload
# ---------------------------------------------------------------------------


def test_server_settings_program_mixer_defaults_and_bounds() -> None:
    s = ServerSettings()
    assert s.enableProgramMixer is True
    assert s.maxProgramMixerRooms == 2

    s_max = ServerSettings(enableProgramMixer=False, maxProgramMixerRooms=4)
    assert s_max.enableProgramMixer is False
    assert s_max.maxProgramMixerRooms == 4

    with pytest.raises(Exception):
        ServerSettings(maxProgramMixerRooms=0)
    with pytest.raises(Exception):
        ServerSettings(maxProgramMixerRooms=5)

    cfg = RemoteConfigPayload(serverVersion="2.16.0")
    assert cfg.programMixerEnabled is True
    assert cfg.maxProgramMixerRooms == 2


# ---------------------------------------------------------------------------
# 2. RoomManager Show-Design, Transport, Prewarm Hint & Schema Compatibility
# ---------------------------------------------------------------------------


def test_room_manager_show_state_clamping_pin_transport_and_next_slot() -> None:
    wall_t = [1_700_000_000.0]
    rm = RoomManager(wall_clock=lambda: wall_t[0])

    st0 = rm.get_state(0, mark_polled=False)
    assert st0["cueSeq"] == 0
    assert st0["activeCueName"] == ""
    assert st0["fadeSeconds"] == 1.5
    assert st0["lightIntensity"] == 1.0
    assert st0["lightSpeed"] == 1.0
    assert st0["showBpm"] == 0.0
    assert st0["fixtureMask"] == 31
    assert st0["blackoutActive"] is False
    assert st0["curtainActive"] is False
    assert st0["screenBrightness"] == 1.0
    assert st0["audioDucking"] is False
    assert st0["countdownTitle"] == ""
    assert st0["countdownUntilUnix"] == 0.0
    assert st0["programMixerEnabled"] is False
    assert st0["programMixerUrl"] == ""
    assert st0["playbackTransport"] == "playing"
    assert st0["cues"] == []
    assert st0["nextSlot"] == -1
    assert st0["nextTitle"] == ""
    assert st0["nextPrewarmHint"] == {}
    _validator("room_state").validate(st0)

    # PIN check when require_pin_for_host_controls=True
    with pytest.raises(RoomPinError):
        rm.set_show_state(0, blackout_active=True, require_pin_for_host_controls=True)

    rm.set_pin(0, "1234")
    with pytest.raises(RoomPinError):
        rm.set_show_state(0, blackout_active=True, pin="9999")
    with pytest.raises(RoomPinError):
        rm.apply_transport(0, "pause", pin="9999")

    # Clamping & cue list cap (max 8)
    cues_in = [{"name": f"Scene {i}", "lightIntensity": 1.5, "showBpm": 128} for i in range(12)]
    res = rm.set_show_state(
        0,
        active_cue_name="  Main\nDrop  ",
        fade_seconds=99.0,
        light_intensity=5.0,
        light_speed=0.01,
        show_bpm=25.0,
        fixture_mask=99,
        blackout_active=True,
        curtain_active=True,
        screen_brightness=0.01,
        audio_ducking=True,
        countdown_title="X" * 80,
        countdown_seconds=120.0,
        cues=cues_in,
        pin="1234",
    )
    assert res["cueSeq"] == 1
    assert res["activeCueName"] == "Main Drop"
    assert res["fadeSeconds"] == 8.0
    assert res["lightIntensity"] == 2.0
    assert res["lightSpeed"] == 0.25
    assert res["showBpm"] == 40.0
    assert res["fixtureMask"] == 31
    assert res["blackoutActive"] is True
    assert res["curtainActive"] is True
    assert res["screenBrightness"] == 0.1
    assert res["audioDucking"] is True
    assert len(res["countdownTitle"]) == 60
    assert res["countdownUntilUnix"] == pytest.approx(1_700_000_120.0)
    assert len(res["cues"]) == 8

    # BPM 0.0 allowed as Auto mode, > 220 clamped to 220.0
    res_bpm0 = rm.set_show_state(0, show_bpm=0.0, pin="1234")
    assert res_bpm0["showBpm"] == 0.0
    res_bpm_hi = rm.set_show_state(0, show_bpm=350.0, pin="1234")
    assert res_bpm_hi["showBpm"] == 220.0

    # Enqueue 3 items -> nextSlot points to 2nd item
    rm.configure_room_policy(0, event_sync_enabled=True, pin="1234")
    t1 = rm.enqueue(0, source_url="https://example.com/1", title="First", pin="1234")
    t2 = rm.enqueue(0, source_url="https://example.com/2", title="Second", pin="1234")
    t3 = rm.enqueue(0, source_url="https://example.com/3", title="Third", pin="1234")

    st1 = rm.get_state(0, mark_polled=False)
    assert st1["nextSlot"] == t2.slot
    assert st1["nextTitle"] == "Second"
    assert st1["nextPrewarmHint"]["slot"] == t2.slot
    assert st1["nextPrewarmHint"]["seq"] == t2.seq
    _validator("room_state").validate(st1)

    # Transport: pause -> play -> restart -> skip
    tr_pause = rm.apply_transport(0, "pause", pin="1234")
    assert tr_pause["playbackTransport"] == "paused"
    wall_t[0] += 50.0
    tr_restart = rm.apply_transport(0, "restart", pin="1234")
    assert tr_restart["playbackTransport"] == "playing"
    assert rm.get_state(0, mark_polled=False)["eventStartedAtUnix"] == pytest.approx(1_700_000_050.0)

    tr_skip = rm.apply_transport(0, "skip", pin="1234")
    assert tr_skip["skippedSeq"] == t1.seq
    st2 = rm.get_state(0, mark_polled=False)
    assert st2["nextSlot"] == t3.slot
    assert st2["nextTitle"] == "Third"


# ---------------------------------------------------------------------------
# 3. ProgramMixerManager Filtergraphs, Continuity, Traversal, Cap & Reaper
# ---------------------------------------------------------------------------


def test_program_mixer_filtergraphs_and_decoupled_audio(tmp_path: Path) -> None:
    mgr = ProgramMixerManager(work_dir=tmp_path, ffmpeg_path="ffmpeg")
    mgr.enable_room(0)
    state = mgr._rooms[0]
    state.deck_a.url = "https://cdn.example.com/a.mp4"
    state.deck_b.url = "https://cdn.example.com/b.mp4"

    # Single-deck command with start_number and mic_ducking
    single_cmd = mgr.build_single_deck_hls_command(
        0,
        state.deck_a.url,
        start_number=14,
        mic_ducking=True,
    )
    single_str = " ".join(single_cmd)
    assert "-hls_start_number 14" in single_str
    assert "discont_start" in single_str
    assert "volume=0.25" in single_str
    assert "setpts=PTS-STARTPTS" in single_str
    assert "asetpts=PTS-STARTPTS,aresample=async=1:first_pts=0" in single_str
    assert "-avoid_negative_ts make_zero" in single_str
    assert "-max_interleave_delta 0" in single_str
    assert "-user_agent" in single_cmd
    assert single_cmd[single_cmd.index("-user_agent") + 1].startswith("Mozilla/5.0 ")
    assert "-tls_verify" in single_cmd and single_cmd[single_cmd.index("-tls_verify") + 1] == "0"
    assert single_cmd.index("-tls_verify") < single_cmd.index("-i")
    http_only_cmd = mgr.build_single_deck_hls_command(0, "http://broadcast.example.org/live.m3u8", start_number=1)
    assert "-tls_verify" not in http_only_cmd
    assert "seg_%06d.ts" in single_str

    # Transition bridge commands: crossfade & dip
    xfade_cmd = mgr.build_transition_hls_command(
        0,
        state.deck_a.url,
        state.deck_b.url,
        style="crossfade",
        duration=2.5,
        start_number=15,
        mic_ducking=True,
    )
    xfade_fc = xfade_cmd[xfade_cmd.index("-filter_complex") + 1]
    assert "[0:v]setpts=PTS-STARTPTS," in xfade_fc
    assert "[1:v]setpts=PTS-STARTPTS," in xfade_fc
    assert "[0:a]asetpts=PTS-STARTPTS,aresample=48000:async=1:first_pts=0," in xfade_fc
    assert "[1:a]asetpts=PTS-STARTPTS,aresample=48000:async=1:first_pts=0," in xfade_fc
    assert "xfade=transition=fade:duration=2.5:offset=0" in xfade_fc
    assert "acrossfade=d=2.5" in xfade_fc
    assert "volume=0.25" in xfade_fc
    assert xfade_cmd[xfade_cmd.index("-avoid_negative_ts") + 1] == "make_zero"
    assert xfade_cmd[xfade_cmd.index("-max_interleave_delta") + 1] == "0"
    assert "15" in xfade_cmd

    dip_cmd = mgr.build_transition_hls_command(
        0,
        state.deck_a.url,
        state.deck_b.url,
        style="dip",
        duration=2.0,
        start_number=20,
    )
    dip_fc = dip_cmd[dip_cmd.index("-filter_complex") + 1]
    assert "xfade=transition=fadeblack:duration=2:offset=0" in dip_fc
    assert "acrossfade=d=2" in dip_fc

    # Composite modes: pip_br, pip_bl, split, fade (blend) + decoupled audio
    state.mix_mode = "pip_br"
    state.afv = False
    state.audio_gain_a = 1.2
    state.audio_gain_b = 0.4
    state.mute_a = False
    state.mute_b = False
    state.mic_ducking = True
    pip_br_cmd = mgr.build_composite_hls_command(0, state.deck_a.url, state.deck_b.url, state, start_number=25)
    pip_br_fc = pip_br_cmd[pip_br_cmd.index("-filter_complex") + 1]
    assert "overlay=W-w-24:H-h-24" in pip_br_fc
    # afv=False with mic_ducking=True -> 1.2*0.25=0.3, 0.4*0.25=0.1
    assert "amix=inputs=2:duration=longest:weights='0.3 0.1'" in pip_br_fc

    state.mix_mode = "pip_bl"
    state.mic_ducking = False
    state.mute_b = True
    pip_bl_fc = mgr.build_composite_hls_command(0, state.deck_a.url, state.deck_b.url, state)[
        pip_br_cmd.index("-filter_complex") + 1
    ]
    assert "overlay=24:H-h-24" in pip_bl_fc
    assert "weights='1.2 0'" in pip_bl_fc

    state.mix_mode = "split"
    state.mute_b = False
    state.afv = True
    state.mix_ratio = 0.25
    state.audio_gain_a = 1.0
    state.audio_gain_b = 1.0
    split_fc = mgr.build_composite_hls_command(0, state.deck_a.url, state.deck_b.url, state)[
        pip_br_cmd.index("-filter_complex") + 1
    ]
    assert "hstack=inputs=2" in split_fc
    assert "weights='0.75 0.25'" in split_fc

    state.mix_mode = "fade"
    state.mix_ratio = 0.4
    fade_fc = mgr.build_composite_hls_command(0, state.deck_a.url, state.deck_b.url, state)[
        pip_br_cmd.index("-filter_complex") + 1
    ]
    assert "blend=all_expr='A*0.6+B*0.4'" in fade_fc


def test_program_mixer_discontinuity_handoff_traversal_cap_and_reaper(tmp_path: Path) -> None:
    async def _run() -> None:
        now = [100.0]
        mgr = ProgramMixerManager(
            work_dir=tmp_path,
            max_rooms=2,
            idle_timeout_seconds=120.0,
            dns_resolver=lambda _: ["93.184.216.34"],
            ffmpeg_path=None,
            clock=lambda: now[0],
        )

        # Max rooms enforcement (2)
        mgr.enable_room(0)
        mgr.enable_room(1)
        with pytest.raises(ProgramMixerCapacityError):
            mgr.enable_room(2)

        # Preload SSRF check & probe metadata
        with pytest.raises(ProgramMixerError):
            await mgr.preload_deck(0, "A", "http://127.0.0.1/secret.mp4")
        assert mgr.get_state_dict(0)["deckA"]["status"] == "error"

        await mgr.preload_deck(
            0,
            "A",
            "https://cdn.example.com/a.mp4",
            title="Deck A",
            probe_fn=lambda _u, _s: _async_return(
                MediaProbeResult(
                    container="mp4",
                    video_codec="h264",
                    video_profile="High",
                    pix_fmt="yuv420p",
                    width=1280,
                    height=720,
                    audio_codec="aac",
                    audio_channels=2,
                    duration=120.0,
                )
            ),
        )
        await mgr.preload_deck(0, "B", "https://cdn.example.com/b.mp4", title="Deck B")
        assert mgr.get_state_dict(0)["deckA"]["resolution"] == "1280x720"
        assert mgr.get_state_dict(0)["deckB"]["status"] == "ready"

        # Simulate segments 0..2 written by Deck A encoder
        rdir = mgr.room_dir(0)
        for idx in range(3):
            (rdir / f"seg_{idx:06d}.ts").write_bytes(b"TSDATA")
        (rdir / "index.m3u8").write_text(
            "#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-MEDIA-SEQUENCE:0\n"
            "#EXTINF:2.0,\nseg_000000.ts\n"
            "#EXTINF:2.0,\nseg_000001.ts\n"
            "#EXTINF:2.0,\nseg_000002.ts\n",
            encoding="utf-8",
        )

        # Switch to Deck B -> allocates start seq 3 and records discontinuity at 3
        tr_state = await mgr.transition_to(0, "B", style="cut", start_encoder=False)
        assert tr_state["activeDeck"] == "B"
        assert tr_state["hlsSeq"] == 3
        assert 3 in tr_state["discontinuitySeqs"]

        # Append segment 3 from Deck B encoder
        (rdir / "seg_000003.ts").write_bytes(b"TSDATA_B")
        (rdir / "index.m3u8").write_text(
            "#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-MEDIA-SEQUENCE:1\n"
            "#EXTINF:2.0,\nseg_000001.ts\n"
            "#EXTINF:2.0,\nseg_000002.ts\n"
            "#EXTINF:2.0,\nseg_000003.ts\n",
            encoding="utf-8",
        )
        playlist = mgr.get_program_playlist(0)
        assert playlist is not None
        assert "#EXT-X-DISCONTINUITY\n#EXTINF:2.0,\nseg_000003.ts" in playlist

        # Path traversal / invalid segment rejection
        assert mgr.get_program_segment(0, "seg_000003.ts") is not None
        assert mgr.get_program_segment(0, "../seg_000003.ts") is None
        assert mgr.get_program_segment(0, "index.m3u8") is None
        assert mgr.get_program_segment(0, "seg_1.ts") is None
        assert mgr.get_program_segment(0, "..\\secret.ts") is None

        # Idle reaper: keep room 0 fresh at t=200, let room 1 expire (>120s since t=100)
        now[0] = 200.0
        mgr.get_program_playlist(0)  # touches room 0 last_accessed=200
        now[0] = 225.0  # room 1 idle for 125s, room 0 idle for 25s
        reaped = await mgr.reap_idle_rooms()
        assert reaped == [1]
        assert mgr.is_room_enabled(0) is True
        assert mgr.is_room_enabled(1) is False

        # Now room 2 can be enabled
        mgr.enable_room(2)
        assert mgr.is_room_enabled(2) is True
        await mgr.shutdown()

    asyncio.run(_run())


def test_capture_preview_jpeg_caching_and_mocked_ffmpeg(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _run() -> None:
        now = [10.0]
        spawn_calls = [0]

        class _FakeProc:
            returncode = 0

            async def communicate(self):
                return (b"\xff\xd8\xff\xe0FAKEJPEG", b"")

        async def _fake_exec(*_args, **_kwargs):
            spawn_calls[0] += 1
            return _FakeProc()

        monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)

        mgr = ProgramMixerManager(
            work_dir=tmp_path,
            ffmpeg_path="ffmpeg",
            preview_cache_ttl_seconds=2.0,
            dns_resolver=lambda _: ["93.184.216.34"],
            clock=lambda: now[0],
        )
        mgr.enable_room(0)
        await mgr.preload_deck(0, "A", "https://cdn.example.com/live.m3u8")

        b1 = await mgr.capture_preview_jpeg(0, "A")
        assert b1.startswith(b"\xff\xd8\xff")
        assert spawn_calls[0] == 1

        # Cached within 2.0s TTL
        now[0] = 11.5
        b2 = await mgr.capture_preview_jpeg(0, "A")
        assert b2 == b1
        assert spawn_calls[0] == 1

        # Expired after 2.0s TTL -> refreshes
        now[0] = 12.5
        b3 = await mgr.capture_preview_jpeg(0, "A")
        assert b3 == b1
        assert spawn_calls[0] == 2

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# 4. FastAPI Endpoints: /show, /transport, /mixer, /preview.jpg, /pfl, /program.m3u8, 302 Redirect & Prewarm
# ---------------------------------------------------------------------------


def test_show_transport_and_auto_prewarm_endpoints(tmp_path: Path) -> None:
    app, resolver, _mixer = _make_app(tmp_path)
    with TestClient(app) as client:
        runtime = app.state.runtime
        sse_q = runtime.subscribe_room_events(0, "127.0.0.1")
        try:
            # Lock room 0 with PIN
            assert client.post("/api/v1/rooms/0/pin", json={"pin": "2468"}).status_code == 200

            # Unauthorized /show & /transport rejected
            assert client.post("/api/v1/rooms/0/show", json={"blackoutActive": True}).status_code == 403
            assert client.post("/api/v1/rooms/0/transport", json={"action": "pause"}).status_code == 403

            # Authorized /show updates cueSeq, clamps values & broadcasts SSE "show"
            r_show = client.post(
                "/api/v1/rooms/0/show",
                json={
                    "pin": "2468",
                    "activeCueName": "Main Drop",
                    "fadeSeconds": 3.0,
                    "lightIntensity": 1.6,
                    "lightSpeed": 2.0,
                    "showBpm": 140.0,
                    "fixtureMask": 21,
                    "blackoutActive": False,
                    "curtainActive": False,
                    "screenBrightness": 0.85,
                    "audioDucking": True,
                    "countdownTitle": "Headliner",
                    "countdownSeconds": 300.0,
                },
            )
            assert r_show.status_code == 200
            d_show = r_show.json()
            assert d_show["cueSeq"] == 1
            assert d_show["activeCueName"] == "Main Drop"
            assert d_show["showBpm"] == 140.0
            assert d_show["audioDucking"] is True
            _validator("room_state").validate(d_show["state"])

            ev_pin = sse_q.get_nowait()
            assert ev_pin is not None and ev_pin["event"] == "state"
            ev_show = sse_q.get_nowait()
            assert ev_show is not None
            assert ev_show["event"] == "show"

            # Enqueue 2 items (2nd with playNow=True) -> schedules async prewarm on nextSlot
            r_e1 = client.post(
                "/api/v1/rooms/0/enqueue",
                json={"url": "https://example.com/watch/one", "title": "Track 1", "pin": "2468"},
            )
            assert r_e1.status_code == 201
            r_e2 = client.post(
                "/api/v1/rooms/0/enqueue",
                json={
                    "url": "https://example.com/watch/two",
                    "title": "Track 2",
                    "pin": "2468",
                    "playNow": True,
                },
            )
            assert r_e2.status_code == 201
            r_e3 = client.post(
                "/api/v1/rooms/0/enqueue",
                json={"url": "https://example.com/watch/three", "title": "Track 3", "pin": "2468"},
            )
            assert r_e3.status_code == 201

            st = client.get("/api/v1/rooms/0/state.json").json()
            assert st["nextSlot"] == r_e2.json()["slot"]
            assert st["nextTitle"] == "Track 2"

            # Let background prewarm tasks execute on the portal event loop
            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline and not any("two" in c[0] for c in resolver.calls):
                time.sleep(0.02)
            assert any("two" in c[0] for c in resolver.calls)

            # /transport pause -> skip (skip shifts playback -> prewarms Track 3 as new nextSlot)
            r_pause = client.post(
                "/api/v1/rooms/0/transport",
                json={"action": "pause", "pin": "2468"},
            )
            assert r_pause.status_code == 200
            assert r_pause.json()["playbackTransport"] == "paused"

            r_skip = client.post(
                "/api/v1/rooms/0/transport",
                json={"action": "skip", "pin": "2468"},
            )
            assert r_skip.status_code == 200
            assert r_skip.json()["skippedSeq"] == r_e1.json()["seq"]

            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline and not any("three" in c[0] for c in resolver.calls):
                time.sleep(0.02)
            assert any("three" in c[0] for c in resolver.calls)
        finally:
            runtime.unsubscribe_room_events(0, "127.0.0.1", sse_q)


def test_mixer_endpoints_preview_pfl_program_hls_and_slot_redirect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _FakeProc:
        returncode = 0

        async def communicate(self):
            return (b"\xff\xd8\xff\xe0PREVIEWJPEG", b"")

    async def _fake_exec(*_args, **_kwargs):
        return _FakeProc()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)

    mixer = ProgramMixerManager(
        work_dir=tmp_path / "mixer_work",
        max_rooms=1,
        dns_resolver=lambda _: ["93.184.216.34"],
        ffprobe_path=None,
        ffmpeg_path="ffmpeg",
        probe_fn=lambda _u, _s: _async_return(
            MediaProbeResult(
                container="hls",
                video_codec="h264",
                video_profile="High",
                pix_fmt="yuv420p",
                width=1920,
                height=1080,
                audio_codec="aac",
                audio_channels=2,
                duration=0.0,
            )
        ),
    )
    app, _resolver, _mixer = _make_app(
        tmp_path,
        settings=ServerSettings(enableProgramMixer=True, maxProgramMixerRooms=1),
        program_mixer=mixer,
    )
    with TestClient(app) as client:
        client.post("/api/v1/rooms/0/pin", json={"pin": "7777"})

        # Enqueue a slot so /rooms/0/s/0 & /rooms/0/pc/0 & /dyn/pc/{dynSlot} exist
        enq = client.post(
            "/api/v1/rooms/0/enqueue",
            json={"url": "https://example.com/watch/vod1", "title": "VOD 1", "pin": "7777"},
        )
        assert enq.status_code == 201
        dyn_slot = enq.json()["dynSlot"]

        # Without mixer enabled: /s/0 resolves normally (302 to CDN resolved URL)
        r_slot_off = client.get("/api/v1/rooms/0/s/0", follow_redirects=False)
        assert r_slot_off.status_code == 302
        assert "cdn.example.com" in r_slot_off.headers["location"]

        # Enable mixer in room 0 (PIN protected)
        assert client.post("/api/v1/rooms/0/mixer", json={"action": "enable"}).status_code == 403
        r_en = client.post("/api/v1/rooms/0/mixer", json={"action": "enable", "pin": "7777"})
        assert r_en.status_code == 200
        assert r_en.json()["mixer"]["enabled"] is True
        assert r_en.json()["programUrl"].endswith("/api/v1/rooms/0/program.m3u8")

        # Max rooms = 1 -> room 1 returns 503
        r_cap = client.post("/api/v1/rooms/1/mixer", json={"action": "enable"})
        assert r_cap.status_code == 503

        # Preload Deck A & B
        r_pa = client.post(
            "/api/v1/rooms/0/mixer",
            json={
                "action": "preload",
                "deck": "A",
                "url": "https://example.com/watch/dj1",
                "title": "DJ 1",
                "pin": "7777",
            },
        )
        assert r_pa.status_code == 200
        assert r_pa.json()["mixer"]["deckA"]["status"] == "ready"
        assert r_pa.json()["mixer"]["deckA"]["resolution"] == "1920x1080"

        r_pb = client.post(
            "/api/v1/rooms/0/mixer",
            json={
                "action": "preload",
                "deck": "B",
                "url": "https://example.com/watch/dj2",
                "title": "DJ 2",
                "pin": "7777",
            },
        )
        assert r_pb.status_code == 200
        assert r_pb.json()["mixer"]["deckB"]["status"] == "ready"

        # Preview JPEG auth + response
        assert client.get("/api/v1/rooms/0/mixer/preview.jpg?deck=A").status_code == 403
        r_prev = client.get(
            "/api/v1/rooms/0/mixer/preview.jpg?deck=A",
            headers={"X-VRVideo-Room-Pin": "7777"},
        )
        assert r_prev.status_code == 200
        assert r_prev.headers["content-type"] == "image/jpeg"
        assert r_prev.content.startswith(b"\xff\xd8\xff")

        # PFL auth + metadata + URL
        assert client.get("/api/v1/rooms/0/mixer/pfl/B").status_code == 403
        r_pfl = client.get("/api/v1/rooms/0/mixer/pfl/B?pin=7777")
        assert r_pfl.status_code == 200
        assert "cdn.example.com" in r_pfl.json()["pflUrl"]
        assert r_pfl.json()["videoCodec"] == "h264"

        # Transition to B & manual mix
        r_tr = client.post(
            "/api/v1/rooms/0/mixer",
            json={
                "action": "transition",
                "targetDeck": "B",
                "style": "crossfade",
                "duration": 2.0,
                "pin": "7777",
            },
        )
        assert r_tr.status_code == 200
        assert r_tr.json()["mixer"]["activeDeck"] == "B"

        r_mix = client.post(
            "/api/v1/rooms/0/mixer",
            json={
                "action": "mix",
                "mixMode": "pip_br",
                "mixRatio": 0.5,
                "afv": False,
                "audioGainA": 1.1,
                "audioGainB": 0.6,
                "micDucking": True,
                "pin": "7777",
            },
        )
        assert r_mix.status_code == 200
        assert r_mix.json()["mixer"]["mixMode"] == "pip_br"
        assert r_mix.json()["mixer"]["afv"] is False
        assert r_mix.json()["mixer"]["micDucking"] is True

        # Write synthetic program HLS playlist & segment -> test rewriting + serving + traversal guard
        rdir = mixer.room_dir(0)
        (rdir / "seg_000000.ts").write_bytes(b"PROGRAM_TS_BYTES")
        (rdir / "index.m3u8").write_text(
            "#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-MEDIA-SEQUENCE:0\n#EXTINF:2.0,\nseg_000000.ts\n",
            encoding="utf-8",
        )
        r_m3u8 = client.get("/api/v1/rooms/0/program.m3u8")
        assert r_m3u8.status_code == 200
        assert "application/vnd.apple.mpegurl" in r_m3u8.headers["content-type"]
        assert "http://testserver/api/v1/rooms/0/program/seg_000000.ts" in r_m3u8.text

        r_seg = client.get("/api/v1/rooms/0/program/seg_000000.ts")
        assert r_seg.status_code == 200
        assert r_seg.headers["content-type"] == "video/mp2t"
        assert r_seg.content == b"PROGRAM_TS_BYTES"

        assert client.get("/api/v1/rooms/0/program/..%2Fsecret.ts").status_code == 404
        assert client.get("/api/v1/rooms/0/program/bad_seg.ts").status_code == 404

        # Seamless 302 redirect on /rooms/0/s/0, /rooms/0/pc/0, and /dyn/pc/{dynSlot}
        for url in (
            "/api/v1/rooms/0/s/0",
            "/api/v1/rooms/0/pc/0",
            f"/api/v1/dyn/pc/{dyn_slot}",
        ):
            redir = client.get(url, follow_redirects=False)
            assert redir.status_code == 302
            assert redir.headers["location"].endswith("/api/v1/rooms/0/program.m3u8")
            assert redir.headers.get("x-vrvideo-program-mixer") == "1"

        # Disable mixer
        r_dis = client.post("/api/v1/rooms/0/mixer", json={"action": "disable", "pin": "7777"})
        assert r_dis.status_code == 200
        assert r_dis.json()["mixer"]["enabled"] is False
        assert client.get("/api/v1/rooms/0/state.json").json()["programMixerEnabled"] is False


def test_mixer_disabled_require_pin_rate_limit_and_sse_broadcast(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _FakeProc:
        returncode = 0

        async def communicate(self):
            return (b"\xff\xd8\xff\xe0JPEG", b"")

    async def _fake_exec(*_args, **_kwargs):
        return _FakeProc()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)

    # 1. Server-wide disableProgramMixer=False -> 403
    app_off, _r1, _m1 = _make_app(
        tmp_path / "off",
        settings=ServerSettings(enableProgramMixer=False),
    )
    with TestClient(app_off) as c_off:
        assert c_off.post("/api/v1/rooms/0/mixer", json={"action": "enable"}).status_code == 403
        assert c_off.get("/api/v1/rooms/0/mixer/preview.jpg").status_code == 403
        assert c_off.get("/api/v1/rooms/0/mixer/pfl/A").status_code == 403
        assert c_off.get("/api/v1/rooms/0/program.m3u8").status_code == 403

    # 2. requirePinForHostControls=True on open room -> 403, plus SSE "mixer" + preview rate-limit
    mixer = ProgramMixerManager(
        work_dir=tmp_path / "pin_work",
        max_rooms=2,
        dns_resolver=lambda _: ["93.184.216.34"],
        ffprobe_path=None,
        ffmpeg_path="ffmpeg",
        probe_fn=lambda _u, _s: _async_return(
            MediaProbeResult(
                container="hls",
                video_codec="h264",
                video_profile="High",
                pix_fmt="yuv420p",
                width=1280,
                height=720,
                audio_codec="aac",
                audio_channels=2,
            )
        ),
    )
    app_pin, _r2, _m2 = _make_app(
        tmp_path / "pin",
        settings=ServerSettings(requirePinForHostControls=True),
        program_mixer=mixer,
    )
    with TestClient(app_pin) as c_pin:
        assert c_pin.post("/api/v1/rooms/0/mixer", json={"action": "enable"}).status_code == 403
        assert c_pin.post("/api/v1/rooms/0/show", json={"blackoutActive": True}).status_code == 403
        assert c_pin.post("/api/v1/rooms/0/transport", json={"action": "pause"}).status_code == 403

        # Set PIN -> now allowed + verify SSE "mixer" event + preview rate limit
        c_pin.post("/api/v1/rooms/0/pin", json={"pin": "4321"})
        rt = app_pin.state.runtime
        q = rt.subscribe_room_events(0, "127.0.0.1")
        try:
            assert c_pin.post("/api/v1/rooms/0/mixer", json={"action": "enable", "pin": "4321"}).status_code == 200
            ev1 = q.get_nowait()
            ev2 = q.get_nowait()
            assert {ev1["event"], ev2["event"]} == {"mixer", "state"}

            c_pin.post(
                "/api/v1/rooms/0/mixer",
                json={"action": "preload", "deck": "A", "url": "https://example.com/watch/a", "pin": "4321"},
            )
            rt.mixer_preview_limiter.max_requests = 2
            assert c_pin.get("/api/v1/rooms/0/mixer/preview.jpg?deck=A&pin=4321").status_code == 200
            assert c_pin.get("/api/v1/rooms/0/mixer/preview.jpg?deck=A&pin=4321").status_code == 200
            assert c_pin.get("/api/v1/rooms/0/mixer/preview.jpg?deck=A&pin=4321").status_code == 429
        finally:
            rt.unsubscribe_room_events(0, "127.0.0.1", q)
