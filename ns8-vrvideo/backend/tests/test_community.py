import json
import os
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app.community import PORTAL_HTML, hash_passcode, verify_passcode
from app.main import create_app
from app.models import ServerSettings
from app.resolver import MediaResolver
from app.store import StateStore
from app.updater import YtdlpUpdater

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"
IMAGEROOT = Path(__file__).resolve().parents[2] / "imageroot"


def _catalog_validator() -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / "catalog.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _make_client(tmp_path: Path, settings: ServerSettings) -> TestClient:
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(settings)
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = MediaResolver(updater, dns_resolver=lambda _: ["93.184.216.34"])
    app = create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )
    return TestClient(app)


def test_passcode_pbkdf2_hashing_and_constant_time_verification() -> None:
    hashed = hash_passcode("my-secret-pin")
    assert hashed.startswith("pbkdf2_sha256$")
    assert "my-secret-pin" not in hashed
    assert verify_passcode("my-secret-pin", hashed) is True
    assert verify_passcode("wrong-pin", hashed) is False
    assert verify_passcode("", "malformed-hash") is False


def test_public_portal_contains_no_innerhtml_and_strict_headers(tmp_path: Path) -> None:
    assert "innerHTML" not in PORTAL_HTML
    with _make_client(tmp_path, ServerSettings()) as client:
        resp = client.get("/")
        assert resp.status_code == 200
        assert "VR-Video — Globaler Katalog" in resp.text
        assert resp.headers["x-content-type-options"] == "nosniff"
        assert resp.headers["x-frame-options"] == "DENY"
        assert "frame-ancestors 'none'" in resp.headers["content-security-policy"]


def test_community_submit_live_catalog_dedupe_and_fifo_ring_buffer(tmp_path: Path) -> None:
    settings = ServerSettings(communityEnabled=True, communityMaxEntries=2, communityRateLimitPerHour=20)
    with _make_client(tmp_path, settings) as client:
        r1 = client.post(
            "/api/v1/community/submit",
            json={
                "url": "https://cdn.example.com/song1.mp3",
                "title": "Chill Track 1",
                "submittedBy": "Alice",
            },
        )
        assert r1.status_code == 201
        b1 = r1.json()
        assert b1["ok"] is True
        assert b1["alreadyExisted"] is False
        assert b1["slot"] >= 0
        assert b1["entry"]["mediaType"] == "audio"

        # Verify immediately live in VRChat catalog.json and playable on /api/v1/m/android/{slot}
        cat = client.get("/api/v1/catalog.json").json()
        _catalog_validator().validate(cat)
        comm_pl = [p for p in cat["playlists"] if p["id"] == "community"]
        assert len(comm_pl) == 1
        assert comm_pl[0]["items"][0]["title"] == "Chill Track 1"

        redir = client.get(f"/api/v1/m/android/{b1['slot']}", follow_redirects=False)
        assert redir.status_code == 302
        assert redir.headers["x-vrvideo-media-type"] == "audio"

        # YouTube canonical dedupe: watch?v= and youtu.be/ map to same entry
        r2 = client.post(
            "/api/v1/community/submit",
            json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "title": "YT Track"},
        )
        assert r2.status_code == 201
        r2_dup = client.post(
            "/api/v1/community/submit",
            json={"url": "https://youtu.be/dQw4w9WgXcQ?t=10", "title": "YT Track Updated"},
        )
        assert r2_dup.status_code == 201
        assert r2_dup.json()["alreadyExisted"] is True

        # Ring buffer cap (maxEntries=2): adding a 3rd unique item rotates oldest out
        r3 = client.post(
            "/api/v1/community/submit",
            json={"url": "https://cdn.example.com/video3.mp4", "title": "Video 3"},
        )
        assert r3.status_code == 201
        listing = client.get("/api/v1/community").json()
        assert listing["count"] == 2
        titles = [i["title"] for i in listing["items"]]
        assert titles == ["Video 3", "YT Track Updated"]


def test_community_abuse_cases_ssrf_passcode_bruteforce_and_ratelimit(tmp_path: Path) -> None:
    pw_hash = hash_passcode("club-42")
    settings = ServerSettings(
        communityEnabled=True,
        communityPasscodeHash=pw_hash,
        communityRateLimitPerHour=2,
    )
    with _make_client(tmp_path, settings) as client:
        # Hash must never leak in public endpoints
        for ep in ("/api/v1/community", "/api/v1/config.json", "/api/v1/health"):
            raw = client.get(ep).text
            assert "pbkdf2_sha256" not in raw
            assert "club-42" not in raw

        assert client.get("/api/v1/community").json()["passcodeRequired"] is True

        # SSRF blocked even with valid passcode
        ssrf = client.post(
            "/api/v1/community/submit",
            json={"url": "http://127.0.0.1:8080/internal", "passcode": "club-42"},
        )
        assert ssrf.status_code == 400
        assert ssrf.json()["error"]["code"] == "INVALID_URL"

        # Rate limit enforced (2 allowed per hour, 3rd returns 429)
        ok1 = client.post(
            "/api/v1/community/submit",
            json={"url": "https://cdn.example.com/ok1.mp3", "passcode": "club-42"},
        )
        assert ok1.status_code == 201
        limited = client.post(
            "/api/v1/community/submit",
            json={"url": "https://cdn.example.com/ok2.mp3", "passcode": "club-42"},
        )
        assert limited.status_code == 429

        # Wrong passcode returns 403, then brute-force lockout returns 429 after 5 failures
        for _ in range(5):
            bad = client.post(
                "/api/v1/community/submit",
                json={"url": "https://cdn.example.com/x.mp3", "passcode": "wrong"},
                headers={"x-forwarded-for": "203.0.113.5"},
            )
            assert bad.status_code == 403
        locked = client.post(
            "/api/v1/community/submit",
            json={"url": "https://cdn.example.com/x.mp3", "passcode": "club-42"},
            headers={"x-forwarded-for": "203.0.113.5"},
        )
        assert locked.status_code == 429


def test_community_disabled_rejects_submissions(tmp_path: Path) -> None:
    with _make_client(tmp_path, ServerSettings(communityEnabled=False)) as client:
        resp = client.post(
            "/api/v1/community/submit",
            json={"url": "https://cdn.example.com/a.mp3"},
        )
        assert resp.status_code == 403


def test_ns8_manage_community_moderation_action(tmp_path: Path) -> None:
    tmp_home = tmp_path / "home"
    data_dir = tmp_home / ".config" / "state" / "data"
    data_dir.mkdir(parents=True)
    comm_file = data_dir / "community.json"
    comm_file.write_text(
        json.dumps(
            {
                "entries": [
                    {"id": "aaa1", "url": "https://cdn.example.com/1.mp3", "title": "One", "mediaType": "audio"},
                    {"id": "bbb2", "url": "https://cdn.example.com/2.mp4", "title": "Two", "mediaType": "video"},
                ]
            }
        ),
        encoding="utf-8",
    )

    env = os.environ.copy()
    env["HOME"] = str(tmp_home)
    env["USERPROFILE"] = str(tmp_home)
    env["PYTHONPATH"] = str(IMAGEROOT / "pypkg")

    script = IMAGEROOT / "actions" / "manage-community" / "10run"
    del_res = subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps({"action": "delete", "id": "aaa1"}),
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    assert del_res.returncode == 0, del_res.stderr
    assert json.loads(del_res.stdout)["remaining"] == 1

    clr_res = subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps({"action": "clear"}),
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    assert clr_res.returncode == 0, clr_res.stderr
    assert json.loads(clr_res.stdout)["remaining"] == 0
