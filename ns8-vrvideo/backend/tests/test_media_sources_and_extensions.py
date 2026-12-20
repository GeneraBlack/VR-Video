from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.community import canonical_dedupe_key
from app.main import create_app
from app.models import (
    PlaylistEntrySource,
    PlaylistSourceConfig,
    ServerListSourceConfig,
    ServerSettings,
)
from app.portal_html import PORTAL_HTML
from app.resolver import ExtractionError, MediaResolver
from app.rooms import RoomError
from app.server_lists import ServerListManager, parse_m3u_catalog, parse_playlist_catalog
from app.store import StateStore
from app.transcoder import TranscodeJob, TranscodeManager
from app.updater import YtdlpUpdater


class _NoYtdlpResolver(MediaResolver):
    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        raise ExtractionError("Simulated yt-dlp miss")


def _make_fake_job(tc: TranscodeManager, job_key: str, source_url: str, *, is_live: bool = True) -> TranscodeJob:
    job_dir = tc.work_dir / job_key
    job_dir.mkdir(parents=True, exist_ok=True)
    m3u8 = job_dir / "index.m3u8"
    m3u8.write_text("#EXTM3U\n#EXT-X-VERSION:3\n#EXTINF:2.0,\nseg_00000.ts\n", encoding="utf-8")
    (job_dir / "seg_00000.ts").write_bytes(b"TSDATA")
    job = TranscodeJob(
        job_key=job_key,
        source_url=source_url,
        output_dir=job_dir,
        playlist_path=m3u8,
        target_height=720,
        audio_lang="auto",
        created_at=time.monotonic(),
        last_accessed=time.monotonic(),
        is_live=is_live,
    )
    tc._jobs[job_key] = job
    return job


def _build_manager(
    tmp_path: Path,
    handler,
) -> tuple[ServerListManager, StateStore, httpx.AsyncClient]:
    store = StateStore(tmp_path / "state")
    updater = YtdlpUpdater(tmp_path / "ytdlp")
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    resolver = MediaResolver(
        updater,
        dns_resolver=lambda _: ["93.184.216.34"],
        http_client=client,
    )
    mgr = ServerListManager(store, resolver, http_client=client)
    return mgr, store, client


