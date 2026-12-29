"""Comprehensive regression tests for Server Room PIN and In-World World PIN protection."""
from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.main import create_app
from app.models import ServerSettings
from app.portal_html import PORTAL_HTML
from app.resolver import MediaResolver
from app.rooms import compute_room_pin_tag
from app.store import StateStore
from app.updater import YtdlpUpdater

# Minimal 1x1 JPEG for branding upload tests
_TINY_JPEG_B64 = base64.b64encode(
    bytes.fromhex(
        "ffd8ffe000104a46494600010100000100010000ffdb004300030202020202030202020303030304"
        "060404040404080606050609080a0a090809090a0c0f0c0a0b0e0b09090d110d0e0f101011100a0c"
        "12131210130f101010ffc0000b080001000101011100ffc400140001000000000000000000000000"
        "00000009ffc40014100100000000000000000000000000000000ffda0008010100003f00d2cf20ffd9"
    )
).decode("ascii")


def _make_app(tmp_path: Path, *, settings: ServerSettings | None = None):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    if settings is not None:
        store.save_settings(settings)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, resolve_dns=False)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
        http_client=httpx.AsyncClient(
            transport=httpx.MockTransport(lambda req: httpx.Response(404))
        ),
    )
    app.state.runtime.room_enqueue_limiter.max_requests = 200
    app.state.runtime.room_pin_fail_limiter.max_requests = 500
    app.state.runtime.room_branding_upload_limiter.max_requests = 100
    return app


