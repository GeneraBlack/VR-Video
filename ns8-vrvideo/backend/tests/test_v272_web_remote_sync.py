"""v2.7.2 tests: Synced Room Display & Show Controls (schema, RoomManager, /meta API, Smartphone PWA)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, ValidationError

from app.main import create_app
from app.models import ServerSettings
from app.portal_html import PORTAL_HTML
from app.resolver import MediaResolver, ResolvedStream
from app.rooms import (
    RoomError,
    RoomManager,
    RoomPinError,
    compute_room_pin_tag,
    normalize_ambilight_preset,
    normalize_aspect_mode,
    normalize_lightshow_preset,
    normalize_stereo_mode,
    normalize_visualizer_mode,
)
from app.store import StateStore
from app.updater import YtdlpUpdater

REPO_ROOT = Path(__file__).resolve().parents[3]
SCHEMAS_DIR = REPO_ROOT / "protocol" / "v1" / "schemas"
EXPECTED_LOCALES = ("en", "de", "ja", "fr", "es")
FORBIDDEN_XSS_SINKS = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write")


def _validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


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


def _make_app(
    tmp_path: Path,
    *,
    settings: ServerSettings | None = None,
    room_manager: RoomManager | None = None,
):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    if settings is not None:
        StateStore(data_dir).save_settings(settings)
    updater = YtdlpUpdater(ytdlp_dir)
    return create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=_StubResolver(updater),
        updater=updater,
        room_manager=room_manager,
        enable_background_tasks=False,
    )


# ---------------------------------------------------------------------------
# 1. Protocol v1 room_state.schema.json Validation
# ---------------------------------------------------------------------------


def test_room_state_schema_accepts_display_controls_and_preserves_legacy() -> None:
    validator = _validator("room_state")

    legacy_payload = {
        "protocolVersion": 1,
        "room": 0,
        "revision": 1,
        "updatedAt": "2026-12-15T12:00:00Z",
        "items": [],
    }
    validator.validate(legacy_payload)

    full_payload = {
        **legacy_payload,
        "visualizerMode": "synthwave",
        "lightshowPreset": "rave",
        "stereoMode": "over_under",
        "aspectMode": "21:9",
        "ambilightPreset": "vivid",
        "displaySeq": 4,
        "displayPinTag": "deadbeef",
    }
    validator.validate(full_payload)

    for bad_field, bad_val in (
        ("visualizerMode", "unknown"),
        ("lightshowPreset", "disco"),
        ("stereoMode", "ou"),
        ("aspectMode", "16_9"),
        ("ambilightPreset", "bright"),
        ("displaySeq", -1),
        ("displayPinTag", "x" * 33),
    ):
        bad = {**full_payload, bad_field: bad_val}
        with pytest.raises(ValidationError):
            validator.validate(bad)


# ---------------------------------------------------------------------------
# 2. Normalizers & RoomManager Unit Tests
# ---------------------------------------------------------------------------


def test_display_normalizers_and_aliases() -> None:
    assert normalize_visualizer_mode("  SYNTHWAVE ") == "synthwave"
    assert normalize_visualizer_mode("") == "inherit"
    assert normalize_lightshow_preset("  Strobe ") == "strobe"
    assert normalize_stereo_mode("OU") == "over_under"
    assert normalize_stereo_mode("Over-Under") == "over_under"
    assert normalize_stereo_mode("SBS") == "sbs"
    assert normalize_aspect_mode("16_9") == "16:9"
    assert normalize_aspect_mode("21_9") == "21:9"
    assert normalize_aspect_mode("4_3") == "4:3"
    assert normalize_aspect_mode("9_16") == "9:16"
    assert normalize_aspect_mode(" FILL ") == "fill"
    assert normalize_ambilight_preset(" VIVID ") == "vivid"

    with pytest.raises(RoomError):
        normalize_visualizer_mode("kaleidoscope")
    with pytest.raises(RoomError):
        normalize_lightshow_preset("party")
    with pytest.raises(RoomError):
        normalize_stereo_mode("vr180")
    with pytest.raises(RoomError):
        normalize_aspect_mode("3:2")
    with pytest.raises(RoomError):
        normalize_ambilight_preset("ultra")


def test_room_manager_display_controls_seq_pin_tag_and_reset() -> None:
    now_mono = [100.0]
    mgr = RoomManager(clock=lambda: now_mono[0], abandoned_clear_seconds=300.0)

    init_state = mgr.get_state(2, mark_polled=False)
    assert init_state["visualizerMode"] == "inherit"
    assert init_state["lightshowPreset"] == "inherit"
    assert init_state["stereoMode"] == "inherit"
    assert init_state["aspectMode"] == "inherit"
    assert init_state["ambilightPreset"] == "inherit"
    assert init_state["displaySeq"] == 0
    assert init_state["displayPinTag"] == ""

    # First change increments displaySeq and revision
    res1 = mgr.set_room_display_controls(
        2,
        visualizer_mode="Plasma",
        lightshow_preset="laser",
        stereo_mode="ou",
        aspect_mode="16_9",
        ambilight_preset="subtle",
    )
    assert res1["displaySeq"] == 1
    assert res1["displayPinTag"] == ""
    assert res1["visualizerMode"] == "plasma"
    assert res1["stereoMode"] == "over_under"
    assert res1["aspectMode"] == "16:9"

    # Idempotent re-submission does NOT increment displaySeq or revision
    rev_before = res1["revision"]
    res_same = mgr.set_room_display_controls(2, visualizer_mode="plasma", stereo_mode="over_under")
    assert res_same["displaySeq"] == 1
    assert res_same["revision"] == rev_before

    # Locking room with PIN updates displayPinTag and gates future changes
    assert mgr.set_pin(2, "4321") is True
    st_after_pin = mgr.get_state(2, mark_polled=False)
    assert st_after_pin["displayPinTag"] == compute_room_pin_tag(2, 1, "4321")

    with pytest.raises(RoomPinError):
        mgr.set_room_display_controls(2, ambilight_preset="vivid", pin="0000")

    res2 = mgr.set_room_display_controls(2, ambilight_preset="vivid", pin="4321")
    assert res2["displaySeq"] == 2
    assert res2["displayPinTag"] == compute_room_pin_tag(2, 2, "4321")

    # Invalid input does not mutate existing state
    with pytest.raises(RoomError):
        mgr.set_room_display_controls(2, visualizer_mode="invalid", pin="4321")
    assert mgr.get_state(2, mark_polled=False)["visualizerMode"] == "plasma"
    assert mgr.get_state(2, mark_polled=False)["displaySeq"] == 2

    # clear_room resets all display controls back to inherit/0
    mgr.clear_room(2, pin="4321")
    cleared_state = mgr.get_state(2, mark_polled=False)
    assert cleared_state["visualizerMode"] == "inherit"
    assert cleared_state["lightshowPreset"] == "inherit"
    assert cleared_state["stereoMode"] == "inherit"
    assert cleared_state["aspectMode"] == "inherit"
    assert cleared_state["ambilightPreset"] == "inherit"
    assert cleared_state["displaySeq"] == 0
    assert cleared_state["displayPinTag"] == ""


# ---------------------------------------------------------------------------
# 3. FastAPI /meta & /state.json Integration Tests
# ---------------------------------------------------------------------------


def test_meta_api_persists_display_controls_pin_host_only_and_state_json(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    validator = _validator("room_state")

    with TestClient(app, client=("127.0.0.1", 50000)) as client:
        # Unconfigured room emits clean defaults conforming to schema
        st0 = client.get("/api/v1/rooms/7/state.json?peek=1")
        assert st0.status_code == 200
        j0 = st0.json()
        validator.validate(j0)
        assert j0["displaySeq"] == 0
        assert j0["visualizerMode"] == "inherit"

        # Lock room 7 with PIN + enable hostOnlyControl
        assert client.post("/api/v1/rooms/7/pin", json={"pin": "9876"}).status_code == 200
        assert (
            client.post(
                "/api/v1/rooms/7/meta",
                json={"hostOnlyControl": True, "label": "Club Main", "pin": "9876"},
            ).status_code
            == 200
        )

        # Guest without PIN or wrong PIN cannot change display controls (403)
        assert (
            client.post(
                "/api/v1/rooms/7/meta",
                json={"visualizerMode": "rave"},  # invalid enum or missing PIN
            ).status_code
            in (400, 403)
        )
        r_no_pin = client.post(
            "/api/v1/rooms/7/meta",
            json={"visualizerMode": "synthwave", "lightshowPreset": "rave"},
        )
        assert r_no_pin.status_code == 403

        r_bad_pin = client.post(
            "/api/v1/rooms/7/meta",
            json={"visualizerMode": "synthwave", "pin": "1111"},
        )
        assert r_bad_pin.status_code == 403

        # Host with valid PIN updates all 5 controls using mixed case & aliases
        r_ok = client.post(
            "/api/v1/rooms/7/meta",
            json={
                "visualizerMode": "  SYNTHWAVE ",
                "lightshowPreset": "RAVE",
                "stereoMode": "OU",
                "aspectMode": "21_9",
                "ambilightPreset": "Vivid",
                "pin": "9876",
            },
        )
        assert r_ok.status_code == 200
        assert "9876" not in r_ok.text
        body = r_ok.json()
        assert body["ok"] is True
        assert body["visualizerMode"] == "synthwave"
        assert body["lightshowPreset"] == "rave"
        assert body["stereoMode"] == "over_under"
        assert body["aspectMode"] == "21:9"
        assert body["ambilightPreset"] == "vivid"
        assert body["displaySeq"] == 1
        assert body["displayPinTag"] == compute_room_pin_tag(7, 1, "9876")
        assert body["roomLabel"] == "Club Main"
        assert body["hostOnlyControl"] is True
        validator.validate(body["state"])

        # state.json reflects normalized values and passes schema
        st1 = client.get("/api/v1/rooms/7/state.json").json()
        validator.validate(st1)
        assert st1["visualizerMode"] == "synthwave"
        assert st1["lightshowPreset"] == "rave"
        assert st1["stereoMode"] == "over_under"
        assert st1["aspectMode"] == "21:9"
        assert st1["ambilightPreset"] == "vivid"
        assert st1["displaySeq"] == 1
        assert st1["displayPinTag"] == compute_room_pin_tag(7, 1, "9876")

        # Partial update preserves other 4 fields & increments displaySeq to 2
        r_partial = client.post(
            "/api/v1/rooms/7/meta",
            json={"aspectMode": "16:9", "pin": "9876"},
        )
        assert r_partial.status_code == 200
        b2 = r_partial.json()
        assert b2["displaySeq"] == 2
        assert b2["aspectMode"] == "16:9"
        assert b2["visualizerMode"] == "synthwave"
        assert b2["displayPinTag"] == compute_room_pin_tag(7, 2, "9876")

        # Invalid display value returns 400
        r_invalid = client.post(
            "/api/v1/rooms/7/meta",
            json={"stereoMode": "holo3d", "pin": "9876"},
        )
        assert r_invalid.status_code == 400

        # Clearing room resets display controls cleanly
        r_del = client.delete("/api/v1/rooms/7?pin=9876")
        assert r_del.status_code == 200
        st2 = client.get("/api/v1/rooms/7/state.json?peek=1").json()
        validator.validate(st2)
        assert st2["displaySeq"] == 0
        assert st2["visualizerMode"] == "inherit"
        assert st2["displayPinTag"] == ""


# ---------------------------------------------------------------------------
# 4. Smartphone PWA HTML, i18n Parity & PIN-Gating Runtime Tests
# ---------------------------------------------------------------------------


class _DisplayHtmlCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.display_options: dict[str, list[str]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k: (v or "") for k, v in attrs}
        el_id = attr_map.get("id", "")
        if el_id:
            self.ids.add(el_id)
        field = attr_map.get("data-display-field")
        val = attr_map.get("data-display-val")
        if field and val:
            self.display_options.setdefault(field, []).append(val)


def test_pwa_display_controls_markup_i18n_and_pin_gating(tmp_path: Path) -> None:
    for sink in FORBIDDEN_XSS_SINKS:
        assert sink not in PORTAL_HTML

    collector = _DisplayHtmlCollector()
    collector.feed(PORTAL_HTML)

    for required_id in (
        "roomDisplayStudioWrap",
        "roomDisplaySeqBadge",
        "displayVisChips",
        "displayLightshowChips",
        "displayAmbilightChips",
        "displayStereoChips",
        "displayAspectChips",
        "roomDisplayResetBtn",
        "roomDisplayPinNote",
        "roomDisplayMsg",
    ):
        assert required_id in collector.ids, f"Missing display UI element #{required_id}"

    assert collector.display_options == {
        "visualizerMode": ["inherit", "spectrum", "radial", "wave", "synthwave", "plasma"],
        "lightshowPreset": ["inherit", "auto", "rave", "laser", "chill", "strobe", "off"],
        "ambilightPreset": ["inherit", "off", "subtle", "vivid"],
        "stereoMode": ["inherit", "2d", "sbs", "over_under"],
        "aspectMode": ["inherit", "auto", "16:9", "21:9", "4:3", "9:16", "fill"],
    }

    script_match = re.search(r"<script>(.*?)</script>", PORTAL_HTML, re.S)
    assert script_match is not None
    script_src = script_match.group(1)

    node_bin = shutil.which("node")
    assert node_bin, "Node.js is required to validate PORTAL_HTML JS"
    js_file = tmp_path / "portal_v272_syntax.js"
    js_file.write_text(script_src, encoding="utf-8")
    check_proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
    assert check_proc.returncode == 0, f"node --check failed: {check_proc.stderr}"

    # Verify i18n keys for display controls exist in all 5 locales with distinct labels
    i18n_match = re.search(r"var\s+I18N\s*=\s*(\{.*?\n\s*\});", script_src, re.S)
    assert i18n_match is not None
    extract_js = tmp_path / "extract_i18n_v272.js"
    extract_js.write_text(
        f"const I18N = {i18n_match.group(1)};\nprocess.stdout.write(JSON.stringify(I18N));\n",
        encoding="utf-8",
    )
    i18n_proc = subprocess.run([node_bin, str(extract_js)], capture_output=True, text=True, encoding="utf-8")
    assert i18n_proc.returncode == 0
    i18n_dict = json.loads(i18n_proc.stdout)
    assert set(i18n_dict.keys()) == set(EXPECTED_LOCALES)
    for key in ("roomDisplayHeading", "displayVisLabel", "displayLightshowLabel", "roomDisplayResetBtn"):
        assert len({i18n_dict[lang][key] for lang in EXPECTED_LOCALES}) == 5
