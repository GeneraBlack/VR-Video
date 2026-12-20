from __future__ import annotations

import json
import struct
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app.main import create_app
from app.models import (
    ChapterItem,
    PlaylistEntrySource,
    PlaylistSourceConfig,
    ServerListSourceConfig,
    ServerSettings,
)
from app.resolver import MediaResolver, ResolvedStream
from app.store import StateStore
from app.thumbnails import ThumbnailProxy
from app.transcoder import MediaProbeResult, TranscodeJob, TranscodeManager
from app.updater import YtdlpUpdater

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _minimal_jpeg(width: int = 128, height: int = 128) -> bytes:
    sof0_payload = struct.pack(">BHHBBBB", 8, height, width, 1, 1, 0x11, 0)
    sof0 = b"\xff\xc0" + struct.pack(">H", len(sof0_payload) + 2) + sof0_payload
    return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" + sof0 + b"\x00\x00\xff\xd9"


class FakeV16Resolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater, http_client: httpx.AsyncClient | None = None) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"], http_client=http_client)

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        return ResolvedStream(
            stream_url=f"https://cdn.example.com/{platform}/resolved.mp4",
            media_type="audio" if audio_only else "video",
            content_type="audio/mpeg" if audio_only else "video/mp4",
            is_live=False,
            title="Resolved Video",
            expires_at=time.monotonic() + 300,
            http_headers={},
            thumbnail_url="https://cdn.example.com/thumb.jpg",
            has_subtitles=True,
        )

    async def expand_playlist(self, playlist_url, settings, *, max_items=50):
        return [
            PlaylistEntrySource(
                url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                title="Featured Video",
                artist="Creator Channel",
                duration=212.0,
                mediaType="video",
                thumbnailUrl="https://cdn.example.com/cover.jpg",
                hasSubtitles=True,
                chapters=[
                    ChapterItem(t=0.0, title="Intro"),
                    ChapterItem(t=30.0, title="Chorus"),
                ],
            ),
            PlaylistEntrySource(
                url="https://cdn.example.com/hevc_movie.mkv",
                title="HEVC Direct Movie",
                artist="Studio",
                duration=5400.0,
                mediaType="video",
                thumbnailUrl="https://cdn.example.com/mkv_cover.jpg",
                hasSubtitles=False,
            ),
        ]


