from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.transcoder import (
    LIVE_RESTREAM_IDLE_TIMEOUT_SECONDS,
    SAFE_FFMPEG_LIVE_PROTOCOL_WHITELIST,
    MediaProbeResult,
    TranscodeBusyError,
    TranscodeError,
    TranscodeManager,
    build_jellyfin_hls_url,
    decide_jellyfin_mobile_strategy,
    is_mobile_compatible_probe,
    parse_ffprobe_json,
    select_jellyfin_audio_stream_index,
)


# ---------------------------------------------------------------------------
# Stage 1: Jellyfin native HLS & AudioStreamIndex tests (0% NS8 CPU)
# ---------------------------------------------------------------------------


def test_jellyfin_compatible_mp4_stays_direct_passthrough() -> None:
    media_source = {
        "Id": "ms1",
        "Container": "mp4",
        "MediaStreams": [
            {"Index": 0, "Type": "Video", "Codec": "h264", "Profile": "High", "PixelFormat": "yuv420p", "Height": 720},
            {"Index": 1, "Type": "Audio", "Codec": "aac", "Language": "deu", "IsDefault": True},
        ],
    }
    decision = decide_jellyfin_mobile_strategy(
        "https://media.public.example",
        "mov1",
        media_source,
        platform="android",
        preferred_audio_lang="auto",
        max_height=720,
    )
    assert decision.use_hls is False
    assert decision.hls_url is None
    assert decision.reason == "direct_passthrough"

    # Explicit preferred_audio_lang matching the already-default track also stays passthrough
    decision_same_lang = decide_jellyfin_mobile_strategy(
        "https://media.public.example",
        "mov1",
        media_source,
        platform="ios",
        preferred_audio_lang="deu",
        max_height=720,
    )
    assert decision_same_lang.use_hls is False


def test_jellyfin_hevc_mkv_dts_and_audio_language_build_native_hls_url() -> None:
    media_source = {
        "Id": "ms_hevc",
        "Container": "mkv",
        "MediaStreams": [
            {"Index": 0, "Type": "Video", "Codec": "hevc", "Profile": "Main 10", "PixelFormat": "yuv420p10le", "Height": 2160},
            {"Index": 1, "Type": "Audio", "Codec": "dts", "Language": "eng", "IsDefault": True},
            {"Index": 2, "Type": "Audio", "Codec": "ac3", "Language": "deu", "IsDefault": False},
        ],
    }

    # On Quest/Android -> native Jellyfin HLS with H264 + AAC + AudioStreamIndex=2
    decision_android = decide_jellyfin_mobile_strategy(
        "https://media.public.example",
        "mov4k",
        media_source,
        platform="android",
        preferred_audio_lang="deu",
        max_height=720,
        api_key="TOKEN_X",
    )
    assert decision_android.use_hls is True
    assert decision_android.audio_stream_index == 2
    assert decision_android.hls_url is not None
    assert "/Videos/mov4k/master.m3u8?" in decision_android.hls_url
    assert "VideoCodec=h264" in decision_android.hls_url
    assert "AudioCodec=aac" in decision_android.hls_url
    assert "AudioStreamIndex=2" in decision_android.hls_url
    assert "MaxHeight=720" in decision_android.hls_url

    # On PC with auto audio -> stays direct passthrough even for MKV/HEVC
    decision_pc_auto = decide_jellyfin_mobile_strategy(
        "https://media.public.example",
        "mov4k",
        media_source,
        platform="pc",
        preferred_audio_lang="auto",
    )
    assert decision_pc_auto.use_hls is False

    # On PC with explicit non-default language (deu -> index 2) -> uses Jellyfin HLS for track switch
    decision_pc_deu = decide_jellyfin_mobile_strategy(
        "https://media.public.example",
        "mov4k",
        media_source,
        platform="pc",
        preferred_audio_lang="deu",
    )
    assert decision_pc_deu.use_hls is True
    assert decision_pc_deu.audio_stream_index == 2


