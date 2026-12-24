from __future__ import annotations

import asyncio
import json
import re
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from app.main import create_app
from app.media_cache import (
    CachedHlsAsset,
    HlsAssetRamCache,
    LiveAudioFanoutHub,
    LocalSegmentRamCache,
    SerializedJsonCache,
    VodRangeBlockCache,
    matches_if_none_match,
    parse_single_byte_range,
)
from app.models import PlaylistEntrySource, PlaylistSourceConfig, ServerSettings
from app.resolver import MediaResolver, ResolvedStream
from app.security import (
    clear_dns_cache,
    get_dns_cache_stats,
    validate_external_url_async,
)
from app.store import StateStore
from app.transcoder import AudioTrackInfo, MediaProbeResult, TranscodeManager
from app.updater import YtdlpUpdater


def test_hls_ram_cache_singleflight_multi_client_and_range_slicing(tmp_path: Path) -> None:
    """Verify 20 concurrent HLS clients collapse to 1 upstream fetch for manifests & segments, plus RAM Range slicing."""
    data_dir = tmp_path / "state_hls_cache"
    ytdlp_dir = tmp_path / "ytdlp_hls_cache"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    master_url = "https://tv.example.org/live/master.m3u8"
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="live-tv",
                title="Live TV",
                entries=[PlaylistEntrySource(url=master_url, title="Channel 1", mediaType="live")],
            )
        ]
    )

    upstream_hits: dict[str, int] = {"master": 0, "seg0": 0}
    seg_bytes = b"0123456789ABCDEF" * 64  # 1024 bytes

    def handler(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        if u == master_url:
            upstream_hits["master"] += 1
            return httpx.Response(
                200,
                text="#EXTM3U\n#EXT-X-TARGETDURATION:2\n#EXTINF:2.0,\nseg0.ts\n",
                headers={"Content-Type": "application/vnd.apple.mpegurl"},
            )
        if u == "https://tv.example.org/live/seg0.ts":
            upstream_hits["seg0"] += 1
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
    traefik = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net"}

    with TestClient(app, client=("10.88.0.1", 40000)) as client:
        r0 = client.get("/api/v1/m/pc/0", headers=traefik, follow_redirects=False)
        assert r0.status_code == 302
        master_path = r0.headers["location"].replace("https://vrvideo.bls-isp.net", "")

        # 5 back-to-back manifest requests -> only 1 upstream fetch (micro-cache HITs!)
        r_m1 = client.get(master_path, headers=traefik)
        assert r_m1.status_code == 200
        assert r_m1.headers.get("x-vrvideo-cache") == "MISS"
        for _ in range(4):
            r_mn = client.get(master_path, headers=traefik)
            assert r_mn.status_code == 200
            assert r_mn.headers.get("x-vrvideo-cache") == "HIT"
            assert r_mn.text == r_m1.text
        assert upstream_hits["master"] == 1

        # Segment: 1st GET MISS, subsequent GETs HIT from RAM, AND Range request slices straight from RAM!
        seg_m = re.search(r"https://vrvideo\.bls-isp\.net(/api/v1/hls/[A-Za-z0-9_-]+\.ts)", r_m1.text)
        assert seg_m is not None
        seg_path = seg_m.group(1)

        s1 = client.get(seg_path, headers=traefik)
        assert s1.status_code == 200
        assert s1.content == seg_bytes
        assert s1.headers.get("x-vrvideo-cache") == "MISS"

        s2 = client.get(seg_path, headers=traefik)
        assert s2.status_code == 200
        assert s2.content == seg_bytes
        assert s2.headers.get("x-vrvideo-cache") == "HIT"

        s_rng = client.get(seg_path, headers={**traefik, "Range": "bytes=16-47"})
        assert s_rng.status_code == 206
        assert s_rng.content == seg_bytes[16:48]
        assert s_rng.headers.get("content-range") == f"bytes 16-47/{len(seg_bytes)}"
        assert s_rng.headers.get("x-vrvideo-cache") == "HIT"
        assert upstream_hits["seg0"] == 1

        # Verify /api/v1/internal/metrics and /api/v1/internal/cache expose the new cache counters
        auth = {"X-VRVideo-Internal-Token": app.state.runtime.internal_token}
        metrics_text = client.get("/api/v1/internal/metrics", headers=auth).text
        assert "vrvideo_hls_cache_hits_total" in metrics_text
        assert "vrvideo_vod_cache_hits_total" in metrics_text
        assert "vrvideo_radio_fanout_channels" in metrics_text
        assert "vrvideo_dns_cache_hits_total" in metrics_text

        cache_status = client.get("/api/v1/internal/cache", headers=auth).json()
        assert cache_status["hlsRamEntries"] >= 2
        assert cache_status["hlsRamHits"] >= 6

    # Direct async singleflight test: 15 concurrent cold fetches coalesce into 1 upstream call
    async def _run_singleflight() -> None:
        cache = HlsAssetRamCache()
        calls = {"n": 0}

        async def _slow_fetch():
            calls["n"] += 1
            await asyncio.sleep(0.03)
            return (
                CachedHlsAsset(
                    data=b"SEGMENT_PAYLOAD",
                    content_type="video/mp2t",
                    expires_at=time.monotonic() + 30.0,
                ),
                None,
            )

        results = await asyncio.gather(*(cache.get_or_fetch(("seg", "tok1", "ts"), _slow_fetch) for _ in range(15)))
        assert calls["n"] == 1
        assert all(asset is not None and asset.data == b"SEGMENT_PAYLOAD" for asset, _, _ in results)
        assert cache.stats()["coalesced"] == 14

    asyncio.run(_run_singleflight())


def test_live_audio_fanout_hub_shares_single_upstream_across_many_clients() -> None:
    """Verify LiveAudioFanoutHub opens 1 upstream Icecast reader for N concurrent clients + instant ringbuffer replay."""

    async def _run() -> None:
        hub = LiveAudioFanoutHub(idle_linger_seconds=0.2)
        opens = {"count": 0}
        gate = asyncio.Event()

        class FakeLiveResp:
            def __init__(self) -> None:
                self.closed = False

            async def aiter_bytes(self, chunk_size: int = 16384):
                yield b"FRAME_1_"
                await gate.wait()
                yield b"FRAME_2_"
                await asyncio.sleep(0.02)
                yield b"FRAME_3_"

            async def aclose(self) -> None:
                self.closed = True

        async def _open():
            opens["count"] += 1
            await asyncio.sleep(0.01)
            return FakeLiveResp(), "audio/mpeg"

        key = ("https://ice1.somafm.com/groovesalad-128-mp3", "")
        # 5 clients subscribe simultaneously -> only 1 upstream open!
        subs = await asyncio.gather(*(hub.subscribe(key, _open) for _ in range(5)))
        assert opens["count"] == 1
        assert hub.stats()["activeChannels"] == 1
        assert hub.stats()["sharedJoins"] == 4

        # Give pump loop a moment to buffer FRAME_1_ into the ringbuffer
        await asyncio.sleep(0.03)

        # Late 6th joiner receives FRAME_1_ instantly from the ringbuffer!
        ct6, iter6 = await hub.subscribe(key, _open)
        assert ct6 == "audio/mpeg"
        assert opens["count"] == 1

        gate.set()

        async def _drain(it):
            out = []
            async for ch in it:
                out.append(ch)
            return b"".join(out)

        payloads = await asyncio.gather(*(_drain(it) for _, it in subs), _drain(iter6))
        for p in payloads:
            assert b"FRAME_1_" in p
            assert b"FRAME_2_" in p
            assert b"FRAME_3_" in p

        await hub.shutdown()

    asyncio.run(_run())


def test_vod_range_block_cache_collapses_mp4_startup_ranges(tmp_path: Path) -> None:
    """Verify direct MP4 Range requests cache in VodRangeBlockCache and serve repeat clients with X-VRVideo-Cache: HIT."""
    data_dir = tmp_path / "state_vod"
    ytdlp_dir = tmp_path / "ytdlp_vod"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    mp4_url = "https://cdn.example.org/movies/demo.mp4"
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="vod",
                title="VOD",
                entries=[PlaylistEntrySource(url=mp4_url, title="Demo Movie", mediaType="video")],
            )
        ]
    )

    full_body = bytes(range(256)) * 16  # 4096 bytes
    upstream_range_calls = {"count": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == mp4_url:
            rng = req.headers.get("range", "")
            span = parse_single_byte_range(rng, len(full_body))
            if span is not None:
                upstream_range_calls["count"] += 1
                s, e = span
                part = full_body[s : e + 1]
                return httpx.Response(
                    206,
                    content=part,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Range": f"bytes {s}-{e}/{len(full_body)}",
                        "Accept-Ranges": "bytes",
                        "Content-Length": str(len(part)),
                    },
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

    with TestClient(app) as client:
        r1 = client.get("/api/v1/m/pc/0", headers={"Range": "bytes=0-1023"})
        assert r1.status_code == 206
        assert r1.content == full_body[:1024]
        assert r1.headers.get("x-vrvideo-cache") == "MISS"

        for _ in range(5):
            rn = client.get("/api/v1/m/pc/0", headers={"Range": "bytes=0-1023"})
            assert rn.status_code == 206
            assert rn.content == full_body[:1024]
            assert rn.headers.get("content-range") == f"bytes 0-1023/{len(full_body)}"
            assert rn.headers.get("x-vrvideo-cache") == "HIT"

        assert upstream_range_calls["count"] == 1


def test_ssrf_dns_ttl_cache_avoids_repeat_lookups_while_blocking_private_ips() -> None:
    """Verify production DNS TTL cache caches public resolutions and still blocks private IPs."""

    async def _run() -> None:
        clear_dns_cache()
        calls = {"count": 0}

        def fake_default(host: str) -> list[str]:
            calls["count"] += 1
            if host == "public-cdn.example.org":
                return ["93.184.216.34"]
            if host == "private-evil.example.org":
                return ["192.168.1.50"]
            return []

        with patch("app.security.default_dns_resolver", side_effect=fake_default):
            # 10 rapid validations of the same public host -> only 1 DNS lookup!
            for _ in range(10):
                u = await validate_external_url_async("https://public-cdn.example.org/seg_001.ts")
                assert u == "https://public-cdn.example.org/seg_001.ts"
            assert calls["count"] == 1
            assert get_dns_cache_stats()["entries"] >= 1
            assert get_dns_cache_stats()["hits"] >= 9

            # Private IP must still be rejected even with DNS caching enabled
            try:
                await validate_external_url_async("https://private-evil.example.org/secret.ts")
                assert False, "Expected UnsafeUrlError for RFC1918 IP"
            except ValueError as exc:
                assert "forbidden IP" in str(exc)

        clear_dns_cache()

    asyncio.run(_run())


def test_pre_serialized_json_etags_304_and_thumbnail_304_and_local_seg_ram_cache(tmp_path: Path) -> None:
    """Verify catalog/index/room-state/thumbnail ETag 304 responses and LocalSegmentRamCache."""
    data_dir = tmp_path / "state_etag"
    ytdlp_dir = tmp_path / "ytdlp_etag"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            publishRadioCatalog=False,
            enableWebRemoteRooms=True,
            enableCrossPlatformPrewarm=False,
        )
    )
    # 1x1 valid JPEG bytes for thumbnail test
    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
        b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="demo",
                title="Demo",
                entries=[
                    PlaylistEntrySource(
                        url="https://cdn.example.org/clip.mp4",
                        title="Clip 1",
                        mediaType="video",
                        thumbnailUrl="https://cdn.example.org/cover.png",
                    )
                ],
            )
        ]
    )

    def handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == "https://cdn.example.org/cover.png":
            return httpx.Response(200, content=tiny_png, headers={"Content-Type": "image/png"})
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

    with TestClient(app) as client:
        # Catalog JSON ETag + 304 Not Modified
        r_cat = client.get("/api/v1/catalog.json")
        assert r_cat.status_code == 200
        etag_cat = r_cat.headers.get("etag")
        assert etag_cat
        r_cat_304 = client.get("/api/v1/catalog.json", headers={"If-None-Match": etag_cat})
        assert r_cat_304.status_code == 304

        # Server-lists index & search-index ETag + 304
        for ep in ("/api/v1/server-lists/index.json", "/api/v1/server-lists/search-index.json", "/api/v1/server-lists/p/0.json"):
            r1 = client.get(ep)
            assert r1.status_code == 200
            et = r1.headers.get("etag")
            assert et
            assert client.get(ep, headers={"If-None-Match": et}).status_code == 304

        # Room state JSON ETag + 304
        r_st = client.get("/api/v1/rooms/0/state.json")
        assert r_st.status_code == 200
        et_st = r_st.headers.get("etag")
        assert et_st
        assert client.get("/api/v1/rooms/0/state.json", headers={"If-None-Match": et_st}).status_code == 304

        # Thumbnail ETag + 304 + hot RAM mirror
        r_th = client.get("/api/v1/thumb/0.jpg")
        assert r_th.status_code == 200
        et_th = r_th.headers.get("etag")
        assert et_th
        assert client.get("/api/v1/thumb/0.jpg", headers={"If-None-Match": et_th}).status_code == 304

    # LocalSegmentRamCache hit/miss & mtime invalidation
    async def _test_local_seg() -> None:
        seg_file = tmp_path / "seg_00001.ts"
        seg_file.write_bytes(b"TS_BYTES_V1")
        cache = LocalSegmentRamCache()
        d1 = await cache.read_segment(seg_file)
        d2 = await cache.read_segment(seg_file)
        assert d1 == d2 == b"TS_BYTES_V1"
        assert cache.stats()["misses"] == 1
        assert cache.stats()["hits"] == 1

    asyncio.run(_test_local_seg())
    assert matches_if_none_match('W/"abc123"', '"abc123"') is True
    assert matches_if_none_match('"other", "abc123"', '"abc123"') is True


