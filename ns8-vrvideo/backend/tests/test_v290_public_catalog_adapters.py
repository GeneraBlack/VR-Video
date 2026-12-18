from __future__ import annotations

import json
import re
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app.main import create_app
from app.models import ServerListSourceConfig, ServerSettings
from app.resolver import MediaResolver
from app.server_lists import parse_cdnbean_or_generic_items, parse_m3u_catalog
from app.store import StateStore
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]
SCHEMAS_DIR = REPO_ROOT / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def test_parse_m3u_catalog_handles_extinf_attributes_groups_radio_and_dedup() -> None:
    m3u = """#EXTM3U x-tvg-url="https://epg.example.com/guide.xml.gz"
#EXTINF:-1 tvg-id="DemoMovie.de" tvg-name="Cinema, One" tvg-logo="https://cdn.example.com/logo1.png" tvg-country="DE" group-title="Movies, HD",Cinema One HD
https://cdn.example.com/live/cinema1.m3u8
#EXTINF:-1 tvg-id="DemoMovie.de" group-title="Movies",Duplicate Stream
https://cdn.example.com/live/cinema1.m3u8
#EXTINF:125 radio="true" group-title="Chill" tvg-logo="https://cdn.example.com/radio.png",Nightwave FM
https://radio.example.com/stream.mp3
#EXTGRP:Open Movies
#EXTINF:734,Blender Open Short
https://cdn.example.com/vod/short.mp4
#EXTINF:-1,Invalid Local Path
/etc/passwd
"""
    entries = parse_m3u_catalog(m3u)
    assert len(entries) == 3

    assert entries[0].title == "Cinema One HD"
    assert entries[0].subtitle == "Movies, HD · DE"
    assert entries[0].thumbnailUrl == "https://cdn.example.com/logo1.png"
    assert entries[0].mediaType == "live"
    assert entries[0].duration == 0.0

    assert entries[1].title == "Nightwave FM"
    assert entries[1].subtitle == "Chill"
    assert entries[1].mediaType == "audio"
    assert entries[1].duration == 125.0

    assert entries[2].title == "Blender Open Short"
    assert entries[2].subtitle == "Open Movies"
    assert entries[2].mediaType == "video"
    assert entries[2].duration == 734.0


def test_parse_json_adapters_for_peertube_somafm_and_iptv_streams() -> None:
    peertube_items = [
        {
            "name": "Sintel - Open Movie",
            "url": "https://video.blender.org/videos/watch/abcd",
            "duration": 888,
            "thumbnailPath": "/lazy-static/thumbnails/sintel.jpg",
            "category": {"label": "Animation"},
        }
    ]
    pt_entries = parse_cdnbean_or_generic_items(
        peertube_items,
        source_url="https://video.blender.org/api/v1/video-channels/blender_open_movies/videos?count=50",
    )
    assert len(pt_entries) == 1
    assert pt_entries[0].title == "Sintel - Open Movie"
    assert pt_entries[0].thumbnailUrl == "https://video.blender.org/lazy-static/thumbnails/sintel.jpg"
    assert pt_entries[0].subtitle == "Animation · 15m"
    assert pt_entries[0].mediaType == "video"

    somafm_channels = [
        {
            "id": "groovesalad",
            "title": "Groove Salad",
            "dj": "Rusty Hodge",
            "genre": "ambient",
            "xlimage": "https://api.somafm.com/logos/512/groovesalad512.png",
            "playlists": [
                {"url": "https://api.somafm.com/groovesalad.pls", "format": "mp3", "quality": "highest"}
            ],
        }
    ]
    sf_entries = parse_cdnbean_or_generic_items(somafm_channels, source_url="https://somafm.com/channels.json")
    assert len(sf_entries) == 1
    assert sf_entries[0].url == "https://ice6.somafm.com/groovesalad-128-mp3"
    assert sf_entries[0].mediaType == "audio"
    assert sf_entries[0].thumbnailUrl == "https://api.somafm.com/logos/512/groovesalad512.png"
    assert sf_entries[0].subtitle == "ambient · Rusty Hodge"

    iptv_streams = [
        {
            "channel": "Arte.de@HD",
            "url": "https://artesimulcast.akamaized.net/hls/live/2031003/artelive_de/index.m3u8",
            "quality": "1080p",
        }
    ]
    ip_entries = parse_cdnbean_or_generic_items(iptv_streams, source_url="https://iptv-org.github.io/api/streams.json")
    assert len(ip_entries) == 1
    assert ip_entries[0].title == "Arte.de"
    assert ip_entries[0].subtitle == "1080p"
    assert ip_entries[0].mediaType == "live"


