from __future__ import annotations

import json
import re
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app import DEFAULT_RELAY_USER_AGENT, PROTOCOL_VERSION, SERVER_VERSION
from app.main import (
    _get_client_ip,
    _get_public_base_url,
    _is_trusted_proxy_peer,
    _is_vrchat_trusted_hls_host,
    create_app,
)
from app.models import PlaylistEntrySource, PlaylistSourceConfig, ServerSettings
from app.resolver import MediaResolver, ResolvedStream
from app.store import StateStore
from app.transcoder import TranscodeJob, TranscodeManager
from app.updater import YtdlpUpdater

NS8_ROOT = Path(__file__).resolve().parents[2]


def _make_request(
    peer: str | None,
    *,
    headers: dict[str, str] | None = None,
    scheme: str = "http",
    host: str = "127.0.0.1:8080",
    path: str = "/api/v1/dyn/pc/1",
) -> Request:
    raw_headers: list[tuple[bytes, bytes]] = []
    has_host = False
    for k, v in (headers or {}).items():
        if k.lower() == "host":
            has_host = True
        raw_headers.append((k.lower().encode("latin-1"), v.encode("latin-1")))
    if not has_host:
        raw_headers.append((b"host", host.encode("latin-1")))
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": scheme,
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": raw_headers,
        "client": (peer, 54321) if peer is not None else None,
        "server": ("127.0.0.1", 8080),
    }
    return Request(scope)


class _HlsRoutingResolver(MediaResolver):
    """Deterministic resolver returning Twitch, YouTube Live, Jellyfin HLS, or MP4 streams."""

    def __init__(self, updater: YtdlpUpdater) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        low = source_url.lower()
        if "twitch.tv" in low:
            return ResolvedStream(
                stream_url="https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/twitch_v242.m3u8",
                media_type="live",
                content_type="application/vnd.apple.mpegurl",
                is_live=True,
                title="Twitch Live",
                expires_at=time.monotonic() + 300,
                http_headers={},
            )
        if "youtube.com" in low:
            return ResolvedStream(
                stream_url="https://manifest.googlevideo.com/api/manifest/hls_variant/yt_v242/master.m3u8",
                media_type="live",
                content_type="application/vnd.apple.mpegurl",
                is_live=True,
                title="YouTube Live",
                expires_at=time.monotonic() + 300,
                http_headers={"User-Agent": "Mozilla/5.0"},
            )
        if "jellyfin.example.org" in low or "custom-hls.example.net" in low:
            return ResolvedStream(
                stream_url=source_url,
                media_type="video",
                content_type="application/vnd.apple.mpegurl",
                is_live=False,
                title="External HLS Stream",
                expires_at=time.monotonic() + 300,
                http_headers={},
            )
        return ResolvedStream(
            stream_url="https://cdn.example.com/clip.mp4",
            media_type="video",
            content_type="video/mp4",
            is_live=False,
            title="MP4 Clip",
            expires_at=time.monotonic() + 300,
            http_headers={},
        )


# ---------------------------------------------------------------------------
# 1. Version Bump & Service Worker Verification (v2.4.2)
# ---------------------------------------------------------------------------


def test_v242_versions_and_service_worker(tmp_path: Path) -> None:
    assert SERVER_VERSION == "2.13.6"
    assert PROTOCOL_VERSION == 1

    ui_pkg = json.loads((NS8_ROOT / "ui" / "package.json").read_text(encoding="utf-8"))
    assert ui_pkg["version"] == "2.13.6"

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_HlsRoutingResolver(updater),
        updater=updater,
        enable_background_tasks=False,
    )
    with TestClient(app) as client:
        assert client.get("/api/v1/health").json()["serverVersion"] == "2.13.6"
        assert client.get("/api/v1/config.json").json()["serverVersion"] == "2.13.6"
        sw = client.get("/sw.js")
        assert sw.status_code == 200
        assert "VR-Video v2.13.6" in sw.text
        assert "vrvideo-shell-v2132" in sw.text


# ---------------------------------------------------------------------------
# 2. Podman/Traefik Reverse Proxy Peer Trust & HTTPS Public Base URL
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "peer",
    [
        "127.0.0.1",
        "127.0.1.1",
        "::1",
        "10.0.2.2",
        "10.88.0.1",
        "172.16.0.1",
        "172.17.0.1",
        "192.168.1.10",
        "169.254.1.2",
        "fc00::1",
        "fd12:3456:789a::1",
        "fe80::1",
        "::ffff:10.0.2.2",
        "::ffff:127.0.0.1",
        "::ffff:169.254.1.2",
    ],
)
def test_is_trusted_proxy_peer_accepts_loopback_private_and_link_local(peer: str) -> None:
    assert _is_trusted_proxy_peer(peer) is True


