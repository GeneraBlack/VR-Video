import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app.live_ingest import LiveChannelManager
from app.main import create_app
from app.models import ServerListEntrySource, ServerListSourceConfig, ServerSettings
from app.resolver import MediaResolver
from app.rooms import RoomManager
from app.server_lists import is_hls_media_manifest, parse_cdnbean_or_generic_items, parse_m3u_catalog
from app.store import StateStore
from app.updater import YtdlpUpdater

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def test_parse_cdnbean_movies_and_episodes_catalog_schema() -> None:
    raw = [
        {
            "Title": "2 Fast 2 Furious",
            "Year": 2003,
            "Genres": "Action, Krimi, Thriller",
            "DurationMinutes": 107.6,
            "StreamUrl": "https://cdn.example.com/Videos/abc123/stream.mp4?Static=true",
        },
        {
            "SeriesName": "Raumschiff Enterprise",
            "SeasonNumber": 1,
            "EpisodeNumber": 1,
            "EpisodeTitle": "Der Kaefig",
            "DurationMinutes": 63.6,
            "StreamUrl": "https://cdn.example.com/Videos/def456/stream.mp4?Static=true",
        },
        {
            "Title": "Lo-Fi Chill",
            "Artist": "Synthwave",
            "Type": "Audio",
            "StreamUrl": "https://cdn.example.com/Audio/ghi789/stream?Static=true",
        },
    ]
    parsed = parse_cdnbean_or_generic_items(raw)
    assert len(parsed) == 3
    assert parsed[0].title == "2 Fast 2 Furious (2003)"
    assert "Action" in parsed[0].subtitle
    assert parsed[0].mediaType == "video"
    assert parsed[1].title == "Raumschiff Enterprise S01E01 - Der Kaefig"
    assert parsed[2].mediaType == "audio"
    assert "Synthwave" in parsed[2].subtitle


def test_jellyfin_server_lists_pagination_alignment_and_api_key_redaction(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "media.public.example"
        item_types = request.url.params.get("includeItemTypes", "")
        if item_types == "Movie":
            items = [
                {
                    "Id": f"mov{i}",
                    "Name": f"Movie {i}",
                    "Type": "Movie",
                    "ProductionYear": 2020 + (i % 5),
                    "Genres": ["Action", "Sci-Fi"],
                    "RunTimeTicks": 60000000000,
                }
                for i in range(10)
            ]
            return httpx.Response(200, json={"Items": items, "TotalRecordCount": len(items)})
        if item_types == "Audio":
            items = [
                {
                    "Id": f"aud{i}",
                    "Name": f"Song {i}",
                    "Type": "Audio",
                    "Artists": ["DJ Test"],
                    "RunTimeTicks": 1800000000,
                }
                for i in range(3)
            ]
            return httpx.Response(200, json={"Items": items, "TotalRecordCount": len(items)})
        return httpx.Response(200, json={"Items": [], "TotalRecordCount": 0})

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings())
    store.save_server_list_sources(
        [
            ServerListSourceConfig(
                id="movies",
                title="Filme",
                kind="jellyfin",
                baseUrl="https://media.public.example",
                apiKey="SUPERSECRETKEY",
                itemTypes="Movie",
                maxItems=50,
            ),
            ServerListSourceConfig(
                id="music",
                title="Musik",
                kind="jellyfin",
                baseUrl="https://media.public.example",
                itemTypes="Audio",
                maxItems=50,
            ),
            ServerListSourceConfig(
                id="manual",
                title="Custom",
                kind="manual",
                entries=[
                    ServerListEntrySource(
                        url="https://cdn.example.com/custom.mp3",
                        title="Custom MP3",
                        mediaType="audio",
                    )
                ],
            ),
        ]
    )

    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=http_client,
    )

    with TestClient(app) as client:
        idx = client.get("/api/v1/server-lists/index.json").json()
        _validator("server_lists_index").validate(idx)
        assert idx["totalItems"] == 14
        assert len(idx["lists"]) == 3
        # List 0 (10 movies): startSlot 0..9; List 1 aligned to next multiple of 8 -> startSlot 16!
        assert idx["lists"][0]["startSlot"] == 0
        assert idx["lists"][0]["itemCount"] == 10
        assert idx["lists"][1]["startSlot"] == 16
        assert idx["lists"][1]["itemCount"] == 3
        assert idx["lists"][2]["startSlot"] == 24
        assert idx["lists"][2]["itemCount"] == 1

        page0 = client.get("/api/v1/server-lists/p/0.json").json()
        _validator("server_lists_page").validate(page0)
        assert len(page0["items"]) == 14
        # API key MUST NOT leak into public JSON
        assert "SUPERSECRETKEY" not in json.dumps(page0)

        # Resolve movie slot 0 directly without yt-dlp
        mov_resp = client.get("/api/v1/s/android/0", follow_redirects=False)
        assert mov_resp.status_code == 302
        assert "/Videos/mov0/stream.mp4?Static=true" in mov_resp.headers["location"]
        assert mov_resp.headers["x-vrvideo-media-type"] == "video"

        # Resolve Jellyfin audio slot 16 directly with audio media type header
        # Without MediaSources metadata, Jellyfin audio defaults safely to 320kbps MP3 transcode
        aud_resp = client.get("/api/v1/s/pc/16", follow_redirects=False)
        assert aud_resp.status_code == 302
        assert (
            "/Audio/aud0/stream.mp3?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2"
            in aud_resp.headers["location"]
        )
        assert aud_resp.headers["x-vrvideo-media-type"] == "audio"

        # Out-of-range page/slot returns clean 404 error contract
        assert client.get("/api/v1/server-lists/p/99.json").status_code == 404
        assert client.get("/api/v1/s/pc/2047").status_code == 404

        health = client.get("/api/v1/health").json()
        assert health["serverListCount"] == 3
        assert health["serverListSlots"] == 14


