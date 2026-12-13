import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import urllib.error
import zipfile
from pathlib import Path

import pytest

from scripts.build_vpm_repo import (
    PACKAGE_DIR,
    REPO_ROOT,
    _merge_packages,
    build_vpm_repo,
    load_existing_index,
)


def _extract_inline_scripts(html_text: str) -> list[str]:
    return re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", html_text, flags=re.IGNORECASE | re.DOTALL)


def test_vpm_package_json_contains_required_vcc_fields() -> None:
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    assert meta["name"] == "com.vrvideo.player"
    assert meta["unity"] == "2022.3"
    assert "com.vrchat.worlds" in meta["vpmDependencies"]
    assert "com.unity.textmeshpro" in meta["dependencies"]
    assert "com.llealloo.audiolink" not in meta["vpmDependencies"]


def test_build_vpm_repo_produces_valid_zip_index_json_and_index_html(tmp_path: Path) -> None:
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    ver = meta["version"]
    repo_url = "https://media.example.com/vpm/"

    index = build_vpm_repo(tmp_path, repo_url)
    pkg_entry = index["packages"]["com.vrvideo.player"]["versions"][ver]
    assert pkg_entry["url"] == f"https://media.example.com/vpm/com.vrvideo.player-{ver}.zip"

    zip_path = tmp_path / f"com.vrvideo.player-{ver}.zip"
    assert zip_path.exists()
    actual_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    assert pkg_entry["zipSHA256"] == actual_sha

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())
        assert "package.json" in names
        assert "Runtime/Core/VRVideoPlayerCore.cs" in names
        assert "Runtime/Core/VRVideoRemoteClient.cs" in names
        assert "Runtime/Core/VRVideoScreenManager.cs" in names
        assert "Runtime/Core/VRVideoAudioLinkBridge.cs" in names
        assert "Runtime/Visualizer/VRVideoVisualizerDriver.cs" in names
        assert "Runtime/Visualizer/VRVideoAmbilightDriver.cs" in names
        assert "Runtime/UI/VRVideoUIController.cs" in names
        assert "Runtime/UI/VRVideoSubtitleController.cs" in names
        assert "Runtime/Shaders/VRVideoScreenVisualizer.shader" in names
        assert "Runtime/Shaders/VRVideoAmbilight.shader" in names
        assert "Runtime/Prefabs/VRVideo_ModernGlass.prefab" in names
        assert "Runtime/Prefabs/VRVideo_CinemaConsole.prefab" in names
        assert "Runtime/Prefabs/VRVideo_ClubDJDeck.prefab" in names
        assert "Editor/VRVideoSetupWindow.cs" in names

        prefab_files = sorted((PACKAGE_DIR / "Runtime" / "Prefabs").glob("*.prefab"))
        assert len(prefab_files) >= 3
        for prefab_path in prefab_files:
            rel_prefab = prefab_path.relative_to(PACKAGE_DIR).as_posix()
            assert rel_prefab in names, f"Prefab missing from VPM zip: {rel_prefab}"
            meta_rel = f"{rel_prefab}.meta"
            if (PACKAGE_DIR / meta_rel).is_file():
                assert meta_rel in names, f"Prefab .meta missing from VPM zip: {meta_rel}"

    written_index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert written_index["id"] == "com.vrvideo.vpm"
    assert written_index["url"] == "https://media.example.com/vpm/index.json"

    html_path = tmp_path / "index.html"
    assert html_path.is_file()
    html_text = html_path.read_text(encoding="utf-8")

    # 1-Click VCC deep link (exact format)
    assert 'href="vcc://vpm/addRepo?url=https://media.example.com/vpm/index.json"' in html_text
    # Package metadata, version badge, zip link, SHA-256 snippet, read-only input + copy button
    assert meta["displayName"] in html_text
    assert f"v{ver}" in html_text
    assert f"https://media.example.com/vpm/com.vrvideo.player-{ver}.zip" in html_text
    assert actual_sha[:16] in html_text
    assert 'id="repoUrlInput"' in html_text
    assert "readonly" in html_text
    assert 'id="copyRepoUrlBtn"' in html_text
    # Links to GitHub and NS8 module docs
    assert "ns8-vrvideo/README.md" in html_text
    assert "https://github.com/GeneraBlack/VR-Video" in html_text

    # Strict XSS & zero-CDN guarantees
    lower_html = html_text.lower()
    for forbidden in ("innerhtml", "outerhtml", "insertadjacenthtml", "document.write"):
        assert forbidden not in lower_html, f"Forbidden DOM sink found in index.html: {forbidden}"
    for cdn_marker in ("fonts.googleapis.com", "cdn.jsdelivr.net", "unpkg.com", "cdnjs.cloudflare.com", "<script src=", 'rel="stylesheet"'):
        assert cdn_marker not in lower_html, f"External CDN/asset found in standalone index.html: {cdn_marker}"

    # Verify inline JS syntax with node --check when node is available
    scripts = _extract_inline_scripts(html_text)
    assert len(scripts) == 1
    node_bin = shutil.which("node")
    if node_bin:
        js_file = tmp_path / "vpm_listing_check.js"
        js_file.write_text(scripts[0], encoding="utf-8")
        proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
        assert proc.returncode == 0, f"node --check failed: {proc.stderr}"


