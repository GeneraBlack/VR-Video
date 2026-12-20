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

    karamoe_rows = [
        {
            "kid": "d0cbf006-717e-41c1-9343-54b060854350",
            "songname": "JPN - [Oshi no Ko] - OP - Idol",
            "hardsubbed_mediafile": "d0cbf006-717e-41c1-9343-54b060854350.24947616.be564095412942124246320bf213a510.mp4",
            "mediafile": "d0cbf006-717e-41c1-9343-54b060854350.mp4",
            "duration": 213,
            "year": 2023,
        },
        {
            "kid": "audio-only-1",
            "titles": {"eng": "Instrumental Ballad"},
            "titles_default_language": "eng",
            "mediafile": "audio-only-1.mp3",
            "duration": 180,
        },
    ]
    km_entries = parse_cdnbean_or_generic_items(
        karamoe_rows,
        source_url="https://kara.moe/api/karas/search?size=200&order=played",
    )
    assert len(km_entries) == 2
    assert km_entries[0].url == "https://kara.moe/hardsubs/d0cbf006-717e-41c1-9343-54b060854350.24947616.be564095412942124246320bf213a510.mp4"
    assert km_entries[0].title == "JPN - [Oshi no Ko] - OP - Idol"
    assert km_entries[0].mediaType == "video"
    assert "Karaoke Mugen" in km_entries[0].subtitle
    assert km_entries[1].url == "https://kara.moe/downloads/medias/audio-only-1.mp3"
    assert km_entries[1].title == "Instrumental Ballad"
    assert km_entries[1].mediaType == "audio"


def test_karamoe_live_search_and_portal_filter(tmp_path: Path) -> None:
    km_payload = json.dumps(
        {
            "infos": {"count": 1},
            "content": [
                {
                    "kid": "bohemian-1",
                    "songname": "ENG - Queen - MV - Bohemian Rhapsody",
                    "hardsubbed_mediafile": "bohemian-1.123.abc.mp4",
                    "duration": 355,
                    "year": 1975,
                }
            ],
        }
    )

    def _handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "kara.moe"
        assert request.url.path == "/api/karas/search"
        assert request.url.params.get("filter") == "bohemian"
        return httpx.Response(200, text=km_payload, headers={"Content-Type": "application/json"})

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(enablePublicSearch=True, enableWebRemoteRooms=True))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(_handler)),
    )
    with TestClient(app) as client:
        res = client.get("/api/v1/search", params={"q": "bohemian", "source": "karamoe"})
        assert res.status_code == 200
        body = res.json()
        assert body["source"] == "karamoe"
        assert len(body["results"]) == 1
        assert body["results"][0]["isKaraoke"] is True
        assert body["results"][0]["sourceName"] == "Karaoke Mugen"
        assert body["results"][0]["url"] == "https://kara.moe/hardsubs/bohemian-1.123.abc.mp4"

    from app.portal_html import PORTAL_HTML

    assert 'data-filter="karamoe"' in PORTAL_HTML
    assert "filterKaramoe:" in PORTAL_HTML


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
        assert request.headers.get("user-agent") == "VR-Video/2.11.4"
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
    assert re.search(r"https://kara\.moe/api/karas/search\?size=1000&order=played", vue_src)
    assert validate_schema["properties"]["serverLists"]["items"]["properties"]["maxItems"]["maximum"] == 50000