def _make_mock_transport() -> httpx.MockTransport:
    jpeg_bytes = _minimal_jpeg(256, 256)

    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host or ""
        path = request.url.path

        if host == "sponsor.ajay.app" and path == "/api/skipSegments":
            return httpx.Response(
                200,
                json=[{"segment": [10.0, 22.5], "category": "sponsor"}],
            )

        if host == "cdn.example.com" and path.endswith(".jpg"):
            return httpx.Response(200, content=jpeg_bytes, headers={"Content-Type": "image/jpeg"})

        if host == "media.public.example":
            if path == "/Items" and request.url.params.get("searchTerm"):
                assert request.headers.get("x-emby-token") == "SECRET_API_KEY"
                return httpx.Response(
                    200,
                    json={
                        "Items": [
                            {
                                "Id": "jf_mov_9",
                                "Name": "Deep Space",
                                "Type": "Movie",
                                "ProductionYear": 2025,
                                "Genres": ["Sci-Fi"],
                                "RunTimeTicks": 54_000_000_000,
                                "ImageTags": {"Primary": "img9"},
                            }
                        ]
                    },
                )
            if path == "/Items":
                return httpx.Response(
                    200,
                    json={
                        "Items": [
                            {
                                "Id": "jf_hevc",
                                "Name": "4K MKV Movie",
                                "Type": "Movie",
                                "ProductionYear": 2024,
                                "RunTimeTicks": 60_000_000_000,
                                "ImageTags": {"Primary": "tag_hevc"},
                                "MediaSources": [
                                    {
                                        "Id": "ms_hevc",
                                        "Container": "mkv",
                                        "MediaStreams": [
                                            {"Index": 0, "Type": "Video", "Codec": "hevc", "Profile": "Main 10", "PixelFormat": "yuv420p10le", "Height": 2160},
                                            {"Index": 1, "Type": "Audio", "Codec": "dts", "Language": "eng", "IsDefault": True},
                                            {"Index": 2, "Type": "Audio", "Codec": "ac3", "Language": "deu", "IsDefault": False},
                                            {"Index": 3, "Type": "Subtitle", "Codec": "subrip", "Language": "deu", "IsTextSubtitleStream": True, "DisplayTitle": "Deutsch"},
                                        ],
                                    }
                                ],
                            },
                            {
                                "Id": "jf_mp4",
                                "Name": "Compatible MP4",
                                "Type": "Movie",
                                "ProductionYear": 2023,
                                "RunTimeTicks": 30_000_000_000,
                                "MediaSources": [
                                    {
                                        "Id": "ms_mp4",
                                        "Container": "mp4",
                                        "MediaStreams": [
                                            {"Index": 0, "Type": "Video", "Codec": "h264", "Profile": "Main", "PixelFormat": "yuv420p", "Height": 720},
                                            {"Index": 1, "Type": "Audio", "Codec": "aac", "Language": "deu", "IsDefault": True},
                                        ],
                                    }
                                ],
                            },
                        ],
                        "TotalRecordCount": 2,
                    },
                )
            if path == "/Items/jf_hevc/Images/Primary":
                assert request.headers.get("x-emby-token") == "SECRET_API_KEY"
                return httpx.Response(200, content=jpeg_bytes, headers={"Content-Type": "image/jpeg"})
            if path == "/Items/jf_hevc":
                return httpx.Response(
                    200,
                    json={
                        "Id": "jf_hevc",
                        "MediaSources": [
                            {
                                "Id": "ms_hevc",
                                "MediaStreams": [
                                    {"Index": 3, "Type": "Subtitle", "Codec": "subrip", "Language": "deu", "IsTextSubtitleStream": True, "DisplayTitle": "Deutsch"},
                                ],
                            }
                        ],
                    },
                )
            if path == "/Videos/jf_hevc/ms_hevc/Subtitles/3/Stream.vtt":
                return httpx.Response(
                    200,
                    text="WEBVTT\n\n00:00:01.000 --> 00:00:04.000\nHallo Welt\n",
                    headers={"Content-Type": "text/vtt"},
                )

        return httpx.Response(404)

    return httpx.MockTransport(handler)


def _build_v16_app(tmp_path: Path, settings: ServerSettings | None = None, **app_kwargs):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(
        settings
        or ServerSettings(
            enableSubtitles=True,
            enableSponsorBlock=True,
            enableMobileTranscode=False,
            preferredAudioLang="deu",
            enablePublicSearch=True,
            enableWebRemoteRooms=True,
        )
    )
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="featured",
                title="Featured",
                kind="playlist",
                sourceUrl="https://www.youtube.com/playlist?list=PL_V16",
            )
        ]
    )
    store.save_server_list_sources(
        [
            ServerListSourceConfig(
                id="jf-movies",
                title="Movies",
                kind="jellyfin",
                baseUrl="https://media.public.example",
                apiKey="SECRET_API_KEY",
                itemTypes="Movie",
            )
        ]
    )

    http_client = httpx.AsyncClient(transport=_make_mock_transport(), follow_redirects=False)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = FakeV16Resolver(updater, http_client=http_client)
    thumb_proxy = ThumbnailProxy(
        http_client=http_client,
        dns_resolver=lambda _: ["93.184.216.34"],
        ffmpeg_path=None,
    )
    tc_mgr = TranscodeManager(
        work_dir=tmp_path / "transcode",
        dns_resolver=lambda _: ["93.184.216.34"],
        ffmpeg_path="/usr/bin/ffmpeg",
        ffprobe_path="/usr/bin/ffprobe",
    )
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=http_client,
        thumbnail_proxy=thumb_proxy,
        transcode_manager=tc_mgr,
        **app_kwargs,
    )
    return app, tc_mgr


