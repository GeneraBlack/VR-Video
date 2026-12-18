"""End-to-end tests for M3U, RTSP, RTMP, MPEG-TS, webstream preview & Web Remote UI."""
from __future__ import annotations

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

from app.main import create_app
from app.models import ServerSettings
from app.portal_html import PORTAL_HTML
from app.resolver import ExtractionError, MediaResolver
from app.store import StateStore
from app.transcoder import TranscodeBusyError, TranscodeJob, TranscodeManager
from app.updater import YtdlpUpdater

FORBIDDEN_XSS_SINKS = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write")


class _FailingYtdlpResolver(MediaResolver):
    """Resolver whose yt-dlp extractor fails so HTTP peek & HTML fallback paths are exercised."""

    def __init__(
        self,
        updater: YtdlpUpdater,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            updater,
            dns_resolver=lambda _: ["93.184.216.34"],
            http_client=http_client,
        )

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        raise ExtractionError("Simulated yt-dlp miss for non-platform webstream")


def _make_fake_job(
    tc: TranscodeManager,
    job_key: str,
    source_url: str,
    *,
    is_live: bool = True,
    register_in_jobs: bool = True,
) -> TranscodeJob:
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
    if register_in_jobs:
        tc._jobs[job_key] = job
    return job


def _build_test_app(
    tmp_path: Path,
    *,
    settings: ServerSettings | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(settings or ServerSettings(enableMobileTranscode=False, enableLiveRestream=True))
    http_client = httpx.AsyncClient(transport=transport) if transport is not None else None
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = _FailingYtdlpResolver(updater, http_client=http_client)
    tc = TranscodeManager(
        work_dir=tmp_path / "transcode",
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
        search_rate_limit_per_min=60,
        room_rate_limit_per_min=60,
    )
    return app, resolver, tc


def test_rtsp_rtmp_enqueue_resolve_and_transcode_serving(tmp_path: Path) -> None:
    app, _resolver, tc = _build_test_app(
        tmp_path,
        settings=ServerSettings(enableMobileTranscode=False, enableLiveRestream=True),
    )

    with TestClient(app, base_url="https://relay.example.com") as client:
        # Private/loopback live schemes remain SSRF-blocked
        for bad in (
            "rtsp://127.0.0.1:554/live",
            "rtmp://192.168.1.10/live/key",
            "rtsp://admin:secret@cam.example.com/live",
        ):
            r_bad = client.post("/api/v1/rooms/0/enqueue", json={"url": bad})
            assert r_bad.status_code == 400
            assert r_bad.json()["error"]["code"] == "INVALID_URL"

        urls = [
            ("rtsp://cam.example.com:554/live", "RTSP Cam", "a10000000000000000000001"),
            ("rtsps://cam.example.com/secure", "RTSPS Cam", "a20000000000000000000002"),
            ("rtmp://ingest.example.com/live/streamkey", "RTMP Live", "a30000000000000000000003"),
            ("rtmps://ingest.example.com/app/key2", "RTMPS Live", "a40000000000000000000004"),
        ]

        for idx, (stream_url, title, fake_key) in enumerate(urls):
            enq = client.post("/api/v1/rooms/0/enqueue", json={"url": stream_url, "title": title})
            assert enq.status_code == 201, enq.text
            item = enq.json()["item"]
            assert item["mediaType"] == "live"
            assert item["preferredBackend"] == "avpro"
            slot = enq.json()["slot"]

            fake_job = _make_fake_job(tc, fake_key, stream_url, is_live=True)
            with patch.object(tc, "ensure_live_restream_job", new=AsyncMock(return_value=fake_job)) as mock_live:
                for plat in ("pc", "android", "ios"):
                    r_play = client.get(f"/api/v1/rooms/0/{plat}/{slot}", follow_redirects=False)
                    assert r_play.status_code == 302
                    assert r_play.headers["x-vrvideo-transcode"] == "live-hls"
                    assert r_play.headers["x-vrvideo-media-type"] == "live"
                    assert (
                        r_play.headers["location"]
                        == f"https://relay.example.com/api/v1/transcode/{fake_key}/index.m3u8"
                    )
                assert mock_live.await_count == 3

            # Serving transcoded HLS playlist & TS segment works with enableMobileTranscode=False
            r_m3u8 = client.get(f"/api/v1/transcode/{fake_key}/index.m3u8")
            assert r_m3u8.status_code == 200
            assert "application/vnd.apple.mpegurl" in r_m3u8.headers["content-type"]
            assert f"https://relay.example.com/api/v1/transcode/{fake_key}/seg_00000.ts" in r_m3u8.text

            r_seg = client.get(f"/api/v1/transcode/{fake_key}/seg_00000.ts")
            assert r_seg.status_code == 200
            assert r_seg.content == b"TSDATA"

            # Direct relay route /api/v1/r/{platform} also restreams RTSP/RTMP
            if idx == 0:
                with patch.object(tc, "ensure_live_restream_job", new=AsyncMock(return_value=fake_job)):
                    r_relay = client.get("/api/v1/r/android", params={"u": stream_url}, follow_redirects=False)
                    assert r_relay.status_code == 302
                    assert r_relay.headers["x-vrvideo-transcode"] == "live-hls"
                    assert r_relay.headers["location"].endswith(f"/api/v1/transcode/{fake_key}/index.m3u8")

        # TranscodeBusyError -> 503 RATE_LIMITED
        with patch.object(tc, "ensure_live_restream_job", new=AsyncMock(side_effect=TranscodeBusyError())):
            r_busy = client.get("/api/v1/rooms/0/pc/0", follow_redirects=False)
            assert r_busy.status_code == 503
            assert r_busy.json()["error"]["code"] == "RATE_LIMITED"

        # When enableLiveRestream=False: resolving rtsp:// returns 400 and serving live job returns 403
        app.state.runtime.settings.enableLiveRestream = False
        r_disabled = client.get("/api/v1/rooms/0/pc/0", follow_redirects=False)
        assert r_disabled.status_code == 400
        assert r_disabled.json()["error"]["code"] == "INVALID_URL"

        r_asset_off = client.get("/api/v1/transcode/a10000000000000000000001/index.m3u8")
        assert r_asset_off.status_code == 403


def test_mpegts_live_and_finite_vod_resolve_and_serving(tmp_path: Path) -> None:
    app, _resolver, tc = _build_test_app(
        tmp_path,
        settings=ServerSettings(enableMobileTranscode=False, enableLiveRestream=True),
    )

    with TestClient(app, base_url="https://relay.example.com") as client:
        # 1. Live .ts stream
        live_ts = "https://tv.example.com/live/channel1.ts"
        enq_live = client.post("/api/v1/rooms/1/enqueue", json={"url": live_ts, "title": "TS Live"})
        assert enq_live.status_code == 201
        assert enq_live.json()["item"]["mediaType"] == "live"
        slot_live = enq_live.json()["slot"]

        live_job = _make_fake_job(tc, "b10000000000000000000001", live_ts, is_live=True)
        with patch.object(tc, "ensure_live_restream_job", new=AsyncMock(return_value=live_job)) as mock_ts:
            r_live = client.get(f"/api/v1/rooms/1/android/{slot_live}", follow_redirects=False)
            assert r_live.status_code == 302
            assert r_live.headers["x-vrvideo-transcode"] == "live-hls"
            assert r_live.headers["x-vrvideo-media-type"] == "live"
            assert r_live.headers["location"].endswith("/api/v1/transcode/b10000000000000000000001/index.m3u8")
            assert mock_ts.await_args.kwargs["is_ts_source"] is True

        # 2. Finite .ts VOD (job.is_live=False, still tracked as live-restream job)
        vod_ts = "https://cdn.example.com/recordings/show.m2ts"
        enq_vod = client.post("/api/v1/rooms/1/enqueue", json={"url": vod_ts, "title": "TS VOD"})
        assert enq_vod.status_code == 201
        slot_vod = enq_vod.json()["slot"]

        vod_job = _make_fake_job(tc, "b20000000000000000000002", vod_ts, is_live=False, register_in_jobs=False)
        with patch.object(tc, "ensure_live_restream_job", new=AsyncMock(return_value=vod_job)):
            r_vod = client.get(f"/api/v1/rooms/1/pc/{slot_vod}", follow_redirects=False)
            assert r_vod.status_code == 302
            assert r_vod.headers["x-vrvideo-transcode"] == "live-hls"
            assert r_vod.headers["x-vrvideo-media-type"] == "video"

        # Finite .ts VOD HLS asset is still served when enableMobileTranscode=False & enableLiveRestream=True
        r_vod_m3u8 = client.get("/api/v1/transcode/b20000000000000000000002/index.m3u8")
        assert r_vod_m3u8.status_code == 200
        assert "#EXTM3U" in r_vod_m3u8.text

        # Disabled -> 400 on resolve and 403 on asset
        app.state.runtime.settings.enableLiveRestream = False
        assert client.get(f"/api/v1/rooms/1/android/{slot_live}", follow_redirects=False).status_code == 400
        assert client.get("/api/v1/transcode/b20000000000000000000002/index.m3u8").status_code == 403


def test_live_channels_with_rtsp_and_rtmp_pull_urls(tmp_path: Path) -> None:
    app, _resolver, tc = _build_test_app(
        tmp_path,
        settings=ServerSettings(enableLiveIngest=True, enableLiveRestream=True, enableMobileTranscode=False),
    )

    with TestClient(app, base_url="https://relay.example.com") as client:
        tok = app.state.runtime.internal_token
        auth = {"X-VRVideo-Internal-Token": tok}

        # SSRF-blocked RTSP pull URL
        r_bad = client.post(
            "/api/v1/internal/live/channels",
            headers=auth,
            json={"slug": "bad-rtsp", "title": "Bad", "pullUrl": "rtsp://127.0.0.1:554/cam"},
        )
        assert r_bad.status_code == 400

        # Valid RTSP and RTMP live pull channels
        r_rtsp = client.post(
            "/api/v1/internal/live/channels",
            headers=auth,
            json={"slug": "stage-cam", "title": "Stage Cam", "pullUrl": "rtsp://cam.example.com:554/stage"},
        )
        assert r_rtsp.status_code == 201
        assert r_rtsp.json()["channel"]["pullUrl"] == "rtsp://cam.example.com:554/stage"

        r_rtmp = client.post(
            "/api/v1/internal/live/channels",
            headers=auth,
            json={"slug": "dj-rtmp", "title": "DJ RTMP", "pullUrl": "rtmp://ingest.example.com/live/dj"},
        )
        assert r_rtmp.status_code == 201

        rtsp_job = _make_fake_job(tc, "c10000000000000000000001", "rtsp://cam.example.com:554/stage")
        with patch.object(tc, "ensure_live_restream_job", new=AsyncMock(return_value=rtsp_job)):
            r_play = client.get("/api/v1/live/stage-cam/index.m3u8", follow_redirects=False)
            assert r_play.status_code == 302
            assert r_play.headers["x-vrvideo-transcode"] == "live-hls"
            assert (
                r_play.headers["location"]
                == "https://relay.example.com/api/v1/transcode/c10000000000000000000001/index.m3u8"
            )

        assert client.get("/api/v1/transcode/c10000000000000000000001/index.m3u8").status_code == 200

        app.state.runtime.settings.enableLiveRestream = False
        r_off = client.get("/api/v1/live/stage-cam/index.m3u8", follow_redirects=False)
        assert r_off.status_code == 400


def test_playlist_resolve_m3u_text_and_m3u_url(tmp_path: Path) -> None:
    m3u_body = (
        "#EXTM3U\n"
        '#EXTINF:-1 tvg-logo="https://img.example.com/ch1.png" group-title="Cameras",Front Gate\n'
        "rtsp://cam.example.com:554/gate\n"
        '#EXTINF:-1 group-title="Streams",Stage OBS\n'
        "rtmp://ingest.example.com/live/stage\n"
        "#EXTGRP:TV\n"
        "#EXTINF:120,News TS\n"
        "/streams/news.ts\n"
        "#EXTINF:-1,Blocked Local\n"
        "http://127.0.0.1:8080/private.ts\n"
    )

    def _handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == "https://iptv.example.com/channels.m3u":
            return httpx.Response(200, headers={"Content-Type": "audio/x-mpegurl"}, text=m3u_body)
        return httpx.Response(404)

    app, _resolver, _tc = _build_test_app(
        tmp_path,
        transport=httpx.MockTransport(_handler),
    )

    with TestClient(app) as client:
        # Missing both url and m3uText -> 400
        assert client.post("/api/v1/playlist/resolve", json={}).status_code == 400
        assert client.post("/api/v1/playlist/resolve", json={"url": "   ", "m3uText": "  "}).status_code == 400

        # Inline m3uText with optional base url
        r_txt = client.post(
            "/api/v1/playlist/resolve",
            json={"url": "https://iptv.example.com/base/", "m3uText": m3u_body},
        )
        assert r_txt.status_code == 200, r_txt.text
        data = r_txt.json()
        assert data["ok"] is True
        assert data["sourceType"] == "m3u"
        assert data["count"] == 3
        tracks = data["tracks"]
        assert tracks[0]["url"] == "rtsp://cam.example.com:554/gate"
        assert tracks[0]["title"] == "Front Gate"
        assert tracks[0]["thumbnailUrl"] == "https://img.example.com/ch1.png"
        assert tracks[0]["channelGroup"] == "Cameras"
        assert tracks[0]["mediaType"] == "live"
        assert tracks[1]["url"] == "rtmp://ingest.example.com/live/stage"
        assert tracks[1]["channelGroup"] == "Streams"
        assert tracks[2]["url"] == "https://iptv.example.com/streams/news.ts"
        assert tracks[2]["durationSeconds"] == 120.0
        assert tracks[2]["channelGroup"] == "TV"

        # Remote .m3u URL
        r_url = client.post(
            "/api/v1/playlist/resolve",
            json={"url": "https://iptv.example.com/channels.m3u"},
        )
        assert r_url.status_code == 200
        url_data = r_url.json()
        assert url_data["sourceType"] == "m3u"
        assert url_data["count"] == 3
        assert [t["url"] for t in url_data["tracks"]] == [t["url"] for t in tracks]


def test_html_webstream_preview_and_extensionless_http_ts_peek(tmp_path: Path) -> None:
    preview_html = (
        "<!doctype html><html><head><title>Berghausa Live</title></head><body>"
        '<script>var player = new Hls(); player.loadSource("https://cdn.example.com/live/berghausa/index.m3u8");</script>'
        "</body></html>"
    )

    def _handler(request: httpx.Request) -> httpx.Response:
        u = str(request.url)
        if u == "https://panel.vcdn.live/preview/berghausa":
            return httpx.Response(200, headers={"Content-Type": "text/html; charset=utf-8"}, text=preview_html)
        if u == "https://stream.example.com/live/channel1":
            return httpx.Response(200, headers={"Content-Type": "video/mp2t"}, content=b"\x47\x40\x00\x10")
        return httpx.Response(404)

    app, _resolver, tc = _build_test_app(
        tmp_path,
        settings=ServerSettings(proxyMode=True, enableLiveRestream=True, enableMobileTranscode=False),
        transport=httpx.MockTransport(_handler),
    )

    with TestClient(app, base_url="https://relay.example.com") as client:
        # 1. HTML preview page (yt-dlp fails -> HTML extractor extracts .m3u8 -> HLS proxy 302)
        enq_html = client.post(
            "/api/v1/rooms/2/enqueue",
            json={"url": "https://panel.vcdn.live/preview/berghausa", "title": "Berghausa"},
        )
        assert enq_html.status_code == 201
        slot_html = enq_html.json()["slot"]

        r_html = client.get(f"/api/v1/rooms/2/android/{slot_html}", follow_redirects=False)
        assert r_html.status_code == 302
        assert r_html.headers["location"].startswith("https://relay.example.com/api/v1/hls/")
        assert r_html.headers["location"].endswith(".m3u8")

        # 2. Extensionless HTTP MPEG-TS stream -> peek detects video/mp2t -> live restream 302
        enq_ts = client.post(
            "/api/v1/rooms/2/enqueue",
            json={"url": "https://stream.example.com/live/channel1", "title": "Raw HTTP-TS"},
        )
        assert enq_ts.status_code == 201
        slot_ts = enq_ts.json()["slot"]

        ts_job = _make_fake_job(tc, "d10000000000000000000001", "https://stream.example.com/live/channel1")
        with patch.object(tc, "ensure_live_restream_job", new=AsyncMock(return_value=ts_job)) as mock_ts:
            r_ts = client.get(f"/api/v1/rooms/2/pc/{slot_ts}", follow_redirects=False)
            assert r_ts.status_code == 302
            assert r_ts.headers["x-vrvideo-transcode"] == "live-hls"
            assert r_ts.headers["location"].endswith("/api/v1/transcode/d10000000000000000000001/index.m3u8")
            assert mock_ts.await_args.kwargs["is_ts_source"] is True


def test_portal_html_m3u_rtsp_rtmp_ts_web_ui_and_node_runtime(tmp_path: Path) -> None:
    for forbidden in FORBIDDEN_XSS_SINKS:
        assert forbidden not in PORTAL_HTML

    for marker in (
        'id="directRtspBadge"',
        'id="directRtmpBadge"',
        'id="directTsBadge"',
        'id="directM3uBadge"',
        'id="directWebBadge"',
        'id="m3uImportToggleBtn"',
        'id="m3uImportPanel"',
        'id="m3uFileInput"',
        'id="m3uTextInput"',
        'id="m3uResolveTextBtn"',
        ">RTSP<",
        ">RTMP<",
        ">TS<",
        ">M3U<",
        ">WEB<",
    ):
        assert marker in PORTAL_HTML, f"Missing UI marker in PORTAL_HTML: {marker}"

    m = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert m is not None
    script_src = m.group(1)

    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required to validate PORTAL_HTML JS"
    js_file = tmp_path / "portal_webremote_live.js"
    js_file.write_text(script_src, encoding="utf-8")
    syntax_proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert syntax_proc.returncode == 0, f"node --check failed: {syntax_proc.stderr}"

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
      } else if (force) set.add(c); else set.delete(c);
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
    disabled: false,
    className: "",
    style: {},
    classList: makeClassList(hidden ? ["hidden"] : []),
    children: [],
    attrs: {},
    firstChild: null,
    appendChild(child) { this.children.push(child); this.firstChild = this.children[0] || null; return child; },
    removeChild(child) { const i = this.children.indexOf(child); if (i >= 0) this.children.splice(i, 1); this.firstChild = this.children[0] || null; return child; },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return this.attrs[k] !== undefined ? this.attrs[k] : null; },
    hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) || (k === "src" && Boolean(this.src)); },
    removeAttribute(k) { delete this.attrs[k]; if (k === "src") this.src = ""; },
    addEventListener(evt, fn) { (listeners[evt] = listeners[evt] || []).push(fn); },
    dispatch(evt, evObj) { for (const fn of (listeners[evt] || [])) fn(evObj || { target: this, preventDefault() {} }); },
    querySelectorAll() { return []; },
  };
}