def test_rss_feed_adapter_rss2_atom_xxe_reject_and_fallback(tmp_path: Path) -> None:
    rss2_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"
         xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"
         xmlns:media="http://search.yahoo.com/mrss/">
      <channel>
        <title>VR Podcast Network</title>
        <itunes:image href="https://cdn.example.com/feed-cover.jpg" />
        <item>
          <title>Audio Episode 1</title>
          <itunes:author>Host A</itunes:author>
          <itunes:duration>12:30</itunes:duration>
          <enclosure url="https://cdn.example.com/ep1.mp3" type="audio/mpeg" length="12345" />
        </item>
        <item>
          <title>Video Vodcast 2</title>
          <itunes:duration>01:02:03</itunes:duration>
          <itunes:image href="https://cdn.example.com/ep2.jpg" />
          <media:content url="https://cdn.example.com/ep2.mp4" type="video/mp4" medium="video" />
        </item>
        <item>
          <title>Blocked SSRF Episode</title>
          <enclosure url="http://127.0.0.1/secret.mp3" type="audio/mpeg" />
        </item>
      </channel>
    </rss>"""

    atom_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <title>Atom Media</title>
      <entry>
        <title>Atom Live Cast</title>
        <author><name>Creator X</name></author>
        <link rel="enclosure" href="https://cdn.example.com/atom.ogg" type="audio/ogg" />
      </entry>
    </feed>"""

    xxe_xml = '<?xml version="1.0"?><!DOCTYPE rss [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><rss><channel/></rss>'

    fail_rss = False

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/feed.rss":
            if fail_rss:
                return httpx.Response(503)
            return httpx.Response(200, text=rss2_xml, headers={"content-type": "application/rss+xml"})
        if request.url.path == "/feed.atom":
            return httpx.Response(200, text=atom_xml, headers={"content-type": "application/atom+xml"})
        if request.url.path == "/xxe.rss":
            return httpx.Response(200, text=xxe_xml, headers={"content-type": "application/xml"})
        return httpx.Response(404)

    async def _run() -> None:
        nonlocal fail_rss
        mgr, _store, client = _build_manager(tmp_path, handler)
        settings = ServerSettings()
        sources = [
            ServerListSourceConfig(id="pod-rss", title="Pod RSS", kind="rss_feed", sourceUrl="https://cdn.example.com/feed.rss"),
            ServerListSourceConfig(id="pod-atom", title="Pod Atom", kind="rss_feed", sourceUrl="https://cdn.example.com/feed.atom"),
            ServerListSourceConfig(id="pod-xxe", title="Pod XXE", kind="rss_feed", sourceUrl="https://cdn.example.com/xxe.rss"),
        ]
        try:
            idx = await mgr.rebuild(settings, sources)
            assert idx.totalItems == 3

            s0 = mgr.get_slot(0)
            s1 = mgr.get_slot(1)
            assert s0 is not None and s0.sourceUrl == "https://cdn.example.com/ep1.mp3"
            assert s0.mediaType == "audio"
            assert s0.duration == 750.0
            assert s0.thumbnailUrl == "https://cdn.example.com/feed-cover.jpg"
            assert "Host A" in s0.subtitle

            assert s1 is not None and s1.sourceUrl == "https://cdn.example.com/ep2.mp4"
            assert s1.mediaType == "video"
            assert s1.duration == 3723.0
            assert s1.thumbnailUrl == "https://cdn.example.com/ep2.jpg"

            atom_slot = next(t for t in mgr._slots.values() if t.listId == "pod-atom")
            assert atom_slot.sourceUrl == "https://cdn.example.com/atom.ogg"
            assert atom_slot.mediaType == "audio"
            assert "Creator X" in atom_slot.subtitle

            assert all(t.listId != "pod-xxe" for t in mgr._slots.values())

            # Graceful fallback retains cached entries when upstream fails
            fail_rss = True
            idx2 = await mgr.rebuild(settings, [sources[0]])
            assert idx2.totalItems == 2
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_archive_org_adapter_item_collection_and_subtitle_preservation(tmp_path: Path) -> None:
    single_item_meta = {
        "metadata": {
            "identifier": "night_of_the_living_dead",
            "title": "Night of the Living Dead",
            "creator": "George A. Romero",
            "mediatype": "movies",
            "runtime": "01:36:00",
        },
        "files": [
            {"name": "night_of_the_living_dead.ogv", "format": "Ogg Video", "length": "5760"},
            {"name": "night_of_the_living_dead_512kb.mp4", "format": "512Kb MPEG4", "length": "5760"},
            {"name": "night_of_the_living_dead.mp4", "format": "h.264", "length": "5760"},
            {"name": "night_of_the_living_dead.en.vtt", "format": "SubRip"},
        ],
    }
    collection_search = {
        "response": {
            "numFound": 2,
            "docs": [
                {"identifier": "classic_short_1", "title": "Classic Short", "mediatype": "movies", "runtime": "00:10:00"},
                {"identifier": "old_radio_ep", "title": "Old Time Radio", "mediatype": "audio", "runtime": "00:30:00"},
            ],
        }
    }
    short_meta = {
        "metadata": {"identifier": "classic_short_1", "title": "Classic Short", "mediatype": "movies"},
        "files": [
            {"name": "classic_short_1.mp4", "format": "h.264", "length": "600"},
            {"name": "classic_short_1.srt", "format": "SubRip"},
        ],
    }
    radio_meta = {
        "metadata": {"identifier": "old_radio_ep", "title": "Old Time Radio", "mediatype": "audio"},
        "files": [
            {"name": "old_radio_ep.ogg", "format": "Ogg Vorbis", "length": "1800"},
            {"name": "old_radio_ep.mp3", "format": "VBR MP3", "length": "1800"},
        ],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        p = request.url.path
        if p == "/metadata/night_of_the_living_dead":
            return httpx.Response(200, json=single_item_meta)
        if p == "/metadata/feature_films":
            return httpx.Response(200, json={"metadata": {"identifier": "feature_films", "mediatype": "collection"}, "files": []})
        if p == "/advancedsearch.php":
            return httpx.Response(200, json=collection_search)
        if p == "/metadata/classic_short_1":
            return httpx.Response(200, json=short_meta)
        if p == "/metadata/old_radio_ep":
            return httpx.Response(200, json=radio_meta)
        return httpx.Response(404)

    async def _run() -> None:
        mgr, _store, client = _build_manager(tmp_path, handler)
        settings = ServerSettings()
        sources = [
            ServerListSourceConfig(
                id="ia-single",
                title="IA Single Film",
                kind="archive_org",
                sourceUrl="https://archive.org/details/night_of_the_living_dead",
            ),
            ServerListSourceConfig(
                id="ia-col",
                title="IA Collection",
                kind="archive_org",
                sourceUrl="collection:feature_films",
            ),
        ]
        try:
            idx = await mgr.rebuild(settings, sources)
            assert idx.totalItems == 3

            s0 = mgr.get_slot(0)
            assert s0 is not None
            assert s0.sourceUrl == "https://archive.org/download/night_of_the_living_dead/night_of_the_living_dead.mp4"
            assert s0.subtitleUrl == "https://archive.org/download/night_of_the_living_dead/night_of_the_living_dead.en.vtt"
            assert s0.hasSubtitles is True
            assert s0.thumbnailUrl == "https://archive.org/services/img/night_of_the_living_dead"
            assert s0.mediaType == "video"

            col_targets = [t for t in mgr._slots.values() if t.listId == "ia-col"]
            assert len(col_targets) == 2
            short_t = next(t for t in col_targets if "Classic Short" in t.title)
            assert short_t.sourceUrl == "https://archive.org/download/classic_short_1/classic_short_1.mp4"
            assert short_t.subtitleUrl == "https://archive.org/download/classic_short_1/classic_short_1.srt"
            assert short_t.hasSubtitles is True

            radio_t = next(t for t in col_targets if "Old Time Radio" in t.title)
            assert radio_t.sourceUrl == "https://archive.org/download/old_radio_ep/old_radio_ep.mp3"
            assert radio_t.mediaType == "audio"

            # ServerListItem preserves subtitleUrl & hasSubtitles
            page0 = mgr.get_page(0)
            first_item = next(it for it in page0.items if it.slot == 0)
            assert first_item.hasSubtitles is True
            assert first_item.subtitleUrl == "https://archive.org/download/night_of_the_living_dead/night_of_the_living_dead.en.vtt"
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_http_index_adapter_html_depth_webdav_and_subtitle_pairing(tmp_path: Path) -> None:
    root_html = """<html><body>
      <a href="../">Parent Directory</a>
      <a href="?C=N;O=D">Name</a>
      <a href="movie_one.mkv">movie_one.mkv</a>
      <a href="movie_one.vtt">movie_one.vtt</a>
      <a href="track.wma">track.wma</a>
      <a href="readme.txt">readme.txt</a>
      <a href="sub1/">sub1/</a>
    </body></html>"""
    sub1_html = """<html><body>
      <a href="../">../</a>
      <a href="Show_S01E02.mp4">Show_S01E02.mp4</a>
      <a href="Show_S01E02.de.srt">Show_S01E02.de.srt</a>
      <a href="sub2/">sub2/</a>
    </body></html>"""
    sub2_html = """<html><body>
      <a href="deep.flv">deep.flv</a>
      <a href="sub3/">sub3/</a>
    </body></html>"""
    sub3_html = '<html><body><a href="too_deep.mp4">too_deep.mp4</a></body></html>'

    webdav_xml = """<?xml version="1.0" encoding="utf-8"?>
    <d:multistatus xmlns:d="DAV:">
      <d:response>
        <d:href>/dav/</d:href>
        <d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat>
      </d:response>
      <d:response>
        <d:href>/dav/concert.mka</d:href>
        <d:propstat><d:prop><d:resourcetype/></d:prop></d:propstat>
      </d:response>
      <d:response>
        <d:href>/dav/live.mpd</d:href>
        <d:propstat><d:prop><d:resourcetype/></d:prop></d:propstat>
      </d:response>
      <d:response>
        <d:href>/dav/live.ass</d:href>
        <d:propstat><d:prop><d:resourcetype/></d:prop></d:propstat>
      </d:response>
    </d:multistatus>"""

    def handler(request: httpx.Request) -> httpx.Response:
        p = request.url.path
        if p == "/files/":
            return httpx.Response(200, text=root_html, headers={"content-type": "text/html"})
        if p == "/files/sub1/":
            return httpx.Response(200, text=sub1_html, headers={"content-type": "text/html"})
        if p == "/files/sub1/sub2/":
            return httpx.Response(200, text=sub2_html, headers={"content-type": "text/html"})
        if p == "/files/sub1/sub2/sub3/":
            return httpx.Response(200, text=sub3_html, headers={"content-type": "text/html"})
        if p == "/dav/" and request.method == "GET":
            return httpx.Response(405)
        if p == "/dav/" and request.method == "PROPFIND":
            return httpx.Response(207, text=webdav_xml, headers={"content-type": "application/xml"})
        return httpx.Response(404)

    async def _run() -> None:
        mgr, _store, client = _build_manager(tmp_path, handler)
        settings = ServerSettings()
        sources = [
            ServerListSourceConfig(id="html-idx", title="HTML Index", kind="http_index", sourceUrl="https://files.example.com/files/"),
            ServerListSourceConfig(id="dav-idx", title="WebDAV Index", kind="http_index", sourceUrl="https://files.example.com/dav/"),
        ]
        try:
            await mgr.rebuild(settings, sources)
            html_targets = [t for t in mgr._slots.values() if t.listId == "html-idx"]
            urls = {t.sourceUrl for t in html_targets}
            assert "https://files.example.com/files/movie_one.mkv" in urls
            assert "https://files.example.com/files/track.wma" in urls
            assert "https://files.example.com/files/sub1/Show_S01E02.mp4" in urls
            assert "https://files.example.com/files/sub1/sub2/deep.flv" in urls
            # Depth 3 is bounded out
            assert "https://files.example.com/files/sub1/sub2/sub3/too_deep.mp4" not in urls

            mkv_t = next(t for t in html_targets if t.sourceUrl.endswith("movie_one.mkv"))
            assert mkv_t.mediaType == "video"
            assert mkv_t.subtitleUrl == "https://files.example.com/files/movie_one.vtt"
            assert mkv_t.hasSubtitles is True

            wma_t = next(t for t in html_targets if t.sourceUrl.endswith("track.wma"))
            assert wma_t.mediaType == "audio"

            ep_t = next(t for t in html_targets if t.sourceUrl.endswith("Show_S01E02.mp4"))
            assert ep_t.subtitleUrl == "https://files.example.com/files/sub1/Show_S01E02.de.srt"
            assert ep_t.hasSubtitles is True

            dav_targets = [t for t in mgr._slots.values() if t.listId == "dav-idx"]
            assert len(dav_targets) == 2
            mka_t = next(t for t in dav_targets if t.sourceUrl.endswith("concert.mka"))
            assert mka_t.mediaType == "audio"
            mpd_t = next(t for t in dav_targets if t.sourceUrl.endswith("live.mpd"))
            assert mpd_t.mediaType == "live"
            assert mpd_t.subtitleUrl == "https://files.example.com/dav/live.ass"
            assert mpd_t.hasSubtitles is True
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_peertube_funkwhale_and_xtream_adapters_with_redaction(tmp_path: Path) -> None:
    pt_root = {
        "total": 1,
        "data": [
            {
                "name": "PeerTube Root Video",
                "url": "https://tube.example.com/w/abc123",
                "duration": 180,
                "thumbnailPath": "/static/thumb1.jpg",
                "channel": {"displayName": "Blender Channel"},
            }
        ],
    }
    pt_chan = {
        "total": 1,
        "data": [
            {
                "name": "Direct File Video",
                "duration": 240,
                "thumbnailPath": "/static/thumb2.jpg",
                "channel": {"displayName": "Open Cinema"},
                "files": [{"resolution": {"id": 1080}, "fileUrl": "https://tube.example.com/static/direct1080.mp4"}],
            }
        ],
    }
    pt_pl = {
        "total": 1,
        "data": [
            {
                "position": 1,
                "video": {
                    "name": "HLS Playlist Video",
                    "duration": 300,
                    "thumbnailPath": "/static/thumb3.jpg",
                    "streamingPlaylists": [{"playlistUrl": "https://tube.example.com/hls/master.m3u8"}],
                    "account": {"displayName": "Playlist Host"},
                },
            }
        ],
    }
    fw_tracks = {
        "count": 1,
        "next": None,
        "results": [
            {
                "title": "Ambient Drift",
                "listen_url": "/api/v1/listen/track-uuid-1/?upload=1",
                "duration": 215,
                "artist": {"name": "Pod Artist"},
                "album": {
                    "title": "Open Waves",
                    "cover": {"urls": {"medium_square_crop": "/media/covers/wave.jpg"}},
                },
            }
        ],
    }
    xtream_live = [
        {"stream_id": 42, "name": "News HD", "stream_icon": "https://cdn.example.com/news.png", "category_id": "5"}
    ]
    xtream_vod = [
        {"stream_id": 101, "name": "Space Movie", "container_extension": "mkv", "category_id": "5"}
    ]
    xtream_series = [{"series_id": 300, "name": "Galaxy Show", "cover": "https://cdn.example.com/gs.jpg", "category_id": "5"}]
    xtream_series_info = {
        "episodes": {
            "1": [
                {
                    "id": "501",
                    "season": 1,
                    "episode_num": 1,
                    "title": "Pilot",
                    "container_extension": "mp4",
                    "info": {"duration_secs": 2700},
                }
            ]
        }
    }

    def handler(request: httpx.Request) -> httpx.Response:
        p = request.url.path
        if p == "/api/v1/videos":
            return httpx.Response(200, json=pt_root)
        if p == "/api/v1/video-channels/blender_open/videos":
            return httpx.Response(200, json=pt_chan)
        if p == "/api/v1/video-playlists/pl42/videos":
            return httpx.Response(200, json=pt_pl)
        if p == "/api/v1/channels/chan-uuid-9/tracks/":
            return httpx.Response(200, json=fw_tracks)
        if p == "/player_api.php":
            action = request.url.params.get("action")
            if action == "get_live_streams":
                return httpx.Response(200, json=xtream_live)
            if action == "get_vod_streams":
                return httpx.Response(200, json=xtream_vod)
            if action == "get_series":
                return httpx.Response(200, json=xtream_series)
            if action == "get_series_info":
                return httpx.Response(200, json=xtream_series_info)
        return httpx.Response(404)

    async def _run() -> None:
        mgr, _store, client = _build_manager(tmp_path, handler)
        settings = ServerSettings()
        sources = [
            ServerListSourceConfig(id="pt-root", title="PT Root", kind="peertube", sourceUrl="https://tube.example.com"),
            ServerListSourceConfig(id="pt-chan", title="PT Chan", kind="peertube", sourceUrl="https://tube.example.com/c/blender_open"),
            ServerListSourceConfig(id="pt-pl", title="PT Pl", kind="peertube", sourceUrl="https://tube.example.com/w/p/pl42"),
            ServerListSourceConfig(id="fw-chan", title="FW Chan", kind="funkwhale", sourceUrl="https://audio.example.com/channels/chan-uuid-9"),
            ServerListSourceConfig(
                id="xt-priv",
                title="Xtream IPTV",
                kind="xtream",
                baseUrl="https://xtream.example.com:8080",
                username="alice_user",
                apiKey="super_secret_pw",
                itemTypes="Live,VOD,Series",
                sectionId="5",
            ),
        ]
        try:
            await mgr.rebuild(settings, sources)

            pt_r = next(t for t in mgr._slots.values() if t.listId == "pt-root")
            assert pt_r.sourceUrl == "https://tube.example.com/w/abc123"
            assert pt_r.thumbnailUrl == "https://tube.example.com/static/thumb1.jpg"
            assert "Blender Channel" in pt_r.subtitle

            pt_c = next(t for t in mgr._slots.values() if t.listId == "pt-chan")
            assert pt_c.sourceUrl == "https://tube.example.com/static/direct1080.mp4"

            pt_p = next(t for t in mgr._slots.values() if t.listId == "pt-pl")
            assert pt_p.sourceUrl == "https://tube.example.com/hls/master.m3u8"
            assert pt_p.mediaType == "video"

            fw = next(t for t in mgr._slots.values() if t.listId == "fw-chan")
            assert fw.sourceUrl == "https://audio.example.com/api/v1/listen/track-uuid-1/?upload=1"
            assert fw.mediaType == "audio"
            assert fw.thumbnailUrl == "https://audio.example.com/media/covers/wave.jpg"
            assert "Pod Artist" in fw.subtitle

            xt_targets = [t for t in mgr._slots.values() if t.listId == "xt-priv"]
            assert len(xt_targets) == 3
            xt_live = next(t for t in xt_targets if t.mediaType == "live")
            assert xt_live.sourceUrl == "https://xtream.example.com:8080/live/alice_user/super_secret_pw/42.m3u8"
            assert "alice_user" not in xt_live.publicSourceUrl
            assert "super_secret_pw" not in xt_live.publicSourceUrl
            assert xt_live.publicSourceUrl == "https://xtream.example.com:8080/live/***/***/42.m3u8"

            xt_vod = next(t for t in xt_targets if "Space Movie" in t.title)
            assert xt_vod.sourceUrl == "https://xtream.example.com:8080/movie/alice_user/super_secret_pw/101.mkv"

            xt_ep = next(t for t in xt_targets if "Galaxy Show" in t.title)
            assert xt_ep.sourceUrl == "https://xtream.example.com:8080/series/alice_user/super_secret_pw/501.mp4"
            assert xt_ep.seriesName == "Galaxy Show"
            assert xt_ep.seasonNumber == 1
            assert xt_ep.episodeNumber == 1

            # Credential redaction in public pages, web catalog, series, and _strip_api_key
            assert ServerListManager._strip_api_key(
                "https://xtream.example.com/player_api.php?username=alice_user&password=super_secret_pw&action=get_live_streams"
            ) == "https://xtream.example.com/player_api.php?action=get_live_streams"

            web_json = json.dumps(mgr.get_web_catalog_page(list_id="xt-priv"))
            series_json = json.dumps(mgr.get_grouped_series())
            for blob in (web_json, series_json):
                assert "alice_user" not in blob
                assert "super_secret_pw" not in blob
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_playlist_wrappers_in_server_lists_and_api_resolve(tmp_path: Path) -> None:
    pls_body = "[playlist]\nFile1=https://radio.example.com/stream.mp3\nTitle1=PLS Stream\nLength1=120\n"
    xspf_body = (
        '<playlist version="1" xmlns="http://xspf.org/ns/0/"><trackList>'
        "<track><location>https://cdn.example.com/movie.mkv</location><title>XSPF Movie</title><duration>90000</duration></track>"
        "</trackList></playlist>"
    )
    asx_body = '<asx version="3.0"><entry><title>ASX Live</title><ref href="srt://ingest.example.com:9000"/></entry></asx>'

    # Direct parser wrapper & parse_m3u_catalog fallback
    assert parse_playlist_catalog(pls_body, url_or_ct="https://radio.example.com/test.pls")[0].title == "PLS Stream"
    assert parse_m3u_catalog(xspf_body)[0].title == "XSPF Movie"
    assert parse_m3u_catalog(asx_body)[0].url == "srt://ingest.example.com:9000"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/radio.pls":
            return httpx.Response(200, text=pls_body, headers={"content-type": "audio/x-scpls"})
        if request.url.path == "/list.xspf":
            return httpx.Response(200, text=xspf_body, headers={"content-type": "application/xspf+xml"})
        if request.url.path == "/list.asx":
            return httpx.Response(200, text=asx_body, headers={"content-type": "video/x-ms-asf"})
        return httpx.Response(404)

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(enableWebRemoteRooms=True, enablePublicSearch=True))
    store.save_server_list_sources(
        [ServerListSourceConfig(id="pls-list", title="PLS List", kind="m3u_catalog", sourceUrl="https://radio.example.com/radio.pls")]
    )
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _NoYtdlpResolver(updater, dns_resolver=lambda _: ["93.184.216.34"], http_client=http_client)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        http_client=http_client,
        enable_background_tasks=False,
        search_rate_limit_per_min=60,
    )
    with TestClient(app) as client:
        # ServerList fetched .pls via _fetch_m3u_catalog
        sl_cat = client.get("/api/v1/server-lists/catalog").json()
        assert sl_cat["totalItems"] == 1
        assert sl_cat["items"][0]["title"] == "PLS Stream"

        # /api/v1/playlist/resolve URL mode for .pls, .xspf, .asx
        for url, exp_type, exp_title in (
            ("https://radio.example.com/radio.pls", "pls", "PLS Stream"),
            ("https://cdn.example.com/list.xspf", "xspf", "XSPF Movie"),
            ("https://cdn.example.com/list.asx", "asx", "ASX Live"),
        ):
            r = client.post("/api/v1/playlist/resolve", json={"url": url})
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["sourceType"] == exp_type
            assert body["count"] == 1
            assert body["tracks"][0]["title"] == exp_title

        # /api/v1/playlist/resolve inline upload/paste text mode for .pls, .xspf, .asx
        for text_payload, exp_type in ((pls_body, "pls"), (xspf_body, "xspf"), (asx_body, "asx")):
            r_txt = client.post("/api/v1/playlist/resolve", json={"m3uText": text_payload})
            assert r_txt.status_code == 200, r_txt.text
            assert r_txt.json()["sourceType"] == exp_type
            assert r_txt.json()["count"] == 1

        # XXE payload in playlist import rejected cleanly with 400
        r_xxe = client.post(
            "/api/v1/playlist/resolve",
            json={"m3uText": '<!DOCTYPE playlist [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><playlist version="1"><trackList/></playlist>'},
        )
        assert r_xxe.status_code == 400


