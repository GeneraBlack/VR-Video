from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.hls_proxy import HlsProxyStore
from app.main import create_app
from app.media_cache import CachedHlsAsset, HlsAssetRamCache, LiveAudioFanoutHub, SerializedJsonCache
from app.models import (
    PlaylistEntrySource,
    PlaylistSourceConfig,
    ServerListEntrySource,
    ServerListSourceConfig,
    ServerSettings,
)
from app.profiles import WorldProfile
from app.program_mixer import ProgramMixerManager, RoomMixerState
from app.resolver import ExtractionError, MediaResolver
from app.rooms import RoomEnqueueRequest, RoomManager, RoomMetaRequest
from app.server_lists import ServerListManager
from app.store import StateStore
from app.transcoder import MediaProbeResult, TranscodeManager
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_hls_transient_retry_and_stale_if_error_manifest_resilience(tmp_path: Path) -> None:
    """Verify HLS proxy retries transient 503s and serves stale manifests during brief CDN outages."""
    data_dir = tmp_path / "state_hls_res"
    ytdlp_dir = tmp_path / "ytdlp_hls_res"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    master_url = "https://cdn.example.org/live/channel.m3u8"
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="tv",
                title="TV",
                entries=[PlaylistEntrySource(url=master_url, title="Live TV", mediaType="live")],
            )
        ]
    )

    state = {"m3u8_calls": 0, "seg_calls": 0, "force_m3u8_503": False}
    seg_bytes = b"\x47\x40\x00\x10" + (b"SEG_PAYLOAD_OK__" * 128)

    def handler(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        if u == master_url:
            state["m3u8_calls"] += 1
            if state["force_m3u8_503"]:
                return httpx.Response(503, text="Origin down")
            # Fail 1st attempt transiently, succeed on retry #1
            if state["m3u8_calls"] == 1:
                return httpx.Response(503, text="Transient blip")
            return httpx.Response(
                200,
                text="#EXTM3U\n#EXT-X-TARGETDURATION:2\n#EXTINF:2.0,\nchunk1.ts\n",
                headers={"Content-Type": "application/vnd.apple.mpegurl"},
            )
        if u.endswith("/chunk1.ts"):
            state["seg_calls"] += 1
            # Fail 1st attempt transiently, succeed on retry #1
            if state["seg_calls"] == 1:
                return httpx.Response(502, text="Transient segment blip")
            return httpx.Response(
                200,
                content=seg_bytes,
                headers={"Content-Type": "video/mp2t", "Content-Length": str(len(seg_bytes))},
            )
        return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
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

    with TestClient(app, client=("10.88.0.1", 40000)) as client:
        auth = {"X-VRVideo-Internal-Token": app.state.runtime.internal_token}
        r0 = client.get("/api/v1/m/pc/0", headers=traefik, follow_redirects=False)
        assert r0.status_code == 302
        m3u8_path = r0.headers["location"].replace("https://vrvideo.bls-isp.net", "")

        # 1. Transient 503 on manifest -> automatically retried and returns 200 OK!
        r_m1 = client.get(m3u8_path, headers=traefik)
        assert r_m1.status_code == 200
        assert r_m1.headers.get("x-vrvideo-cache") == "MISS"
        assert state["m3u8_calls"] == 2

        # 2. Transient 502 on segment -> automatically retried and returns 200 OK!
        seg_m = re.search(r"https://vrvideo\.bls-isp\.net(/api/v1/hls/[A-Za-z0-9_-]+\.ts)", r_m1.text)
        assert seg_m is not None
        r_seg = client.get(seg_m.group(1), headers=traefik)
        assert r_seg.status_code == 200
        assert r_seg.content == seg_bytes
        assert state["seg_calls"] == 2

        # 3. Expire manifest TTL (within 12s stale grace) and make origin return persistent 503 -> STALE 200!
        for entry in app.state.runtime.hls_ram_cache._entries.values():
            entry.expires_at -= 3.0  # Expired 3s ago, well within 12s stale grace
        state["force_m3u8_503"] = True

        r_stale = client.get(m3u8_path, headers=traefik)
        assert r_stale.status_code == 200
        assert r_stale.headers.get("x-vrvideo-cache") == "STALE"
        assert r_stale.text == r_m1.text

        # Prometheus & Cache Inspector expose staleServed count
        prom = client.get("/api/v1/internal/metrics", headers=auth).text
        assert "vrvideo_hls_cache_stale_served_total 1" in prom
        cstatus = client.get("/api/v1/internal/cache", headers=auth).json()
        assert cstatus["hlsStaleServed"] == 1


def test_live_audio_fanout_hub_seamless_reconnect_on_midstream_error() -> None:
    """Verify LiveAudioFanoutHub reconnects upstream transparently without disconnecting active listeners."""

    async def _run() -> None:
        hub = LiveAudioFanoutHub(
            idle_linger_seconds=0.2,
            max_reconnects=2,
            reconnect_delay_seconds=0.01,
        )
        attempt = {"n": 0}

        class DroppingResp:
            async def aiter_bytes(self, chunk_size: int = 16384):
                yield b"PART_1_"
                await asyncio.sleep(0.01)
                raise httpx.ReadError("Simulated Icecast TCP reset")

            async def aclose(self) -> None:
                return None

        class HealthyResp:
            async def aiter_bytes(self, chunk_size: int = 16384):
                yield b"PART_2_"
                await asyncio.sleep(0.01)
                yield b"PART_3_"

            async def aclose(self) -> None:
                return None

        async def _open():
            attempt["n"] += 1
            if attempt["n"] == 1:
                return DroppingResp(), "audio/mpeg"
            return HealthyResp(), "audio/mpeg"

        ct, stream_iter = await hub.subscribe(("https://ice1.somafm.com/groove.mp3", ""), _open)
        assert ct == "audio/mpeg"
        chunks: list[bytes] = []
        async for ch in stream_iter:
            chunks.append(ch)

        combined = b"".join(chunks)
        assert b"PART_1_" in combined
        assert b"PART_2_" in combined
        assert b"PART_3_" in combined
        assert hub.stats()["reconnects"] == 1
        assert hub.stats()["upstreamOpens"] == 2
        await hub.shutdown()

    asyncio.run(_run())


def test_resolver_negative_cooldown_cache_blocks_thundering_herd_and_clears_on_evict(tmp_path: Path) -> None:
    """Verify MediaResolver short-circuits repeated failing URLs via negative cooldown cache."""
    now = [1000.0]
    updater = YtdlpUpdater(tmp_path / "ytdlp")
    resolver = MediaResolver(
        updater,
        resolve_dns=False,
        negative_cache_ttl_seconds=25.0,
        clock=lambda: now[0],
    )
    settings = ServerSettings()
    calls = {"n": 0}

    async def _fail_extract(*args, **kwargs):
        calls["n"] += 1
        raise ExtractionError("Video unavailable (geo-blocked)", stderr="ERROR: geo")

    async def _run() -> None:
        url = "https://www.youtube.com/watch?v=deadlink999"
        with patch.object(resolver, "_extract_with_ytdlp", side_effect=_fail_extract):
            with pytest.raises(ExtractionError, match="geo-blocked"):
                await resolver.resolve_stream(url, "pc", settings)
            assert calls["n"] == 1

            # 4 rapid retries hit negative cache -> ZERO extra yt-dlp calls!
            for _ in range(4):
                with pytest.raises(ExtractionError, match="geo-blocked"):
                    await resolver.resolve_stream(url, "pc", settings)
            assert calls["n"] == 1
            assert resolver.negative_cache_hits == 4
            assert resolver.negative_cache_stats()["entries"] == 1

            # Manual evict_cache clears the negative entry immediately
            assert resolver.evict_cache(url, "pc") is True
            with pytest.raises(ExtractionError, match="geo-blocked"):
                await resolver.resolve_stream(url, "pc", settings)
            assert calls["n"] == 2

            # Advancing fake clock past 25s expires the negative entry automatically
            now[0] += 26.0
            with pytest.raises(ExtractionError, match="geo-blocked"):
                await resolver.resolve_stream(url, "pc", settings)
            assert calls["n"] == 3

    asyncio.run(_run())


def test_room_manager_and_hls_proxy_persist_across_restart_and_purge_expired(tmp_path: Path) -> None:
    """Verify active rooms & live HLS proxy tokens survive NS8 shutdown/restart cleanly."""
    data_dir = tmp_path / "state_persist"
    ytdlp_dir = tmp_path / "ytdlp_persist"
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
    master_url = "https://tv.example.org/live/stream.m3u8"
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="tv",
                title="TV",
                entries=[PlaylistEntrySource(url=master_url, title="Channel 1", mediaType="live")],
            )
        ]
    )

    def handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == master_url:
            return httpx.Response(
                200,
                text="#EXTM3U\n#EXT-X-TARGETDURATION:2\n#EXTINF:2.0,\nseg0.ts\n",
                headers={"Content-Type": "application/vnd.apple.mpegurl"},
            )
        return httpx.Response(200, content=b"TS_OK", headers={"Content-Type": "video/mp2t"})

    traefik = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net"}

    def _make_app():
        mc = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
        up = YtdlpUpdater(ytdlp_dir)
        res = MediaResolver(up, resolve_dns=False)
        return create_app(
            data_dir=data_dir,
            ytdlp_dir=ytdlp_dir,
            resolver=res,
            updater=up,
            enable_background_tasks=False,
            http_client=mc,
        )

    # Boot #1: populate Room 0 (queue, PIN, label, venue theme, Auto-DJ) + register live HLS token
    app1 = _make_app()
    with TestClient(app1, client=("10.88.0.1", 40000)) as c1:
        r_enq = c1.post(
            "/api/v1/rooms/0/enqueue",
            json={"url": "https://cdn.example.org/party/track1.mp4", "title": "Opening Track"},
            headers=traefik,
        )
        assert r_enq.status_code == 201
        r_pin = c1.post("/api/v1/rooms/0/pin", json={"pin": "4242"}, headers=traefik)
        assert r_pin.status_code == 200
        r_meta = c1.post(
            "/api/v1/rooms/0/meta",
            json={
                "pin": "4242",
                "label": "Friday Club Mainstage",
                "venueMode": "club",
                "eventTitle": "Midnight DJ Night",
                "autoDjMode": "custom",
                "autoDjUrl": "https://ice1.somafm.com/groovesalad-128-mp3",
                "autoDjTitle": "Groove Salad",
            },
            headers=traefik,
        )
        assert r_meta.status_code == 200

        # Resolve HLS channel -> generates opaque /api/v1/hls/{token}.m3u8
        r_hls = c1.get("/api/v1/m/pc/0", headers=traefik, follow_redirects=False)
        assert r_hls.status_code == 302
        hls_path = r_hls.headers["location"].replace("https://vrvideo.bls-isp.net", "")
        assert c1.get(hls_path, headers=traefik).status_code == 200

    # Shutdown of app1 must have persisted both snapshots atomically
    assert (data_dir / "rooms-snapshot.json").is_file()
    assert (data_dir / "hls-tokens-snapshot.json").is_file()

    # Boot #2 (fresh process/runtime): Room 0 & HLS token MUST still work seamlessly!
    app2 = _make_app()
    with TestClient(app2, client=("10.88.0.1", 40000)) as c2:
        st = c2.get("/api/v1/rooms/0/state.json", headers=traefik).json()
        assert st["roomLabel"] == "Friday Club Mainstage"
        assert st["pinProtected"] is True
        assert st["venueMode"] == "club"
        assert st["eventTitle"] == "Midnight DJ Night"
        assert st["autoDjMode"] == "custom"
        assert st["autoDjActive"] is True
        assert st["programMixerEnabled"] is False
        assert len(st["items"]) == 1
        assert st["items"][0]["title"] == "Opening Track"

        # Same PIN still unlocks host mutations after restart
        r_meta2 = c2.post(
            "/api/v1/rooms/0/meta",
            json={"pin": "4242", "eventTicker": "Still live after NS8 update!"},
            headers=traefik,
        )
        assert r_meta2.status_code == 200

        # Exact same pre-restart HLS URL STILL returns 200 OK (no 404 SLOT_NOT_FOUND!)
        r_hls_after = c2.get(hls_path, headers=traefik)
        assert r_hls_after.status_code == 200
        assert "#EXTM3U" in r_hls_after.text

    # Verify expired-while-offline pruning on HlsProxyStore & RoomManager snapshots
    t_mono = [100.0]
    t_wall = [1_700_000_000.0]
    hls_store = HlsProxyStore(playlist_ttl_seconds=60.0, clock=lambda: t_mono[0])
    tok = hls_store.register("https://tv.example.org/a.m3u8", kind="playlist").token
    snap_hls = hls_store.export_snapshot(wall_clock=lambda: t_wall[0])
    # Simulate 120s container downtime -> 60s token must NOT be restored
    hls_store2 = HlsProxyStore(playlist_ttl_seconds=60.0, clock=lambda: t_mono[0])
    assert hls_store2.import_snapshot(snap_hls, wall_clock=lambda: t_wall[0] + 120.0) == 0
    assert hls_store2.get(tok) is None

    rm1 = RoomManager(
        max_rooms=4,
        inactivity_ttl_seconds=60.0,
        clock=lambda: t_mono[0],
        wall_clock=lambda: t_wall[0],
    )
    rm1.enqueue(0, source_url="https://cdn.example.org/old.mp4", title="Old")
    snap_rm = rm1.export_snapshot()
    # Simulate 120s container downtime -> expired room is purged during import_snapshot
    rm2 = RoomManager(
        max_rooms=4,
        inactivity_ttl_seconds=60.0,
        clock=lambda: t_mono[0],
        wall_clock=lambda: t_wall[0] + 120.0,
    )
    rm2.import_snapshot(snap_rm)
    assert rm2.active_room_count() == 0


