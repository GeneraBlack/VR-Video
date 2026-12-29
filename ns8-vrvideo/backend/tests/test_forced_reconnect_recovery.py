from __future__ import annotations

import asyncio
import os
import re
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from app.hls_proxy import HlsProxyStore, select_matching_hls_variant_url
from app.main import _parse_egress_ip_response, create_app
from app.media_cache import LiveAudioFanoutHub
from app.models import PlaylistEntrySource, PlaylistSourceConfig, ServerSettings
from app.program_mixer import ProgramMixerManager
from app.resolver import MediaResolver, ResolvedStream
from app.store import StateStore
from app.transcoder import TranscodeManager
from app.updater import YtdlpUpdater


def test_parse_egress_ip_response_handles_trace_and_plain_text() -> None:
    assert _parse_egress_ip_response("fl=29f123\nh=1.1.1.1\nip=203.0.113.42\nts=12345\n") == "203.0.113.42"
    assert _parse_egress_ip_response("198.51.100.7\n") == "198.51.100.7"
    assert _parse_egress_ip_response("2001:db8::42\n") == "2001:db8::42"
    assert _parse_egress_ip_response("<html>error</html>") == ""
    assert _parse_egress_ip_response("") == ""


def test_hls_root_playlist_self_heals_in_place_after_wan_ip_403(tmp_path: Path) -> None:
    """When WAN IP changes and an IP-bound HLS manifest returns 403, the SAME proxy token self-heals in-place."""
    data_dir = tmp_path / "state_hls_heal"
    ytdlp_dir = tmp_path / "ytdlp_hls_heal"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    source_url = "https://www.youtube.com/watch?v=liveheal001"
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="live",
                title="Live",
                entries=[PlaylistEntrySource(url=source_url, title="Live Stream", mediaType="live")],
            )
        ]
    )

    state = {"ip_gen": 1, "resolves": 0}
    old_manifest = "https://manifest.googlevideo.com/api/manifest/hls_playlist/ip/1.1.1.1/index.m3u8"
    new_manifest = "https://manifest.googlevideo.com/api/manifest/hls_playlist/ip/2.2.2.2/index.m3u8"

    def handler(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        if u == old_manifest:
            if state["ip_gen"] == 1:
                return httpx.Response(
                    200,
                    text="#EXTM3U\n#EXT-X-TARGETDURATION:2\n#EXTINF:2.0,\nhttps://rr1.googlevideo.com/old_seg.ts\n",
                    headers={"Content-Type": "application/vnd.apple.mpegurl"},
                )
            # After forced reconnect, old IP-bound manifest rejects with 403 Forbidden!
            return httpx.Response(403, text="Forbidden: IP mismatch")
        if u == new_manifest:
            return httpx.Response(
                200,
                text="#EXTM3U\n#EXT-X-TARGETDURATION:2\n#EXTINF:2.0,\nhttps://rr2.googlevideo.com/new_seg.ts\n",
                headers={"Content-Type": "application/vnd.apple.mpegurl"},
            )
        if u == "https://rr2.googlevideo.com/new_seg.ts":
            return httpx.Response(200, content=b"FRESH_NEW_IP_SEG", headers={"Content-Type": "video/mp2t"})
        return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)

    async def _fake_resolve(url: str, platform: str, settings: ServerSettings, **kwargs) -> ResolvedStream:
        state["resolves"] += 1
        target = old_manifest if state["ip_gen"] == 1 else new_manifest
        return ResolvedStream(
            stream_url=target,
            media_type="live",
            title="Live Stream",
            content_type="application/vnd.apple.mpegurl",
            http_headers={},
            is_live=True,
            expires_at=time.monotonic() + 900.0,
            from_cache=False,
        )

    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )
    app.state.runtime.hls_retry_delay_seconds = 0.0
    traefik = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net"}

    with patch.object(resolver, "resolve_stream", side_effect=_fake_resolve):
        with TestClient(app, client=("10.88.0.1", 40000)) as client:
            r0 = client.get("/api/v1/m/pc/0", headers=traefik, follow_redirects=False)
            assert r0.status_code == 302
            m3u8_path = r0.headers["location"].replace("https://vrvideo.bls-isp.net", "")

            r1 = client.get(m3u8_path, headers=traefik)
            assert r1.status_code == 200
            assert state["resolves"] == 1

            # Simulate forced reconnect (WAN IP changes) and expire micro-cache
            state["ip_gen"] = 2
            for cached in app.state.runtime.hls_ram_cache._entries.values():
                cached.expires_at -= 5.0

            # Client requests the EXACT SAME /api/v1/hls/{token}.m3u8 -> 403 triggers in-place self-heal!
            r2 = client.get(m3u8_path, headers=traefik)
            assert r2.status_code == 200
            assert state["resolves"] == 2
            assert app.state.runtime._hls_self_heal_count == 1

            seg_m = re.search(r"https://vrvideo\.bls-isp\.net(/api/v1/hls/[A-Za-z0-9_-]+\.ts)", r2.text)
            assert seg_m is not None
            r_seg = client.get(seg_m.group(1), headers=traefik)
            assert r_seg.status_code == 200
            assert r_seg.content == b"FRESH_NEW_IP_SEG"

            # Health exposes hlsSelfHealCount
            health = client.get("/api/v1/health").json()
            assert health["hlsSelfHealCount"] == 1


