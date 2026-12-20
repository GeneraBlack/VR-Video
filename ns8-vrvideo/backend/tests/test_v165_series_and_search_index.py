from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from app import PROTOCOL_VERSION, SERVER_VERSION
from app.main import create_app
from app.models import (
    ResolvedServerListTarget,
    ServerListEntrySource,
    ServerListSourceConfig,
    ServerSettings,
)
from app.portal_html import PORTAL_HTML
from app.resolver import MediaResolver
from app.search import LiveSearchService
from app.server_lists import extract_series_episode_info, parse_cdnbean_or_generic_items
from app.store import StateStore
from app.updater import YtdlpUpdater

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _build_app(
    tmp_path: Path,
    *,
    sources: list[ServerListSourceConfig] | None = None,
    settings: ServerSettings | None = None,
    http_client: httpx.AsyncClient | None = None,
    search_rate_limit_per_min: int = 30,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(
        settings or ServerSettings(enablePublicSearch=True, enableWebRemoteRooms=True)
    )
    if sources is not None:
        store.save_server_list_sources(sources)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    return create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=http_client,
        search_rate_limit_per_min=search_rate_limit_per_min,
    )


def test_server_version_is_1_7_1(tmp_path: Path) -> None:
    assert SERVER_VERSION == "2.13.1"
    assert PROTOCOL_VERSION == 1

    app = _build_app(tmp_path)
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["serverVersion"] == "2.13.1"

        cfg = client.get("/api/v1/config.json")
        assert cfg.status_code == 200
        cfg_json = cfg.json()
        _validator("config").validate(cfg_json)
        assert cfg_json["serverVersion"] == "2.13.1"


def test_extract_series_episode_info_and_cdnbean_parsing() -> None:
    assert extract_series_episode_info(
        "Star Chronicles S02E05 - The Beacon",
        series_name="Star Chronicles",
        season_num=2,
        ep_num=5,
    ) == ("Star Chronicles", 2, 5)

    # Regex fallback when series_name is empty
    assert extract_series_episode_info("Cosmic Show S01E03 - Pilot") == ("Cosmic Show", 1, 3)
    assert extract_series_episode_info("Nova Trek - S2E104 Finale") == ("Nova Trek", 2, 104)

    # Non-series titles stay empty
    assert extract_series_episode_info("Inception (2010)") == ("", 0, 0)
    assert extract_series_episode_info("") == ("", 0, 0)

    # Bool values rejected cleanly
    assert extract_series_episode_info("Show", series_name="Show", season_num=True, ep_num=False) == ("Show", 0, 0)

    parsed = parse_cdnbean_or_generic_items(
        [
            {
                "SeriesName": "Space Saga",
                "SeasonNumber": 2,
                "EpisodeNumber": 4,
                "EpisodeTitle": "Orbit",
                "StreamUrl": "https://cdn.example.com/s2e4.mp4",
            },
            {
                "Title": "Retro Tales S01E07 - Mystery",
                "StreamUrl": "https://cdn.example.com/retro_s1e7.mp4",
            },
            {
                "Title": "Standalone Film",
                "Year": 2024,
                "StreamUrl": "https://cdn.example.com/film.mp4",
            },
        ]
    )
    assert len(parsed) == 3
    assert (parsed[0].seriesName, parsed[0].seasonNumber, parsed[0].episodeNumber) == ("Space Saga", 2, 4)
    assert (parsed[1].seriesName, parsed[1].seasonNumber, parsed[1].episodeNumber) == ("Retro Tales", 1, 7)
    assert (parsed[2].seriesName, parsed[2].seasonNumber, parsed[2].episodeNumber) == ("", 0, 0)


def test_jellyfin_episode_sort_fix_and_custom_sort_preserved(tmp_path: Path) -> None:
    seen_sort_by: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        include_types = request.url.params.get("includeItemTypes", "")
        parent_id = request.url.params.get("parentId", "default")
        seen_sort_by[f"{include_types}:{parent_id}"] = request.url.params.get("sortBy", "")
        return httpx.Response(200, json={"Items": [], "TotalRecordCount": 0})

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    sources = [
        ServerListSourceConfig(
            id="jf-episodes-default",
            title="Serien",
            kind="jellyfin",
            baseUrl="https://media.public.example",
            apiKey="JF_SECRET_SORT",
            itemTypes="Episode",
            parentId="ep_default",
        ),
        ServerListSourceConfig(
            id="jf-episodes-custom",
            title="Neueste Episoden",
            kind="jellyfin",
            baseUrl="https://media.public.example",
            apiKey="JF_SECRET_SORT",
            itemTypes="Episode",
            sortBy="DateCreated",
            parentId="ep_custom",
        ),
        ServerListSourceConfig(
            id="jf-movies",
            title="Filme",
            kind="jellyfin",
            baseUrl="https://media.public.example",
            apiKey="JF_SECRET_SORT",
            itemTypes="Movie",
            parentId="mov_default",
        ),
    ]
    app = _build_app(tmp_path, sources=sources, http_client=http_client)
    with TestClient(app) as client:
        assert client.get("/api/v1/server-lists/index.json").status_code == 200

    assert seen_sort_by["Episode:ep_default"] == "SeriesSortName,ParentIndexNumber,IndexNumber"
    assert seen_sort_by["Episode:ep_custom"] == "DateCreated"
    assert seen_sort_by["Movie:mov_default"] == "SortName"


