from __future__ import annotations

import gzip
import json
import re
import time
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
from fastapi.testclient import TestClient

from app.main import create_app
from app.media_cache import SerializedJsonCache
from app.models import PlaylistEntrySource, PlaylistSourceConfig, ServerSettings
from app.resolver import ExtractionError, MediaResolver
from app.store import StateStore
from app.telemetry import (
    ServerTelemetry,
    classify_route_group,
    is_compressible_content_type,
)
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_selective_gzip_content_type_rules_and_serialized_json_precompression() -> None:
    """SelectiveGZipMiddleware must compress text/JSON/M3U8 ONLY and NEVER touch video/audio/image/SSE."""
    for ct in (
        "application/json",
        "application/json; charset=utf-8",
        "application/vnd.apple.mpegurl",
        "application/x-mpegurl",
        "text/html; charset=utf-8",
        "text/vtt",
        "text/css",
        "application/javascript",
        "image/svg+xml",
    ):
        assert is_compressible_content_type(ct) is True, f"Expected compressible: {ct}"

    for ct in (
        "video/mp2t",
        "video/mp4",
        "audio/mpeg",
        "audio/aac",
        "image/jpeg",
        "image/png",
        "image/webp",
        "application/octet-stream",
        "text/event-stream",
        "",
        None,
    ):
        assert is_compressible_content_type(ct) is False, f"Expected NOT compressible: {ct}"

    # Verify SerializedJsonCache pre-compresses payloads >= 1024 B once and reuses cached bytes
    jcache = SerializedJsonCache(max_entries=8)
    big_obj = {"items": [{"id": i, "title": f"Track {i} - VR-Video Telemetry Test"} for i in range(40)]}
    calls = {"n": 0}

    def _build() -> dict:
        calls["n"] += 1
        return big_obj

    raw1, gz1, etag1, hit1 = jcache.get_or_serialize_with_gzip("catalog", "fp1", _build)
    raw2, gz2, etag2, hit2 = jcache.get_or_serialize_with_gzip("catalog", "fp1", _build)
    assert calls["n"] == 1
    assert hit1 is False and hit2 is True
    assert etag1 == etag2 and etag1.startswith('"')
    assert gz1 is not None and gz2 == gz1
    assert len(gz1) < len(raw1)
    assert gzip.decompress(gz1) == raw1