def test_hls_child_variant_playlist_self_heals_mid_stream_and_segment_403_invalidates_parent(
    tmp_path: Path,
) -> None:
    """Mid-stream AVPro polling a child 720p variant playlist heals transparently across master -> 720p variant."""
    data_dir = tmp_path / "state_hls_child"
    ytdlp_dir = tmp_path / "ytdlp_hls_child"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    source_url = "https://www.zdf.de/sender/zdf/zdf-live-beitrag-100.html"
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="tv",
                title="TV",
                entries=[PlaylistEntrySource(url=source_url, title="ZDF Live", mediaType="live")],
            )
        ]
    )

    state = {"ip_gen": 1, "resolves": 0}
    old_master = "https://zdf-old.akamaized.net/hls/live/master.m3u8"
    old_720 = "https://zdf-old.akamaized.net/hls/live/720p.m3u8"
    old_seg = "https://zdf-old.akamaized.net/hls/live/seg_old.ts"
    new_master = "https://zdf-new.akamaized.net/hls/live/master.m3u8"
    new_720 = "https://zdf-new.akamaized.net/hls/live/720p.m3u8"
    new_seg = "https://zdf-new.akamaized.net/hls/live/seg_new.ts"

    master_body = (
        "#EXTM3U\n"
        "#EXT-X-STREAM-INF:BANDWIDTH=1500000,RESOLUTION=854x480\n"
        "480p.m3u8\n"
        "#EXT-X-STREAM-INF:BANDWIDTH=3500000,RESOLUTION=1280x720\n"
        "720p.m3u8\n"
    )

    def handler(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        if u == old_master:
            return httpx.Response(200, text=master_body, headers={"Content-Type": "application/vnd.apple.mpegurl"})
        if u == old_720:
            if state["ip_gen"] == 1:
                return httpx.Response(
                    200,
                    text="#EXTM3U\n#EXT-X-TARGETDURATION:2\n#EXTINF:2.0,\nseg_old.ts\n",
                    headers={"Content-Type": "application/vnd.apple.mpegurl"},
                )
            return httpx.Response(403, text="Forbidden old IP")
        if u == old_seg:
            return httpx.Response(403, text="Forbidden old segment IP")
        if u == new_master:
            return httpx.Response(200, text=master_body, headers={"Content-Type": "application/vnd.apple.mpegurl"})
        if u == new_720:
            return httpx.Response(
                200,
                text="#EXTM3U\n#EXT-X-TARGETDURATION:2\n#EXTINF:2.0,\nseg_new.ts\n",
                headers={"Content-Type": "application/vnd.apple.mpegurl"},
            )
        if u == new_seg:
            return httpx.Response(200, content=b"ZDF_NEW_720P_BYTES", headers={"Content-Type": "video/mp2t"})
        return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)

    async def _fake_resolve(url: str, platform: str, settings: ServerSettings, **kwargs) -> ResolvedStream:
        state["resolves"] += 1
        return ResolvedStream(
            stream_url=old_master if state["ip_gen"] == 1 else new_master,
            media_type="live",
            title="ZDF Live",
            content_type="application/vnd.apple.mpegurl",
            http_headers={},
            is_live=True,
            expires_at=time.monotonic() + 900.0,
            from_cache=False,
        )

    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )
    app.state.runtime.hls_retry_delay_seconds = 0.0
    traefik = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net"}

    with patch.object(resolver, "resolve_stream", side_effect=_fake_resolve):
        with TestClient(app, client=("10.88.0.1", 40000)) as client:
            r0 = client.get("/api/v1/m/pc/0", headers=traefik, follow_redirects=False)
            assert r0.status_code == 302
            master_path = r0.headers["location"].replace("https://vrvideo.bls-isp.net", "")
            r_master = client.get(master_path, headers=traefik)
            assert r_master.status_code == 200

            variants = re.findall(r"https://vrvideo\.bls-isp\.net(/api/v1/hls/[A-Za-z0-9_-]+\.m3u8)", r_master.text)
            assert len(variants) == 2
            variant_720_path = variants[1]

            r_v1 = client.get(variant_720_path, headers=traefik)
            assert r_v1.status_code == 200
            old_seg_m = re.search(r"https://vrvideo\.bls-isp\.net(/api/v1/hls/[A-Za-z0-9_-]+\.ts)", r_v1.text)
            assert old_seg_m is not None

            # Forced reconnect hits -> old segment returns 403 and invalidates parent 720p manifest RAM cache!
            state["ip_gen"] = 2
            r_bad_seg = client.get(old_seg_m.group(1), headers=traefik)
            assert r_bad_seg.status_code == 502

            # Next poll to child 720p playlist misses invalidated RAM cache, hits 403, self-heals to new_720!
            r_v2 = client.get(variant_720_path, headers=traefik)
            assert r_v2.status_code == 200
            assert state["resolves"] == 2

            new_seg_m = re.search(r"https://vrvideo\.bls-isp\.net(/api/v1/hls/[A-Za-z0-9_-]+\.ts)", r_v2.text)
            assert new_seg_m is not None
            r_good_seg = client.get(new_seg_m.group(1), headers=traefik)
            assert r_good_seg.status_code == 200
            assert r_good_seg.content == b"ZDF_NEW_720P_BYTES"


