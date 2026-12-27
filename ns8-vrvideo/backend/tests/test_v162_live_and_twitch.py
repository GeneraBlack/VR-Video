from __future__ import annotations

import asyncio
import json
import re
import time
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
import yt_dlp
from fastapi.testclient import TestClient

from app.catalog import CatalogManager
from app.hls_proxy import (
    MAX_HLS_MANIFEST_BYTES,
    HlsProxyStore,
    is_hls_resolved,
    is_ip_bound_stream_url,
    rewrite_hls_manifest,
    strip_cross_origin_auth_headers,
)
from app.main import create_app
from app.models import PlaylistEntrySource, PlaylistSourceConfig, ServerSettings
from app.portal_html import PORTAL_HTML
from app.resolver import (
    AVAILABLE_AT_SAFETY_BUFFER_SECONDS,
    MAX_AVAILABLE_AT_WAIT_SECONDS,
    ExtractionError,
    MediaResolver,
    ResolvedStream,
    _extract_available_at,
    detect_media_type_from_url,
    infer_media_type_hint,
    select_format_expression,
)
from app.search import LiveSearchService, extract_twitch_channel
from app.security import UnsafeUrlError
from app.store import StateStore
from app.updater import YtdlpUpdater


class _FakeProc:
    def __init__(self, *, returncode: int = 0, stdout: bytes = b"", stderr: bytes = b"") -> None:
        self.returncode = returncode
        self._stdout = stdout
        self._stderr = stderr

    async def communicate(self):
        return self._stdout, self._stderr

    def kill(self) -> None:
        pass

    async def wait(self) -> int:
        return self.returncode


# ---------------------------------------------------------------------------
# 1. HLS helpers, HlsProxyStore, and manifest rewriter
# ---------------------------------------------------------------------------


def test_hls_helpers_distinguish_ip_bound_and_hls_streams() -> None:
    assert is_ip_bound_stream_url("https://manifest.googlevideo.com/api/manifest/hls_variant/id/1/index.m3u8") is True
    assert is_ip_bound_stream_url("https://rr1---sn-abc.googlevideo.com/videoplayback?id=1") is True
    assert is_ip_bound_stream_url("https://googlevideo.com/live.m3u8") is True

    assert is_ip_bound_stream_url("https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/abc.m3u8") is False
    assert is_ip_bound_stream_url("https://media.public.example/Videos/1/master.m3u8") is False
    assert is_ip_bound_stream_url("https://cdn.example.com/live/stream.m3u8") is False
    assert is_ip_bound_stream_url("https://notgooglevideo.com/live.m3u8") is False

    hls_by_ct = ResolvedStream(
        stream_url="https://manifest.googlevideo.com/api/manifest/hls_variant/id/1",
        media_type="live",
        content_type="application/vnd.apple.mpegurl",
        is_live=True,
        title="YT Live",
        expires_at=time.monotonic() + 60,
        http_headers={},
    )
    hls_by_alt_ct = ResolvedStream(
        stream_url="https://cdn.example.com/live",
        media_type="live",
        content_type="application/x-mpegurl; charset=utf-8",
        is_live=True,
        title="Alt CT",
        expires_at=time.monotonic() + 60,
        http_headers={},
    )
    hls_by_path = ResolvedStream(
        stream_url="https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/abc.m3u8?sig=1",
        media_type="live",
        content_type="application/octet-stream",
        is_live=True,
        title="Twitch",
        expires_at=time.monotonic() + 60,
        http_headers={},
    )
    mp4_stream = ResolvedStream(
        stream_url="https://cdn.example.com/movie.mp4",
        media_type="video",
        content_type="video/mp4",
        is_live=False,
        title="MP4",
        expires_at=time.monotonic() + 60,
        http_headers={},
    )

    assert is_hls_resolved(hls_by_ct) is True
    assert is_hls_resolved(hls_by_alt_ct) is True
    assert is_hls_resolved(hls_by_path) is True
    assert is_hls_resolved(mp4_stream) is False


def test_hls_proxy_store_dedupe_ttl_eviction_and_header_sanitization() -> None:
    now = [1000.0]
    store = HlsProxyStore(
        max_entries=16,
        playlist_ttl_seconds=1800.0,
        segment_ttl_seconds=180.0,
        clock=lambda: now[0],
    )

    e1 = store.register(
        "https://manifest.googlevideo.com/api/manifest/hls_variant/a/index.m3u8",
        kind="playlist",
        ext="m3u8",
        headers={
            "User-Agent": "VRVideo/1.6.2",
            "Referer": "https://www.youtube.com/",
            "Authorization": "Bearer TOPSECRET",
            "X-Arbitrary-Secret": "dropme",
            "Cookie": "sid=same-origin-token",
            "Origin": "bad\r\ninjection",
        },
        platform="android",
    )
    # v2.19.0: same-origin scoped Cookie is allowed in HLS forwarding (e.g. TikTok tt_chain_token),
    # while Authorization, unknown headers, and CRLF injections are stripped; cross-origin hops strip Cookie.
    assert e1.headers == {
        "User-Agent": "VRVideo/1.6.2",
        "Referer": "https://www.youtube.com/",
        "Cookie": "sid=same-origin-token",
    }
    assert strip_cross_origin_auth_headers(
        e1.headers,
        e1.url,
        "https://other-cdn.example.com/seg.ts",
    ) == {
        "User-Agent": "VRVideo/1.6.2",
        "Referer": "https://www.youtube.com/",
    }
    assert len(e1.token) >= 16

    # Dedupe by (url, kind) returns same token without adding a duplicate entry
    e1_again = store.register(
        "https://manifest.googlevideo.com/api/manifest/hls_variant/a/index.m3u8",
        kind="playlist",
        ext="m3u8",
        platform="android",
    )
    assert e1_again.token == e1.token
    assert len(store) == 1

    seg = store.register(
        "https://rr1---sn.googlevideo.com/videoplayback?sq=1",
        kind="segment",
        ext="ts",
        platform="pc",
    )
    assert seg.token != e1.token
    assert len(store) == 2

    # Advance 200s -> segment (180s TTL) expires, playlist (1800s TTL) stays alive
    now[0] += 200.0
    assert store.get(seg.token) is None
    assert store.get(e1.token) is not None

    # Advance past 1800s -> playlist expires too
    now[0] += 1700.0
    assert store.get(e1.token) is None

    # Bounded LRU eviction at max_entries=16
    tokens = []
    for idx in range(20):
        ent = store.register(f"https://cdn.example.com/seg_{idx}.ts", kind="segment", ext="ts")
        tokens.append(ent.token)
    assert len(store) == 16
    assert store.get(tokens[0]) is None
    assert store.get(tokens[-1]) is not None