def test_selective_gzip_e2e_compresses_catalog_and_m3u8_but_never_binary_media(tmp_path: Path) -> None:
    """Verify live HTTP responses: catalog.json & large .m3u8 gzip cleanly while .ts / .mp4 stay raw."""
    data_dir = tmp_path / "state_gzip"
    ytdlp_dir = tmp_path / "ytdlp_gzip"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    master_url = "https://cdn.example.org/hls/long-playlist.m3u8"
    mp4_url = "https://cdn.example.org/vod/movie.mp4"
    # Create enough playlist entries so /api/v1/catalog.json exceeds 1024 B
    entries = [
        PlaylistEntrySource(url=master_url, title="Long Live HLS", mediaType="live"),
        PlaylistEntrySource(url=mp4_url, title="Direct MP4 Video", mediaType="video"),
    ] + [
        PlaylistEntrySource(
            url=f"https://cdn.example.org/vod/track_{i}.mp4",
            title=f"Catalog Filler Track Number {i:03d}",
            mediaType="video",
        )
        for i in range(30)
    ]
    store.save_playlist_sources([PlaylistSourceConfig(id="main", title="Main", entries=entries)])

    long_manifest = "#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:2\n" + "".join(
        f"#EXTINF:2.0,\nsegment_{i:04d}.ts\n" for i in range(80)
    )
    assert len(long_manifest.encode("utf-8")) > 1500
    ts_payload = b"\x47\x40\x00\x10" + (b"TS_BINARY_DATA__" * 256)  # 4100 bytes
    mp4_payload = b"\x00\x00\x00\x18ftypmp42" + (b"MP4_VIDEO_BYTES_" * 256)

    def handler(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        if u == master_url:
            return httpx.Response(
                200,
                text=long_manifest,
                headers={"Content-Type": "application/vnd.apple.mpegurl"},
            )
        if u.endswith(".ts"):
            return httpx.Response(
                200,
                content=ts_payload,
                headers={"Content-Type": "video/mp2t", "Content-Length": str(len(ts_payload))},
            )
        if u == mp4_url:
            return httpx.Response(
                200,
                content=mp4_payload,
                headers={"Content-Type": "video/mp4", "Content-Length": str(len(mp4_payload))},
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
        # 1. Pre-compressed JSON catalog returns gzip + ETag + Vary and supports 304 Not Modified
        r_cat = client.get("/api/v1/catalog.json", headers={**traefik, "Accept-Encoding": "gzip"})
        assert r_cat.status_code == 200
        assert r_cat.headers.get("content-encoding") == "gzip"
        assert "accept-encoding" in (r_cat.headers.get("vary") or "").lower()
        etag = r_cat.headers.get("etag")
        assert etag
        assert len(r_cat.json()["playlists"][0]["items"]) >= 32

        r_304 = client.get(
            "/api/v1/catalog.json",
            headers={**traefik, "Accept-Encoding": "gzip", "If-None-Match": etag},
        )
        assert r_304.status_code == 304

        # 2. Large .m3u8 manifest IS compressed with gzip by SelectiveGZipMiddleware
        r_m = client.get("/api/v1/m/pc/0", headers=traefik, follow_redirects=False)
        assert r_m.status_code == 302
        m3u8_path = r_m.headers["location"].replace("https://vrvideo.bls-isp.net", "")
        r_pl = client.get(m3u8_path, headers={**traefik, "Accept-Encoding": "gzip"})
        assert r_pl.status_code == 200
        assert r_pl.headers.get("content-encoding") == "gzip"
        assert "#EXTM3U" in r_pl.text

        # 3. Binary .ts segment MUST NOT be gzipped even with Accept-Encoding: gzip!
        seg_m = re.search(r"https://vrvideo\.bls-isp\.net(/api/v1/hls/[A-Za-z0-9_-]+\.ts)", r_pl.text)
        assert seg_m is not None
        r_ts = client.get(seg_m.group(1), headers={**traefik, "Accept-Encoding": "gzip"})
        assert r_ts.status_code == 200
        assert r_ts.headers.get("content-encoding") is None
        assert r_ts.content == ts_payload

        # 4. Direct binary .mp4 stream MUST NOT be gzipped even with Accept-Encoding: gzip!
        r_mp4 = client.get("/api/v1/m/pc/1", headers={**traefik, "Accept-Encoding": "gzip"})
        assert r_mp4.status_code == 200
        assert r_mp4.headers.get("content-encoding") is None
        assert r_mp4.content == mp4_payload


def test_hls_segment_prefetch_warms_live_latest_and_vod_first_segment(tmp_path: Path) -> None:
    """Verify HLS background prefetch warms the next segment so even the 1st player GET is a RAM HIT."""
    data_dir = tmp_path / "state_prefetch"
    ytdlp_dir = tmp_path / "ytdlp_prefetch"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    live_url = "https://tv.example.org/live/stream.m3u8"
    vod_url = "https://vod.example.org/hls/movie.m3u8"
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="pf",
                title="Prefetch",
                entries=[
                    PlaylistEntrySource(url=live_url, title="Live Stream", mediaType="live"),
                    PlaylistEntrySource(url=vod_url, title="VOD HLS", mediaType="video"),
                ],
            )
        ]
    )

    hits: dict[str, int] = {}
    seg_data = {
        "live_1.ts": b"LIVE_SEG_1" * 128,
        "live_2.ts": b"LIVE_SEG_2" * 128,
        "live_3.ts": b"LIVE_SEG_3" * 128,
        "vod_1.ts": b"VOD_SEG_1_" * 128,
        "vod_2.ts": b"VOD_SEG_2_" * 128,
    }

    def handler(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        hits[u] = hits.get(u, 0) + 1
        if u == live_url:
            return httpx.Response(
                200,
                text=(
                    "#EXTM3U\n#EXT-X-TARGETDURATION:2\n"
                    "#EXTINF:2.0,\nlive_1.ts\n"
                    "#EXTINF:2.0,\nlive_2.ts\n"
                    "#EXTINF:2.0,\nlive_3.ts\n"
                ),
                headers={"Content-Type": "application/vnd.apple.mpegurl"},
            )
        if u == vod_url:
            return httpx.Response(
                200,
                text=(
                    "#EXTM3U\n#EXT-X-TARGETDURATION:4\n"
                    "#EXTINF:4.0,\nvod_1.ts\n"
                    "#EXTINF:4.0,\nvod_2.ts\n"
                    "#EXT-X-ENDLIST\n"
                ),
                headers={"Content-Type": "application/vnd.apple.mpegurl"},
            )
        for name, body in seg_data.items():
            if u.endswith("/" + name):
                return httpx.Response(
                    200,
                    content=body,
                    headers={"Content-Type": "video/mp2t", "Content-Length": str(len(body))},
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
    # Explicitly turn on HLS prefetch for this test
    app.state.runtime.enable_hls_prefetch = True
    traefik = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net"}

    with TestClient(app, client=("10.88.0.1", 40000)) as client:
        # 1. Live playlist -> should prefetch the LAST segment (live_3.ts)
        r_live = client.get("/api/v1/m/pc/0", headers=traefik, follow_redirects=False)
        assert r_live.status_code == 302
        live_pl_path = r_live.headers["location"].replace("https://vrvideo.bls-isp.net", "")
        pl_live = client.get(live_pl_path, headers=traefik)
        assert pl_live.status_code == 200
        live_segs = re.findall(r"https://vrvideo\.bls-isp\.net(/api/v1/hls/[A-Za-z0-9_-]+\.ts)", pl_live.text)
        assert len(live_segs) == 3

        # Wait briefly for the background prefetch task to populate HlsAssetRamCache
        deadline = time.monotonic() + 2.0
        while hits.get("https://tv.example.org/live/live_3.ts", 0) == 0 and time.monotonic() < deadline:
            time.sleep(0.02)
        # Allow task coroutine to finish storing entry in cache
        time.sleep(0.05)

        r_live_last = client.get(live_segs[-1], headers=traefik)
        assert r_live_last.status_code == 200
        assert r_live_last.content == seg_data["live_3.ts"]
        assert r_live_last.headers.get("x-vrvideo-cache") == "HIT"
        assert hits["https://tv.example.org/live/live_3.ts"] == 1

        # 2. VOD playlist (#EXT-X-ENDLIST) -> should prefetch the FIRST segment (vod_1.ts)
        r_vod = client.get("/api/v1/m/pc/1", headers=traefik, follow_redirects=False)
        assert r_vod.status_code == 302
        vod_pl_path = r_vod.headers["location"].replace("https://vrvideo.bls-isp.net", "")
        pl_vod = client.get(vod_pl_path, headers=traefik)
        assert pl_vod.status_code == 200
        vod_segs = re.findall(r"https://vrvideo\.bls-isp\.net(/api/v1/hls/[A-Za-z0-9_-]+\.ts)", pl_vod.text)
        assert len(vod_segs) == 2

        deadline = time.monotonic() + 2.0
        while hits.get("https://vod.example.org/hls/vod_1.ts", 0) == 0 and time.monotonic() < deadline:
            time.sleep(0.02)
        time.sleep(0.05)

        r_vod_first = client.get(vod_segs[0], headers=traefik)
        assert r_vod_first.status_code == 200
        assert r_vod_first.content == seg_data["vod_1.ts"]
        assert r_vod_first.headers.get("x-vrvideo-cache") == "HIT"
        assert hits["https://vod.example.org/hls/vod_1.ts"] == 1


def test_live_telemetry_endpoints_error_grouping_clear_and_prometheus(tmp_path: Path) -> None:
    """Verify TelemetryMiddleware, /internal/telemetry, /internal/analytics, error redaction/clear & Prometheus."""
    assert classify_route_group("/api/v1/hls/abc.ts") == "hls_proxy"
    assert classify_route_group("/api/v1/m/pc/0") == "media_resolve"
    assert classify_route_group("/api/v1/r") == "media_resolve"
    assert classify_route_group("/api/v1/transcode/job1/index.m3u8") == "transcode"
    assert classify_route_group("/api/v1/rooms/0/program.m3u8") == "transcode"
    assert classify_route_group("/api/v1/catalog.json") == "catalog_api"
    assert classify_route_group("/api/v1/rooms/0/state.json") == "catalog_api"
    assert classify_route_group("/healthz") == "other"

    data_dir = tmp_path / "state_tel"
    ytdlp_dir = tmp_path / "ytdlp_tel"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    failing_hls = "https://broken.example.org/live/dead.m3u8?token=SUPERSECRETTOKEN123"
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="tel",
                title="Tel",
                entries=[PlaylistEntrySource(url=failing_hls, title="Dead Channel", mediaType="live")],
            )
        ]
    )

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Upstream down")

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    resolver.resolve_stream = AsyncMock(side_effect=ExtractionError("Sign in to confirm you're not a bot"))  # type: ignore[method-assign]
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
        auth = {"X-VRVideo-Internal-Token": app.state.runtime.internal_token}

        # Generate catalog_api 200 + 304 traffic
        c1 = client.get("/api/v1/catalog.json", headers=traefik)
        assert c1.status_code == 200
        etag = c1.headers["etag"]
        c2 = client.get("/api/v1/catalog.json", headers={**traefik, "If-None-Match": etag})
        assert c2.status_code == 304

        # Generate repeated ExtractionError on /api/v1/r (should group count=2 and strip secret token!)
        secret_url = "https://youtube.com/watch?v=dQw4w9WgXcQ&token=TOPSECRET999"
        e1 = client.get("/api/v1/r/pc", params={"u": secret_url}, headers=traefik)
        e2 = client.get("/api/v1/r/pc", params={"u": secret_url}, headers=traefik)
        assert e1.status_code == 502 and e2.status_code == 502

        # Direct unit check of telemetry error ringbuffer redaction (no path/query/token leaks)
        app.state.runtime.telemetry.record_error(
            source="hls-proxy",
            status_code=503,
            message="Upstream HLS returned HTTP 503.",
            url_or_host=failing_hls,
        )

        # Inspect /api/v1/internal/telemetry
        tel_resp = client.get("/api/v1/internal/telemetry", headers=auth)
        assert tel_resp.status_code == 200
        tel = tel_resp.json()
        assert tel["live"]["totalRequests"] >= 4
        assert tel["live"]["totalEgressBytes"] > 0
        assert tel["statusCounts"]["2xx"] >= 1
        assert tel["statusCounts"]["304"] >= 1
        assert tel["statusCounts"]["502"] >= 2
        assert tel["latency"]["catalog_api"]["count5m"] >= 2
        assert tel["latency"]["media_resolve"]["count5m"] >= 2
        assert tel["system"]["uptimeSeconds"] >= 0
        assert tel["system"]["tmpTotalBytes"] > 0

        # Recent errors must be grouped, privacy-safe (ONLY hostname, zero tokens/query strings!)
        errs = tel["recentErrors"]
        assert len(errs) >= 2
        serialized_errs = json.dumps(errs)
        assert "SUPERSECRETTOKEN123" not in serialized_errs
        assert "TOPSECRET999" not in serialized_errs
        yt_err = next((e for e in errs if e["host"] == "youtube.com"), None)
        assert yt_err is not None
        assert yt_err["count"] == 2
        assert yt_err["statusCode"] == 502
        hls_err = next((e for e in errs if e["host"] == "broken.example.org"), None)
        assert hls_err is not None
        assert hls_err["statusCode"] == 503

        # /api/v1/internal/analytics embeds the same "telemetry" payload for NS8 Cockpit Status.vue
        an_resp = client.get("/api/v1/internal/analytics", headers=auth)
        assert an_resp.status_code == 200
        an = an_resp.json()
        assert "telemetry" in an and isinstance(an["telemetry"], dict)
        assert an["telemetry"]["live"]["totalRequests"] >= 4

        # Prometheus /api/v1/internal/metrics exposes all v2.18.0 gauges & counters
        prom = client.get("/api/v1/internal/metrics", headers=auth).text
        for metric_name in (
            "vrvideo_active_streams",
            "vrvideo_sse_clients",
            "vrvideo_egress_bytes_total",
            "vrvideo_egress_mbps",
            "vrvideo_cache_saved_bytes_total",
            'vrvideo_http_status_total{code_class="2xx"}',
            'vrvideo_http_status_total{code_class="304"}',
            'vrvideo_http_status_total{code_class="5xx"}',
            "vrvideo_event_loop_lag_ms",
            "vrvideo_recent_errors_distinct",
            'vrvideo_request_latency_p50_ms{group="catalog_api"}',
            'vrvideo_request_latency_p95_ms{group="catalog_api"}',
        ):
            assert metric_name in prom, f"Missing Prometheus metric: {metric_name}"

        # Clear grouped telemetry error log via POST /api/v1/internal/cache {"action":"clear","scope":"errors"}
        clr = client.post(
            "/api/v1/internal/cache",
            json={"action": "clear", "scope": "errors"},
            headers=auth,
        )
        assert clr.status_code == 200
        clr_body = clr.json()
        assert clr_body["ok"] is True
        assert clr_body["cleared"]["errors"] >= 2

        tel_after = client.get("/api/v1/internal/telemetry", headers=auth).json()
        assert tel_after["recentErrors"] == []