def test_dash_srt_live_restream_sidecar_subs_and_xtream_validator_api(tmp_path: Path) -> None:
    vtt_item = "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nArchive Sidecar Cue\n"
    srt_override = "1\n00:00:02,000 --> 00:00:04,000\nExplicit Override Cue\n"
    ia_meta = {
        "metadata": {"identifier": "sub_item", "title": "Subtitled IA Movie", "mediatype": "movies"},
        "files": [
            {"name": "sub_item.mp4", "format": "h.264", "length": "120"},
            {"name": "sub_item.en.vtt", "format": "WebVTT"},
        ],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        p = request.url.path
        if p == "/metadata/sub_item":
            return httpx.Response(200, json=ia_meta)
        if p == "/download/sub_item/sub_item.en.vtt":
            return httpx.Response(200, text=vtt_item)
        if p == "/subs/override.srt":
            return httpx.Response(200, text=srt_override)
        if p == "/player_api.php":
            if request.url.params.get("action") == "get_live_streams":
                return httpx.Response(200, json=[{"stream_id": 7, "name": "Secret Cam"}])
            return httpx.Response(200, json=[])
        return httpx.Response(404)

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(enableLiveRestream=True, enableSubtitles=True, enableWebRemoteRooms=True))
    store.save_server_list_sources(
        [
            ServerListSourceConfig(id="ia-sub", title="IA Sub", kind="archive_org", sourceUrl="https://archive.org/details/sub_item"),
            ServerListSourceConfig(
                id="xt-secret",
                title="Xtream Private",
                kind="xtream",
                baseUrl="https://hidden-xtream.example.com",
                username="xt_user",
                apiKey="xt_pass",
                itemTypes="Live",
            ),
            ServerListSourceConfig(
                id="srt-manual",
                title="SRT Manual",
                kind="manual",
                entries=[],
            ),
        ]
    )
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="cat",
                title="Cat",
                entries=[PlaylistEntrySource(url="https://cdn.example.com/demo.mkv", title="Demo MKV", mediaType="video")],
            )
        ]
    )

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _NoYtdlpResolver(updater, dns_resolver=lambda _: ["93.184.216.34"], http_client=http_client)
    tc = TranscodeManager(
        work_dir=tmp_path / "tc",
        ffmpeg_path="ffmpeg",
        ffprobe_path="ffprobe",
        dns_resolver=lambda _: ["93.184.216.34"],
    )
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        transcode_manager=tc,
        http_client=http_client,
        enable_background_tasks=False,
        room_rate_limit_per_min=60,
        relay_rate_limit_per_min=60,
    )

    with TestClient(app, base_url="https://relay.example.com") as client:
        # 1. DASH .mpd (VOD vs live), srt://, udp://, mms:// & extended containers via /api/v1/r and /api/v1/rooms
        dash_vod_job = _make_fake_job(tc, "d10000000000000000000001", "https://cdn.example.com/vod.mpd", is_live=False)
        with patch.object(tc, "ensure_live_restream_job", new=AsyncMock(return_value=dash_vod_job)) as mock_dash:
            r_dash = client.get("/api/v1/r/android", params={"u": "https://cdn.example.com/vod.mpd"}, follow_redirects=False)
            assert r_dash.status_code == 302
            assert r_dash.headers["x-vrvideo-transcode"] == "live-hls"
            assert r_dash.headers["x-vrvideo-media-type"] == "video"
            assert mock_dash.await_args.kwargs["is_dash_source"] is True

        dash_live_job = _make_fake_job(tc, "d11000000000000000000001", "https://cdn.example.com/live.mpd", is_live=True)
        enq_dash = client.post("/api/v1/rooms/0/enqueue", json={"url": "https://cdn.example.com/live.mpd", "title": "DASH Live"})
        assert enq_dash.status_code == 201
        assert enq_dash.json()["item"]["mediaType"] == "live"
        with patch.object(tc, "ensure_live_restream_job", new=AsyncMock(return_value=dash_live_job)) as mock_dash_live:
            r_dash_room = client.get(f"/api/v1/rooms/0/pc/{enq_dash.json()['slot']}", follow_redirects=False)
            assert r_dash_room.status_code == 302
            assert r_dash_room.headers["x-vrvideo-transcode"] == "live-hls"
            assert r_dash_room.headers["x-vrvideo-media-type"] == "live"
            assert mock_dash_live.await_args.kwargs["is_dash_source"] is True

        srt_job = _make_fake_job(tc, "d20000000000000000000002", "srt://ingest.example.com:9000", is_live=True)
        with patch.object(tc, "ensure_live_restream_job", new=AsyncMock(return_value=srt_job)):
            r_srt = client.get("/api/v1/r/pc", params={"u": "srt://ingest.example.com:9000"}, follow_redirects=False)
            assert r_srt.status_code == 302
            assert r_srt.headers["x-vrvideo-transcode"] == "live-hls"
            assert r_srt.headers["x-vrvideo-media-type"] == "live"

        for proto_url, key in (
            ("udp://relay.example.com:5000", "d30000000000000000000003"),
            ("rtp://relay.example.com:5004", "d40000000000000000000004"),
            ("mms://radio.example.com/live", "d50000000000000000000005"),
        ):
            p_job = _make_fake_job(tc, key, proto_url, is_live=True)
            with patch.object(tc, "ensure_live_restream_job", new=AsyncMock(return_value=p_job)):
                r_p = client.get("/api/v1/r/android", params={"u": proto_url}, follow_redirects=False)
                assert r_p.status_code == 302
                assert r_p.headers["x-vrvideo-transcode"] == "live-hls"

        flv_job = _make_fake_job(tc, "d60000000000000000000006", "https://cdn.example.com/clip.flv", is_live=True)
        with patch.object(tc, "ensure_live_restream_job", new=AsyncMock(return_value=flv_job)):
            r_flv = client.get("/api/v1/r/pc", params={"u": "https://cdn.example.com/clip.flv"}, follow_redirects=False)
            assert r_flv.status_code == 302
            assert r_flv.headers["x-vrvideo-transcode"] == "live-hls"

        for ext_url, exp_mt in (
            ("https://cdn.example.com/clip.mkv", "video"),
            ("https://cdn.example.com/clip.avi", "video"),
            ("https://cdn.example.com/clip.wmv", "video"),
            ("https://cdn.example.com/clip.ogv", "video"),
            ("https://cdn.example.com/song.wma", "audio"),
            ("https://cdn.example.com/song.aiff", "audio"),
            ("https://cdn.example.com/song.mka", "audio"),
        ):
            r_ext = client.get("/api/v1/r/pc", params={"u": ext_url}, follow_redirects=False)
            assert r_ext.status_code == 302
            assert r_ext.headers["location"] == ext_url
            assert r_ext.headers["x-vrvideo-media-type"] == exp_mt

        # 2. Analytics records live_restream for DASH & SRT/UDP/RTP/MMS
        tok = app.state.runtime.internal_token
        analytics_res = client.get("/api/v1/internal/analytics", headers={"X-VRVideo-Internal-Token": tok}).json()
        assert analytics_res["today"]["sources"]["live_restream"] >= 5

        # 3. Sidecar subtitles on /api/v1/server-lists/subs/{slot}.json and ?subtitleUrl= override
        sl_subs = client.get("/api/v1/server-lists/subs/0.json")
        assert sl_subs.status_code == 200, sl_subs.text
        assert sl_subs.json()["cues"] == [[1.0, 3.0, "Archive Sidecar Cue"]]

        cat_subs_override = client.get(
            "/api/v1/subs/0.json",
            params={"subtitleUrl": "https://cdn.example.com/subs/override.srt"},
        )
        assert cat_subs_override.status_code == 200, cat_subs_override.text
        assert cat_subs_override.json()["cues"] == [[2.0, 4.0, "Explicit Override Cue"]]

        # SSRF subtitleUrl rejected with 400
        bad_sub = client.get("/api/v1/subs/0.json", params={"subtitleUrl": "http://127.0.0.1/secret.vtt"})
        assert bad_sub.status_code == 400

        # 4. Validator list metadata & report must NEVER leak xtream host/credentials
        val_meta = app.state.runtime._get_validator_list_metadata()
        assert val_meta["xt-secret"]["kind"] == "xtream"
        assert val_meta["xt-secret"]["sourceUrl"] == ""
        rep = client.get(
            "/api/v1/internal/validator/report",
            params={"listId": "xt-secret", "format": "json", "status": "all"},
            headers={"X-VRVideo-Internal-Token": tok},
        ).text
        assert "hidden-xtream.example.com" not in rep
        assert "xt_user" not in rep
        assert "xt_pass" not in rep


