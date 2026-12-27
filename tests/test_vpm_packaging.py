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
    DEFAULT_SHOWCASE_WORLD_URL,
    PACKAGE_DIR,
    REPO_ROOT,
    _merge_packages,
    build_vpm_repo,
    load_existing_index,
)

PUBLIC_SHOWCASE_WORLD_URL = "https://vrchat.com/home/world/wrld_a833682f-e554-4ef4-9664-9f2cad2c32a7"


def _assert_no_private_vrchat_ids(doc_name: str, text: str, *, allow_public_showcase: bool) -> None:
    lower_doc = text.lower()
    assert "avtr_" not in lower_doc, f"Avatar blueprint ID found in {doc_name}"
    assert "clawsucht" not in lower_doc, f"Private handle found in {doc_name}"
    scrubbed = text.replace(PUBLIC_SHOWCASE_WORLD_URL, "") if allow_public_showcase else text
    assert "wrld_" not in scrubbed.lower(), f"Disallowed world blueprint ID found in {doc_name}"


def _extract_inline_scripts(html_text: str) -> list[str]:
    return re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", html_text, flags=re.IGNORECASE | re.DOTALL)


def test_vpm_package_json_contains_required_vcc_fields() -> None:
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    assert meta["name"] == "com.vrvideo.player"
    assert meta["version"] == "2.22.0"
    assert meta["unity"] == "2022.3"
    assert "com.vrchat.worlds" in meta["vpmDependencies"]
    assert "com.unity.textmeshpro" in meta["dependencies"]
    assert "com.llealloo.audiolink" not in meta["vpmDependencies"]

    # VPM Catalog (kurotu/vpm-catalog) & UPM recommended metadata
    assert meta["license"] == "MIT"
    assert meta["licensesUrl"] == "https://github.com/GeneraBlack/VR-Video/blob/main/LICENSE"
    assert meta["documentationUrl"] == "https://github.com/GeneraBlack/VR-Video#readme"
    assert meta["changelogUrl"] == "https://github.com/GeneraBlack/VR-Video/blob/main/packages/com.vrvideo.player/CHANGELOG.md"
    assert isinstance(meta["keywords"], list) and len(meta["keywords"]) >= 13
    for kw in (
        "vrchat",
        "video-player",
        "udonsharp",
        "audiolink",
        "karaoke",
        "prefabs",
        "web-remote",
        "nethserver",
        "radio",
        "hls",
        "lightshow",
        "club",
        "dmx",
        "branding",
        "venue-theme",
    ):
        assert kw in meta["keywords"], f"Missing VPM Catalog keyword: {kw}"
    assert "Global & World Profile Default Branding Studio" in meta["description"]
    assert "60-Second Event Studio" in meta["description"]
    assert "VRVideoVenueThemeDriver" in meta["description"]
    assert "Club & Disco Lightshow Prefab Suite" in meta["description"]
    assert "Remote Moderation Engine" in meta["description"]
    assert "22 sculpted 3D Creator Prefabs" in meta["description"]
    assert "27 Quest-safe Blender 5.3 PBR .fbx models" in meta["description"]
    assert "VRVideoBrandingSurface" in meta["description"]
    assert "NethServer 8 v2.4.0+ relay" in meta["description"]
    assert "NS8 v2.22.0" in meta["description"]

    # Root MIT LICENSE file
    root_license = REPO_ROOT / "LICENSE"
    assert root_license.is_file(), "Root LICENSE file is required for GitHub & VPM Catalog license detection"
    root_license_text = root_license.read_text(encoding="utf-8")
    assert "MIT License" in root_license_text
    assert "Copyright (c) 2026 GeneraBlack / BLS-ISP" in root_license_text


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
        assert "LICENSE.md" in names
        assert "LICENSE.md.meta" in names
        assert "README.md" in names
        assert "README.md.meta" in names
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

        zip_license = zf.read("LICENSE.md").decode("utf-8")
        assert "MIT License" in zip_license
        assert "Copyright (c) 2026 GeneraBlack / BLS-ISP" in zip_license
        zip_license_meta = zf.read("LICENSE.md.meta").decode("utf-8")
        assert "TextScriptImporter:" in zip_license_meta
        assert re.search(r"^guid:\s*[0-9a-f]{32}\s*$", zip_license_meta, flags=re.MULTILINE)

        zip_readme = zf.read("README.md").decode("utf-8")
        assert "VR-Video Player" in zip_readme
        assert "Fast Multiplayer Sync" in zip_readme
        assert PUBLIC_SHOWCASE_WORLD_URL in zip_readme
        assert "60-Second Unity Setup" in zip_readme
        assert "Schnellstart" not in zip_readme
        assert "Update-stabiler" not in zip_readme

        prefabs_root = PACKAGE_DIR / "Runtime" / "Prefabs"
        prefab_files = sorted(prefabs_root.rglob("*.prefab"))
        fbx_files = sorted(prefabs_root.rglob("*.fbx"))
        mat_files = sorted(prefabs_root.rglob("*.mat"))
        assert len(prefab_files) >= 4
        assert len(mat_files) >= 1

        for asset_path in [*prefab_files, *fbx_files, *mat_files]:
            rel_asset = asset_path.relative_to(PACKAGE_DIR).as_posix()
            assert rel_asset in names, f"Prefab asset missing from VPM zip: {rel_asset}"
            assert zf.getinfo(rel_asset).file_size > 0, f"Prefab asset empty in VPM zip: {rel_asset}"
            meta_path = asset_path.with_name(f"{asset_path.name}.meta")
            if meta_path.is_file():
                meta_rel = meta_path.relative_to(PACKAGE_DIR).as_posix()
                assert meta_rel in names, f"Prefab asset .meta missing from VPM zip: {meta_rel}"

        for meta_file in sorted(prefabs_root.rglob("*.meta")):
            meta_rel = meta_file.relative_to(PACKAGE_DIR).as_posix()
            assert meta_rel in names, f"Prefab subtree .meta missing from VPM zip: {meta_rel}"

    written_index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert written_index["id"] == "com.vrvideo.vpm"
    assert written_index["url"] == "https://media.example.com/vpm/index.json"
    written_pkg_ver = written_index["packages"]["com.vrvideo.player"]["versions"][ver]
    assert written_pkg_ver["license"] == "MIT"
    assert written_pkg_ver["licensesUrl"] == "https://github.com/GeneraBlack/VR-Video/blob/main/LICENSE"
    assert written_pkg_ver["documentationUrl"] == "https://github.com/GeneraBlack/VR-Video#readme"
    assert written_pkg_ver["changelogUrl"] == "https://github.com/GeneraBlack/VR-Video/blob/main/packages/com.vrvideo.player/CHANGELOG.md"
    assert isinstance(written_pkg_ver["keywords"], list) and len(written_pkg_ver["keywords"]) >= 8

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

    # v2.0.0+ capability highlights
    for expected_snippet in (
        "16 3D Creator Prefabs",
        "Live Room Branding Atlas",
        "VRVideo_PortableRemote",
        "Creator Event-API",
        "VRVideoCinemaLightingHook",
        "VRVideoClubLightshowDriver",
        "VRVideoVenueThemeDriver",
        "Club &amp; Disco Lightshow Suite",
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
        assert expected_snippet in html_text, f"Missing capability highlight in index.html: {expected_snippet}"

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

    # Root README & generated index.html must never leak private VRChat IDs (only the approved public showcase URL is permitted)
    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for doc_name, doc_text in (("index.html", html_text), ("README.md", readme_text)):
        _assert_no_private_vrchat_ids(doc_name, doc_text, allow_public_showcase=True)


def test_build_vpm_repo_packages_all_prefab_fbx_mat_and_meta_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Verify every .prefab, .fbx, .mat (and matching .meta) present in the real package tree
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    ver = meta["version"]
    real_out = tmp_path / "real-vpm"
    build_vpm_repo(real_out, "https://generablack.github.io/VR-Video")

    prefabs_root = PACKAGE_DIR / "Runtime" / "Prefabs"
    expected_assets = sorted(
        p
        for p in prefabs_root.rglob("*")
        if p.is_file() and p.suffix.lower() in {".prefab", ".fbx", ".mat"}
    )
    assert expected_assets, "Expected prefab/material/model assets under Runtime/Prefabs/"

    with zipfile.ZipFile(real_out / f"com.vrvideo.player-{ver}.zip", "r") as zf:
        names = set(zf.namelist())
        for asset_path in expected_assets:
            rel_asset = asset_path.relative_to(PACKAGE_DIR).as_posix()
            assert rel_asset in names, f"Asset missing from VPM zip: {rel_asset}"
            assert zf.getinfo(rel_asset).file_size > 0, f"Empty asset in VPM zip: {rel_asset}"
            meta_file = asset_path.with_name(f"{asset_path.name}.meta")
            if meta_file.is_file():
                rel_meta = meta_file.relative_to(PACKAGE_DIR).as_posix()
                assert rel_meta in names, f"Matching .meta missing from VPM zip: {rel_meta}"

    # 2. Verify full 16-prefab + 26-fbx + 9-mat + 5-suite-shader + 2-driver layout packaging deterministically in isolation
    synth_pkg = tmp_path / "synth-pkg"
    (synth_pkg / "Runtime" / "Prefabs" / "Models").mkdir(parents=True)
    (synth_pkg / "Runtime" / "Prefabs" / "Assets").mkdir(parents=True)
    (synth_pkg / "Runtime" / "Shaders").mkdir(parents=True)
    (synth_pkg / "Runtime" / "Visualizer").mkdir(parents=True)
    (synth_pkg / "package.json").write_text(
        json.dumps(
            {
                "name": "com.vrvideo.player",
                "displayName": "VR-Video Player",
                "version": "2.22.0",
                "unity": "2022.3",
                "description": "VR-Video v2.22.0 synthetic packaging check",
            }
        ),
        encoding="utf-8",
    )

    synth_files = [
        *(
            f"Runtime/Prefabs/{name}.prefab"
            for name in (
                "VRVideo_ModernGlass",
                "VRVideo_CinemaConsole",
                "VRVideo_ClubDJDeck",
                "VRVideo_WallMountTV",
                "VRVideo_PortableRemote",
                "VRVideo_SecondaryScreen_TV",
                "VRVideo_SpeakerTower_AudioLink",
                "VRVideo_QRStand_Tabletop",
                "VRVideo_MovingHead_Beam",
                "VRVideo_LaserArray_Bar",
                "VRVideo_LED_StrobeBar",
                "VRVideo_Dancefloor_Visualizer",
                "VRVideo_ClubLightshow_TrussRig",
                "VRVideo_EventBrand_WallSign",
                "VRVideo_EventBrand_StageBanner",
                "VRVideo_VenueTheme_Controller",
            )
        ),
        *(f"Runtime/Prefabs/Models/VRV_Model_{idx:02d}.fbx" for idx in range(1, 27)),
        *(f"Runtime/Prefabs/Assets/VRV_Mat_{idx:02d}.mat" for idx in range(1, 10)),
        *(
            f"Runtime/Shaders/{name}.shader"
            for name in (
                "VRVideoClubLightBeam",
                "VRVideoClubLaserFan",
                "VRVideoClubLedPixelBar",
                "VRVideoClubDancefloor",
                "VRVideoBrandingSurface",
            )
        ),
        "Runtime/Visualizer/VRVideoClubLightshowDriver.cs",
        "Runtime/Visualizer/VRVideoVenueThemeDriver.cs",
    ]
    for rel_path in synth_files:
        asset_file = synth_pkg / rel_path
        asset_file.write_bytes(b"VRVIDEO_TEST_ASSET_PAYLOAD")
        meta_file = asset_file.with_name(f"{asset_file.name}.meta")
        meta_file.write_text("fileFormatVersion: 2\nguid: 0123456789abcdef0123456789abcdef\n", encoding="utf-8")

    monkeypatch.setattr("scripts.build_vpm_repo.PACKAGE_DIR", synth_pkg)
    synth_out = tmp_path / "synth-out"
    build_vpm_repo(synth_out, "https://generablack.github.io/VR-Video")

    with zipfile.ZipFile(synth_out / "com.vrvideo.player-2.22.0.zip", "r") as zf:
        synth_names = set(zf.namelist())
        for rel_path in synth_files:
            assert rel_path in synth_names, f"Synthetic asset missing from zip: {rel_path}"
            assert f"{rel_path}.meta" in synth_names, f"Synthetic .meta missing from zip: {rel_path}.meta"


def test_index_html_showcases_v230_creator_prefab_suite_and_security(tmp_path: Path) -> None:
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    ver = meta["version"]
    repo_url = "https://generablack.github.io/VR-Video"

    build_vpm_repo(tmp_path, repo_url)
    html_text = (tmp_path / "index.html").read_text(encoding="utf-8")

    # Dynamic package.json version & zip link
    assert f"Latest v{ver}" in html_text
    assert f"com.vrvideo.player-{ver}.zip" in html_text

    # v2.7.1 Global & World Profile Default Branding Studio + v2.6.0 Live Room Branding Atlas & Venue Theme Engine + Club Lightshow Suite + Fast Multiplayer Sync + MIT License + Public Showcase World CTA + 16 3D Creator Prefabs
    assert DEFAULT_SHOWCASE_WORLD_URL == PUBLIC_SHOWCASE_WORLD_URL
    for expected_snippet in (
        "Try Live in VRChat",
        "Live VRChat Showcase World",
        PUBLIC_SHOWCASE_WORLD_URL,
        "MIT License",
        "Fast Multiplayer Sync",
        "Cross-Platform Cache Pre-Warming",
        "22 Production-Grade 3D Creator Prefabs",
        "22 3D Creator Prefabs",
        "27 Blender 5.3 PBR .fbx Models",
        "Default Branding Studio",
        "Global &amp; World Profile Default Branding Studio",
        "Live Room Branding Atlas",
        "Venue Theme Engine",
        "60-Second Event Studio",
        "2048x2048",
        "Club &amp; Disco Lightshow Suite",
        "4 Complete All-In-One Rigs",
        "4 Modular Plug-In Add-Ons",
        "3 Live Branding &amp; Venue Theme Prefabs",
        "5 Club &amp; Disco Lightshow Prefabs",
        "ModernGlass",
        "CinemaConsole",
        "ClubDJDeck",
        "WallMountTV",
        "PortableRemote",
        "Charging Dock",
        "SecondaryScreen",
        "SpeakerTower_AudioLink",
        "QRStand",
        "VRVideo_MovingHead_Beam",
        "VRVideo_LaserArray_Bar",
        "VRVideo_LED_StrobeBar",
        "VRVideo_Dancefloor_Visualizer",
        "VRVideo_ClubLightshow_TrussRig",
        "VRVideo_EventBrand_WallSign",
        "VRVideo_EventBrand_StageBanner",
        "VRVideo_VenueTheme_Controller",
        "VRVideo/BrandingSurface",
        "VRVideoVenueThemeDriver",
        "Strobe-Safe",
        "Blender",
        ".fbx",
        "1-Click Auto-Attach",
        "VRVideoSetupWindow",
    ):
        assert expected_snippet in html_text, f"Missing v2.7.1 highlight in index.html: {expected_snippet}"

    # Zero unsafe DOM sinks and zero external CDNs
    lower_html = html_text.lower()
    for forbidden in ("innerhtml", "outerhtml", "insertadjacenthtml", "document.write"):
        assert forbidden not in lower_html, f"Forbidden DOM sink found in index.html: {forbidden}"
    for cdn_marker in (
        "fonts.googleapis.com",
        "cdn.jsdelivr.net",
        "unpkg.com",
        "cdnjs.cloudflare.com",
        "<script src=",
        'rel="stylesheet"',
    ):
        assert cdn_marker not in lower_html, f"External CDN/asset found in index.html: {cdn_marker}"

    # Inline script must pass node --check with exit 0
    scripts = _extract_inline_scripts(html_text)
    assert len(scripts) == 1
    node_bin = shutil.which("node")
    if node_bin:
        js_file = tmp_path / "vpm_v230_check.js"
        js_file.write_text(scripts[0], encoding="utf-8")
        proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True)
        assert proc.returncode == 0, f"node --check failed: {proc.stderr}"

    # Zero private leaks (only the exact approved public showcase world URL is allowed in index.html & README.md)
    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for doc_name, doc_text in (("index.html", html_text), ("README.md", readme_text)):
        _assert_no_private_vrchat_ids(doc_name, doc_text, allow_public_showcase=True)

    for readme_snippet in (
        f"v{ver}",
        PUBLIC_SHOWCASE_WORLD_URL,
        "Fast Multiplayer Sync",
        "VRVideo_ModernGlass",
        "VRVideo_CinemaConsole",
        "VRVideo_ClubDJDeck",
        "VRVideo_WallMountTV",
        "VRVideo_PortableRemote",
        "VRVideo_SecondaryScreen_TV",
        "VRVideo_SpeakerTower_AudioLink",
        "VRVideo_QRStand_Tabletop",
        "VRVideo_MovingHead_Beam",
        "VRVideo_LaserArray_Bar",
        "VRVideo_LED_StrobeBar",
        "VRVideo_Dancefloor_Visualizer",
        "VRVideo_ClubLightshow_TrussRig",
        "VRVideo_EventBrand_WallSign",
        "VRVideo_EventBrand_StageBanner",
        "VRVideo_VenueTheme_Controller",
        "1-Click Auto-Attach",
    ):
        assert readme_snippet in readme_text, f"Missing documentation snippet in README.md: {readme_snippet}"