def test_ns8_container_tuning_tmpfs_http2_and_action_scripts() -> None:
    """Guard v2.18.0 deployment optimizations in Containerfile, vrvideo.service, requirements.txt & NS8 actions."""
    containerfile = (REPO_ROOT / "ns8-vrvideo" / "backend" / "Containerfile").read_text(encoding="utf-8")
    assert "--backlog" in containerfile and "2048" in containerfile
    assert "--timeout-keep-alive" in containerfile and "30" in containerfile
    assert "--no-access-log" in containerfile

    service_unit = (
        REPO_ROOT / "ns8-vrvideo" / "imageroot" / "systemd" / "user" / "vrvideo.service"
    ).read_text(encoding="utf-8")
    assert "--tmpfs /tmp:rw,noexec,nosuid,size=640m" in service_unit

    requirements = (REPO_ROOT / "ns8-vrvideo" / "backend" / "requirements.txt").read_text(encoding="utf-8")
    assert "httpx[http2]" in requirements
    assert "h2>=" in requirements

    get_analytics_action = (
        REPO_ROOT / "ns8-vrvideo" / "imageroot" / "actions" / "get-analytics" / "10run"
    ).read_text(encoding="utf-8")
    assert '"telemetry"' in get_analytics_action

    manage_cache_action = (
        REPO_ROOT / "ns8-vrvideo" / "imageroot" / "actions" / "manage-cache" / "10run"
    ).read_text(encoding="utf-8")
    assert '"errors"' in manage_cache_action