def test_community_url_normalization_and_portal_html_wrapper_live_support(tmp_path: Path) -> None:
    # Community dedupe normalization across new platforms
    assert canonical_dedupe_key("https://artist.bandcamp.com/track/demo/?from=search&utm_source=x") == "https://artist.bandcamp.com/track/demo"
    assert canonical_dedupe_key("https://www.mixcloud.com/dj/mix/?utm_medium=share") == canonical_dedupe_key("https://mixcloud.com/dj/mix")
    assert canonical_dedupe_key("https://www.archive.org/details/feature_films/") == canonical_dedupe_key("https://archive.org/details/feature_films")
    assert canonical_dedupe_key("https://www.rumble.com/v12345-demo.html?e9s=src") == canonical_dedupe_key("https://rumble.com/v12345-demo.html")
    assert canonical_dedupe_key("https://www.odysee.com/@user:1/video:2/?r=abc") == canonical_dedupe_key("https://odysee.com/@user:1/video:2")
    assert canonical_dedupe_key("https://video.blender.org/w/abc123/?start=10") == canonical_dedupe_key("https://video.blender.org/w/abc123")

    # Portal HTML accept attribute & hints
    assert 'accept=".m3u,.m3u8,.pls,.xspf,.asx,' in PORTAL_HTML
    assert "srt://" in PORTAL_HTML and ".mpd" in PORTAL_HTML

    node_bin = shutil.which("node")
    assert node_bin, "Node.js required to verify portal JS helpers"
    m = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert m is not None
    js_file = tmp_path / "portal_phase2.js"
    js_file.write_text(m.group(1), encoding="utf-8")

    harness = r"""
const fs = require("fs");
const vm = require("vm");
const scriptSrc = fs.readFileSync(process.argv[2], "utf8");
function makeClassList(initial) {
  const set = new Set(initial || []);
  return {
    add: (c) => set.add(c),
    remove: (c) => set.delete(c),
    toggle: (c, f) => { if (f === undefined) { if (set.has(c)) set.delete(c); else set.add(c); } else if (f) set.add(c); else set.delete(c); },
    contains: (c) => set.has(c),
  };
}
function makeEl(id, hidden) {
  const listeners = {};
  return {
    id: id || "", tagName: "DIV", value: "", textContent: "", attrs: {}, children: [], style: {},
    classList: makeClassList(hidden ? ["hidden"] : []),
    addEventListener(evt, fn) { (listeners[evt] = listeners[evt] || []).push(fn); },
    dispatch(evt, evObj) { for (const fn of (listeners[evt] || [])) fn(evObj || { target: this, preventDefault() {} }); },
    setAttribute(k, v) { this.attrs[k] = String(v); }, getAttribute(k) { return this.attrs[k] ?? null; },
    hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k); }, removeAttribute(k) { delete this.attrs[k]; },
    appendChild(c) { this.children.push(c); return c; }, querySelectorAll() { return []; },
  };
}
const hiddenIds = new Set(["directUrlBar", "directPlaylistResolveBtn", "directM3uBadge", "directWebBadge", "directPlaylistBadge"]);
const elements = new Map();
function getEl(id) { if (!elements.has(id)) elements.set(id, makeEl(id, hiddenIds.has(id))); return elements.get(id); }
const fetchCalls = [];
const sandbox = {
  console, URL, URLSearchParams, Date, Math, JSON, encodeURIComponent, decodeURIComponent, setTimeout, clearTimeout,
  window: { location: { origin: "https://relay.example.com", pathname: "/", search: "", hash: "" }, addEventListener() {} },
  document: {
    documentElement: { lang: "en" }, title: "",
    getElementById: getEl,
    createElement: () => makeEl("", false), createTextNode: (t) => ({ textContent: String(t) }), querySelectorAll: () => [],
  },
  fetch: (url, opts) => {
    fetchCalls.push({ url, opts: opts || {} });
    return Promise.resolve({ status: 200, text: () => Promise.resolve(JSON.stringify({ ok: true, slot: 0, item: {} })), json: () => Promise.resolve({}) });
  },
};
sandbox.window.document = sandbox.document;
vm.createContext(sandbox);
vm.runInContext(scriptSrc, sandbox);
function check(cond, msg) { if (!cond) { console.error("FAIL:", msg); process.exit(1); } }
async function run() {
  const liveQuery = getEl("liveQuery");
  getEl("roomNumberInput").value = "1";

  // srt:// normalized & dispatched as live
  liveQuery.value = "srt://ingest.example.com:9000";
  liveQuery.dispatch("input");
  check(!getEl("directUrlBar").classList.contains("hidden"), "directUrlBar visible for srt://");
  getEl("directPlayNowBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 20));
  const srtPayload = JSON.parse(fetchCalls.filter((c) => c.url.includes("/enqueue")).pop().opts.body);
  check(srtPayload.url === "srt://ingest.example.com:9000" && srtPayload.mediaType === "live", "srt enqueue payload");

  // .mpd detected as live & not treated as generic web preview
  liveQuery.value = "https://cdn.example.com/live.mpd";
  liveQuery.dispatch("input");
  check(getEl("directWebBadge").classList.contains("hidden"), "mpd not web badge");
  getEl("directPlayNowBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 20));
  const mpdPayload = JSON.parse(fetchCalls.filter((c) => c.url.includes("/enqueue")).pop().opts.body);
  check(mpdPayload.mediaType === "live", "mpd mediaType is live");

  // .wma detected as audio
  liveQuery.value = "https://cdn.example.com/song.wma";
  liveQuery.dispatch("input");
  getEl("directSendRoomBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 20));
  const wmaPayload = JSON.parse(fetchCalls.filter((c) => c.url.includes("/enqueue")).pop().opts.body);
  check(wmaPayload.mediaType === "audio", "wma mediaType is audio");

  // .pls, .xspf, .asx recognized as importable playlists
  for (const plUrl of [
    "https://radio.example.com/listen.pls",
    "https://cdn.example.com/list.xspf",
    "https://cdn.example.com/list.asx"
  ]) {
    liveQuery.value = plUrl;
    liveQuery.dispatch("input");
    check(!getEl("directPlaylistResolveBtn").classList.contains("hidden"), "Import Playlist visible for " + plUrl);
    check(!getEl("directM3uBadge").classList.contains("hidden"), "M3U/Playlist badge visible for " + plUrl);
  }

  // Direct Fallback Link supports srt:// & mmsh://
  getEl("srcUrl").value = "mmsh://radio.example.com/live";
  getEl("platform").value = "pc";
  getEl("srcUrl").dispatch("input");
  check(getEl("outUrl").value === "https://relay.example.com/api/v1/r/pc?u=" + encodeURIComponent("mmsh://radio.example.com/live"), "relay link for mmsh://");

  console.log("OK");
}
run().catch((e) => { console.error(e); process.exit(1); });
"""
    h_file = tmp_path / "harness_p2.js"
    h_file.write_text(harness, encoding="utf-8")
    proc = subprocess.run([node_bin, str(h_file), str(js_file)], capture_output=True, text=True)
    assert proc.returncode == 0, f"{proc.stderr}\n{proc.stdout}"
    assert "OK" in proc.stdout