def test_privacy_guard_forbids_wrld_in_unity_assets_and_enforces_unique_package_guids() -> None:
    # 1. Markdown docs may ONLY contain the exact approved public showcase world URL (and never avtr_ or private handles)
    for rel_doc in (
        "README.md",
        "packages/com.vrvideo.player/README.md",
        "packages/com.vrvideo.player/CHANGELOG.md",
        "test-world/README.md",
        "ns8-vrvideo/README.md",
        "CAPABILITY-MAP.md",
        "docs/intent/vr-video.md",
    ):
        doc_path = REPO_ROOT / rel_doc
        assert doc_path.is_file(), f"Missing doc: {rel_doc}"
        _assert_no_private_vrchat_ids(rel_doc, doc_path.read_text(encoding="utf-8"), allow_public_showcase=True)

    # 2. ZERO wrld_, avtr_, or private handles inside ANY Unity scene/prefab/C#/shader file
    unity_roots = (
        REPO_ROOT / "test-world" / "Assets",
        PACKAGE_DIR / "Runtime",
        PACKAGE_DIR / "Editor",
    )
    checked_exts = {".unity", ".prefab", ".cs", ".shader", ".mat", ".asmdef"}
    scanned_count = 0
    for root in unity_roots:
        for file_path in root.rglob("*"):
            if not file_path.is_file() or file_path.suffix.lower() not in checked_exts:
                continue
            scanned_count += 1
            rel_name = file_path.relative_to(REPO_ROOT).as_posix()
            text = file_path.read_text(encoding="utf-8", errors="ignore")
            _assert_no_private_vrchat_ids(rel_name, text, allow_public_showcase=False)
    assert scanned_count >= 20, f"Expected to scan Unity assets/code, only scanned {scanned_count}"

    # 3. Every .meta file inside packages/com.vrvideo.player must have a unique 32-hex GUID
    seen_guids: dict[str, str] = {}
    for meta_path in sorted(PACKAGE_DIR.rglob("*.meta")):
        match = re.search(r"^guid:\s*([0-9a-f]{32})\s*$", meta_path.read_text(encoding="utf-8"), flags=re.MULTILINE)
        assert match is not None, f"Invalid or missing GUID in {meta_path}"
        guid = match.group(1)
        rel_meta = meta_path.relative_to(PACKAGE_DIR).as_posix()
        assert guid not in seen_guids, f"Duplicate Unity GUID {guid}: {seen_guids[guid]} and {rel_meta}"
        seen_guids[guid] = rel_meta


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


