"""v2.4.3 regression tests: Windows AVPro MediaFoundation absolute HLS URLs & 48 kHz AAC clamp."""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from app import PROTOCOL_VERSION, SERVER_VERSION
from app.live_ingest import LiveChannelManager
from app.main import _rewrite_local_m3u8_to_absolute, create_app
from app.models import ServerSettings
from app.resolver import MediaResolver, ResolvedStream
from app.store import StateStore
from app.transcoder import TranscodeJob, TranscodeManager
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]
NS8_ROOT = REPO_ROOT / "ns8-vrvideo"

TRAEFIK_HEADERS = {
    "X-Forwarded-Proto": "https",
    "X-Forwarded-Host": "vrvideo.bls-isp.net",
    "X-Forwarded-For": "198.51.100.55",
}


class _StubResolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        return ResolvedStream(
            stream_url="https://cdn.example.com/music/track.mp3",
            media_type="audio" if audio_only else "video",
            content_type="audio/mpeg" if audio_only else "video/mp4",
            is_live=False,
            title="Stub Track",
            expires_at=time.monotonic() + 300,
            http_headers={},
        )


# ---------------------------------------------------------------------------
# 1. NS8 v2.4.3 Version Verification (Unity VPM >= 2.4.2)
# ---------------------------------------------------------------------------


def test_v243_ns8_versions_and_vpm_stays_242(tmp_path: Path) -> None:
    assert SERVER_VERSION == "2.12.0"
    assert PROTOCOL_VERSION == 1

    ui_pkg = json.loads((NS8_ROOT / "ui" / "package.json").read_text(encoding="utf-8"))
    assert ui_pkg["version"] == "2.12.0"

    vpm_pkg = json.loads((REPO_ROOT / "packages" / "com.vrvideo.player" / "package.json").read_text(encoding="utf-8"))
    assert tuple(int(p) for p in vpm_pkg["version"].split(".")[:3]) >= (2, 4, 2)

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_StubResolver(updater),
        updater=updater,
        enable_background_tasks=False,
    )
    with TestClient(app) as client:
        assert client.get("/api/v1/health").json()["serverVersion"] == "2.12.0"
        assert client.get("/api/v1/config.json").json()["serverVersion"] == "2.12.0"
        sw = client.get("/sw.js")
        assert sw.status_code == 200
        assert "VR-Video v2.12.0" in sw.text
        assert "vrvideo-shell-v2120" in sw.text


# ---------------------------------------------------------------------------
# 2. Direct Unit Tests for _rewrite_local_m3u8_to_absolute
# ---------------------------------------------------------------------------


def test_rewrite_local_m3u8_to_absolute_handles_segments_tags_and_newlines() -> None:
    raw = (
        "#EXTM3U\r\n"
        "#EXT-X-VERSION:7\r\n"
        "#EXT-X-TARGETDURATION:4\r\n"
        '#EXT-X-MAP:URI="init.mp4"\r\n'
        '#EXT-X-KEY:METHOD=AES-128,URI="enc.key",IV=0x00000001\r\n'
        '#EXT-X-KEY:METHOD=AES-128,URI="https://keys.example.org/k1"\r\n'
        "#EXTINF:4.0,\r\n"
        "seg_00000.ts\r\n"
        "#EXTINF:4.0,\r\n"
        "./seg_00001.ts\r\n"
        "#EXTINF:4.0,\r\n"
        "https://already.example.org/seg_00002.ts\r\n"
        "http://legacy.example.org/seg_00003.ts\r\n"
        "#EXT-X-ENDLIST\r\n"
    )
    # Intentionally omit trailing slash on base_dir_url to verify normalization
    base_dir = "https://vrvideo.bls-isp.net/api/v1/transcode/abcdef0123456789abcdef01"
    rewritten = _rewrite_local_m3u8_to_absolute(raw, base_dir)

    assert rewritten.endswith("\n")
    assert "\r" not in rewritten
    lines = rewritten.splitlines()
    assert lines == [
        "#EXTM3U",
        "#EXT-X-VERSION:7",
        "#EXT-X-TARGETDURATION:4",
        f'#EXT-X-MAP:URI="{base_dir}/init.mp4"',
        f'#EXT-X-KEY:METHOD=AES-128,URI="{base_dir}/enc.key",IV=0x00000001',
        '#EXT-X-KEY:METHOD=AES-128,URI="https://keys.example.org/k1"',
        "#EXTINF:4.0,",
        f"{base_dir}/seg_00000.ts",
        "#EXTINF:4.0,",
        f"{base_dir}/seg_00001.ts",
        "#EXTINF:4.0,",
        "https://already.example.org/seg_00002.ts",
        "http://legacy.example.org/seg_00003.ts",
        "#EXT-X-ENDLIST",
    ]

    # Without trailing newline -> preserves absence of trailing newline
    no_nl = _rewrite_local_m3u8_to_absolute("#EXTM3U\nseg_00000.ts", base_dir + "/")
    assert no_nl == f"#EXTM3U\n{base_dir}/seg_00000.ts"
    assert not no_nl.endswith("\n")
    assert _rewrite_local_m3u8_to_absolute("", base_dir) == ""