def test_room_enqueue_extended_live_schemes_and_invalid_rejections(tmp_path: Path) -> None:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(enableLiveRestream=True, enableWebRemoteRooms=True))

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(lambda _req: httpx.Response(404)))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _NoYtdlpResolver(updater, dns_resolver=lambda _: ["93.184.216.34"], http_client=http_client)
    tc = TranscodeManager(
        work_dir=tmp_path / "tc",
        ffmpeg_path="ffmpeg",
        ffprobe_path="ffprobe",
        dns_resolver=lambda _: ["93.184.216.34"],
    )
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        transcode_manager=tc,
        http_client=http_client,
        enable_background_tasks=False,
        room_rate_limit_per_min=60,
        relay_rate_limit_per_min=60,
    )

    with TestClient(app, base_url="https://relay.example.com") as client:
        for stream_url, title in (
            ("srt://ingest.example.com:9000", "SRT Feed"),
            ("udp://relay.example.com:5000", "UDP Feed"),
            ("rtp://relay.example.com:5004", "RTP Feed"),
            ("mms://radio.example.com/live", "MMS Radio"),
            ("mmsh://radio.example.com/live", "MMSH Radio"),
        ):
            res = client.post("/api/v1/rooms/1/enqueue", json={"url": stream_url, "title": title})
            assert res.status_code == 201, res.text
            payload = res.json()
            assert payload["item"]["sourceUrl"] == stream_url
            assert payload["item"]["mediaType"] == "live"
            assert payload["item"]["preferredBackend"] == "avpro"

        for invalid_url in (
            "ftp://files.example.com/video.mp4",
            "javascript:alert(1)",
        ):
            bad_res = client.post("/api/v1/rooms/1/enqueue", json={"url": invalid_url})
            assert bad_res.status_code == 400, bad_res.text

        # Direct RoomManager.enqueue check ensures rooms.py validates ALLOWED_LIVE_SCHEMES itself
        rm = app.state.runtime.room_manager
        for invalid_direct in ("", "ftp://files.example.com/video.mp4", "javascript:alert(1)"):
            with pytest.raises(RoomError) as exc_info:
                rm.enqueue(1, source_url=invalid_direct)
            assert exc_info.value.status_code == 400
            assert "srt://" in str(exc_info.value)