def test_publish_vpm_workflow_deploys_pages_from_main_and_releases_on_tags() -> None:
    workflow_path = REPO_ROOT / ".github" / "workflows" / "publish-vpm.yml"
    raw_bytes = workflow_path.read_bytes()
    assert b"\r\n" not in raw_bytes, "publish-vpm.yml must use strict LF line endings (no CRLF)"
    workflow_text = raw_bytes.decode("utf-8")

    # No workflow-level concurrency so simultaneous main + tag pushes never cancel each other
    assert not re.search(r"^concurrency:", workflow_text, flags=re.MULTILINE)

    on_match = re.search(r"^on:\n(.*?)(?=^[A-Za-z0-9_-]+:)", workflow_text, flags=re.MULTILINE | re.DOTALL)
    assert on_match is not None, "Missing top-level on: section in publish-vpm.yml"
    on_block = on_match.group(1)
    assert re.search(r'^\s+branches:\s*\["main"\]\s*$', on_block, flags=re.MULTILINE)
    assert re.search(r'^\s+tags:\s*\["v\*"\]\s*$', on_block, flags=re.MULTILINE)
    assert re.search(r"^\s+workflow_dispatch:\s*$", on_block, flags=re.MULTILINE)
    assert not re.search(r"^\s+paths(?:-ignore)?:", on_block, flags=re.MULTILINE), (
        "Do not combine paths:/paths-ignore: with tags: in publish-vpm.yml"
    )

    build_match = re.search(
        r"^  build-vpm:\n(.*?)(?=^  deploy-pages:)",
        workflow_text,
        flags=re.MULTILINE | re.DOTALL,
    )
    assert build_match is not None, "Missing build-vpm job in publish-vpm.yml"
    build_job = build_match.group(1)
    assert re.search(
        r"Create GitHub Release with VPM Zip \(on tags\)\n\s+if:\s*startsWith\(github\.ref,\s*'refs/tags/v'\)\n\s+uses:\s*softprops/action-gh-release@",
        build_job,
    ), "GitHub Release step must stay gated on startsWith(github.ref, 'refs/tags/v')"

    deploy_match = re.search(
        r"^  deploy-pages:\n(.*)",
        workflow_text,
        flags=re.MULTILINE | re.DOTALL,
    )
    assert deploy_match is not None, "Missing deploy-pages job in publish-vpm.yml"
    deploy_job = deploy_match.group(1)
    assert re.search(
        r"^    if:\s*github\.ref == 'refs/heads/main'\s*$",
        deploy_job,
        flags=re.MULTILINE,
    ), "deploy-pages must be gated on github.ref == 'refs/heads/main'"
    assert re.search(
        r'^    concurrency:\n      group:\s*"pages"\n      cancel-in-progress:\s*false\s*$',
        deploy_job,
        flags=re.MULTILINE,
    ), "deploy-pages must declare job-level pages concurrency with cancel-in-progress: false"
    assert "dist/vpm/.nojekyll" in deploy_job
    assert "actions/configure-pages@v5" in deploy_job
    assert "actions/upload-pages-artifact@v3" in deploy_job
    assert "actions/deploy-pages@v4" in deploy_job


