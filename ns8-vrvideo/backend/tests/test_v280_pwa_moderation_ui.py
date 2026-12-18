"""Comprehensive v2.9.0 tests for Smartphone PWA Moderation & Lockdown UI and NS8 Cockpit UI."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from app.portal_html import PORTAL_HTML

REPO_ROOT = Path(__file__).resolve().parents[3]
UI_ROOT = REPO_ROOT / "ns8-vrvideo" / "ui"
EXPECTED_LOCALES = ("en", "de", "ja", "fr", "es")
FORBIDDEN_XSS_SINKS = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write")

MODERATION_DOM_IDS = (
    "roomShutdownBanner",
    "roomShutdownReasonText",
    "roomShutdownBadge",
    "roomPanicBadge",
    "roomModerationWrap",
    "roomModSeqBadge",
    "roomModMatchBadge",
    "roomModRosterCountBadge",
    "modGroupControlSelect",
    "modSpawnProtectionSelect",
    "modControlBoothSelect",
    "modPanicLockdownSelect",
    "modStaffInput",
    "modVipInput",
    "modBlockedInput",
    "modBroadcastInput",
    "modBroadcastBtn",
    "modLastBroadcastBar",
    "modSaveBtn",
    "modResetBtn",
    "modPinNote",
    "modMsg",
    "roomPushBox",
    "roomPushInput",
    "roomPushBtn",
    "roomPushSeqBadge",
    "roomPushLastBar",
    "roomPushMsg",
    "portalPushToast",
    "portalPushToastText",
    "portalPushToastCloseBtn",
)

MODERATION_I18N_KEYS = (
    "roomShutdownBadge",
    "roomShutdownTitle",
    "roomShutdownDefaultReason",
    "errRoomShutdown",
    "roomPanicBadge",
    "roomModHeading",
    "roomModSeqBadge",
    "roomModMatchHash",
    "roomModMatchPlain",
    "roomModRosterCounts",
    "modGroupControlLabel",
    "modOptInherit",
    "modOptOn",
    "modOptOff",
    "modGroupOpen",
    "modGroupStaffOnly",
    "modGroupLeadOnly",
    "modSpawnProtectionLabel",
    "modControlBoothLabel",
    "modPanicLockdownLabel",
    "modStaffListLabel",
    "modVipListLabel",
    "modBlockedListLabel",
    "modNamesPlaceholder",
    "modBroadcastLabel",
    "modBroadcastPlaceholder",
    "modBroadcastBtn",
    "modLastBroadcastPrefix",
    "modSaveBtn",
    "modResetBtn",
    "modPinNotice",
    "modSaving",
    "modSavedOk",
    "modBroadcastSending",
    "modBroadcastSentOk",
    "errModBroadcastEmpty",
    "modResetting",
    "modResetOk",
    "errModSaveFallback",
    "errModNetwork",
    "errModResetFallback",
    "errModResetNetwork",
    "roomPushTitle",
    "roomPushHint",
    "roomPushPlaceholder",
    "roomPushBtn",
    "roomPushPreset0",
    "roomPushPreset1",
    "roomPushPreset2",
    "roomPushLastPrefix",
    "roomPushLivePrefix",
    "roomPushSeqPill",
    "roomPushSending",
    "roomPushSentOk",
    "errRoomPushEmpty",
)


def _extract_portal_script() -> str:
    m = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert m is not None, "PORTAL_HTML must contain an inline <script> block"
    return m.group(1)


class _ModHtmlCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.attrs_by_id: dict[str, dict[str, str]] = {}
        self.i18n_elements: list[dict[str, Any]] = []
        self.select_options: dict[str, list[str]] = {}
        self._current_select_id: str = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k: (v or "") for k, v in attrs}
        el_id = attr_map.get("id", "")
        if el_id:
            self.ids.add(el_id)
            self.attrs_by_id[el_id] = attr_map
        if tag == "select":
            self._current_select_id = el_id
        if tag == "option" and self._current_select_id:
            self.select_options.setdefault(self._current_select_id, []).append(
                attr_map.get("value", "")
            )
        i18n_attrs = {
            k: v
            for k, v in attr_map.items()
            if k in ("data-i18n", "data-i18n-placeholder", "data-i18n-title", "data-i18n-aria")
        }
        if i18n_attrs:
            self.i18n_elements.append({"tag": tag, "id": el_id, "attrs": i18n_attrs})

    def handle_endtag(self, tag: str) -> None:
        if tag == "select":
            self._current_select_id = ""


def _extract_i18n_via_node(tmp_path: Path) -> dict[str, dict[str, str]]:
    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required to evaluate PORTAL_HTML I18N dictionary"
    script_src = _extract_portal_script()
    m = re.search(r"var\s+I18N\s*=\s*(\{.*?\n\s*\});", script_src, re.S)
    assert m is not None, "Could not locate var I18N = { ... }; in portal script"
    extract_js = tmp_path / "extract_i18n_v280.js"
    extract_js.write_text(
        f"const I18N = {m.group(1)};\nprocess.stdout.write(JSON.stringify(I18N));\n",
        encoding="utf-8",
    )
    proc = subprocess.run([node_bin, str(extract_js)], capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, f"Node failed to parse I18N: {proc.stderr}"
    return json.loads(proc.stdout)


def test_v280_pwa_moderation_markup_xss_constraints_and_node_check(tmp_path: Path) -> None:
    for sink in FORBIDDEN_XSS_SINKS:
        assert sink not in PORTAL_HTML, f"Forbidden XSS sink found in PORTAL_HTML: {sink}"

    collector = _ModHtmlCollector()
    collector.feed(PORTAL_HTML)

    for el_id in MODERATION_DOM_IDS:
        assert el_id in collector.ids, f"Missing v2.9.0 PWA DOM element #{el_id}"

    assert collector.attrs_by_id["modBroadcastInput"].get("maxlength") == "120"
    assert collector.select_options["modGroupControlSelect"] == [
        "inherit",
        "open",
        "staff_only",
        "lead_only",
    ]
    for sel_id in (
        "modSpawnProtectionSelect",
        "modControlBoothSelect",
        "modPanicLockdownSelect",
    ):
        assert collector.select_options[sel_id] == ["inherit", "on", "off"]

    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required for JS syntax verification"
    js_file = tmp_path / "portal_v280_syntax.js"
    js_file.write_text(_extract_portal_script(), encoding="utf-8")
    proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert proc.returncode == 0, f"node --check failed: {proc.stderr}"


def test_v280_pwa_moderation_five_language_i18n_parity(tmp_path: Path) -> None:
    i18n = _extract_i18n_via_node(tmp_path)
    assert set(i18n.keys()) == set(EXPECTED_LOCALES)

    en_keys = set(i18n["en"].keys())
    placeholder_re = re.compile(r"\{[a-zA-Z0-9_]+\}")

    for lang in EXPECTED_LOCALES:
        locale_dict = i18n[lang]
        assert set(locale_dict.keys()) == en_keys, f"Key mismatch in locale '{lang}'"
        for key in MODERATION_I18N_KEYS:
            assert key in locale_dict, f"Missing v2.9.0 i18n key '{key}' in '{lang}'"
            val = locale_dict[key]
            assert isinstance(val, str) and val.strip() != "", f"Empty translation {lang}.{key}"
            assert sorted(placeholder_re.findall(val)) == sorted(placeholder_re.findall(i18n["en"][key]))

    for key in (
        "roomShutdownTitle",
        "roomModHeading",
        "modGroupStaffOnly",
        "modGroupLeadOnly",
        "modPanicLockdownLabel",
        "modBroadcastBtn",
        "modSaveBtn",
        "modResetBtn",
    ):
        distinct = {i18n[lang][key] for lang in EXPECTED_LOCALES}
        assert len(distinct) == 5, f"Expected 5 distinct translations for '{key}', got {distinct}"


def test_v280_pwa_moderation_and_lockdown_node_vm_end_to_end(tmp_path: Path) -> None:
    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required for Node VM execution"

    script_src = _extract_portal_script()
    js_file = tmp_path / "portal_v280_runtime.js"
    js_file.write_text(script_src, encoding="utf-8")

    collector = _ModHtmlCollector()
    collector.feed(PORTAL_HTML)
    desc_file = tmp_path / "v280_dom_descriptors.json"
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
    disabled: false,
    checked: false,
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
  "studioClearLogoBtn", "studioClearPosterBtn", "studioClearBannerBtn", "roomBrandingMsg",
  "roomShutdownBanner", "roomShutdownBadge", "roomPanicBadge", "roomModSeqBadge",
  "roomModRosterCountBadge", "modLastBroadcastBar", "modPinNote", "modMsg"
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

const fetchCalls = [];
let mockStatePayload = {
  protocolVersion: 1,
  room: 0,
  revision: 5,
  pinProtected: false,
  hostOnlyControl: false,
  moderationSeq: 2,
  moderationMatchMode: "hash",
  moderationHashSalt: "room0_abc",
  roomGroupControlMode: "staff_only",
  roomSpawnProtection: "on",
  roomControlBoothLock: "inherit",
  roomPanicLockdown: "off",
  roomStaff: ["a1b2c3d4e5f60001", "a1b2c3d4e5f60002"],
  roomVipAutoApprove: ["1122334455667788"],
  roomBlockedUsers: [],
  roomBroadcastSeq: 1,
  roomBroadcastText: "Welcome to FurWorld!",
  roomShutdown: false,
  roomShutdownReason: "",
  items: [{ slot: 0, title: "Test Track", mediaType: "audio", url: "https://example.com/a.mp3" }],
};

const fakeFetch = (url, init) => {
  const method = (init && init.method) || "GET";
  const body = init && init.body ? JSON.parse(init.body) : null;
  fetchCalls.push({ url, method, body });

  if (url.includes("/api/v1/health")) {
    return Promise.resolve({
      status: 200,
      json: () => Promise.resolve({
        serverVersion: "2.9.0",
        enablePublicSearch: true,
        enableWebRemoteRooms: true,
      }),
    });
  }
  if (url.includes("/state.json")) {
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify(mockStatePayload)),
    });
  }
  if (url.endsWith("/moderation/clear") && method === "POST") {
    mockStatePayload = Object.assign({}, mockStatePayload, {
      moderationSeq: mockStatePayload.moderationSeq + 1,
      roomGroupControlMode: "inherit",
      roomSpawnProtection: "inherit",
      roomControlBoothLock: "inherit",
      roomPanicLockdown: "inherit",
      roomStaff: [],
      roomVipAutoApprove: [],
      roomBlockedUsers: [],
      roomBroadcastText: "",
    });
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({ ok: true, state: mockStatePayload })),
    });
  }
  if (url.endsWith("/moderation") && method === "POST") {
    mockStatePayload = Object.assign({}, mockStatePayload, {
      moderationSeq: mockStatePayload.moderationSeq + 1,
      roomGroupControlMode: body.roomGroupControlMode || mockStatePayload.roomGroupControlMode,
      roomSpawnProtection: body.roomSpawnProtection || mockStatePayload.roomSpawnProtection,
      roomControlBoothLock: body.roomControlBoothLock || mockStatePayload.roomControlBoothLock,
      roomPanicLockdown: body.roomPanicLockdown || mockStatePayload.roomPanicLockdown,
      roomStaff: Array.isArray(body.roomStaff) ? body.roomStaff : mockStatePayload.roomStaff,
      roomVipAutoApprove: Array.isArray(body.roomVipAutoApprove) ? body.roomVipAutoApprove : mockStatePayload.roomVipAutoApprove,
      roomBlockedUsers: Array.isArray(body.roomBlockedUsers) ? body.roomBlockedUsers : mockStatePayload.roomBlockedUsers,
      roomBroadcastSeq: body.broadcastText ? mockStatePayload.roomBroadcastSeq + 1 : mockStatePayload.roomBroadcastSeq,
      roomBroadcastText: body.broadcastText ? body.broadcastText : mockStatePayload.roomBroadcastText,
    });
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({ ok: true, state: mockStatePayload })),
    });
  }
  return Promise.resolve({ status: 200, json: () => Promise.resolve({}), text: () => Promise.resolve("{}") });
};

const documentListeners = {};
const windowListeners = {};
const intervalHandlers = [];
let fakeNowMs = 1700000000000;
const FakeDate = class extends Date {
  static now() { return fakeNowMs; }
};

const documentObj = {
  documentElement: { lang: "en" },
  title: "",
  hidden: false,
  activeElement: null,
  getElementById: getEl,
  createElement: (tag) => makeEl("", tag, false),
  createTextNode: (txt) => ({ textContent: String(txt), children: [] }),
  addEventListener(evt, fn) {
    if (!documentListeners[evt]) documentListeners[evt] = [];
    documentListeners[evt].push(fn);
  },
  dispatch(evt) {
    for (const fn of (documentListeners[evt] || [])) fn({});
  },
  querySelectorAll(selector) {
    const m = /^\[([a-zA-Z0-9_-]+)\]$/.exec(selector);
    if (!m) return [];
    const attrName = m[1];
    return allDomNodes.filter((n) => n.getAttribute(attrName) !== null);
  },
};

const ctx = {
  console,
  Date: FakeDate,
  setTimeout,
  clearTimeout,
  setInterval: (fn, ms) => { intervalHandlers.push({ fn, ms }); return intervalHandlers.length; },
  clearInterval: () => {},
  URLSearchParams,
  fetch: fakeFetch,
  navigator: { language: "en-US", languages: ["en-US"] },
  document: documentObj,
  window: {
    location: { pathname: "/r/1", search: "" },
    localStorage: { getItem: () => null, setItem: () => {} },
    addEventListener(evt, fn) {
      if (!windowListeners[evt]) windowListeners[evt] = [];
      windowListeners[evt].push(fn);
    },
    dispatch(evt) {
      for (const fn of (windowListeners[evt] || [])) fn({});
    },
  },
};
ctx.window.document = documentObj;
vm.createContext(ctx);
vm.runInContext(scriptSrc, ctx);

async function main() {
  await new Promise((r) => setTimeout(r, 30));

  // 1. Hydration of moderation state & roster counts
  assertTrue(getEl("roomShutdownBanner").classList.contains("hidden"), "shutdown banner hidden initially");
  assertTrue(getEl("roomShutdownBadge").classList.contains("hidden"), "shutdown badge hidden initially");
  assertEq(getEl("modGroupControlSelect").value, "staff_only", "hydrated group control");
  assertEq(getEl("modSpawnProtectionSelect").value, "on", "hydrated spawn protection");
  assertEq(getEl("modPanicLockdownSelect").value, "off", "hydrated panic lockdown");
  assertEq(getEl("roomModSeqBadge").textContent, "Mod #2", "hydrated mod seq badge");
  assertEq(getEl("roomModRosterCountBadge").textContent, "Staff 2 \u00b7 VIP 1 \u00b7 Blocked 0", "roster count badge");
  assertEq(getEl("modLastBroadcastBar").textContent, "Last broadcast: Welcome to FurWorld!", "last broadcast bar");

  // 2. Save toggles WITHOUT touching staff/vip textareas -> hashed lists must be OMITTED (preserved)
  getEl("modPanicLockdownSelect").value = "on";
  fetchCalls.length = 0;
  getEl("modSaveBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 30));
  const toggleCall = fetchCalls.find((c) => c.url.endsWith("/api/v1/rooms/0/moderation") && c.method === "POST");
  assertTrue(Boolean(toggleCall), "POST /moderation invoked");
  assertEq(toggleCall.body.roomPanicLockdown, "on", "panic lockdown sent");
  assertEq(toggleCall.body.roomStaff, undefined, "untouched hashed staff omitted");
  assertTrue(!getEl("roomPanicBadge").classList.contains("hidden"), "panic badge visible when on");

  // 3. Edit Staff, VIP, Blocked lists + Broadcast -> POST /moderation
  getEl("modStaffInput").value = "AliceVR\nBobVR\nalicevr";
  getEl("modStaffInput").dispatch("input");
  getEl("modVipInput").value = "DJ_Nova";
  getEl("modVipInput").dispatch("input");
  getEl("modBlockedInput").value = "TrollUser";
  getEl("modBlockedInput").dispatch("input");
  getEl("modBroadcastInput").value = "Headliner in 5 mins!";
  fetchCalls.length = 0;
  getEl("modSaveBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 30));
  const rosterCall = fetchCalls.find((c) => c.url.endsWith("/api/v1/rooms/0/moderation") && c.method === "POST");
  assertEq(JSON.stringify(rosterCall.body.roomStaff), JSON.stringify(["AliceVR", "BobVR"]), "deduped roomStaff");
  assertEq(JSON.stringify(rosterCall.body.roomVipAutoApprove), JSON.stringify(["DJ_Nova"]), "roomVipAutoApprove");
  assertEq(JSON.stringify(rosterCall.body.roomBlockedUsers), JSON.stringify(["TrollUser"]), "roomBlockedUsers");
  assertEq(rosterCall.body.broadcastText, "Headliner in 5 mins!", "broadcastText sent");
  assertEq(getEl("modBroadcastInput").value, "", "broadcast input cleared after send");

  // 4. Broadcast-only button
  getEl("modBroadcastInput").value = "Shoutout to all!";
  fetchCalls.length = 0;
  getEl("modBroadcastBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 30));
  const bCall = fetchCalls.find((c) => c.url.endsWith("/api/v1/rooms/0/moderation") && c.method === "POST");
  assertEq(bCall.body.broadcastText, "Shoutout to all!", "broadcast-only payload");
  assertEq(bCall.body.roomGroupControlMode, undefined, "broadcast-only omits group control");

  // 4b. Dedicated Lobby Push panel sends broadcastText & shows live portal toast
  getEl("roomPushInput").value = "Next DJ set in 2 min!";
  fetchCalls.length = 0;
  getEl("roomPushBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 30));
  const pCall = fetchCalls.find((c) => c.url.endsWith("/api/v1/rooms/0/moderation") && c.method === "POST");
  assertEq(pCall.body.broadcastText, "Next DJ set in 2 min!", "lobby push payload");
  assertEq(getEl("roomPushInput").value, "", "lobby push input cleared after send");
  assertTrue(!getEl("roomPushLastBar").classList.contains("hidden"), "roomPushLastBar visible after push");
  assertTrue(!getEl("portalPushToast").classList.contains("hidden"), "portalPushToast shown on new broadcastSeq");

  // 5. PIN gating
  mockStatePayload = Object.assign({}, mockStatePayload, { pinProtected: true });
  getEl("refreshRoomBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 30));
  assertTrue(!getEl("modPinNote").classList.contains("hidden"), "modPinNote visible when locked");
  assertTrue(getEl("modSaveBtn").disabled, "modSaveBtn disabled without PIN");
  getEl("roomPin").value = "4321";
  getEl("roomPin").dispatch("input");
  assertTrue(getEl("modPinNote").classList.contains("hidden"), "modPinNote hidden after entering 4-digit PIN");
  assertTrue(!getEl("modSaveBtn").disabled, "modSaveBtn enabled with 4-digit PIN");

  // 6. Reset Moderation -> POST /moderation/clear
  fetchCalls.length = 0;
  getEl("modResetBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 30));
  const resetCall = fetchCalls.find((c) => c.url.endsWith("/api/v1/rooms/0/moderation/clear") && c.method === "POST");
  assertTrue(Boolean(resetCall), "POST /moderation/clear invoked");
  assertEq(resetCall.body.pin, "4321", "reset includes PIN");
  assertEq(getEl("modGroupControlSelect").value, "inherit", "group control reset to inherit");

  // 7. Creator Lockdown (roomShutdown: true) -> banner shown, mutating controls disabled, nav kept active
  mockStatePayload = Object.assign({}, mockStatePayload, {
    roomShutdown: true,
    roomShutdownReason: "XSS <script>alert(1)</script> Closed by Admin",
  });
  getEl("refreshRoomBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 30));
  assertTrue(!getEl("roomShutdownBanner").classList.contains("hidden"), "shutdown banner visible");
  assertTrue(!getEl("roomShutdownBadge").classList.contains("hidden"), "shutdown badge visible");
  assertEq(getEl("roomShutdownReasonText").textContent, "XSS <script>alert(1)</script> Closed by Admin", "shutdown reason safe textContent");
  assertTrue(getEl("modSaveBtn").disabled, "modSaveBtn disabled during shutdown");
  assertTrue(getEl("modResetBtn").disabled, "modResetBtn disabled during shutdown");
  assertTrue(getEl("directPlayNowBtn").disabled, "directPlayNowBtn disabled during shutdown");
  assertTrue(getEl("saveHostPolicyBtn").disabled, "saveHostPolicyBtn disabled during shutdown");
  assertTrue(getEl("clearRoomBtn").disabled, "clearRoomBtn disabled during shutdown");
  assertTrue(!getEl("refreshRoomBtn").disabled, "refreshRoomBtn remains enabled during shutdown");
  assertTrue(!getEl("roomNextBtn").disabled, "roomNextBtn remains enabled during shutdown");

  // 8. Language switching updates lockdown & moderation UI
  getEl("langSelect").value = "de";
  getEl("langSelect").dispatch("change");
  assertEq(getEl("roomShutdownBadge").textContent, "GESPERRT", "DE shutdown badge");
  assertEq(getEl("modSaveBtn").textContent, "Moderation speichern", "DE modSaveBtn");

  // 9. Multi-phone live room sync (silent background poll + visibilitychange + draft protection)
  assertTrue(intervalHandlers.length >= 1 && intervalHandlers.some((h) => h.ms === 5000), "5000ms live room poll timer registered");
  const pollEntry = intervalHandlers.find((h) => h.ms === 5000);
  // Protect unsaved studio draft during silent background sync
  getEl("studioEventTitleInput").value = "My Unsaved Live Event";
  getEl("studioEventTitleInput").dispatch("input");

  // Another client queues a second track on the same room
  mockStatePayload = Object.assign({}, mockStatePayload, {
    revision: 6,
    eventTitle: "Server Title Should Not Clobber Draft",
    items: [
      { slot: 0, seq: 1, title: "Test Track", mediaType: "audio", url: "https://example.com/a.mp3" },
      { slot: 1, seq: 2, title: "Peer Phone Track", mediaType: "video", url: "https://example.com/b.mp4" },
    ],
  });

  // Hidden tab skips background polling until visible again
  documentObj.hidden = true;
  fakeNowMs += 6000;
  const fetchesBeforeHidden = fetchCalls.length;
  pollEntry.fn();
  await new Promise((r) => setTimeout(r, 20));
  assertEq(fetchCalls.length, fetchesBeforeHidden, "hidden tab skips background poll");

  // Returning to foreground / visibilitychange triggers immediate silent sync
  documentObj.hidden = false;
  documentObj.dispatch("visibilitychange");
  await new Promise((r) => setTimeout(r, 30));
  assertTrue(fetchCalls.length > fetchesBeforeHidden, "visibilitychange triggers silent poll");
  assertEq(getEl("roomQueueItems").children.length, 2, "second peer track synced automatically into queue DOM");
  assertEq(getEl("studioEventTitleInput").value, "My Unsaved Live Event", "unsaved studio title preserved during silent poll");

  // Identical state on next timer tick avoids redundant DOM clear/rebuild
  fakeNowMs += 6000;
  const queueMarker = { isMarker: true };
  getEl("roomQueueItems").children[0].marker = queueMarker;
  pollEntry.fn();
  await new Promise((r) => setTimeout(r, 30));
  assertTrue(getEl("roomQueueItems").children[0].marker === queueMarker, "identical fingerprint skips DOM rebuild");

  console.log("V280_NODE_VM_OK");
}

main().catch((err) => {
  console.error(err);
  process.exit(9);
});
"""
    harness_file = tmp_path / "v280_harness.js"
    harness_file.write_text(harness, encoding="utf-8")

    proc = subprocess.run(
        [node_bin, str(harness_file), str(js_file), str(desc_file)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc.returncode == 0, f"Node VM test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "V280_NODE_VM_OK" in proc.stdout


def test_v280_cockpit_ui_components_and_i18n_parity() -> None:
    pkg = json.loads((UI_ROOT / "package.json").read_text(encoding="utf-8"))
    assert pkg["dependencies"]["vue"] == "^2.7.16"
    assert pkg["devDependencies"]["vue-template-compiler"] == "^2.7.16"

    roster_vue = (UI_ROOT / "src" / "components" / "ModerationRosterCard.vue").read_text(encoding="utf-8")
    settings_vue = (UI_ROOT / "src" / "views" / "Settings.vue").read_text(encoding="utf-8")
    status_vue = (UI_ROOT / "src" / "views" / "Status.vue").read_text(encoding="utf-8")

    for token in (
        "leadStaff",
        "staff",
        "vipAutoApprove",
        "blockedUsers",
        "matchMode",
        "hashSalt",
        "spawnProtectionDefault",
        "controlBoothStaffOnlyDefault",
        "masterFallbackAllowed",
        "allowLocalPinUnlock",
        "inheritGlobal",
        "worldShutdown",
        "shutdownMessage",
    ):
        assert token in roster_vue, f"ModerationRosterCard.vue missing '{token}'"

    assert "ModerationRosterCard" in settings_vue
    assert "manage-moderation" in settings_vue
    assert "shutdown-profile" in settings_vue
    assert "reopen-profile" in settings_vue

    for token in ("roomShutdown", "roomShutdownReason", "adminRoomStaff", "manage-rooms"):
        assert token in status_vue, f"Status.vue missing '{token}'"
    for action_name in ('"shutdown"', '"reopen"', '"staff"'):
        assert action_name in status_vue, f"Status.vue missing manage-rooms action {action_name}"

    de_json = json.loads((UI_ROOT / "public" / "i18n" / "de" / "translation.json").read_text(encoding="utf-8"))
    en_json = json.loads((UI_ROOT / "public" / "i18n" / "en" / "translation.json").read_text(encoding="utf-8"))
    assert set(de_json.keys()) == set(en_json.keys())
    placeholder_re = re.compile(r"\{[a-zA-Z0-9_]+\}")
    for section in de_json:
        assert set(de_json[section].keys()) == set(en_json[section].keys()), f"Key mismatch in UI i18n section '{section}'"
        for key, val in de_json[section].items():
            assert isinstance(val, str) and val.strip() != ""
            assert isinstance(en_json[section][key], str) and en_json[section][key].strip() != ""
            assert sorted(placeholder_re.findall(val)) == sorted(placeholder_re.findall(en_json[section][key]))