def test_portal_routes_csp_config_health_and_enriched_catalog(tmp_path: Path) -> None:
    app, _ = _build_v16_app(tmp_path)
    with TestClient(app) as client:
        for route in ("/", "/remote/4"):
            r = client.get(route)
            assert r.status_code == 200
            assert "VR-Video — Globaler Katalog" in r.text
            csp = r.headers["content-security-policy"]
            assert "img-src 'self' https: data:" in csp
            assert "frame-ancestors 'none'" in csp
            assert r.headers["x-content-type-options"] == "nosniff"
            assert r.headers["x-frame-options"] == "DENY"

        assert client.get("/remote/99").status_code == 200
        assert client.get("/remote/513").status_code == 404

        health = client.get("/api/v1/health").json()
        assert health["serverVersion"] == "2.11.3"
        assert health["enablePublicSearch"] is True
        assert health["enableWebRemoteRooms"] is True
        assert health["subtitlesEnabled"] is True
        assert health["sponsorBlockEnabled"] is True

        cfg = client.get("/api/v1/config.json").json()
        _validator("config").validate(cfg)
        assert cfg["serverVersion"] == "2.11.3"
        assert cfg["remoteRoomsCount"] == 512
        assert cfg["subtitlesEnabled"] is True
        assert cfg["sponsorBlockEnabled"] is True
        assert cfg["mobileTranscodeEnabled"] is False
        assert cfg["preferredAudioLang"] == "deu"

        cat = client.get("/api/v1/catalog.json").json()
        _validator("catalog").validate(cat)
        item0 = cat["playlists"][0]["items"][0]
        assert item0["hasThumbnail"] is True
        assert item0["hasSubtitles"] is True
        assert item0["chapters"] == [{"t": 0.0, "title": "Intro"}, {"t": 30.0, "title": "Chorus"}]
        assert item0["skipSegments"] == [[10.0, 22.5]]

        # Server list page exposes hasThumbnail / hasSubtitles without leaking API key
        page0 = client.get("/api/v1/server-lists/p/0.json").json()
        _validator("server_lists_page").validate(page0)
        assert "SECRET_API_KEY" not in json.dumps(page0)
        assert page0["items"][0]["hasThumbnail"] is True
        assert page0["items"][0]["hasSubtitles"] is True
        assert page0["items"][1]["hasThumbnail"] is False


def test_thumbnails_and_subtitles_endpoints(tmp_path: Path) -> None:
    app, _ = _build_v16_app(tmp_path)
    with TestClient(app) as client:
        # Catalog thumbnail
        t_cat = client.get("/api/v1/thumb/0.jpg")
        assert t_cat.status_code == 200
        assert t_cat.headers["content-type"] == "image/jpeg"
        assert t_cat.content.startswith(b"\xff\xd8\xff")
        assert "max-age=3600" in t_cat.headers["cache-control"]
        assert client.get("/api/v1/thumb/200.jpg").status_code == 404

        # Server-list Jellyfin thumbnail (authenticated via X-Emby-Token)
        t_sl = client.get("/api/v1/server-lists/thumb/0.jpg")
        assert t_sl.status_code == 200
        assert t_sl.content.startswith(b"\xff\xd8\xff")
        # Slot 1 has no thumbnail -> 404
        assert client.get("/api/v1/server-lists/thumb/1.jpg").status_code == 404

        # Server-list Jellyfin subtitle endpoint
        s_sl = client.get("/api/v1/server-lists/subs/0.json")
        assert s_sl.status_code == 200
        sub_json = s_sl.json()
        _validator("subtitles").validate(sub_json)
        assert sub_json["lang"] == "de"
        assert sub_json["cues"] == [[1.0, 4.0, "Hallo Welt"]]

        # Catalog YouTube subtitle endpoint (mocked via SubtitleManager)
        with patch.object(
            app.state.runtime.subtitle_manager,
            "fetch_ytdlp_subtitles",
            new=AsyncMock(
                return_value={
                    "protocolVersion": 1,
                    "lang": "de",
                    "source": "ytdlp",
                    "cues": [[0.5, 2.0, "Catalog Sub"]],
                }
            ),
        ):
            s_cat = client.get("/api/v1/subs/0.json")
            assert s_cat.status_code == 200
            _validator("subtitles").validate(s_cat.json())
            assert s_cat.json()["cues"][0][2] == "Catalog Sub"


