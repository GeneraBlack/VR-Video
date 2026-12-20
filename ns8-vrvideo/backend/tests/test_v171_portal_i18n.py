"""Comprehensive v1.7.1 tests for VR-Video Public Web Portal multi-language i18n (EN, DE, JA, FR, ES)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app import PROTOCOL_VERSION, SERVER_VERSION
from app.main import create_app
from app.models import ServerSettings
from app.portal_html import PORTAL_HTML
from app.resolver import MediaResolver
from app.store import StateStore
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]
SCHEMAS_DIR = REPO_ROOT / "protocol" / "v1" / "schemas"
EXPECTED_LOCALES = ("en", "de", "ja", "fr", "es")
FORBIDDEN_XSS_SINKS = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write")


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _build_app(tmp_path: Path):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(ServerSettings(enableWebRemoteRooms=True, enablePublicSearch=True))
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    return create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )


def _extract_portal_script() -> str:
    m = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert m is not None, "PORTAL_HTML must contain an inline <script> block"
    return m.group(1)


class _I18nHtmlCollector(HTMLParser):
    """Collect elements carrying data-i18n* attributes and select#langSelect metadata."""

    def __init__(self) -> None:
        super().__init__()
        self.elements: list[dict[str, Any]] = []
        self.in_lang_select = False
        self.lang_options: list[str] = []
        self.html_lang: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k: (v or "") for k, v in attrs}
        if tag == "html":
            self.html_lang = attr_map.get("lang")
        if tag == "select" and attr_map.get("id") == "langSelect":
            self.in_lang_select = True
        if tag == "option" and self.in_lang_select:
            self.lang_options.append(attr_map.get("value", ""))

        i18n_attrs = {
            k: v
            for k, v in attr_map.items()
            if k in ("data-i18n", "data-i18n-placeholder", "data-i18n-title", "data-i18n-aria")
        }
        if i18n_attrs:
            self.elements.append(
                {
                    "tag": tag,
                    "id": attr_map.get("id", ""),
                    "attrs": i18n_attrs,
                }
            )

    def handle_endtag(self, tag: str) -> None:
        if tag == "select" and self.in_lang_select:
            self.in_lang_select = False


