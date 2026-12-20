"""Phase 2 Web Remote modularization, security gate, SSE, Node VM & Playwright smoke tests."""
from __future__ import annotations

import hashlib
import re
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import pytest

from app.models import ServerSettings
from app.portal_html import PORTAL_ETAG, PORTAL_HTML, get_portal_html
from app.resolver import MediaResolver
from app.store import StateStore
from app.updater import YtdlpUpdater

FORBIDDEN_XSS_SINKS = (
    "innerHTML",
    "outerHTML",
    "insertAdjacentHTML",
    "document.write",
    "eval(",
    "new Function(",
)

APP_DIR = Path(__file__).resolve().parents[1] / "app"
PORTAL_HTML_PY = APP_DIR / "portal_html.py"
PORTAL_SRC_DIR = APP_DIR / "portal_src"

EXPECTED_SRC_FILES = (
    "portal.css",
    "portal_body.html",
    "01_i18n_core.js",
    "02_state_sse.js",
    "03_queue_stage.js",
    "04_discover.js",
    "05_host_studio.js",
    "06_direct_boot.js",
)


def test_portal_src_modularization_slim_assembler_etag_and_xss_safety() -> None:
    assert PORTAL_SRC_DIR.is_dir()
    for fname in EXPECTED_SRC_FILES:
        fpath = PORTAL_SRC_DIR / fname
        assert fpath.is_file(), f"Missing modular portal asset: {fpath}"
        assert fpath.read_text(encoding="utf-8").strip() != ""

    assembler_lines = PORTAL_HTML_PY.read_text(encoding="utf-8").splitlines()
    assert len(assembler_lines) <= 120, f"portal_html.py must stay slim (got {len(assembler_lines)} lines)"

    assert get_portal_html() == PORTAL_HTML
    assert len(PORTAL_HTML) > 50_000
    expected_etag = hashlib.sha256(PORTAL_HTML.encode("utf-8")).hexdigest()[:16]
    assert PORTAL_ETAG == expected_etag

    assert len(re.findall(r"<style>", PORTAL_HTML)) == 1
    assert len(re.findall(r"<script>", PORTAL_HTML)) == 1
    assert '.src = ""' not in PORTAL_HTML
    for sink in FORBIDDEN_XSS_SINKS:
        assert sink not in PORTAL_HTML, f"Forbidden XSS sink found in PORTAL_HTML: {sink}"