def test_rewrite_hls_manifest_rewrites_all_tags_and_blocks_unsafe_schemes() -> None:
    store = HlsProxyStore()
    master = (
        "#EXTM3U\n"
        '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="aac",NAME="English",DEFAULT=YES,URI="audio/index.m3u8"\n'
        '#EXT-X-I-FRAME-STREAM-INF:BANDWIDTH=86000,URI="/iframe/index.m3u8"\n'
        "#EXT-X-STREAM-INF:BANDWIDTH=2500000,RESOLUTION=1280x720\n"
        "variants/720p.m3u8\n"
        "#EXT-X-STREAM-INF:BANDWIDTH=4500000,RESOLUTION=1920x1080\n"
        "https://manifest.googlevideo.com/api/manifest/hls_playlist/1080/index.m3u8\n"
    )
    rewritten_master = rewrite_hls_manifest(
        master,
        base_url="https://manifest.googlevideo.com/api/manifest/hls_variant/master.m3u8",
        public_base="https://relay.example.com",
        store=store,
        platform="android",
    )
    assert "manifest.googlevideo.com" not in rewritten_master
    assert "variants/720p.m3u8" not in rewritten_master
    m3u8_links = re.findall(r"https://relay\.example\.com/api/v1/hls/([A-Za-z0-9_-]+)\.m3u8", rewritten_master)
    assert len(m3u8_links) == 4
    resolved_urls = {store.get(tok).url for tok in m3u8_links if store.get(tok)}
    assert resolved_urls == {
        "https://manifest.googlevideo.com/api/manifest/hls_variant/audio/index.m3u8",
        "https://manifest.googlevideo.com/iframe/index.m3u8",
        "https://manifest.googlevideo.com/api/manifest/hls_variant/variants/720p.m3u8",
        "https://manifest.googlevideo.com/api/manifest/hls_playlist/1080/index.m3u8",
    }

    media_pl = (
        "#EXTM3U\n"
        "#EXT-X-TARGETDURATION:4\n"
        '#EXT-X-MAP:URI="init.mp4"\n'
        '#EXT-X-KEY:METHOD=AES-128,URI="https://keys.example.com/decrypt?id=7"\n'
        "#EXTINF:4.0,\n"
        "seg_001.m4s\n"
        "#EXTINF:4.0,\n"
        "https://rr1---sn.googlevideo.com/videoplayback?id=live&sq=42\n"
        "#EXTINF:4.0,\n"
        "audio_001.aac\n"
    )
    rewritten_media = rewrite_hls_manifest(
        media_pl,
        base_url="https://manifest.googlevideo.com/live/720p.m3u8",
        public_base="https://relay.example.com/",
        store=store,
        platform="pc",
    )
    assert re.search(r'#EXT-X-MAP:URI="https://relay\.example\.com/api/v1/hls/[A-Za-z0-9_-]+\.mp4"', rewritten_media)
    assert re.search(r'#EXT-X-KEY:METHOD=AES-128,URI="https://relay\.example\.com/api/v1/hls/[A-Za-z0-9_-]+\.key"', rewritten_media)
    assert re.search(r"https://relay\.example\.com/api/v1/hls/[A-Za-z0-9_-]+\.m4s", rewritten_media)
    assert re.search(r"https://relay\.example\.com/api/v1/hls/[A-Za-z0-9_-]+\.ts", rewritten_media)
    assert re.search(r"https://relay\.example\.com/api/v1/hls/[A-Za-z0-9_-]+\.aac", rewritten_media)
    assert "googlevideo.com" not in rewritten_media

    for bad_manifest in (
        "#EXTM3U\n#EXTINF:4.0,\nfile:///etc/passwd\n",
        '#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="javascript:alert(1)"\n',
    ):
        with pytest.raises(UnsafeUrlError):
            rewrite_hls_manifest(
                bad_manifest,
                base_url="https://manifest.googlevideo.com/live/master.m3u8",
                public_base="https://relay.example.com",
                store=store,
            )


