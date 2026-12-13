# VR-Video Player (`com.vrvideo.player`)

Update-stabiler VRChat-World-Video- & Audio-Player (PC, Quest/Android, iOS) — 100 % abwärtskompatibel zu Protocol `v1`, Direct-First und vollständig offline-/serverlos nutzbar oder mit dem optionalen NethServer-8-Media-Relay (`ns8-vrvideo`).

## Highlights (`v1.9.0`)

- **Austauschbares Idle-Poster / Event-Branding ohne Welt-Reupload:** `VRVideo/ScreenVisualizer`, `VRVideoScreenManager` und `VRVideoRemoteClient` laden optional euer Club-/Event-Poster von `/api/v1/branding/idle.jpg` (gesteuert über `hasIdleBranding` & `idleBrandingVersion` in `config.json`, mit striktem `IVRCImageDownload.Dispose()`) und rendern es gestochen scharf im Auto-Fit-Leerlauf.
- **Multi-Instanz Watch-Party („Event-Sync“):** Wenn auf einem Raum Event-Sync aktiv ist, richtet der Instance Master `_syncedStartServerTime` automatisch an den Server-Zeitstempeln (`serverNowUnix` / `eventStartedAtUnix`) aus — mehrere VRChat-Instanzen laufen synchron im Gleichschritt.
- **In-World „Now Playing / Up Next“-Screen-Toast:** Dezentes World-Space-Banner (`ScreenToastCanvas`) am oberen Rand von `MainScreen`, das bei jedem Trackwechsel automatisch 5 Sekunden lang den aktuellen und nächsten Track anzeigt und bei Inaktivität `0` GPU-Last erzeugt.
- **Auto-Aspect Twitch/AVPro-Skalierung, 3-Zeilen-Karaoke & In-World Room PIN:** 6 Aspect-Modi (`Auto` / `16:9` / `21:9` / `4:3` / `9:16` / `Fill`), AVPro-Stride-Fix, `visualizerOnlyRenderers[]`, 3-Zeilen-Karaoke mit LRCLIB-Sync-Offset (`+/-2.0s`), 4-stelliger In-World-PIN (`pinTag`-verifiziert) sowie SoundCloud, Spotify-Bridge, 40.000+ Internetradio-Sender, Playlist-Import & Host-/Gäste-Modus über NS8 `v1.9.0`.
- **Dual-Backend & Late-Joiner-Sync:** `VRCAVProVideoPlayer` + `VRCUnityVideoPlayer` mit automatischem Fallback, Multi-Screen-Sync und zentralen 5,2-Sekunden-Download-Schedulern (`VRCStringDownloader` & `VRCImageDownloader` inkl. Quest-VRAM-sicherem `Dispose()`).
- **4-Tab World-Space Control Deck & 3 Creator-Prefab-Skins (`Runtime/Prefabs/`):** `VRVideo_ModernGlass.prefab`, `VRVideo_CinemaConsole.prefab` und `VRVideo_ClubDJDeck.prefab` mit Cover-Art, 5 GPU-Visualizern, 9-Tap-GPU-Ambilight, 3D SBS/OU, 512 Rooms + 512 Shared Dynamic Slots, 2.048 Server-List-Slots, Fair Queue, Vote-to-Skip und Approval Queue.

## Schnellstart in Unity (VCC)

1. Paket per 1-Klick-VCC-Link (`https://generablack.github.io/VR-Video/`) in der VRChat Creator Companion (VCC) App hinzufügen.
2. Entweder eines der 3 fertigen Prefabs unter `Packages/com.vrvideo.player/Runtime/Prefabs/` direkt in die Szene ziehen **oder** in Unity `Tools → VR-Video → Player Setup & NS8 Baker` öffnen.
3. Gewünschten Skin (`ModernGlass` / `CinemaConsole` / `ClubDJDeck`) wählen und **Create Complete VR-Video Player Rig in Scene** klicken (bei bestehenden Rigs optional **Wire Ambilight & Subtitles** nutzen).
4. Optional: Unter **2. NethServer 8 v1 Slot Baker** eure NS8-URL (z. B. `https://media.example.com`) eintragen und **Bake NS8 v1 Endpoints** klicken (backt Katalog-, Server-Listen-, Thumbnail-, Untertitel-, Idle-Branding- und 512 Room-Remote- + 512 Shared-Dynamic-Slots).
5. Welt für PC, Android/Quest und iOS bauen & hochladen.