def test_select_matching_hls_variant_url_picks_exact_resolution_and_audio() -> None:
    master = (
        "#EXTM3U\n"
        '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="aud-hi",NAME="EN",URI="audio_hi.m3u8"\n'
        "#EXT-X-STREAM-INF:BANDWIDTH=1200000,RESOLUTION=854x480\n"
        "480p.m3u8\n"
        "#EXT-X-STREAM-INF:BANDWIDTH=3500000,RESOLUTION=1280x720\n"
        "720p.m3u8\n"
    )
    base = "https://cdn.example.org/hls/master.m3u8"
    assert select_matching_hls_variant_url(master, base, variant_hint="res:1280x720") == "https://cdn.example.org/hls/720p.m3u8"
    assert select_matching_hls_variant_url(master, base, variant_hint="bw:1100000") == "https://cdn.example.org/hls/480p.m3u8"
    assert select_matching_hls_variant_url(master, base, variant_hint="audio:aud-hi", audio_only=True) == "https://cdn.example.org/hls/audio_hi.m3u8"
    assert select_matching_hls_variant_url("#EXTM3U\n#EXTINF:2.0,\nseg0.ts\n", base) is None


def test_vod_cached_url_re_resolves_on_upstream_502_connection_error(tmp_path: Path) -> None:
    """Cached VOD URL whose old-IP upstream socket raises ConnectError triggers stale cache eviction + re-resolve."""
    data_dir = tmp_path / "state_vod_502"
    ytdlp_dir = tmp_path / "ytdlp_vod_502"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    source_url = "https://www.youtube.com/watch?v=vodheal001"
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="vod",
                title="VOD",
                entries=[PlaylistEntrySource(url=source_url, title="Demo VOD", mediaType="video")],
            )
        ]
    )

    old_mp4 = "https://rr1.googlevideo.com/videoplayback?ip=1.1.1.1"
    new_mp4 = "https://rr2.googlevideo.com/videoplayback?ip=2.2.2.2"
    calls = {"resolve": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == old_mp4:
            raise httpx.ConnectError("Simulated NAT drop after forced reconnect")
        if str(req.url) == new_mp4:
            return httpx.Response(
                200,
                content=b"MP4_FRESH_OK",
                headers={"Content-Type": "video/mp4", "Content-Length": "12"},
            )
        return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)

    async def _fake_resolve(url: str, platform: str, settings: ServerSettings, **kwargs) -> ResolvedStream:
        calls["resolve"] += 1
        if calls["resolve"] == 1:
            return ResolvedStream(
                stream_url=old_mp4,
                media_type="video",
                title="Demo VOD",
                content_type="video/mp4",
                http_headers={},
                is_live=False,
                expires_at=time.monotonic() + 900.0,
                from_cache=True,
            )
        return ResolvedStream(
            stream_url=new_mp4,
            media_type="video",
            title="Demo VOD",
            content_type="video/mp4",
            http_headers={},
            is_live=False,
            expires_at=time.monotonic() + 900.0,
            from_cache=False,
        )

    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )

    with patch.object(resolver, "resolve_stream", side_effect=_fake_resolve):
        with TestClient(app, client=("10.88.0.1", 40000)) as client:
            resp = client.get("/api/v1/m/pc/0")
            assert resp.status_code == 200
            assert resp.content == b"MP4_FRESH_OK"
            assert calls["resolve"] == 2