def test_hls_dvr_live_window_trimming_and_playlist_eviction_protection() -> None:
    from app.hls_proxy import trim_live_hls_dvr_window

    # 1. Oversized live DVR manifest (like ZDF 2,700 segments) trimmed cleanly to 36 segments
    seg_blocks = [
        "#EXTM3U",
        "#EXT-X-VERSION:3",
        "#EXT-X-TARGETDURATION:4",
        "#EXT-X-MEDIA-SEQUENCE:233000",
    ]
    for i in range(120):
        if i == 10:
            seg_blocks.append('#EXT-X-KEY:METHOD=AES-128,URI="https://cdn.example.com/rot.key"')
            seg_blocks.append("#EXT-X-DISCONTINUITY")
        seg_blocks.append("#EXTINF:4.000,")
        seg_blocks.append(f"https://cdn.example.com/seg_{i}.ts")
    big_live = "\n".join(seg_blocks) + "\n"

    trimmed = trim_live_hls_dvr_window(big_live, max_segments=36, trigger_segments=44)
    assert "#EXT-X-MEDIA-SEQUENCE:233084" in trimmed  # 233000 + (120 - 36)
    assert "#EXT-X-DISCONTINUITY-SEQUENCE:1" in trimmed
    assert '#EXT-X-KEY:METHOD=AES-128,URI="https://cdn.example.com/rot.key"' in trimmed
    assert trimmed.count("#EXTINF:") == 36
    assert "seg_84.ts" in trimmed
    assert "seg_119.ts" in trimmed
    assert "seg_83.ts" not in trimmed

    # 2. VOD (#EXT-X-ENDLIST) and LL-HLS (#EXT-X-PART:) playlists MUST NEVER be trimmed
    vod_manifest = big_live + "#EXT-X-ENDLIST\n"
    assert trim_live_hls_dvr_window(vod_manifest, max_segments=36, trigger_segments=44) == vod_manifest
    ll_hls = big_live.replace("#EXTINF:4.000,", '#EXT-X-PART:DURATION=0.5,URI="p.m4s"\n#EXTINF:4.000,', 1)
    assert trim_live_hls_dvr_window(ll_hls, max_segments=36, trigger_segments=44) == ll_hls

    # 3. Active playlist tokens survive segment flood at max_entries cap
    small_store = HlsProxyStore(max_entries=16, playlist_ttl_seconds=1800.0, segment_ttl_seconds=180.0)
    pl_entry = small_store.register("https://cdn.example.com/live/master.m3u8", kind="playlist", ext="m3u8")
    for idx in range(50):
        small_store.register(f"https://cdn.example.com/live/seg_{idx}.ts", kind="segment", ext="ts")
    assert small_store.get(pl_entry.token) is not None
    assert len(small_store) == 16


# ---------------------------------------------------------------------------
# 2. End-to-end HLS Proxy vs Twitch Direct Bypass + SSRF + Size Cap
# ---------------------------------------------------------------------------


class _LiveSwitchResolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        if "twitch.tv/" in source_url:
            return ResolvedStream(
                stream_url="https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/twitch_live.m3u8",
                media_type="live",
                content_type="application/vnd.apple.mpegurl",
                is_live=True,
                title="Twitch Channel Live",
                expires_at=time.monotonic() + 60,
                http_headers={"User-Agent": "VRVideoTest"},
            )
        if "youtube.com/live/" in source_url or "yt-live" in source_url:
            return ResolvedStream(
                stream_url="https://manifest.googlevideo.com/api/manifest/hls_variant/id/ytlive/index.m3u8",
                media_type="live",
                content_type="application/vnd.apple.mpegurl",
                is_live=True,
                title="YouTube Live",
                expires_at=time.monotonic() + 60,
                http_headers={"User-Agent": "VRVideoTest"},
            )
        return ResolvedStream(
            stream_url="https://cdn.example.com/vod.mp4",
            media_type="video",
            content_type="video/mp4",
            is_live=False,
            title="VOD",
            expires_at=time.monotonic() + 300,
            http_headers={},
        )


