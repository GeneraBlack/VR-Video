from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app import PROTOCOL_VERSION, SERVER_VERSION
from app.main import create_app
from app.models import ResolvedServerListTarget, ServerListSourceConfig, ServerSettings
from app.resolver import MediaResolver
from app.search import LiveSearchService
from app.store import StateStore
from app.transcoder import (
    SAFE_STATIC_AUDIO_CODECS,
    SAFE_STATIC_AUDIO_CONTAINERS,
    build_jellyfin_audio_stream_url,
)
from app.updater import YtdlpUpdater

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _build_app(
    tmp_path: Path,
    *,
    settings: ServerSettings | None = None,
    server_list_sources: list[ServerListSourceConfig] | None = None,
    http_client: httpx.AsyncClient | None = None,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(settings or ServerSettings())
    if server_list_sources is not None:
        store.save_server_list_sources(server_list_sources)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    return create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=http_client,
    )


def test_server_version_is_1_7_1(tmp_path: Path) -> None:
    assert SERVER_VERSION == "2.15.0"
    assert PROTOCOL_VERSION == 1

    app = _build_app(tmp_path)
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["serverVersion"] == "2.15.0"
        assert health.json()["protocolVersion"] == 1

        cfg = client.get("/api/v1/config.json")
        assert cfg.status_code == 200
        cfg_json = cfg.json()
        _validator("config").validate(cfg_json)
        assert cfg_json["serverVersion"] == "2.15.0"


def test_build_jellyfin_audio_stream_url_flac_transcode_and_api_key() -> None:
    flac_ms = {
        "Container": "flac",
        "MediaStreams": [{"Type": "Audio", "Codec": "flac", "Channels": 2}],
    }
    public_url = build_jellyfin_audio_stream_url(
        "https://media.public.example/",
        "flac-track-1",
        flac_ms,
        api_key="",
    )
    assert (
        public_url
        == "https://media.public.example/Audio/flac-track-1/stream.mp3"
        "?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2"
    )
    assert "api_key" not in public_url
    assert "Static=true" not in public_url

    private_url = build_jellyfin_audio_stream_url(
        "https://media.public.example///",
        " flac/track+2 ",
        flac_ms,
        api_key="SECRET+KEY=123",
    )
    assert (
        private_url
        == "https://media.public.example/Audio/flac%2Ftrack%2B2/stream.mp3"
        "?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2&api_key=SECRET%2BKEY%3D123"
    )

    custom_bitrate = build_jellyfin_audio_stream_url(
        "https://media.public.example",
        "flac3",
        flac_ms,
        bitrate=192000,
    )
    assert "audioBitRate=192000" in custom_bitrate


@pytest.mark.parametrize(
    "media_source",
    [
        {"Container": "ogg", "MediaStreams": [{"Type": "Audio", "Codec": "vorbis"}]},
        {"Container": "opus", "MediaStreams": [{"Type": "Audio", "Codec": "opus"}]},
        {"Container": "wav", "MediaStreams": [{"Type": "Audio", "Codec": "pcm_s16le"}]},
        {"Container": "wma", "MediaStreams": [{"Type": "Audio", "Codec": "wmav2"}]},
        {"Container": "aiff", "MediaStreams": [{"Type": "Audio", "Codec": "pcm_s16be"}]},
        {"Container": "m4a", "MediaStreams": [{"Type": "Audio", "Codec": "alac"}]},
        {"Container": "mp4", "MediaStreams": [{"Type": "Audio", "Codec": "flac"}]},
        {"Container": "flac"},
        {},
        None,
    ],
)
def test_build_jellyfin_audio_stream_url_unsupported_or_unknown_uses_mp3(media_source) -> None:
    url = build_jellyfin_audio_stream_url("https://media.public.example", "id42", media_source)
    assert (
        url
        == "https://media.public.example/Audio/id42/stream.mp3"
        "?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2"
    )
    assert "api_key" not in url