def test_portal_html_server_lists_tab_vm_and_i18n(tmp_path) -> None:
    import html as html_mod
    import json
    import shutil
    import subprocess
    from app.portal_html import PORTAL_HTML

    for required_id in (
        'id="tabBtnLists"',
        'id="tabLists"',
        'id="listsCountBadge"',
        'id="listsTargetRoomBadge"',
        'id="listsSearchForm"',
        'id="listsSearchInput"',
        'id="listsSearchBtn"',
        'id="listsRefreshBtn"',
        'id="listsSourceChips"',
        'id="listsMsg"',
        'id="listsResults"',
        'id="listsPager"',
        'id="listsPrevBtn"',
        'id="listsPageInfo"',
        'id="listsNextBtn"',
    ):
        assert required_id in PORTAL_HTML, f"Missing {required_id} in PORTAL_HTML"

    expected_keys = (
        "tabLists",
        "listsTabHeading",
        "listsTabDesc",
        "listsCountBadge",
        "listsSearchPlaceholder",
        "listsSearchBtn",
        "listsRefreshBtn",
        "listsSourceChipsAria",
        "listsAllChip",
        "listsLoading",
        "listsEmptyNoCatalogs",
        "listsEmptyFilter",
        "listsSummaryPage",
        "listsSummarySearch",
        "listsPrevPage",
        "listsNextPage",
        "listsPageOf",
        "errListsLoadFallback",
        "errListsNetwork",
    )
    for lang in ("en", "de", "ja", "fr", "es"):
        lang_match = re.search(rf"(?ms)\b{lang}:\s*\{{(.*?)\n\s*\}},", PORTAL_HTML)
        assert lang_match, f"Missing language block {lang} in PORTAL_HTML"
        block = lang_match.group(1)
        for key in expected_keys:
            assert f"{key}:" in block, f"Missing i18n key {key} in language {lang}"

    script_match = re.search(r"<script>\s*([\s\S]*?)\s*</script>", PORTAL_HTML)
    assert script_match is not None, "Could not locate <script> in PORTAL_HTML"
    js_src = html_mod.unescape(script_match.group(1))
    js_file = tmp_path / "portal_lists.js"
    js_file.write_text(js_src, encoding="utf-8")

    node_bin = shutil.which("node")
    if not node_bin:
        return

    check = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert check.returncode == 0, f"node --check failed:\n{check.stderr}"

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
      } else if (force) set.add(c);
      else set.delete(c);
    },
    contains: (c) => set.has(c),
  };
}

function makeEl(id, tag, hidden) {
  const listeners = {};
  return {
    id: id || "",
    tagName: (tag || "div").toUpperCase(),
    value: "",
    textContent: "",
    placeholder: "",
    title: "",
    src: "",
    alt: "",
    loading: "",
    disabled: false,
    checked: false,
    dataset: {},
    style: {},
    className: "",
    classList: makeClassList(hidden ? ["hidden"] : []),
    children: [],
    parentNode: null,
    attrs: {},
    firstChild: null,
    appendChild(child) {
      child.parentNode = this;
      this.children.push(child);
      this.firstChild = this.children[0] || null;
      return child;
    },
    insertBefore(child, ref) {
      child.parentNode = this;
      const idx = this.children.indexOf(ref);
      if (idx >= 0) this.children.splice(idx, 0, child);
      else this.children.push(child);
      this.firstChild = this.children[0] || null;
      return child;
    },
    removeChild(child) {
      const idx = this.children.indexOf(child);
      if (idx >= 0) this.children.splice(idx, 1);
      child.parentNode = null;
      this.firstChild = this.children[0] || null;
      return child;
    },
    setAttribute(k, v) {
      this.attrs[k] = String(v);
      if (k.startsWith("data-")) {
        const camel = k.slice(5).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
        this.dataset[camel] = String(v);
      }
    },
    getAttribute(k) { return this.attrs[k] !== undefined ? this.attrs[k] : null; },
    addEventListener(evt, fn) {
      if (!listeners[evt]) listeners[evt] = [];
      listeners[evt].push(fn);
    },
    async trigger(evt, payload) {
      for (const fn of (listeners[evt] || [])) {
        await fn(payload || { preventDefault() {} });
      }
    },
    querySelectorAll() { return []; },
  };
}

const elements = new Map();
const hiddenDefaults = new Set(["tabLists", "tabRadio", "tabCatalog", "tabRelay", "listsPager"]);
function getEl(id) {
  if (!elements.has(id)) elements.set(id, makeEl(id, "div", hiddenDefaults.has(id)));
  return elements.get(id);
}