@pytest.mark.parametrize(
    "peer",
    [
        "",
        "   ",
        "testclient",
        "not-an-ip",
        "203.0.113.5",
        "::ffff:203.0.113.5",
        "198.51.100.10",
        "192.0.2.1",
        "93.184.216.34",
        "8.8.8.8",
        "::ffff:8.8.8.8",
        "2001:4860:4860::8888",
        "2001:db8::1",
        "0.0.0.0",
        "255.255.255.255",
    ],
)
def test_is_trusted_proxy_peer_rejects_public_and_invalid_peers(peer: str) -> None:
    assert _is_trusted_proxy_peer(peer) is False


@pytest.mark.parametrize(
    "peer",
    [
        "10.0.2.2",
        "10.88.0.1",
        "169.254.1.2",
        "127.0.0.1",
        "::1",
        "::ffff:10.0.2.2",
    ],
)
def test_get_public_base_url_trusts_podman_and_loopback_peers(peer: str) -> None:
    req = _make_request(
        peer,
        headers={
            "X-Forwarded-Proto": "https",
            "X-Forwarded-Host": "vrvideo.bls-isp.net",
        },
    )
    assert _get_public_base_url(req) == "https://vrvideo.bls-isp.net"


def test_get_public_base_url_falls_back_to_host_header_and_rejects_spoofing_and_malformed_headers() -> None:
    # Public peer 203.0.113.5 MUST NOT be trusted to spoof X-Forwarded-Proto / X-Forwarded-Host
    spoofed = _make_request(
        "203.0.113.5",
        headers={
            "X-Forwarded-Proto": "https",
            "X-Forwarded-Host": "evil.example.com",
            "Host": "internal.local:8080",
        },
    )
    assert _get_public_base_url(spoofed) == "http://internal.local:8080"

    # Trusted peer with X-Forwarded-Proto + Host (without X-Forwarded-Host) emits HTTPS cleanly
    host_only = _make_request(
        "10.0.2.2",
        headers={
            "X-Forwarded-Proto": "https",
            "Host": "vrvideo.bls-isp.net",
        },
    )
    assert _get_public_base_url(host_only) == "https://vrvideo.bls-isp.net"

    # Malformed X-Forwarded-Host / X-Forwarded-Proto rejected even from trusted Podman peer
    for bad_headers in (
        {"X-Forwarded-Proto": "javascript", "X-Forwarded-Host": "vrvideo.bls-isp.net"},
        {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net/evil"},
        {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net\\evil"},
        {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "user@vrvideo.bls-isp.net"},
        {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net evil"},
        {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "vrvideo.bls-isp.net\x00bad"},
    ):
        req = _make_request("10.0.2.2", headers=bad_headers, host="127.0.0.1:8080")
        assert _get_public_base_url(req) == "http://127.0.0.1:8080"


def test_get_client_ip_trusts_podman_bridge_and_rejects_public_spoofing() -> None:
    podman_req = _make_request("10.0.2.2", headers={"X-Forwarded-For": "198.51.100.42, 10.0.2.2"})
    assert _get_client_ip(podman_req) == "198.51.100.42"

    public_req = _make_request("203.0.113.5", headers={"X-Forwarded-For": "198.51.100.42"})
    assert _get_client_ip(public_req) == "203.0.113.5"


def test_podman_bridge_redirects_emit_https_for_transcode_and_live_endpoints(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            enableMobileTranscode=True,
            enableAudioDsp=True,
            enableAutoLoudnessNorm=True,
            enableLiveIngest=True,
            enableWebRemoteRooms=True,
            enableCrossPlatformPrewarm=False,
        )
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _HlsRoutingResolver(updater)
    tc_mgr = TranscodeManager(work_dir=tmp_path / "transcodes", dns_resolver=lambda _: ["93.184.216.34"])
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        transcode_manager=tc_mgr,
        enable_background_tasks=False,
    )

    job_key = "b" * 24
    job_dir = tc_mgr.work_dir / job_key
    job_dir.mkdir(parents=True, exist_ok=True)
    pl_file = job_dir / "index.m3u8"
    pl_file.write_text("#EXTM3U\n#EXT-X-ENDLIST\n", encoding="utf-8")
    fake_job = TranscodeJob(
        job_key=job_key,
        source_url="https://cdn.example.com/clip.mp4",
        output_dir=job_dir,
        playlist_path=pl_file,
        target_height=720,
        audio_lang="auto",
        created_at=time.monotonic(),
        last_accessed=time.monotonic(),
        completed=True,
    )

    traefik_headers = {
        "X-Forwarded-Proto": "https",
        "X-Forwarded-Host": "vrvideo.bls-isp.net",
        "X-Forwarded-For": "198.51.100.77",
    }

    with TestClient(app, client=("10.0.2.2", 54321)) as client:
        # Enqueue a dynamic slot in Room 0 and trigger /api/v1/dyn/pc/{slot} -> MUST redirect to https://
        enq = client.post(
            "/api/v1/rooms/0/enqueue",
            json={"url": "https://cdn.example.com/clip.mp4", "title": "HTTPS Test"},
            headers=traefik_headers,
        )
        assert enq.status_code == 201
        dyn_slot = enq.json()["dynSlot"]

        with patch.object(tc_mgr, "ensure_audio_dsp_job", new=AsyncMock(return_value=fake_job)):
            resp = client.get(
                f"/api/v1/dyn/pc/{dyn_slot}",
                headers=traefik_headers,
                follow_redirects=False,
            )
            assert resp.status_code == 302
            assert resp.headers["location"] == f"https://vrvideo.bls-isp.net/api/v1/transcode/{job_key}/index.m3u8"

        # Live channel listing also emits https://vrvideo.bls-isp.net/...
        tok = app.state.runtime.internal_token
        created = client.post(
            "/api/v1/internal/live/channels",
            json={"slug": "club-stage", "title": "Club Stage", "pullUrl": "https://jellyfin.example.org/live/index.m3u8"},
            headers={"X-VRVideo-Internal-Token": tok, **traefik_headers},
        )
        assert created.status_code == 201
        live_list = client.get("/api/v1/live/channels", headers=traefik_headers)
        assert live_list.status_code == 200
        assert live_list.json()["channels"][0]["playbackUrl"] == "https://vrvideo.bls-isp.net/api/v1/live/club-stage/index.m3u8"

        # Live pull HLS redirect uses https://vrvideo.bls-isp.net/api/v1/hls/...
        live_pull = client.get("/api/v1/live/club-stage/index.m3u8", headers=traefik_headers, follow_redirects=False)
        assert live_pull.status_code == 302
        assert live_pull.headers["location"].startswith("https://vrvideo.bls-isp.net/api/v1/hls/")
        assert live_pull.headers["location"].endswith(".m3u8")


# ---------------------------------------------------------------------------
# 3. Single-Domain Public VRChat World Compatibility for External HLS Streams
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/abc.m3u8", True),
        ("https://ttvnw.net/live.m3u8", True),
        ("https://www.twitch.tv/live.m3u8", True),
        ("https://manifest.googlevideo.com/api/manifest/hls_variant/master.m3u8", True),
        ("https://www.youtube.com/live/master.m3u8", True),
        ("https://vimeo.com/live/master.m3u8", True),
        ("https://skyfire.vimeocdn.com/live/master.m3u8", True),
        ("https://jellyfin.example.org/videos/1/master.m3u8", False),
        ("https://plex.example.net/video/:/transcode/universal/start.m3u8", False),
        ("https://evil-ttvnw.net/v1/playlist/spoof.m3u8", False),
        ("https://stream.akamaized.net/live/master.m3u8", False),
        ("", False),
    ],
)
def test_is_vrchat_trusted_hls_host(url: str, expected: bool) -> None:
    assert _is_vrchat_trusted_hls_host(url) is expected