def test_select_jellyfin_audio_stream_index_aliases() -> None:
    streams = [
        {"Index": 1, "Type": "Audio", "Language": "eng", "IsDefault": True},
        {"Index": 2, "Type": "Audio", "Language": "ger", "IsDefault": False},
    ]
    assert select_jellyfin_audio_stream_index(streams, "deu") == (2, True)
    assert select_jellyfin_audio_stream_index(streams, "de") == (2, True)
    assert select_jellyfin_audio_stream_index(streams, "en") == (1, False)
    assert select_jellyfin_audio_stream_index(streams, "auto") == (None, False)
    url = build_jellyfin_hls_url("https://media.public.example/", "id1", audio_stream_index=2)
    assert url.startswith("https://media.public.example/Videos/id1/master.m3u8?")
    assert "AudioStreamIndex=2" in url


# ---------------------------------------------------------------------------
# Stage 2: ffprobe (6h cache) + bounded ffmpeg HLS transcoder tests
# ---------------------------------------------------------------------------


def test_probe_compatibility_checks_and_ffprobe_parsing() -> None:
    compat_json = {
        "format": {"format_name": "mov,mp4,m4a,3gp,3g2,mj2", "duration": "120.5"},
        "streams": [
            {"index": 0, "codec_type": "video", "codec_name": "h264", "profile": "Main", "pix_fmt": "yuv420p", "width": 1280, "height": 720},
            {"index": 1, "codec_type": "audio", "codec_name": "aac", "channels": 2, "tags": {"language": "eng"}, "disposition": {"default": 1}},
        ],
    }
    probe_ok = parse_ffprobe_json(compat_json)
    assert is_mobile_compatible_probe(probe_ok, max_height=720) is True

    hevc_mkv = MediaProbeResult(
        container="matroska,webm",
        video_codec="hevc",
        video_profile="Main 10",
        pix_fmt="yuv420p10le",
        width=1920,
        height=1080,
        audio_codec="ac3",
        audio_channels=6,
    )
    assert is_mobile_compatible_probe(hevc_mkv, max_height=720) is False


def test_opt_in_zero_cpu_passthrough_and_6h_probe_cache(tmp_path: Path) -> None:
    async def _run() -> None:
        now = [2000.0]
        probe_calls = {"count": 0}

        compat_payload = {
            "format": {"format_name": "mov,mp4,m4a,3gp,3g2,mj2", "duration": "60.0"},
            "streams": [
                {"index": 0, "codec_type": "video", "codec_name": "h264", "profile": "Main", "pix_fmt": "yuv420p", "width": 1280, "height": 720},
                {"index": 1, "codec_type": "audio", "codec_name": "aac", "channels": 2},
            ],
        }

        class FakeProbeProc:
            returncode = 0

            async def communicate(self):
                probe_calls["count"] += 1
                return json.dumps(compat_payload).encode("utf-8"), b""

            def kill(self) -> None:
                pass

            async def wait(self) -> int:
                return 0

        mgr = TranscodeManager(
            work_dir=tmp_path / "tc",
            dns_resolver=lambda _: ["93.184.216.34"],
            ffprobe_path="/usr/bin/ffprobe",
            ffmpeg_path="/usr/bin/ffmpeg",
            probe_cache_ttl_seconds=6 * 3600,
            clock=lambda: now[0],
        )

        with patch("asyncio.create_subprocess_exec", new=AsyncMock(side_effect=lambda *a, **kw: FakeProbeProc())):
            # Opt-in disabled -> zero ffprobe calls
            d_off = await mgr.evaluate_mobile_stream(
                "https://cdn.example.com/clip.mp4",
                platform="android",
                enable_mobile_transcode=False,
            )
            assert d_off.needs_transcode is False
            assert probe_calls["count"] == 0

            # Opt-in enabled on compatible H264/AAC MP4 -> 0% CPU passthrough
            d_ok = await mgr.evaluate_mobile_stream(
                "https://cdn.example.com/clip.mp4",
                platform="android",
                enable_mobile_transcode=True,
            )
            assert d_ok.needs_transcode is False
            assert d_ok.reason == "compatible_passthrough"
            assert probe_calls["count"] == 1

            # Cached within 6h
            await mgr.evaluate_mobile_stream(
                "https://cdn.example.com/clip.mp4",
                platform="ios",
                enable_mobile_transcode=True,
            )
            assert probe_calls["count"] == 1

            # Expired after 6h
            now[0] += 6 * 3600 + 5
            await mgr.evaluate_mobile_stream(
                "https://cdn.example.com/clip.mp4",
                platform="android",
                enable_mobile_transcode=True,
            )
            assert probe_calls["count"] == 2

    asyncio.run(_run())