def test_contiguous_series_grouping_index_groups_and_search_index_alignment(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        item_types = request.url.params.get("includeItemTypes", "")
        if item_types == "Movie":
            return httpx.Response(
                200,
                json={
                    "Items": [
                        {"Id": "m1", "Name": "Action Alpha", "Type": "Movie", "ProductionYear": 2021, "RunTimeTicks": 60_000_000_000},
                        {"Id": "m2", "Name": "Action Beta", "Type": "Movie", "ProductionYear": 2022, "RunTimeTicks": 60_000_000_000},
                        {"Id": "m3", "Name": "Action Gamma", "Type": "Movie", "ProductionYear": 2023, "RunTimeTicks": 60_000_000_000},
                    ],
                    "TotalRecordCount": 3,
                },
            )
        if item_types == "Episode":
            # Intentionally shuffled order across two series and two seasons!
            assert request.url.params.get("sortBy") == "SeriesSortName,ParentIndexNumber,IndexNumber"
            return httpx.Response(
                200,
                json={
                    "Items": [
                        {
                            "Id": "ep_b21",
                            "Name": "Return",
                            "SeriesName": "Beta Show",
                            "ParentIndexNumber": 2,
                            "IndexNumber": 1,
                            "Type": "Episode",
                            "RunTimeTicks": 27_000_000_000,
                            "ImageTags": {"Primary": "tb21"},
                        },
                        {
                            "Id": "ep_a13",
                            "Name": "Third",
                            "SeriesName": "Alpha Tales",
                            "ParentIndexNumber": 1,
                            "IndexNumber": 3,
                            "Type": "Episode",
                            "RunTimeTicks": 24_000_000_000,
                        },
                        {
                            "Id": "ep_b12",
                            "Name": "Escalation",
                            "SeriesName": "Beta Show",
                            "ParentIndexNumber": 1,
                            "IndexNumber": 2,
                            "Type": "Episode",
                            "RunTimeTicks": 25_000_000_000,
                        },
                        {
                            "Id": "ep_a11",
                            "Name": "Pilot",
                            "SeriesName": "Alpha Tales",
                            "ParentIndexNumber": 1,
                            "IndexNumber": 1,
                            "Type": "Episode",
                            "RunTimeTicks": 26_000_000_000,
                            "ImageTags": {"Primary": "ta11"},
                        },
                        {
                            "Id": "ep_b11",
                            "Name": "Awakening",
                            "SeriesName": "Beta Show",
                            "ParentIndexNumber": 1,
                            "IndexNumber": 1,
                            "Type": "Episode",
                            "RunTimeTicks": 28_000_000_000,
                            "ImageTags": {"Primary": "tb11"},
                        },
                        {
                            "Id": "ep_a12",
                            "Name": "Second",
                            "SeriesName": "Alpha Tales",
                            "ParentIndexNumber": 1,
                            "IndexNumber": 2,
                            "Type": "Episode",
                            "RunTimeTicks": 24_000_000_000,
                        },
                    ],
                    "TotalRecordCount": 6,
                },
            )
        return httpx.Response(200, json={"Items": [], "TotalRecordCount": 0})

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    sources = [
        ServerListSourceConfig(
            id="jf-movies",
            title="Filme",
            kind="jellyfin",
            baseUrl="https://media.public.example",
            apiKey="SUPER_SECRET_V165_KEY",
            itemTypes="Movie",
        ),
        ServerListSourceConfig(
            id="jf-series",
            title="Serien",
            kind="jellyfin",
            baseUrl="https://media.public.example",
            apiKey="SUPER_SECRET_V165_KEY",
            itemTypes="Episode",
        ),
        ServerListSourceConfig(
            id="mixed-manual",
            title="Live & Audio",
            kind="manual",
            entries=[
                ServerListEntrySource(
                    url="https://cdn.example.com/live/channel.m3u8",
                    title="24/7 Chill Live",
                    mediaType="live",
                ),
                ServerListEntrySource(
                    url="https://cdn.example.com/audio/track.mp3",
                    title="Synthwave Mix",
                    mediaType="audio",
                ),
            ],
        ),
    ]
    app = _build_app(tmp_path, sources=sources, http_client=http_client)

    with TestClient(app) as client:
        idx_resp = client.get("/api/v1/server-lists/index.json")
        assert idx_resp.status_code == 200
        assert "SUPER_SECRET_V165_KEY" not in idx_resp.text
        idx = idx_resp.json()
        _validator("server_lists_index").validate(idx)

        assert idx["totalItems"] == 11
        assert len(idx["lists"]) == 3

        # List 0 (Movies): slots 0..2, no series groups
        assert idx["lists"][0]["startSlot"] == 0
        assert idx["lists"][0]["itemCount"] == 3
        assert idx["lists"][0]["groups"] == []

        # List 1 (Serien): aligned to startSlot 8 (slots 3..7 are alignment gap)
        assert idx["lists"][1]["startSlot"] == 8
        assert idx["lists"][1]["itemCount"] == 6
        assert idx["lists"][1]["groups"] == [
            {"name": "Alpha Tales", "startSlot": 8, "itemCount": 3, "seasonCount": 1},
            {"name": "Beta Show", "startSlot": 11, "itemCount": 3, "seasonCount": 2},
        ]

        # List 2 (Live & Audio): aligned to startSlot 16 (slots 14..15 are alignment gap)
        assert idx["lists"][2]["startSlot"] == 16
        assert idx["lists"][2]["itemCount"] == 2
        assert idx["lists"][2]["groups"] == []

        # Page 0 verifies exact contiguous S01E01 -> S01E02 -> S02E01 order and additive metadata
        p0_resp = client.get("/api/v1/server-lists/p/0.json")
        assert p0_resp.status_code == 200
        assert "SUPER_SECRET_V165_KEY" not in p0_resp.text
        p0 = p0_resp.json()
        _validator("server_lists_page").validate(p0)

        by_slot = {it["slot"]: it for it in p0["items"]}
        assert [by_slot[s]["title"] for s in range(8, 14)] == [
            "Alpha Tales S01E01 - Pilot",
            "Alpha Tales S01E02 - Second",
            "Alpha Tales S01E03 - Third",
            "Beta Show S01E01 - Awakening",
            "Beta Show S01E02 - Escalation",
            "Beta Show S02E01 - Return",
        ]
        assert by_slot[8]["seriesName"] == "Alpha Tales"
        assert by_slot[8]["seasonNumber"] == 1
        assert by_slot[8]["episodeNumber"] == 1
        assert by_slot[13]["seriesName"] == "Beta Show"
        assert by_slot[13]["seasonNumber"] == 2
        assert by_slot[13]["episodeNumber"] == 1

        # Global 2,048-slot search-index.json maps 1:1 to global slot including alignment gaps
        si_resp = client.get("/api/v1/server-lists/search-index.json")
        assert si_resp.status_code == 200
        assert "max-age=30" in si_resp.headers.get("cache-control", "")
        assert "SUPER_SECRET_V165_KEY" not in si_resp.text
        si = si_resp.json()
        assert si["protocolVersion"] == 1
        assert si["revision"] == idx["revision"]
        assert si["maxSlots"] == 2048
        assert si["totalItems"] == 11
        assert len(si["titles"]) == 18
        assert len(si["mediaTypes"]) == 18

        # Movies 0..2
        assert si["titles"][0] == "Action Alpha (2021)"
        assert si["mediaTypes"][0:3] == [0, 0, 0]
        # Alignment gap 3..7
        assert si["titles"][3:8] == ["", "", "", "", ""]
        assert si["mediaTypes"][3:8] == [0, 0, 0, 0, 0]
        # Contiguous episodes 8..13
        assert si["titles"][8] == "Alpha Tales S01E01 - Pilot"
        assert si["titles"][13] == "Beta Show S02E01 - Return"
        assert si["mediaTypes"][8:14] == [0, 0, 0, 0, 0, 0]
        # Alignment gap 14..15
        assert si["titles"][14:16] == ["", ""]
        assert si["mediaTypes"][14:16] == [0, 0]
        # Live & Audio 16..17
        assert si["titles"][16] == "24/7 Chill Live"
        assert si["mediaTypes"][16] == 2
        assert si["titles"][17] == "Synthwave Mix"
        assert si["mediaTypes"][17] == 1


def test_series_endpoint_grouping_filtering_security_and_room_enqueue(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "Items": [
                    {
                        "Id": "ep_s2e1",
                        "Name": "New Horizon",
                        "SeriesName": "Galaxy Quest",
                        "ParentIndexNumber": 2,
                        "IndexNumber": 1,
                        "Type": "Episode",
                        "Genres": ["Sci-Fi"],
                        "RunTimeTicks": 27_000_000_000,
                        "ImageTags": {"Primary": "tag_s2e1"},
                    },
                    {
                        "Id": "ep_s1e2",
                        "Name": "Nebula Drift",
                        "SeriesName": "Galaxy Quest",
                        "ParentIndexNumber": 1,
                        "IndexNumber": 2,
                        "Type": "Episode",
                        "RunTimeTicks": 25_000_000_000,
                    },
                    {
                        "Id": "ep_s1e1",
                        "Name": "First Warp",
                        "SeriesName": "Galaxy Quest",
                        "ParentIndexNumber": 1,
                        "IndexNumber": 1,
                        "Type": "Episode",
                        "RunTimeTicks": 26_000_000_000,
                        "ImageTags": {"Primary": "tag_s1e1"},
                    },
                    {
                        "Id": "ep_other1",
                        "Name": "Opening",
                        "SeriesName": "Cyber Noir",
                        "ParentIndexNumber": 1,
                        "IndexNumber": 1,
                        "Type": "Episode",
                        "RunTimeTicks": 30_000_000_000,
                    },
                ],
                "TotalRecordCount": 4,
            },
        )

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    sources = [
        ServerListSourceConfig(
            id="jf-series",
            title="Serien",
            kind="jellyfin",
            baseUrl="https://media.public.example",
            apiKey="TOP_SECRET_SERIES_KEY",
            itemTypes="Episode",
        )
    ]
    app = _build_app(tmp_path, sources=sources, http_client=http_client, search_rate_limit_per_min=5)

    with TestClient(app) as client:
        # 1. Empty query returns all grouped series alphabetically with zero API-key leakage
        r_all = client.get("/api/v1/series")
        assert r_all.status_code == 200
        assert "TOP_SECRET_SERIES_KEY" not in r_all.text
        assert "api_key" not in r_all.text.lower()
        body = r_all.json()
        assert body["protocolVersion"] == 1
        assert body["query"] == ""
        assert body["count"] == 2
        assert body["totalCount"] == 2
        assert body["offset"] == 0
        assert body["hasMore"] is False
        assert [s["name"] for s in body["series"]] == ["Cyber Noir", "Galaxy Quest"]

        gq = body["series"][1]
        assert gq["seasonCount"] == 2
        assert gq["episodeCount"] == 3
        assert gq["hasThumbnail"] is True
        assert gq["thumbnailUrl"].startswith("/api/v1/server-lists/thumb/")
        assert gq["thumbnailUrl"].endswith(".jpg")
        assert [s["seasonNumber"] for s in gq["seasons"]] == [1, 2]
        assert [e["episodeNumber"] for e in gq["seasons"][0]["episodes"]] == [1, 2]
        assert [e["episodeNumber"] for e in gq["seasons"][1]["episodes"]] == [1]

        ep1 = gq["seasons"][0]["episodes"][0]
        ep2 = gq["seasons"][0]["episodes"][1]
        assert ep1["hasThumbnail"] is True
        assert ep1["thumbnailUrl"] == f"/api/v1/server-lists/thumb/{ep1['slot']}.jpg"
        assert ep2["hasThumbnail"] is False
        assert ep2["thumbnailUrl"] == ""
        assert ep1["duration"] == 2600.0

        # 2. Filtered query by series name
        r_q = client.get("/api/v1/series", params={"q": "galaxy"})
        assert r_q.status_code == 200
        assert r_q.json()["count"] == 1
        assert r_q.json()["series"][0]["name"] == "Galaxy Quest"
        assert r_q.json()["series"][0]["episodeCount"] == 3

        # 3. Filtered query matching specific episode title
        r_ep = client.get("/api/v1/series", params={"q": "Nebula"})
        assert r_ep.status_code == 200
        assert r_ep.json()["count"] == 1
        assert r_ep.json()["series"][0]["episodeCount"] == 1
        assert r_ep.json()["series"][0]["seasons"][0]["episodes"][0]["episodeNumber"] == 2

        # 4. E2E enqueue of episode from /api/v1/series -> Play Now works & restores API key internally
        enq = client.post(
            "/api/v1/rooms/0/enqueue",
            json={
                "url": ep1["url"],
                "title": ep1["title"],
                "artist": gq["name"],
                "mediaType": ep1["mediaType"],
                "duration": ep1["duration"],
                "thumbnailUrl": "",
                "sourceId": ep1["sourceId"],
                "jellyfinItemId": ep1["jellyfinItemId"],
                "playNow": True,
            },
        )
        assert enq.status_code == 201
        assert "TOP_SECRET_SERIES_KEY" not in enq.text
        play_resp = client.get("/api/v1/rooms/0/pc/0", follow_redirects=False)
        assert play_resp.status_code == 302
        assert "api_key=TOP_SECRET_SERIES_KEY" in play_resp.headers["location"]

        # 5. Rate limit enforcement (already used 3 of 5)
        assert client.get("/api/v1/series").status_code == 200
        assert client.get("/api/v1/series").status_code == 200
        limited = client.get("/api/v1/series")
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "RATE_LIMITED"

    # 6. Disabled enablePublicSearch -> 403
    app_off = _build_app(
        tmp_path / "off",
        sources=sources,
        settings=ServerSettings(enablePublicSearch=False),
        http_client=http_client,
    )
    with TestClient(app_off) as client:
        assert client.get("/api/v1/series").status_code == 403