def test_live_audio_fanout_hub_recovers_from_silent_stall_and_multi_attempt_outage() -> None:
    """Verify LiveAudioFanoutHub detects frozen NAT sockets, retries across multi-failure outages, and evicts zombies on rejoin."""

    async def _run() -> None:
        hub = LiveAudioFanoutHub(
            idle_linger_seconds=0.2,
            max_reconnects=4,
            reconnect_delay_seconds=0.01,
            max_reconnect_delay_seconds=0.02,
            chunk_read_timeout_seconds=0.08,
        )
        attempt = {"n": 0}

        class FrozenNatResp:
            async def aiter_bytes(self, chunk_size: int = 16384):
                yield b"BEFORE_DROP_"
                await asyncio.sleep(5.0)  # Frozen NAT socket without TCP RST!

            async def aclose(self) -> None:
                return None

        class RecoveredResp:
            async def aiter_bytes(self, chunk_size: int = 16384):
                yield b"AFTER_RECONNECT_"
                await asyncio.sleep(0.01)

            async def aclose(self) -> None:
                return None

        async def _open():
            attempt["n"] += 1
            if attempt["n"] == 1:
                return FrozenNatResp(), "audio/mpeg"
            if attempt["n"] in (2, 3):
                # Router still reconnecting during first 2 backoff attempts!
                raise httpx.ConnectError("WAN still reconnecting")
            return RecoveredResp(), "audio/mpeg"

        ct, stream_iter = await hub.subscribe(("https://ice1.somafm.com/chillsynth.mp3", ""), _open)
        assert ct == "audio/mpeg"

        chunks: list[bytes] = []
        async for ch in stream_iter:
            chunks.append(ch)
        combined = b"".join(chunks)
        assert b"BEFORE_DROP_" in combined
        assert b"AFTER_RECONNECT_" in combined
        assert hub.stats()["stallRecoveries"] >= 1
        assert hub.stats()["reconnects"] == 1
        assert attempt["n"] == 4

        # Test zombie eviction on rejoin + reset_all_channels
        fake_now = [100.0]
        hub2 = LiveAudioFanoutHub(
            idle_linger_seconds=5.0,
            chunk_read_timeout_seconds=10.0,
            max_reconnects=0,
            clock=lambda: fake_now[0],
        )
        opens2 = {"n": 0}

        class HangingResp:
            async def aiter_bytes(self, chunk_size: int = 16384):
                yield b"ZOMBIE_"
                await asyncio.sleep(10.0)

            async def aclose(self) -> None:
                return None

        class FreshResp:
            async def aiter_bytes(self, chunk_size: int = 16384):
                yield b"FRESH_JOIN_"
                await asyncio.sleep(5.0)

            async def aclose(self) -> None:
                return None

        async def _open2():
            opens2["n"] += 1
            return (HangingResp() if opens2["n"] == 1 else FreshResp()), "audio/mpeg"

        _ct1, _it1 = await hub2.subscribe(("https://ice1.somafm.com/zombie.mp3", ""), _open2)
        await asyncio.sleep(0.02)
        assert opens2["n"] == 1

        # Advance clock beyond chunk_read_timeout_seconds -> rejoining client MUST tear down zombie!
        fake_now[0] += 15.0
        _ct2, it2 = await hub2.subscribe(("https://ice1.somafm.com/zombie.mp3", ""), _open2)
        assert opens2["n"] == 2
        first_chunk = await asyncio.wait_for(it2.__anext__(), timeout=1.0)
        assert first_chunk == b"FRESH_JOIN_"

        reset_cnt = await hub2.reset_all_channels()
        assert reset_cnt >= 1
        assert hub2.stats()["activeChannels"] == 0
        assert hub2.stats()["networkResets"] == 1
        await hub.shutdown()

    asyncio.run(_run())