def test_live_search_and_rate_limit_and_disable_toggle(tmp_path: Path) -> None:
    app, _ = _build_v16_app(tmp_path, search_rate_limit_per_min=2)
    with TestClient(app) as client:
        r1 = client.get("/api/v1/search", params={"q": "Deep", "source": "jellyfin", "mediaType": "movie"})
        assert r1.status_code == 200
        body = r1.json()
        assert body["count"] == 1
        assert body["results"][0]["jellyfinItemId"] == "jf_mov_9"
        assert "SECRET_API_KEY" not in r1.text

        # Second request succeeds (from cache), third hits per-IP rate limit (429)
        assert client.get("/api/v1/search", params={"q": "Deep", "source": "jellyfin"}).status_code == 200
        r3 = client.get("/api/v1/search", params={"q": "Deep", "source": "jellyfin"})
        assert r3.status_code == 429
        assert r3.json()["error"]["code"] == "RATE_LIMITED"

    # Disabled toggle -> 403
    app_off, _ = _build_v16_app(tmp_path / "off", settings=ServerSettings(enablePublicSearch=False, enableSubtitles=False, enableWebRemoteRooms=False))
    with TestClient(app_off) as client:
        assert client.get("/api/v1/search", params={"q": "test"}).status_code == 403
        assert client.get("/api/v1/subs/0.json").status_code == 403
        assert client.get("/api/v1/rooms/0/state.json").status_code == 403
        assert client.get("/api/v1/rooms/0/qr.png").status_code == 403


def test_web_remote_rooms_e2e_pin_qr_enqueue_playback_and_clear(tmp_path: Path) -> None:
    app, _ = _build_v16_app(tmp_path)
    with TestClient(app) as client:
        # QR code PNG
        qr = client.get("/api/v1/rooms/4/qr.png")
        assert qr.status_code == 200
        assert qr.headers["content-type"] == "image/png"
        assert qr.content.startswith(b"\x89PNG\r\n\x1a\n")

        # Set 4-digit PIN
        pin_set = client.post("/api/v1/rooms/4/pin", json={"pin": "2468"})
        assert pin_set.status_code == 200
        assert pin_set.json()["pinProtected"] is True

        # Wrong PIN rejected (403)
        bad = client.post(
            "/api/v1/rooms/4/enqueue",
            json={"url": "https://cdn.example.com/song.mp3", "pin": "0000"},
        )
        assert bad.status_code == 403

        # Enqueue Jellyfin search hit via sourceId + jellyfinItemId + valid PIN
        enq_jf = client.post(
            "/api/v1/rooms/4/enqueue",
            json={
                "url": "https://media.public.example/Videos/jf_mov_9/stream.mp4?Static=true",
                "title": "Deep Space (2025)",
                "mediaType": "video",
                "sourceId": "jf-movies",
                "jellyfinItemId": "jf_mov_9",
                "pin": "2468",
                "submittedBy": "MobileUser",
            },
        )
        assert enq_jf.status_code == 201
        assert enq_jf.json()["slot"] == 0
        assert "SECRET_API_KEY" not in enq_jf.text

        # Room state validates against room_state.schema.json with ZERO api_key/PIN leak
        st = client.get("/api/v1/rooms/4/state.json")
        assert st.status_code == 200
        state_json = st.json()
        _validator("room_state").validate(state_json)
        assert state_json["pinProtected"] is True
        assert "2468" not in st.text
        assert "SECRET_API_KEY" not in st.text
        assert len(state_json["items"]) == 1

        # Playback route redirects to internal Jellyfin stream URL with api_key restored!
        play = client.get("/api/v1/rooms/4/android/0", follow_redirects=False)
        assert play.status_code == 302
        assert "/Videos/jf_mov_9/stream.mp4?Static=true" in play.headers["location"]
        assert "api_key=SECRET_API_KEY" in play.headers["location"]

        # SSRF blocked on enqueue
        ssrf = client.post(
            "/api/v1/rooms/4/enqueue",
            json={"url": "http://127.0.0.1:8080/internal", "pin": "2468"},
        )
        assert ssrf.status_code == 400

        # Clear room requires valid PIN
        assert client.delete("/api/v1/rooms/4?pin=9999").status_code == 403
        clr = client.delete("/api/v1/rooms/4?pin=2468")
        assert clr.status_code == 200
        assert clr.json()["cleared"] == 1
        assert client.get("/api/v1/rooms/4/state.json").json()["items"] == []