def test_search_populates_series_metadata_and_deduplicates_jellyfin_item_id(tmp_path: Path) -> None:
    async def _run() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "Items": [
                        {
                            "Id": "shared_ep_42",
                            "Name": "Convergence",
                            "SeriesName": "Quantum Leap",
                            "ParentIndexNumber": 3,
                            "IndexNumber": 7,
                            "Type": "Episode",
                            "RunTimeTicks": 27_000_000_000,
                        },
                        {
                            "Id": "unique_ep_43",
                            "Name": "Departure",
                            "SeriesName": "Quantum Leap",
                            "ParentIndexNumber": 3,
                            "IndexNumber": 8,
                            "Type": "Episode",
                            "RunTimeTicks": 27_000_000_000,
                        },
                    ]
                },
            )

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        updater = YtdlpUpdater(tmp_path / "ytdlp")
        svc = LiveSearchService(updater, http_client=client, dns_resolver=lambda _: ["93.184.216.34"])

        # Two Jellyfin sources with different parentIds & different host aliases returning the same item IDs
        sources = [
            ServerListSourceConfig(
                id="jf-lib-a",
                title="All Media",
                kind="jellyfin",
                baseUrl="https://media-a.public.example",
                apiKey="KEY_A",
                parentId="parent_a",
            ),
            ServerListSourceConfig(
                id="jf-lib-b",
                title="TV Shows",
                kind="jellyfin",
                baseUrl="https://media-b.public.example",
                apiKey="KEY_B",
                parentId="parent_b",
            ),
            ServerListSourceConfig(
                id="json-archive",
                title="Archive",
                kind="json_catalog",
                sourceUrl="https://cdn.example.com/archive.json",
            ),
        ]
        cached_entries = [
            ResolvedServerListTarget(
                slot=10,
                listId="json-archive",
                sourceUrl="https://cdn.example.com/quantum_s1e2.mp4",
                publicSourceUrl="https://cdn.example.com/quantum_s1e2.mp4",
                title="Quantum Archive S01E02 - Genesis",
                subtitle="Sci-Fi · 45m",
                duration=2700,
                mediaType="video",
            ),
            # Duplicate jellyfinItemId in cached catalog must also be deduplicated!
            ResolvedServerListTarget(
                slot=11,
                listId="json-archive",
                sourceUrl="https://cdn.example.com/mirror_ep42.mp4",
                publicSourceUrl="https://cdn.example.com/mirror_ep42.mp4",
                title="Quantum Leap S03E07 - Convergence",
                duration=2700,
                mediaType="video",
                jellyfinItemId="shared_ep_42",
                seriesName="Quantum Leap",
                seasonNumber=3,
                episodeNumber=7,
            ),
        ]

        try:
            resp = await svc.search(
                "Quantum",
                source="all",
                media_type="episode",
                server_list_sources=sources,
                cached_entries=cached_entries,
                settings=ServerSettings(blockedDomains=["youtube.com", "youtu.be"]),
            )
            # Only 3 unique items: cached Quantum Archive S01E02 + shared_ep_42 (once!) + unique_ep_43
            jf_ids = [r.jellyfinItemId for r in resp.results if r.jellyfinItemId]
            assert jf_ids.count("shared_ep_42") == 1
            assert jf_ids.count("unique_ep_43") == 1
            assert resp.count == 3

            cat_ep = next(r for r in resp.results if r.source == "catalog" and r.slot == 10)
            assert cat_ep.seriesName == "Quantum Archive"
            assert cat_ep.seasonNumber == 1
            assert cat_ep.episodeNumber == 2

            jf_ep = next(r for r in resp.results if r.jellyfinItemId == "unique_ep_43")
            assert jf_ep.seriesName == "Quantum Leap"
            assert jf_ep.seasonNumber == 3
            assert jf_ep.episodeNumber == 8
        finally:
            await client.aclose()

    asyncio.run(_run())


