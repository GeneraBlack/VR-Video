import json
import time
from pathlib import Path

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from app.main import create_app
from app.models import PlaylistEntrySource, PlaylistSourceConfig, ServerSettings
from app.resolver import ExtractionError, MediaResolver, ResolvedStream
from app.store import StateStore
from app.updater import YtdlpUpdater

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "protocol" / "v1" / "schemas"


def schema_validator(name: str) -> Draft202012Validator:
    schema = json.loads((SCHEMAS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


class FakeResolver(MediaResolver):
    def __init__(self, updater: YtdlpUpdater) -> None:
        super().__init__(updater, dns_resolver=lambda _: ["93.184.216.34"])

    async def _extract_with_ytdlp(self, source_url, platform, settings, *, audio_only):
        if "fail-video" in source_url:
            raise ExtractionError("Simulated upstream failure")
        return ResolvedStream(
            stream_url=f"https://cdn.example.com/{platform}/resolved.mp4",
            media_type="audio" if audio_only else "video",
            content_type="audio/mpeg" if audio_only else "video/mp4",
            is_live=False,
            title="Fake Video",
            expires_at=time.monotonic() + 300,
            http_headers={},
        )

    async def expand_playlist(self, playlist_url, settings, *, max_items=50):
        return [
            PlaylistEntrySource(
                url="https://www.youtube.com/watch?v=yt1",
                title="YouTube Track 1",
                artist="Creator A",
                duration=180.0,
                mediaType="video",
            ),
            PlaylistEntrySource(
                url="https://cdn.example.com/chill.mp3",
                title="Chill MP3",
                artist="Lo-Fi",
                duration=210.0,
                mediaType="audio",
            ),
        ]


def build_test_app(tmp_path: Path, settings: ServerSettings | None = None):
    data_dir = tmp_path / "state"
    ytdlp_dir = tmp_path / "ytdlp"
    store = StateStore(data_dir)
    store.save_settings(settings or ServerSettings(notice="Live from NS8"))
    store.save_playlist_sources(
        [
            PlaylistSourceConfig(
                id="main-mix",
                title="Main Mix",
                kind="playlist",
                sourceUrl="https://www.youtube.com/playlist?list=PL123",
            )
        ]
    )
    updater = YtdlpUpdater(ytdlp_dir)
    resolver = FakeResolver(updater)
    return create_app(
        data_dir=data_dir,
        ytdlp_dir=ytdlp_dir,
        resolver=resolver,
        updater=updater,
        enable_background_tasks=False,
    )


def test_config_and_catalog_match_protocol_v1_schemas(tmp_path: Path) -> None:
    app = build_test_app(tmp_path)
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
        assert health.json()["assignedSlots"] == 2

        cfg_resp = client.get("/api/v1/config.json")
        assert cfg_resp.status_code == 200
        cfg = cfg_resp.json()
        schema_validator("config").validate(cfg)
        assert cfg["notice"] == "Live from NS8"

        cat_resp = client.get("/api/v1/catalog.json")
        assert cat_resp.status_code == 200
        cat = cat_resp.json()
        schema_validator("catalog").validate(cat)
        assert len(cat["playlists"]) == 1
        assert len(cat["playlists"][0]["items"]) == 2
        assert cat["playlists"][0]["items"][1]["mediaType"] == "audio"


def test_slot_endpoint_resolves_per_platform_and_handles_errors(tmp_path: Path) -> None:
    app = build_test_app(tmp_path)
    with TestClient(app) as client:
        r_android = client.get("/api/v1/m/android/0", follow_redirects=False)
        assert r_android.status_code == 302
        assert r_android.headers["location"] == "https://cdn.example.com/android/resolved.mp4"

        r_audio = client.get("/api/v1/m/ios/1", follow_redirects=False)
        assert r_audio.status_code == 302
        assert r_audio.headers["location"] == "https://cdn.example.com/chill.mp3"
        assert r_audio.headers["x-vrvideo-media-type"] == "audio"

        r_missing = client.get("/api/v1/m/pc/200", follow_redirects=False)
        assert r_missing.status_code == 404
        schema_validator("error").validate(r_missing.json())
        assert r_missing.json()["error"]["code"] == "SLOT_NOT_FOUND"

        r_bad_platform = client.get("/api/v1/m/xbox/0", follow_redirects=False)
        assert r_bad_platform.status_code == 400
        schema_validator("error").validate(r_bad_platform.json())
        assert r_bad_platform.json()["error"]["code"] == "UNSUPPORTED_PLATFORM"


def test_adhoc_relay_enforces_ssrf_and_extraction_error_contract(tmp_path: Path) -> None:
    app = build_test_app(tmp_path)
    with TestClient(app) as client:
        ok = client.get(
            "/api/v1/r/ios",
            params={"u": "https://www.youtube.com/watch?v=abc"},
            follow_redirects=False,
        )
        assert ok.status_code == 302
        assert ok.headers["location"] == "https://cdn.example.com/ios/resolved.mp4"

        ssrf = client.get(
            "/api/v1/r/pc",
            params={"u": "http://127.0.0.1:8080/internal"},
            follow_redirects=False,
        )
        assert ssrf.status_code == 400
        schema_validator("error").validate(ssrf.json())
        assert ssrf.json()["error"]["code"] == "INVALID_URL"

        upstream_fail = client.get(
            "/api/v1/r/pc",
            params={"u": "https://www.youtube.com/watch?v=fail-video"},
            follow_redirects=False,
        )
        assert upstream_fail.status_code == 502
        schema_validator("error").validate(upstream_fail.json())
        assert upstream_fail.json()["error"]["code"] == "EXTRACTION_FAILED"


def test_relay_can_be_disabled_via_settings(tmp_path: Path) -> None:
    app = build_test_app(tmp_path, settings=ServerSettings(relayEnabled=False))
    with TestClient(app) as client:
        resp = client.get(
            "/api/v1/r/pc",
            params={"u": "https://cdn.example.com/track.mp3"},
            follow_redirects=False,
        )
        assert resp.status_code == 403
        schema_validator("error").validate(resp.json())