def test_inworld_world_pin_signs_all_subsystems_without_server_pin_v1_and_v2(
    tmp_path: Path,
) -> None:
    """When only In-World World PIN is active (room.pin == ''), ALL 8 subsystems must emit valid pinTags."""
    app = _make_app(tmp_path)
    world_pin = "4821"
    room = 4

    with TestClient(app, client=("10.44.0.10", 42000)) as client:
        # 1. Queue enqueue (pinTag)
        r_enq = client.post(
            f"/api/v1/rooms/{room}/enqueue",
            json={
                "url": "https://cdn.example.org/track1.mp4",
                "title": "World PIN Track",
                "duration": 180.0,
                "pin": world_pin,
                "playNow": True,
            },
        )
        assert r_enq.status_code == 201
        seq1 = r_enq.json()["seq"]
        assert r_enq.json()["item"]["pinTag"] == compute_room_pin_tag(room, seq1, world_pin)

        # 2. Display controls (displayPinTag)
        r_disp = client.post(
            f"/api/v1/rooms/{room}/meta",
            json={
                "visualizerMode": "plasma",
                "lightshowPreset": "rave",
                "repeatQueue": True,
                "pin": world_pin,
            },
        )
        assert r_disp.status_code == 200
        disp_seq = r_disp.json()["displaySeq"]
        assert disp_seq == 1
        assert r_disp.json()["displayPinTag"] == compute_room_pin_tag(room, disp_seq, world_pin)

        # 3. Show-Design controls (cuePinTag)
        r_show = client.post(
            f"/api/v1/rooms/{room}/show",
            json={
                "blackoutActive": True,
                "curtainActive": True,
                "screenBrightness": 0.4,
                "pin": world_pin,
            },
        )
        assert r_show.status_code == 200
        cue_seq = r_show.json()["cueSeq"]
        assert cue_seq == 1
        assert r_show.json()["cuePinTag"] == compute_room_pin_tag(room, cue_seq, world_pin)

        # 4. Transport controls (transportPinTag)
        r_tr = client.post(
            f"/api/v1/rooms/{room}/transport",
            json={"action": "pause", "pin": world_pin},
        )
        assert r_tr.status_code == 200
        tr_seq = r_tr.json()["transportSeq"]
        assert tr_seq == 1
        assert r_tr.json()["transportPinTag"] == compute_room_pin_tag(room, tr_seq, world_pin)

        # 5. Room Moderation (moderationPinTag) & Clear
        r_mod = client.post(
            f"/api/v1/rooms/{room}/moderation",
            json={"roomPanicLockdown": "on", "broadcastText": "Lockdown", "pin": world_pin},
        )
        assert r_mod.status_code == 200
        mod_seq = r_mod.json()["moderationSeq"]
        assert mod_seq == 1
        assert r_mod.json()["moderationPinTag"] == compute_room_pin_tag(room, mod_seq, world_pin)

        r_mod_clr = client.post(
            f"/api/v1/rooms/{room}/moderation/clear",
            headers={"X-VRVideo-Room-Pin": world_pin},
        )
        assert r_mod_clr.status_code == 200
        mod_seq2 = r_mod_clr.json()["moderationSeq"]
        assert mod_seq2 == 2
        assert r_mod_clr.json()["moderationPinTag"] == compute_room_pin_tag(
            room, mod_seq2, world_pin
        )

        # 6. Branding upload & Brand-Drop (brandingPinTag)
        r_br = client.post(
            f"/api/v1/rooms/{room}/branding",
            json={"imageBase64": _TINY_JPEG_B64, "pin": world_pin},
        )
        assert r_br.status_code == 200
        br_seq = r_br.json()["brandingSeq"]
        assert br_seq >= 1
        assert r_br.json()["state"]["brandingPinTag"] == compute_room_pin_tag(
            room, br_seq, world_pin
        )

        # 7. Audience Reaction (reactionPinTag)
        r_rx = client.post(
            f"/api/v1/rooms/{room}/react",
            json={"kind": "fire", "by": "Host", "pin": world_pin},
        )
        assert r_rx.status_code == 200
        rx_seq = r_rx.json()["reactionSeq"]
        assert rx_seq == 1

        # 8. Advance with repeatQueue=True preserves valid World PIN pinTag on re-queued item
        r_adv = client.post(
            f"/api/v1/rooms/{room}/advance",
            json={"pin": world_pin},
        )
        assert r_adv.status_code == 200
        assert r_adv.json()["repeated"] is True
        requeued_item = r_adv.json()["state"]["items"][-1]
        assert requeued_item["pinTag"] == compute_room_pin_tag(
            room, requeued_item["seq"], world_pin
        )

        # Verify BOTH v1 state.json AND v2 a.json carry ALL exact tags and NEVER leak raw PIN
        st_v1 = client.get(f"/api/v1/rooms/{room}/state.json?peek=1").json()
        assert st_v1["pinProtected"] is False
        assert st_v1["displayPinTag"] == compute_room_pin_tag(room, st_v1["displaySeq"], world_pin)
        assert st_v1["cuePinTag"] == compute_room_pin_tag(room, st_v1["cueSeq"], world_pin)
        assert st_v1["transportPinTag"] == compute_room_pin_tag(
            room, st_v1["transportSeq"], world_pin
        )
        assert st_v1["moderationPinTag"] == compute_room_pin_tag(
            room, st_v1["moderationSeq"], world_pin
        )
        assert st_v1["brandingPinTag"] == compute_room_pin_tag(
            room, st_v1["brandingSeq"], world_pin
        )
        assert st_v1["reactionPinTag"] == compute_room_pin_tag(
            room, st_v1["reactionSeq"], world_pin
        )
        assert world_pin not in json.dumps(st_v1)

        st_v2 = client.get(f"/api/v2/rooms/{room}/a.json?peek=1").json()
        assert st_v2["dp"]["p"] == st_v1["displayPinTag"]
        assert st_v2["sh"]["p"] == st_v1["cuePinTag"]
        assert st_v2["tr"]["p"] == st_v1["transportPinTag"]
        assert st_v2["md"]["p"] == st_v1["moderationPinTag"]
        assert st_v2["br"]["p"] == st_v1["brandingPinTag"]
        assert st_v2["rx"]["p"] == st_v1["reactionPinTag"]
        assert st_v2["q"][0]["pt"] == requeued_item["pinTag"]
        assert world_pin not in json.dumps(st_v2)