def test_portal_html_v165_grouped_series_ui_xss_safe_and_node_runtime(tmp_path: Path) -> None:
    for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert forbidden not in PORTAL_HTML

    assert "/api/v1/series" in PORTAL_HTML
    assert "Serien" in PORTAL_HTML
    assert "Staffeln" in PORTAL_HTML
    assert "Staffel " in PORTAL_HTML
    assert "buildSeriesCardElement" in PORTAL_HTML
    assert "executeSeriesBrowse" in PORTAL_HTML

    m = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert m is not None
    script_src = m.group(1)

    node_bin = shutil.which("node")
    if not node_bin:
        return

    # 1. Syntax check via node --check
    js_file = tmp_path / "portal_v165_check.js"
    js_file.write_text(script_src, encoding="utf-8")
    proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert proc.returncode == 0, f"node --check failed: {proc.stderr}"

    # 2. Functional DOM harness:
    #    - Clicking "Serien" chip with empty query fetches /api/v1/series & renders collapsible Series Cards
    #    - Expanding shows Season filter pills ("Staffel 1", "Staffel 2") & episodes in exact S01E01.. order
    #    - Clicking "Sofort abspielen" sends playNow:true without relative thumbnailUrl
    #    - Searching under "Alle" groups episodes sharing seriesName into collapsible Series Cards alongside movies
    harness = r"""
const fs = require("fs");
const vm = require("vm");
const scriptSrc = fs.readFileSync(process.argv[2], "utf8");

function makeClassList(initial) {
  const set = new Set(initial || []);
  return {
    add: (c) => set.add(c),
    remove: (c) => set.delete(c),
    toggle: (c, force) => {
      if (force === undefined) {
        if (set.has(c)) set.delete(c); else set.add(c);
      } else if (force) {
        set.add(c);
      } else {
        set.delete(c);
      }
    },
    contains: (c) => set.has(c),
  };
}

function makeEl(id, tag, hidden) {
  const listeners = {};
  const el = {
    id,
    tagName: (tag || "div").toUpperCase(),
    value: "",
    textContent: "",
    title: "",
    src: "",
    disabled: false,
    required: false,
    className: "",
    classList: makeClassList(hidden ? ["hidden"] : []),
    children: [],
    attrs: {},
    firstChild: null,
    appendChild(child) {
      this.children.push(child);
      this.firstChild = this.children[0] || null;
      if (this.id === "roomSelect" && this.value === "" && child && child.value !== undefined) {
        this.value = String(child.value);
      }
      return child;
    },
    removeChild(child) {
      const idx = this.children.indexOf(child);
      if (idx >= 0) this.children.splice(idx, 1);
      this.firstChild = this.children[0] || null;
      return child;
    },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return this.attrs[k] !== undefined ? this.attrs[k] : null; },
    addEventListener(evt, fn) {
      if (!listeners[evt]) listeners[evt] = [];
      listeners[evt].push(fn);
    },
    dispatch(evt, evObj) {
      const fns = listeners[evt] || [];
      for (const fn of fns) fn(evObj || { target: el, preventDefault() {} });
    },
    querySelectorAll(sel) {
      const out = [];
      function walk(node) {
        for (const c of (node.children || [])) {
          if (sel === "button[data-filter]" && c.attrs && c.attrs["data-filter"]) out.push(c);
          else if (sel === "button[data-role='play-now-room']" && c.attrs && c.attrs["data-role"] === "play-now-room") out.push(c);
          else if (sel === "button[data-role='send-room']" && c.attrs && c.attrs["data-role"] === "send-room") out.push(c);
          walk(c);
        }
      }
      walk(el);
      return out;
    },
  };
  return el;
}

function collectText(node) {
  if (!node) return "";
  let s = node.textContent || "";
  for (const c of (node.children || [])) s += " " + collectText(c);
  return s.trim();
}

function findByClass(root, cls) {
  const out = [];
  function walk(node) {
    if (!node) return;
    const parts = String(node.className || "").split(/\s+/);
    if (parts.includes(cls) || (node.classList && node.classList.contains(cls))) out.push(node);
    for (const c of (node.children || [])) walk(c);
  }
  walk(root);
  return out;
}

const hiddenIds = new Set([
  "roomBadge", "roomBoundBanner", "roomsDisabledNotice", "pinRequiredNote",
  "searchDisabledNotice", "directUrlBar", "directTwitchBadge", "tabCatalog",
  "tabRelay", "disabledNotice", "passcodeWrap"
]);
const elements = new Map();
function getEl(id) {
  if (!elements.has(id)) elements.set(id, makeEl(id, "div", hiddenIds.has(id)));
  return elements.get(id);
}

// Populate filter chips so filterChips.querySelectorAll works
const filterChipsEl = getEl("filterChips");
const chipAll = makeEl("", "button", false);
chipAll.setAttribute("data-filter", "all");
chipAll.classList.add("active");
const chipSeries = makeEl("", "button", false);
chipSeries.setAttribute("data-filter", "series");
filterChipsEl.appendChild(chipAll);
filterChipsEl.appendChild(chipSeries);

const fetchLog = [];
const enqueuePayloads = [];

function fakeFetch(url, opts) {
  fetchLog.push({ url, method: (opts && opts.method) || "GET" });
  if (url === "/api/v1/series?limit=500") {
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({
        protocolVersion: 1,
        query: "",
        count: 1,
        totalCount: 2,
        offset: 0,
        hasMore: true,
        series: [
          {
            name: "Alpha Tales",
            seasonCount: 1,
            episodeCount: 1,
            hasThumbnail: false,
            thumbnailUrl: "",
            seasons: [{
              seasonNumber: 1,
              episodeCount: 1,
              episodes: [{
                slot: 8, title: "Alpha Tales S01E01 - Pilot", subtitle: "42m",
                duration: 2520, mediaType: "video", seasonNumber: 1, episodeNumber: 1,
                url: "https://media.public.example/Videos/a1/stream.mp4?Static=true",
                hasThumbnail: false, thumbnailUrl: "", sourceId: "jf-series", jellyfinItemId: "a1"
              }]
            }]
          }
        ]
      }))
    });
  }
  if (url === "/api/v1/series?limit=500&offset=1") {
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({
        protocolVersion: 1,
        query: "",
        count: 1,
        totalCount: 2,
        offset: 1,
        hasMore: false,
        series: [
          {
            name: "Beta Show",
            seasonCount: 2,
            episodeCount: 3,
            hasThumbnail: true,
            thumbnailUrl: "/api/v1/server-lists/thumb/11.jpg",
            seasons: [
              {
                seasonNumber: 2,
                episodeCount: 1,
                episodes: [{
                  slot: 13, title: "Beta Show S02E01 - Return", subtitle: "45m",
                  duration: 2700, mediaType: "video", seasonNumber: 2, episodeNumber: 1,
                  url: "https://media.public.example/Videos/b21/stream.mp4?Static=true",
                  hasThumbnail: true, thumbnailUrl: "/api/v1/server-lists/thumb/13.jpg",
                  sourceId: "jf-series", jellyfinItemId: "b21"
                }]
              },
              {
                seasonNumber: 1,
                episodeCount: 2,
                episodes: [
                  {
                    slot: 12, title: "Beta Show S01E02 - Second", subtitle: "44m",
                    duration: 2640, mediaType: "video", seasonNumber: 1, episodeNumber: 2,
                    url: "https://media.public.example/Videos/b12/stream.mp4?Static=true",
                    hasThumbnail: false, thumbnailUrl: "", sourceId: "jf-series", jellyfinItemId: "b12"
                  },
                  {
                    slot: 11, title: "Beta Show S01E01 - First", subtitle: "46m",
                    duration: 2760, mediaType: "video", seasonNumber: 1, episodeNumber: 1,
                    url: "https://media.public.example/Videos/b11/stream.mp4?Static=true",
                    hasThumbnail: true, thumbnailUrl: "/api/v1/server-lists/thumb/11.jpg",
                    sourceId: "jf-series", jellyfinItemId: "b11"
                  }
                ]
              }
            ]
          }
        ]
      }))
    });
  }
  if (url.startsWith("/api/v1/search?")) {
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({
        query: "star",
        count: 4,
        warnings: [],
        results: [
          {
            id: "mov1", source: "jellyfin", sourceId: "jf-movies", sourceName: "Movies",
            title: "Star Movie (2024)", subtitle: "Sci-Fi", duration: 5400,
            mediaType: "video", itemType: "movie",
            url: "https://media.public.example/Videos/m1/stream.mp4?Static=true"
          },
          {
            id: "ep2", source: "jellyfin", sourceId: "jf-series", sourceName: "Series",
            title: "Star Show S02E01 - Orbit", subtitle: "45m", duration: 2700,
            mediaType: "video", itemType: "episode",
            seriesName: "Star Show", seasonNumber: 2, episodeNumber: 1,
            url: "https://media.public.example/Videos/e2/stream.mp4?Static=true",
            jellyfinItemId: "e2"
          },
          {
            id: "ep1", source: "jellyfin", sourceId: "jf-series", sourceName: "Series",
            title: "Star Show S01E01 - Launch", subtitle: "44m", duration: 2640,
            mediaType: "video", itemType: "episode",
            seriesName: "Star Show", seasonNumber: 1, episodeNumber: 1,
            url: "https://media.public.example/Videos/e1/stream.mp4?Static=true",
            jellyfinItemId: "e1"
          },
          {
            id: "ep1b", source: "catalog", sourceId: "json-cat", sourceName: "Archive",
            title: "Star Show S01E02 - Drift", subtitle: "43m", duration: 2580,
            mediaType: "video", itemType: "episode",
            url: "https://cdn.example.com/e1b.mp4"
          }
        ]
      }))
    });
  }
  if (url.includes("/enqueue")) {
    enqueuePayloads.push(JSON.parse(opts.body));
    return Promise.resolve({
      status: 201,
      text: () => Promise.resolve(JSON.stringify({ ok: true, slot: 0 }))
    });
  }
  if (url.includes("/health")) {
    return Promise.resolve({
      status: 200,
      json: () => Promise.resolve({ serverVersion: "1.6.5", enablePublicSearch: true, enableWebRemoteRooms: true })
    });
  }
  if (url.includes("/community")) {
    return Promise.resolve({
      status: 200,
      json: () => Promise.resolve({ enabled: true, items: [], count: 0, maxEntries: 100 })
    });
  }
  return Promise.resolve({
    status: 200,
    text: () => Promise.resolve(JSON.stringify({ items: [], revision: 0 }))
  });
}

const sandbox = {
  URL,
  URLSearchParams,
  console,
  setTimeout: () => 0,
  clearTimeout: () => {},
  navigator: {},
  fetch: fakeFetch,
  window: { location: { pathname: "/", search: "", origin: "https://relay.example.com" } },
  document: {
    getElementById: getEl,
    createElement: (tag) => makeEl("", tag, false),
    createTextNode: (txt) => ({ textContent: String(txt), children: [] }),
  },
};

vm.runInNewContext(scriptSrc, sandbox);

(async () => {
  const flush = () => new Promise((r) => setTimeout(r, 20));
  await flush();

  // Test 1: Click "Serien" chip with EMPTY search box -> calls /api/v1/series?limit=500 & paginates hasMore
  getEl("liveQuery").value = "";
  filterChipsEl.dispatch("click", { target: chipSeries });
  await flush();

  if (!fetchLog.some((f) => f.url === "/api/v1/series?limit=500") || !fetchLog.some((f) => f.url === "/api/v1/series?limit=500&offset=1")) {
    console.error("FAIL: clicking Serien chip did not fetch paginated /api/v1/series?limit=500", fetchLog);
    process.exit(1);
  }
  const resultsEl = getEl("searchResults");
  const seriesCards = findByClass(resultsEl, "series-card");
  if (seriesCards.length !== 2) {
    console.error("FAIL: expected 2 series cards, got", seriesCards.length);
    process.exit(2);
  }
  const betaCard = seriesCards[1];
  const betaHead = findByClass(betaCard, "series-head")[0];
  const betaBody = findByClass(betaCard, "series-body")[0];
  const betaSummary = collectText(betaHead);
  if (!betaSummary.includes("Beta Show") || !betaSummary.includes("2 Seasons") || !betaSummary.includes("3 Episodes")) {
    console.error("FAIL: unexpected Beta Show header summary:", betaSummary);
    process.exit(3);
  }
  if (!betaBody.classList.contains("hidden")) {
    console.error("FAIL: expected multi-series cards to start collapsed");
    process.exit(4);
  }

  // Expand Beta Show card -> check Season pills and sorted episode order S01E01, S01E02, S02E01
  betaHead.dispatch("click");
  if (betaBody.classList.contains("hidden") || betaHead.getAttribute("aria-expanded") !== "true") {
    console.error("FAIL: Beta Show card did not expand");
    process.exit(5);
  }
  const seasonPills = findByClass(betaBody, "season-pill");
  const pillTexts = seasonPills.map((p) => p.textContent);
  if (JSON.stringify(pillTexts) !== JSON.stringify(["All", "Season 1", "Season 2"])) {
    console.error("FAIL: unexpected season pills:", pillTexts);
    process.exit(6);
  }
  let epRows = findByClass(betaBody, "episode-row");
  let epTexts = epRows.map((r) => collectText(r));
  if (epRows.length !== 3 || !epTexts[0].includes("S01E01") || !epTexts[1].includes("S01E02") || !epTexts[2].includes("S02E01")) {
    console.error("FAIL: episodes not in S01E01..S02E01 order:", epTexts);
    process.exit(7);
  }

  // Filter to Staffel 2
  seasonPills[2].dispatch("click");
  epRows = findByClass(betaBody, "episode-row");
  if (epRows.length !== 1 || !collectText(epRows[0]).includes("S02E01")) {
    console.error("FAIL: Staffel 2 filter did not isolate S02E01:", epRows.map(collectText));
    process.exit(8);
  }

  // Click Sofort abspielen & + Warteschlange on S02E01
  const playBtn = epRows[0].querySelectorAll("button[data-role='play-now-room']")[0];
  const queueBtn = epRows[0].querySelectorAll("button[data-role='send-room']")[0];
  playBtn.dispatch("click");
  queueBtn.dispatch("click");
  await flush();
  if (enqueuePayloads.length !== 2 || enqueuePayloads[0].playNow !== true || enqueuePayloads[1].playNow !== false) {
    console.error("FAIL: unexpected enqueue payloads:", enqueuePayloads);
    process.exit(9);
  }
  if (enqueuePayloads[0].thumbnailUrl !== "") {
    console.error("FAIL: relative proxy thumbnailUrl must not be sent to enqueue:", enqueuePayloads[0].thumbnailUrl);
    process.exit(10);
  }

  // Test 2: Switch back to "Alle" and search "star" -> groups episodes into 1 Series Card + 1 Movie card
  filterChipsEl.dispatch("click", { target: chipAll });
  getEl("liveQuery").value = "star";
  getEl("liveSearchForm").dispatch("submit", { preventDefault() {} });
  await flush();

  const flatCards = findByClass(resultsEl, "result-card");
  const groupedCards = findByClass(resultsEl, "series-card");
  if (flatCards.length !== 1 || groupedCards.length !== 1) {
    console.error("FAIL: expected 1 movie card and 1 grouped series card, got", flatCards.length, groupedCards.length);
    process.exit(11);
  }
  const starRows = findByClass(groupedCards[0], "episode-row").map((r) => collectText(r));
  if (starRows.length !== 3 || !starRows[0].includes("S01E01") || !starRows[1].includes("S01E02") || !starRows[2].includes("S02E01")) {
    console.error("FAIL: Alle search grouped episodes out of order:", starRows);
    process.exit(12);
  }

  console.log("OK");
})().catch((err) => {
  console.error(err);
  process.exit(99);
});
"""
    harness_file = tmp_path / "portal_v165_harness.js"
    harness_file.write_text(harness, encoding="utf-8")
    run_proc = subprocess.run(
        [node_bin, str(harness_file), str(js_file)],
        capture_output=True,
        text=True,
    )
    assert run_proc.returncode == 0, (
        f"Portal v1.6.5 JS runtime harness failed (rc={run_proc.returncode}): "
        f"{run_proc.stdout}\n{run_proc.stderr}"
    )