def test_transcoder_live_playlist_staleness_watchdog_and_reset_live_jobs(tmp_path: Path) -> None:
    """Frozen live FFmpeg job whose index.m3u8 stops updating is killed & respawned automatically."""

    async def _run() -> None:
        fake_now = [1000.0]
        mgr = TranscodeManager(
            work_dir=tmp_path / "tc",
            resolve_dns=False,
            ffprobe_path=None,
            ffmpeg_path="/usr/bin/ffmpeg",
            live_playlist_stale_seconds=10.0,
            live_idle_timeout_seconds=120.0,
            clock=lambda: fake_now[0],
        )
        spawned_procs: list[object] = []

        class FakeProc:
            def __init__(self, idx: int) -> None:
                self.idx = idx
                self.returncode: int | None = None
                self._done = asyncio.Event()

            async def communicate(self):
                await self._done.wait()
                return b"", b""

            def terminate(self) -> None:
                self.returncode = -15
                self._done.set()

            def kill(self) -> None:
                self.returncode = -9
                self._done.set()

            async def wait(self) -> int:
                await self._done.wait()
                return self.returncode or 0

        async def _fake_exec(*cmd, **kwargs):
            idx = len(spawned_procs) + 1
            proc = FakeProc(idx)
            spawned_procs.append(proc)
            # Last arg in HLS ffmpeg command is index.m3u8 path
            playlist_path = Path(cmd[-1])
            playlist_path.parent.mkdir(parents=True, exist_ok=True)
            playlist_path.write_text(f"#EXTM3U\n#EXTINF:2.0,\nseg_{idx}.ts\n", encoding="utf-8")
            return proc

        with patch("asyncio.create_subprocess_exec", side_effect=_fake_exec):
            job1 = await mgr.ensure_live_restream_job("rtsp://cam.example.org/live/stream1")
            assert len(spawned_procs) == 1
            assert job1.playlist_path.exists()

            # Immediate rejoin while playlist is fresh -> reuses existing live job
            job1_again = await mgr.ensure_live_restream_job("rtsp://cam.example.org/live/stream1")
            assert job1_again is job1
            assert len(spawned_procs) == 1

            # Advance clock past live_playlist_stale_seconds without mtime changing -> frozen FFmpeg replaced!
            fake_now[0] += 15.0
            job2 = await mgr.ensure_live_restream_job("rtsp://cam.example.org/live/stream1")
            assert len(spawned_procs) == 2
            assert spawned_procs[0].returncode is not None  # Old frozen proc killed
            assert job2 is not job1

            # Explicit reset_live_jobs (e.g. WAN IP change) terminates all active live FFmpeg processes
            reset_cnt = await mgr.reset_live_jobs()
            assert reset_cnt == 1
            assert spawned_procs[1].returncode is not None
            assert len(mgr._jobs) == 0

        await mgr.shutdown()

    asyncio.run(_run())


def test_program_mixer_reset_active_rooms_re_resolves_and_marks_discontinuity(tmp_path: Path) -> None:
    """ProgramMixerManager.reset_active_rooms refreshes IP-bound deck URLs and marks HLS discontinuity."""

    async def _run() -> None:
        resolved_calls = {"n": 0}

        async def _resolver(url: str, settings: ServerSettings):
            resolved_calls["n"] += 1
            return (
                f"https://cdn-new.example.org/stream_{resolved_calls['n']}.m3u8",
                "Live Deck",
                "live",
                {},
            )

        mixer = ProgramMixerManager(
            work_dir=tmp_path / "mixer",
            resolve_dns=False,
            ffmpeg_path=None,
            resolve_fn=_resolver,
        )
        mixer.enable_room(0)
        await mixer.preload_deck(0, "A", "https://www.youtube.com/watch?v=deckA")
        st = mixer.get_state_dict(0)
        assert st["deckA"]["resolvedUrl"] == "https://cdn-new.example.org/stream_1.m3u8"

        restarted = await mixer.reset_active_rooms()
        assert restarted == 1
        st2 = mixer.get_state_dict(0)
        assert st2["deckA"]["resolvedUrl"] == "https://cdn-new.example.org/stream_2.m3u8"
        await mixer.shutdown()

    asyncio.run(_run())