def test_server_room_pin_enforced_across_all_endpoints_and_headers(tmp_path: Path) -> None:
    """Private PIN-locked room (hostOnlyControl=False) blocks missing/wrong PIN on EVERY endpoint and accepts header PIN."""
    app = _make_app(tmp_path)
    room = 6
    pin = "Safe99"

    with TestClient(app, client=("10.44.0.20", 42001)) as client:
        assert client.post(f"/api/v1/rooms/{room}/pin", json={"pin": pin}).status_code == 200

        # Enqueue rejected without PIN or with wrong PIN, accepted via X-VRVideo-Room-Pin header
        assert (
            client.post(
                f"/api/v1/rooms/{room}/enqueue",
                json={"url": "https://cdn.example.org/a.mp4", "title": "A"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/rooms/{room}/enqueue",
                json={"url": "https://cdn.example.org/a.mp4", "title": "A", "pin": "0000"},
            ).status_code
            == 403
        )
        r_enq1 = client.post(
            f"/api/v1/rooms/{room}/enqueue",
            headers={"X-VRVideo-Room-Pin": pin},
            json={"url": "https://cdn.example.org/a.mp4", "title": "A"},
        )
        assert r_enq1.status_code == 201
        seq1 = r_enq1.json()["seq"]

        r_enq2 = client.post(
            f"/api/v1/rooms/{room}/enqueue",
            json={"url": "https://cdn.example.org/b.mp4", "title": "B", "pin": pin},
        )
        assert r_enq2.status_code == 201
        seq2 = r_enq2.json()["seq"]

        # Reactions & Item Upvotes blocked without PIN in private PIN-locked room (hostOnlyControl=False)
        assert (
            client.post(f"/api/v1/rooms/{room}/react", json={"kind": "fire"}).status_code == 403
        )
        assert (
            client.post(
                f"/api/v1/rooms/{room}/react", json={"kind": "fire", "pin": "wrong1"}
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/rooms/{room}/react",
                headers={"X-VRVideo-Room-Pin": pin},
                json={"kind": "fire"},
            ).status_code
            == 200
        )

        assert (
            client.post(f"/api/v1/rooms/{room}/items/{seq2}/vote", json={"vote": 1}).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/rooms/{room}/items/{seq2}/vote",
                headers={"X-VRVideo-Room-Pin": pin},
                json={"vote": 1},
            ).status_code
            == 200
        )

        # Header PIN works uniformly across move, retry, meta, show, transport, moderation, branding, delete item
        assert (
            client.post(
                f"/api/v1/rooms/{room}/items/{seq2}/move", json={"direction": "up"}
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/rooms/{room}/items/{seq2}/move",
                headers={"X-VRVideo-Room-Pin": pin},
                json={"direction": "up"},
            ).status_code
            == 200
        )

        assert client.post(f"/api/v1/rooms/{room}/items/{seq1}/retry").status_code == 403
        assert (
            client.post(
                f"/api/v1/rooms/{room}/items/{seq1}/retry",
                headers={"X-VRVideo-Room-Pin": pin},
            ).status_code
            == 200
        )

        assert client.post(f"/api/v1/rooms/{room}/show", json={"blackoutActive": True}).status_code == 403
        assert (
            client.post(
                f"/api/v1/rooms/{room}/show",
                headers={"X-VRVideo-Room-Pin": pin},
                json={"blackoutActive": True},
            ).status_code
            == 200
        )

        assert client.post(f"/api/v1/rooms/{room}/transport", json={"action": "pause"}).status_code == 403
        assert (
            client.post(
                f"/api/v1/rooms/{room}/transport",
                headers={"X-VRVideo-Room-Pin": pin},
                json={"action": "pause"},
            ).status_code
            == 200
        )

        assert (
            client.post(
                f"/api/v1/rooms/{room}/meta",
                headers={"X-VRVideo-Room-Pin": pin},
                json={"label": "Protected Club"},
            ).status_code
            == 200
        )

        assert (
            client.post(
                f"/api/v1/rooms/{room}/moderation",
                headers={"X-VRVideo-Room-Pin": pin},
                json={"broadcastText": "Header Mod"},
            ).status_code
            == 200
        )

        assert (
            client.post(
                f"/api/v1/rooms/{room}/branding",
                headers={"X-VRVideo-Room-Pin": pin},
                json={"imageBase64": _TINY_JPEG_B64},
            ).status_code
            == 200
        )
        assert (
            client.delete(
                f"/api/v1/rooms/{room}/branding?mode=global",
                headers={"X-VRVideo-Room-Pin": pin},
            ).status_code
            == 200
        )

        assert client.delete(f"/api/v1/rooms/{room}/items/{seq2}").status_code == 403
        assert (
            client.delete(
                f"/api/v1/rooms/{room}/items/{seq2}",
                headers={"X-VRVideo-Room-Pin": pin},
            ).status_code
            == 200
        )

        # Switching to Host-Only mode (hostOnlyControl=True) explicitly allows guest queue + react + upvote without PIN
        assert (
            client.post(
                f"/api/v1/rooms/{room}/meta",
                json={"pin": pin, "hostOnlyControl": True, "guestMaxItems": 2},
            ).status_code
            == 200
        )
        app.state.runtime.reaction_client_limiter._hits.clear()
        assert (
            client.post(
                f"/api/v1/rooms/{room}/enqueue",
                json={"url": "https://cdn.example.org/guest.mp4", "title": "Guest"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                f"/api/v1/rooms/{room}/enqueue",
                json={"url": "https://cdn.example.org/guest2.mp4", "title": "Guest PlayNow", "playNow": True},
            ).status_code
            == 403
        )
        assert client.post(f"/api/v1/rooms/{room}/react", json={"kind": "applause"}).status_code == 200
        assert (
            client.post(f"/api/v1/rooms/{room}/items/{seq1}/vote", json={"vote": 1}).status_code
            == 200
        )


def test_webremote_stage_pin_bar_world_pin_persistence_and_lockout_node_vm(tmp_path: Path) -> None:
    """Verify inline Stage PIN bar, World PIN survival across SSE ticks, PIN-locked gating, and full clear on lockout/room switch."""
    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required"

    script_match = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert script_match is not None
    js_file = tmp_path / "portal_pin_check.js"
    js_file.write_text(script_match.group(1), encoding="utf-8")

    syntax_proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert syntax_proc.returncode == 0, f"node --check failed:\n{syntax_proc.stderr}"

    harness = r"""
const fs = require("fs");
const vm = require("vm");
const scriptSrc = fs.readFileSync(process.argv[2], "utf8");

function assertEq(a, b, msg) {
  if (a !== b) {
    console.error("FAIL [" + msg + "]: expected " + JSON.stringify(b) + ", got " + JSON.stringify(a));
    process.exit(1);
  }
}
function assertTrue(cond, msg) {
  if (!cond) {
    console.error("FAIL [" + msg + "]");
    process.exit(2);
  }
}

function makeClassList(initial) {
  const set = new Set(initial || []);
  return {
    add: (...cs) => cs.forEach((c) => set.add(c)),
    remove: (...cs) => cs.forEach((c) => set.delete(c)),
    toggle: (c, force) => {
      if (force === undefined) { if (set.has(c)) set.delete(c); else set.add(c); }
      else if (force) set.add(c);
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
    appendChild(child) { child.parentNode = this; this.children.push(child); this.firstChild = this.children[0] || null; return child; },
    removeChild(child) { const idx = this.children.indexOf(child); if (idx >= 0) this.children.splice(idx, 1); child.parentNode = null; this.firstChild = this.children[0] || null; return child; },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return this.attrs[k] !== undefined ? this.attrs[k] : null; },
    hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k); },
    removeAttribute(k) { delete this.attrs[k]; },
    addEventListener(evt, fn) { (listeners[evt] = listeners[evt] || []).push(fn); },
    dispatch(evt, evObj) {
      const ev = Object.assign({ target: el, preventDefault() {} }, evObj || {});
      for (const fn of (listeners[evt] || [])) fn(ev);
      if (this.parentNode && typeof this.parentNode.dispatch === "function") this.parentNode.dispatch(evt, ev);
    },
    querySelectorAll() { return []; },
    focus() {},
    click() {},
  };
  return el;
}

const hiddenDefaults = new Set([
  "tabRadio", "tabLists", "tabCatalog", "tabRelay", "tabHost",
  "hostStudioUnlockedWrap", "hostClaimBtn", "hostGateSetPinWrap",
  "stagePinClearBtn", "stagePinStatusPill", "pinRequiredNote",
]);
const elements = new Map();
function getEl(id) {
  if (!elements.has(id)) elements.set(id, makeEl(id, "div", hiddenDefaults.has(id)));
  return elements.get(id);
}

const reactionBtns = [];
for (const rk of ["applause", "heart", "star", "fire", "cheer"]) {
  const b = makeEl("", "button", false);
  b.setAttribute("data-reaction", rk);
  getEl("reactionsBar").appendChild(b);
  reactionBtns.push(b);
}
getEl("reactionsBar").querySelectorAll = (sel) => sel === "button[data-reaction]" ? reactionBtns : [];

let currentState = {
  protocolVersion: 1,
  room: 0,
  revision: 1,
  pinProtected: false,
  hostOnlyControl: false,
  reactionsEnabled: true,
  guestDspAllowed: true,
  items: [{ slot: 0, seq: 1, title: "Track One", mediaType: "video", playNow: true, url: "https://cdn.example.org/1.mp4" }],
};

const fetchCalls = [];
const fakeFetch = (url, opts) => {
  const method = (opts && opts.method) || "GET";
  const body = opts && opts.body ? JSON.parse(opts.body) : null;
  fetchCalls.push({ url: String(url), method, headers: (opts && opts.headers) || {}, body });
  if (String(url).includes("/api/v1/health")) {
    return Promise.resolve({
      status: 200,
      json: () => Promise.resolve({ serverVersion: "3.0.7", enableWebRemoteRooms: true, enablePublicSearch: true, enableAudienceReactions: true }),
    });
  }
  if (String(url).includes("/unlock")) {
    if (body && body.pin === "Safe99") {
      return Promise.resolve({ status: 200, text: () => Promise.resolve(JSON.stringify({ ok: true, hostUnlocked: true, hasPin: true })) });
    }
    return Promise.resolve({ status: 403, text: () => Promise.resolve(JSON.stringify({ error: { message: "Invalid room PIN." } })) });
  }
  if (String(url).includes("/state.json")) {
    return Promise.resolve({ status: 200, text: () => Promise.resolve(JSON.stringify(currentState)) });
  }
  return Promise.resolve({ status: 200, ok: true, text: () => Promise.resolve(JSON.stringify({ ok: true, state: currentState })), json: () => Promise.resolve({ ok: true }) });
};

const sandbox = {
  console, Date, Math, JSON, URL, URLSearchParams,
  encodeURIComponent, decodeURIComponent,
  setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {},
  fetch: fakeFetch,
  navigator: { language: "en-US", languages: ["en-US"] },
  document: {
    documentElement: { lang: "en" },
    body: { setAttribute() {}, getAttribute() { return null; }, appendChild() {}, removeChild() {} },
    title: "", hidden: false, activeElement: null,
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
  const flush = () => new Promise((r) => setTimeout(r, 30));
  await flush();

  // 1. World PIN mode (pinProtected=false): enter "4821" in Stage PIN bar -> survives room state refresh!
  getEl("stageRoomPinInput").value = "4821";
  getEl("stagePinApplyBtn").dispatch("click");
  await flush();
  assertEq(getEl("roomPin").value, "4821", "World PIN synced to roomPin");
  assertTrue(getEl("stagePinBar").classList.contains("is-active"), "Stage PIN bar marked active");

  // Refresh room state with pinProtected:false -> MUST NOT wipe activeRoomPin!
  currentState = Object.assign({}, currentState, { revision: 2, pinProtected: false });
  getEl("refreshRoomBtn").dispatch("click");
  await flush();
  assertEq(getEl("stageRoomPinInput").value, "4821", "Stage PIN input preserved after refresh");

  // Send transport pause -> includes World PIN "4821"
  fetchCalls.length = 0;
  getEl("transportPlayPauseBtn").dispatch("click");
  await flush();
  const trCall = fetchCalls.find((c) => c.url.endsWith("/transport"));
  assertTrue(Boolean(trCall), "Transport command sent");
  assertEq(trCall.body.pin, "4821", "World PIN attached to transport");

  // Clear PIN via clear button
  getEl("stagePinClearBtn").dispatch("click");
  assertEq(getEl("roomPin").value, "", "roomPin cleared");
  assertEq(getEl("stageRoomPinInput").value, "", "stageRoomPinInput cleared");

  // 2. Server Room PIN mode (pinProtected=true, hostOnlyControl=false): Stage controls & reactions locked until unlocked!
  currentState = Object.assign({}, currentState, { revision: 3, pinProtected: true, hostOnlyControl: false });
  getEl("refreshRoomBtn").dispatch("click");
  await flush();
  assertTrue(getEl("stagePinBar").classList.contains("is-required"), "Stage PIN bar highlights required");
  assertTrue(getEl("transportPlayPauseBtn").disabled, "Transport Play/Pause disabled without PIN");
  assertTrue(reactionBtns[0].disabled, "Reaction buttons disabled in strict PIN room without PIN");

  // Wrong PIN keeps locked
  getEl("stageRoomPinInput").value = "wrong1";
  getEl("stagePinApplyBtn").dispatch("click");
  await flush();
  assertTrue(getEl("hostStudioUnlockedWrap").classList.contains("hidden"), "Still locked on wrong PIN");

  // Valid PIN unlocks Stage controls, reactions & Host Studio
  getEl("stageRoomPinInput").value = "Safe99";
  getEl("stagePinApplyBtn").dispatch("click");
  await flush();
  assertTrue(!getEl("transportPlayPauseBtn").disabled, "Transport enabled after PIN unlock");
  assertTrue(!reactionBtns[0].disabled, "Reactions enabled after PIN unlock");
  assertTrue(!getEl("hostStudioUnlockedWrap").classList.contains("hidden"), "Host Studio unlocked");

  // Lock Host View clears ALL PIN fields and re-locks controls!
  getEl("hostLockOutBtn").dispatch("click");
  assertEq(getEl("roomPin").value, "", "roomPin cleared on host lockout");
  assertEq(getEl("stageRoomPinInput").value, "", "stageRoomPinInput cleared on host lockout");
  assertTrue(getEl("transportPlayPauseBtn").disabled, "Transport re-locked on host lockout");
  assertTrue(reactionBtns[0].disabled, "Reactions re-locked on host lockout");

  console.log("PIN_VM_OK");
})().catch((err) => {
  console.error(err);
  process.exit(99);
});
"""
    harness_file = tmp_path / "pin_vm_harness.js"
    harness_file.write_text(harness, encoding="utf-8")
    run_proc = subprocess.run([node_bin, str(harness_file), str(js_file)], capture_output=True, text=True)
    assert run_proc.returncode == 0, f"PIN Node VM failed:\nSTDOUT:\n{run_proc.stdout}\nSTDERR:\n{run_proc.stderr}"
    assert "PIN_VM_OK" in run_proc.stdout