def test_respond_hls_stream_single_domain_proxy_for_external_hls_and_direct_for_twitch(tmp_path: Path) -> None:
    jf_master = (
        "#EXTM3U\n"
        "#EXT-X-STREAM-INF:BANDWIDTH=2500000,RESOLUTION=1280x720\n"
        "hls1/main.m3u8?api_key=TOPSECRET\n"
    )
    jf_media = (
        "#EXTM3U\n"
        "#EXT-X-TARGETDURATION:4\n"
        "#EXTINF:4.0,\n"
        "seg0.ts?api_key=TOPSECRET\n"
        "#EXT-X-ENDLIST\n"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://jellyfin.example.org/videos/1/master.m3u8":
            return httpx.Response(200, text=jf_master, headers={"Content-Type": "application/vnd.apple.mpegurl"})
        if url == "https://jellyfin.example.org/videos/1/hls1/main.m3u8?api_key=TOPSECRET":
            return httpx.Response(200, text=jf_media, headers={"Content-Type": "application/vnd.apple.mpegurl"})
        if url == "https://jellyfin.example.org/videos/1/hls1/seg0.ts?api_key=TOPSECRET":
            return httpx.Response(200, content=b"JELLYFIN_TS_DATA", headers={"Content-Type": "video/mp2t"})
        return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            enableCrossPlatformPrewarm=False,
        )
    )
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="mixed-hls",
                title="Mixed HLS",
                kind="playlist",
                entries=[
                    PlaylistEntrySource(
                        url="https://jellyfin.example.org/videos/1/master.m3u8",
                        title="Jellyfin HLS",
                        mediaType="video",
                    ),
                    PlaylistEntrySource(
                        url="https://www.twitch.tv/vrchatdj",
                        title="Twitch Live",
                        mediaType="live",
                    ),
                    PlaylistEntrySource(
                        url="https://www.youtube.com/watch?v=ytlive242",
                        title="YouTube Live",
                        mediaType="live",
                    ),
                ],
            )
        ]
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _HlsRoutingResolver(updater)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )

    traefik_headers = {
        "X-Forwarded-Proto": "https",
        "X-Forwarded-Host": "vrvideo.bls-isp.net",
    }

    with TestClient(app, client=("10.88.0.1", 40000)) as client:
        # 1. External non-VRChat-trusted HLS (Jellyfin) with proxyMode=True + mode=auto
        #    MUST proxy through https://vrvideo.bls-isp.net/api/v1/hls/{token}.m3u8
        jf_resp = client.get("/api/v1/m/pc/0", headers=traefik_headers, follow_redirects=False)
        assert jf_resp.status_code == 302
        jf_proxy_url = jf_resp.headers["location"]
        assert re.fullmatch(r"https://vrvideo\.bls-isp\.net/api/v1/hls/[A-Za-z0-9_-]+\.m3u8", jf_proxy_url)

        # Walking the proxied HLS chain stays 100% on https://vrvideo.bls-isp.net/api/v1/hls/...
        master_path = jf_proxy_url.replace("https://vrvideo.bls-isp.net", "")
        r_master = client.get(master_path, headers=traefik_headers)
        assert r_master.status_code == 200
        assert "jellyfin.example.org" not in r_master.text
        assert "TOPSECRET" not in r_master.text
        sub_urls = re.findall(r"https://vrvideo\.bls-isp\.net(/api/v1/hls/[A-Za-z0-9_-]+\.m3u8)", r_master.text)
        assert len(sub_urls) == 1

        r_media = client.get(sub_urls[0], headers=traefik_headers)
        assert r_media.status_code == 200
        assert "jellyfin.example.org" not in r_media.text
        seg_urls = re.findall(r"https://vrvideo\.bls-isp\.net(/api/v1/hls/[A-Za-z0-9_-]+\.ts)", r_media.text)
        assert len(seg_urls) == 1

        r_seg = client.get(seg_urls[0], headers=traefik_headers)
        assert r_seg.status_code == 200
        assert r_seg.content == b"JELLYFIN_TS_DATA"

        # 2. Explicit mode=redirect still redirects directly to external HLS
        jf_redir = client.get("/api/v1/m/pc/0?mode=redirect", headers=traefik_headers, follow_redirects=False)
        assert jf_redir.status_code == 302
        assert jf_redir.headers["location"] == "https://jellyfin.example.org/videos/1/master.m3u8"

        # 3. Globally-trusted Twitch ttvnw.net stays direct 302 in proxyMode=True + mode=auto
        tw_auto = client.get("/api/v1/m/pc/1", headers=traefik_headers, follow_redirects=False)
        assert tw_auto.status_code == 302
        assert tw_auto.headers["location"] == "https://video-weaver.fra02.hls.ttvnw.net/v1/playlist/twitch_v242.m3u8"

        # 4. Twitch with explicit mode=proxy routes through https://vrvideo.bls-isp.net/api/v1/hls/...
        tw_proxy = client.get("/api/v1/m/pc/1?mode=proxy", headers=traefik_headers, follow_redirects=False)
        assert tw_proxy.status_code == 302
        assert re.fullmatch(r"https://vrvideo\.bls-isp\.net/api/v1/hls/[A-Za-z0-9_-]+\.m3u8", tw_proxy.headers["location"])

        # 5. IP-bound YouTube Live (googlevideo.com) routes through https://vrvideo.bls-isp.net/api/v1/hls/...
        yt_live = client.get("/api/v1/m/pc/2", headers=traefik_headers, follow_redirects=False)
        assert yt_live.status_code == 302
        assert re.fullmatch(r"https://vrvideo\.bls-isp\.net/api/v1/hls/[A-Za-z0-9_-]+\.m3u8", yt_live.headers["location"])

    # 6. With proxyMode=False, external HLS still redirects directly
    data_dir_off = tmp_path / "state_off"
    store_off = StateStore(data_dir_off)
    store_off.save_settings(ServerSettings(proxyMode=False, relayEnabled=True, enableCrossPlatformPrewarm=False))
    app_off = create_app(
        data_dir=data_dir_off,
        ytdlp_dir=ytdlp_dir,
        resolver=_HlsRoutingResolver(updater),
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )
    with TestClient(app_off, client=("10.88.0.1", 40000)) as client_off:
        jf_direct = client_off.get(
            "/api/v1/r/pc",
            params={"u": "https://jellyfin.example.org/videos/1/master.m3u8"},
            headers=traefik_headers,
            follow_redirects=False,
        )
        assert jf_direct.status_code == 302
        assert jf_direct.headers["location"] == "https://jellyfin.example.org/videos/1/master.m3u8"