def test_twitch_bypasses_proxy_while_youtube_live_proxies_hls_e2e(tmp_path: Path) -> None:
    master_body = (
        "#EXTM3U\n"
        "#EXT-X-STREAM-INF:BANDWIDTH=2000000,RESOLUTION=1280x720\n"
        "https://manifest.googlevideo.com/api/manifest/hls_playlist/720/index.m3u8\n"
    )
    media_body = (
        "#EXTM3U\n"
        "#EXT-X-TARGETDURATION:2\n"
        "#EXTINF:2.0,\n"
        "https://rr1---sn.googlevideo.com/videoplayback?sq=101\n"
        "#EXTINF:2.0,\n"
        "https://rr1---sn.googlevideo.com/xss_seg.ts\n"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://manifest.googlevideo.com/api/manifest/hls_variant/id/ytlive/index.m3u8":
            return httpx.Response(200, text=master_body, headers={"Content-Type": "application/vnd.apple.mpegurl"})
        if url == "https://manifest.googlevideo.com/api/manifest/hls_playlist/720/index.m3u8":
            return httpx.Response(200, text=media_body, headers={"Content-Type": "application/vnd.apple.mpegurl"})
        if url == "https://rr1---sn.googlevideo.com/videoplayback?sq=101":
            if request.headers.get("range") == "bytes=0-3":
                return httpx.Response(
                    206,
                    content=b"TS01",
                    headers={
                        "Content-Type": "video/mp2t",
                        "Content-Range": "bytes 0-3/8",
                        "Accept-Ranges": "bytes",
                        "Content-Length": "4",
                    },
                )
            return httpx.Response(
                200,
                content=b"TS01TS02",
                headers={"Content-Type": "video/mp2t", "Content-Length": "8", "Accept-Ranges": "bytes"},
            )
        if url == "https://rr1---sn.googlevideo.com/xss_seg.ts":
            return httpx.Response(200, content=b"RAWTS", headers={"Content-Type": "text/html"})
        return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(proxyMode=True, relayEnabled=True))
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="live-mix",
                title="Live Streams",
                kind="live",
                entries=[
                    PlaylistEntrySource(url="https://www.twitch.tv/bobross", title="Bob Ross"),
                    PlaylistEntrySource(url="https://www.youtube.com/live/ytlive123", title="YT Live"),
                ],
            )
        ]
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _LiveSwitchResolver(updater)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )

    with TestClient(app) as client:
        # 1. Twitch Live in proxyMode=True + mode=auto MUST redirect directly to ttvnw.net (0% NS8 load)
        tw_slot = client.get("/api/v1/m/android/0", follow_redirects=False)
        assert tw_slot.status_code == 302
        assert tw_slot.headers["location"] == "https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/twitch_live.m3u8"
        assert tw_slot.headers["x-vrvideo-media-type"] == "live"

        tw_relay = client.get(
            "/api/v1/r/pc",
            params={"u": "https://www.twitch.tv/bobross"},
            follow_redirects=False,
        )
        assert tw_relay.status_code == 302
        assert tw_relay.headers["location"] == "https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/twitch_live.m3u8"

        # Explicit mode=proxy forces HLS token proxy even for Twitch
        tw_forced = client.get(
            "/api/v1/r/pc",
            params={"u": "https://www.twitch.tv/bobross", "mode": "proxy"},
            follow_redirects=False,
        )
        assert tw_forced.status_code == 302
        assert "/api/v1/hls/" in tw_forced.headers["location"]
        assert tw_forced.headers["location"].endswith(".m3u8")

        # 2. YouTube Live (IP-bound manifest.googlevideo.com) MUST redirect to /api/v1/hls/{token}.m3u8
        yt_slot = client.get("/api/v1/m/android/1", follow_redirects=False)
        assert yt_slot.status_code == 302
        master_proxy_url = yt_slot.headers["location"]
        assert "/api/v1/hls/" in master_proxy_url and master_proxy_url.endswith(".m3u8")
        assert yt_slot.headers["x-vrvideo-media-type"] == "live"

        # Explicit mode=redirect bypasses HLS proxy for YouTube Live too
        yt_redir = client.get("/api/v1/m/pc/1?mode=redirect", follow_redirects=False)
        assert yt_redir.status_code == 302
        assert yt_redir.headers["location"].startswith("https://manifest.googlevideo.com/")

        # 3. Walk the proxied HLS chain: master.m3u8 -> variant.m3u8 -> .ts segments (GET, Range 206, HEAD)
        master_path = master_proxy_url.replace("http://testserver", "")
        r_head_m3u8 = client.head(master_path)
        assert r_head_m3u8.status_code == 200
        assert "application/vnd.apple.mpegurl" in r_head_m3u8.headers["content-type"]

        r_master = client.get(master_path)
        assert r_master.status_code == 200
        assert "application/vnd.apple.mpegurl" in r_master.headers["content-type"]
        assert r_master.headers["cache-control"] == "no-store"
        assert r_master.headers["x-content-type-options"] == "nosniff"
        assert "googlevideo.com" not in r_master.text

        sub_urls = re.findall(r"http://testserver(/api/v1/hls/[A-Za-z0-9_-]+\.m3u8)", r_master.text)
        assert len(sub_urls) == 1
        r_media = client.get(sub_urls[0])
        assert r_media.status_code == 200
        seg_urls = re.findall(r"http://testserver(/api/v1/hls/[A-Za-z0-9_-]+\.ts)", r_media.text)
        assert len(seg_urls) == 2

        r_seg = client.get(seg_urls[0])
        assert r_seg.status_code == 200
        assert r_seg.headers["content-type"] == "video/mp2t"
        assert r_seg.content == b"TS01TS02"

        r_seg_206 = client.get(seg_urls[0], headers={"Range": "bytes=0-3"})
        assert r_seg_206.status_code == 206
        assert r_seg_206.content == b"TS01"
        assert r_seg_206.headers["content-range"] == "bytes 0-3/8"

        r_seg_head = client.head(seg_urls[0])
        assert r_seg_head.status_code == 200
        assert r_seg_head.headers["content-length"] == "8"

        # Upstream text/html on segment is sanitized to video/mp2t
        r_xss_seg = client.get(seg_urls[1])
        assert r_xss_seg.status_code == 200
        assert r_xss_seg.headers["content-type"] == "video/mp2t"
        assert r_xss_seg.headers["x-content-type-options"] == "nosniff"

        # Unknown token, bad ext, and playlist/segment type confusion -> 404 SLOT_NOT_FOUND
        assert client.get("/api/v1/hls/nonexistenttoken123.m3u8").status_code == 404
        assert client.get("/api/v1/hls/nonexistenttoken123.sh").status_code == 404
        seg_tok = seg_urls[0].rsplit("/", 1)[-1].split(".")[0]
        assert client.get(f"/api/v1/hls/{seg_tok}.m3u8").status_code == 404