def test_v241_all_four_all_in_one_prefabs_prebake_community_relay_and_setup_clear(tmp_path: Path) -> None:
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    ver = meta["version"]
    assert ver == "2.22.0"

    build_vpm_repo(tmp_path, "https://generablack.github.io/VR-Video")
    zip_path = tmp_path / f"com.vrvideo.player-{ver}.zip"
    assert zip_path.is_file()

    html_text = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "Publishing a Public VRChat World? (1-Domain Setup)" in html_text
    assert "Video Player Allowed Domains" in html_text
    assert "vrvideo.bls-isp.net" in html_text

    all_in_one_prefabs = (
        "Runtime/Prefabs/VRVideo_ModernGlass.prefab",
        "Runtime/Prefabs/VRVideo_CinemaConsole.prefab",
        "Runtime/Prefabs/VRVideo_ClubDJDeck.prefab",
        "Runtime/Prefabs/VRVideo_WallMountTV.prefab",
    )
    required_baked_markers = (
        "enableRemoteService: 1",
        "https://vrvideo.bls-isp.net/api/v1/config.json",
        "https://vrvideo.bls-isp.net/api/v1/catalog.json",
        "https://vrvideo.bls-isp.net/api/v1/rooms/0/state.json",
        "https://vrvideo.bls-isp.net/api/v1/rooms/511/branding/idle.jpg",
        "https://vrvideo.bls-isp.net/api/v1/dyn/pc/0",
    )

    with zipfile.ZipFile(zip_path, "r") as zf:
        for prefab_rel in all_in_one_prefabs:
            prefab_text = zf.read(prefab_rel).decode("utf-8", errors="ignore")
            for marker in required_baked_markers:
                assert marker in prefab_text, f"Missing pre-baked community relay marker '{marker}' in {prefab_rel}"
            _assert_no_private_vrchat_ids(prefab_rel, prefab_text, allow_public_showcase=False)

        setup_win_text = zf.read("Editor/VRVideoSetupWindow.cs").decode("utf-8")
        assert 'DefaultCommunityRelayUrl = "https://vrvideo.bls-isp.net"' in setup_win_text
        assert "ClearNs8Slots" in setup_win_text
        assert "Clear NS8 Endpoints (Standalone / Direct-First Only)" in setup_win_text
        assert "BakeNs8Slots(remote, DefaultCommunityRelayUrl, VRVideoRules.MAX_SLOTS, VRVideoRules.MAX_SERVER_LIST_SLOTS, \"\");" in setup_win_text