def test_build_vpm_repo_merges_existing_index_versions_via_api_and_cli(tmp_path: Path) -> None:
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    current_ver = meta["version"]
    repo_url = "https://generablack.github.io/VR-Video"

    existing_index = {
        "name": "VR-Video Official VPM Repository",
        "author": "GeneraBlack / BLS-ISP",
        "url": f"{repo_url}/index.json",
        "id": "com.vrvideo.vpm",
        "packages": {
            "com.vrvideo.player": {
                "versions": {
                    "1.6.0": {
                        "name": "com.vrvideo.player",
                        "displayName": "VR-Video Player",
                        "version": "1.6.0",
                        "unity": "2022.3",
                        "url": f"{repo_url}/com.vrvideo.player-1.6.0.zip",
                        "zipSHA256": "a" * 64,
                    },
                    "1.7.3": {
                        "name": "com.vrvideo.player",
                        "displayName": "VR-Video Player",
                        "version": "1.7.3",
                        "unity": "2022.3",
                        "url": f"{repo_url}/com.vrvideo.player-1.7.3.zip",
                        "zipSHA256": "b" * 64,
                    },
                    current_ver: {
                        "name": "com.vrvideo.player",
                        "displayName": "VR-Video Player",
                        "version": current_ver,
                        "unity": "2022.3",
                        "url": f"{repo_url}/com.vrvideo.player-{current_ver}.zip",
                        "zipSHA256": "0" * 64,  # Stale checksum must be overwritten by current build
                    },
                }
            }
        },
    }
    existing_path = tmp_path / "existing-index.json"
    existing_path.write_text(json.dumps(existing_index), encoding="utf-8")

    # 1. Direct Python API merge
    api_out = tmp_path / "out-api"
    merged = build_vpm_repo(api_out, repo_url, existing_index_path=existing_path)
    versions = merged["packages"]["com.vrvideo.player"]["versions"]
    assert "1.6.0" in versions
    assert "1.7.3" in versions
    assert current_ver in versions
    assert versions["1.6.0"]["zipSHA256"] == "a" * 64
    assert versions["1.7.3"]["zipSHA256"] == "b" * 64
    actual_sha = hashlib.sha256((api_out / f"com.vrvideo.player-{current_ver}.zip").read_bytes()).hexdigest()
    assert versions[current_ver]["zipSHA256"] == actual_sha
    assert versions[current_ver]["zipSHA256"] != "0" * 64

    # Newest version sorted first
    version_keys = list(versions.keys())
    assert version_keys[0] == current_ver
    assert version_keys.index("1.7.3") < version_keys.index("1.6.0")

    html_text = (api_out / "index.html").read_text(encoding="utf-8")
    assert "v1.6.0" in html_text
    assert "v1.7.3" in html_text
    assert f"v{current_ver}" in html_text
    assert "aaaaaaaaaaaaaaaa" in html_text
    assert "bbbbbbbbbbbbbbbb" in html_text
    assert 'href="vcc://vpm/addRepo?url=https://generablack.github.io/VR-Video/index.json"' in html_text

    # 2. CLI invocation with --existing-index
    cli_out = tmp_path / "out-cli"
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "build_vpm_repo.py"),
            "--output",
            str(cli_out),
            "--repo-url",
            repo_url,
            "--existing-index",
            str(existing_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"CLI failed: {proc.stderr}"
    cli_payload = json.loads(proc.stdout.strip())
    assert cli_payload["ok"] is True
    assert set(cli_payload["versions"]) >= {"1.6.0", "1.7.3", current_ver}
    assert (cli_out / "index.json").is_file()
    assert (cli_out / "index.html").is_file()


def test_existing_index_fails_open_on_missing_corrupt_or_http_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    ver = meta["version"]

    # Missing file
    out_missing = tmp_path / "missing"
    idx_missing = build_vpm_repo(out_missing, "https://media.example.com/vpm", existing_index_path=tmp_path / "nope.json")
    assert list(idx_missing["packages"]["com.vrvideo.player"]["versions"].keys()) == [ver]

    # Corrupt JSON file
    bad_file = tmp_path / "corrupt.json"
    bad_file.write_text("{not valid json", encoding="utf-8")
    out_corrupt = tmp_path / "corrupt"
    idx_corrupt = build_vpm_repo(out_corrupt, "https://media.example.com/vpm", existing_index_path=bad_file)
    assert list(idx_corrupt["packages"]["com.vrvideo.player"]["versions"].keys()) == [ver]

    # HTTP 404 / network error
    def _raise_404(*_args, **_kwargs):
        raise urllib.error.HTTPError(
            url="https://media.example.com/vpm/index.json",
            code=404,
            msg="Not Found",
            hdrs=None,
            fp=None,
        )

    monkeypatch.setattr("urllib.request.urlopen", _raise_404)
    assert load_existing_index("https://media.example.com/vpm/index.json") == {}
    out_http_err = tmp_path / "http-err"
    idx_http_err = build_vpm_repo(
        out_http_err,
        "https://media.example.com/vpm",
        existing_index_path="https://media.example.com/vpm/index.json",
    )
    assert list(idx_http_err["packages"]["com.vrvideo.player"]["versions"].keys()) == [ver]


def test_existing_index_merges_from_http_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    ver = meta["version"]
    remote_payload = json.dumps(
        {
            "packages": {
                "com.vrvideo.player": {
                    "versions": {
                        "1.5.0": {
                            "name": "com.vrvideo.player",
                            "version": "1.5.0",
                            "unity": "2022.3",
                            "url": "https://media.example.com/vpm/com.vrvideo.player-1.5.0.zip",
                            "zipSHA256": "c" * 64,
                        }
                    }
                }
            }
        }
    ).encode("utf-8")

    class _FakeResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            self.close()
            return False

    monkeypatch.setattr("urllib.request.urlopen", lambda *_args, **_kwargs: _FakeResponse(remote_payload))

    index = build_vpm_repo(
        tmp_path,
        "https://media.example.com/vpm",
        existing_index_path="https://media.example.com/vpm/index.json",
    )
    versions = index["packages"]["com.vrvideo.player"]["versions"]
    assert "1.5.0" in versions
    assert ver in versions


def test_index_html_escapes_untrusted_metadata_and_blocks_javascript_urls(tmp_path: Path) -> None:
    malicious_existing = tmp_path / "malicious.json"
    malicious_existing.write_text(
        json.dumps(
            {
                "packages": {
                    "com.vrvideo.player": {
                        "versions": {
                            "1.0.0": {
                                "name": "com.vrvideo.player",
                                "version": "1.0.0",
                                "url": "javascript:alert(1)",
                                "zipSHA256": "<img src=x onerror=alert(1)>",
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    build_vpm_repo(
        tmp_path,
        "https://media.example.com/vpm",
        repo_name='VR-Video <script>alert("xss")</script>',
        existing_index_path=malicious_existing,
    )
    html_text = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert '<script>alert("xss")</script>' not in html_text
    assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in html_text
    assert 'href="javascript:alert(1)"' not in html_text
    assert "<img src=x onerror=alert(1)>" not in html_text


def test_index_html_showcases_v200_highlights_and_zero_private_leaks(tmp_path: Path) -> None:
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    ver = meta["version"]
    repo_url = "https://generablack.github.io/VR-Video"

    build_vpm_repo(tmp_path, repo_url)
    html_text = (tmp_path / "index.html").read_text(encoding="utf-8")

    # Dynamic version header + 1-Click VCC Add button
    assert f"Latest v{ver}" in html_text
    assert 'href="vcc://vpm/addRepo?url=https://generablack.github.io/VR-Video/index.json"' in html_text
    assert "Add to VRChat Creator Companion (VCC)" in html_text

    # v2.0.0 capability highlights
    for expected_snippet in (
        "4 Creator Prefabs",
        "VRVideo_PortableRemote",
        "Creator Event-API",
        "VRVideoCinemaLightingHook",
        "Live-HLS Push",
        "Push-HLS",
        "PWA",
        "Share-Target",
        "Upvote Queue",
        "Auto-DJ",
        "Audio DSP",
        "loudnorm",
        "Plex",
        "Navidrome",
        "Subsonic",
        "Multi-Tenant World Profiles",
        "Multi-Zone Secondary Screens",
        "A-B Repeat",
    ):
        assert expected_snippet in html_text, f"Missing v2.0.0 highlight in index.html: {expected_snippet}"

    # Zero unsafe DOM sinks and zero external CDNs
    lower_html = html_text.lower()
    for forbidden in ("innerhtml", "outerhtml", "insertadjacenthtml", "document.write"):
        assert forbidden not in lower_html, f"Forbidden DOM sink found in index.html: {forbidden}"
    for cdn_marker in ("fonts.googleapis.com", "cdn.jsdelivr.net", "unpkg.com", "cdnjs.cloudflare.com", "<script src=", 'rel="stylesheet"'):
        assert cdn_marker not in lower_html, f"External CDN/asset found in index.html: {cdn_marker}"

    # Inline script must pass node --check when available
    scripts = _extract_inline_scripts(html_text)
    assert len(scripts) == 1
    node_bin = shutil.which("node")
    if node_bin:
        js_file = tmp_path / "vpm_v200_check.js"
        js_file.write_text(scripts[0], encoding="utf-8")
        proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
        assert proc.returncode == 0, f"node --check failed: {proc.stderr}"

    # Root README & generated index.html must never leak VRChat world blueprint IDs
    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for doc_name, doc_text in (("index.html", html_text), ("README.md", readme_text)):
        assert "wrld_" not in doc_text.lower(), f"World blueprint ID found in {doc_name}"


def test_merge_packages_preserves_190_and_orders_200_first() -> None:
    existing = {
        "packages": {
            "com.vrvideo.player": {
                "versions": {
                    "1.9.0": {"name": "com.vrvideo.player", "version": "1.9.0", "zipSHA256": "9" * 64},
                    "1.8.0": {"name": "com.vrvideo.player", "version": "1.8.0", "zipSHA256": "8" * 64},
                }
            }
        }
    }
    merged = _merge_packages(
        existing,
        "com.vrvideo.player",
        "2.0.0",
        {"name": "com.vrvideo.player", "version": "2.0.0", "zipSHA256": "2" * 64},
    )
    version_order = list(merged["com.vrvideo.player"]["versions"].keys())
    assert version_order == ["2.0.0", "1.9.0", "1.8.0"]


def test_publish_vpm_workflow_fetches_existing_index_and_publishes_html() -> None:
    workflow_path = REPO_ROOT / ".github" / "workflows" / "publish-vpm.yml"
    workflow_text = workflow_path.read_text(encoding="utf-8")
    assert "--existing-index" in workflow_text
    assert "dist/vpm/index.html" in workflow_text
    assert "dist/vpm/index.json" in workflow_text
    assert "|| true" in workflow_text