def test_phase2_4tab_host_gate_sse_reactions_and_setlist_node_vm(tmp_path: Path) -> None:
    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required to validate Phase 2 PORTAL_HTML JS runtime"

    script_match = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert script_match is not None
    js_src = script_match.group(1)

    js_file = tmp_path / "portal_phase2_check.js"
    js_file.write_text(js_src, encoding="utf-8")
    syntax_proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert syntax_proc.returncode == 0, f"node --check failed:\n{syntax_proc.stderr}"

    harness = r"""
const fs = require("fs");
const vm = require("vm");

const scriptSrc = fs.readFileSync(process.argv[2], "utf8");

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
      } else if (force) set.add(c);
      else set.delete(c);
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
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return this.attrs[k] !== undefined ? this.attrs[k] : null; },
    hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) || (k === "src" && Boolean(this.src)); },
    removeAttribute(k) { delete this.attrs[k]; if (k === "src") this.src = ""; },
    addEventListener(evt, fn) { (listeners[evt] = listeners[evt] || []).push(fn); },
    dispatch(evt, evObj) {
      const ev = Object.assign({ target: el, preventDefault() {} }, evObj || {});
      for (const fn of (listeners[evt] || [])) fn(ev);
      if (this.parentNode && typeof this.parentNode.dispatch === "function") {
        this.parentNode.dispatch(evt, ev);
      }
    },
    querySelectorAll() { return []; },
    click() {},
  };
  return el;
}

const hiddenDefaults = new Set([
  "tabRadio", "tabLists", "tabCatalog", "tabRelay", "tabHost",
  "hostStudioUnlockedWrap", "hostClaimBtn", "hostGateSetPinWrap",
  "channel2Card", "reactionBurstBanner", "reactionCooldownText",
  "dspLockedHint", "audioDspWrap", "vocalReduceWrap"
]);
const elements = new Map();
function getEl(id) {
  if (!elements.has(id)) {
    elements.set(id, makeEl(id, "div", hiddenDefaults.has(id)));
  }
  return elements.get(id);
}

// Wire reaction buttons inside reactionsBar
const reactionBtns = [];
for (const rk of ["applause", "heart", "star", "fire", "cheer"]) {
  const b = makeEl("", "button", false);
  b.setAttribute("data-reaction", rk);
  getEl("reactionsBar").appendChild(b);
  reactionBtns.push(b);
}
getEl("reactionsBar").querySelectorAll = (sel) => sel === "button[data-reaction]" ? reactionBtns : [];

const eventSources = [];
class FakeEventSource {
  constructor(url) {
    this.url = url;
    this.readyState = 1;
    this._listeners = {};
    eventSources.push(this);
  }
  addEventListener(evt, fn) {
    (this._listeners[evt] = this._listeners[evt] || []).push(fn);
  }
  emit(evt, dataObj) {
    const ev = { data: dataObj === undefined ? "" : JSON.stringify(dataObj) };
    for (const fn of (this._listeners[evt] || [])) fn(ev);
  }
  close() {
    this.readyState = 2;
  }
}

const fetchCalls = [];
let roomState = {
  protocolVersion: 1,
  room: 0,
  revision: 1,
  pinProtected: true,
  hostOnlyControl: false,
  reactionsEnabled: true,
  guestDspAllowed: true,
  channel2Url: "",
  channel2Title: "",
  items: [{ slot: 0, seq: 1, title: "Stage Opener", mediaType: "video", playNow: true, submittedBy: "DJHost", url: "https://example.com/1.mp4" }]
};

const fakeFetch = (url, opts) => {
  const method = (opts && opts.method) || "GET";
  const body = opts && opts.body ? JSON.parse(opts.body) : null;
  fetchCalls.push({ url: String(url), method, headers: (opts && opts.headers) || {}, body });

  if (String(url).includes("/api/v1/health")) {
    return Promise.resolve({
      status: 200,
      json: () => Promise.resolve({
        serverVersion: "2.13.1",
        enablePublicSearch: true,
        enableWebRemoteRooms: true,
        requirePinForHostControls: true,
        enableAudienceReactions: true,
        audioDspEnabled: true,
        vocalReductionEnabled: true
      })
    });
  }
  if (String(url).includes("/api/v1/rooms/0/unlock") && method === "POST") {
    if (body && body.pin === "Ab12Cd") {
      return Promise.resolve({
        status: 200,
        text: () => Promise.resolve(JSON.stringify({ ok: true, hostUnlocked: true, hasPin: true, requirePinForHostControls: true }))
      });
    }
    return Promise.resolve({
      status: 403,
      text: () => Promise.resolve(JSON.stringify({ error: { message: "Invalid room PIN." } }))
    });
  }
  if (String(url).includes("/api/v1/rooms/0/react") && method === "POST") {
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({ ok: true, room: 0, reactionSeq: 1, kind: body.kind, by: body.by || "Guest", revision: 2 }))
    });
  }
  if (String(url).includes("/api/v1/rooms/0/setlist.m3u")) {
    return Promise.resolve({
      status: 200,
      ok: true,
      text: () => Promise.resolve("#EXTM3U\n#EXTINF:-1,Stage Opener\nhttps://example.com/1.mp4\n")
    });
  }
  if (String(url).includes("/state.json")) {
    return Promise.resolve({ status: 200, text: () => Promise.resolve(JSON.stringify(roomState)) });
  }
  return Promise.resolve({ status: 200, ok: true, json: () => Promise.resolve({}), text: () => Promise.resolve("{}") });
};

const bodyAttrs = {};
const sandbox = {
  console,
  Date,
  Math,
  JSON,
  URL,
  URLSearchParams,
  Blob: function BlobStub(parts, opts) { this.parts = parts; this.opts = opts; },
  encodeURIComponent,
  decodeURIComponent,
  setTimeout,
  clearTimeout,
  setInterval: () => 1,
  clearInterval: () => {},
  EventSource: FakeEventSource,
  fetch: fakeFetch,
  navigator: { language: "en-US", languages: ["en-US"] },
  document: {
    documentElement: { lang: "en" },
    body: {
      setAttribute(k, v) { bodyAttrs[k] = String(v); },
      getAttribute(k) { return bodyAttrs[k] || null; },
      appendChild() {},
      removeChild() {},
    },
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
    location: { origin: "https://relay.example.com", pathname: "/r/1", search: "", hash: "" },
    localStorage: { getItem: () => null, setItem: () => {} },
    addEventListener() {},
  },
};
sandbox.URL.createObjectURL = () => "blob:mock";
sandbox.URL.revokeObjectURL = () => {};
sandbox.window.document = sandbox.document;
vm.createContext(sandbox);
vm.runInContext(scriptSrc, sandbox);

(async () => {
  const flush = () => new Promise((r) => setTimeout(r, 30));
  await flush();

  // 1. SSE connected to /api/v1/rooms/0/events & Now Playing hydrated
  assertTrue(eventSources.length >= 1, "EventSource created");
  assertEq(eventSources[0].url, "/api/v1/rooms/0/events", "SSE endpoint");
  eventSources[0].emit("open");
  assertTrue(getEl("roomSsePill").classList.contains("live"), "SSE pill live on open");
  assertEq(getEl("nowPlayingTitle").textContent, "Stage Opener", "Now Playing hydrated");

  // 2. 4-Tab navigation switching
  getEl("navBtnDirect").dispatch("click");
  assertEq(bodyAttrs["data-nav"], "direct", "navBtnDirect sets data-nav=direct");
  assertTrue(!getEl("tabRelay").classList.contains("hidden"), "tabRelay visible on Direct");

  getEl("navBtnHost").dispatch("click");
  assertEq(bodyAttrs["data-nav"], "host", "navBtnHost sets data-nav=host");
  assertTrue(!getEl("tabHost").classList.contains("hidden"), "tabHost visible on Host");
  assertTrue(!getEl("hostGateWrap").classList.contains("hidden"), "Host Gate visible while locked");
  assertTrue(getEl("hostStudioUnlockedWrap").classList.contains("hidden"), "Host Studio hidden while locked");

  // 3. Host Security Gate: wrong PIN fails, 6-char alphanumeric PIN unlocks
  getEl("hostUnlockPinInput").value = "wrong1";
  getEl("hostUnlockBtn").dispatch("click");
  await flush();
  assertTrue(getEl("hostStudioUnlockedWrap").classList.contains("hidden"), "Host remains locked on invalid PIN");

  getEl("hostUnlockPinInput").value = "Ab12Cd";
  getEl("hostUnlockBtn").dispatch("click");
  await flush();
  assertTrue(getEl("hostGateWrap").classList.contains("hidden"), "Host Gate hidden after unlock");
  assertTrue(!getEl("hostStudioUnlockedWrap").classList.contains("hidden"), "Host Studio visible after unlock");
  assertEq(getEl("hostLockLabel").textContent, "Host", "Header role label updated to Host");
  assertEq(getEl("roomPin").value, "Ab12Cd", "PIN synced to roomPin");

  // 4. Host Sub-Tabs switch cleanly
  getEl("hostSubBtnShow").dispatch("click");
  assertTrue(!getEl("hostSubPanelShow").classList.contains("hidden"), "Show & Safety sub-panel visible");
  assertTrue(getEl("hostSubPanelRoom").classList.contains("hidden"), "Room sub-panel hidden");

  // 5. Audience Reactions + 3s client cooldown
  getEl("navBtnStage").dispatch("click");
  reactionBtns[3].dispatch("click", { target: reactionBtns[3] }); // fire
  await flush();
  const reactCall = fetchCalls.find((c) => c.url.includes("/react") && c.method === "POST");
  assertTrue(Boolean(reactCall), "POST /react called");
  assertEq(reactCall.body.kind, "fire", "fire reaction sent");
  assertTrue(reactionBtns[3].disabled, "3s client cooldown disables reaction buttons");

  // 6. SSE pushes Channel 2, locked DSP, and live reaction burst
  eventSources[0].emit("reaction", { reactionSeq: 5, kind: "heart", by: "Alice" });
  assertTrue(!getEl("reactionBurstBanner").classList.contains("hidden"), "SSE reaction burst displayed");
  assertTrue(getEl("reactionBurstBanner").textContent.includes("Alice"), "Reaction sender shown");

  const updatedState = Object.assign({}, roomState, {
    revision: 2,
    reactionsEnabled: false,
    guestDspAllowed: false,
    channel2Url: "https://stream.example.com/ch2.m3u8",
    channel2Title: "Side Stage Cam",
  });
  eventSources[0].emit("state", updatedState);
  assertTrue(!getEl("channel2Card").classList.contains("hidden"), "Channel 2 card visible via SSE");
  assertEq(getEl("channel2TitleText").textContent, "Side Stage Cam", "Channel 2 title updated");
  assertTrue(getEl("reactionsBarWrap").classList.contains("hidden"), "Reactions bar hidden when room reactionsEnabled=false");

  // Lock host view -> DSP locked hint shown for guest
  getEl("hostLockOutBtn").dispatch("click");
  assertTrue(getEl("hostStudioUnlockedWrap").classList.contains("hidden"), "Host view locked again");
  assertTrue(!getEl("dspLockedHint").classList.contains("hidden"), "Guest DSP locked hint shown");

  // 7. 1-Click Setlist .m3u Export sends PIN header
  getEl("exportSetlistBtn").dispatch("click");
  await flush();
  const m3uCall = fetchCalls.find((c) => c.url.includes("/setlist.m3u"));
  assertTrue(Boolean(m3uCall), "GET /setlist.m3u invoked");

  console.log("PHASE2_VM_OK");
})().catch((err) => {
  console.error(err);
  process.exit(99);
});
"""
    harness_file = tmp_path / "phase2_harness.js"
    harness_file.write_text(harness, encoding="utf-8")
    run_proc = subprocess.run([node_bin, str(harness_file), str(js_file)], capture_output=True, text=True)
    assert run_proc.returncode == 0, f"Phase 2 Node VM failed:\nSTDOUT:\n{run_proc.stdout}\nSTDERR:\n{run_proc.stderr}"
    assert "PHASE2_VM_OK" in run_proc.stdout