def test_server_list_source_max_items_bounds_and_water_filling_helper() -> None:
    import pytest
    from app.server_lists import ServerListManager

    cfg = ServerListSourceConfig(id="large-jf", title="Large Library", maxItems=50000)
    assert cfg.maxItems == 50000

    with pytest.raises(ValidationError):
        ServerListSourceConfig(id="too-large", title="Too Large", maxItems=50001)

    # Exact fit including 8-alignment stays unchanged
    assert ServerListManager._allocate_in_world_list_budgets([10, 6, 2]) == [10, 6, 2]

    # 2-list overflow: 1800 movies + 1000 episodes -> 1048 + 1000 (both 8-aligned, 2048 total)
    assert ServerListManager._allocate_in_world_list_budgets([1800, 1000]) == [1048, 1000]

    # 3-list overflow: 1500 + 1500 + 1500 -> 688 + 680 + 680 (all 8-aligned, 2048 total, zero starvation)
    assert ServerListManager._allocate_in_world_list_budgets([1500, 1500, 1500]) == [688, 680, 680]


def test_fair_water_filling_2048_slot_allocation_and_valid_groups(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        item_types = request.url.params.get("includeItemTypes", "")
        start_idx = int(request.url.params.get("startIndex", "0"))
        limit = int(request.url.params.get("limit", "200"))
        if item_types == "Movie":
            total = 1800
            end = min(total, start_idx + limit)
            items = [
                {
                    "Id": f"mov_{i:04d}",
                    "Name": f"Movie {i:04d}",
                    "Type": "Movie",
                    "ProductionYear": 2024,
                    "RunTimeTicks": 54_000_000_000,
                }
                for i in range(start_idx, end)
            ]
            return httpx.Response(200, json={"Items": items, "TotalRecordCount": total})
        if item_types == "Episode":
            total = 1000
            end = min(total, start_idx + limit)
            items = []
            for i in range(start_idx, end):
                s_idx = i // 50
                ep_num = (i % 50) + 1
                items.append(
                    {
                        "Id": f"ep_{i:04d}",
                        "Name": f"Episode {ep_num}",
                        "SeriesName": f"Show {s_idx:02d}",
                        "ParentIndexNumber": 1,
                        "IndexNumber": ep_num,
                        "Type": "Episode",
                        "RunTimeTicks": 24_000_000_000,
                    }
                )
            return httpx.Response(200, json={"Items": items, "TotalRecordCount": total})
        return httpx.Response(200, json={"Items": [], "TotalRecordCount": 0})

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    sources = [
        ServerListSourceConfig(
            id="jf-movies",
            title="Movies",
            kind="jellyfin",
            baseUrl="https://media.public.example",
            apiKey="SECRET_FAIR_KEY",
            itemTypes="Movie",
            maxItems=5000,
        ),
        ServerListSourceConfig(
            id="jf-series",
            title="Series",
            kind="jellyfin",
            baseUrl="https://media.public.example",
            apiKey="SECRET_FAIR_KEY",
            itemTypes="Episode",
            maxItems=5000,
        ),
    ]
    app = _build_app(tmp_path, sources=sources, http_client=http_client)

    with TestClient(app) as client:
        idx_resp = client.get("/api/v1/server-lists/index.json")
        assert idx_resp.status_code == 200
        assert "SECRET_FAIR_KEY" not in idx_resp.text
        idx = idx_resp.json()
        _validator("server_lists_index").validate(idx)

        assert idx["totalItems"] == 2048
        assert idx["totalPages"] == 32
        assert len(idx["lists"]) == 2

        mov_sum = idx["lists"][0]
        ser_sum = idx["lists"][1]
        assert mov_sum["startSlot"] == 0
        assert mov_sum["itemCount"] == 1048
        assert mov_sum["totalAvailableItems"] == 1800
        assert mov_sum["truncated"] is True
        assert mov_sum["groups"] == []

        assert ser_sum["startSlot"] == 1048
        assert ser_sum["startSlot"] % 8 == 0
        assert ser_sum["itemCount"] == 1000
        assert ser_sum["totalAvailableItems"] == 1000
        assert ser_sum["truncated"] is False
        assert len(ser_sum["groups"]) == 20
        for g in ser_sum["groups"]:
            assert 1048 <= g["startSlot"] < 2048
            assert g["itemCount"] == 50
            assert g["startSlot"] + g["itemCount"] <= 2048

        # Last page (page 31 -> slots 1984..2047) validates cleanly
        p31_resp = client.get("/api/v1/server-lists/p/31.json")
        assert p31_resp.status_code == 200
        p31 = p31_resp.json()
        _validator("server_lists_page").validate(p31)
        assert len(p31["items"]) == 64


def test_series_endpoint_returns_all_series_beyond_2048_slots_and_100_series(tmp_path: Path) -> None:
    total_episodes = 2500  # 125 series * 20 episodes > 2048 slots AND > 100 series

    def handler(request: httpx.Request) -> httpx.Response:
        start_idx = int(request.url.params.get("startIndex", "0"))
        limit = int(request.url.params.get("limit", "200"))
        end = min(total_episodes, start_idx + limit)
        items = []
        for i in range(start_idx, end):
            s_idx = i // 20
            ep_num = (i % 20) + 1
            items.append(
                {
                    "Id": f"ep_{i:04d}",
                    "Name": f"Chapter {ep_num}",
                    "SeriesName": f"Series {s_idx:03d}",
                    "ParentIndexNumber": 1,
                    "IndexNumber": ep_num,
                    "Type": "Episode",
                    "RunTimeTicks": 24_000_000_000,
                    "ImageTags": {"Primary": f"img_{i:04d}"},
                }
            )
        return httpx.Response(200, json={"Items": items, "TotalRecordCount": total_episodes})

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    sources = [
        ServerListSourceConfig(
            id="jf-big-series",
            title="All Series",
            kind="jellyfin",
            baseUrl="https://media.public.example",
            apiKey="SECRET_OVER_2048",
            itemTypes="Episode",
            maxItems=5000,
        )
    ]
    app = _build_app(tmp_path, sources=sources, http_client=http_client, search_rate_limit_per_min=30)

    with TestClient(app) as client:
        idx = client.get("/api/v1/server-lists/index.json").json()
        _validator("server_lists_index").validate(idx)
        assert idx["totalItems"] == 2048
        assert idx["lists"][0]["itemCount"] == 2048
        assert idx["lists"][0]["totalAvailableItems"] == 2500
        assert idx["lists"][0]["truncated"] is True

        # Default /api/v1/series (limit=500) returns ALL 125 series and ALL 2500 episodes!
        resp_all = client.get("/api/v1/series")
        assert resp_all.status_code == 200
        assert "SECRET_OVER_2048" not in resp_all.text
        data_all = resp_all.json()
        assert data_all["count"] == 125
        assert data_all["totalCount"] == 125
        assert data_all["offset"] == 0
        assert data_all["hasMore"] is False
        assert sum(s["episodeCount"] for s in data_all["series"]) == 2500

        # Series 000 episodes are baked in 0..19 -> slot >= 0 with proxy thumbnail
        first_ep = data_all["series"][0]["seasons"][0]["episodes"][0]
        assert first_ep["slot"] == 0
        assert first_ep["hasThumbnail"] is True
        assert first_ep["thumbnailUrl"] == "/api/v1/server-lists/thumb/0.jpg"

        # Series 124 (beyond 2048 baked slots) has slot == -1, no broken /thumb/-1.jpg, and valid enqueue!
        last_series = data_all["series"][-1]
        assert last_series["name"] == "Series 124"
        assert last_series["startSlot"] == -1
        assert last_series["episodeCount"] == 20
        last_ep = last_series["seasons"][0]["episodes"][0]
        assert last_ep["slot"] == -1
        assert last_ep["hasThumbnail"] is False
        assert last_ep["thumbnailUrl"] == ""
        assert "SECRET_OVER_2048" not in last_ep["url"]

        enq = client.post(
            "/api/v1/rooms/0/enqueue",
            json={
                "url": last_ep["url"],
                "title": last_ep["title"],
                "artist": last_series["name"],
                "mediaType": last_ep["mediaType"],
                "duration": last_ep["duration"],
                "thumbnailUrl": "",
                "sourceId": last_ep["sourceId"],
                "jellyfinItemId": last_ep["jellyfinItemId"],
                "playNow": True,
            },
        )
        assert enq.status_code == 201
        play_resp = client.get("/api/v1/rooms/0/pc/0", follow_redirects=False)
        assert play_resp.status_code == 302
        assert "api_key=SECRET_OVER_2048" in play_resp.headers["location"]

        # Offset pagination over /api/v1/series
        p1 = client.get("/api/v1/series", params={"limit": 50, "offset": 0}).json()
        p2 = client.get("/api/v1/series", params={"limit": 50, "offset": 50}).json()
        p3 = client.get("/api/v1/series", params={"limit": 50, "offset": 100}).json()
        assert (p1["count"], p1["totalCount"], p1["offset"], p1["hasMore"]) == (50, 125, 0, True)
        assert (p2["count"], p2["totalCount"], p2["offset"], p2["hasMore"]) == (50, 125, 50, True)
        assert (p3["count"], p3["totalCount"], p3["offset"], p3["hasMore"]) == (25, 125, 100, False)
        seen_names = [s["name"] for p in (p1, p2, p3) for s in p["series"]]
        assert len(seen_names) == 125
        assert len(set(seen_names)) == 125


def test_unicode_series_titles_sort_before_ungrouped_movies(tmp_path: Path) -> None:
    sources = [
        ServerListSourceConfig(
            id="mixed-unicode",
            title="Mixed Library",
            kind="manual",
            entries=[
                ServerListEntrySource(url="https://cdn.example.com/mov.mp4", title="Action Film"),
                ServerListEntrySource(
                    url="https://cdn.example.com/ueber1.mp4",
                    title="Übermensch S01E01 - Pilot",
                    seriesName="Übermensch",
                    seasonNumber=1,
                    episodeNumber=1,
                ),
                ServerListEntrySource(
                    url="https://cdn.example.com/aether1.mp4",
                    title="Äther S01E01 - Start",
                    seriesName="Äther",
                    seasonNumber=1,
                    episodeNumber=1,
                ),
                ServerListEntrySource(
                    url="https://cdn.example.com/jp1.mp4",
                    title="日本語アニメ S01E01 - Erste",
                    seriesName="日本語アニメ",
                    seasonNumber=1,
                    episodeNumber=1,
                ),
            ],
        )
    ]
    app = _build_app(tmp_path, sources=sources)
    with TestClient(app) as client:
        idx = client.get("/api/v1/server-lists/index.json").json()
        _validator("server_lists_index").validate(idx)
        p0 = client.get("/api/v1/server-lists/p/0.json").json()
        _validator("server_lists_page").validate(p0)

        titles = [it["title"] for it in p0["items"]]
        assert titles[-1] == "Action Film"
        assert len(idx["lists"][0]["groups"]) == 3
        assert [g["name"] for g in idx["lists"][0]["groups"]] == ["Äther", "Übermensch", "日本語アニメ"]