const hiddenIds = new Set([
  "directUrlBar", "directTwitchBadge", "directSoundcloudBadge", "directSpotifyBadge",
  "directRtspBadge", "directRtmpBadge", "directTsBadge", "directM3uBadge",
  "directWebBadge", "directPlaylistBadge", "directSpotifyResolveBtn",
  "directPlaylistResolveBtn", "m3uImportPanel"
]);
const elements = new Map();
function getEl(id) {
  if (!elements.has(id)) elements.set(id, makeEl(id, "div", hiddenIds.has(id)));
  return elements.get(id);
}

const fetchCalls = [];
const sandbox = {
  console,
  URL,
  URLSearchParams,
  Date,
  Math,
  JSON,
  encodeURIComponent,
  decodeURIComponent,
  setTimeout,
  clearTimeout,
  window: {
    location: { origin: "https://relay.example.com", pathname: "/", search: "", hash: "" },
    addEventListener() {},
  },
  document: {
    documentElement: { lang: "en" },
    title: "",
    getElementById: getEl,
    createElement: (tag) => makeEl("", tag, false),
    createTextNode: (txt) => ({ textContent: String(txt), children: [] }),
    querySelectorAll: () => [],
  },
  fetch: (url, opts) => {
    fetchCalls.push({ url, opts: opts || {} });
    if (String(url).includes("/api/v1/playlist/resolve")) {
      return Promise.resolve({
        status: 200,
        text: () => Promise.resolve(JSON.stringify({
          ok: true,
          sourceType: "m3u",
          count: 2,
          tracks: [
            { url: "rtsp://cam.example.com/1", title: "Gate Cam", channelGroup: "Cameras", mediaType: "live", durationSeconds: 0, thumbnailUrl: "" },
            { url: "https://tv.example.com/2.ts", title: "News 24", channelGroup: "News", mediaType: "live", durationSeconds: 0, thumbnailUrl: "" }
          ]
        }))
      });
    }
    if (String(url).includes("/enqueue")) {
      return Promise.resolve({
        status: 201,
        text: () => Promise.resolve(JSON.stringify({ ok: true, slot: 0, item: {} }))
      });
    }
    return Promise.resolve({
      status: 200,
      json: () => Promise.resolve({ ok: true, items: [], channels: [] }),
      text: () => Promise.resolve(JSON.stringify({ ok: true, items: [], channels: [] }))
    });
  },
};
sandbox.window.document = sandbox.document;
vm.createContext(sandbox);
vm.runInContext(scriptSrc, sandbox);