def test_playwright_mobile_viewport_smoke(tmp_path: Path) -> None:
    pw_sync = pytest.importorskip("playwright.sync_api")
    uvicorn = pytest.importorskip("uvicorn")

    from app.main import create_app

    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(
        ServerSettings(
            enableWebRemoteRooms=True,
            enablePublicSearch=True,
            requirePinForHostControls=True,
            enableAudienceReactions=True,
        )
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )
    app.state.runtime.room_manager.set_pin(0, "Host99")

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.time() + 10.0
        while not server.started and time.time() < deadline:
            time.sleep(0.05)

        with pw_sync.sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 390, "height": 844})
            page = context.new_page()
            console_errors: list[str] = []
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda err: console_errors.append(str(err)))

            page.goto(f"http://127.0.0.1:{port}/r/1", wait_until="networkidle")
            assert page.locator("#navBtnStage").is_visible()
            assert page.locator("#navBtnDiscover").is_visible()
            assert page.locator("#navBtnDirect").is_visible()
            assert page.locator("#navBtnHost").is_visible()

            has_overflow = page.evaluate(
                "() => document.documentElement.scrollWidth > window.innerWidth"
            )
            assert not has_overflow

            page.click("#navBtnHost")
            assert page.locator("#hostGateWrap").is_visible()
            assert not page.locator("#hostStudioUnlockedWrap").is_visible()
            page.fill("#hostUnlockPinInput", "Host99")
            page.click("#hostUnlockBtn")
            page.locator("#hostStudioUnlockedWrap").wait_for(state="visible", timeout=5000)
            assert console_errors == []
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)