def test_ffmpeg_command_builder_concurrency_semaphore_and_shutdown(tmp_path: Path) -> None:
    async def _run() -> None:
        mgr = TranscodeManager(
            work_dir=tmp_path / "tc",
            max_concurrent_transcodes=1,
            dns_resolver=lambda _: ["93.184.216.34"],
            ffmpeg_path="/usr/bin/ffmpeg",
            ffprobe_path="/usr/bin/ffprobe",
        )

        # Verify exact ffmpeg HLS flags
        cmd = mgr.build_ffmpeg_hls_command(
            "https://cdn.example.com/movie.mkv",
            tmp_path / "out",
            target_height=720,
            audio_stream_index=2,
        )
        assert "libx264" in cmd
        assert "main" in cmd
        assert "scale=-2:720" in cmd
        assert "aac" in cmd
        assert "128k" in cmd
        assert "-map" in cmd and "0:2" in cmd

        # SSRF blocked cleanly
        with pytest.raises(TranscodeError) as exc_ssrf:
            await mgr.ensure_hls_job("http://127.0.0.1/private.mkv")
        assert exc_ssrf.value.status_code == 400

        # Mock long-running ffmpeg job writing index.m3u8 and holding Semaphore(1)
        killed_flag = {"killed": False}

        class HangingFfmpegProc:
            def __init__(self, playlist: Path) -> None:
                self.returncode: int | None = None
                self._playlist = playlist
                self._done = asyncio.Event()

            async def communicate(self):
                self._playlist.write_text("#EXTM3U\n#EXT-X-TARGETDURATION:4\n", encoding="utf-8")
                await self._done.wait()
                return b"", b""

            def kill(self) -> None:
                killed_flag["killed"] = True
                self.returncode = -9
                self._done.set()

            async def wait(self) -> int:
                return self.returncode if self.returncode is not None else -9

        async def fake_spawn(*args, **kwargs):
            playlist = Path(args[-1])
            return HangingFfmpegProc(playlist)

        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            job1 = await mgr.ensure_hls_job(
                "https://cdn.example.com/one.mkv",
                wait_for_playlist_seconds=2.0,
                acquire_timeout_seconds=0.1,
            )
            assert job1.playlist_path.exists()

            # Second distinct job must fail cleanly with TranscodeBusyError (503) because Semaphore(1) is full
            with pytest.raises(TranscodeBusyError) as exc_busy:
                await mgr.ensure_hls_job(
                    "https://cdn.example.com/two.mkv",
                    wait_for_playlist_seconds=2.0,
                    acquire_timeout_seconds=0.1,
                )
            assert exc_busy.value.status_code == 503

            # Shutdown terminates running subprocess cleanly
            await mgr.shutdown()
            assert killed_flag["killed"] is True

    asyncio.run(_run())


def test_tmp_lru_disk_cap_and_anti_path_traversal(tmp_path: Path) -> None:
    work = tmp_path / "tc"
    work.mkdir()

    # Cap = 1 MB; create 3 directories of 512 KB each (1.5 MB total)
    mgr = TranscodeManager(work_dir=work, max_disk_bytes=1024 * 1024)

    for idx, key in enumerate(["a" * 24, "b" * 24, "c" * 24]):
        d = work / key
        d.mkdir()
        (d / "index.m3u8").write_text("#EXTM3U\n", encoding="utf-8")
        seg = d / "seg_00001.ts"
        seg.write_bytes(b"\x00" * (512 * 1024))
        # Set deterministic mtimes so 'a'*24 is oldest and 'c'*24 is newest
        mtime = 1_700_000_000 + idx * 100
        import os

        os.utime(d, (mtime, mtime))

    deleted = mgr.enforce_disk_cap()
    assert ("a" * 24) in deleted
    assert not (work / ("a" * 24)).exists()
    assert mgr.total_disk_bytes() <= 1024 * 1024

    # Safe HLS file lookup allows only valid job_key and index.m3u8 / seg_XXXXX.ts
    assert mgr.get_hls_file("c" * 24, "index.m3u8") == (work / ("c" * 24) / "index.m3u8").resolve()
    assert mgr.get_hls_file("c" * 24, "seg_00001.ts") == (work / ("c" * 24) / "seg_00001.ts").resolve()
    assert mgr.get_hls_file("../etc", "index.m3u8") is None
    assert mgr.get_hls_file("c" * 24, "../secret.txt") is None
    assert mgr.get_hls_file("c" * 24, "evil.sh") is None


