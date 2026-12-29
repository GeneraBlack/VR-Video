"""v2.7.3 tests: Global & World Profile Default Branding Studio, DiskBrandingStore, Inheritance & NS8 Actions."""

from __future__ import annotations

import base64
import http.server
import io
import json
import os
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from PIL import Image

from app import PROTOCOL_VERSION, SERVER_VERSION
from app.branding_atlas import ATLAS_HEIGHT, ATLAS_WIDTH, BrandingAtlasError
from app.branding_store import DiskBrandingStore
from app.main import create_app
from app.models import ServerSettings
from app.profiles import ProfileError, WorldProfile, WorldProfileManager
from app.resolver import MediaResolver, ResolvedStream
from app.store import StateStore
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]
NS8_ROOT = REPO_ROOT / "ns8-vrvideo"
IMAGEROOT = NS8_ROOT / "imageroot"
SCHEMAS_DIR = REPO_ROOT / "protocol" / "v1" / "schemas"


def _config_validator() -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / "config.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _make_solid_png(width: int, height: int, rgba: tuple[int, int, int, int]) -> bytes:
    img = Image.new("RGBA", (width, height), rgba)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_solid_jpeg(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    img = Image.new("RGB", (width, height), rgb)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


class _StubResolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        return ResolvedStream(
            stream_url=f"https://cdn.example.com/{platform}/resolved.mp4",
            media_type="audio" if audio_only else "video",
            content_type="audio/mpeg" if audio_only else "video/mp4",
            is_live=False,
            title="Stub Stream",
            expires_at=time.monotonic() + 300,
            http_headers={},
        )


def _make_app(tmp_path: Path, *, settings: ServerSettings | None = None):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    if settings is not None:
        StateStore(data_dir).save_settings(settings)
    updater = YtdlpUpdater(ytdlp_dir)
    return (
        create_app(
            data_dir=data_dir,
            ytdlp_dir=ytdlp_dir,
            resolver=_StubResolver(updater),
            updater=updater,
            enable_background_tasks=False,
        ),
        data_dir,
    )


def _run_action_script(
    tmp_home: Path,
    rel_path: str,
    *,
    stdin_data: dict[str, Any] | None = None,
    tcp_port: int = 0,
) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["HOME"] = str(tmp_home)
    env["USERPROFILE"] = str(tmp_home)
    env["TRAEFIK_HOST"] = "vr.example.com"
    env["PYTHONPATH"] = str(IMAGEROOT / "pypkg")
    if tcp_port > 0:
        env["TCP_PORT"] = str(tcp_port)
    else:
        env.pop("TCP_PORT", None)
    script = IMAGEROOT / "actions" / rel_path
    return subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps(stdin_data) if stdin_data is not None else "",
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )


class _TestClientBridgeServer:
    """Expose a FastAPI TestClient over a real localhost HTTP port for subprocess action tests."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        self._server: socketserver.TCPServer | None = None
        self._thread: threading.Thread | None = None
        self.port: int = 0

    def __enter__(self) -> _TestClientBridgeServer:
        client = self.client

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return

            def _forward(self, method: str) -> None:
                length = int(self.headers.get("Content-Length") or "0")
                body = self.rfile.read(length) if length > 0 else b""
                headers = {
                    k: v
                    for k, v in self.headers.items()
                    if k.lower() not in ("host", "content-length", "connection")
                }
                resp = client.request(method, self.path, content=body, headers=headers)
                self.send_response(resp.status_code)
                for hk, hv in resp.headers.items():
                    if hk.lower() in ("transfer-encoding", "content-length", "connection"):
                        continue
                    self.send_header(hk, hv)
                self.send_header("Content-Length", str(len(resp.content)))
                self.end_headers()
                self.wfile.write(resp.content)

            def do_GET(self) -> None:
                self._forward("GET")

            def do_POST(self) -> None:
                self._forward("POST")

            def do_DELETE(self) -> None:
                self._forward("DELETE")

        class _ReusableHTTPServer(http.server.ThreadingHTTPServer):
            allow_reuse_address = True

        self._server = _ReusableHTTPServer(("127.0.0.1", 0), _Handler)
        self.port = int(self._server.server_address[1])
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)


# ---------------------------------------------------------------------------
# 1. DiskBrandingStore Unit Tests
# ---------------------------------------------------------------------------


def test_disk_branding_store_atlas_partial_updates_meta_single_and_clear(tmp_path: Path) -> None:
    store = DiskBrandingStore(
        tmp_path / "branding",
        image_path=tmp_path / "idle-branding.jpg",
        allow_inherit_venue=False,
    )

    # Initial state
    init_state = store.get_state()
    assert init_state["hasIdleBranding"] is False
    assert init_state["idleBrandingVersion"] == ""
    assert init_state["brandingLayout"] == "single"
    assert init_state["venueMode"] == "default"
    assert init_state["slots"] == []
    assert init_state["slotVersions"] == {}

    # save_meta with no image/slots updates theme without synthesizing idle-branding.jpg
    meta_only = store.save_meta(
        venue_mode="club",
        brand_color_a="#00e5ff",
        brand_color_b="#ff1fad",
        event_title="  Night\x00 Club  ",
        event_ticker="Welcome everyone",
    )
    assert meta_only["hasIdleBranding"] is False
    assert meta_only["brandingLayout"] == "single"
    assert meta_only["venueMode"] == "club"
    assert meta_only["brandColorA"] == "#00E5FF"
    assert meta_only["brandColorB"] == "#FF1FAD"
    assert meta_only["eventTitle"] == "Night Club"
    assert not store.image_path.exists()

    # save_atlas with transparent PNG logo + JPEG poster composes 2048x2048 atlas & preserves theme
    logo_png = _make_solid_png(128, 128, (230, 40, 90, 180))
    poster_jpg = _make_solid_jpeg(320, 320, (30, 200, 90))
    atlas_state = store.save_atlas(
        slot_updates={"logo": logo_png, "poster": poster_jpg},
        brand_color_b=None,
    )
    assert atlas_state["hasIdleBranding"] is True
    assert atlas_state["brandingLayout"] == "atlas2048"
    assert atlas_state["venueMode"] == "club"
    assert atlas_state["brandColorA"] == "#00E5FF"
    assert atlas_state["brandColorB"] == "#FF1FAD"
    assert atlas_state["slots"] == ["logo", "poster"]
    assert set(atlas_state["slotVersions"].keys()) == {"logo", "poster"}
    assert store.image_path.is_file()
    with Image.open(store.image_path) as atlas_img:
        assert atlas_img.size == (ATLAS_WIDTH, ATLAS_HEIGHT)

    # Logo keeps PNG alpha, poster is JPEG
    logo_slot = store.get_slot("logo")
    assert logo_slot is not None and logo_slot[2] == "image/png"
    poster_slot = store.get_slot("poster")
    assert poster_slot is not None and poster_slot[2] == "image/jpeg"
    assert store.get_slot("banner") is None

    # Partial update: add banner + clear logo while keeping poster & theme
    banner_b64 = "data:image/jpeg;base64," + base64.b64encode(
        _make_solid_jpeg(640, 240, (40, 90, 240))
    ).decode("ascii")
    partial = store.save_atlas(
        slot_updates={"banner": banner_b64},
        clear_slots=["logo"],
    )
    assert partial["slots"] == ["banner", "poster"]
    assert store.get_slot("logo") is None
    assert store.get_slot("banner") is not None
    assert partial["idleBrandingVersion"] != atlas_state["idleBrandingVersion"]

    # save_meta while atlas2048 is active automatically recomposes idle-branding.jpg
    recomposed = store.save_meta(venue_mode="karaoke", event_title="Karaoke Afterparty")
    assert recomposed["brandingLayout"] == "atlas2048"
    assert recomposed["venueMode"] == "karaoke"
    assert recomposed["eventTitle"] == "Karaoke Afterparty"
    assert recomposed["idleBrandingVersion"] != partial["idleBrandingVersion"]

    # save_single_image switches layout to single, clears slots/, preserves theme
    single_jpg = _make_solid_jpeg(640, 360, (120, 60, 200))
    single_ver = store.save_single_image(single_jpg)
    single_state = store.get_state()
    assert single_state["hasIdleBranding"] is True
    assert single_state["idleBrandingVersion"] == single_ver
    assert single_state["brandingLayout"] == "single"
    assert single_state["slots"] == []
    assert single_state["slotVersions"] == {}
    assert single_state["venueMode"] == "karaoke"
    assert single_state["eventTitle"] == "Karaoke Afterparty"

    # clear_all(keep_theme=True) clears image but preserves theme
    kept = store.clear_all(keep_theme=True)
    assert kept["hasIdleBranding"] is False
    assert kept["brandingLayout"] == "single"
    assert kept["venueMode"] == "karaoke"
    assert kept["eventTitle"] == "Karaoke Afterparty"

    # clear_all(keep_theme=False) resets everything
    reset = store.clear_all(keep_theme=False)
    assert reset["hasIdleBranding"] is False
    assert reset["venueMode"] == "default"
    assert reset["brandColorA"] == ""
    assert reset["brandColorB"] == ""
    assert reset["eventTitle"] == ""
    assert reset["eventTicker"] == ""


def test_disk_branding_store_profile_inheritance_and_validation(tmp_path: Path) -> None:
    prof_store = DiskBrandingStore(
        tmp_path / "profiles" / "lounge" / "branding",
        image_path=tmp_path / "profiles" / "lounge" / "idle-branding.jpg",
        allow_inherit_venue=True,
    )
    assert prof_store.get_state()["venueMode"] == ""

    # Explicit "default" is preserved on profiles (to allow overriding a global "club" mode)
    st = prof_store.save_meta(venue_mode="default", brand_color_a="#112233")
    assert st["venueMode"] == "default"
    assert st["brandColorA"] == "#112233"

    # Empty string reverts profile venueMode to inherit ("")
    st2 = prof_store.save_meta(venue_mode="")
    assert st2["venueMode"] == ""

    # Validation guards
    with pytest.raises(BrandingAtlasError) as exc_hex:
        prof_store.save_meta(brand_color_a="not-hex")
    assert exc_hex.value.status_code == 400

    with pytest.raises(BrandingAtlasError) as exc_venue:
        prof_store.save_meta(venue_mode="spaceship")
    assert exc_venue.value.status_code == 400

    with pytest.raises(BrandingAtlasError) as exc_slot:
        prof_store.get_slot("avatar")
    assert exc_slot.value.status_code == 404

    oversized_b64 = base64.b64encode(b"\xff\xd8\xff" + (b"\x00" * (2 * 1024 * 1024 + 64))).decode("ascii")
    with pytest.raises(BrandingAtlasError) as exc_big:
        prof_store.save_atlas(slot_updates={"poster": oversized_b64})
    assert exc_big.value.status_code == 413


# ---------------------------------------------------------------------------
# 2. Global Endpoints & config.json Schema Validation
# ---------------------------------------------------------------------------


def test_global_default_branding_studio_endpoints_and_config_schema(tmp_path: Path) -> None:
    app, data_dir = _make_app(tmp_path)
    cfg_validator = _config_validator()
    logo_b64 = "data:image/png;base64," + base64.b64encode(
        _make_solid_png(128, 128, (200, 30, 80, 255))
    ).decode("ascii")
    poster_b64 = base64.b64encode(_make_solid_jpeg(256, 256, (30, 190, 90))).decode("ascii")

    with TestClient(app) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}

        # Auth required on internal endpoints
        assert client.get("/api/v1/internal/branding").status_code == 403
        assert client.post("/api/v1/internal/branding/atlas", json={}).status_code == 403
        assert client.post("/api/v1/internal/branding/meta", json={}).status_code == 403

        # Initial /config.json defaults validate against schema
        cfg0 = client.get("/api/v1/config.json").json()
        cfg_validator.validate(cfg0)
        assert cfg0["idleBrandingLayout"] == "single"
        assert cfg0["defaultVenueMode"] == "default"
        assert cfg0["defaultBrandColorA"] == ""
        assert cfg0["defaultBrandColorB"] == ""
        assert cfg0["defaultEventTitle"] == ""
        assert cfg0["defaultEventTicker"] == ""

        # POST /internal/branding/atlas
        r_atlas = client.post(
            "/api/v1/internal/branding/atlas",
            headers=auth,
            json={
                "logoBase64": logo_b64,
                "posterBase64": poster_b64,
                "venueMode": "club",
                "brandColorA": "#00e5ff",
                "brandColorB": "#ff1fad",
                "eventTitle": "Mainstage Saturday",
                "eventTicker": "Doors open 21:00 UTC",
            },
        )
        assert r_atlas.status_code == 200
        j_atlas = r_atlas.json()
        assert j_atlas["ok"] is True
        assert j_atlas["hasIdleBranding"] is True
        assert j_atlas["brandingLayout"] == "atlas2048"
        assert j_atlas["venueMode"] == "club"
        assert j_atlas["brandColorA"] == "#00E5FF"
        assert j_atlas["brandColorB"] == "#FF1FAD"
        assert j_atlas["slots"] == ["logo", "poster"]

        # GET /internal/branding reflects persisted state
        r_get = client.get("/api/v1/internal/branding", headers=auth)
        assert r_get.status_code == 200
        assert r_get.json()["idleBrandingVersion"] == j_atlas["idleBrandingVersion"]
        assert r_get.json()["slots"] == ["logo", "poster"]

        # GET /api/v1/config.json exposes additive v2.7.3 defaults & validates schema
        cfg1 = client.get("/api/v1/config.json").json()
        cfg_validator.validate(cfg1)
        assert cfg1["hasIdleBranding"] is True
        assert cfg1["idleBrandingVersion"] == j_atlas["idleBrandingVersion"]
        assert cfg1["idleBrandingLayout"] == "atlas2048"
        assert cfg1["defaultVenueMode"] == "club"
        assert cfg1["defaultBrandColorA"] == "#00E5FF"
        assert cfg1["defaultBrandColorB"] == "#FF1FAD"
        assert cfg1["defaultEventTitle"] == "Mainstage Saturday"
        assert cfg1["defaultEventTicker"] == "Doors open 21:00 UTC"

        # Public slot endpoints: GET, HEAD, ETag/W-ETag 304, 404
        s_logo = client.get("/api/v1/branding/slot/logo")
        assert s_logo.status_code == 200
        assert s_logo.headers["content-type"] == "image/png"
        etag = s_logo.headers["etag"]
        assert client.head("/api/v1/branding/slot/logo").headers["content-length"] == str(len(s_logo.content))
        assert client.get("/api/v1/branding/slot/logo", headers={"If-None-Match": etag}).status_code == 304
        assert client.get("/api/v1/branding/slot/logo", headers={"If-None-Match": f"W/{etag}"}).status_code == 304
        assert client.get("/api/v1/branding/slot/banner").status_code == 404
        assert client.get("/api/v1/branding/slot/invalid").status_code == 404

        # POST /internal/branding/meta recomposes atlas2048 & updates version
        r_meta = client.post(
            "/api/v1/internal/branding/meta",
            headers=auth,
            json={"venueMode": "expo", "eventTitle": "VR Expo 2027"},
        )
        assert r_meta.status_code == 200
        assert r_meta.json()["brandingLayout"] == "atlas2048"
        assert r_meta.json()["venueMode"] == "expo"
        assert r_meta.json()["idleBrandingVersion"] != j_atlas["idleBrandingVersion"]

        # Invalid payloads -> 400
        assert client.post("/api/v1/internal/branding/meta", headers=auth, json={"venueMode": "bogus"}).status_code == 400
        assert client.post("/api/v1/internal/branding/meta", headers=auth, json={"brandColorA": "123"}).status_code == 400
        assert client.post("/api/v1/internal/branding/meta", headers=auth, json={"eventTitle": "x" * 81}).status_code == 400
        assert client.post("/api/v1/internal/branding/meta", headers=auth, json={"eventTicker": "x" * 161}).status_code == 400

        # Legacy POST /internal/branding/idle stays synced & switches layout back to "single"
        r_leg = client.post(
            "/api/v1/internal/branding/idle",
            headers=auth,
            json={"imageBase64": poster_b64},
        )
        assert r_leg.status_code == 200
        assert r_leg.json()["brandingLayout"] == "single"
        assert client.get("/api/v1/branding/slot/logo").status_code == 404
        cfg2 = client.get("/api/v1/config.json").json()
        cfg_validator.validate(cfg2)
        assert cfg2["idleBrandingLayout"] == "single"
        assert cfg2["defaultVenueMode"] == "expo"

        # Legacy DELETE /internal/branding/idle clears everything & preserves exact contract
        r_del = client.delete("/api/v1/internal/branding/idle", headers=auth)
        assert r_del.status_code == 200
        assert r_del.json() == {"ok": True, "hasIdleBranding": False}
        cfg3 = client.get("/api/v1/config.json").json()
        assert cfg3["hasIdleBranding"] is False
        assert cfg3["defaultVenueMode"] == "default"
        assert cfg3["defaultEventTitle"] == ""


# ---------------------------------------------------------------------------
# 3. World Profile Inheritance, Slot Fallback & Override Endpoints
# ---------------------------------------------------------------------------


def test_world_profile_branding_inheritance_and_overrides(tmp_path: Path) -> None:
    app, data_dir = _make_app(tmp_path)
    cfg_validator = _config_validator()
    global_logo_b64 = base64.b64encode(_make_solid_png(96, 96, (0, 200, 255, 255))).decode("ascii")
    prof_poster_b64 = base64.b64encode(_make_solid_jpeg(256, 256, (240, 120, 20))).decode("ascii")

    with TestClient(app) as client:
        token = (data_dir / ".internal-token").read_text(encoding="utf-8").strip()
        auth = {"X-VRVideo-Internal-Token": token}

        # Configure Global Studio Defaults
        assert (
            client.post(
                "/api/v1/internal/branding/atlas",
                headers=auth,
                json={
                    "logoBase64": global_logo_b64,
                    "venueMode": "club",
                    "brandColorA": "#00E5FF",
                    "brandColorB": "#FF1FAD",
                    "eventTitle": "Global Club",
                    "eventTicker": "Global Ticker",
                },
            ).status_code
            == 200
        )

        # Create profile "chill-bar"
        assert (
            client.post(
                "/api/v1/internal/profiles",
                headers=auth,
                json={"slug": "chill-bar", "name": "Chill Bar"},
            ).status_code
            == 200
        )

        # 1) Profile with no overrides inherits ALL global branding & theme
        pcfg1 = client.get("/api/v1/profiles/chill-bar/config.json").json()
        cfg_validator.validate(pcfg1)
        assert pcfg1["hasIdleBranding"] is True
        assert pcfg1["idleBrandingLayout"] == "atlas2048"
        assert pcfg1["defaultVenueMode"] == "club"
        assert pcfg1["defaultBrandColorA"] == "#00E5FF"
        assert pcfg1["defaultBrandColorB"] == "#FF1FAD"
        assert pcfg1["defaultEventTitle"] == "Global Club"
        assert pcfg1["defaultEventTicker"] == "Global Ticker"

        # Profile idle.jpg HEAD/GET/ETag/W-ETag work with global fallback
        p_idle = client.get("/api/v1/profiles/chill-bar/branding/idle.jpg")
        assert p_idle.status_code == 200
        p_head = client.head("/api/v1/profiles/chill-bar/branding/idle.jpg")
        assert p_head.status_code == 200
        assert p_head.headers["content-length"] == str(len(p_idle.content))
        p_etag = p_idle.headers["etag"]
        assert client.get("/api/v1/profiles/chill-bar/branding/idle.jpg", headers={"If-None-Match": p_etag}).status_code == 304
        assert client.get("/api/v1/profiles/chill-bar/branding/idle.jpg", headers={"If-None-Match": f"W/{p_etag}"}).status_code == 304

        # Profile slot endpoint: default falls back to global, ?own=1 returns 404
        assert client.get("/api/v1/profiles/chill-bar/branding/slot/logo").status_code == 200
        assert client.get("/api/v1/profiles/chill-bar/branding/slot/logo?own=1").status_code == 404

        # 2) Partial profile theme override: explicit venueMode="default" + brandColorA override Global;
        #    brandColorB, eventTitle, eventTicker & image STILL inherit Global!
        r_pmeta = client.post(
            "/api/v1/internal/profiles/chill-bar/branding/meta",
            headers=auth,
            json={"venueMode": "default", "brandColorA": "#F59E0B"},
        )
        assert r_pmeta.status_code == 200
        assert r_pmeta.json()["venueMode"] == "default"
        pcfg2 = client.get("/api/v1/profiles/chill-bar/config.json").json()
        cfg_validator.validate(pcfg2)
        assert pcfg2["defaultVenueMode"] == "default"
        assert pcfg2["defaultBrandColorA"] == "#F59E0B"
        assert pcfg2["defaultBrandColorB"] == "#FF1FAD"
        assert pcfg2["defaultEventTitle"] == "Global Club"
        assert pcfg2["idleBrandingLayout"] == "atlas2048"

        # 3) Profile studio atlas upload overrides image & slots
        r_patlas = client.post(
            "/api/v1/internal/profiles/chill-bar/branding/atlas",
            headers=auth,
            json={
                "posterBase64": prof_poster_b64,
                "venueMode": "bar",
                "eventTitle": "Chill Bar Live",
            },
        )
        assert r_patlas.status_code == 200
        assert r_patlas.json()["slots"] == ["poster"]
        assert client.get("/api/v1/profiles/chill-bar/branding/slot/poster?own=1").status_code == 200
        assert client.get("/api/v1/profiles/chill-bar/branding/slot/logo?own=1").status_code == 404
        # Profile now has its own atlas, so non-own slot/logo does not leak global logo
        assert client.get("/api/v1/profiles/chill-bar/branding/slot/logo").status_code == 404

        pcfg3 = client.get("/api/v1/profiles/chill-bar/config.json").json()
        assert pcfg3["defaultVenueMode"] == "bar"
        assert pcfg3["defaultEventTitle"] == "Chill Bar Live"
        assert pcfg3["idleBrandingVersion"] != pcfg1["idleBrandingVersion"]

        # Internal profile list exposes studio fields
        listed = client.get("/api/v1/internal/profiles", headers=auth).json()["profiles"]
        assert len(listed) == 1
        assert listed[0]["idleBrandingLayout"] == "atlas2048"
        assert listed[0]["venueMode"] == "bar"
        assert listed[0]["brandColorA"] == "#F59E0B"
        assert listed[0]["eventTitle"] == "Chill Bar Live"
        assert listed[0]["brandingSlots"] == ["poster"]
        assert "poster" in listed[0]["slotVersions"]

        # 4) Clear profile branding -> reverts cleanly back to Global inheritance
        assert client.delete("/api/v1/internal/profiles/chill-bar/branding", headers=auth).status_code == 200
        pcfg4 = client.get("/api/v1/profiles/chill-bar/config.json").json()
        assert pcfg4["defaultVenueMode"] == "club"
        assert pcfg4["defaultBrandColorA"] == "#00E5FF"
        assert pcfg4["defaultEventTitle"] == "Global Club"
        assert client.get("/api/v1/profiles/chill-bar/branding/idle.jpg").headers["etag"] == p_etag

        # 5) Delete profile removes directory cleanly
        assert client.delete("/api/v1/internal/profiles/chill-bar", headers=auth).status_code == 200
        assert not (data_dir / "profiles" / "chill-bar").exists()
        assert client.get("/api/v1/profiles/chill-bar/branding/idle.jpg").status_code == 404

    # Direct WorldProfileManager helper check
    pm = WorldProfileManager(tmp_path / "pm_only")
    pm.upsert_profile(WorldProfile(slug="alpha", name="Alpha"))
    with pytest.raises(ProfileError):
        pm.get_branding_state("missing-slug")


# ---------------------------------------------------------------------------
# 4. NS8 Imageroot Backup Include & Cluster Actions (manage-branding, manage-profiles, get-configuration)
# ---------------------------------------------------------------------------


def test_ns8_state_include_and_cluster_actions_e2e(tmp_path: Path) -> None:
    state_include = (IMAGEROOT / "etc" / "state-include.conf").read_text(encoding="utf-8").splitlines()
    assert "state/data/branding" in state_include
    assert "state/data/profiles" in state_include

    tmp_home = tmp_path / "home"
    data_dir = tmp_home / ".config" / "state" / "data"
    ytdlp_dir = tmp_home / ".config" / "state" / "ytdlp"
    updater = YtdlpUpdater(ytdlp_dir)
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_StubResolver(updater),
        updater=updater,
        enable_background_tasks=False,
    )

    logo_b64 = base64.b64encode(_make_solid_png(64, 64, (220, 50, 90, 255))).decode("ascii")
    poster_b64 = base64.b64encode(_make_solid_jpeg(128, 128, (30, 180, 90))).decode("ascii")

    with TestClient(app) as client, _TestClientBridgeServer(client) as srv:
        # manage-branding: save-studio -> get -> save-meta -> get-configuration/20read -> upload -> clear
        r_studio = _run_action_script(
            tmp_home,
            "manage-branding/10run",
            stdin_data={
                "action": "save-studio",
                "logoBase64": logo_b64,
                "venueMode": "panel",
                "brandColorA": "#38BDF8",
                "brandColorB": "#818CF8",
                "eventTitle": "Keynote Hall",
                "eventTicker": "Live Q&A",
            },
            tcp_port=srv.port,
        )
        assert r_studio.returncode == 0, r_studio.stderr
        j_studio = json.loads(r_studio.stdout)
        assert j_studio["ok"] is True
        assert j_studio["brandingLayout"] == "atlas2048"
        assert j_studio["slots"] == ["logo"]

        r_get = _run_action_script(
            tmp_home,
            "manage-branding/10run",
            stdin_data={"action": "get"},
            tcp_port=srv.port,
        )
        assert r_get.returncode == 0, r_get.stderr
        assert json.loads(r_get.stdout)["eventTitle"] == "Keynote Hall"

        r_meta = _run_action_script(
            tmp_home,
            "manage-branding/10run",
            stdin_data={"action": "save-meta", "venueMode": "cinema", "eventTitle": "Film Night"},
            tcp_port=srv.port,
        )
        assert r_meta.returncode == 0, r_meta.stderr
        j_meta = json.loads(r_meta.stdout)
        assert j_meta["venueMode"] == "cinema"
        assert j_meta["brandingLayout"] == "atlas2048"

        # get-configuration/20read emits compact globalBranding dict
        r_cfg = _run_action_script(tmp_home, "get-configuration/20read")
        assert r_cfg.returncode == 0, r_cfg.stderr
        cfg_out = json.loads(r_cfg.stdout)
        assert cfg_out["hasIdleBranding"] is True
        gb = cfg_out["globalBranding"]
        assert gb["hasIdleBranding"] is True
        assert gb["brandingLayout"] == "atlas2048"
        assert gb["venueMode"] == "cinema"
        assert gb["brandColorA"] == "#38BDF8"
        assert gb["eventTitle"] == "Film Night"
        assert gb["slots"] == ["logo"]
        assert "logo" in gb["slotVersions"]

        # manage-profiles: save -> save-branding-studio -> save-branding-meta -> list -> clear-branding
        assert json.loads(
            _run_action_script(
                tmp_home,
                "manage-profiles/10run",
                stdin_data={"action": "save", "slug": "stage-one", "name": "Stage One"},
                tcp_port=srv.port,
            ).stdout
        )["ok"] is True

        r_ps = _run_action_script(
            tmp_home,
            "manage-profiles/10run",
            stdin_data={
                "action": "save-branding-studio",
                "slug": "stage-one",
                "posterBase64": poster_b64,
                "venueMode": "karaoke",
                "eventTitle": "Stage One Karaoke",
            },
            tcp_port=srv.port,
        )
        assert r_ps.returncode == 0, r_ps.stderr
        j_ps = json.loads(r_ps.stdout)
        assert j_ps["ok"] is True
        assert j_ps["brandingLayout"] == "atlas2048"
        assert j_ps["slots"] == ["poster"]

        r_pm = _run_action_script(
            tmp_home,
            "manage-profiles/10run",
            stdin_data={
                "action": "save-branding-meta",
                "slug": "stage-one",
                "venueMode": "",
                "brandColorA": "#10B981",
            },
            tcp_port=srv.port,
        )
        assert r_pm.returncode == 0, r_pm.stderr
        assert json.loads(r_pm.stdout)["venueMode"] == ""
        assert json.loads(r_pm.stdout)["brandColorA"] == "#10B981"

        r_plist = _run_action_script(
            tmp_home,
            "manage-profiles/10run",
            stdin_data={"action": "list"},
            tcp_port=srv.port,
        )
        assert r_plist.returncode == 0, r_plist.stderr
        prof_row = json.loads(r_plist.stdout)["profiles"][0]
        assert prof_row["idleBrandingLayout"] == "atlas2048"
        assert prof_row["venueMode"] == ""
        assert prof_row["brandColorA"] == "#10B981"
        assert prof_row["brandingSlots"] == ["poster"]

        # Legacy upload & online clear via manage-branding
        r_up = _run_action_script(
            tmp_home,
            "manage-branding/10run",
            stdin_data={"action": "upload", "imageBase64": poster_b64},
            tcp_port=srv.port,
        )
        assert r_up.returncode == 0, r_up.stderr
        assert json.loads(r_up.stdout)["brandingLayout"] == "single"

        r_clr = _run_action_script(
            tmp_home,
            "manage-branding/10run",
            stdin_data={"action": "clear"},
            tcp_port=srv.port,
        )
        assert r_clr.returncode == 0, r_clr.stderr
        assert json.loads(r_clr.stdout)["hasIdleBranding"] is False

    # Offline fallback cleanup for both manage-branding clear & manage-profiles clear-branding
    (data_dir / "branding" / "slots").mkdir(parents=True, exist_ok=True)
    (data_dir / "branding" / "meta.json").write_text("{}", encoding="utf-8")
    (data_dir / "idle-branding.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    r_off_global = _run_action_script(
        tmp_home,
        "manage-branding/10run",
        stdin_data={"action": "clear"},
        tcp_port=0,
    )
    assert r_off_global.returncode == 0
    assert json.loads(r_off_global.stdout)["offlineFallback"] is True
    assert not (data_dir / "idle-branding.jpg").exists()
    assert not (data_dir / "branding").exists()

    prof_branding_dir = data_dir / "profiles" / "stage-one" / "branding"
    (prof_branding_dir / "slots").mkdir(parents=True, exist_ok=True)
    (prof_branding_dir / "meta.json").write_text("{}", encoding="utf-8")
    (data_dir / "profiles" / "stage-one" / "idle-branding.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    r_off_prof = _run_action_script(
        tmp_home,
        "manage-profiles/10run",
        stdin_data={"action": "clear-branding", "slug": "stage-one"},
        tcp_port=0,
    )
    assert r_off_prof.returncode == 0
    assert json.loads(r_off_prof.stdout)["offlineFallback"] is True
    assert not (data_dir / "profiles" / "stage-one" / "idle-branding.jpg").exists()
    assert not prof_branding_dir.exists()


def test_v270_version_constants_ui_and_sw(tmp_path: Path) -> None:
    assert SERVER_VERSION == "3.0.7"
    assert PROTOCOL_VERSION == 1

    ui_pkg = json.loads((NS8_ROOT / "ui" / "package.json").read_text(encoding="utf-8"))
    assert ui_pkg["version"] == "3.0.7"

    ui_lock = json.loads((NS8_ROOT / "ui" / "package-lock.json").read_text(encoding="utf-8"))
    assert ui_lock["version"] == "3.0.7"
    assert ui_lock["packages"][""]["version"] == "3.0.7"
    assert ui_pkg.get("dependencies", {}) == ui_lock["packages"][""].get("dependencies", {})
    assert ui_pkg.get("devDependencies", {}) == ui_lock["packages"][""].get("devDependencies", {})

    app, _ = _make_app(tmp_path)
    with TestClient(app) as client:
        assert client.get("/api/v1/health").json()["serverVersion"] == "3.0.7"
        assert client.get("/api/v1/config.json").json()["serverVersion"] == "3.0.7"
        sw = client.get("/sw.js")
        assert sw.status_code == 200
        assert "VR-Video v3.0.7" in sw.text
        assert "vrvideo-shell-v2132" in sw.text