@pytest.mark.parametrize(
    ("media_source", "expected_ext"),
    [
        ({"Container": "mp3", "MediaStreams": [{"Type": "Audio", "Codec": "mp3"}]}, "mp3"),
        ({"Container": "MP3,mpeg", "MediaStreams": [{"Type": "Audio", "Codec": "MP3"}]}, "mp3"),
        ({"Container": "m4a", "MediaStreams": [{"Type": "Audio", "Codec": "aac"}]}, "m4a"),
        ({"Container": "m4a", "MediaStreams": [{"Type": "Audio", "Codec": "mp4a"}]}, "m4a"),
        ({"Container": "aac", "MediaStreams": []}, "aac"),
        (
            {
                "Container": "mp4",
                "MediaStreams": [
                    {"Type": "Video", "Codec": "mjpeg"},
                    {"Type": "Audio", "Codec": "aac"},
                ],
            },
            "mp4",
        ),
    ],
)
def test_build_jellyfin_audio_stream_url_safe_static_passthrough(media_source, expected_ext: str) -> None:
    assert expected_ext in SAFE_STATIC_AUDIO_CONTAINERS
    assert "mp3" in SAFE_STATIC_AUDIO_CODECS
    assert "aac" in SAFE_STATIC_AUDIO_CODECS

    public_url = build_jellyfin_audio_stream_url("https://media.public.example", "safe1", media_source)
    assert public_url == f"https://media.public.example/Audio/safe1/stream.{expected_ext}?Static=true"
    assert "api_key" not in public_url

    authed_url = build_jellyfin_audio_stream_url(
        "https://media.public.example",
        "safe1",
        media_source,
        api_key="MY_SECRET",
    )
    assert authed_url == f"https://media.public.example/Audio/safe1/stream.{expected_ext}?Static=true&api_key=MY_SECRET"