function assertEq(actual, expected, label) {
  if (actual !== expected) {
    console.error("FAIL [" + label + "]: expected " + JSON.stringify(expected) + ", got " + JSON.stringify(actual));
    process.exit(1);
  }
}

async function run() {
  const liveQuery = getEl("liveQuery");
  getEl("roomNumberInput").value = "1";

  // 1. RTSP direct URL bar & Play Now enqueue
  liveQuery.value = "rtsp://cam.example.com:554/live";
  liveQuery.dispatch("input");
  assertEq(getEl("directUrlBar").classList.contains("hidden"), false, "directUrlBar visible for rtsp");
  assertEq(getEl("directRtspBadge").classList.contains("hidden"), false, "RTSP badge visible");
  assertEq(getEl("directRtmpBadge").classList.contains("hidden"), true, "RTMP badge hidden");
  getEl("directPlayNowBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 20));
  const lastEnq = fetchCalls.filter((c) => c.url.includes("/enqueue")).pop();
  const enqPayload = JSON.parse(lastEnq.opts.body);
  assertEq(enqPayload.url, "rtsp://cam.example.com:554/live", "enqueued rtsp url");
  assertEq(enqPayload.mediaType, "live", "rtsp mediaType is live");
  assertEq(enqPayload.playNow, true, "playNow is true");

  // 2. RTMP, TS, Webstream badges
  liveQuery.value = "rtmps://ingest.example.com/app/key";
  liveQuery.dispatch("input");
  assertEq(getEl("directRtmpBadge").classList.contains("hidden"), false, "RTMP badge visible");

  liveQuery.value = "https://tv.example.com/live/ch1.ts";
  liveQuery.dispatch("input");
  assertEq(getEl("directTsBadge").classList.contains("hidden"), false, "TS badge visible");

  liveQuery.value = "https://panel.vcdn.live/preview/berghausa";
  liveQuery.dispatch("input");
  assertEq(getEl("directWebBadge").classList.contains("hidden"), false, "WEB badge visible");
  getEl("directSendRoomBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 20));
  const webEnq = JSON.parse(fetchCalls.filter((c) => c.url.includes("/enqueue")).pop().opts.body);
  assertEq(webEnq.url, "https://panel.vcdn.live/preview/berghausa", "enqueued web preview url");
  assertEq(webEnq.mediaType, "auto", "web preview mediaType is auto");

  // 3. Direct Fallback Link helper accepts rtsp://
  getEl("srcUrl").value = "rtsp://cam.example.com:554/live";
  getEl("platform").value = "android";
  getEl("media").value = "auto";
  getEl("srcUrl").dispatch("input");
  assertEq(
    getEl("outUrl").value,
    "https://relay.example.com/api/v1/r/android?u=" + encodeURIComponent("rtsp://cam.example.com:554/live"),
    "relay fallback URL for rtsp"
  );

  // 4. .m3u URL: Play Now routes to Playlist Import instead of enqueue
  liveQuery.value = "https://iptv.example.com/list.m3u";
  liveQuery.dispatch("input");
  assertEq(getEl("directM3uBadge").classList.contains("hidden"), false, "M3U badge visible");
  assertEq(getEl("directPlaylistResolveBtn").classList.contains("hidden"), false, "Import Playlist button visible for .m3u");
  const enqBeforeM3u = fetchCalls.filter((c) => c.url.includes("/enqueue")).length;
  getEl("directPlayNowBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 20));
  const enqAfterM3u = fetchCalls.filter((c) => c.url.includes("/enqueue")).length;
  assertEq(enqAfterM3u, enqBeforeM3u, ".m3u Play Now must not raw enqueue");

  // 5. Raw #EXTM3U text import + group & search filter inside playlist results
  getEl("m3uTextInput").value = "#EXTM3U\n#EXTINF:-1 group-title=\"Cameras\",Gate Cam\nrtsp://cam.example.com/1\n";
  getEl("m3uResolveTextBtn").dispatch("click");
  await new Promise((r) => setTimeout(r, 30));
  const plCall = fetchCalls.filter((c) => c.url.includes("/api/v1/playlist/resolve")).pop();
  assertEq(JSON.parse(plCall.opts.body).m3uText.includes("#EXTM3U"), true, "m3uText sent to playlist/resolve");

  const results = getEl("searchResults");
  assertEq(results.children.length, 3, "playlist renders header, filterBar, trackListWrap");
  const filterBar = results.children[1];
  const filterInput = filterBar.children[0];
  const chipWrap = filterBar.children[1];
  const trackListWrap = results.children[2];
  assertEq(trackListWrap.children.length, 2, "initially 2 tracks rendered");
  assertEq(chipWrap.children.length, 3, "All + 2 group chips rendered");

  chipWrap.children[2].dispatch("click");
  assertEq(trackListWrap.children.length, 1, "group filter leaves 1 track");

  chipWrap.children[0].dispatch("click");
  filterInput.value = "gate";
  filterInput.dispatch("input");
  await new Promise((r) => setTimeout(r, 150));
  assertEq(trackListWrap.children.length, 1, "search filter leaves 1 track");

  // 6. Branding preview images never assign empty src="" or loop on error
  const previewIds = ["roomBrandingPreviewImg", "studioPreviewLogo", "studioPreviewPoster", "studioPreviewBanner"];
  for (const pid of previewIds) {
    const pEl = getEl(pid);
    pEl.dispatch("error");
    assertEq(pEl.hasAttribute("src"), false, pid + " keeps src attribute absent after error");
  }
  console.log("OK");
}
run().catch((e) => { console.error(e); process.exit(1); });
"""
    assert '.src = ""' not in PORTAL_HTML, "Empty img.src = '' triggers browser reload/error loops"
    assert '<img id="roomBrandingPreviewImg" class="room-branding-preview-img hidden" alt="" />' in PORTAL_HTML
    assert "ensureSeriesBodyRendered" in PORTAL_HTML
    assert "SERIES_PAGE_SIZE" in PORTAL_HTML
    harness_file = tmp_path / "portal_webremote_harness.js"
    harness_file.write_text(harness, encoding="utf-8")
    run_proc = subprocess.run([node_bin, str(harness_file), str(js_file)], capture_output=True, text=True)
    assert run_proc.returncode == 0, f"Node harness failed:\n{run_proc.stderr}\n{run_proc.stdout}"
    assert "OK" in run_proc.stdout