def test_icecast_somafm_proxy_user_agent_head_keepalive_and_range_fallback(tmp_path: Path) -> None:
    """Icecast hosts like SomaFM drop python-httpx UAs, close sockets after HEAD, and reject Range: bytes=0-0."""
    data_dir = tmp_path / "state_icecast"
    ytdlp_dir = tmp_path / "ytdlp_icecast"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="radio-test",
                title="Radio Test",
                entries=[
                    PlaylistEntrySource(
                        url="https://ice1.somafm.com/groovesalad-128-mp3",
                        title="SomaFM: Groove Salad",
                        mediaType="audio",
                    ),
                ],
            )
        ]
    )

    class _IcecastResolver(MediaResolver):
        def __init__(self, upd: YtdlpUpdater) -> None:
            super().__init__(upd, resolve_dns=False)

        async def resolve_stream(
            self,
            source_url: str,
            platform: str,
            settings: ServerSettings,
            *,
            audio_only: bool = False,
            direct_passthrough: bool = False,
            http_client=None,
            _wrapper_depth: int = 0,
        ) -> ResolvedStream:
            return ResolvedStream(
                stream_url=source_url,
                media_type="audio",
                content_type="audio/mpeg",
                is_live=True,
                title="SomaFM: Groove Salad",
                expires_at=time.monotonic() + 60.0,
                http_headers={},
            )

    seen_requests: list[tuple[str, str, str, str]] = []
    stale_socket_state = {"drop_next_get": False}

    def handler(req: httpx.Request) -> httpx.Response:
        ua = req.headers.get("user-agent", "")
        conn = req.headers.get("connection", "")
        rng = req.headers.get("range", "")
        seen_requests.append((req.method, ua, conn, rng))

        # 1. Simulate SomaFM disconnecting python-httpx or empty User-Agent immediately
        if not ua or ua.lower().startswith("python-httpx"):
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")

        # 2. Simulate SomaFM dropping Range: bytes=0-0 on live Icecast streams
        if rng == "bytes=0-0":
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")

        # 3. Simulate a stale pooled keep-alive socket dropping once before Connection: close retry
        if req.method == "GET" and stale_socket_state["drop_next_get"] and conn.lower() != "close":
            stale_socket_state["drop_next_get"] = False
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")

        if req.method == "HEAD":
            return httpx.Response(200, headers={"Content-Type": "audio/mpeg", "icy-br": "128"})

        return httpx.Response(
            200,
            content=b"\xff\xfb\x90\x04SOMAFM_MP3_STREAM",
            headers={"Content-Type": "audio/mpeg", "icy-br": "128"},
        )

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    updater = YtdlpUpdater(ytdlp_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_IcecastResolver(updater),
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )

    with TestClient(app) as client:
        # 1. HEAD must send browser-standard relay User-Agent, Connection: close, and NEVER synthesize Content-Length: 0
        r_head = client.head("/api/v1/m/pc/0")
        assert r_head.status_code == 200
        assert r_head.headers["content-type"].startswith("audio/mpeg")
        assert "content-length" not in r_head.headers
        assert seen_requests[-1][0] == "HEAD"
        assert seen_requests[-1][1] == DEFAULT_RELAY_USER_AGENT
        assert DEFAULT_RELAY_USER_AGENT.startswith("Mozilla/5.0 (")
        assert "Chrome/" in DEFAULT_RELAY_USER_AGENT
        assert seen_requests[-1][2].lower() == "close"

        # 2. GET after stale keep-alive disconnect retries once with Connection: close and succeeds
        stale_socket_state["drop_next_get"] = True
        r_get = client.get("/api/v1/m/pc/0")
        assert r_get.status_code == 200
        assert r_get.content == b"\xff\xfb\x90\x04SOMAFM_MP3_STREAM"
        assert seen_requests[-1][1] == DEFAULT_RELAY_USER_AGENT
        assert seen_requests[-1][2].lower() == "close"

        # 3. Live GET with Range: bytes=0-0 retries cleanly without Range and succeeds
        r_rng = client.get("/api/v1/m/pc/0", headers={"Range": "bytes=0-0"})
        assert r_rng.status_code == 200
        assert r_rng.content == b"\xff\xfb\x90\x04SOMAFM_MP3_STREAM"
        assert seen_requests[-1][3] == ""


