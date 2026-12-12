# Spec: `vrc-player-core`

## Objective
Provide an ultra-stable, update-resilient VRChat Worlds UdonSharp core (`packages/com.vrvideo.player/Runtime/`) that runs standalone for direct URLs/streams and seamlessly consumes the NethServer 8 `v1` protocol (`config.json`, `catalog.json`, platform-specific `VRCUrl` slots `0..255`) so worlds never require re-uploads when YouTube or streaming platforms change.

## Tech Stack
- Unity 2022.3.22f1 + VRChat Worlds SDK3 (`com.vrchat.worlds` / UdonSharp 1.x)
- Optional soft integration with AudioLink (`com.llealloo.audiolink` 0.3.x & 1.x via Udon variable/event reflection — zero hard compile dependency)
- Pure C# logic unit tests via .NET SDK (`dotnet test tests/VRVideoCore.Tests/VRVideoCore.Tests.csproj`)

## Commands
- Run C# logic & UdonSharp-rule tests: `dotnet test tests/VRVideoCore.Tests/VRVideoCore.Tests.csproj`

## Project Structure
- `packages/com.vrvideo.player/Runtime/Core/VRVideoRules.cs` — Pure UdonSharp-safe static rules (audio-only URL detection, backend resolution, drift/sync math, permission checks, queue shifting)
- `packages/com.vrvideo.player/Runtime/Core/VRVideoPlayerCore.cs` — Main synced UdonSharp controller (dual AVPro + UnityVideo backends, late-joiner sync, permissions, queue, retries, fallback)
- `packages/com.vrvideo.player/Runtime/Core/VRVideoBackendBridge.cs` — Per-backend callback router (`OnVideoReady`, `OnVideoStart`, `OnVideoEnd`, `OnVideoError`, `OnVideoLoop`)
- `packages/com.vrvideo.player/Runtime/Core/VRVideoRemoteClient.cs` — NS8 `v1` client (`VRCStringDownloader` + `VRCJson` parser for `config.json` & `catalog.json` + compile-time `#if UNITY_ANDROID` / `#if UNITY_IOS` slot pool)
- `packages/com.vrvideo.player/Runtime/Core/VRVideoScreenManager.cs` — Multi-screen renderer binder (`MaterialPropertyBlock` texture, AVPro flip flag, automatic audio-only visualizer mix)
- `packages/com.vrvideo.player/Runtime/Core/VRVideoAudioLinkBridge.cs` — Soft AudioLink integration & volume/mute speaker control
- `packages/com.vrvideo.player/Runtime/VRVideo.Runtime.asmdef` — Unity Assembly Definition referencing UdonSharp & VRC SDK3
- `tests/VRVideoCore.Tests/` — xUnit test project verifying `VRVideoRules` + UdonSharp static compatibility lint checks

## Code Style
- Strictly UdonSharp 1.x compliant C#: no LINQ, no generic collections, no `try/catch`, no `async/await`, explicit Unity null checks, `[UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]`
- Defensive `VRCJson` parsing: ignore unknown keys, fallback safely when optional keys are absent or NS8 is unreachable
- Sync slot index (`syncedSlotIndex`) rather than platform-specific URLs so PC, Quest/Android, and iOS clients in the same instance each load their own optimal platform stream in sync

## Testing Strategy
- Unit tests via `dotnet test` covering: audio-only extension & stream detection, backend priority selection (audio-only -> UnityVideo preference, domain override, platform default, fallback toggle), sync playback timestamp projection and drift correction threshold, permission checks (Everyone / Master / InstanceOwner), and queue FIFO/bounds operations
- Static UdonSharp compliance tests verifying Runtime `.cs` files contain zero forbidden UdonSharp constructs (`System.Linq`, `try {`, `async `, `List<`, `Dictionary<`, etc.)

## Boundaries
- Always: Keep `vrc-player-core` 100% functional without any NS8 server configured; never introduce a hard compile dependency on `com.llealloo.audiolink`
- Ask first: Adding new synced network variables that exceed VRChat manual sync limits or changing baked slot array structure
- Never: Attempt runtime `new VRCUrl(string)` construction or hardcode external server hostnames

## Success Criteria
- All Runtime scripts compile cleanly against VRChat SDK3 / UdonSharp 1.x rules
- Audio-only media automatically prefers UnityVideo (for reliable AudioLink + spectrum extraction on PC/Quest/iOS) and signals `IsAudioOnlyActive` to `VRVideoScreenManager`
- `dotnet test` passes 100% across logic tests and UdonSharp compliance checks