def test_verifier_14_protocol_whitelist_inflight_dedupe_and_runtime_cap(tmp_path: Path) -> None:
    async def _run() -> None:
        mgr = TranscodeManager(
            work_dir=tmp_path / "tc",
            max_concurrent_transcodes=2,
            max_job_runtime_seconds=0.25,
            dns_resolver=lambda _: ["93.184.216.34"],
            ffmpeg_path="/usr/bin/ffmpeg",
            ffprobe_path="/usr/bin/ffprobe",
        )

        # Protocol whitelist and rw_timeout must precede -i
        cmd = mgr.build_ffmpeg_hls_command("https://cdn.example.com/a.mkv", tmp_path / "out")
        wl_idx = cmd.index("-protocol_whitelist")
        i_idx = cmd.index("-i")
        assert wl_idx < i_idx
        assert cmd[wl_idx + 1] == "http,https,tcp,tls,crypto"
        rw_idx = cmd.index("-rw_timeout")
        assert rw_idx < i_idx

        spawn_count = 0
        killed_by_cap = asyncio.Event()

        class SlowFfmpegProc:
            def __init__(self, playlist: Path) -> None:
                self.returncode: int | None = None
                self._playlist = playlist
                self._stop = asyncio.Event()

            async def communicate(self):
                await asyncio.sleep(0.05)
                self._playlist.write_text("#EXTM3U\n#EXT-X-TARGETDURATION:4\n", encoding="utf-8")
                await self._stop.wait()
                return b"", b""

            def kill(self) -> None:
                self.returncode = -9
                self._stop.set()
                killed_by_cap.set()

            async def wait(self) -> int:
                return -9

        async def fake_spawn(*args, **kwargs):
            nonlocal spawn_count
            spawn_count += 1
            return SlowFfmpegProc(Path(args[-1]))

        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            # 3 concurrent requests for the SAME URL must deduplicate into ONE ffmpeg spawn
            j1, j2, j3 = await asyncio.gather(
                mgr.ensure_hls_job("https://cdn.example.com/same.mkv", wait_for_playlist_seconds=2.0),
                mgr.ensure_hls_job("https://cdn.example.com/same.mkv", wait_for_playlist_seconds=2.0),
                mgr.ensure_hls_job("https://cdn.example.com/same.mkv", wait_for_playlist_seconds=2.0),
            )
            assert spawn_count == 1
            assert j1.job_key == j2.job_key == j3.job_key

            # Runtime cap (0.25s) must kill infinite ffmpeg stream and release semaphore
            await asyncio.wait_for(killed_by_cap.wait(), timeout=2.0)
            await asyncio.sleep(0.05)
            assert not mgr._active_procs

    asyncio.run(_run())