def test_config_json_and_profile_config_orjson_etag_304_and_invalidation(tmp_path: Path) -> None:
    """Verify /api/v1/config.json and profile config.json support orjson + ETag + 304 + instant invalidation."""
    data_dir = tmp_path / "state_cfg"
    ytdlp_dir = tmp_path / "ytdlp_cfg"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            notice="Initial Notice Banner",
            enableWebRemoteRooms=False,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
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
    app.state.runtime.profile_manager.upsert_profile(
        WorldProfile(slug="club-alpha", name="Club Alpha", notice="Welcome to Club Alpha")
    )
    traefik = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net"}

    with TestClient(app, client=("10.88.0.1", 40000)) as client:
        r1 = client.get("/api/v1/config.json", headers={**traefik, "Accept-Encoding": "gzip"})
        assert r1.status_code == 200
        assert "max-age=30" in r1.headers["cache-control"]
        assert r1.headers.get("content-encoding") == "gzip"
        etag1 = r1.headers.get("etag")
        assert etag1 and etag1.startswith('"')
        assert r1.json()["notice"] == "Initial Notice Banner"

        # Repeat request with matching ETag -> instant 304 Not Modified!
        r2 = client.get(
            "/api/v1/config.json",
            headers={**traefik, "Accept-Encoding": "gzip", "If-None-Match": etag1},
        )
        assert r2.status_code == 304

        # Mutate notice -> ETag changes immediately and returns fresh 200 OK
        app.state.runtime.settings.notice = "Updated Live Notice"
        r3 = client.get(
            "/api/v1/config.json",
            headers={**traefik, "Accept-Encoding": "gzip", "If-None-Match": etag1},
        )
        assert r3.status_code == 200
        assert r3.headers["etag"] != etag1
        assert r3.json()["notice"] == "Updated Live Notice"

        # Profile config.json also returns ETag & 304 Not Modified
        p1 = client.get("/api/v1/profiles/club-alpha/config.json", headers={**traefik, "Accept-Encoding": "gzip"})
        assert p1.status_code == 200
        p_etag = p1.headers["etag"]
        assert p1.json()["notice"] == "Welcome to Club Alpha"
        p2 = client.get(
            "/api/v1/profiles/club-alpha/config.json",
            headers={**traefik, "Accept-Encoding": "gzip", "If-None-Match": p_etag},
        )
        assert p2.status_code == 304