const fetchedUrls = [];
const ctx = {
  console,
  Date,
  setTimeout,
  clearTimeout,
  setInterval: () => 1,
  clearInterval: () => {},
  URLSearchParams,
  encodeURIComponent,
  navigator: { language: "de-DE", languages: ["de-DE"] },
  document: {
    documentElement: { lang: "de" },
    title: "",
    hidden: false,
    activeElement: null,
    getElementById: getEl,
    createElement: (tag) => makeEl("", tag, false),
    createTextNode: (txt) => ({ textContent: String(txt), children: [] }),
    addEventListener() {},
    querySelectorAll() { return []; },
  },
  window: {
    location: { pathname: "/r/12", search: "" },
    localStorage: { getItem: () => null, setItem: () => {} },
    addEventListener() {},
  },
  fetch: (url) => {
    fetchedUrls.push(String(url));
    const jsonResp = (payload, status = 200) => Promise.resolve({
      status,
      ok: status >= 200 && status < 300,
      json: () => Promise.resolve(payload),
      text: () => Promise.resolve(JSON.stringify(payload)),
    });
    if (String(url).includes("/api/v1/health")) {
      return jsonResp({ serverVersion: "2.9.0", enablePublicSearch: true, enableWebRemoteRooms: true });
    }
    if (String(url).includes("/api/v1/rooms/12/state.json")) {
      return jsonResp({ roomId: 12, queue: [] });
    }
    if (String(url).includes("/api/v1/server-lists/catalog")) {
      if (String(url).includes("q=cruel")) {
        return jsonResp({
          page: 0,
          pageSize: 36,
          totalItems: 0,
          totalPages: 0,
          totalCatalogItems: 5001,
          lists: [
            { id: "karamoe-top", title: "Karaoke Mugen", kind: "json_catalog", itemCount: 5000, inWorldCount: 1600, truncated: true },
            { id: "somafm", title: "SomaFM", kind: "json_catalog", itemCount: 1, inWorldCount: 1, truncated: false },
          ],
          items: [],
        });
      }
      return jsonResp({
        page: 0,
        pageSize: 36,
        totalItems: 5001,
        totalPages: 139,
        totalCatalogItems: 5001,
        lists: [
          { id: "karamoe-top", title: "Karaoke Mugen", kind: "json_catalog", itemCount: 5000, inWorldCount: 1600, truncated: true },
          { id: "somafm", title: "SomaFM", kind: "json_catalog", itemCount: 1, inWorldCount: 1, truncated: false },
        ],
        items: [
          { slot: 0, listId: "karamoe-top", title: "Bad Apple!!", subtitle: "Karaoke", sourceUrl: "https://kara.moe/hardsubs/badapple.mp4", duration: 219, mediaType: "video", hasThumbnail: false },
          { slot: 1, listId: "karamoe-top", title: "Gurenge", subtitle: "Karaoke", sourceUrl: "https://kara.moe/hardsubs/gurenge.mp4", duration: 237, mediaType: "video", hasThumbnail: false },
        ],
      });
    }
    if (String(url).includes("/api/v1/search") && String(url).includes("source=karamoe")) {
      return jsonResp({
        results: [
          { url: "https://kara.moe/hardsubs/cruel_angel.mp4", title: "A Cruel Angel's Thesis", subtitle: "Evangelion", mediaType: "video", duration: 245, source: "karaoke", sourceId: "karamoe-live", sourceName: "Karaoke Mugen", isKaraoke: true },
        ],
      });
    }
    return Promise.resolve({ status: 404, ok: false, json: () => Promise.resolve({}), text: () => Promise.resolve("") });
  },
};
ctx.window.document = ctx.document;

const tick = () => new Promise((r) => setTimeout(r, 25));