def test_hls_proxy_ssrf_redirects_mobile_https_and_manifest_size_cap(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://manifest.googlevideo.com/evil-redirect.m3u8":
            return httpx.Response(302, headers={"Location": "http://127.0.0.1:8080/internal"})
        if url == "https://manifest.googlevideo.com/http-downgrade.m3u8":
            return httpx.Response(302, headers={"Location": "http://cdn.example.com/downgraded.m3u8"})
        if url == "https://manifest.googlevideo.com/huge.m3u8":
            return httpx.Response(
                200,
                content=b"#EXTM3U\n" + (b"A" * (MAX_HLS_MANIFEST_BYTES + 1024)),
                headers={"Content-Type": "application/vnd.apple.mpegurl"},
            )
        if url == "https://manifest.googlevideo.com/ssrf-child.m3u8":
            return httpx.Response(
                200,
                text="#EXTM3U\n#EXTINF:2.0,\nhttp://127.0.0.1:9000/secret.ts\n",
                headers={"Content-Type": "application/vnd.apple.mpegurl"},
            )
        return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    StateStore(data_dir).save_settings(ServerSettings(proxyMode=True))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )

    with TestClient(app) as client:
        hp = app.state.runtime.hls_proxy

        # Redirect to loopback blocked with 400 INVALID_URL
        e_ssrf = hp.register("https://manifest.googlevideo.com/evil-redirect.m3u8", kind="playlist", ext="m3u8", platform="pc")
        r_ssrf = client.get(f"/api/v1/hls/{e_ssrf.token}.m3u8")
        assert r_ssrf.status_code == 400
        assert r_ssrf.json()["error"]["code"] == "INVALID_URL"

        # Android HTTPS downgrade redirect blocked with 400 INVALID_URL
        e_mob = hp.register("https://manifest.googlevideo.com/http-downgrade.m3u8", kind="playlist", ext="m3u8", platform="android")
        r_mob = client.get(f"/api/v1/hls/{e_mob.token}.m3u8")
        assert r_mob.status_code == 400
        assert r_mob.json()["error"]["code"] == "INVALID_URL"

        # Manifest > 2 MB rejected with 502 UPSTREAM_UNAVAILABLE
        e_huge = hp.register("https://manifest.googlevideo.com/huge.m3u8", kind="playlist", ext="m3u8", platform="pc")
        r_huge = client.get(f"/api/v1/hls/{e_huge.token}.m3u8")
        assert r_huge.status_code == 502
        assert r_huge.json()["error"]["code"] == "UPSTREAM_UNAVAILABLE"

        # Child segment pointing to 127.0.0.1 is blocked on fetch with 400 INVALID_URL
        e_child = hp.register("https://manifest.googlevideo.com/ssrf-child.m3u8", kind="playlist", ext="m3u8", platform="pc")
        r_child_pl = client.get(f"/api/v1/hls/{e_child.token}.m3u8")
        assert r_child_pl.status_code == 200
        seg_paths = re.findall(r"http://testserver(/api/v1/hls/[A-Za-z0-9_-]+\.ts)", r_child_pl.text)
        assert len(seg_paths) == 1
        r_seg_ssrf = client.get(seg_paths[0])
        assert r_seg_ssrf.status_code == 400
        assert r_seg_ssrf.json()["error"]["code"] == "INVALID_URL"


# ---------------------------------------------------------------------------
# 3. Proxy HEAD 403/405/501 fallback, stale cache eviction retry, XFF rate limit
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("head_status", [403, 405, 501])
def test_proxy_head_fallback_to_range_get_derives_content_length(tmp_path: Path, head_status: int) -> None:
    seen_methods: list[tuple[str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_methods.append((request.method, request.headers.get("range")))
        if request.method == "HEAD":
            return httpx.Response(head_status)
        if request.method == "GET" and request.headers.get("range") == "bytes=0-0":
            return httpx.Response(
                206,
                content=b"X",
                headers={
                    "Content-Type": "video/mp4",
                    "Content-Range": "bytes 0-0/9876543",
                    "Accept-Ranges": "bytes",
                    "Content-Length": "1",
                },
            )
        return httpx.Response(500)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    StateStore(data_dir).save_settings(ServerSettings(proxyMode=True, relayEnabled=True))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )

    with TestClient(app) as client:
        resp = client.head(
            "/api/v1/r/pc",
            params={"u": "https://cdn.example.com/movie.mp4", "mode": "proxy"},
        )
        assert resp.status_code == 200
        assert resp.headers["content-length"] == "9876543"
        assert resp.headers["accept-ranges"] == "bytes"
        assert resp.headers["content-type"].startswith("video/mp4")
        assert resp.content == b""
        assert seen_methods == [("HEAD", None), ("GET", "bytes=0-0")]


@pytest.mark.parametrize("stale_status", [403, 404, 410])
def test_proxy_evicts_stale_cache_and_reresolves_once(tmp_path: Path, stale_status: int) -> None:
    extract_calls = 0

    class RotatingResolver(MediaResolver):
        def __init__(self, updater: YtdlpUpdater) -> None:
            super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])

        async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
            nonlocal extract_calls
            extract_calls += 1
            ver = extract_calls
            return ResolvedStream(
                stream_url=f"https://cdn.example.com/v{ver}.mp4",
                media_type="video",
                content_type="video/mp4",
                is_live=False,
                title=f"Stream v{ver}",
                expires_at=time.monotonic() + 600,
                http_headers={},
            )

    v1_expired = [False]

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://cdn.example.com/v1.mp4":
            if v1_expired[0]:
                return httpx.Response(stale_status)
            return httpx.Response(200, content=b"VIDEO_V1", headers={"Content-Type": "video/mp4"})
        if url == "https://cdn.example.com/v2.mp4":
            return httpx.Response(200, content=b"VIDEO_V2", headers={"Content-Type": "video/mp4"})
        return httpx.Response(403)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(proxyMode=True, relayEnabled=True, enableCrossPlatformPrewarm=False)
    )
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="vods",
                title="VODs",
                kind="playlist",
                entries=[PlaylistEntrySource(url="https://www.youtube.com/watch?v=stale123", title="Stale Test")],
            )
        ]
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = RotatingResolver(updater)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )

    with TestClient(app) as client:
        # 1. Warm cache via /api/v1/m/pc/0
        r1 = client.get("/api/v1/m/pc/0")
        assert r1.status_code == 200
        assert r1.content == b"VIDEO_V1"
        assert extract_calls == 1

        # 2. Simulate upstream CDN expiring v1.mp4 -> cached hit gets stale_status, evicts & re-resolves ONCE to v2.mp4
        v1_expired[0] = True
        r2 = client.get("/api/v1/m/pc/0")
        assert r2.status_code == 200
        assert r2.content == b"VIDEO_V2"
        assert extract_calls == 2

        # 3. Same resilience on /api/v1/r/android (also test that if fresh re-resolve still fails, it returns 502 once!)
        r3 = client.get("/api/v1/r/android", params={"u": "https://www.youtube.com/watch?v=alwaysbad"})
        # extract_calls becomes 3 (v3.mp4 -> upstream 403, not from cache -> immediate 502, NO retry loop!)
        assert r3.status_code == 502
        assert extract_calls == 3

        # Next request is from cache (v3.mp4 -> 403 -> evicts & retries ONCE to v4.mp4 -> 403 -> 502, stops!)
        r4 = client.get("/api/v1/r/android", params={"u": "https://www.youtube.com/watch?v=alwaysbad"})
        assert r4.status_code == 502
        assert extract_calls == 4


