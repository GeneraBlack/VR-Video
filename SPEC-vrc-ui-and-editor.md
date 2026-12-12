# Spec: `vrc-ui-and-editor`

## Objective
Deliver a drop-in VRChat Creator Companion (VPM) package (`com.vrvideo.player`) with a clean, Quest/iOS-friendly In-World UI controller, a 1-click Unity Editor rig builder, NS8 `v1` 256-slot baker, offline Editor YouTube playlist importer, AudioLink auto-linker, and an automated VPM repository generator (`index.json` + `.zip` + SHA-256).

## Tech Stack
- UdonSharp 1.x + Unity UI (`UnityEngine.UI`, `TMPro`, `VRCUrlInputField`)
- Unity Editor C# (`UnityEditor`) for scene/prefab generation, NS8 slot baking, and offline playlist baking
- VPM (`package.json`) + Python VPM repository builder (`scripts/build_vpm_repo.py`)

## Commands
- Build VPM package zip & VCC repository manifest: `.venv\Scripts\python scripts/build_vpm_repo.py --repo-url https://media.example.com/vpm`
- Run VPM packaging & UI/Editor lint tests: `.venv\Scripts\python -m pytest tests/test_vpm_packaging.py -v` + `dotnet test tests/VRVideoCore.Tests/VRVideoCore.Tests.csproj`

## Project Structure
- `packages/com.vrvideo.player/package.json` — VPM manifest (`unity: "2022.3"`, `vpmDependencies: { "com.vrchat.worlds": ">=3.7.0" }`)
- `packages/com.vrvideo.player/Runtime/UI/VRVideoUIController.cs` — UdonSharp In-World UI controller (URL input, transport, sliders, queue/catalog pagination, visualizer mode toggle)
- `packages/com.vrvideo.player/Editor/VRVideo.Editor.asmdef` — Editor-only assembly definition
- `packages/com.vrvideo.player/Editor/VRVideoSetupWindow.cs` — 1-click Player Rig spawner, NS8 256-slot baker, offline YouTube playlist importer, AudioLink auto-linker
- `packages/com.vrvideo.player/Editor/VRVideoRemoteClientEditor.cs` — Custom Inspector for quick NS8 slot rebaking & diagnostics
- `scripts/build_vpm_repo.py` — Builds VPM `.zip` and VCC `index.json`
- `tests/test_vpm_packaging.py` — Validates `package.json`, VPM zip output, and VCC `index.json` integrity

## Boundaries
- Always: Keep In-World UI zero-allocation (fixed paginated buttons, no runtime `Instantiate`); keep Editor code strictly inside `Editor/` assembly
- Ask first: Adding third-party Unity asset dependencies outside TextMeshPro and VRChat Worlds SDK
- Never: Include `Editor/` scripts in the Runtime assembly or break existing serialized field names

## Success Criteria
- `VRVideoUIController.cs` passes UdonSharp static lint checks via `dotnet test`
- `VRVideoSetupWindow` creates a fully wired player hierarchy (dual backends, screen, AudioLink bridge, visualizer driver, world-space UI) in one click
- `scripts/build_vpm_repo.py` produces a valid VCC `index.json` + `.zip` with matching SHA-256 verified by `pytest`