def test_v260_branding_atlas_and_venue_theme_assets_metadata_and_listing(tmp_path: Path) -> None:
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    ver = meta["version"]
    assert ver == "2.22.0"

    expected_base_16_prefabs = (
        # 4 Complete All-In-One Rigs
        "Runtime/Prefabs/VRVideo_ModernGlass.prefab",
        "Runtime/Prefabs/VRVideo_CinemaConsole.prefab",
        "Runtime/Prefabs/VRVideo_ClubDJDeck.prefab",
        "Runtime/Prefabs/VRVideo_WallMountTV.prefab",
        # 4 Modular Plug-In Add-Ons
        "Runtime/Prefabs/VRVideo_PortableRemote.prefab",
        "Runtime/Prefabs/VRVideo_SecondaryScreen_TV.prefab",
        "Runtime/Prefabs/VRVideo_SpeakerTower_AudioLink.prefab",
        "Runtime/Prefabs/VRVideo_QRStand_Tabletop.prefab",
        # 5 Club & Disco Lightshow Prefabs (v2.5.0)
        "Runtime/Prefabs/VRVideo_MovingHead_Beam.prefab",
        "Runtime/Prefabs/VRVideo_LaserArray_Bar.prefab",
        "Runtime/Prefabs/VRVideo_LED_StrobeBar.prefab",
        "Runtime/Prefabs/VRVideo_Dancefloor_Visualizer.prefab",
        "Runtime/Prefabs/VRVideo_ClubLightshow_TrussRig.prefab",
        # 3 Live Branding & Venue Theme Prefabs (v2.6.0)
        "Runtime/Prefabs/VRVideo_EventBrand_WallSign.prefab",
        "Runtime/Prefabs/VRVideo_EventBrand_StageBanner.prefab",
        "Runtime/Prefabs/VRVideo_VenueTheme_Controller.prefab",
    )
    expected_moderation_6_prefabs = (
        # 6 Drop-In Moderation & Kill-Switch Prefabs (v2.22.0)
        "Runtime/Prefabs/VRVideo_Moderation_Core.prefab",
        "Runtime/Prefabs/VRVideo_ModConsole_CheckInDesk.prefab",
        "Runtime/Prefabs/VRVideo_ModConsole_ControlBooth.prefab",
        "Runtime/Prefabs/VRVideo_Mod_HandheldAndWristband.prefab",
        "Runtime/Prefabs/VRVideo_Mod_ComicWarningRig.prefab",
        "Runtime/Prefabs/VRVideo_Mod_StaffBarrier_And_Banner.prefab",
    )
    expected_v2220_26_prefabs = (
        # 10 Spatial Branding & Merch Prefabs (v2.22.0)
        "Runtime/Prefabs/VRVideo_EventBrand_FloatingLogo.prefab",
        "Runtime/Prefabs/VRVideo_EventBrand_Holo3DCenterpiece.prefab",
        "Runtime/Prefabs/VRVideo_EventBrand_LogoGobo.prefab",
        "Runtime/Prefabs/VRVideo_EventBrand_PhotoWall.prefab",
        "Runtime/Prefabs/VRVideo_EventBrand_SelfieFrame.prefab",
        "Runtime/Prefabs/VRVideo_EventBrand_ConfettiDrop.prefab",
        "Runtime/Prefabs/VRVideo_EventBrand_LedTickerRing.prefab",
        "Runtime/Prefabs/VRVideo_EventBrand_FestivalFlag.prefab",
        "Runtime/Prefabs/VRVideo_EventBrand_WelcomeArch.prefab",
        "Runtime/Prefabs/VRVideo_EventBrand_MerchGlowstick.prefab",
        # 10 Venue Furniture, Stage, Karaoke, Panel & Sponsor Prefabs (v2.22.0)
        "Runtime/Prefabs/VRVideo_EventBrand_StandingInfoTotem.prefab",
        "Runtime/Prefabs/VRVideo_Venue_DjBooth_Branded.prefab",
        "Runtime/Prefabs/VRVideo_Venue_BrandedBarCounter.prefab",
        "Runtime/Prefabs/VRVideo_Venue_CinemaAtmosphereRig.prefab",
        "Runtime/Prefabs/VRVideo_Venue_VipLoungeSofa.prefab",
        "Runtime/Prefabs/VRVideo_Venue_CocktailTable_QR.prefab",
        "Runtime/Prefabs/VRVideo_Venue_VipVelvetRope.prefab",
        "Runtime/Prefabs/VRVideo_Venue_KaraokeMicStand.prefab",
        "Runtime/Prefabs/VRVideo_Venue_TalkPanelDesk.prefab",
        "Runtime/Prefabs/VRVideo_Venue_SponsorBackwall.prefab",
        # 4 Creator Utility & Add-On Prefabs (v2.22.0)
        "Runtime/Prefabs/VRVideo_Addon_ExpoBoothModule.prefab",
        "Runtime/Prefabs/VRVideo_Addon_AudioZoneTrigger.prefab",
        "Runtime/Prefabs/VRVideo_Addon_NowPlayingTickerBoard.prefab",
        "Runtime/Prefabs/VRVideo_Addon_MirrorToggleStation.prefab",
        # 2 Branded Club Lightshow Prefabs (v2.22.0)
        "Runtime/Prefabs/VRVideo_Lightshow_BrandLaserPillar.prefab",
        "Runtime/Prefabs/VRVideo_Lightshow_SkyNeonRing.prefab",
    )
    expected_all_48_prefabs = expected_base_16_prefabs + expected_moderation_6_prefabs + expected_v2220_26_prefabs
    expected_fbx_models = (
        # 15 Existing sculpted Blender PBR models
        "Runtime/Prefabs/Models/VRV_Cinema_Frame21x9.fbx",
        "Runtime/Prefabs/Models/VRV_Cinema_Podium.fbx",
        "Runtime/Prefabs/Models/VRV_Club_DJBooth.fbx",
        "Runtime/Prefabs/Models/VRV_Club_SubStack.fbx",
        "Runtime/Prefabs/Models/VRV_Club_TrussStage.fbx",
        "Runtime/Prefabs/Models/VRV_ModernGlass_Frame.fbx",
        "Runtime/Prefabs/Models/VRV_ModernGlass_Pedestal.fbx",
        "Runtime/Prefabs/Models/VRV_ModernGlass_Soundbar.fbx",
        "Runtime/Prefabs/Models/VRV_PortableTablet_Body.fbx",
        "Runtime/Prefabs/Models/VRV_PortableTablet_Dock.fbx",
        "Runtime/Prefabs/Models/VRV_SecondaryMonitor.fbx",
        "Runtime/Prefabs/Models/VRV_StudioSpeakerTower.fbx",
        "Runtime/Prefabs/Models/VRV_TabletopQrStand.fbx",
        "Runtime/Prefabs/Models/VRV_WallControlDock.fbx",
        "Runtime/Prefabs/Models/VRV_WallTV_Frame.fbx",
        # 8 Blender 5.3 Club & Disco Lightshow PBR models (v2.5.0)
        "Runtime/Prefabs/Models/VRV_Light_MovingHead_Base.fbx",
        "Runtime/Prefabs/Models/VRV_Light_MovingHead_Yoke.fbx",
        "Runtime/Prefabs/Models/VRV_Light_MovingHead_Head.fbx",
        "Runtime/Prefabs/Models/VRV_Light_VolumetricCone.fbx",
        "Runtime/Prefabs/Models/VRV_Light_LaserArray_Bar.fbx",
        "Runtime/Prefabs/Models/VRV_Light_LedStrobeBar.fbx",
        "Runtime/Prefabs/Models/VRV_Light_Dancefloor_Tile.fbx",
        "Runtime/Prefabs/Models/VRV_Light_TrussBridge_6m.fbx",
        # 3 Blender 5.3 Live Branding & Venue Theme PBR models (v2.6.0)
        "Runtime/Prefabs/Models/VRV_Brand_WallSign.fbx",
        "Runtime/Prefabs/Models/VRV_Brand_StageBanner.fbx",
        "Runtime/Prefabs/Models/VRV_Brand_VenueConsole.fbx",
        # 28 Sculpted Blender 5.3 Branding Engine v2, Venue Furniture, Add-On & Staff Wristband PBR models (v2.22.x)
        "Runtime/Prefabs/Models/VRV_Brand_Holo3DPedestal.fbx",
        "Runtime/Prefabs/Models/VRV_Brand_LogoGoboProjector.fbx",
        "Runtime/Prefabs/Models/VRV_Brand_PhotoWallRig.fbx",
        "Runtime/Prefabs/Models/VRV_Brand_SelfieFrame.fbx",
        "Runtime/Prefabs/Models/VRV_Brand_WelcomeArch.fbx",
        "Runtime/Prefabs/Models/VRV_Brand_StandingTotem.fbx",
        "Runtime/Prefabs/Models/VRV_Brand_FloatingLogoMount.fbx",
        "Runtime/Prefabs/Models/VRV_Brand_ConfettiCannon.fbx",
        "Runtime/Prefabs/Models/VRV_Brand_FestivalFlagPole.fbx",
        "Runtime/Prefabs/Models/VRV_Brand_LedTickerHousing.fbx",
        "Runtime/Prefabs/Models/VRV_Brand_MerchGlowstick.fbx",
        "Runtime/Prefabs/Models/VRV_Venue_BrandedDjBooth.fbx",
        "Runtime/Prefabs/Models/VRV_Venue_BrandedBarCounter.fbx",
        "Runtime/Prefabs/Models/VRV_Venue_VipLoungeSofa.fbx",
        "Runtime/Prefabs/Models/VRV_Venue_CocktailTable.fbx",
        "Runtime/Prefabs/Models/VRV_Venue_VipVelvetRope.fbx",
        "Runtime/Prefabs/Models/VRV_Venue_KaraokeMicStand.fbx",
        "Runtime/Prefabs/Models/VRV_Venue_KaraokeMic.fbx",
        "Runtime/Prefabs/Models/VRV_Venue_TalkPanelDesk.fbx",
        "Runtime/Prefabs/Models/VRV_Venue_SponsorBackwall.fbx",
        "Runtime/Prefabs/Models/VRV_Venue_ExpoBooth.fbx",
        "Runtime/Prefabs/Models/VRV_Venue_CurtainValanceRig.fbx",
        "Runtime/Prefabs/Models/VRV_Addon_MirrorFrame.fbx",
        "Runtime/Prefabs/Models/VRV_Addon_NowPlayingHousing.fbx",
        "Runtime/Prefabs/Models/VRV_Light_BrandLaserPillar.fbx",
        "Runtime/Prefabs/Models/VRV_Light_SkyNeonRing.fbx",
        "Runtime/Prefabs/Models/VRV_Mod_StaffWristband.fbx",
        "Runtime/Prefabs/Models/VRV_Addon_AudioZonePylon.fbx",
    )
    expected_v260_shaders_and_scripts = (
        "Runtime/Shaders/VRVideoClubLightBeam.shader",
        "Runtime/Shaders/VRVideoClubLaserFan.shader",
        "Runtime/Shaders/VRVideoClubLedPixelBar.shader",
        "Runtime/Shaders/VRVideoClubDancefloor.shader",
        "Runtime/Shaders/VRVideoBrandingSurface.shader",
        # 8 Branding Engine v2 shaders (v2.22.0)
        "Runtime/Shaders/VRVideoBrandingCutout.shader",
        "Runtime/Shaders/VRVideoBrandingGobo.shader",
        "Runtime/Shaders/VRVideoBrandingPhotoWall.shader",
        "Runtime/Shaders/VRVideoBrandingHolo3D.shader",
        "Runtime/Shaders/VRVideoBrandingParticle.shader",
        "Runtime/Shaders/VRVideoBrandingLedTicker.shader",
        "Runtime/Shaders/VRVideoBrandingCloth.shader",
        "Runtime/Shaders/VRVideoBrandTintSurface.shader",
        # 8 Branding Engine v2 shared materials (v2.22.0)
        "Runtime/Prefabs/Assets/VRV_Mat_BrandingCutout.mat",
        "Runtime/Prefabs/Assets/VRV_Mat_BrandingGobo.mat",
        "Runtime/Prefabs/Assets/VRV_Mat_BrandingPhotoWall.mat",
        "Runtime/Prefabs/Assets/VRV_Mat_BrandingHolo3D.mat",
        "Runtime/Prefabs/Assets/VRV_Mat_BrandingParticle.mat",
        "Runtime/Prefabs/Assets/VRV_Mat_BrandingLedTicker.mat",
        "Runtime/Prefabs/Assets/VRV_Mat_BrandingCloth.mat",
        "Runtime/Prefabs/Assets/VRV_Mat_BrandTintSurface.mat",
        # Drivers & 3 Zero-Code UI Helper Scripts + Compiled UdonSharp Program Assets (v2.22.0)
        "Runtime/Visualizer/VRVideoClubLightshowDriver.cs",
        "Runtime/Visualizer/VRVideoVenueThemeDriver.cs",
        "Runtime/UI/VRVideoAudioZoneTrigger.cs",
        "Runtime/UI/VRVideoAudioZoneTrigger.asset",
        "Runtime/UI/VRVideoNowPlayingBoard.cs",
        "Runtime/UI/VRVideoNowPlayingBoard.asset",
        "Runtime/UI/VRVideoMirrorToggle.cs",
        "Runtime/UI/VRVideoMirrorToggle.asset",
    )

    assert len(expected_base_16_prefabs) == 16
    assert len(expected_moderation_6_prefabs) == 6
    assert len(expected_v2220_26_prefabs) == 26
    assert len(expected_all_48_prefabs) == 48
    assert len(expected_fbx_models) == 54

    actual_prefabs = sorted(
        p.relative_to(PACKAGE_DIR).as_posix()
        for p in (PACKAGE_DIR / "Runtime" / "Prefabs").rglob("*.prefab")
    )
    expected_prefabs = expected_all_48_prefabs
    assert actual_prefabs == sorted(expected_prefabs), (
        f"Expected {len(expected_prefabs)} VPM prefabs, found {len(actual_prefabs)}: {actual_prefabs}"
    )

    actual_fbx = sorted(
        p.relative_to(PACKAGE_DIR).as_posix()
        for p in (PACKAGE_DIR / "Runtime" / "Prefabs" / "Models").rglob("*.fbx")
    )
    assert actual_fbx == sorted(expected_fbx_models), (
        f"Expected exactly 54 Blender PBR .fbx models, found {len(actual_fbx)}: {actual_fbx}"
    )

    build_vpm_repo(tmp_path, "https://generablack.github.io/VR-Video")
    zip_path = tmp_path / "com.vrvideo.player-2.22.0.zip"
    assert zip_path.is_file()

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())
        for rel_asset in (*expected_prefabs, *expected_fbx_models, *expected_v260_shaders_and_scripts):
            assert (PACKAGE_DIR / rel_asset).is_file(), f"Missing v2.7.3 asset on disk: {rel_asset}"
            assert (PACKAGE_DIR / f"{rel_asset}.meta").is_file(), f"Missing .meta on disk: {rel_asset}.meta"
            assert rel_asset in names, f"Missing v2.7.3 asset in zip: {rel_asset}"
            assert f"{rel_asset}.meta" in names, f"Missing v2.7.3 .meta in zip: {rel_asset}.meta"
            assert zf.getinfo(rel_asset).file_size > 0, f"Empty v2.7.3 asset in zip: {rel_asset}"
            assert zf.getinfo(f"{rel_asset}.meta").file_size > 0, f"Empty v2.7.3 .meta in zip: {rel_asset}.meta"

    # Verify index.html highlights Default Branding Studio, Live Room Branding Atlas, Club Lightshow Suite & 16 Creator Prefabs
    html_text = (tmp_path / "index.html").read_text(encoding="utf-8")
    for snippet in (
        "Latest v2.22.0",
        "22 3D Creator Prefabs",
        "22 Production-Grade 3D Creator Prefabs",
        "27 Blender 5.3 PBR .fbx Models",
        "Remote Moderation &amp; Kill-Switch",
        "VRVideo_Moderation_Core",
        "Default Branding Studio",
        "Global &amp; World Profile Default Branding Studio",
        "defaultVenueMode",
        "Live Room Branding Atlas",
        "Venue Theme Engine",
        "60-Second Event Studio",
        "2048x2048",
        "3 Live Branding &amp; Venue Theme Prefabs",
        "VRVideo_EventBrand_WallSign",
        "VRVideo_EventBrand_StageBanner",
        "VRVideo_VenueTheme_Controller",
        "VRVideo/BrandingSurface",
        "VRVideoVenueThemeDriver",
        "Club &amp; Disco Lightshow Suite",
        "5 Club &amp; Disco Lightshow Prefabs",
        "VRVideo_MovingHead_Beam",
        "VRVideo_LaserArray_Bar",
        "VRVideo_LED_StrobeBar",
        "VRVideo_Dancefloor_Visualizer",
        "VRVideo_ClubLightshow_TrussRig",
        "VRVideo/ClubLightBeam",
        "VRVideo/ClubLaserFan",
        "VRVideo/ClubLedPixelBar",
        "VRVideo/ClubDancefloor",
        "VRVideoClubLightshowDriver",
        "_UdonVRVBands",
        "Strobe-Safe",
        "Try Live in VRChat",
        PUBLIC_SHOWCASE_WORLD_URL,
    ):
        assert snippet in html_text, f"Missing v2.7.1 highlight in index.html: {snippet}"

    # Verify 100% English docs & NS8 v2.7.3 across package, root, and showcase docs
    for rel_doc in (
        "README.md",
        "packages/com.vrvideo.player/README.md",
        "packages/com.vrvideo.player/CHANGELOG.md",
        "test-world/README.md",
    ):
        doc_text = (REPO_ROOT / rel_doc).read_text(encoding="utf-8")
        assert "2.22.0" in doc_text, f"Missing 2.22.0 mention in {rel_doc}"
        assert "VRVideo_EventBrand_WallSign" in doc_text, f"Missing WallSign branding doc in {rel_doc}"
        assert "VRVideo_VenueTheme_Controller" in doc_text, f"Missing VenueTheme controller doc in {rel_doc}"
        assert "VRVideo_ClubLightshow_TrussRig" in doc_text, f"Missing truss rig doc in {rel_doc}"
        assert "Strobe-Safe" in doc_text, f"Missing Strobe-Safe doc in {rel_doc}"
        assert "Schnellstart" not in doc_text, f"Non-English wording found in {rel_doc}"
        assert "Update-stabiler" not in doc_text, f"Non-English wording found in {rel_doc}"
        _assert_no_private_vrchat_ids(rel_doc, doc_text, allow_public_showcase=True)

    # Verify multi-version merge orders 2.7.3 ahead of 2.7.2 / 2.7.1 / 2.7.0 / 2.6.0 / 2.5.0 / 2.4.2 / 2.4.1 / 2.4.0
    existing = {
        "packages": {
            "com.vrvideo.player": {
                "versions": {
                    "2.7.2": {"name": "com.vrvideo.player", "version": "2.7.2", "zipSHA256": "a" * 64},
                    "2.7.1": {"name": "com.vrvideo.player", "version": "2.7.1", "zipSHA256": "8" * 64},
                    "2.7.0": {"name": "com.vrvideo.player", "version": "2.7.0", "zipSHA256": "7" * 64},
                    "2.6.0": {"name": "com.vrvideo.player", "version": "2.6.0", "zipSHA256": "6" * 64},
                    "2.5.0": {"name": "com.vrvideo.player", "version": "2.5.0", "zipSHA256": "5" * 64},
                    "2.4.2": {"name": "com.vrvideo.player", "version": "2.4.2", "zipSHA256": "2" * 64},
                    "2.4.1": {"name": "com.vrvideo.player", "version": "2.4.1", "zipSHA256": "1" * 64},
                    "2.4.0": {"name": "com.vrvideo.player", "version": "2.4.0", "zipSHA256": "0" * 64},
                }
            }
        }
    }
    merged = _merge_packages(
        existing,
        "com.vrvideo.player",
        "2.7.3",
        {"name": "com.vrvideo.player", "version": "2.7.3", "zipSHA256": "9" * 64},
    )
    assert list(merged["com.vrvideo.player"]["versions"].keys()) == ["2.7.3", "2.7.2", "2.7.1", "2.7.0", "2.6.0", "2.5.0", "2.4.2", "2.4.1", "2.4.0"]