def test_server_lists_m3u_and_json_presets_end_to_end_and_search(tmp_path: Path) -> None:
    m3u_body = (
        "#EXTM3U\n"
        '#EXTINF:-1 tvg-logo="https://cdn.example.com/art.png" group-title="Culture",Arte HD\n'
        "https://cdn.example.com/live/arte.m3u8\n"
    )
    blender_body = json.dumps(
        {
            "total": 1,
            "data": [
                {
                    "name": "Big Buck Bunny",
                    "url": "https://video.blender.org/videos/watch/bbb",
                    "duration": 596,
                    "thumbnailPath": "/static/bbb.jpg",
                    "category": {"label": "Comedy"},
                }
            ],
        }
    )

    def _handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("user-agent") == "VR-Video/2.9.0"
        if "movies.m3u" in str(request.url):
            return httpx.Response(200, text=m3u_body)
        if "blender_open_movies" in str(request.url):
            return httpx.Response(200, text=blender_body, headers={"Content-Type": "application/json"})
        return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    sources = [
        ServerListSourceConfig(
            id="iptv-movies",
            title="iptv-org Movies",
            kind="m3u_catalog",
            sourceUrl="https://iptv-org.github.io/iptv/categories/movies.m3u",
            maxItems=350,
        ),
        ServerListSourceConfig(
            id="blender-open-movies",
            title="Blender Open Movies",
            kind="json_catalog",
            sourceUrl="https://video.blender.org/api/v1/video-channels/blender_open_movies/videos?count=50",
            maxItems=50,
        ),
    ]

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(enablePublicSearch=True, enableWebRemoteRooms=True))
    store.save_server_list_sources(sources)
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
        idx = client.get("/api/v1/server-lists/index.json")
        assert idx.status_code == 200
        idx_json = idx.json()
        _validator("server_lists_index").validate(idx_json)
        assert [lst["kind"] for lst in idx_json["lists"]] == ["m3u_catalog", "json_catalog"]
        assert idx_json["totalItems"] == 2

        page = client.get("/api/v1/server-lists/p/0.json")
        assert page.status_code == 200
        _validator("server_lists_page").validate(page.json())
        items = page.json()["items"]
        assert items[0]["title"] == "Arte HD"
        assert items[0]["mediaType"] == "live"
        assert items[0]["hasThumbnail"] is True
        assert items[1]["title"] == "Big Buck Bunny"
        assert items[1]["hasThumbnail"] is True

        search_res = client.get("/api/v1/search", params={"q": "Arte", "source": "m3u_catalog"})
        assert search_res.status_code == 200
        results = search_res.json()["results"]
        assert len(results) == 1
        assert results[0]["title"] == "Arte HD"


def test_ns8_imageroot_validation_and_ui_presets_match() -> None:
    validate_schema = json.loads(
        (REPO_ROOT / "ns8-vrvideo" / "imageroot" / "actions" / "configure-module" / "validate-input.json").read_text(
            encoding="utf-8"
        )
    )
    enum_kinds = validate_schema["properties"]["serverLists"]["items"]["properties"]["kind"]["enum"]
    for required_kind in ("jellyfin", "plex", "subsonic", "json_catalog", "m3u_catalog", "manual"):
        assert required_kind in enum_kinds

    hook_src = (
        REPO_ROOT / "ns8-vrvideo" / "imageroot" / "actions" / "configure-module" / "01hostname-validation"
    ).read_text(encoding="utf-8")
    for required_kind in ("jellyfin", "plex", "subsonic", "json_catalog", "m3u_catalog", "manual"):
        assert f'"{required_kind}"' in hook_src

    de = json.loads((REPO_ROOT / "ns8-vrvideo" / "ui" / "public" / "i18n" / "de" / "translation.json").read_text(encoding="utf-8"))
    en = json.loads((REPO_ROOT / "ns8-vrvideo" / "ui" / "public" / "i18n" / "en" / "translation.json").read_text(encoding="utf-8"))
    assert set(de["server_lists"].keys()) == set(en["server_lists"].keys())
    for key in ("kind_m3u_catalog", "m3u_url", "presets_title", "presets_add_bundle", "presets_added_toast"):
        assert key in de["server_lists"]

    vue_src = (REPO_ROOT / "ns8-vrvideo" / "ui" / "src" / "views" / "ServerLists.vue").read_text(encoding="utf-8")
    assert "PUBLIC_CDN_PRESETS" in vue_src
    assert 'value="m3u_catalog"' in vue_src
    assert re.search(r"https://iptv-org\.github\.io/iptv/categories/movies\.m3u", vue_src)
    assert re.search(r"https://raw\.githubusercontent\.com/Free-TV/IPTV/master/playlist\.m3u8", vue_src)
    assert re.search(r"https://video\.blender\.org/api/v1/video-channels/blender_open_movies/videos", vue_src)
    assert re.search(r"https://somafm\.com/channels\.json", vue_src)