def test_relay_adhoc_uses_x_forwarded_for_and_default_limit_90(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    StateStore(data_dir).save_settings(ServerSettings(relayEnabled=True))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])

    # Default rate limit is now 90/min
    default_app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )
    assert default_app.state.runtime.rate_limiter.max_requests == 90

    # Behind Traefik (peer == 127.0.0.1), distinct X-Forwarded-For IPs get independent buckets
    limited_app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        relay_rate_limit_per_min=2,
    )
    with TestClient(limited_app, client=("127.0.0.1", 51234)) as client:
        hdr_a = {"x-forwarded-for": "198.51.100.10, 127.0.0.1"}
        hdr_b = {"x-forwarded-for": "198.51.100.20"}
        assert client.get("/api/v1/r/pc", params={"u": "https://cdn.example.com/a.mp3"}, headers=hdr_a, follow_redirects=False).status_code == 302
        assert client.get("/api/v1/r/pc", params={"u": "https://cdn.example.com/b.mp3"}, headers=hdr_a, follow_redirects=False).status_code == 302
        assert client.get("/api/v1/r/pc", params={"u": "https://cdn.example.com/c.mp3"}, headers=hdr_a, follow_redirects=False).status_code == 429

        # Player B is NOT throttled by Player A's bucket
        assert client.get("/api/v1/r/pc", params={"u": "https://cdn.example.com/a.mp3"}, headers=hdr_b, follow_redirects=False).status_code == 302


# ---------------------------------------------------------------------------
# 4. Twitch Media Type Hints, Catalog/Room Routing, Resolver Format/TTL/Errors
# ---------------------------------------------------------------------------


def test_infer_media_type_hint_and_direct_passthrough_separation() -> None:
    # Live platform URLs MUST stay None in detect_media_type_from_url so yt-dlp resolves them
    for live_url in (
        "https://www.twitch.tv/bobross",
        "https://twitch.tv/bobross",
        "https://m.twitch.tv/bobross",
        "https://www.twitch.tv/bobross/",
        "https://kick.com/streamer",
        "https://www.youtube.com/live/abc123XYZ",
        "https://www.youtube.com/@LofiGirl/live",
    ):
        assert detect_media_type_from_url(live_url) is None
        assert infer_media_type_hint(live_url) == "live", live_url

    # Clips, VODs, non-channel Twitch/Kick pages, and normal YouTube videos -> "video"
    for vod_url in (
        "https://clips.twitch.tv/FancyClipName",
        "https://www.twitch.tv/videos/123456789",
        "https://www.twitch.tv/bobross/clip/SomeClip",
        "https://www.twitch.tv/bobross/video/12345",
        "https://www.twitch.tv/collections/abc123",
        "https://www.twitch.tv/directory/game/VRChat",
        "https://www.twitch.tv/search?term=vr",
        "https://www.twitch.tv/settings",
        "https://www.twitch.tv/downloads",
        "https://www.twitch.tv/",
        "https://kick.com/video/abc",
        "https://kick.com/streamer/clip/xyz",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/shorts/abc123",
    ):
        assert infer_media_type_hint(vod_url) == "video", vod_url

    assert infer_media_type_hint("https://cdn.example.com/song.mp3") == "audio"
    assert infer_media_type_hint("https://cdn.example.com/stream.m3u8") == "live"


def test_catalog_community_and_rooms_route_twitch_live_to_avpro(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(communityEnabled=True, enableWebRemoteRooms=True))
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="channels",
                title="Channels",
                kind="playlist",
                entries=[
                    PlaylistEntrySource(url="https://www.twitch.tv/bobross", title="Bob Ross"),
                    PlaylistEntrySource(url="https://www.twitch.tv/videos/987654", title="Past Broadcast"),
                ],
            )
        ]
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )

    with TestClient(app) as client:
        cat = client.get("/api/v1/catalog.json").json()
        items = cat["playlists"][0]["items"]
        assert items[0]["mediaType"] == "live"
        assert items[0]["preferredBackend"] == "avpro"
        assert items[1]["mediaType"] == "video"
        assert items[1]["preferredBackend"] == "auto"

        # Community submit auto-detects Twitch Live
        sub = client.post(
            "/api/v1/community/submit",
            json={"url": "https://m.twitch.tv/monstercat", "mediaType": "auto"},
        )
        assert sub.status_code == 201
        assert sub.json()["entry"]["mediaType"] == "live"

        # Room enqueue auto-detects Twitch Live and sets preferredBackend="avpro"
        enq = client.post(
            "/api/v1/rooms/0/enqueue",
            json={"url": "https://www.twitch.tv/lofi_stream", "mediaType": "auto", "preferredBackend": "auto"},
        )
        assert enq.status_code == 201
        item = enq.json()["item"]
        assert item["mediaType"] == "live"
        assert item["preferredBackend"] == "avpro"


