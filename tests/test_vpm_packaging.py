import hashlib
import json
import zipfile
from pathlib import Path

from scripts.build_vpm_repo import PACKAGE_DIR, build_vpm_repo


def test_vpm_package_json_contains_required_vcc_fields() -> None:
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    assert meta["name"] == "com.vrvideo.player"
    assert meta["unity"] == "2022.3"
    assert "com.vrchat.worlds" in meta["vpmDependencies"]
    assert "com.unity.textmeshpro" in meta["dependencies"]
    assert "com.llealloo.audiolink" not in meta["vpmDependencies"]


def test_build_vpm_repo_produces_valid_zip_and_matching_sha256(tmp_path: Path) -> None:
    meta = json.loads((PACKAGE_DIR / "package.json").read_text(encoding="utf-8"))
    ver = meta["version"]
    index = build_vpm_repo(tmp_path, "https://media.example.com/vpm")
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

    written_index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert written_index["id"] == "com.vrvideo.vpm"