def _extract_i18n_dict_via_node(tmp_path: Path) -> dict[str, dict[str, str]]:
    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required to evaluate PORTAL_HTML I18N dictionary"
    script_src = _extract_portal_script()
    m = re.search(r"var\s+I18N\s*=\s*(\{.*?\n\s*\});", script_src, re.S)
    assert m is not None, "Could not locate var I18N = { ... }; in portal script"
    extract_js = tmp_path / "extract_i18n.js"
    extract_js.write_text(
        f"const I18N = {m.group(1)};\nprocess.stdout.write(JSON.stringify(I18N));\n",
        encoding="utf-8",
    )
    proc = subprocess.run([node_bin, str(extract_js)], capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, f"Failed to parse I18N object in Node: {proc.stderr}"
    return json.loads(proc.stdout)


def test_v171_server_version_on_health_config_and_portal_routes(tmp_path: Path) -> None:
    assert SERVER_VERSION == "2.13.0"
    assert PROTOCOL_VERSION == 1

    app = _build_app(tmp_path)
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        health_json = health.json()
        assert health_json["serverVersion"] == "2.13.0"
        assert health_json["protocolVersion"] == 1

        cfg = client.get("/api/v1/config.json")
        assert cfg.status_code == 200
        cfg_json = cfg.json()
        _validator("config").validate(cfg_json)
        assert cfg_json["serverVersion"] == "2.13.0"

        for route in ("/", "/r/1", "/remote/0"):
            resp = client.get(route)
            assert resp.status_code == 200
            assert "text/html" in resp.headers["content-type"]
            assert resp.headers["x-content-type-options"] == "nosniff"
            assert resp.headers["x-frame-options"] == "DENY"
            assert "frame-ancestors 'none'" in resp.headers["content-security-policy"]
            assert 'id="langSelect"' in resp.text
            for forbidden in FORBIDDEN_XSS_SINKS:
                assert forbidden not in resp.text


def test_portal_html_strict_xss_safety_switcher_markup_and_node_check(tmp_path: Path) -> None:
    for forbidden in FORBIDDEN_XSS_SINKS:
        assert forbidden not in PORTAL_HTML, f"Forbidden XSS sink found in PORTAL_HTML: {forbidden}"

    parser = _I18nHtmlCollector()
    parser.feed(PORTAL_HTML)

    assert parser.html_lang == "en"
    assert parser.lang_options == list(EXPECTED_LOCALES)

    # Switcher resides in .hero-badges with accessible attributes and Carbon dark styling
    assert '<select id="langSelect" class="lang-select" aria-label="Language" data-i18n-aria="langSelectAria">' in PORTAL_HTML
    assert "select.lang-select" in PORTAL_HTML
    assert ">EN (English)</option>" in PORTAL_HTML
    assert ">DE (Deutsch)</option>" in PORTAL_HTML
    assert ">JA (日本語)</option>" in PORTAL_HTML
    assert ">FR (Fran&ccedil;ais)</option>" in PORTAL_HTML
    assert ">ES (Espa&ntilde;ol)</option>" in PORTAL_HTML

    # Dynamic value-bearing spans must NOT carry data-i18n (so translation never clobbers live values)
    ids_with_data_i18n = {el["id"] for el in parser.elements if "data-i18n" in el["attrs"]}
    for protected_id in ("plTitleSpan", "countSpan", "maxSpan", "roomBoundLabel", "directUrlPreview", "roomBadge", "verBadge"):
        assert protected_id not in ids_with_data_i18n

    # Verify node --check syntax validation passes
    node_bin = shutil.which("node")
    assert node_bin, "Node.js must be installed for portal JS syntax verification"
    js_file = tmp_path / "portal_v171_syntax.js"
    js_file.write_text(_extract_portal_script(), encoding="utf-8")
    proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert proc.returncode == 0, f"node --check failed: {proc.stderr}"


def test_portal_i18n_five_locales_have_identical_keys_non_empty_and_matching_placeholders(tmp_path: Path) -> None:
    i18n = _extract_i18n_dict_via_node(tmp_path)
    assert set(i18n.keys()) == set(EXPECTED_LOCALES)

    en_keys = set(i18n["en"].keys())
    assert len(en_keys) >= 90, f"Expected full translation catalog, got only {len(en_keys)} keys"

    placeholder_re = re.compile(r"\{[a-zA-Z0-9_]+\}")

    for lang in EXPECTED_LOCALES:
        locale_dict = i18n[lang]
        locale_keys = set(locale_dict.keys())
        missing = en_keys - locale_keys
        extra = locale_keys - en_keys
        assert not missing, f"Locale '{lang}' is missing keys: {sorted(missing)}"
        assert not extra, f"Locale '{lang}' has extra keys: {sorted(extra)}"

        for key, value in locale_dict.items():
            assert isinstance(value, str), f"{lang}.{key} must be a string"
            assert value.strip() != "", f"{lang}.{key} must be non-empty"
            en_placeholders = sorted(placeholder_re.findall(i18n["en"][key]))
            lang_placeholders = sorted(placeholder_re.findall(value))
            assert lang_placeholders == en_placeholders, (
                f"Placeholder mismatch for {lang}.{key}: expected {en_placeholders}, got {lang_placeholders}"
            )

    # Every HTML data-i18n* key and every JS t("...") key must exist in I18N, and no dead keys exist
    parser = _I18nHtmlCollector()
    parser.feed(PORTAL_HTML)
    html_keys: set[str] = set()
    for el in parser.elements:
        for attr_val in el["attrs"].values():
            html_keys.add(attr_val)

    script_src = _extract_portal_script()
    js_keys = set(re.findall(r'\bt\(\s*"([a-zA-Z0-9_]+)"', script_src))

    referenced_keys = html_keys | js_keys
    unknown_html = html_keys - en_keys
    unknown_js = js_keys - en_keys
    unused_keys = en_keys - referenced_keys
    assert not unknown_html, f"HTML references undefined i18n keys: {sorted(unknown_html)}"
    assert not unknown_js, f"JS t() references undefined i18n keys: {sorted(unknown_js)}"
    assert not unused_keys, f"Unused/orphaned i18n keys in I18N: {sorted(unused_keys)}"

    # Confirm genuine localization across all 5 languages (not copied English strings)
    for key in ("heroTitle", "tabRemote", "btnPlayNow", "btnQueue", "seasonLabel", "footerTagline"):
        distinct_values = {i18n[lang][key] for lang in EXPECTED_LOCALES}
        assert len(distinct_values) == 5, f"Expected 5 distinct translations for '{key}', got {distinct_values}"


def test_portal_i18n_node_vm_language_resolution_and_live_switching(tmp_path: Path) -> None:
    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required for runtime VM i18n verification"

    script_src = _extract_portal_script()
    js_file = tmp_path / "portal_v171_runtime.js"
    js_file.write_text(script_src, encoding="utf-8")

    # Extract real HTML data-i18n* element descriptors from PORTAL_HTML so VM tests real DOM bindings
    parser = _I18nHtmlCollector()
    parser.feed(PORTAL_HTML)
    i18n_descriptors_file = tmp_path / "i18n_dom_descriptors.json"
    i18n_descriptors_file.write_text(json.dumps(parser.elements), encoding="utf-8")

    harness = r"""
const fs = require("fs");
const vm = require("vm");

const scriptSrc = fs.readFileSync(process.argv[2], "utf8");
const i18nDescriptors = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));

function assertEq(actual, expected, label) {
  if (actual !== expected) {
    console.error("FAIL [" + label + "]: expected " + JSON.stringify(expected) + ", got " + JSON.stringify(actual));
    process.exit(1);
  }
}

function assertIncludes(haystack, needle, label) {
  if (!String(haystack || "").includes(needle)) {
    console.error("FAIL [" + label + "]: expected " + JSON.stringify(haystack) + " to include " + JSON.stringify(needle));
    process.exit(2);
  }
}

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
    id: id || "",
    tagName: (tag || "div").toUpperCase(),
    value: "",
    textContent: "",
    placeholder: "",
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
      return child;
    },
    removeChild(child) {
      const idx = this.children.indexOf(child);
      if (idx >= 0) this.children.splice(idx, 1);
      this.firstChild = this.children[0] || null;
      return child;
    },
    setAttribute(k, v) {
      this.attrs[k] = String(v);
      if (k === "placeholder") this.placeholder = String(v);
      if (k === "title") this.title = String(v);
    },
    getAttribute(k) {
      return this.attrs[k] !== undefined ? this.attrs[k] : null;
    },
    addEventListener(evt, fn) {
      if (!listeners[evt]) listeners[evt] = [];
      listeners[evt].push(fn);
    },
    dispatch(evt, evObj) {
      for (const fn of (listeners[evt] || [])) {
        fn(evObj || { target: el, preventDefault() {} });
      }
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

function makeMemoryStorage(initial) {
  const map = new Map(Object.entries(initial || {}));
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => { map.set(k, String(v)); },
    removeItem: (k) => { map.delete(k); },
    _dump: () => Object.fromEntries(map.entries()),
  };
}

function createPortalEnv(opts) {
  const hiddenIds = new Set([
    "roomBadge", "roomBoundBanner", "roomsDisabledNotice", "pinRequiredNote",
    "pinActionMsg", "searchDisabledNotice", "directUrlBar", "directTwitchBadge",
    "tabCatalog", "tabRelay", "disabledNotice", "passcodeWrap"
  ]);
  const elements = new Map();
  const allDomNodes = [];

  function getEl(id) {
    if (!elements.has(id)) {
      const node = makeEl(id, "div", hiddenIds.has(id));
      elements.set(id, node);
      allDomNodes.push(node);
    }
    return elements.get(id);
  }

  // Instantiate all real data-i18n* nodes from PORTAL_HTML
  for (const desc of i18nDescriptors) {
    const node = desc.id ? getEl(desc.id) : makeEl("", desc.tag, false);
    if (!desc.id) allDomNodes.push(node);
    for (const [ak, av] of Object.entries(desc.attrs)) {
      node.setAttribute(ak, av);
    }
  }

  // Wire filter chips inside #filterChips
  const filterChipsEl = getEl("filterChips");
  const chipAll = makeEl("", "button", false);
  chipAll.setAttribute("data-filter", "all");
  chipAll.setAttribute("data-i18n", "filterAll");
  const chipSeries = makeEl("", "button", false);
  chipSeries.setAttribute("data-filter", "series");
  chipSeries.setAttribute("data-i18n", "filterSeries");
  filterChipsEl.appendChild(chipAll);
  filterChipsEl.appendChild(chipSeries);
  allDomNodes.push(chipAll, chipSeries);

  const storage = opts.throwingStorage
    ? {
        getItem() { throw new Error("SecurityError: storage denied"); },
        setItem() { throw new Error("SecurityError: storage denied"); },
      }
    : (opts.noStorage ? undefined : makeMemoryStorage(opts.storageInit || {}));

  const documentObj = opts.minimalDom
    ? {
        getElementById: getEl,
        createElement: (tag) => makeEl("", tag, false),
        createTextNode: (txt) => ({ textContent: String(txt), children: [] }),
      }
    : {
        documentElement: { lang: "en" },
        title: "",
        getElementById: getEl,
        createElement: (tag) => makeEl("", tag, false),
        createTextNode: (txt) => ({ textContent: String(txt), children: [] }),
        querySelectorAll(selector) {
          const m = /^\[([a-zA-Z0-9_-]+)\]$/.exec(selector);
          if (!m) return [];
          const attrName = m[1];
          return allDomNodes.filter((n) => n.getAttribute(attrName) !== null);
        },
      };

  const fakeFetch = opts.fetch || function (url) {
    if (url.includes("/api/v1/health")) {
      return Promise.resolve({
        status: 200,
        json: () => Promise.resolve({
          serverVersion: "1.8.0",
          ytdlpVersion: "2026.04.01",
          assignedSlots: 12,
          serverListSlots: 340,
          enablePublicSearch: true,
          enableWebRemoteRooms: true,
        }),
      });
    }
    if (url.includes("/state.json")) {
      return Promise.resolve({
        status: 200,
        text: () => Promise.resolve(JSON.stringify({
          protocolVersion: 1,
          room: 0,
          revision: 7,
          pinProtected: false,
          items: [
            { slot: 0, title: "Synthwave Track", mediaType: "audio", playNow: false, url: "https://cdn.example.com/a.mp3" },
            { slot: 1, title: "Live Concert", mediaType: "live", playNow: true, url: "https://www.twitch.tv/liveconcert" },
          ],
        })),
      });
    }
    if (url.includes("/api/v1/community")) {
      return Promise.resolve({
        status: 200,
        json: () => Promise.resolve({
          enabled: true,
          playlistTitle: "My Custom World",
          count: 1,
          maxEntries: 50,
          passcodeRequired: false,
          items: [
            {
              slot: 3,
              title: "Community Lo-Fi",
              artist: "DJ Chill",
              mediaType: "audio",
              submittedBy: "Alice",
              submittedAt: "2026-04-01T12:00:00Z",
              url: "https://cdn.example.com/lofi.mp3",
            },
          ],
        }),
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
              id: "mov1", source: "jellyfin", sourceName: "Movies",
              title: "Star Movie", subtitle: "Sci-Fi", duration: 5400,
              mediaType: "video", itemType: "movie",
              url: "https://media.example.com/m1.mp4"
            },
            {
              id: "ep1", source: "jellyfin", sourceName: "Series",
              title: "Star Show S01E01 - Pilot", subtitle: "44m", duration: 2640,
              mediaType: "video", itemType: "episode",
              seriesName: "Star Show", seasonNumber: 1, episodeNumber: 1,
              url: "https://media.example.com/e1.mp4"
            },
            {
              id: "ep2", source: "jellyfin", sourceName: "Series",
              title: "Star Show S01E02 - Orbit", subtitle: "43m", duration: 2580,
              mediaType: "video", itemType: "episode",
              seriesName: "Star Show", seasonNumber: 1, episodeNumber: 2,
              url: "https://media.example.com/e2.mp4"
            },
            {
              id: "ep3", source: "jellyfin", sourceName: "Series",
              title: "Star Show S02E01 - Return", subtitle: "45m", duration: 2700,
              mediaType: "video", itemType: "episode",
              seriesName: "Star Show", seasonNumber: 2, episodeNumber: 1,
              url: "https://media.example.com/e3.mp4"
            }
          ],
        })),
      });
    }
    if (url.startsWith("/api/v1/series")) {
      return Promise.resolve({
        status: 200,
        text: () => Promise.resolve(JSON.stringify({
          protocolVersion: 1,
          count: 1,
          series: [
            {
              name: "Galactic Tales",
              seasonCount: 2,
              episodeCount: 2,
              seasons: [
                {
                  seasonNumber: 0,
                  episodes: [
                    { slot: 1, title: "OVA Special", duration: 1800, mediaType: "video", seasonNumber: 0, episodeNumber: 1, url: "https://media.example.com/ova.mp4" }
                  ]
                },
                {
                  seasonNumber: 1,
                  episodes: [
                    { slot: 2, title: "Galactic Tales S01E01 - Dawn", duration: 2400, mediaType: "video", seasonNumber: 1, episodeNumber: 1, url: "https://media.example.com/s1e1.mp4" }
                  ]
                }
              ]
            }
          ],
        })),
      });
    }
    return Promise.resolve({ status: 200, text: () => Promise.resolve("{}") });
  };

  const sandbox = {
    URL,
    URLSearchParams,
    console,
    setTimeout: () => 0,
    clearTimeout: () => {},
    navigator: opts.navigator || {},
    fetch: fakeFetch,
    window: {
      location: {
        pathname: opts.pathname || "/",
        search: opts.search || "",
        origin: "https://relay.example.com",
      },
    },
    document: documentObj,
  };
  if (storage !== undefined) {
    sandbox.localStorage = storage;
    sandbox.window.localStorage = storage;
  }

  vm.runInNewContext(scriptSrc, sandbox);
  return { getEl, documentObj, storage, chipAll, chipSeries, filterChipsEl, allDomNodes };
}

(async () => {
  const flush = () => new Promise((r) => setTimeout(r, 25));

  // 1. Default fallback to "en" (no ?lang, no localStorage, empty navigator)
  {
    const env = createPortalEnv({ noStorage: true, navigator: {} });
    await flush();
    assertEq(env.documentObj.documentElement.lang, "en", "default fallback lang");
    assertEq(env.getEl("langSelect").value, "en", "default langSelect value");
    assertEq(env.documentObj.title, "VR-Video — Global Catalog & Web Remote", "default EN title");
    assertEq(env.getEl("tabBtnRemote").textContent, "Live Search & Remote", "default EN tab 1");
    assertEq(env.getEl("directPlayNowBtn").textContent, "Play Now in Room 01", "default EN direct play");
  }

  // 2. Auto-detect from navigator.language = "ja-JP"
  {
    const env = createPortalEnv({ navigator: { language: "ja-JP" } });
    await flush();
    assertEq(env.documentObj.documentElement.lang, "ja", "ja-JP auto-detect lang");
    assertEq(env.getEl("langSelect").value, "ja", "ja-JP langSelect");
    assertEq(env.documentObj.title, "VR-Video — グローバルカタログ＆Webリモート", "ja-JP title");
    assertEq(env.getEl("directPlayNowBtn").textContent, "Room 01 で今すぐ再生", "ja-JP direct play");
    assertEq(env.getEl("liveSearchBtn").textContent, "検索", "ja-JP search btn");
  }

  // 3. Auto-detect from navigator.language = "de-DE"
  {
    const env = createPortalEnv({ navigator: { language: "de-DE" } });
    await flush();
    assertEq(env.documentObj.documentElement.lang, "de", "de-DE auto-detect lang");
    assertEq(env.getEl("langSelect").value, "de", "de-DE langSelect");
    assertEq(env.documentObj.title, "VR-Video — Globaler Katalog & Web-Remote", "de-DE title");
    assertEq(env.getEl("directPlayNowBtn").textContent, "Sofort in Room 01 abspielen", "de-DE direct play");
  }

  // 4. Auto-detect from navigator.languages list skipping unsupported locales
  {
    const env = createPortalEnv({ navigator: { languages: ["ko-KR", "zh-CN", "es-MX", "en-US"], language: "ko-KR" } });
    await flush();
    assertEq(env.documentObj.documentElement.lang, "es", "navigator.languages es-MX match");
    assertEq(env.getEl("tabBtnCatalog").textContent, "Catálogo global", "es-MX tab 2");
  }

  // 5. localStorage overrides navigator.language
  {
    const env = createPortalEnv({
      storageInit: { vrvideo_portal_lang: "de" },
      navigator: { language: "ja-JP" },
    });
    await flush();
    assertEq(env.documentObj.documentElement.lang, "de", "localStorage beats navigator");
    assertEq(env.getEl("tabBtnCatalog").textContent, "Globaler Katalog", "localStorage DE tab 2");
  }

  // 6. ?lang=fr (and BCP-47 case-insensitive ?lang=FR-CA) overrides localStorage + navigator AND persists to localStorage
  {
    const env = createPortalEnv({
      search: "?lang=fr",
      storageInit: { vrvideo_portal_lang: "de" },
      navigator: { language: "ja-JP" },
    });
    await flush();
    assertEq(env.documentObj.documentElement.lang, "fr", "?lang=fr override");
    assertEq(env.getEl("langSelect").value, "fr", "?lang=fr langSelect");
    assertEq(env.storage.getItem("vrvideo_portal_lang"), "fr", "?lang=fr persists to localStorage");
    assertEq(env.getEl("tabBtnRemote").textContent, "Recherche & Télécommande", "FR tab 1");
    assertEq(env.getEl("directPlayNowBtn").textContent, "Lire dans Room 01", "FR direct play");
  }
  {
    const env = createPortalEnv({ search: "?lang=DE-AT" });
    await flush();
    assertEq(env.documentObj.documentElement.lang, "de", "?lang=DE-AT BCP-47");
    assertEq(env.storage.getItem("vrvideo_portal_lang"), "de", "?lang=DE-AT persists de");
  }

  // 7. Invalid ?lang=zz falls through cleanly without clobbering localStorage
  {
    const env = createPortalEnv({
      search: "?lang=zz",
      storageInit: { vrvideo_portal_lang: "es" },
    });
    await flush();
    assertEq(env.documentObj.documentElement.lang, "es", "invalid ?lang falls back to localStorage");
    assertEq(env.storage.getItem("vrvideo_portal_lang"), "es", "invalid ?lang does not overwrite localStorage");
  }

  // 8. Throwing localStorage (private mode) & stripped minimal DOM never throw
  {
    const env = createPortalEnv({ throwingStorage: true, navigator: { language: "fr-FR" } });
    await flush();
    assertEq(env.documentObj.documentElement.lang, "fr", "throwing localStorage still detects fr");
    env.getEl("langSelect").value = "ja";
    env.getEl("langSelect").dispatch("change");
    assertEq(env.documentObj.documentElement.lang, "ja", "throwing localStorage still allows live switch");
  }
  {
    const env = createPortalEnv({ minimalDom: true, noStorage: true, navigator: { language: "de-DE" } });
    await flush();
    assertEq(env.getEl("directPlayNowBtn").textContent, "Sofort in Room 01 abspielen", "minimal DOM works");
  }

  // 9. Comprehensive live switching EN -> DE -> ES -> JA -> FR across static DOM + all dynamic views
  {
    const env = createPortalEnv({ navigator: {}, pathname: "/r/1" });
    await flush();

    // Verify initial EN dynamic views
    assertEq(env.documentObj.documentElement.lang, "en", "live switch initial EN");
    assertEq(env.getEl("roomBadge").textContent, "Room 01", "Room 01 badge EN");
    assertEq(env.getEl("roomStatusText").textContent, "Room 01 \u00b7 2 items in queue", "EN room status");
    assertIncludes(collectText(env.getEl("roomQueueItems")), "NOW", "EN room queue NOW pill");
    assertEq(env.getEl("plTitleSpan").textContent, "My Custom World", "plTitleSpan preserved EN");
    assertEq(env.getEl("countSpan").textContent, "1", "countSpan preserved EN");
    assertEq(env.getEl("maxSpan").textContent, "50", "maxSpan preserved EN");
    assertIncludes(collectText(env.getEl("itemsContainer")), "submitted by Alice", "EN community meta");
    assertIncludes(collectText(env.getEl("itemsContainer")), "Play Now (Room 01)", "EN community play btn");
    assertIncludes(collectText(env.getEl("itemsContainer")), "Copy URL", "EN community copy btn");
    assertEq(env.getEl("srvInfo").textContent, "yt-dlp 2026.04.01 \u00b7 12 catalog slots \u00b7 340 server-list slots", "EN footer");

    // Run flat + grouped-series search ("star")
    env.getEl("liveQuery").value = "star";
    env.getEl("liveSearchForm").dispatch("submit", { preventDefault() {} });
    await flush();
    assertEq(env.getEl("remoteMsg").textContent, "4 results found.", "EN search summary");
    const enSearchTxt = collectText(env.getEl("searchResults"));
    assertIncludes(enSearchTxt, "2 Seasons \u00b7 3 Episodes", "EN grouped series summary");
    assertIncludes(enSearchTxt, "Season 1", "EN season pill");
    assertIncludes(enSearchTxt, "+ Global Catalog", "EN flat catalog btn");

    // Switch EN -> DE
    env.getEl("langSelect").value = "de";
    env.getEl("langSelect").dispatch("change");
    assertEq(env.storage.getItem("vrvideo_portal_lang"), "de", "DE persisted");
    assertEq(env.documentObj.documentElement.lang, "de", "DE html lang");
    assertEq(env.documentObj.title, "VR-Video — Globaler Katalog & Web-Remote", "DE title");
    assertEq(env.getEl("tabBtnRemote").textContent, "Live-Suche & Remote", "DE tab 1");
    assertEq(env.getEl("roomPin").placeholder, "z. B. 1234", "DE placeholder");
    assertEq(env.getEl("setPinBtn").title, "4 Ziffern zum Sperren eingeben, leer lassen zum Entfernen", "DE title attr");
    assertEq(env.getEl("roomPrevBtn").getAttribute("aria-label"), "Vorheriger Raum", "DE aria attr");
    assertEq(env.getEl("roomBadge").textContent, "Room 01", "Room 01 unchanged in DE");
    assertEq(env.getEl("directPlayNowBtn").textContent, "Sofort in Room 01 abspielen", "DE direct play");
    assertEq(env.getEl("roomStatusText").textContent, "Room 01 \u00b7 2 Einträge in Warteschlange", "DE room status");
    assertIncludes(collectText(env.getEl("roomQueueItems")), "SOFORT", "DE room queue SOFORT pill");
    assertEq(env.getEl("remoteMsg").textContent, "4 Treffer gefunden.", "DE search summary");
    const deSearchTxt = collectText(env.getEl("searchResults"));
    assertIncludes(deSearchTxt, "2 Staffeln \u00b7 3 Episoden", "DE grouped series summary");
    assertIncludes(deSearchTxt, "Staffel 1", "DE season pill");
    assertIncludes(deSearchTxt, "Sofort abspielen", "DE play now btn");
    assertIncludes(deSearchTxt, "+ Warteschlange", "DE queue btn");
    assertIncludes(deSearchTxt, "+ Globaler Katalog", "DE catalog btn");
    assertEq(env.getEl("plTitleSpan").textContent, "My Custom World", "plTitleSpan preserved DE");
    const deCatTxt = collectText(env.getEl("itemsContainer"));
    assertIncludes(deCatTxt, "eingereicht von Alice", "DE community meta");
    assertIncludes(deCatTxt, "Sofort (Room 01)", "DE community play btn");
    assertIncludes(deCatTxt, "URL kopieren", "DE community copy btn");
    assertEq(env.getEl("srvInfo").textContent, "yt-dlp 2026.04.01 \u00b7 12 Katalog-Slots \u00b7 340 Server-Listen-Slots", "DE footer");

    // Switch DE -> ES
    env.getEl("langSelect").value = "es";
    env.getEl("langSelect").dispatch("change");
    assertEq(env.storage.getItem("vrvideo_portal_lang"), "es", "ES persisted");
    assertEq(env.documentObj.documentElement.lang, "es", "ES html lang");
    assertEq(env.documentObj.title, "VR-Video — Catálogo global y control remoto web", "ES title");
    assertEq(env.getEl("directPlayNowBtn").textContent, "Reproducir ahora en Room 01", "ES direct play");
    assertEq(env.getEl("roomStatusText").textContent, "Room 01 \u00b7 2 elementos en cola", "ES room status");
    assertIncludes(collectText(env.getEl("roomQueueItems")), "AHORA", "ES room queue AHORA pill");
    assertEq(env.getEl("remoteMsg").textContent, "4 resultados encontrados.", "ES search summary");
    const esSearchTxt = collectText(env.getEl("searchResults"));
    assertIncludes(esSearchTxt, "2 temporadas \u00b7 3 episodios", "ES grouped series summary");
    assertIncludes(esSearchTxt, "Temporada 1", "ES season pill");
    assertIncludes(esSearchTxt, "Reproducir ahora", "ES play now btn");
    assertIncludes(esSearchTxt, "+ Cola", "ES queue btn");
    assertIncludes(esSearchTxt, "+ Catálogo global", "ES catalog btn");
    const esCatTxt = collectText(env.getEl("itemsContainer"));
    assertIncludes(esCatTxt, "enviado por Alice", "ES community meta");
    assertIncludes(esCatTxt, "Reproducir (Room 01)", "ES community play btn");
    assertIncludes(esCatTxt, "Copiar URL", "ES community copy btn");
    assertEq(env.getEl("srvInfo").textContent, "yt-dlp 2026.04.01 \u00b7 12 slots de catálogo \u00b7 340 slots de listas", "ES footer");

    // Switch ES -> JA
    env.getEl("langSelect").value = "ja";
    env.getEl("langSelect").dispatch("change");
    assertEq(env.storage.getItem("vrvideo_portal_lang"), "ja", "JA persisted");
    assertEq(env.documentObj.documentElement.lang, "ja", "JA html lang");
    assertEq(env.documentObj.title, "VR-Video — グローバルカタログ＆Webリモート", "JA title");
    assertEq(env.getEl("roomBadge").textContent, "Room 01", "Room 01 unchanged in JA");
    assertEq(env.getEl("directPlayNowBtn").textContent, "Room 01 で今すぐ再生", "JA direct play");
    assertEq(env.getEl("roomStatusText").textContent, "Room 01 \u00b7 キューに2件", "JA room status");
    assertIncludes(collectText(env.getEl("roomQueueItems")), "今すぐ", "JA room queue pill");
    assertEq(env.getEl("remoteMsg").textContent, "4件見つかりました。", "JA search summary");
    const jaSearchTxt = collectText(env.getEl("searchResults"));
    assertIncludes(jaSearchTxt, "2シーズン \u00b7 3エピソード", "JA grouped series summary");
    assertIncludes(jaSearchTxt, "シーズン 1", "JA season pill");
    assertIncludes(jaSearchTxt, "今すぐ再生", "JA play now btn");
    assertIncludes(jaSearchTxt, "+ キュー", "JA queue btn");
    assertIncludes(jaSearchTxt, "+ グローバルカタログ", "JA catalog btn");
    const jaCatTxt = collectText(env.getEl("itemsContainer"));
    assertIncludes(jaCatTxt, "投稿者: Alice", "JA community meta");
    assertIncludes(jaCatTxt, "今すぐ再生 (Room 01)", "JA community play btn");
    assertIncludes(jaCatTxt, "URLをコピー", "JA community copy btn");
    assertEq(env.getEl("srvInfo").textContent, "yt-dlp 2026.04.01 \u00b7 カタログスロット 12 \u00b7 サーバーリストスロット 340", "JA footer");

    // Browse Series mode (with Season 0 Specials) and live-switch JA -> FR -> EN
    env.getEl("liveQuery").value = "";
    env.filterChipsEl.dispatch("click", { target: env.chipSeries });
    await flush();
    assertEq(env.getEl("remoteMsg").textContent, "1件のシリーズが見つかりました。", "JA series browse summary");
    assertIncludes(collectText(env.getEl("searchResults")), "スペシャル", "JA Specials season pill");

    env.getEl("langSelect").value = "fr";
    env.getEl("langSelect").dispatch("change");
    assertEq(env.getEl("remoteMsg").textContent, "1 série trouvée.", "FR series browse summary");
    const frSeriesTxt = collectText(env.getEl("searchResults"));
    assertIncludes(frSeriesTxt, "Spéciaux", "FR Specials season pill");
    assertIncludes(frSeriesTxt, "Saison 1", "FR Season 1 pill");
    assertIncludes(frSeriesTxt, "2 saisons \u00b7 2 épisodes", "FR series count summary");
    assertIncludes(frSeriesTxt, "Lire maintenant", "FR episode play now");
    assertEq(env.getEl("srvInfo").textContent, "yt-dlp 2026.04.01 \u00b7 12 slots catalogue \u00b7 340 slots serveur", "FR footer");

    env.getEl("langSelect").value = "en";
    env.getEl("langSelect").dispatch("change");
    assertEq(env.getEl("remoteMsg").textContent, "1 series found.", "EN series browse summary");
    assertIncludes(collectText(env.getEl("searchResults")), "Specials", "EN Specials season pill");
  }

  console.log("OK");
})().catch((err) => {
  console.error(err);
  process.exit(99);
});
"""
    harness_file = tmp_path / "portal_v171_i18n_harness.js"
    harness_file.write_text(harness, encoding="utf-8")

    proc = subprocess.run(
        [node_bin, str(harness_file), str(js_file), str(i18n_descriptors_file)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc.returncode == 0, (
        f"Portal v1.7.1 i18n JS runtime harness failed (rc={proc.returncode}):\n"
        f"STDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    )
    assert proc.stdout.strip() == "OK"