def test_hls_proxy_vtt_subtitles_rfc8216_default_dedupe_http_quest_and_validator_feedback(tmp_path: Path) -> None:
    """Verify Free-TV broadcast HLS fixes: .vtt text/vtt, single DEFAULT=YES per group, http:// on Quest in proxyMode, and 404 validator feedback."""
    from app.catalog_validator import ValidationTarget, compute_validation_key

    data_dir = tmp_path / "state_freetv"
    ytdlp_dir = tmp_path / "ytdlp_freetv"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    zdf_http_url = "http://zdf-hls.example.org/de/master.m3u8"
    dead_hls_url = "https://dead-tv.example.org/live/stream.m3u8"
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="freetv-de",
                title="Free-TV DE",
                entries=[
                    PlaylistEntrySource(url=zdf_http_url, title="ZDF HTTP", mediaType="live"),
                    PlaylistEntrySource(url=dead_hls_url, title="Dead TV", mediaType="live"),
                ],
            )
        ]
    )

    master_manifest = (
        "#EXTM3U\n"
        "#EXT-X-VERSION:4\n"
        '#EXT-X-MEDIA:TYPE=AUDIO,LANGUAGE="de",NAME="Deutsch",AUTOSELECT=YES,DEFAULT=YES,GROUP-ID="program_audio",URI="audio1.m3u8"\n'
        '#EXT-X-MEDIA:TYPE=AUDIO,LANGUAGE="de",NAME="Hoerfilm",AUTOSELECT=YES,DEFAULT=YES,GROUP-ID="program_audio",URI="audio2.m3u8"\n'
        '#EXT-X-MEDIA:TYPE=AUDIO,LANGUAGE="de",NAME="Klare Sprache",AUTOSELECT=YES,DEFAULT=YES,GROUP-ID="program_audio",URI="audio3.m3u8"\n'
        '#EXT-X-MEDIA:TYPE=SUBTITLES,LANGUAGE="de",NAME="Deutsch",DEFAULT=YES,AUTOSELECT=YES,GROUP-ID="subs",URI="subs.m3u8"\n'
        '#EXT-X-STREAM-INF:BANDWIDTH=3200000,CODECS="avc1.640020,mp4a.40.2",AUDIO="program_audio",SUBTITLES="subs"\n'
        "720p.m3u8\n"
    )
    subs_manifest = (
        "#EXTM3U\n"
        "#EXT-X-TARGETDURATION:2\n"
        '#EXT-X-PART:DURATION=1.0,URI="part_01.ts"\n'
        '#EXT-X-PRELOAD-HINT:TYPE=PART,URI="part_02.ts"\n'
        "#EXTINF:2.0,\n"
        "sub_001.vtt\n"
    )

    def handler(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        if u == zdf_http_url:
            return httpx.Response(200, text=master_manifest, headers={"Content-Type": "application/vnd.apple.mpegurl"})
        if u == "http://zdf-hls.example.org/de/subs.m3u8":
            return httpx.Response(200, text=subs_manifest, headers={"Content-Type": "application/vnd.apple.mpegurl"})
        if u == "http://zdf-hls.example.org/de/sub_001.vtt":
            return httpx.Response(200, text="WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nHallo Welt\n", headers={"Content-Type": "text/vtt"})
        if u == dead_hls_url:
            return httpx.Response(404, text="Not Found")
        return httpx.Response(200, content=b"TS_DATA", headers={"Content-Type": "video/mp2t"})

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
        # Register targets in validator so live-outcome feedback can be verified
        rt = app.state.runtime
        rt.catalog_validator.sync_source(
            "freetv",
            [
                ValidationTarget(
                    key=compute_validation_key(zdf_http_url),
                    url=zdf_http_url,
                    title="ZDF HTTP",
                    list_id="freetv-de",
                    media_type="live",
                    source_kind="m3u_catalog",
                ),
                ValidationTarget(
                    key=compute_validation_key(dead_hls_url),
                    url=dead_hls_url,
                    title="Dead TV",
                    list_id="freetv-de",
                    media_type="live",
                    source_kind="m3u_catalog",
                ),
            ],
        )

        # 1. Quest/Android with proxyMode=True proxies http:// ZDF cleanly over HTTPS!
        r_q = client.get("/api/v1/m/android/0", headers=traefik, follow_redirects=False)
        assert r_q.status_code == 302
        assert r_q.headers["location"].startswith("https://vrvideo.bls-isp.net/api/v1/hls/")

        # 2. Quest/Android with explicit mode=redirect MUST still reject cleartext http://
        r_redir = client.get("/api/v1/m/android/0?mode=redirect", headers=traefik, follow_redirects=False)
        assert r_redir.status_code == 400

        # 3. Master manifest deduplicates multiple DEFAULT=YES in same GROUP-ID (RFC 8216)
        m_resp = client.get(r_q.headers["location"].replace("https://vrvideo.bls-isp.net", ""), headers=traefik)
        assert m_resp.status_code == 200
        audio_lines = [ln for ln in m_resp.text.splitlines() if ln.startswith("#EXT-X-MEDIA:TYPE=AUDIO")]
        assert sum("DEFAULT=YES" in ln for ln in audio_lines) == 1
        assert sum("DEFAULT=NO" in ln for ln in audio_lines) == 2

        # 4. Subtitle playlist rewrites .vtt to .vtt (text/vtt) and rewrites LL-HLS #EXT-X-PART / #EXT-X-PRELOAD-HINT
        sub_m = re.search(r'#EXT-X-MEDIA:TYPE=SUBTITLES[^\r\n]*URI="https://vrvideo\.bls-isp\.net([^"]+)"', m_resp.text)
        assert sub_m is not None
        sub_resp = client.get(sub_m.group(1), headers=traefik)
        assert sub_resp.status_code == 200
        assert "part_01.ts" not in sub_resp.text
        assert "part_02.ts" not in sub_resp.text
        vtt_m = re.search(r"https://vrvideo\.bls-isp\.net(/api/v1/hls/[A-Za-z0-9_-]+\.vtt)", sub_resp.text)
        assert vtt_m is not None
        vtt_resp = client.get(vtt_m.group(1), headers=traefik)
        assert vtt_resp.status_code == 200
        assert vtt_resp.headers["content-type"].startswith("text/vtt")
        assert "WEBVTT" in vtt_resp.text

        # 5. Dead HLS upstream (404 inside /api/v1/hls/...) records failed verdict in catalog_validator
        r_dead = client.get("/api/v1/m/pc/1", headers=traefik, follow_redirects=False)
        assert r_dead.status_code == 302
        m_dead = client.get(r_dead.headers["location"].replace("https://vrvideo.bls-isp.net", ""), headers=traefik)
        assert m_dead.status_code == 502
        dead_rec = rt.catalog_validator._records.get(compute_validation_key(dead_hls_url))
        assert dead_rec is not None and dead_rec.status == "failed" and "404" in dead_rec.reason


def test_jellyfin_hls_forwards_emby_token_same_origin_only_and_head_omits_zero_content_length(tmp_path: Path) -> None:
    """Verify Jellyfin native HLS sub-playlists/segments receive X-Emby-Token (fixing 401), strip it cross-origin, and HEAD never emits Content-Length: 0."""
    from app.models import ServerListSourceConfig

    data_dir = tmp_path / "state_jf_hls"
    ytdlp_dir = tmp_path / "ytdlp_jf_hls"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            proxyMode=True,
            relayEnabled=True,
            publishRadioCatalog=False,
            enableCrossPlatformPrewarm=False,
        )
    )
    store.save_server_list_sources(
        [
            ServerListSourceConfig(
                id="jf-movies",
                title="JF Movies",
                kind="jellyfin",
                baseUrl="https://jf.example.org",
                apiKey="SECRET_JF_TOKEN_999",
                itemTypes="Movie",
                maxItems=10,
            ),
            ServerListSourceConfig(
                id="jf-music",
                title="JF Music",
                kind="jellyfin",
                baseUrl="https://jf.example.org",
                apiKey="SECRET_JF_TOKEN_999",
                itemTypes="Audio",
                maxItems=10,
            ),
        ]
    )

    seen_auth: list[tuple[str, str, str, str]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        token_hdr = req.headers.get("x-emby-token", "")
        ua_hdr = req.headers.get("user-agent", "")
        seen_auth.append((req.method, url, token_hdr, ua_hdr))

        if "/Items?" in url and "includeItemTypes=Movie" in url:
            return httpx.Response(
                200,
                json={
                    "Items": [
                        {
                            "Id": "mov1",
                            "Name": "Dual Audio HEVC Film",
                            "Type": "Movie",
                            "MediaSources": [
                                {
                                    "Id": "ms1",
                                    "Container": "mkv",
                                    "MediaStreams": [
                                        {"Index": 0, "Type": "Video", "Codec": "hevc", "Height": 1080},
                                        {"Index": 1, "Type": "Audio", "Codec": "dts", "Language": "eng", "IsDefault": True},
                                    ],
                                }
                            ],
                        }
                    ]
                },
            )
        if "/Items?" in url and "includeItemTypes=Audio" in url:
            return httpx.Response(
                200,
                json={
                    "Items": [
                        {
                            "Id": "aud1",
                            "Name": "FLAC Track",
                            "Type": "Audio",
                            "MediaSources": [
                                {
                                    "Id": "msa1",
                                    "Container": "flac",
                                    "MediaStreams": [{"Index": 0, "Type": "Audio", "Codec": "flac"}],
                                }
                            ],
                        }
                    ]
                },
            )
        if "/Videos/mov1/master.m3u8" in url:
            if token_hdr != "SECRET_JF_TOKEN_999":
                return httpx.Response(401, text="Unauthorized master")
            return httpx.Response(
                200,
                text=(
                    "#EXTM3U\n"
                    '#EXT-X-STREAM-INF:BANDWIDTH=4128000,CODECS="avc1.424029,mp4a.40.2"\n'
                    "main.m3u8?MediaSourceId=ms1&VideoCodec=h264\n"
                ),
                headers={"Content-Type": "application/vnd.apple.mpegurl"},
            )
        if "/Videos/mov1/main.m3u8" in url:
            # Jellyfin 10.10+ omits api_key in master.m3u8's relative URI and requires X-Emby-Token
            if token_hdr != "SECRET_JF_TOKEN_999":
                return httpx.Response(401, text="Unauthorized main")
            return httpx.Response(
                200,
                text=(
                    "#EXTM3U\n"
                    "#EXT-X-TARGETDURATION:4\n"
                    "#EXTINF:4.0,\n"
                    "hls1/main/0.ts\n"
                    "#EXTINF:4.0,\n"
                    "https://external-cdn.example.net/ads/1.ts\n"
                ),
                headers={"Content-Type": "application/vnd.apple.mpegurl"},
            )
        if "/Videos/mov1/hls1/main/0.ts" in url:
            if token_hdr != "SECRET_JF_TOKEN_999":
                return httpx.Response(401, text="Unauthorized segment")
            return httpx.Response(200, content=b"TS_OK_SEGMENT", headers={"Content-Type": "video/mp2t"})
        if url == "https://external-cdn.example.net/ads/1.ts":
            # Cross-origin segment MUST NEVER receive Jellyfin X-Emby-Token!
            assert token_hdr == ""
            return httpx.Response(200, content=b"EXT_OK", headers={"Content-Type": "video/mp2t"})
        if "/Audio/aud1/stream.mp3" in url:
            # Jellyfin transcoded audio streams omit Content-Length (chunked / unknown duration)
            assert token_hdr == "SECRET_JF_TOKEN_999"
            if req.method == "HEAD":
                return httpx.Response(200, headers={"Content-Type": "audio/mpeg"})
            return httpx.Response(200, content=b"\xff\xfb\x90\x04MP3_DATA", headers={"Content-Type": "audio/mpeg"})
        if "/Videos/mov1/stream.mp4" in url:
            assert token_hdr == "SECRET_JF_TOKEN_999"
            return httpx.Response(
                200,
                content=b"MP4_BYTES",
                headers={"Content-Type": "video/mp4", "Content-Length": "987654321"},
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
        # 1. Quest/Android Jellyfin HEVC movie -> 302 -> proxied master.m3u8 -> main.m3u8 -> 0.ts all 200!
        r_and = client.get("/api/v1/s/android/0", headers=traefik, follow_redirects=False)
        assert r_and.status_code == 302
        assert r_and.headers.get("x-vrvideo-transcode") == "jellyfin-hls"
        master_path = r_and.headers["location"].replace("https://vrvideo.bls-isp.net", "")

        # HEAD on proxied HLS .m3u8 MUST NOT synthesize Content-Length: 0
        r_m3u8_head = client.head(master_path, headers=traefik)
        assert r_m3u8_head.status_code == 200
        assert "content-length" not in r_m3u8_head.headers

        r_master = client.get(master_path, headers=traefik)
        assert r_master.status_code == 200
        assert "SECRET_JF_TOKEN_999" not in r_master.text
        main_url = [ln.strip() for ln in r_master.text.splitlines() if ln.strip().startswith("https://")][0]
        r_main = client.get(main_url.replace("https://vrvideo.bls-isp.net", ""), headers=traefik)
        assert r_main.status_code == 200
        assert "SECRET_JF_TOKEN_999" not in r_main.text

        seg_urls = [ln.strip() for ln in r_main.text.splitlines() if ln.strip().startswith("https://")]
        assert len(seg_urls) == 2
        r_seg0 = client.get(seg_urls[0].replace("https://vrvideo.bls-isp.net", ""), headers=traefik)
        assert r_seg0.status_code == 200
        assert r_seg0.content == b"TS_OK_SEGMENT"
        r_seg1 = client.get(seg_urls[1].replace("https://vrvideo.bls-isp.net", ""), headers=traefik)
        assert r_seg1.status_code == 200
        assert r_seg1.content == b"EXT_OK"

        # 2. Jellyfin transcoded FLAC->MP3 audio HEAD MUST NOT emit Content-Length: 0
        idx = client.get("/api/v1/server-lists/index.json").json()
        music_list = next(item for item in idx["lists"] if item["id"] == "jf-music")
        music_slot = int(music_list["startSlot"])
        r_aud_head = client.head(f"/api/v1/s/pc/{music_slot}", headers=traefik)
        assert r_aud_head.status_code == 200
        assert r_aud_head.headers["content-type"].startswith("audio/mpeg")
        assert "content-length" not in r_aud_head.headers

        # 3. Direct VOD MP4 HEAD MUST preserve real positive Content-Length & send browser UA + X-Emby-Token
        r_vod_head = client.head("/api/v1/s/pc/0", headers=traefik)
        assert r_vod_head.status_code == 200
        assert r_vod_head.headers.get("content-length") == "987654321"
        assert any(ua == DEFAULT_RELAY_USER_AGENT for _, u, _, ua in seen_auth if "/Videos/mov1/stream.mp4" in u)


def test_upstream_ssl_verification_disabled_for_ytdlp_and_runtime_http_client(tmp_path: Path) -> None:
    """Verify upstream source TLS certificates are ignored by yt-dlp (--no-check-certificates) and AppRuntime._http_client."""
    import ssl

    updater = YtdlpUpdater(tmp_path / "ytdlp")
    cmd1, _ = updater.build_ytdlp_command(["--no-config", "--", "https://broken-cert.example.org/stream3"])
    assert "--no-check-certificates" in cmd1
    assert cmd1.index("--no-check-certificates") < cmd1.index("--")

    # Never duplicate when caller already passes --no-check-certificates
    cmd2, _ = updater.build_ytdlp_command(["--no-config", "--no-check-certificates", "--", "https://broken-cert.example.org/stream3"])
    assert cmd2.count("--no-check-certificates") == 1

    # Default AppRuntime._http_client uses verify=False (ssl.CERT_NONE) so incomplete cert chains never block streams
    data_dir = tmp_path / "state_nossl"
    ytdlp_dir = tmp_path / "ytdlp_nossl"
    StateStore(data_dir).save_settings(ServerSettings(publishRadioCatalog=False, enableCrossPlatformPrewarm=False))
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        enable_background_tasks=False,
    )
    with TestClient(app):
        client = app.state.runtime._http_client
        assert client is not None
        ssl_ctx = getattr(client._transport._pool, "_ssl_context", None)
        assert ssl_ctx is not None
        assert ssl_ctx.verify_mode == ssl.CERT_NONE