def test_v280_moderation_prefabs_fbx_sfx_and_scripts_packaging(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    ver = meta["version"]

    expected_moderation_assets = (
        "Runtime/Moderation/VRVideoModerationManager.cs",
        "Runtime/Moderation/VRVideoModerationWarningAnimator.cs",
        "Runtime/Moderation/VRVideoModerationConsoleView.cs",
        "Runtime/Moderation/VRVideoStaffWristbandTracker.cs",
        "Runtime/Moderation/VRVideoModerationActionButton.cs",
        "Runtime/Moderation/Models/PROP_Mod_ComicHammers.fbx",
        "Runtime/Moderation/Audio/SFX_Mod_BonkWarn.wav",
        "Runtime/Moderation/Audio/SFX_Mod_BanThreat.wav",
    )
    expected_moderation_prefabs = (
        "Runtime/Prefabs/VRVideo_Moderation_Core.prefab",
        "Runtime/Prefabs/VRVideo_ModConsole_CheckInDesk.prefab",
        "Runtime/Prefabs/VRVideo_ModConsole_ControlBooth.prefab",
        "Runtime/Prefabs/VRVideo_Mod_HandheldAndWristband.prefab",
        "Runtime/Prefabs/VRVideo_Mod_ComicWarningRig.prefab",
        "Runtime/Prefabs/VRVideo_Mod_StaffBarrier_And_Banner.prefab",
    )

    real_out = tmp_path / "real-mod-vpm"
    build_vpm_repo(real_out, "https://generablack.github.io/VR-Video")
    zip_path = real_out / f"com.vrvideo.player-{ver}.zip"
    assert zip_path.is_file()

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())
        for rel_asset in expected_moderation_assets:
            assert (PACKAGE_DIR / rel_asset).is_file(), f"Missing moderation asset on disk: {rel_asset}"
            assert (PACKAGE_DIR / f"{rel_asset}.meta").is_file(), f"Missing .meta on disk: {rel_asset}.meta"
            assert rel_asset in names, f"Missing moderation asset in VPM zip: {rel_asset}"
            assert f"{rel_asset}.meta" in names, f"Missing moderation .meta in VPM zip: {rel_asset}.meta"
            assert zf.getinfo(rel_asset).file_size > 0
            assert zf.getinfo(f"{rel_asset}.meta").file_size > 0

        setup_src = zf.read("Editor/VRVideoSetupWindow.cs").decode("utf-8")
        for prefab_rel in expected_moderation_prefabs:
            prefab_name = Path(prefab_rel).stem
            assert f'SaveStandaloneAddonPrefab("{prefab_name}"' in setup_src, f"Missing builder in VRVideoSetupWindow: {prefab_name}"
            if ver != "2.7.3" or (PACKAGE_DIR / prefab_rel).is_file():
                assert (PACKAGE_DIR / prefab_rel).is_file(), f"Missing moderation prefab on disk: {prefab_rel}"
                assert prefab_rel in names, f"Missing moderation prefab in VPM zip: {prefab_rel}"

    # Isolated deterministic 22-prefab + moderation FBX + 2 WAV packaging check
    synth_pkg = tmp_path / "synth-mod-pkg"
    (synth_pkg / "Runtime" / "Prefabs" / "Models").mkdir(parents=True)
    (synth_pkg / "Runtime" / "Prefabs" / "Assets").mkdir(parents=True)
    (synth_pkg / "Runtime" / "Moderation" / "Models").mkdir(parents=True)
    (synth_pkg / "Runtime" / "Moderation" / "Audio").mkdir(parents=True)
    (synth_pkg / "package.json").write_text(
        json.dumps(
            {
                "name": "com.vrvideo.player",
                "displayName": "VR-Video Player",
                "version": "2.22.0",
                "unity": "2022.3",
                "description": "VR-Video v2.22.0 synthetic 22-prefab packaging check",
            }
        ),
        encoding="utf-8",
    )

    synth_assets = [
        *(f"Runtime/Prefabs/VRVideo_Mock_{idx:02d}.prefab" for idx in range(1, 17)),
        *expected_moderation_prefabs,
        *expected_moderation_assets,
    ]
    for rel_path in synth_assets:
        asset_file = synth_pkg / rel_path
        asset_file.write_bytes(b"VRVIDEO_V280_MODERATION_ASSET")
        asset_file.with_name(f"{asset_file.name}.meta").write_text(
            "fileFormatVersion: 2\nguid: 0123456789abcdef0123456789abcdef\n",
            encoding="utf-8",
        )

    monkeypatch.setattr("scripts.build_vpm_repo.PACKAGE_DIR", synth_pkg)
    synth_out = tmp_path / "synth-mod-out"
    build_vpm_repo(synth_out, "https://generablack.github.io/VR-Video")

    with zipfile.ZipFile(synth_out / "com.vrvideo.player-2.22.0.zip", "r") as zf:
        synth_names = set(zf.namelist())
        assert sum(1 for n in synth_names if n.startswith("Runtime/Prefabs/") and n.endswith(".prefab")) == 22
        for rel_path in synth_assets:
            assert rel_path in synth_names
            assert f"{rel_path}.meta" in synth_names