def test_ffmpeg_reconnect_threads_zerolatency_uvloop_and_offloop_server_lists(tmp_path: Path) -> None:
    """Guard FFmpeg -reconnect/-threads/-tune zerolatency, uvloop/httptools/orjson & off-loop ServerListManager."""
    tm = TranscodeManager(work_dir=tmp_path / "tc", ffmpeg_path="/usr/bin/ffmpeg", ffprobe_path="/usr/bin/ffprobe")
    hevc_probe = MediaProbeResult(
        container="mpegts",
        video_codec="hevc",
        video_profile="Main",
        pix_fmt="yuv420p",
        width=1920,
        height=1080,
        audio_codec="ac3",
        audio_channels=6,
    )

    live_cmd = tm.build_live_restream_hls_command(
        "https://stream.example.org/live.ts",
        tmp_path / "out_live",
        probe=hevc_probe,
        target_height=720,
        is_vod=False,
    )
    for flag in ("-reconnect", "-reconnect_streamed", "-reconnect_on_network_error", "-reconnect_delay_max"):
        assert flag in live_cmd, f"Missing live reconnect flag {flag}"
    assert "-threads" in live_cmd and live_cmd[live_cmd.index("-threads") + 1] == "2"
    assert "-tune" in live_cmd and live_cmd[live_cmd.index("-tune") + 1] == "zerolatency"

    # VOD restream must keep -threads 2 but NOT force -reconnect or -tune zerolatency
    vod_cmd = tm.build_live_restream_hls_command(
        "https://cdn.example.org/movie.ts",
        tmp_path / "out_vod",
        probe=hevc_probe,
        target_height=720,
        is_vod=True,
    )
    assert "-threads" in vod_cmd
    assert "-reconnect" not in vod_cmd
    assert "-tune" not in vod_cmd

    # Standard VOD mobile transcode caps x264 threads to 2
    tc_cmd = tm.build_ffmpeg_hls_command("https://cdn.example.org/movie.mkv", tmp_path / "out_tc", target_height=720)
    assert "-threads" in tc_cmd and tc_cmd[tc_cmd.index("-threads") + 1] == "2"

    # Program Mixer commands include -reconnect on HTTP non-m3u8 inputs + -threads 2 + -tune zerolatency
    pm = ProgramMixerManager(work_dir=tmp_path / "pm", ffmpeg_path="/usr/bin/ffmpeg", ffprobe_path="/usr/bin/ffprobe")
    single_cmd = pm.build_single_deck_hls_command(0, "https://cdn.example.org/clip.mp4")
    assert "-reconnect" in single_cmd
    assert "-threads" in single_cmd and "-tune" in single_cmd

    m3u8_cmd = pm.build_single_deck_hls_command(0, "https://cdn.example.org/live/index.m3u8")
    assert "-reconnect" not in m3u8_cmd

    comp_cmd = pm.build_composite_hls_command(
        0,
        "https://cdn.example.org/a.mp4",
        "https://cdn.example.org/b.mp4",
        RoomMixerState(room_id=0, mix_mode="split"),
    )
    assert "-threads" in comp_cmd and "-tune" in comp_cmd

    # Containerfile & requirements.txt guards
    containerfile = (REPO_ROOT / "ns8-vrvideo" / "backend" / "Containerfile").read_text(encoding="utf-8")
    assert "--loop" in containerfile and "uvloop" in containerfile
    assert "--http" in containerfile and "httptools" in containerfile

    reqs = (REPO_ROOT / "ns8-vrvideo" / "backend" / "requirements.txt").read_text(encoding="utf-8")
    assert "orjson>=" in reqs

    # ServerListManager off-loop rebuild + load_disk_cache_async
    store = StateStore(tmp_path / "sl_state")
    sl_resolver = MediaResolver(YtdlpUpdater(tmp_path / "sl_ytdlp"), resolve_dns=False)
    slm = ServerListManager(store, sl_resolver)
    settings = ServerSettings()
    sources = [
        ServerListSourceConfig(
            id="demo-list",
            title="Demo List",
            kind="manual",
            entries=[
                ServerListEntrySource(url=f"https://cdn.example.org/v/{i}.mp4", title=f"Song {i}")
                for i in range(25)
            ],
        )
    ]

    async def _run_sl() -> None:
        idx = await slm.rebuild(settings, sources)
        assert idx.totalItems == 25
        slm2 = ServerListManager(store, sl_resolver)
        loaded, fresh = await slm2.load_disk_cache_async(settings, sources)
        assert loaded is True and fresh is True
        assert slm2.index.totalItems == 25

    asyncio.run(_run_sl())