# ---------------------------------------------------------------------------
# 3. serve_transcoded_hls_asset (GET & HEAD) Absolute URLs & Content-Length
# ---------------------------------------------------------------------------


def test_serve_transcoded_hls_asset_rewrites_to_https_and_exact_head_content_length(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    StateStore(data_dir).save_settings(
        ServerSettings(
            enableAudioDsp=True,
            enableAutoLoudnessNorm=True,
            enableCrossPlatformPrewarm=False,
        )
    )
    updater = YtdlpUpdater(ytdlp_dir)
    tc_mgr = TranscodeManager(
        work_dir=tmp_path / "transcode",
        dns_resolver=lambda _: ["93.184.216.34"],
        ffmpeg_path="/usr/bin/ffmpeg",
    )

    job_key = tc_mgr.compute_audio_dsp_job_key(
        "https://cdn.example.com/music/track.mp3",
        normalize_audio=True,
        is_video=False,
    )
    job_dir = tc_mgr.work_dir / job_key
    job_dir.mkdir(parents=True, exist_ok=True)
    raw_playlist = (
        "#EXTM3U\n"
        "#EXT-X-VERSION:3\n"
        "#EXT-X-TARGETDURATION:4\n"
        "#EXT-X-MEDIA-SEQUENCE:0\n"
        "#EXTINF:4.000000,\n"
        "seg_00000.ts\n"
        "#EXTINF:4.000000,\n"
        "seg_00001.ts\n"
        "#EXT-X-ENDLIST\n"
    )
    pl_file = job_dir / "index.m3u8"
    seg_file = job_dir / "seg_00000.ts"
    seg_bytes = b"\x47" * 1880
    pl_file.write_text(raw_playlist, encoding="utf-8")
    seg_file.write_bytes(seg_bytes)

    fake_job = TranscodeJob(
        job_key=job_key,
        source_url="https://cdn.example.com/music/track.mp3",
        output_dir=job_dir,
        playlist_path=pl_file,
        target_height=0,
        audio_lang="auto",
        created_at=time.monotonic(),
        last_accessed=time.monotonic(),
        completed=True,
    )

    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_StubResolver(updater),
        updater=updater,
        transcode_manager=tc_mgr,
        enable_background_tasks=False,
    )

    with TestClient(app, client=("10.0.2.2", 54321)) as client:
        # Full Windows AVPro flow: /api/v1/dyn/pc/{slot} -> 302 -> index.m3u8 with absolute seg URLs
        enq = client.post(
            "/api/v1/rooms/0/enqueue",
            json={"url": "https://cdn.example.com/music/track.mp3", "title": "AVPro Audio", "mediaType": "audio"},
            headers=TRAEFIK_HEADERS,
        )
        assert enq.status_code == 201
        dyn_slot = enq.json()["dynSlot"]

        with patch.object(tc_mgr, "ensure_audio_dsp_job", new=AsyncMock(return_value=fake_job)):
            redir = client.get(f"/api/v1/dyn/pc/{dyn_slot}", headers=TRAEFIK_HEADERS, follow_redirects=False)
            assert redir.status_code == 302
            expected_pl_url = f"https://vrvideo.bls-isp.net/api/v1/transcode/{job_key}/index.m3u8"
            assert redir.headers["location"] == expected_pl_url

        pl_path = f"/api/v1/transcode/{job_key}/index.m3u8"
        r_get = client.get(pl_path, headers=TRAEFIK_HEADERS)
        assert r_get.status_code == 200
        assert "application/vnd.apple.mpegurl" in r_get.headers["content-type"]
        assert f"https://vrvideo.bls-isp.net/api/v1/transcode/{job_key}/seg_00000.ts" in r_get.text
        assert f"https://vrvideo.bls-isp.net/api/v1/transcode/{job_key}/seg_00001.ts" in r_get.text
        # No bare relative segment lines remain
        non_comment_lines = [ln for ln in r_get.text.splitlines() if ln and not ln.startswith("#")]
        assert non_comment_lines == [
            f"https://vrvideo.bls-isp.net/api/v1/transcode/{job_key}/seg_00000.ts",
            f"https://vrvideo.bls-isp.net/api/v1/transcode/{job_key}/seg_00001.ts",
        ]
        assert int(r_get.headers["content-length"]) == len(r_get.content)
        assert len(r_get.content) > len(raw_playlist.encode("utf-8"))

        # HEAD on playlist returns exact rewritten byte length and empty body
        r_head = client.head(pl_path, headers=TRAEFIK_HEADERS)
        assert r_head.status_code == 200
        assert r_head.content == b""
        assert "application/vnd.apple.mpegurl" in r_head.headers["content-type"]
        assert int(r_head.headers["content-length"]) == len(r_get.content)

        # HEAD & GET on .ts segment return exact segment byte length
        seg_path = f"/api/v1/transcode/{job_key}/seg_00000.ts"
        r_seg_head = client.head(seg_path, headers=TRAEFIK_HEADERS)
        assert r_seg_head.status_code == 200
        assert r_seg_head.content == b""
        assert int(r_seg_head.headers["content-length"]) == len(seg_bytes)

        r_seg_get = client.get(seg_path, headers=TRAEFIK_HEADERS)
        assert r_seg_get.status_code == 200
        assert r_seg_get.content == seg_bytes
        assert int(r_seg_get.headers["content-length"]) == len(seg_bytes)