def test_resolver_mobile_h264_hls_selector_live_ttl_and_friendly_errors(tmp_path: Path) -> None:
    for plat in ("android", "ios"):
        expr = select_format_expression(plat, audio_only=False, max_height_mobile=720)
        parts = expr.split("/")
        idx_cap = parts.index("best[protocol*=m3u8][url^=https][height<=720]")
        idx_h264 = parts.index("best[protocol*=m3u8][url^=https][vcodec^=avc1][acodec!=none]")
        idx_generic = parts.index("best[protocol*=m3u8][url^=https]")
        assert idx_cap + 1 == idx_h264
        assert idx_h264 + 1 == idx_generic
        # Must parse cleanly in yt-dlp
        yt_dlp.parse_options(["-f", expr])

    async def _run() -> None:
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
        settings = ServerSettings(streamCacheTtlSeconds=900)

        # Live stream cache TTL capped at 60s
        async def spawn_live(*cmd, **kwargs):
            payload = {
                "url": "https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/live.m3u8",
                "title": "Live Now",
                "is_live": True,
                "ext": "mp4",
                "protocol": "m3u8",
            }
            return _FakeProc(returncode=0, stdout=json.dumps(payload).encode("utf-8"))

        before = time.monotonic()
        with patch("asyncio.create_subprocess_exec", side_effect=spawn_live):
            resolved = await resolver.resolve_stream("https://www.twitch.tv/bobross", "android", settings)
        ttl_remaining = resolved.expires_at - before
        assert 45.0 <= ttl_remaining <= 65.0

        # Clean error messages (no raw secrets/details leaked)
        cases = [
            (b"ERROR: [twitch:stream] foo: foo is offline\n", "Twitch channel is currently offline."),
            (b"ERROR: [twitch:stream] foo: The channel is not currently live\n", "Twitch channel is currently offline."),
            (b"ERROR: [youtube] xyz: This live event will begin in 2 hours.\n", "Livestream is currently offline or unavailable."),
            (b"ERROR: [youtube] xyz: live stream recording is not available.\n", "Livestream is currently offline or unavailable."),
            (b"ERROR: [youtube] xyz: Sign in to confirm you're not a bot.\n", "Upstream platform requested verification (bot check)."),
        ]
        for idx, (stderr_bytes, expected_msg) in enumerate(cases):
            async def spawn_err(*cmd, _err=stderr_bytes, **kwargs):
                return _FakeProc(returncode=1, stderr=_err)

            with patch("asyncio.create_subprocess_exec", side_effect=spawn_err):
                with pytest.raises(ExtractionError) as exc_info:
                    await resolver.resolve_stream(f"https://www.twitch.tv/errcase_{idx}", "pc", settings)
                assert str(exc_info.value) == expected_msg

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# 5. Twitch Live Search Lookup & Domain Policy
# ---------------------------------------------------------------------------


def test_search_twitch_channel_extraction_live_offline_and_policy(tmp_path: Path) -> None:
    assert extract_twitch_channel("https://www.twitch.tv/BobRoss") == "bobross"
    assert extract_twitch_channel("https://m.twitch.tv/bob_ross/") == "bob_ross"
    assert extract_twitch_channel("twitch.tv/monstercat") == "monstercat"
    assert extract_twitch_channel("twitch:Lofi_Girl") == "lofi_girl"
    assert extract_twitch_channel("bobross", allow_bare=False) is None
    assert extract_twitch_channel("bobross", allow_bare=True) == "bobross"

    for invalid in (
        "https://clips.twitch.tv/FancyClip",
        "https://www.twitch.tv/videos/123456",
        "https://www.twitch.tv/bobross/clip/Abc",
        "https://www.twitch.tv/directory",
        "a",
        "bad channel name",
    ):
        assert extract_twitch_channel(invalid, allow_bare=True) is None, invalid

    async def _run() -> None:
        seen_cmds: list[tuple[str, ...]] = []

        async def fake_spawn(*cmd, **kwargs):
            seen_cmds.append(cmd)
            target = cmd[-1]
            if target.endswith("/bobross"):
                payload = {
                    "title": "Joy of Painting Marathon",
                    "uploader": "BobRoss",
                    "is_live": True,
                    "thumbnail": "https://static-cdn.jtvnw.net/previews-ttv/live_user_bobross.jpg",
                }
                return _FakeProc(returncode=0, stdout=json.dumps(payload).encode("utf-8"))
            if target.endswith("/offline_ch"):
                return _FakeProc(returncode=1, stderr=b"ERROR: [twitch:stream] offline_ch: offline_ch is offline\n")
            if target.startswith("ytsearch"):
                return _FakeProc(returncode=0, stdout=json.dumps({"entries": []}).encode("utf-8"))
            return _FakeProc(returncode=1, stderr=b"ERROR: unknown\n")

        updater = YtdlpUpdater(tmp_path / "ytdlp")
        svc = LiveSearchService(updater, dns_resolver=lambda _: ["93.184.216.34"])

        with patch("asyncio.create_subprocess_exec", side_effect=fake_spawn):
            # Bare channel lookup under source="twitch"
            res_live = await svc.search("BobRoss", source="twitch", settings=ServerSettings())
            assert res_live.count == 1
            hit = res_live.results[0]
            assert hit.source == "twitch"
            assert hit.sourceId == "twitch"
            assert hit.sourceName == "Twitch"
            assert hit.mediaType == "live"
            assert hit.itemType == "live"
            assert hit.title == "Joy of Painting Marathon"
            assert hit.subtitle == "bobross · LIVE"
            assert hit.url == "https://www.twitch.tv/bobross"
            assert hit.hasThumbnail is True

            # Explicit Twitch URL under source="all" also runs Twitch lookup
            res_all = await svc.search("https://www.twitch.tv/bobross", source="all", settings=ServerSettings())
            assert any(r.source == "twitch" and r.url == "https://www.twitch.tv/bobross" for r in res_all.results)

            # Offline channel returns empty results with friendly warning (no raw stderr)
            res_off = await svc.search("offline_ch", source="twitch", settings=ServerSettings())
            assert res_off.count == 0
            assert "Twitch channel 'offline_ch' is currently offline" in res_off.warnings
            assert "ERROR:" not in " ".join(res_off.warnings)

        # Domain policy blocks Twitch lookup without spawning yt-dlp
        with patch("asyncio.create_subprocess_exec", side_effect=AssertionError("yt-dlp must not run")):
            res_blocked = await svc.search(
                "bobross",
                source="twitch",
                settings=ServerSettings(blockedDomains=["twitch.tv"]),
            )
            assert res_blocked.count == 0

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# 6. Portal HTML Twitch UX & XSS Safety
# ---------------------------------------------------------------------------


