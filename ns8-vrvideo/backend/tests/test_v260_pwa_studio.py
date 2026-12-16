"""Comprehensive v2.6.0 tests for the 5-language Smartphone-PWA Event Studio UI in portal_html.py."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from app.portal_html import PORTAL_HTML

EXPECTED_LOCALES = ("en", "de", "ja", "fr", "es")
FORBIDDEN_XSS_SINKS = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write")

PRESERVED_LEGACY_IDS = (
    "roomBrandingWrap",
    "roomBrandingModeSelect",
    "roomBrandingFileInput",
    "roomBrandingUploadBtn",
    "roomBrandingResetBtn",
    "roomBrandingPreviewImg",
    "roomBrandingBadge",
    "roomBrandingMsg",
)

NEW_STUDIO_IDS = (
    "studioLayoutBadge",
    "studioLiveThemeBar",
    "studioLiveTitleText",
    "studioLiveVenuePill",
    "studioLiveTickerText",
    "studioAtlasWrap",
    "studioAtlasGrid",
    "studioTileLogo",
    "studioTilePoster",
    "studioTileBanner",
    "studioPreviewLogo",
    "studioPreviewPoster",
    "studioPreviewBanner",
    "studioEmptyLogo",
    "studioEmptyPoster",
    "studioEmptyBanner",
    "studioFileLogo",
    "studioFilePoster",
    "studioFileBanner",
    "studioClearLogoBtn",
    "studioClearPosterBtn",
    "studioClearBannerBtn",
    "studioVenueSection",
    "studioVenueChips",
    "studioColorSection",
    "studioColorAInput",
    "studioColorBInput",
    "studioColorAHex",
    "studioColorBHex",
    "studioClearColorsBtn",
    "studioPaletteChips",
    "studioEventTitleInput",
    "studioEventTickerInput",
    "studioSaveThemeBtn",
    "studioApplyAtlasBtn",
    "roomBrandingLegacyWrap",
)

STUDIO_I18N_KEYS = (
    "roomBrandingHeading",
    "studioLayoutAtlas",
    "studioLayoutTheme",
    "studioAtlasHeading",
    "studioSlotLogo",
    "studioSlotPoster",
    "studioSlotBanner",
    "studioSlotLogoHint",
    "studioSlotPosterHint",
    "studioSlotBannerHint",
    "studioSlotCleared",
    "studioSlotMarkedClear",
    "studioSlotLogoAria",
    "studioSlotPosterAria",
    "studioSlotBannerAria",
    "studioClearSlotTitle",
    "studioClearLogoAria",
    "studioClearPosterAria",
    "studioClearBannerAria",
    "studioVenueModeLabel",
    "venueModeDefault",
    "venueModeClub",
    "venueModeBar",
    "venueModeCinema",
    "venueModeKaraoke",
    "venueModePanel",
    "venueModeExpo",
    "studioColorsLabel",
    "studioColorALabel",
    "studioColorBLabel",
    "studioColorAuto",
    "studioClearColorsBtn",
    "studioClearColorsTitle",
    "paletteCyberNeon",
    "paletteGoldGala",
    "paletteClubEmerald",
    "paletteCrimsonTheater",
    "paletteArcticHolo",
    "studioEventTitleLabel",
    "studioEventTitlePlaceholder",
    "studioEventTickerLabel",
    "studioEventTickerPlaceholder",
    "studioSaveThemeBtn",
    "studioApplyAtlasBtn",
    "studioAtlasApplying",
    "studioThemeSaving",
    "studioThemeSavedOk",
    "studioAtlasSaving",
    "studioAtlasAppliedOk",
    "errStudioThemeFallback",
    "errStudioThemeNetwork",
    "errStudioAtlasFallback",
    "errStudioAtlasNetwork",
    "studioResizingImage",
    "studioImageResizedOk",
    "studioImageReadyOk",
    "studioLegacySummary",
)


def _extract_portal_script() -> str:
    m = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert m is not None, "PORTAL_HTML must contain an inline <script> block"
    return m.group(1)


class _DomCollector(HTMLParser):
    """Collect IDs, data-i18n* elements, venue chips, palette buttons, and input constraints."""

    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.attrs_by_id: dict[str, dict[str, str]] = {}
        self.i18n_elements: list[dict[str, Any]] = []
        self.venue_modes: list[str] = []
        self.palettes: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k: (v or "") for k, v in attrs}
        el_id = attr_map.get("id", "")
        if el_id:
            self.ids.add(el_id)
            self.attrs_by_id[el_id] = attr_map
        if "data-venue-mode" in attr_map:
            self.venue_modes.append(attr_map["data-venue-mode"])
        if "data-color-a" in attr_map and "data-color-b" in attr_map:
            self.palettes.append((attr_map["data-color-a"], attr_map["data-color-b"]))

        i18n_attrs = {
            k: v
            for k, v in attr_map.items()
            if k in ("data-i18n", "data-i18n-placeholder", "data-i18n-title", "data-i18n-aria")
        }
        if i18n_attrs:
            self.i18n_elements.append({"tag": tag, "id": el_id, "attrs": i18n_attrs})


def _extract_i18n_via_node(tmp_path: Path) -> dict[str, dict[str, str]]:
    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required to evaluate PORTAL_HTML I18N dictionary"
    script_src = _extract_portal_script()
    m = re.search(r"var\s+I18N\s*=\s*(\{.*?\n\s*\});", script_src, re.S)
    assert m is not None, "Could not locate var I18N = { ... }; in portal script"
    extract_js = tmp_path / "extract_i18n_v260.js"
    extract_js.write_text(
        f"const I18N = {m.group(1)};\nprocess.stdout.write(JSON.stringify(I18N));\n",
        encoding="utf-8",
    )
    proc = subprocess.run([node_bin, str(extract_js)], capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, f"Node failed to parse I18N: {proc.stderr}"
    return json.loads(proc.stdout)


def test_v260_studio_html_ids_constraints_xss_and_node_check(tmp_path: Path) -> None:
    for sink in FORBIDDEN_XSS_SINKS:
        assert sink not in PORTAL_HTML, f"Forbidden XSS sink found in PORTAL_HTML: {sink}"

    collector = _DomCollector()
    collector.feed(PORTAL_HTML)

    for el_id in PRESERVED_LEGACY_IDS:
        assert el_id in collector.ids, f"Missing preserved legacy ID: #{el_id}"
    for el_id in NEW_STUDIO_IDS:
        assert el_id in collector.ids, f"Missing new Event Studio ID: #{el_id}"

    assert collector.venue_modes == ["default", "club", "bar", "cinema", "karaoke", "panel", "expo"]
    assert collector.palettes == [
        ("#00E5FF", "#FF1FAD"),
        ("#F59E0B", "#FDE68A"),
        ("#10B981", "#06B6D4"),
        ("#E11D48", "#F59E0B"),
        ("#38BDF8", "#A855F7"),
    ]

    assert collector.attrs_by_id["studioEventTitleInput"].get("maxlength") == "80"
    assert collector.attrs_by_id["studioEventTickerInput"].get("maxlength") == "160"
    assert collector.attrs_by_id["studioColorAInput"].get("type") == "color"
    assert collector.attrs_by_id["studioColorBInput"].get("type") == "color"
    for file_id in ("studioFileLogo", "studioFilePoster", "studioFileBanner"):
        assert collector.attrs_by_id[file_id].get("type") == "file"
        assert collector.attrs_by_id[file_id].get("accept") == "image/png,image/jpeg"

    # Phone-first responsive CSS classes present
    for css_cls in (".studio-atlas-grid", ".studio-chips", ".studio-color-row", ".studio-actions-grid"):
        assert css_cls in PORTAL_HTML

    # node --check on extracted script
    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required for JS syntax verification"
    js_file = tmp_path / "portal_v260_syntax.js"
    js_file.write_text(_extract_portal_script(), encoding="utf-8")
    proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert proc.returncode == 0, f"node --check failed: {proc.stderr}"


def test_v260_studio_i18n_five_languages_parity_and_localization(tmp_path: Path) -> None:
    i18n = _extract_i18n_via_node(tmp_path)
    assert set(i18n.keys()) == set(EXPECTED_LOCALES)

    en_keys = set(i18n["en"].keys())
    placeholder_re = re.compile(r"\{[a-zA-Z0-9_]+\}")

    for lang in EXPECTED_LOCALES:
        locale_dict = i18n[lang]
        assert set(locale_dict.keys()) == en_keys, f"Key mismatch in locale '{lang}'"
        for key in STUDIO_I18N_KEYS:
            assert key in locale_dict, f"Missing Studio i18n key '{key}' in '{lang}'"
            val = locale_dict[key]
            assert isinstance(val, str) and val.strip() != "", f"Empty translation {lang}.{key}"
            assert sorted(placeholder_re.findall(val)) == sorted(placeholder_re.findall(i18n["en"][key]))

    # Genuine localization checks across all 5 languages
    for key in (
        "roomBrandingHeading",
        "studioAtlasHeading",
        "studioVenueModeLabel",
        "studioSaveThemeBtn",
        "studioApplyAtlasBtn",
        "studioThemeSavedOk",
        "studioAtlasAppliedOk",
        "paletteCyberNeon",
    ):
        distinct = {i18n[lang][key] for lang in EXPECTED_LOCALES}
        assert len(distinct) == 5, f"Expected 5 distinct translations for '{key}', got {distinct}"


def test_v260_studio_node_vm_end_to_end_atlas_meta_resize_and_i18n(tmp_path: Path) -> None:
    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required for Node VM execution"

    script_src = _extract_portal_script()
    js_file = tmp_path / "portal_v260_runtime.js"
    js_file.write_text(script_src, encoding="utf-8")

    collector = _DomCollector()
    collector.feed(PORTAL_HTML)
    desc_file = tmp_path / "v260_dom_descriptors.json"
    desc_file.write_text(json.dumps(collector.i18n_elements), encoding="utf-8")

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

function assertTrue(cond, label) {
  if (!cond) {
    console.error("FAIL [" + label + "]: expected truthy");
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
    width: 0,
    height: 0,
    disabled: false,
    files: null,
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
    removeChild(child) {
      const idx = this.children.indexOf(child);
      if (idx >= 0) this.children.splice(idx, 1);
      child.parentNode = null;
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
      const ev = Object.assign({ target: el, preventDefault() {} }, evObj || {});
      for (const fn of (listeners[evt] || [])) {
        fn(ev);
      }
      if (this.parentNode && typeof this.parentNode.dispatch === "function") {
        this.parentNode.dispatch(evt, ev);
      }
    },
    querySelectorAll() { return []; },
  };
  return el;
}

const elements = new Map();
const allDomNodes = [];
const hiddenDefaults = new Set([
  "roomBadge", "roomBoundBanner", "roomsDisabledNotice", "pinRequiredNote",
  "pinActionMsg", "searchDisabledNotice", "directUrlBar", "directTwitchBadge",
  "tabCatalog", "tabRelay", "disabledNotice", "passcodeWrap", "studioLayoutBadge",
  "studioLiveThemeBar", "studioPreviewLogo", "studioPreviewPoster", "studioPreviewBanner",
  "studioClearLogoBtn", "studioClearPosterBtn", "studioClearBannerBtn", "roomBrandingMsg"
]);

function getEl(id) {
  if (!elements.has(id)) {
    const node = makeEl(id, "div", hiddenDefaults.has(id));
    elements.set(id, node);
    allDomNodes.push(node);
  }
  return elements.get(id);
}

for (const desc of i18nDescriptors) {
  const node = desc.id ? getEl(desc.id) : makeEl("", desc.tag, false);
  if (!desc.id) allDomNodes.push(node);
  for (const [ak, av] of Object.entries(desc.attrs)) {
    node.setAttribute(ak, av);
  }
}

// Build real venue chip children inside #studioVenueChips
const venueChipsWrap = getEl("studioVenueChips");
const venueChipMap = {};
for (const vmName of ["default", "club", "bar", "cinema", "karaoke", "panel", "expo"]) {
  const b = makeEl("", "button", false);
  b.setAttribute("data-venue-mode", vmName);
  b.setAttribute("data-i18n", "venueMode" + vmName[0].toUpperCase() + vmName.slice(1));
  venueChipsWrap.appendChild(b);
  allDomNodes.push(b);
  venueChipMap[vmName] = b;
}

// Build real palette button children inside #studioPaletteChips
const paletteWrap = getEl("studioPaletteChips");
const paletteButtons = [];
for (const [ca, cb] of [
  ["#00E5FF", "#FF1FAD"],
  ["#F59E0B", "#FDE68A"],
  ["#10B981", "#06B6D4"],
  ["#E11D48", "#F59E0B"],
  ["#38BDF8", "#A855F7"],
]) {
  const pb = makeEl("", "button", false);
  pb.setAttribute("data-color-a", ca);
  pb.setAttribute("data-color-b", cb);
  const innerSpan = makeEl("", "span", false);
  pb.appendChild(innerSpan);
  paletteWrap.appendChild(pb);
  allDomNodes.push(pb);
  paletteButtons.push({ btn: pb, inner: innerSpan, ca, cb });
}

const fetchCalls = [];
let mockStatePayload = {
  protocolVersion: 1,
  room: 0,
  revision: 3,
  pinProtected: false,
  brandingMode: "custom",
  brandingLayout: "atlas2048",
  brandingVersion: "ver1111",
  hasRoomBranding: true,
  venueMode: "club",
  brandColorA: "#00E5FF",
  brandColorB: "#FF1FAD",
  eventTitle: "<script>Neon Rave</script>",
  eventTicker: "DJ Live 22:00 UTC",
  items: [],
};

const fakeFetch = (url, init) => {
  const method = (init && init.method) || "GET";
  const body = init && init.body ? JSON.parse(init.body) : null;
  fetchCalls.push({ url, method, body });

  if (url.includes("/api/v1/health")) {
    return Promise.resolve({
      status: 200,
      json: () => Promise.resolve({
        serverVersion: "2.7.3",
        enablePublicSearch: true,
        enableWebRemoteRooms: true,
        roomBrandingEnabled: true,
        roomBrandingRequirePin: false,
        hasIdleBranding: false,
      }),
    });
  }
  if (url.includes("/state.json")) {
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify(mockStatePayload)),
    });
  }
  if (url.includes("/branding/atlas") && method === "POST") {
    mockStatePayload = Object.assign({}, mockStatePayload, {
      brandingMode: "custom",
      brandingLayout: "atlas2048",
      brandingVersion: "ver2222",
      hasRoomBranding: true,
      venueMode: body.venueMode || "default",
      brandColorA: body.brandColorA || "",
      brandColorB: body.brandColorB || "",
      eventTitle: body.eventTitle || "",
      eventTicker: body.eventTicker || "",
    });
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({
        ok: true,
        room: 0,
        brandingMode: "custom",
        brandingLayout: "atlas2048",
        brandingVersion: "ver2222",
        brandingSeq: 2,
        brandingUrl: "/api/v1/rooms/0/branding/idle.jpg",
        state: mockStatePayload,
      })),
    });
  }
  if (url.endsWith("/meta") && method === "POST") {
    mockStatePayload = Object.assign({}, mockStatePayload, {
      venueMode: body.venueMode || mockStatePayload.venueMode,
      brandColorA: body.brandColorA !== undefined ? body.brandColorA : mockStatePayload.brandColorA,
      brandColorB: body.brandColorB !== undefined ? body.brandColorB : mockStatePayload.brandColorB,
      eventTitle: body.eventTitle !== undefined ? body.eventTitle : mockStatePayload.eventTitle,
      eventTicker: body.eventTicker !== undefined ? body.eventTicker : mockStatePayload.eventTicker,
    });
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({
        ok: true,
        room: 0,
        brandingMode: mockStatePayload.brandingMode,
        venueMode: mockStatePayload.venueMode,
        brandColorA: mockStatePayload.brandColorA,
        brandColorB: mockStatePayload.brandColorB,
        eventTitle: mockStatePayload.eventTitle,
        eventTicker: mockStatePayload.eventTicker,
        state: mockStatePayload,
      })),
    });
  }
  if (url.includes("/branding") && method === "DELETE") {
    mockStatePayload = Object.assign({}, mockStatePayload, {
      brandingMode: "global",
      brandingLayout: "single",
      brandingVersion: "",
      hasRoomBranding: false,
      venueMode: "default",
      brandColorA: "",
      brandColorB: "",
      eventTitle: "",
      eventTicker: "",
    });
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({
        ok: true,
        brandingMode: "global",
        brandingVersion: "",
        state: mockStatePayload,
      })),
    });
  }
  return Promise.resolve({ status: 200, json: () => Promise.resolve({}), text: () => Promise.resolve("{}") });
};

let canvasResizedCount = 0;
const smallPngB64 = Buffer.from("tiny-png-bytes").toString("base64");
const largeRawB64 = "A".repeat(2900000); // ~2.17 MB decoded -> triggers >1.5 MB canvas auto-resize!
const resizedJpegB64 = Buffer.from("resized-jpeg-ok").toString("base64");

class MockFileReader {
  readAsDataURL(file) {
    this.result = file._dataUrl;
    if (typeof this.onload === "function") this.onload();
  }
}

class MockImage {
  set src(val) {
    this._src = val;
    this.naturalWidth = 4000;
    this.naturalHeight = 2000;
    this.width = 4000;
    this.height = 2000;
    if (typeof this.onload === "function") this.onload();
  }
}

const documentObj = {
  documentElement: { lang: "en" },
  title: "",
  activeElement: null,
  getElementById: getEl,
  createElement(tag) {
    if (String(tag).toLowerCase() === "canvas") {
      return {
        width: 0,
        height: 0,
        getContext() {
          return {
            fillStyle: "",
            fillRect() {},
            clearRect() {},
            drawImage() { canvasResizedCount += 1; },
          };
        },
        toDataURL(mime) {
          return "data:" + (mime || "image/jpeg") + ";base64," + resizedJpegB64;
        },
      };
    }
    return makeEl("", tag, false);
  },
  createTextNode: (txt) => ({ textContent: String(txt), children: [] }),
  querySelectorAll(selector) {
    const m = /^\[([a-zA-Z0-9_-]+)\]$/.exec(selector);
    if (!m) return [];
    const attrName = m[1];
    return allDomNodes.filter((n) => n.getAttribute(attrName) !== null);
  },
};

const ctx = {
  console,
  setTimeout,
  clearTimeout,
  URLSearchParams,
  fetch: fakeFetch,
  FileReader: MockFileReader,
  Image: MockImage,
  navigator: { language: "en-US", languages: ["en-US"] },
  document: documentObj,
  window: {
    location: { pathname: "/", search: "" },
    localStorage: { getItem: () => null, setItem: () => {} },
  },
};
ctx.window.document = documentObj;
vm.createContext(ctx);
vm.runInContext(scriptSrc, ctx);

async function main() {
  await new Promise((r) => setTimeout(r, 30));

  // 1. Verify initial state.json hydration for Atlas 2048 + Venue + Colors + XSS-safe Title/Ticker
  assertEq(getEl("studioLayoutBadge").textContent, "Atlas 2048", "studioLayoutBadge");
  assertTrue(!getEl("studioLayoutBadge").classList.contains("hidden"), "studioLayoutBadge visible");
  assertEq(getEl("roomBrandingBadge").textContent, "Room Custom", "roomBrandingBadge");
  assertEq(getEl("studioPreviewLogo").src, "/api/v1/rooms/0/branding/slot/logo?v=ver1111", "logo slot url");
  assertEq(getEl("studioPreviewPoster").src, "/api/v1/rooms/0/branding/slot/poster?v=ver1111", "poster slot url");
  assertEq(getEl("studioPreviewBanner").src, "/api/v1/rooms/0/branding/slot/banner?v=ver1111", "banner slot url");
  assertTrue(venueChipMap.club.classList.contains("active"), "club chip active");
  assertEq(venueChipMap.club.getAttribute("aria-pressed"), "true", "club aria-pressed");
  assertEq(getEl("studioColorAHex").textContent, "#00E5FF", "color A hex");
  assertEq(getEl("studioColorBHex").textContent, "#FF1FAD", "color B hex");
  assertEq(getEl("studioEventTitleInput").value, "<script>Neon Rave</script>", "title input populated");
  assertEq(getEl("studioLiveTitleText").textContent, "<script>Neon Rave</script>", "live bar title textContent");
  assertEq(getEl("studioLiveTickerText").textContent, "DJ Live 22:00 UTC", "live bar ticker textContent");

  // 2. Simulate 404 on banner slot -> hides banner img cleanly without affecting logo/poster
  getEl("studioPreviewBanner").dispatch("error");
  assertTrue(getEl("studioPreviewBanner").classList.contains("hidden"), "broken banner hidden");
  assertTrue(!getEl("studioPreviewLogo").classList.contains("hidden"), "logo still visible");

  // 3. One-tap Venue Mode chip + Quick Color Palette + Instant Theme Save -> POST /meta
  venueChipMap.karaoke.dispatch("click");
  assertTrue(venueChipMap.karaoke.classList.contains("active"), "karaoke active");
  assertTrue(!venueChipMap.club.classList.contains("active"), "club deactivated");
  paletteButtons[1].btn.dispatch("click", { target: paletteButtons[1].inner });
  assertEq(getEl("studioColorAHex").textContent, "#F59E0B", "Gold Gala A");
  assertEq(getEl("studioColorBHex").textContent, "#FDE68A", "Gold Gala B");

  getEl("studioEventTitleInput").value = "Friday Karaoke";
  getEl("studioEventTickerInput").value = "Sign up at bar!";
  getEl("roomPin").value = "1234";
  fetchCalls.length = 0;
  getEl("studioSaveThemeBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 30));

  const metaCall = fetchCalls.find((c) => c.url.endsWith("/api/v1/rooms/0/meta") && c.method === "POST");
  assertTrue(Boolean(metaCall), "POST /meta invoked");
  assertEq(metaCall.body.venueMode, "karaoke", "meta venueMode");
  assertEq(metaCall.body.brandColorA, "#F59E0B", "meta colorA");
  assertEq(metaCall.body.brandColorB, "#FDE68A", "meta colorB");
  assertEq(metaCall.body.eventTitle, "Friday Karaoke", "meta eventTitle");
  assertEq(metaCall.body.eventTicker, "Sign up at bar!", "meta eventTicker");
  assertEq(metaCall.body.pin, "1234", "meta pin");

  // 4. Pick small PNG for Logo + oversized >1.5MB camera JPEG for Banner (auto-resized in canvas) + clear Poster -> POST /branding/atlas
  const logoFileEl = getEl("studioFileLogo");
  logoFileEl.files = [{
    name: "logo.png",
    type: "image/png",
    size: 1024,
    _dataUrl: "data:image/png;base64," + smallPngB64,
  }];
  logoFileEl.dispatch("change");

  const bannerFileEl = getEl("studioFileBanner");
  bannerFileEl.files = [{
    name: "camera_4k.jpg",
    type: "image/jpeg",
    size: 4200000,
    _dataUrl: "data:image/jpeg;base64," + largeRawB64,
  }];
  bannerFileEl.dispatch("change");
  assertTrue(canvasResizedCount >= 1, "oversized phone photo auto-resized via canvas");

  // Clear poster slot (currently on server)
  getEl("studioClearPosterBtn").dispatch("click");
  assertEq(getEl("studioEmptyPoster").textContent, "Cleared (apply)", "poster marked cleared");

  fetchCalls.length = 0;
  getEl("studioApplyAtlasBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 30));

  const atlasCall = fetchCalls.find((c) => c.url.endsWith("/api/v1/rooms/0/branding/atlas") && c.method === "POST");
  assertTrue(Boolean(atlasCall), "POST /branding/atlas invoked");
  assertEq(atlasCall.body.logoBase64, smallPngB64, "atlas logoBase64");
  assertEq(atlasCall.body.bannerBase64, resizedJpegB64, "atlas resized bannerBase64");
  assertEq(JSON.stringify(atlasCall.body.clearSlots), JSON.stringify(["poster"]), "atlas clearSlots");
  assertEq(atlasCall.body.venueMode, "karaoke", "atlas venueMode");
  assertEq(atlasCall.body.pin, "1234", "atlas pin");

  // 5. Switch language to Japanese & German and confirm live re-translation of Studio UI
  getEl("langSelect").value = "ja";
  getEl("langSelect").dispatch("change");
  assertEq(getEl("studioSaveThemeBtn").textContent, "テーマを即時保存", "ja studioSaveThemeBtn");
  assertEq(venueChipMap.cinema.textContent, "シネマ", "ja venueModeCinema");

  getEl("langSelect").value = "de";
  getEl("langSelect").dispatch("change");
  assertEq(getEl("studioApplyAtlasBtn").textContent, "Studio-Atlas & Design anwenden", "de studioApplyAtlasBtn");

  // 6. Reset to Global -> DELETE /branding
  fetchCalls.length = 0;
  getEl("roomBrandingResetBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 30));
  const delCall = fetchCalls.find((c) => c.url.includes("/api/v1/rooms/0/branding") && c.method === "DELETE");
  assertTrue(Boolean(delCall), "DELETE /branding invoked");
  assertEq(getEl("studioEventTitleInput").value, "", "title cleared after reset");
  assertEq(getEl("studioColorAHex").textContent, "Auto", "color A reset to Auto");
  console.log("V260_NODE_VM_OK");
}

main().catch((err) => {
  console.error(err);
  process.exit(9);
});
"""
    harness_file = tmp_path / "v260_harness.js"
    harness_file.write_text(harness, encoding="utf-8")

    proc = subprocess.run(
        [node_bin, str(harness_file), str(js_file), str(desc_file)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc.returncode == 0, f"Node VM test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "V260_NODE_VM_OK" in proc.stdout