def test_is_hls_media_manifest_distinguishes_hls_from_iptv_m3u() -> None:
    hls_media = (
        "#EXTM3U\n"
        "#EXT-X-VERSION:3\n"
        "#EXT-X-TARGETDURATION:4\n"
        "#EXT-X-MEDIA-SEQUENCE:12\n"
        "#EXTINF:4.0,\n"
        "seg_00012.ts\n"
        "#EXT-X-ENDLIST\n"
    )
    hls_master = (
        "#EXTM3U\n"
        "#EXT-X-STREAM-INF:BANDWIDTH=2400000,RESOLUTION=1280x720\n"
        "720p/index.m3u8\n"
    )
    hls_encrypted = (
        "#EXTM3U\n"
        "#EXT-X-PLAYLIST-TYPE:VOD\n"
        "#EXT-X-KEY:METHOD=AES-128,URI=\"https://cdn.example.com/key\"\n"
    )
    iptv_playlist = (
        "#EXTM3U\n"
        '#EXTINF:-1 tvg-id="ard" group-title="TV",Das Erste\n'
        "https://cdn.example.com/live/daserste.ts\n"
        '#EXTINF:-1 radio="true",Club Radio\n'
        "https://radio.example.com/stream.mp3\n"
    )
    assert is_hls_media_manifest(hls_media) is True
    assert is_hls_media_manifest(hls_master) is True
    assert is_hls_media_manifest(hls_encrypted) is True
    assert is_hls_media_manifest(iptv_playlist) is False
    assert is_hls_media_manifest("") is False


def test_parse_m3u_catalog_supports_live_protocols_ts_and_ssrf_filtering() -> None:
    m3u = (
        "#EXTM3U\n"
        '#EXTINF:-1 group-title="Cameras",Cam RTSP\n'
        "rtsp://cam.example.com:554/stream1\n"
        '#EXTINF:-1 group-title="Streams",OBS RTMP\n'
        "rtmp://ingest.example.com/live/obskey\n"
        '#EXTINF:-1 group-title="IPTV",News TS\n'
        "https://tv.example.com/channels/news.ts\n"
        '#EXTINF:-1 radio="true",Synth FM\n'
        "https://radio.example.com/synth.mp3\n"
        '#EXTINF:120,Demo MP4\n'
        "https://cdn.example.com/demo.mp4\n"
        '#EXTINF:-1,Blocked Local\n'
        "rtsp://127.0.0.1:554/private\n"
        '#EXTINF:-1,Blocked Creds\n'
        "rtsp://admin:pass@cam.example.com/private\n"
        '#EXTINF:-1,Blocked Internal\n'
        "http://printer.local/stream.ts\n"
    )
    entries = parse_m3u_catalog(m3u)
    assert [e.url for e in entries] == [
        "rtsp://cam.example.com:554/stream1",
        "rtmp://ingest.example.com/live/obskey",
        "https://tv.example.com/channels/news.ts",
        "https://radio.example.com/synth.mp3",
        "https://cdn.example.com/demo.mp4",
    ]
    assert [e.mediaType for e in entries] == ["live", "live", "live", "audio", "video"]

    entries_no_live = parse_m3u_catalog(m3u, allow_live_schemes=False)
    assert [e.url for e in entries_no_live] == [
        "https://tv.example.com/channels/news.ts",
        "https://radio.example.com/synth.mp3",
        "https://cdn.example.com/demo.mp4",
    ]


def test_models_live_ingest_and_rooms_accept_rtsp_and_rtmp(tmp_path: Path) -> None:
    settings = ServerSettings()
    assert settings.enableLiveRestream is True

    live_mgr = LiveChannelManager(tmp_path / "live")
    ch, _key, _cmd = live_mgr.create_channel(
        slug="cam1",
        title="Stage Cam",
        pull_url="rtsp://cam.example.com:554/live",
    )
    assert ch["pullUrl"] == "rtsp://cam.example.com:554/live"
    assert ch["mode"] == "pull"

    room_mgr = RoomManager()
    tgt1 = room_mgr.enqueue(0, source_url="rtsp://cam.example.com:554/live", media_type="live")
    tgt2 = room_mgr.enqueue(0, source_url="rtmp://ingest.example.com/live/obs", media_type="live")
    assert tgt1.source_url == "rtsp://cam.example.com:554/live"
    assert tgt2.source_url == "rtmp://ingest.example.com/live/obs"