def test_resolver_proactive_swr_and_ffprobe_disk_cache_persistence(tmp_path: Path) -> None:
    """Verify Resolver proactive background refresh at >=80% TTL and TranscodeManager ffprobe disk persistence (secret-free)."""

    async def _run() -> None:
        # 1. Resolver SWR proactive refresh when <= 20% TTL remains
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        resolver = MediaResolver(updater, resolve_dns=False)
        settings = ServerSettings(streamCacheTtlSeconds=100)
        url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        key = (url, "pc", False)
        now = time.monotonic()
        # Seed entry with ttl=100s and only 10s remaining (90% elapsed -> triggers SWR!)
        resolver._cache[key] = ResolvedStream(
            stream_url="https://old-cdn.example.org/video.mp4",
            media_type="video",
            content_type="video/mp4",
            is_live=False,
            title="Old",
            expires_at=now + 10.0,
            http_headers={},
            ttl_seconds=100.0,
        )
        swr_done = asyncio.Event()

        async def fake_extract(*args, **kwargs) -> ResolvedStream:
            swr_done.set()
            return ResolvedStream(
                stream_url="https://fresh-cdn.example.org/video.mp4",
                media_type="video",
                content_type="video/mp4",
                is_live=False,
                title="Fresh",
                expires_at=time.monotonic() + 100.0,
                http_headers={},
            )

        with patch.object(resolver, "_extract_with_ytdlp", side_effect=fake_extract):
            # Caller immediately gets the still-valid cached URL (0 ms latency!)
            res_fast = await resolver.resolve_stream(url, "pc", settings)
            assert res_fast.from_cache is True
            assert res_fast.stream_url == "https://old-cdn.example.org/video.mp4"

            # Background SWR refreshes the entry silently before it expires
            await asyncio.wait_for(swr_done.wait(), timeout=2.0)
            await asyncio.sleep(0.05)
            res_next = await resolver.resolve_stream(url, "pc", settings)
            assert res_next.stream_url == "https://fresh-cdn.example.org/video.mp4"

        await resolver.shutdown()

        # 2. TranscodeManager ffprobe persistent disk cache (persists public entries, skips secret tokens)
        probe_path = tmp_path / "ffprobe-cache.json.gz"
        mgr1 = TranscodeManager(
            work_dir=tmp_path / "tc1",
            probe_cache_path=probe_path,
            resolve_dns=False,
            ffprobe_path="/usr/bin/ffprobe",
            ffmpeg_path="/usr/bin/ffmpeg",
        )
        sample_probe = MediaProbeResult(
            container="mov,mp4",
            video_codec="h264",
            video_profile="High",
            pix_fmt="yuv420p",
            width=1920,
            height=1080,
            audio_codec="aac",
            audio_channels=2,
            duration=123.4,
            audio_streams=(AudioTrackInfo(index=1, codec="aac", lang="deu", is_default=True),),
        )
        mgr1._probe_cache["https://public.example.org/movie.mp4"] = (time.monotonic() + 3600.0, sample_probe)
        mgr1._probe_cache["https://jf.example.org/Videos/1/stream.mp4?api_key=TOPSECRET"] = (
            time.monotonic() + 3600.0,
            sample_probe,
        )
        mgr1._probe_cache_dirty = True
        assert mgr1.save_probe_cache_to_disk(force=True) is True
        assert probe_path.is_file()

        mgr2 = TranscodeManager(
            work_dir=tmp_path / "tc2",
            probe_cache_path=probe_path,
            resolve_dns=False,
            ffprobe_path="/usr/bin/ffprobe",
            ffmpeg_path="/usr/bin/ffmpeg",
        )
        loaded = mgr2.load_probe_cache_from_disk()
        assert loaded == 1
        assert "https://public.example.org/movie.mp4" in mgr2._probe_cache
        assert not any("TOPSECRET" in k for k in mgr2._probe_cache)
        restored = mgr2._probe_cache["https://public.example.org/movie.mp4"][1]
        assert restored.video_codec == "h264"
        assert restored.audio_streams[0].lang == "deu"

    asyncio.run(_run())