def test_server_lists_e2e_flac_vs_mp3_and_proxy_mode(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/Items":
            items = [
                {
                    "Id": "track-flac",
                    "Name": "Lossless Symphony",
                    "Type": "Audio",
                    "Artists": ["Philharmonic"],
                    "RunTimeTicks": 2_400_000_000,
                    "MediaSources": [
                        {
                            "Id": "track-flac",
                            "Container": "flac",
                            "MediaStreams": [{"Type": "Audio", "Codec": "flac", "Channels": 2}],
                        }
                    ],
                },
                {
                    "Id": "track-mp3",
                    "Name": "Club Anthem",
                    "Type": "Audio",
                    "Artists": ["DJ Static"],
                    "RunTimeTicks": 1_800_000_000,
                    "MediaSources": [
                        {
                            "Id": "track-mp3",
                            "Container": "mp3",
                            "MediaStreams": [{"Type": "Audio", "Codec": "mp3", "Channels": 2}],
                        }
                    ],
                },
                {
                    "Id": "track-m4a-aac",
                    "Name": "Clean AAC",
                    "Type": "Audio",
                    "Artists": ["Vocalist"],
                    "RunTimeTicks": 1_500_000_000,
                    "MediaSources": [
                        {
                            "Id": "track-m4a-aac",
                            "Container": "m4a",
                            "MediaStreams": [{"Type": "Audio", "Codec": "aac", "Channels": 2}],
                        }
                    ],
                },
                {
                    "Id": "track-m4a-alac",
                    "Name": "Apple Lossless",
                    "Type": "Audio",
                    "Artists": ["Studio"],
                    "RunTimeTicks": 2_100_000_000,
                    "MediaSources": [
                        {
                            "Id": "track-m4a-alac",
                            "Container": "m4a",
                            "MediaStreams": [{"Type": "Audio", "Codec": "alac", "Channels": 2}],
                        }
                    ],
                },
            ]
            return httpx.Response(200, json={"Items": items, "TotalRecordCount": len(items)})
        if request.url.path.startswith("/Audio/"):
            return httpx.Response(
                200,
                content=b"ID3\x03\x00\x00\x00\x00\x00\x00FAKE_MP3_PAYLOAD",
                headers={"Content-Type": "audio/mpeg", "Accept-Ranges": "bytes"},
            )
        return httpx.Response(404)

    sources = [
        ServerListSourceConfig(
            id="jf-music",
            title="CDNBean Music",
            kind="jellyfin",
            baseUrl="https://media.public.example",
            apiKey="SUPER_SECRET_MUSIC_KEY",
            itemTypes="Audio",
            maxItems=50,
        )
    ]
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app = _build_app(tmp_path, server_list_sources=sources, http_client=http_client)

    with TestClient(app) as client:
        page0 = client.get("/api/v1/server-lists/p/0.json").json()
        _validator("server_lists_page").validate(page0)
        assert "SUPER_SECRET_MUSIC_KEY" not in json.dumps(page0)
        assert len(page0["items"]) == 4

        # Slot 0: FLAC -> transcoded 320kbps MP3 on both PC and Android (and iOS)
        assert (
            page0["items"][0]["sourceUrl"]
            == "https://media.public.example/Audio/track-flac/stream.mp3"
            "?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2"
        )
        for platform in ("pc", "android", "ios"):
            resp = client.get(f"/api/v1/s/{platform}/0", follow_redirects=False)
            assert resp.status_code == 302
            assert resp.headers["x-vrvideo-media-type"] == "audio"
            assert resp.headers["location"] == (
                "https://media.public.example/Audio/track-flac/stream.mp3"
                "?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2&api_key=SUPER_SECRET_MUSIC_KEY"
            )

        # Slot 1: MP3 -> 0% CPU static passthrough
        assert page0["items"][1]["sourceUrl"] == "https://media.public.example/Audio/track-mp3/stream.mp3?Static=true"
        for platform in ("pc", "android"):
            resp = client.get(f"/api/v1/s/{platform}/1", follow_redirects=False)
            assert resp.status_code == 302
            assert resp.headers["x-vrvideo-media-type"] == "audio"
            assert resp.headers["location"] == (
                "https://media.public.example/Audio/track-mp3/stream.mp3?Static=true&api_key=SUPER_SECRET_MUSIC_KEY"
            )

        # Slot 2: M4A/AAC -> 0% CPU static passthrough
        resp_m4a = client.get("/api/v1/s/android/2", follow_redirects=False)
        assert resp_m4a.status_code == 302
        assert resp_m4a.headers["location"] == (
            "https://media.public.example/Audio/track-m4a-aac/stream.m4a?Static=true&api_key=SUPER_SECRET_MUSIC_KEY"
        )

        # Slot 3: M4A/ALAC -> transcoded to MP3
        resp_alac = client.get("/api/v1/s/pc/3", follow_redirects=False)
        assert resp_alac.status_code == 302
        assert (
            "/Audio/track-m4a-alac/stream.mp3?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2"
            in resp_alac.headers["location"]
        )

        # Proxy mode serves audio/mpeg cleanly for FLAC slot
        app.state.runtime.settings.proxyMode = True
        proxied = client.get("/api/v1/s/pc/0?mode=proxy")
        assert proxied.status_code == 200
        assert proxied.headers["content-type"].startswith("audio/mpeg")
        assert proxied.headers["x-vrvideo-media-type"] == "audio"
        assert proxied.content.startswith(b"ID3")


def test_resolve_and_respond_media_normalizes_legacy_static_flac_slot(tmp_path: Path) -> None:
    app = _build_app(tmp_path)
    with TestClient(app) as client:
        # Simulate a cached/legacy slot that still held /Audio/{id}/stream?Static=true for a FLAC file
        app.state.runtime.server_list_manager._slots[0] = ResolvedServerListTarget(
            slot=0,
            listId="jf-legacy",
            sourceUrl="https://media.public.example/Audio/legacy-flac/stream?Static=true&api_key=LEGACY_KEY",
            publicSourceUrl="https://media.public.example/Audio/legacy-flac/stream?Static=true",
            title="Legacy FLAC Track",
            mediaType="audio",
            jellyfinItemId="legacy-flac",
            jellyfinBaseUrl="https://media.public.example",
            jellyfinApiKey="LEGACY_KEY",
            mediaSource={
                "Container": "flac",
                "MediaStreams": [{"Type": "Audio", "Codec": "flac"}],
            },
        )
        for platform in ("pc", "android"):
            resp = client.get(f"/api/v1/s/{platform}/0", follow_redirects=False)
            assert resp.status_code == 302
            assert resp.headers["x-vrvideo-media-type"] == "audio"
            assert resp.headers["location"] == (
                "https://media.public.example/Audio/legacy-flac/stream.mp3"
                "?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2&api_key=LEGACY_KEY"
            )


def test_live_search_and_room_enqueue_audio_mp3_and_redaction(tmp_path: Path) -> None:
    sources = [
        ServerListSourceConfig(
            id="jf-music",
            title="Music Library",
            kind="jellyfin",
            baseUrl="https://media.public.example",
            apiKey="SEARCH_SECRET_KEY",
            itemTypes="Audio",
        )
    ]

    # Unit check on LiveSearchService.resolve_jellyfin_playable_url
    resolved = LiveSearchService.resolve_jellyfin_playable_url("jf-music", "song77", "audio", sources)
    assert resolved is not None
    internal_url, public_url = resolved
    assert internal_url == (
        "https://media.public.example/Audio/song77/stream.mp3"
        "?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2&api_key=SEARCH_SECRET_KEY"
    )
    assert public_url == (
        "https://media.public.example/Audio/song77/stream.mp3"
        "?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2"
    )
    assert "SEARCH_SECRET_KEY" not in public_url
    assert "api_key" not in public_url

    # Live search + room enqueue end-to-end
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/Items":
            return httpx.Response(
                200,
                json={
                    "Items": [
                        {
                            "Id": "song77",
                            "Name": "Hi-Res FLAC Hit",
                            "Type": "Audio",
                            "Artists": ["Lossless Band"],
                            "RunTimeTicks": 2_000_000_000,
                            "MediaSources": [
                                {
                                    "Container": "flac",
                                    "MediaStreams": [{"Type": "Audio", "Codec": "flac"}],
                                }
                            ],
                        },
                        {
                            "Id": "song88",
                            "Name": "Native MP3 Hit",
                            "Type": "Audio",
                            "Artists": ["Static Band"],
                            "RunTimeTicks": 1_800_000_000,
                            "MediaSources": [
                                {
                                    "Container": "mp3",
                                    "MediaStreams": [{"Type": "Audio", "Codec": "mp3"}],
                                }
                            ],
                        },
                    ],
                    "TotalRecordCount": 2,
                },
            )
        return httpx.Response(404)

    async def _run_search() -> None:
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        updater = YtdlpUpdater(tmp_path / "ytdlp-unit")
        svc = LiveSearchService(updater, http_client=client, dns_resolver=lambda _: ["93.184.216.34"])
        try:
            res = await svc.search(
                "Hit",
                source="jellyfin",
                media_type="audio",
                server_list_sources=sources,
                settings=ServerSettings(),
            )
            assert res.count == 2
            assert "SEARCH_SECRET_KEY" not in res.model_dump_json()
            by_id = {item.jellyfinItemId: item for item in res.results}
            assert by_id["song77"].url == (
                "https://media.public.example/Audio/song77/stream.mp3"
                "?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2"
            )
            assert by_id["song88"].url == "https://media.public.example/Audio/song88/stream.mp3?Static=true"
        finally:
            await client.aclose()

    asyncio.run(_run_search())

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app = _build_app(tmp_path / "app", server_list_sources=sources, http_client=http_client)
    with TestClient(app) as client:
        enq = client.post(
            "/api/v1/rooms/1/enqueue",
            json={
                "url": "https://media.public.example/Audio/song77/stream.mp3?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2",
                "title": "Hi-Res FLAC Hit",
                "mediaType": "audio",
                "sourceId": "jf-music",
                "jellyfinItemId": "song77",
            },
        )
        assert enq.status_code == 201
        assert "SEARCH_SECRET_KEY" not in enq.text

        for platform in ("pc", "android"):
            play = client.get(f"/api/v1/rooms/1/{platform}/0", follow_redirects=False)
            assert play.status_code == 302
            assert play.headers["x-vrvideo-media-type"] == "audio"
            assert play.headers["location"] == (
                "https://media.public.example/Audio/song77/stream.mp3"
                "?audioCodec=mp3&audioBitRate=320000&maxAudioChannels=2&api_key=SEARCH_SECRET_KEY"
            )