(async () => {
  vm.createContext(ctx);
  vm.runInContext(scriptSrc, ctx);
  await tick();

  await getEl("tabBtnLists").trigger("click");
  await tick();

  if (getEl("tabLists").classList.contains("hidden")) {
    throw new Error("tabLists remained hidden after clicking tabBtnLists");
  }
  if (!fetchedUrls.some((u) => u.includes("/api/v1/server-lists/catalog"))) {
    throw new Error("catalog endpoint was not fetched");
  }
  const chipsCount = getEl("listsSourceChips").children.length;
  if (chipsCount !== 3) {
    throw new Error("Expected 3 source chips (All + 2 catalogs), got " + chipsCount);
  }
  const resultsCount = getEl("listsResults").children.length;
  if (resultsCount !== 2) {
    throw new Error("Expected 2 rendered cards in listsResults, got " + resultsCount);
  }
  if (!getEl("listsCountBadge").textContent.includes("5001")) {
    throw new Error("Unexpected listsCountBadge: " + getEl("listsCountBadge").textContent);
  }
  if (getEl("listsPager").classList.contains("hidden")) {
    throw new Error("Expected listsPager visible when totalPages === 139");
  }

  getEl("listsSearchInput").value = "cruel";
  await getEl("listsSearchForm").trigger("submit");
  await tick();
  if (!fetchedUrls.some((u) => u.includes("/api/v1/search") && u.includes("source=karamoe"))) {
    throw new Error("Expected live karamoe search fallback when catalog search returned < 12 hits");
  }
  if (getEl("listsResults").children.length !== 1) {
    throw new Error("Expected 1 live karamoe fallback result, got " + getEl("listsResults").children.length);
  }
  console.log("PORTAL_SERVER_LISTS_VM_OK");
})().catch((err) => {
  console.error(err);
  process.exit(2);
});
"""
    harness_file = tmp_path / "run_lists_vm.js"
    harness_file.write_text(harness, encoding="utf-8")
    proc = subprocess.run(
        [node_bin, str(harness_file), str(js_file)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc.returncode == 0, f"Portal Server Lists VM test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "PORTAL_SERVER_LISTS_VM_OK" in proc.stdout


def test_paypal_donation_link_settings_health_portal_and_ns8(tmp_path) -> None:
    import html as html_mod
    import json
    import shutil
    import subprocess
    from pathlib import Path
    from fastapi.testclient import TestClient
    from app.main import create_app
    from app.models import DEFAULT_DONATION_URL, ServerSettings
    from app.portal_html import PORTAL_HTML
    from app.resolver import MediaResolver
    from app.store import StateStore
    from app.updater import YtdlpUpdater

    assert DEFAULT_DONATION_URL == "https://www.paypal.com/donate/?hosted_button_id=55M7ZPQVFKV76"
    assert DEFAULT_DONATION_URL in PORTAL_HTML
    assert 'id="donateLinkHeader"' in PORTAL_HTML
    assert 'id="donateFooterWrap"' in PORTAL_HTML
    assert 'id="donateLinkFooter"' in PORTAL_HTML

    for lang in ("en", "de", "ja", "fr", "es"):
        lang_match = re.search(rf"(?ms)\b{lang}:\s*\{{(.*?)\n\s*\}},", PORTAL_HTML)
        assert lang_match, f"Missing language block {lang} in PORTAL_HTML"
        block = lang_match.group(1)
        for key in ("donateBtnLabel", "donateTooltip", "donateFooterHint", "donateFooterLink"):
            assert f"{key}:" in block, f"Missing {key} in language {lang}"

    # 1. Backend sanitization & /api/v1/health exposure
    assert ServerSettings(donationUrl=None).donationUrl == DEFAULT_DONATION_URL
    assert ServerSettings(donationUrl="").donationUrl == ""
    assert ServerSettings(donationUrl="javascript:alert(1)").donationUrl == ""
    assert ServerSettings(donationUrl="http://example.com/donate").donationUrl == ""
    assert ServerSettings(donationUrl="https://paypal.me/vrvideo").donationUrl == "https://paypal.me/vrvideo"

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings())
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
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        assert resp.json().get("donationUrl") == DEFAULT_DONATION_URL

        store.save_settings(ServerSettings(donationUrl="https://paypal.me/customvr"))
        app.state.runtime.settings = store.load_settings()
        resp_custom = client.get("/api/v1/health")
        assert resp_custom.status_code == 200
        assert resp_custom.json().get("donationUrl") == "https://paypal.me/customvr"

        store.save_settings(ServerSettings(donationUrl=""))
        app.state.runtime.settings = store.load_settings()
        resp_hidden = client.get("/api/v1/health")
        assert resp_hidden.status_code == 200
        assert resp_hidden.json().get("donationUrl") == ""

    # 2. NS8 imageroot + Cockpit UI schema parity
    repo_root = Path(__file__).resolve().parents[3]
    cfg_py = (repo_root / "ns8-vrvideo" / "imageroot" / "pypkg" / "vrvideo_config.py").read_text(encoding="utf-8")
    read_py = (repo_root / "ns8-vrvideo" / "imageroot" / "actions" / "get-configuration" / "20read").read_text(encoding="utf-8")
    val_json = json.loads((repo_root / "ns8-vrvideo" / "imageroot" / "actions" / "configure-module" / "validate-input.json").read_text(encoding="utf-8"))
    val_py = (repo_root / "ns8-vrvideo" / "imageroot" / "actions" / "configure-module" / "01hostname-validation").read_text(encoding="utf-8")
    conf_py = (repo_root / "ns8-vrvideo" / "imageroot" / "actions" / "configure-module" / "20configure").read_text(encoding="utf-8")
    settings_vue = (repo_root / "ns8-vrvideo" / "ui" / "src" / "views" / "Settings.vue").read_text(encoding="utf-8")

    assert DEFAULT_DONATION_URL in cfg_py
    assert '"donationUrl"' in read_py
    assert "donationUrl" in val_json["properties"]
    assert "donation_url_invalid_https" in val_py
    assert '("donationUrl", 512)' in conf_py
    assert "donationUrl" in settings_vue

    # 3. Node VM verification of dynamic health -> PayPal DOM updates & opt-out hiding
    node_bin = shutil.which("node")
    if not node_bin:
        return

    script_match = re.search(r"<script>\s*([\s\S]*?)\s*</script>", PORTAL_HTML)
    assert script_match is not None
    js_src = html_mod.unescape(script_match.group(1))
    js_file = tmp_path / "portal_donate.js"
    js_file.write_text(js_src, encoding="utf-8")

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
      if (force === undefined) { if (set.has(c)) set.delete(c); else set.add(c); }
      else if (force) set.add(c);
      else set.delete(c);
    },
    contains: (c) => set.has(c),
  };
}

function makeEl(id, tag) {
  const listeners = {};
  return {
    id: id || "",
    tagName: (tag || "div").toUpperCase(),
    value: "",
    textContent: "",
    dataset: {},
    style: {},
    className: "",
    classList: makeClassList([]),
    children: [],
    attrs: {},
    appendChild(c) { this.children.push(c); return c; },
    insertBefore(c) { this.children.push(c); return c; },
    removeChild(c) { return c; },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return this.attrs[k] !== undefined ? this.attrs[k] : null; },
    addEventListener(e, fn) { if (!listeners[e]) listeners[e] = []; listeners[e].push(fn); },
    querySelectorAll() { return []; },
  };
}

function runWithHealth(donationUrl) {
  const els = new Map();
  const getEl = (id) => {
    if (!els.has(id)) els.set(id, makeEl(id, "div"));
    return els.get(id);
  };
  const jsonResp = (payload) => Promise.resolve({
    status: 200,
    ok: true,
    json: () => Promise.resolve(payload),
    text: () => Promise.resolve(JSON.stringify(payload)),
  });
  const ctx = {
    console,
    Date,
    setTimeout,
    clearTimeout,
    setInterval: () => 1,
    clearInterval: () => {},
    URLSearchParams,
    encodeURIComponent,
    navigator: { language: "de-DE", languages: ["de-DE"] },
    document: {
      documentElement: { lang: "de" },
      title: "",
      hidden: false,
      activeElement: null,
      getElementById: getEl,
      createElement: (t) => makeEl("", t),
      createTextNode: (txt) => ({ textContent: String(txt), children: [] }),
      addEventListener() {},
      querySelectorAll() { return []; },
    },
    window: {
      location: { pathname: "/r/1", search: "" },
      localStorage: { getItem: () => null, setItem: () => {} },
      addEventListener() {},
    },
    fetch: (url) => {
      if (String(url).includes("/api/v1/health")) {
        return jsonResp({ serverVersion: "2.9.1", donationUrl });
      }
      if (String(url).includes("/api/v1/rooms/1/state.json")) {
        return jsonResp({ roomId: 1, queue: [] });
      }
      return Promise.resolve({ status: 404, ok: false, json: () => Promise.resolve({}), text: () => Promise.resolve("") });
    },
  };
  ctx.window.document = ctx.document;
  vm.createContext(ctx);
  vm.runInContext(scriptSrc, ctx);
  return { getEl };
}

(async () => {
  const tick = () => new Promise((r) => setTimeout(r, 25));

  const custom = runWithHealth("https://paypal.me/vrvideohost");
  await tick();
  if (custom.getEl("donateLinkHeader").getAttribute("href") !== "https://paypal.me/vrvideohost") {
    throw new Error("Expected custom header href");
  }
  if (custom.getEl("donateLinkFooter").getAttribute("href") !== "https://paypal.me/vrvideohost") {
    throw new Error("Expected custom footer href");
  }
  if (custom.getEl("donateLinkHeader").classList.contains("hidden")) {
    throw new Error("Header link should be visible");
  }

  const hiddenRun = runWithHealth("");
  await tick();
  if (!hiddenRun.getEl("donateLinkHeader").classList.contains("hidden")) {
    throw new Error("Header link should hide when donationUrl is empty");
  }
  if (!hiddenRun.getEl("donateFooterWrap").classList.contains("hidden")) {
    throw new Error("Footer wrap should hide when donationUrl is empty");
  }
  console.log("PORTAL_DONATE_VM_OK");
})().catch((err) => {
  console.error(err);
  process.exit(2);
});
"""
    harness_file = tmp_path / "run_donate_vm.js"
    harness_file.write_text(harness, encoding="utf-8")
    proc = subprocess.run([node_bin, str(harness_file), str(js_file)], capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, f"Portal Donate VM test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "PORTAL_DONATE_VM_OK" in proc.stdout


def test_karamoe_multipage_ingestion_and_full_web_catalog_endpoint(tmp_path: Path) -> None:
    requested_offsets: list[int] = []
    total_karas = 24623

    def _handler(request: httpx.Request) -> httpx.Response:
        assert "kara.moe/api/karas/search" in str(request.url)
        offset = int(request.url.params.get("from", "0"))
        size = int(request.url.params.get("size", "1000"))
        requested_offsets.append(offset)
        count = min(size, max(0, total_karas - offset))
        rows = [
            {
                "kid": f"kid-{offset + idx}",
                "titles": {"eng": f"Karaoke Song {offset + idx:05d}"},
                "singers": [{"name": "Artist"}],
                "duration": 180,
                "hardsubbed_mediafile": f"song_{offset + idx:05d}.mp4",
            }
            for idx in range(count)
        ]
        return httpx.Response(
            200,
            json={"infos": {"count": total_karas, "from": offset, "to": offset + count}, "content": rows},
        )

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    sources = [
        ServerListSourceConfig(
            id="karamoe-top",
            title="Karaoke Mugen Full Catalog",
            kind="json_catalog",
            sourceUrl="https://kara.moe/api/karas/search?size=1000&order=played",
            maxItems=50000,
        )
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
        # 1. VRChat index remains capped at 2,048 slots while preserving totalAvailableItems=24623
        idx = client.get("/api/v1/server-lists/index.json").json()
        assert idx["totalItems"] == 2048
        assert idx["lists"][0]["itemCount"] == 2048
        assert idx["lists"][0]["totalAvailableItems"] == total_karas
        assert idx["lists"][0]["truncated"] is True
        assert sorted(requested_offsets) == list(range(0, 25000, 1000))

        # 2. Web Remote /api/v1/server-lists/catalog exposes ALL 24,623 items (including page 683!)
        cat_last = client.get("/api/v1/server-lists/catalog?listId=karamoe-top&page=683&limit=36")
        assert cat_last.status_code == 200
        cat_json = cat_last.json()
        assert cat_json["totalItems"] == total_karas
        assert cat_json["totalCatalogItems"] == total_karas
        assert cat_json["totalPages"] == 684
        assert cat_json["page"] == 683
        assert len(cat_json["items"]) == 35
        assert cat_json["items"][-1]["title"] == "Karaoke Song 24622"
        assert cat_json["items"][-1]["slot"] == -1
        assert cat_json["items"][-1]["url"] == "https://kara.moe/hardsubs/song_24622.mp4"

        # 3. Query filtering reaches song #24,622 cleanly
        q_resp = client.get("/api/v1/server-lists/catalog?listId=karamoe-top&q=24622&limit=36")
        assert q_resp.status_code == 200
        q_json = q_resp.json()
        assert q_json["totalItems"] == 1
        assert q_json["items"][0]["title"] == "Karaoke Song 24622"

        # 4. /api/v1/search?source=catalog also searches full 24,623 trigram index (beyond 2,048!)
        live_search_resp = client.get("/api/v1/search?q=24622&source=catalog&limit=10")
        assert live_search_resp.status_code == 200
        ls_items = live_search_resp.json()["results"]
        assert len(ls_items) == 1
        assert ls_items[0]["title"] == "Karaoke Song 24622"
        assert ls_items[0]["thumbnailUrl"] == ""  # slot=-1 never emits /thumb/-1.jpg

    # 5. Gzipped disk cache persists all 24,623 songs across restart without network calls
    cache_file = data_dir / "server-lists-cache.json.gz"
    assert cache_file.is_file()

    def _forbid_network(request: httpx.Request) -> httpx.Response:
        raise AssertionError(f"Unexpected upstream network call on warm restart: {request.url}")

    no_net_client = httpx.AsyncClient(transport=httpx.MockTransport(_forbid_network))
    updater2 = YtdlpUpdater(ytdlp_dir)
    resolver2 = MediaResolver(updater2, dns_resolver=lambda _: ["93.184.216.34"])
    app2 = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver2,
        updater=updater2,
        enable_background_tasks=False,
        http_client=no_net_client,
    )
    with TestClient(app2) as client2:
        warm_cat = client2.get("/api/v1/server-lists/catalog?listId=karamoe-top&q=24622&limit=36")
        assert warm_cat.status_code == 200
        assert warm_cat.json()["totalCatalogItems"] == total_karas
        assert warm_cat.json()["totalItems"] == 1
        assert warm_cat.json()["items"][0]["title"] == "Karaoke Song 24622"

    # 6. Auto-refresh default is 120 minutes (2 hours) across backend, imageroot & Cockpit UI
    assert ServerSettings().playlistRefreshMinutes == 120
    cfg_py = (REPO_ROOT / "ns8-vrvideo" / "imageroot" / "pypkg" / "vrvideo_config.py").read_text(encoding="utf-8")
    read_py = (REPO_ROOT / "ns8-vrvideo" / "imageroot" / "actions" / "get-configuration" / "20read").read_text(encoding="utf-8")
    settings_vue = (REPO_ROOT / "ns8-vrvideo" / "ui" / "src" / "views" / "Settings.vue").read_text(encoding="utf-8")
    assert '"playlistRefreshMinutes": 120' in cfg_py
    assert 'playlistRefreshMinutes", 120' in read_py
    assert "playlistRefreshMinutes" in settings_vue
    assert "playlist_refresh_minutes" in settings_vue