def test_server_telemetry_bounded_error_ringbuffer_and_offload_math() -> None:
    """Ensure ServerTelemetry caps distinct error records at 40 and computes offloadFactor & percentiles accurately."""
    t_mono = [100.0]
    t_wall = [1_700_000_000.0]
    tel = ServerTelemetry(clock=lambda: t_mono[0], wall_clock=lambda: t_wall[0])

    # Insert 55 distinct errors -> ringbuffer must evict oldest and stay <= 40 (and snapshot returns top 25)
    for i in range(55):
        t_wall[0] += 1.0
        tel.record_error(source="hls-proxy", status_code=502, message=f"Err {i}", url_or_host=f"https://h{i}.example.org/x")

    # Record egress + saved bytes -> 10 MB out, 8 MB saved => 5.0x offload & 80.0% saved
    tel.record_egress_bytes(10_000_000)
    tel.record_request("hls_proxy", 200, 12.0)
    tel.record_request("hls_proxy", 200, 20.0)
    tel.record_request("hls_proxy", 200, 80.0)
    tel.record_loop_lag(4.5)

    snap = tel.snapshot(
        hls_stats={"entries": 5, "bytes": 1024, "hits": 40, "misses": 10, "coalesced": 12, "evictions": 0, "bytesSaved": 6_000_000},
        vod_stats={"entries": 2, "bytes": 512, "hits": 8, "misses": 2, "coalesced": 3, "evictions": 0, "bytesSaved": 2_000_000},
        local_seg_stats={"entries": 0, "bytes": 0, "hits": 0, "misses": 0},
        radio_hub_stats={"activeChannels": 1, "activeSubscribers": 12, "sharedJoins": 11, "upstreamOpens": 1},
        dns_stats={"entries": 4, "hits": 19, "misses": 1},
        json_stats={"entries": 3, "hits": 25, "misses": 5},
        sse_clients=3,
        active_transcodes=1,
        active_program_mixers=0,
        probe_cache_entries=7,
    )
    assert snap["live"]["offloadFactor"] == 5.0
    assert snap["live"]["bandwidthSavedPct"] == 80.0
    assert snap["caches"]["hls"]["hitRatePct"] == 80.0
    assert snap["caches"]["vodRange"]["hitRatePct"] == 80.0
    assert snap["caches"]["dns"]["hitRatePct"] == 95.0
    assert snap["latency"]["hls_proxy"]["p50Ms"] == 20.0
    assert snap["system"]["eventLoopLagMs"] == 4.5
    assert len(snap["recentErrors"]) == 25
    assert snap["recentErrors"][0]["host"] == "h54.example.org"
    assert tel.clear_errors() == 40