def test_build_live_restream_hls_command_smart_copy_vs_transcode_and_rtsp_tcp(tmp_path: Path) -> None:
    assert (
        SAFE_FFMPEG_LIVE_PROTOCOL_WHITELIST
        == "http,https,rtmp,rtmps,rtmpt,rtmpts,rtsp,rtsps,srt,mms,mmsh,rtp,udp,tcp,tls,crypto"
    )
    assert LIVE_RESTREAM_IDLE_TIMEOUT_SECONDS == 90.0

    mgr = TranscodeManager(
        work_dir=tmp_path / "tc",
        ffmpeg_path="/usr/bin/ffmpeg",
        ffprobe_path="/usr/bin/ffprobe",
    )

    h264_aac = MediaProbeResult(
        container="rtsp",
        video_codec="h264",
        video_profile="Main",
        pix_fmt="yuv420p",
        width=1280,
        height=720,
        audio_codec="aac",
        audio_channels=2,
        duration=0.0,
    )
    cmd_rtsp_copy = mgr.build_live_restream_hls_command(
        "rtsp://cam.example.com:554/live",
        tmp_path / "out1",
        probe=h264_aac,
    )
    assert cmd_rtsp_copy[cmd_rtsp_copy.index("-protocol_whitelist") + 1] == SAFE_FFMPEG_LIVE_PROTOCOL_WHITELIST
    assert "-rtsp_transport" in cmd_rtsp_copy
    assert cmd_rtsp_copy[cmd_rtsp_copy.index("-rtsp_transport") + 1] == "tcp"
    assert cmd_rtsp_copy.index("-rtsp_transport") < cmd_rtsp_copy.index("-i")
    assert cmd_rtsp_copy[cmd_rtsp_copy.index("-c:v") + 1] == "copy"
    assert cmd_rtsp_copy[cmd_rtsp_copy.index("-c:a") + 1] == "copy"
    assert cmd_rtsp_copy[cmd_rtsp_copy.index("-hls_time") + 1] == "2"
    assert cmd_rtsp_copy[cmd_rtsp_copy.index("-hls_list_size") + 1] == "6"
    assert (
        cmd_rtsp_copy[cmd_rtsp_copy.index("-hls_flags") + 1]
        == "delete_segments+append_list+independent_segments+omit_endlist"
    )

    hevc_ac3 = MediaProbeResult(
        container="flv",
        video_codec="hevc",
        video_profile="Main",
        pix_fmt="yuv420p",
        width=1920,
        height=1080,
        audio_codec="ac3",
        audio_channels=6,
        duration=0.0,
    )
    cmd_rtmp_trans = mgr.build_live_restream_hls_command(
        "rtmp://ingest.example.com/live/stream",
        tmp_path / "out2",
        probe=hevc_ac3,
        target_height=720,
    )
    assert "-rtsp_transport" not in cmd_rtmp_trans
    assert cmd_rtmp_trans[cmd_rtmp_trans.index("-c:v") + 1] == "libx264"
    assert cmd_rtmp_trans[cmd_rtmp_trans.index("-c:a") + 1] == "aac"
    assert cmd_rtmp_trans[cmd_rtmp_trans.index("-ar") + 1] == "48000"
    assert "aresample=async=1:first_pts=0" in cmd_rtmp_trans[cmd_rtmp_trans.index("-af") + 1]
    assert cmd_rtmp_trans[cmd_rtmp_trans.index("-avoid_negative_ts") + 1] == "make_zero"
    assert cmd_rtmp_trans[cmd_rtmp_trans.index("-max_interleave_delta") + 1] == "0"

    # Mobile VOD HLS transcode and video Audio-DSP also enforce A/V timestamp alignment
    cmd_vod_hls = mgr.build_ffmpeg_hls_command("https://cdn.example.com/movie.mkv", tmp_path / "out_vod")
    assert "+genpts" in cmd_vod_hls
    assert "-user_agent" in cmd_vod_hls
    assert cmd_vod_hls[cmd_vod_hls.index("-user_agent") + 1].startswith("Mozilla/5.0 ")
    assert "-tls_verify" in cmd_vod_hls and cmd_vod_hls[cmd_vod_hls.index("-tls_verify") + 1] == "0"
    assert cmd_vod_hls.index("-tls_verify") < cmd_vod_hls.index("-i")
    cmd_http_vod = mgr.build_ffmpeg_hls_command("http://cdn.example.com/movie.mkv", tmp_path / "out_http")
    assert "-tls_verify" not in cmd_http_vod
    assert "aresample=async=1:first_pts=0" in cmd_vod_hls[cmd_vod_hls.index("-af") + 1]
    assert cmd_vod_hls[cmd_vod_hls.index("-avoid_negative_ts") + 1] == "make_zero"

    cmd_dsp = mgr.build_audio_dsp_hls_command(
        "https://cdn.example.com/movie.mp4",
        tmp_path / "out_dsp",
        normalize_audio=True,
        is_video=True,
    )
    assert "aresample=async=1:first_pts=0" in cmd_dsp[cmd_dsp.index("-af") + 1]
    assert cmd_dsp[cmd_dsp.index("-avoid_negative_ts") + 1] == "make_zero"

    # Finite .ts VOD -> standard VOD HLS (-hls_list_size 0, no rolling omit_endlist)
    ts_vod = MediaProbeResult(
        container="mpegts",
        video_codec="h264",
        video_profile="High",
        pix_fmt="yuv420p",
        width=1280,
        height=720,
        audio_codec="mp3",
        audio_channels=2,
        duration=125.0,
    )
    cmd_ts_vod = mgr.build_live_restream_hls_command(
        "https://cdn.example.com/video/movie.ts",
        tmp_path / "out3",
        probe=ts_vod,
        is_vod=True,
    )
    assert "-rtsp_transport" not in cmd_ts_vod
    assert cmd_ts_vod[cmd_ts_vod.index("-c:v") + 1] == "copy"
    assert cmd_ts_vod[cmd_ts_vod.index("-c:a") + 1] == "copy"
    assert cmd_ts_vod[cmd_ts_vod.index("-hls_list_size") + 1] == "0"
    assert "-hls_flags" not in cmd_ts_vod