# ---------------------------------------------------------------------------
# 4. get_live_channel_playlist & get_live_channel_segment (GET & HEAD)
# ---------------------------------------------------------------------------


def test_live_dj_playlist_rewrites_segments_and_map_uri_with_exact_head_content_length(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    StateStore(data_dir).save_settings(ServerSettings(enableLiveIngest=True, enableCrossPlatformPrewarm=False))
    live_mgr = LiveChannelManager(data_dir, stale_seconds=60.0)
    updater = YtdlpUpdater(ytdlp_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_StubResolver(updater),
        updater=updater,
        live_manager=live_mgr,
        enable_background_tasks=False,
    )

    with TestClient(app, client=("10.0.2.2", 54321)) as client:
        tok = app.state.runtime.internal_token
        r_create = client.post(
            "/api/v1/internal/live/channels",
            headers={"X-VRVideo-Internal-Token": tok, **TRAEFIK_HEADERS},
            json={"slug": "main-stage", "title": "Main Stage DJ"},
        )
        assert r_create.status_code == 201
        stream_key = r_create.json()["streamKey"]

        dj_playlist = (
            "#EXTM3U\n"
            "#EXT-X-VERSION:7\n"
            "#EXT-X-TARGETDURATION:2\n"
            '#EXT-X-MAP:URI="init.mp4"\n'
            "#EXTINF:2.0,\n"
            "seg_00001.ts\n"
            "#EXTINF:2.0,\n"
            "seg_00002.ts\n"
        )
        init_bytes = b"ftypisom" + b"\x00" * 120
        seg1_bytes = b"\x47" * 940

        assert (
            client.put(
                "/api/v1/live/ingest/main-stage/index.m3u8",
                headers={"Authorization": f"Bearer {stream_key}", **TRAEFIK_HEADERS},
                content=dj_playlist.encode("utf-8"),
            ).status_code
            == 200
        )
        assert (
            client.put(
                "/api/v1/live/ingest/main-stage/init.mp4",
                headers={"Authorization": f"Bearer {stream_key}", **TRAEFIK_HEADERS},
                content=init_bytes,
            ).status_code
            == 200
        )
        assert (
            client.put(
                "/api/v1/live/ingest/main-stage/seg_00001.ts",
                headers={"Authorization": f"Bearer {stream_key}", **TRAEFIK_HEADERS},
                content=seg1_bytes,
            ).status_code
            == 200
        )

        # GET playlist rewrites both #EXT-X-MAP:URI="init.mp4" and relative seg_*.ts
        r_get = client.get("/api/v1/live/main-stage/index.m3u8", headers=TRAEFIK_HEADERS)
        assert r_get.status_code == 200
        assert '#EXT-X-MAP:URI="https://vrvideo.bls-isp.net/api/v1/live/main-stage/init.mp4"' in r_get.text
        assert "https://vrvideo.bls-isp.net/api/v1/live/main-stage/seg_00001.ts" in r_get.text
        assert "https://vrvideo.bls-isp.net/api/v1/live/main-stage/seg_00002.ts" in r_get.text
        assert int(r_get.headers["content-length"]) == len(r_get.content)

        # HEAD playlist matches rewritten Content-Length exactly
        r_head = client.head("/api/v1/live/main-stage/index.m3u8", headers=TRAEFIK_HEADERS)
        assert r_head.status_code == 200
        assert r_head.content == b""
        assert int(r_head.headers["content-length"]) == len(r_get.content)

        # HEAD & GET segments match exact Content-Length
        for seg_name, expected_bytes in (("init.mp4", init_bytes), ("seg_00001.ts", seg1_bytes)):
            r_sh = client.head(f"/api/v1/live/main-stage/{seg_name}", headers=TRAEFIK_HEADERS)
            assert r_sh.status_code == 200
            assert r_sh.content == b""
            assert int(r_sh.headers["content-length"]) == len(expected_bytes)

            r_sg = client.get(f"/api/v1/live/main-stage/{seg_name}", headers=TRAEFIK_HEADERS)
            assert r_sg.status_code == 200
            assert r_sg.content == expected_bytes
            assert int(r_sg.headers["content-length"]) == len(expected_bytes)


# ---------------------------------------------------------------------------
# 5. proxy_hls_asset Emits Strictly Full https://<host>/api/v1/hls/... URLs
# ---------------------------------------------------------------------------


def test_proxy_hls_asset_always_emits_full_https_urls_behind_podman_proxy(tmp_path: Path) -> None:
    master_m3u8 = (
        "#EXTM3U\n"
        "#EXT-X-STREAM-INF:BANDWIDTH=2000000,RESOLUTION=1280x720\n"
        "variants/720p.m3u8\n"
    )
    media_m3u8 = (
        "#EXTM3U\n"
        "#EXT-X-TARGETDURATION:4\n"
        '#EXT-X-MAP:URI="init.mp4"\n'
        '#EXT-X-KEY:METHOD=AES-128,URI="dec.key"\n'
        "#EXTINF:4.0,\n"
        "chunk_000.ts\n"
        "#EXT-X-ENDLIST\n"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://origin.example.org/hls/master.m3u8":
            return httpx.Response(200, text=master_m3u8, headers={"Content-Type": "application/vnd.apple.mpegurl"})
        if url == "https://origin.example.org/hls/variants/720p.m3u8":
            return httpx.Response(200, text=media_m3u8, headers={"Content-Type": "application/vnd.apple.mpegurl"})
        return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_StubResolver(updater),
        updater=updater,
        enable_background_tasks=False,
        http_client=mock_client,
    )

    with TestClient(app, client=("10.0.2.2", 54321)) as client:
        entry = app.state.runtime.hls_proxy.register(
            "https://origin.example.org/hls/master.m3u8",
            kind="playlist",
            ext="m3u8",
            platform="pc",
        )
        r_master = client.get(f"/api/v1/hls/{entry.token}.m3u8", headers=TRAEFIK_HEADERS)
        assert r_master.status_code == 200
        master_uris = [ln for ln in r_master.text.splitlines() if ln and not ln.startswith("#")]
        assert len(master_uris) == 1
        assert re.fullmatch(r"https://vrvideo\.bls-isp\.net/api/v1/hls/[A-Za-z0-9_-]+\.m3u8", master_uris[0])

        media_path = master_uris[0].replace("https://vrvideo.bls-isp.net", "")
        r_media = client.get(media_path, headers=TRAEFIK_HEADERS)
        assert r_media.status_code == 200
        assert re.search(
            r'#EXT-X-MAP:URI="https://vrvideo\.bls-isp\.net/api/v1/hls/[A-Za-z0-9_-]+\.mp4"',
            r_media.text,
        )
        assert re.search(
            r'#EXT-X-KEY:METHOD=AES-128,URI="https://vrvideo\.bls-isp\.net/api/v1/hls/[A-Za-z0-9_-]+\.key"',
            r_media.text,
        )
        seg_uris = [ln for ln in r_media.text.splitlines() if ln and not ln.startswith("#")]
        assert len(seg_uris) == 1
        assert re.fullmatch(r"https://vrvideo\.bls-isp\.net/api/v1/hls/[A-Za-z0-9_-]+\.ts", seg_uris[0])


# ---------------------------------------------------------------------------
# 6. All 3 ffmpeg HLS Commands Enforce -ar 48000 & Bumped DSP Job Key Prefixes
# ---------------------------------------------------------------------------


def _assert_aac_48khz(cmd: list[str]) -> None:
    ca_idx = cmd.index("-c:a")
    assert cmd[ca_idx + 1] == "aac"
    ar_idx = cmd.index("-ar")
    assert cmd[ar_idx + 1] == "48000"


def test_all_three_ffmpeg_hls_commands_enforce_48khz_and_v2_job_keys(tmp_path: Path) -> None:
    mgr = TranscodeManager(
        work_dir=tmp_path / "tc",
        dns_resolver=lambda _: ["93.184.216.34"],
        ffmpeg_path="/usr/bin/ffmpeg",
        ffprobe_path="/usr/bin/ffprobe",
    )
    out = tmp_path / "out"

    # 1. Mobile H.264/AAC HLS transcode
    cmd_mobile = mgr.build_ffmpeg_hls_command("https://cdn.example.com/movie.mkv", out, target_height=720)
    _assert_aac_48khz(cmd_mobile)

    # 2. Audio DSP HLS transcode (loudnorm audio-only, video stream-copy, video+speed, karaoke vocal_reduce)
    for kwargs in (
        {"normalize_audio": True, "is_video": False},
        {"normalize_audio": True, "is_video": True},
        {"normalize_audio": True, "playback_speed": 1.25, "is_video": True},
        {"vocal_reduce": True, "pitch_semitones": -2, "normalize_audio": True, "is_video": False},
    ):
        cmd_dsp = mgr.build_audio_dsp_hls_command("https://cdn.example.com/media.mp4", out, **kwargs)
        _assert_aac_48khz(cmd_dsp)

    # 3. Legacy Vocal-Reduced HLS transcode
    cmd_vr = mgr.build_vocal_reduced_hls_command("https://cdn.example.com/song.mp3", out)
    _assert_aac_48khz(cmd_vr)

    # Job key prefixes bumped to v2 to bypass stale 96 kHz /tmp caches
    url = "https://cdn.example.com/song.mp3"
    vr_key = mgr.compute_vocal_reduce_job_key(url)
    expected_vr_v2 = hashlib.sha256(f"vocal-reduce-v2|{url}".encode("utf-8")).hexdigest()[:24]
    legacy_vr_v1 = hashlib.sha256(f"vocal-reduce|{url}".encode("utf-8")).hexdigest()[:24]
    assert vr_key == expected_vr_v2
    assert vr_key != legacy_vr_v1

    dsp_key = mgr.compute_audio_dsp_job_key(url, normalize_audio=True, is_video=False)
    expected_dsp_v2 = hashlib.sha256(
        f"audio-dsp-v2|{url}|vr=0|pitch=0|speed=1|norm=1|vid=0".encode("utf-8")
    ).hexdigest()[:24]
    legacy_dsp_v1 = hashlib.sha256(
        f"audio-dsp|{url}|vr=0|pitch=0|speed=1|norm=1|vid=0".encode("utf-8")
    ).hexdigest()[:24]
    assert dsp_key == expected_dsp_v2
    assert dsp_key != legacy_dsp_v1