def test_wan_ip_change_watchdog_and_internal_network_recovery_hook(tmp_path: Path) -> None:
    """Verify WAN IP change detection, outage recovery, full cache/room cleanup, and internal hook auth."""
    data_dir = tmp_path / "state_wan"
    ytdlp_dir = tmp_path / "ytdlp_wan"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
            enableWebRemoteRooms=True,
        )
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )

    with TestClient(app, client=("10.88.0.1", 40000)) as client:
        runtime = app.state.runtime
        auth = {"X-VRVideo-Internal-Token": runtime.internal_token}

        # Seed caches + active room with transient error + disk snapshots
        runtime.resolver._cache[("https://www.youtube.com/watch?v=abc", "pc", False)] = ResolvedStream(
            stream_url="https://rr1.googlevideo.com/old?ip=203.0.113.10",
            media_type="video",
            title="Active Track",
            content_type="video/mp4",
            http_headers={},
            is_live=False,
            expires_at=time.monotonic() + 900.0,
        )
        runtime.hls_proxy.register(
            "https://rr1.googlevideo.com/old.m3u8",
            kind="playlist",
            ext="m3u8",
            source_url="https://www.youtube.com/watch?v=abc",
        )
        snap_hls = data_dir / "hls-tokens-snapshot.json"
        snap_res = data_dir / "resolver-cache-snapshot.json"
        snap_hls.write_text("{}", encoding="utf-8")
        snap_res.write_text("{}", encoding="utf-8")

        enq = runtime.room_manager.enqueue(
            0,
            source_url="https://www.youtube.com/watch?v=abc",
            title="Active Track",
            media_type="video",
            play_now=True,
        )
        runtime.room_manager.set_item_playback_status(
            0,
            slot=enq.slot,
            status="error",
            error_code="UPSTREAM_UNAVAILABLE",
            error_message="Simulated forced reconnect failure",
        )
        assert runtime.room_manager.get_active_item(0).playback_status == "error"

        # 1. Baseline IP check records initial IP without triggering recovery
        probe_seq = iter(["203.0.113.10", "198.51.100.99", "", "198.51.100.99"])

        async def _fake_probe() -> str:
            return next(probe_seq)

        runtime._egress_ip_probe_fn = _fake_probe

        res1 = asyncio.run(runtime.check_egress_ip_once())
        assert res1["ok"] is True
        assert res1["recovered"] is False
        assert res1["egressIp"] == "203.0.113.10"
        assert runtime._network_recovery_count == 0

        # 2. WAN IP changes (203.0.113.10 -> 198.51.100.99) -> triggers full recovery automatically!
        old_http_client = runtime._http_client
        res2 = asyncio.run(runtime.check_egress_ip_once())
        assert res2["ok"] is True
        assert res2["recovered"] is True
        assert res2["report"]["reason"] == "wan_ip_changed"
        assert res2["report"]["oldIp"] == "203.0.113.10"
        assert res2["report"]["newIp"] == "198.51.100.99"
        assert res2["report"]["recycledHttpPool"] is True
        assert runtime._http_client is not old_http_client
        assert runtime.resolver._http_client is runtime._http_client
        assert len(runtime.resolver._cache) == 0
        assert len(runtime.hls_proxy) == 0
        assert not snap_hls.exists()
        assert not snap_res.exists()
        # Transient error on active room item was cleared back to ready!
        assert runtime.room_manager.get_active_item(0).playback_status == "ready"
        assert runtime._network_recovery_count == 1

        # 3. Temporary outage (probe fails) followed by SAME IP returning -> ALSO triggers outage recovery!
        res3 = asyncio.run(runtime.check_egress_ip_once())
        assert res3["ok"] is False
        assert res3["recovered"] is False
        res4 = asyncio.run(runtime.check_egress_ip_once())
        assert res4["ok"] is True
        assert res4["recovered"] is True
        assert res4["report"]["reason"] == "wan_outage_recovered"
        assert runtime._network_recovery_count == 2

        # 4. Public /api/v1/health exposes recovery counter but NEVER leaks raw WAN IP!
        health = client.get("/api/v1/health").json()
        assert health["networkRecoveryCount"] == 2
        assert bool(health["lastNetworkRecoveryAt"])
        assert "egressIp" not in health
        assert "198.51.100.99" not in str(health)

        # 5. Internal hook requires valid internal token and triggers manual recovery
        unauth = client.post("/api/v1/internal/network-recovery")
        assert unauth.status_code == 403
        manual = client.post(
            "/api/v1/internal/network-recovery",
            headers=auth,
            json={"reason": "fritzbox_ddns_hook", "force": True},
        )
        assert manual.status_code == 200
        mdata = manual.json()
        assert mdata["ok"] is True
        assert mdata["reason"] == "fritzbox_ddns_hook"
        assert mdata["networkRecoveryCount"] == 3