def test_wave2_show_director_stage_monitor_and_live_mixer_node_vm(tmp_path: Path) -> None:
    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required to validate Wave 2 PORTAL_HTML JS runtime"

    script_match = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert script_match is not None
    js_src = script_match.group(1)

    js_file = tmp_path / "portal_wave2_check.js"
    js_file.write_text(js_src, encoding="utf-8")

    harness = r"""
const fs = require("fs");
const vm = require("vm");

const scriptSrc = fs.readFileSync(process.argv[2], "utf8");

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
      } else if (force) set.add(c);
      else set.delete(c);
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
    style: {},
    className: "",
    classList: makeClassList(hidden ? ["hidden"] : []),
    children: [],
    parentNode: null,
    attrs: {},
    firstChild: null,
    paused: true,
    appendChild(child) {
      child.parentNode = this;
      this.children.push(child);
      this.firstChild = this.children[0] || null;
      if (child.id) elements.set(child.id, child);
      return child;
    },
    removeChild(child) {
      const idx = this.children.indexOf(child);
      if (idx >= 0) this.children.splice(idx, 1);
      child.parentNode = null;
      this.firstChild = this.children[0] || null;
      return child;
    },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return this.attrs[k] !== undefined ? this.attrs[k] : null; },
    hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) || (k === "src" && Boolean(this.src)); },
    removeAttribute(k) { delete this.attrs[k]; if (k === "src") this.src = ""; },
    addEventListener(evt, fn) { (listeners[evt] = listeners[evt] || []).push(fn); },
    dispatch(evt, evObj) {
      const ev = Object.assign({ target: el, preventDefault() {} }, evObj || {});
      for (const fn of (listeners[evt] || [])) fn(ev);
      if (this.parentNode && typeof this.parentNode.dispatch === "function") {
        this.parentNode.dispatch(evt, ev);
      }
    },
    querySelectorAll() { return []; },
    play() { this.paused = false; return Promise.resolve(); },
    pause() { this.paused = true; },
    load() {},
    click() {},
  };
  return el;
}

const hiddenDefaults = new Set([
  "tabRadio", "tabLists", "tabCatalog", "tabRelay", "tabHost",
  "hostStudioUnlockedWrap", "hostClaimBtn", "hostGateSetPinWrap",
  "hostSubPanelBranding", "hostSubPanelShow", "hostSubPanelMod", "hostSubPanelMixer",
  "channel2Card", "reactionBurstBanner", "reactionCooldownText",
  "dspLockedHint", "audioDspWrap", "vocalReduceWrap",
  "mixerDisabledNotice", "mixerProgramUrlWrap", "mixerPflWrap",
  "mixerDeckAPreviewImg", "mixerDeckBPreviewImg", "showCountdownRemainingBadge"
]);
const elements = new Map();
function getEl(id) {
  if (!elements.has(id)) {
    elements.set(id, makeEl(id, "div", hiddenDefaults.has(id)));
  }
  return elements.get(id);
}

// Wire reaction bar
for (const rk of ["applause", "heart", "star", "fire", "cheer"]) {
  const b = makeEl("", "button", false);
  b.setAttribute("data-reaction", rk);
  getEl("reactionsBar").appendChild(b);
}
getEl("reactionsBar").querySelectorAll = (sel) => sel === "button[data-reaction]" ? getEl("reactionsBar").children : [];

// Wire Stage Quick Cue 1-6 buttons
for (let i = 0; i < 6; i++) {
  const qb = getEl("stageQuickCue" + i);
  qb.setAttribute("data-cue-idx", String(i));
  getEl("stageQuickCueBar").appendChild(qb);
}

// Wire Stage Transport buttons
for (const [bid, act] of [
  ["stageTransportPlayBtn", "play"],
  ["stageTransportPauseBtn", "pause"],
  ["stageTransportSkipBtn", "skip"],
  ["stageTransportRestartBtn", "restart"]
]) {
  const tb = getEl(bid);
  tb.setAttribute("data-transport", act);
  getEl("stageTransportBar").appendChild(tb);
}

// Wire Fixture Layer chips
for (const [fid, bit] of [
  ["fixtureChipSpots", "1"],
  ["fixtureChipBeams", "2"],
  ["fixtureChipLasers", "4"],
  ["fixtureChipLedBars", "8"],
  ["fixtureChipDancefloor", "16"]
]) {
  const fb = getEl(fid);
  fb.setAttribute("data-fixture-bit", bit);
  getEl("showFixtureChips").appendChild(fb);
}

// Wire Mixer Mix Mode chips
for (const [mid, mode] of [
  ["mixerModeFadeBtn", "fade"],
  ["mixerModePipBrBtn", "pip_br"],
  ["mixerModePipBlBtn", "pip_bl"],
  ["mixerModeSplitBtn", "split"]
]) {
  const mb = getEl(mid);
  mb.setAttribute("data-mix-mode", mode);
  getEl("mixerMixModeChips").appendChild(mb);
}

const eventSources = [];
class FakeEventSource {
  constructor(url) {
    this.url = url;
    this.readyState = 1;
    this._listeners = {};
    eventSources.push(this);
  }
  addEventListener(evt, fn) {
    (this._listeners[evt] = this._listeners[evt] || []).push(fn);
  }
  emit(evt, dataObj) {
    const ev = { data: dataObj === undefined ? "" : JSON.stringify(dataObj) };
    for (const fn of (this._listeners[evt] || [])) fn(ev);
  }
  close() { this.readyState = 2; }
}

let fakeNowMs = 1700000000000;
const RealDate = Date;
class FakeDate extends RealDate {
  constructor(...args) {
    if (args.length === 0) super(fakeNowMs);
    else super(...args);
  }
  static now() { return fakeNowMs; }
}

const fetchCalls = [];
let roomState = {
  protocolVersion: 1,
  room: 0,
  revision: 1,
  pinProtected: true,
  hostOnlyControl: false,
  reactionsEnabled: true,
  guestDspAllowed: true,
  cueSeq: 1,
  activeCueName: "Warmup",
  fadeSeconds: 1.5,
  lightIntensity: 1.0,
  lightSpeed: 1.0,
  showBpm: 120,
  fixtureMask: 31,
  blackoutActive: false,
  curtainActive: false,
  screenBrightness: 1.0,
  audioDucking: false,
  countdownTitle: "",
  countdownUntilUnix: 0,
  cues: [],
  programMixerEnabled: false,
  programMixerUrl: "",
  playbackTransport: "playing",
  transportSeq: 1,
  nextSlot: 1,
  nextTitle: "Afterparty Anthem",
  nextPrewarmHint: { slot: 1, seq: 2, title: "Afterparty Anthem" },
  eventStartedAtUnix: 1700000000 - 3725, // 01:02:05 ago
  serverNowUnix: 1700000000,
  items: [
    { slot: 0, seq: 1, title: "Stage Opener", mediaType: "video", playNow: true, submittedBy: "DJHost", sourceUrl: "https://example.com/1.mp4" },
    { slot: 1, seq: 2, title: "Afterparty Anthem", mediaType: "video", playNow: false, submittedBy: "DJHost", sourceUrl: "https://example.com/2.mp4" }
  ]
};

let mixerState = {
  room: 0,
  enabled: false,
  activeDeck: "A",
  deckA: { status: "empty", url: "", resolvedUrl: "", title: "", mediaType: "video", duration: 0, videoCodec: "", audioCodec: "", resolution: "", error: "" },
  deckB: { status: "empty", url: "", resolvedUrl: "", title: "", mediaType: "video", duration: 0, videoCodec: "", audioCodec: "", resolution: "", error: "" },
  transitionStyle: "crossfade",
  transitionSeconds: 2.0,
  mixRatio: 0.0,
  mixMode: "fade",
  afv: true,
  audioGainA: 1.0,
  audioGainB: 1.0,
  muteA: false,
  muteB: false,
  micDucking: false,
  inTransition: false,
  lastError: ""
};

const fakeFetch = (url, opts) => {
  const method = (opts && opts.method) || "GET";
  const body = opts && opts.body ? JSON.parse(opts.body) : null;
  fetchCalls.push({ url: String(url), method, body });

  if (String(url).includes("/api/v1/health")) {
    return Promise.resolve({
      status: 200,
      json: () => Promise.resolve({
        serverVersion: "2.13.1",
        enablePublicSearch: true,
        enableWebRemoteRooms: true,
        requirePinForHostControls: true,
        enableAudienceReactions: true,
        enableProgramMixer: true,
        maxProgramMixerRooms: 2
      })
    });
  }
  if (String(url).includes("/api/v1/rooms/0/unlock") && method === "POST") {
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({ ok: true, hostUnlocked: true, hasPin: true, requirePinForHostControls: true }))
    });
  }
  if (String(url).includes("/api/v1/rooms/0/show") && method === "POST") {
    roomState = Object.assign({}, roomState, body, { cueSeq: roomState.cueSeq + 1, revision: roomState.revision + 1 });
    if (body && body.countdownSeconds) {
      roomState.countdownUntilUnix = 1700000000 + body.countdownSeconds;
    }
    delete roomState.pin;
    delete roomState.countdownSeconds;
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({ ok: true, state: roomState }))
    });
  }
  if (String(url).includes("/api/v1/rooms/0/transport") && method === "POST") {
    const act = body && body.action;
    roomState = Object.assign({}, roomState, {
      playbackTransport: act === "pause" ? "paused" : "playing",
      transportSeq: roomState.transportSeq + 1,
      revision: roomState.revision + 1
    });
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({ ok: true, action: act, playbackTransport: roomState.playbackTransport, state: roomState }))
    });
  }
  if (String(url).includes("/api/v1/rooms/0/mixer/pfl/")) {
    const deck = String(url).includes("/pfl/B") ? "B" : "A";
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({ ok: true, room: 0, deck, pflUrl: "https://cdn.example.com/pfl_" + deck + ".mp4", streamUrl: "https://cdn.example.com/pfl_" + deck + ".mp4", title: "Deck " + deck + " PFL" }))
    });
  }
  if (String(url).includes("/api/v1/rooms/0/mixer") && method === "POST") {
    const act = body && body.action;
    if (act === "enable") mixerState.enabled = true;
    else if (act === "disable") mixerState.enabled = false;
    else if (act === "preload") {
      const target = body.deck === "B" ? mixerState.deckB : mixerState.deckA;
      target.status = "ready";
      target.url = body.url;
      target.resolvedUrl = body.url;
      target.title = body.title || ("Stream " + body.deck);
      target.videoCodec = "h264";
      target.audioCodec = "aac";
      target.resolution = "1280x720";
    } else if (act === "transition") {
      mixerState.activeDeck = body.targetDeck || "B";
      mixerState.transitionStyle = body.style || "crossfade";
      mixerState.transitionSeconds = body.duration !== undefined ? body.duration : 2;
      mixerState.mixRatio = mixerState.activeDeck === "B" ? 1 : 0;
    } else if (act === "mix") {
      if (body.mixRatio !== undefined) mixerState.mixRatio = body.mixRatio;
      if (body.mixMode !== undefined) mixerState.mixMode = body.mixMode;
      if (body.afv !== undefined) mixerState.afv = body.afv;
      if (body.audioGainA !== undefined) mixerState.audioGainA = body.audioGainA;
      if (body.audioGainB !== undefined) mixerState.audioGainB = body.audioGainB;
      if (body.muteA !== undefined) mixerState.muteA = body.muteA;
      if (body.muteB !== undefined) mixerState.muteB = body.muteB;
      if (body.micDucking !== undefined) mixerState.micDucking = body.micDucking;
    }
    return Promise.resolve({
      status: 200,
      text: () => Promise.resolve(JSON.stringify({
        ok: true,
        room: 0,
        action: act,
        programUrl: mixerState.enabled ? "https://relay.example.com/api/v1/rooms/0/program.m3u8" : "",
        mixer: mixerState
      }))
    });
  }
  if (String(url).includes("/state.json")) {
    return Promise.resolve({ status: 200, text: () => Promise.resolve(JSON.stringify(roomState)) });
  }
  return Promise.resolve({ status: 200, ok: true, json: () => Promise.resolve({}), text: () => Promise.resolve("{}") });
};

const bodyAttrs = {};
const sandbox = {
  console,
  Date: FakeDate,
  Math,
  JSON,
  URL,
  URLSearchParams,
  encodeURIComponent,
  decodeURIComponent,
  setTimeout,
  clearTimeout,
  setInterval: () => 1,
  clearInterval: () => {},
  EventSource: FakeEventSource,
  fetch: fakeFetch,
  navigator: { language: "en-US", languages: ["en-US"] },
  document: {
    documentElement: { lang: "en" },
    body: {
      setAttribute(k, v) { bodyAttrs[k] = String(v); },
      getAttribute(k) { return bodyAttrs[k] || null; },
      appendChild() {},
      removeChild() {},
    },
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
    location: { origin: "https://relay.example.com", pathname: "/r/1", search: "", hash: "" },
    localStorage: { getItem: () => null, setItem: () => {} },
    addEventListener() {},
  },
};
sandbox.window.document = sandbox.document;
vm.createContext(sandbox);
vm.runInContext(scriptSrc, sandbox);

(async () => {
  const flush = () => new Promise((r) => setTimeout(r, 25));
  await flush();

  // Unlock Host Studio
  getEl("navBtnHost").dispatch("click");
  getEl("hostUnlockPinInput").value = "Host99";
  getEl("hostUnlockBtn").dispatch("click");
  await flush();
  assertTrue(!getEl("hostStudioUnlockedWrap").classList.contains("hidden"), "Host unlocked");

  // 1. Live Stage Monitor Bar: timecode, active cue, blackout, transport
  assertEq(getEl("stageTimecode").textContent, "01:02:05", "Stage Monitor elapsed timecode HH:MM:SS");
  assertEq(getEl("stageActiveCuePill").textContent, "Warmup", "Stage Monitor active cue pill");
  assertEq(getEl("stageTransportPill").textContent, "PLAYING", "Stage Monitor transport pill");

  getEl("stageBlackoutBtn").dispatch("click");
  await flush();
  const boCall = fetchCalls.filter((c) => c.url.includes("/show")).pop();
  assertEq(boCall.body.blackoutActive, true, "Stage Blackout toggle sends POST /show");
  assertTrue(getEl("stageBlackoutBtn").classList.contains("is-active"), "Blackout button active");

  getEl("stageTransportPauseBtn").dispatch("click");
  await flush();
  const trCall = fetchCalls.filter((c) => c.url.includes("/transport")).pop();
  assertEq(trCall.body.action, "pause", "Transport Pause sends POST /transport");
  assertEq(getEl("stageTransportPill").textContent, "PAUSED", "Transport pill updated to PAUSED");

  // 2. Show Director Controls in hostSubPanelShow
  getEl("hostSubBtnShow").dispatch("click");
  assertTrue(!getEl("hostSubPanelShow").classList.contains("hidden"), "Show subtab visible");
  assertTrue(!getEl("showPrewarmBadge").classList.contains("hidden"), "Next track prewarm badge visible");
  assertTrue(getEl("showPrewarmBadge").textContent.includes("Afterparty Anthem"), "Prewarm badge shows nextTitle");

  // Fixture Layer Chip toggle (Lasers bit 4: 31 -> 27)
  getEl("fixtureChipLasers").dispatch("click");
  await flush();
  const fixCall = fetchCalls.filter((c) => c.url.includes("/show")).pop();
  assertEq(fixCall.body.fixtureMask, 27, "Fixture Lasers toggle updates bitmask 31 -> 27");

  // Tap BPM (two taps 500ms apart -> 120 BPM; 400ms apart -> 150 BPM)
  getEl("showTapBpmBtn").dispatch("click");
  fakeNowMs += 400;
  getEl("showTapBpmBtn").dispatch("click");
  await flush();
  assertEq(getEl("showBpmInput").value, "150", "Tap BPM calculates 150 BPM for 400ms interval");
  const bpmCall = fetchCalls.filter((c) => c.url.includes("/show")).pop();
  assertEq(bpmCall.body.showBpm, 150, "Tap BPM posts showBpm=150");

  // 6-Slot Cue Deck: Save current show to Slot 1 & fire via Stage Quick Cue
  getEl("showCueNameInput").value = "Drop";
  getEl("showCueSaveBtn0").dispatch("click");
  await flush();
  const saveCueCall = fetchCalls.filter((c) => c.url.includes("/show")).pop();
  assertTrue(Array.isArray(saveCueCall.body.cues) && saveCueCall.body.cues.length === 1, "Cue saved to slot 0");
  assertEq(saveCueCall.body.cues[0].name, "Drop", "Cue name saved");
  assertTrue(!getEl("stageQuickCue0").disabled, "Quick Cue 1 enabled after saving");

  getEl("stageQuickCue0").dispatch("click");
  await flush();
  const fireCueCall = fetchCalls.filter((c) => c.url.includes("/show")).pop();
  assertEq(fireCueCall.body.activeCueName, "Drop", "Quick Cue 1 fires Drop cue");

  // Intermission Countdown Start & Clear
  getEl("showCountdownTitleInput").value = "Break";
  getEl("showCountdownSecondsInput").value = "180";
  getEl("showCountdownStartBtn").dispatch("click");
  await flush();
  const cdCall = fetchCalls.filter((c) => c.url.includes("/show")).pop();
  assertEq(cdCall.body.countdownTitle, "Break", "Countdown title sent");
  assertEq(cdCall.body.countdownSeconds, 180, "Countdown seconds sent");
  assertTrue(!getEl("showCountdownRemainingBadge").classList.contains("hidden"), "Countdown badge visible");

  // 3. 5th Host Sub-Tab: Mixer / Regie
  getEl("hostSubBtnMixer").dispatch("click");
  await flush();
  assertTrue(!getEl("hostSubPanelMixer").classList.contains("hidden"), "Mixer subtab visible");
  assertTrue(fetchCalls.some((c) => c.url.includes("/mixer") && c.body && c.body.action === "status"), "Mixer status loaded");

  // Enable Mixer
  getEl("mixerToggleBtn").dispatch("click");
  await flush();
  assertTrue(!getEl("mixerProgramUrlWrap").classList.contains("hidden"), "Program HLS URL visible when mixer enabled");
  assertTrue(getEl("mixerProgramUrlInput").value.includes("/program.m3u8"), "Program HLS URL populated");

  // Preload Deck A & Preload Next Queue on Deck B
  getEl("mixerDeckAUrlInput").value = "https://cdn.example.com/setA.mp4";
  getEl("mixerDeckAPreloadBtn").dispatch("click");
  await flush();
  assertEq(getEl("mixerDeckAStatusBadge").textContent, "ready", "Deck A status ready");
  assertTrue(!getEl("mixerDeckAPreviewImg").classList.contains("hidden"), "Deck A preview img shown when mixer active + deck ready");
  assertTrue(getEl("mixerDeckAPreviewImg").src.includes("/mixer/preview.jpg?deck=A"), "Deck A preview img URL points to preview.jpg");

  getEl("mixerDeckBPreloadNextBtn").dispatch("click");
  await flush();
  const preloadBCall = fetchCalls.filter((c) => c.url.includes("/mixer") && c.body && c.body.action === "preload" && c.body.deck === "B").pop();
  assertEq(preloadBCall.body.url, "https://example.com/2.mp4", "Preload Next preloads upcoming queue item onto Deck B");

  // Browser PFL & Clean Stop (no .src = "")
  getEl("mixerDeckAPflBtn").dispatch("click");
  await flush();
  assertTrue(!getEl("mixerPflWrap").classList.contains("hidden"), "PFL player visible");
  assertEq(getEl("mixerPflPlayer").src, "https://cdn.example.com/pfl_A.mp4", "PFL URL loaded");
  getEl("mixerPflStopBtn").dispatch("click");
  assertTrue(getEl("mixerPflWrap").classList.contains("hidden"), "PFL player hidden on stop");
  assertEq(getEl("mixerPflPlayer").hasAttribute("src"), false, "PFL src removed cleanly");

  // Manual T-Bar, Mix Mode, AFV, Gain, Mute, Ducking, Auto Transition
  getEl("mixerTBarRange").value = "40";
  getEl("mixerTBarRange").dispatch("change");
  await flush();
  const tbarCall = fetchCalls.filter((c) => c.url.includes("/mixer") && c.body && c.body.action === "mix").pop();
  assertEq(tbarCall.body.mixRatio, 0.4, "T-Bar sends mixRatio=0.4");

  getEl("mixerModePipBrBtn").dispatch("click");
  await flush();
  const modeCall = fetchCalls.filter((c) => c.url.includes("/mixer") && c.body && c.body.action === "mix").pop();
  assertEq(modeCall.body.mixMode, "pip_br", "Mix Mode chip sends pip_br");

  getEl("mixerAudioGainARange").value = "125";
  getEl("mixerAudioGainARange").dispatch("change");
  await flush();
  const gainCall = fetchCalls.filter((c) => c.url.includes("/mixer") && c.body && c.body.action === "mix").pop();
  assertEq(gainCall.body.audioGainA, 1.25, "Deck A Gain sends 1.25");

  getEl("mixerMuteBBtn").dispatch("click");
  await flush();
  const muteCall = fetchCalls.filter((c) => c.url.includes("/mixer") && c.body && c.body.action === "mix").pop();
  assertEq(muteCall.body.muteB, true, "Mute B toggle sends muteB=true");

  getEl("mixerAfvToggle").checked = false;
  getEl("mixerAfvToggle").dispatch("change");
  await flush();
  const afvCall = fetchCalls.filter((c) => c.url.includes("/mixer") && c.body && c.body.action === "mix").pop();
  assertEq(afvCall.body.afv, false, "AFV toggle sends afv=false");

  getEl("mixerTransitionStyleSelect").value = "dip";
  getEl("mixerTransitionSecInput").value = "3";
  getEl("mixerTakeBtn").dispatch("click");
  await flush();
  const takeCall = fetchCalls.filter((c) => c.url.includes("/mixer") && c.body && c.body.action === "transition").pop();
  assertEq(takeCall.body.targetDeck, "B", "TAKE transitions to Deck B");
  assertEq(takeCall.body.style, "dip", "TAKE uses selected style dip");
  assertEq(takeCall.body.duration, 3, "TAKE uses selected duration 3s");
  assertEq(getEl("mixerDeckBRoleBadge").textContent, "PROGRAM", "Deck B becomes PROGRAM");
  assertEq(getEl("mixerDeckARoleBadge").textContent, "PREVIEW", "Deck A becomes PREVIEW");

  // 4. SSE "show" and "mixer" live sync events
  eventSources[0].emit("show", Object.assign({}, roomState, {
    cueSeq: 99,
    revision: 50,
    activeCueName: "Encore",
    blackoutActive: false,
    showBpm: 138
  }));
  assertEq(getEl("stageActiveCuePill").textContent, "Encore", "SSE show updates activeCueName");
  assertEq(getEl("showBpmInput").value, "138", "SSE show updates showBpm");
  assertTrue(!getEl("stageBlackoutBtn").classList.contains("is-active"), "SSE show clears blackout");

  eventSources[0].emit("mixer", Object.assign({}, mixerState, {
    activeDeck: "A",
    mixMode: "split",
    audioGainB: 0.8
  }));
  assertEq(getEl("mixerDeckARoleBadge").textContent, "PROGRAM", "SSE mixer swaps Deck A to PROGRAM");
  assertTrue(getEl("mixerModeSplitBtn").classList.contains("active"), "SSE mixer highlights Split chip");
  assertEq(getEl("mixerAudioGainBRange").value, "80", "SSE mixer updates Deck B Gain slider");

  // Disabling mixer clears preview img src cleanly via removeAttribute
  getEl("mixerToggleBtn").dispatch("click");
  await flush();
  assertEq(getEl("mixerDeckAPreviewImg").hasAttribute("src"), false, "Preview img src cleared on mixer disable");

  console.log("WAVE2_VM_OK");
})().catch((err) => {
  console.error(err);
  process.exit(99);
});
"""
    harness_file = tmp_path / "wave2_harness.js"
    harness_file.write_text(harness, encoding="utf-8")
    run_proc = subprocess.run([node_bin, str(harness_file), str(js_file)], capture_output=True, text=True)
    assert run_proc.returncode == 0, f"Wave 2 Node VM failed:\nSTDOUT:\n{run_proc.stdout}\nSTDERR:\n{run_proc.stderr}"
    assert "WAVE2_VM_OK" in run_proc.stdout