def test_smart_mobile_transcode_stage1_jellyfin_and_stage2_opt_in_ffmpeg(tmp_path: Path) -> None:
    app, tc_mgr = _build_v16_app(
        tmp_path,
        settings=ServerSettings(
            enableMobileTranscode=True,
            preferredAudioLang="deu",
            maxVideoHeightMobile=720,
        ),
    )
    with TestClient(app) as client:
        # Stage 1 (0% NS8 CPU): Jellyfin HEVC/MKV/DTS slot 0 -> Jellyfin native HLS + AudioStreamIndex=2 (deu)
        s0_android = client.get("/api/v1/s/android/0", follow_redirects=False)
        assert s0_android.status_code == 302
        loc0 = s0_android.headers["location"]
        assert "/Videos/jf_hevc/master.m3u8?" in loc0
        assert "VideoCodec=h264" in loc0
        assert "AudioCodec=aac" in loc0
        assert "AudioStreamIndex=2" in loc0
        assert s0_android.headers.get("x-vrvideo-transcode") == "jellyfin-hls"

        # Stage 1 (0% NS8 CPU): Jellyfin compatible MP4/H264/AAC (deu default) slot 1 -> direct passthrough!
        # Mock ffprobe to also report compatible MP4 so Stage 2 stays 0% CPU passthrough too
        compat_probe = MediaProbeResult(
            container="mov,mp4,m4a",
            video_codec="h264",
            video_profile="Main",
            pix_fmt="yuv420p",
            width=1280,
            height=720,
            audio_codec="aac",
            audio_channels=2,
        )
        with patch.object(tc_mgr, "probe_url", new=AsyncMock(return_value=compat_probe)):
            s1_android = client.get("/api/v1/s/android/1", follow_redirects=False)
            assert s1_android.status_code == 302
            assert "/Videos/jf_mp4/stream.mp4?Static=true" in s1_android.headers["location"]
            assert "x-vrvideo-transcode" not in s1_android.headers

        # Stage 2 (opt-in ffmpeg HLS): catalog slot 1 is non-Jellyfin MKV/HEVC -> redirects to /api/v1/transcode/{key}/index.m3u8
        hevc_probe = MediaProbeResult(
            container="matroska,webm",
            video_codec="hevc",
            video_profile="Main 10",
            pix_fmt="yuv420p10le",
            width=1920,
            height=1080,
            audio_codec="ac3",
            audio_channels=6,
        )
        job_key = "a" * 24
        job_dir = tc_mgr.work_dir / job_key
        job_dir.mkdir(parents=True, exist_ok=True)
        pl_file = job_dir / "index.m3u8"
        seg_file = job_dir / "seg_00001.ts"
        pl_file.write_text("#EXTM3U\n#EXTINF:4.0,\nseg_00001.ts\n#EXT-X-ENDLIST\n", encoding="utf-8")
        seg_file.write_bytes(b"TSDATA")
        fake_job = TranscodeJob(
            job_key=job_key,
            source_url="https://cdn.example.com/hevc_movie.mkv",
            output_dir=job_dir,
            playlist_path=pl_file,
            target_height=720,
            audio_lang="deu",
            created_at=time.monotonic(),
            last_accessed=time.monotonic(),
            completed=True,
        )
        with (
            patch.object(tc_mgr, "probe_url", new=AsyncMock(return_value=hevc_probe)),
            patch.object(tc_mgr, "ensure_hls_job", new=AsyncMock(return_value=fake_job)),
        ):
            m1_android = client.get("/api/v1/m/android/1", follow_redirects=False)
            assert m1_android.status_code == 302
            assert m1_android.headers["location"].endswith(f"/api/v1/transcode/{job_key}/index.m3u8")
            assert m1_android.headers["x-vrvideo-transcode"] == "ffmpeg-hls"

        # Serve generated HLS playlist & segment, and block traversal
        r_m3u8 = client.get(f"/api/v1/transcode/{job_key}/index.m3u8")
        assert r_m3u8.status_code == 200
        assert "application/vnd.apple.mpegurl" in r_m3u8.headers["content-type"]
        assert "#EXTM3U" in r_m3u8.text

        r_seg = client.get(f"/api/v1/transcode/{job_key}/seg_00001.ts")
        assert r_seg.status_code == 200
        assert r_seg.headers["content-type"] == "video/mp2t"
        assert r_seg.content == b"TSDATA"

        assert client.get(f"/api/v1/transcode/{job_key}/evil.sh").status_code == 404
        assert client.get("/api/v1/transcode/badkey/index.m3u8").status_code == 404

    # When enableMobileTranscode=False, /api/v1/transcode returns 403
    app_tc_off, _ = _build_v16_app(tmp_path / "tcoff", settings=ServerSettings(enableMobileTranscode=False))
    with TestClient(app_tc_off) as client:
        assert client.get(f"/api/v1/transcode/{'a' * 24}/index.m3u8").status_code == 403