def test_portal_html_twitch_support_and_xss_safety() -> None:
    assert "innerHTML" not in PORTAL_HTML
    assert 'data-filter="twitch"' in PORTAL_HTML
    assert ".pill.twitch" in PORTAL_HTML
    assert "TWITCH LIVE" in PORTAL_HTML
    assert "normalizeMediaUrl" in PORTAL_HTML
    assert "isTwitchLiveUrl" in PORTAL_HTML
    assert "twitch.tv/kanal" in PORTAL_HTML


# ---------------------------------------------------------------------------
# 7. YouTube available_at pre-roll ad unlock wait
# ---------------------------------------------------------------------------


def test_extract_available_at_and_singleflight_wait(tmp_path: Path) -> None:
    url_18 = "https://rr2.googlevideo.com/videoplayback?itag=18"
    url_hls = "https://manifest.googlevideo.com/api/manifest/hls_playlist/x.m3u8"
    info = {
        "formats": [
            {"format_id": "233", "url": url_hls, "available_at": 1700000000},
            {"format_id": "18", "url": url_18, "available_at": 1700000010},
        ]
    }
    assert _extract_available_at(info, url_18) == 1700000010.0
    assert _extract_available_at(info, url_hls) == 1700000000.0
    assert _extract_available_at({"url": url_18, "available_at": 1700000020}, url_18) == 1700000020.0
    assert _extract_available_at({"url": url_18, "available_at": True}, url_18) == 0.0

    async def _run() -> None:
        sleeps: list[float] = []

        async def fake_sleep(delay: float) -> None:
            sleeps.append(delay)

        now_ts = time.time()
        future_ts = now_ts + 5.0
        past_ts = now_ts - 2.0
        too_far_ts = now_ts + MAX_AVAILABLE_AT_WAIT_SECONDS + 30.0

        async def fake_spawn(*cmd, **kwargs):
            target = cmd[-1]
            if "future" in target:
                av = future_ts
            elif "past" in target:
                av = past_ts
            else:
                av = too_far_ts
            payload = {
                "title": "YT VOD",
                "url": f"https://rr2.googlevideo.com/videoplayback?id={target[-6:]}",
                "vcodec": "avc1.42001E",
                "acodec": "mp4a.40.2",
                "ext": "mp4",
                "is_live": False,
                "available_at": av,
            }
            return _FakeProc(returncode=0, stdout=json.dumps(payload).encode("utf-8"))

        updater = YtdlpUpdater(tmp_path / "ytdlp")
        resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])

        with (
            patch("asyncio.create_subprocess_exec", side_effect=fake_spawn),
            patch("app.resolver.asyncio.sleep", side_effect=fake_sleep),
        ):
            r_future = await resolver.resolve_stream(
                "https://www.youtube.com/watch?v=future12345",
                "pc",
                ServerSettings(),
            )
            assert r_future.available_at == future_ts
            assert len(sleeps) == 1
            assert 4.0 <= sleeps[0] <= 5.0 + AVAILABLE_AT_SAFETY_BUFFER_SECONDS + 0.5

            # Second request hits cache -> no additional sleep
            r_cached = await resolver.resolve_stream(
                "https://www.youtube.com/watch?v=future12345",
                "pc",
                ServerSettings(),
            )
            assert r_cached.from_cache is True
            assert len(sleeps) == 1

            # Past available_at -> zero sleep
            await resolver.resolve_stream(
                "https://www.youtube.com/watch?v=past1234567",
                "pc",
                ServerSettings(),
            )
            assert len(sleeps) == 1

            # Unreasonably distant available_at (> MAX_AVAILABLE_AT_WAIT_SECONDS) -> zero sleep
            await resolver.resolve_stream(
                "https://www.youtube.com/watch?v=toofar12345",
                "pc",
                ServerSettings(),
            )
            assert len(sleeps) == 1

    asyncio.run(_run())