def test_ensure_live_restream_job_ts_vod_vs_live_and_idle_reaper(tmp_path: Path) -> None:
    async def _run() -> None:
        now = [1000.0]
        spawned_cmds: list[tuple[str, ...]] = []

        class FakeProc:
            def __init__(self, playlist: Path | None, stdout_bytes: bytes = b"") -> None:
                self.returncode: int | None = None if playlist else 0
                self._playlist = playlist
                self._stdout = stdout_bytes
                self._done = asyncio.Event()
                self.terminated = False

            async def communicate(self):
                if self._playlist is None:
                    return self._stdout, b""
                self._playlist.write_text("#EXTM3U\n#EXT-X-TARGETDURATION:2\n", encoding="utf-8")
                await self._done.wait()
                return b"", b""

            def terminate(self) -> None:
                self.terminated = True
                self.returncode = -15
                self._done.set()

            def kill(self) -> None:
                self.terminated = True
                self.returncode = -9
                self._done.set()

            async def wait(self) -> int:
                return self.returncode if self.returncode is not None else -9

        def make_probe_json(duration: str) -> bytes:
            return json.dumps(
                {
                    "format": {"format_name": "mpegts", "duration": duration},
                    "streams": [
                        {"index": 0, "codec_type": "video", "codec_name": "h264", "pix_fmt": "yuv420p", "height": 720},
                        {"index": 1, "codec_type": "audio", "codec_name": "aac", "channels": 2},
                    ],
                }
            ).encode("utf-8")

        async def fake_spawn(*args, **kwargs):
            spawned_cmds.append(args)
            if "ffprobe" in args[0]:
                url = args[-1]
                dur = "180.0" if "vod.ts" in url else "0"
                return FakeProc(None, make_probe_json(dur))
            return FakeProc(Path(args[-1]))

        mgr = TranscodeManager(
            work_dir=tmp_path / "tc",
            max_concurrent_transcodes=2,
            dns_resolver=lambda _: ["93.184.216.34"],
            ffprobe_path="/usr/bin/ffprobe",
            ffmpeg_path="/usr/bin/ffmpeg",
            live_idle_timeout_seconds=90.0,
            clock=lambda: now[0],
        )

        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            vod_job = await mgr.ensure_live_restream_job(
                "https://cdn.example.com/vod.ts",
                wait_for_playlist_seconds=2.0,
            )
            assert vod_job.is_live is False

            live_job = await mgr.ensure_live_restream_job(
                "rtsp://cam.example.com/live",
                wait_for_playlist_seconds=2.0,
            )
            assert live_job.is_live is True
            assert live_job.job_key in mgr._active_procs

            # Advance clock beyond 90s idle timeout -> _reap_idle_live_restreams stops only the live job
            now[0] += 95.0
            reaped = await mgr._reap_idle_live_restreams()
            assert reaped == [live_job.job_key]
            assert live_job.job_key not in mgr._active_procs
            assert live_job.job_key not in mgr._jobs
            assert not live_job.output_dir.exists()
            assert vod_job.job_key in mgr._jobs

            await mgr.shutdown()

    asyncio.run(_run())
