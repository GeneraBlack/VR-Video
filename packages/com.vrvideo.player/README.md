# VR-Video Player (`com.vrvideo.player`)

Update-stabiler VRChat-World-Video- & Audio-Player (PC, Quest/Android, iOS) — 100 % abwärtskompatibel zu Protocol `v1`, Direct-First und vollständig offline-/serverlos nutzbar oder mit dem optionalen NethServer-8-Media-Relay (`ns8-vrvideo`).

## Highlights (`v1.6.0`)

- **Dual-Backend & Late-Joiner-Sync:** `VRCAVProVideoPlayer` + `VRCUnityVideoPlayer` mit automatischem Fallback, Multi-Screen-Sync und zentralen 5,2-Sekunden-Download-Schedulern (`VRCStringDownloader` & `VRCImageDownloader` inkl. Quest-VRAM-sicherem `Dispose()`).
- **4-Tab World-Space Control Deck:**
  1. **Control:** Direkte URL-Eingabe, Wiedergabe/Seek/Volume/Loop/Backend/Lock, Visualizer-Umschalter, **Fair Queue**, **Vote-to-Skip**, **Kapitel (`< Ch` / `Ch >`)**, **Auto-Skip Sponsors** und **Approval-Queue** (`Approve` / `Reject`).
  2. **Playlists:** Lokale Demo-/Editor-Playlists sowie live synchronisierte NS8- & Community-Playlists.
  3. **Server Lists:** Quest-sicherer 64er-Seiten-Browser für bis zu 2.048 Einträge (Jellyfin, JSON/CSV-Kataloge).
  4. **Display & Remote:** Lokale Komfort-/Kino-Einstellungen (3D, Aspect, Ambilight, Audio, Untertitel, Helligkeit/Gamma) sowie der **QR-Web-Remote** (`Room 01`–`Room 16`).
- **3 fertige Creator-Prefab-Skins (`Runtime/Prefabs/`):**
  - `VRVideo_ModernGlass.prefab` — schwebendes dunkles Glas-Panel + 16:9-Screen + dezente Ambilight-Kante + Untertitel-Bar.
  - `VRVideo_CinemaConsole.prefab` — geneigtes Kino-Steuerpult + Widescreen-Bezel + Raum-Ambilight + Untertitel-Overlay.
  - `VRVideo_ClubDJDeck.prefab` — kompaktes DJ-/Club-Pult + 2 flankierende AudioLink-Visualizer-Säulen + Club-Plasma-Preset.
- **Cover-Art & 5 GPU-Visualizer-Themes (`VRVideo/ScreenVisualizer`):** Automatische Album-Cover-Card über Audio-Tracks sowie 5 Quest/GLES3-kompatible Modi (`Spectrum`, `Radial`, `Wave`, `Synthwave`, `Plasma`) mit AudioLink-Farbunterstützung (0.3.x & 1.x ohne harte Paket-Abhängigkeit).
- **100 % GPU-Ambilight (`VRVideo/Ambilight` + `VRVideoAmbilightDriver`):** Dynamischer Raum-Glow direkt aus der aktiven Video-Textur oder AudioLink-Palette — ohne `ReadPixels` und ohne Zusatzkameras (`Off` / `Subtle` / `Vivid`).
- **3D-Kino & lokale Komfort-Optionen:** Pro Spieler umschaltbares 3D-Stereo (`2D` / `3D SBS` / `3D Over-Under`), Seitenverhältnis (`16:9` / `21:9 Cinema` / `4:3`), `Brightness` & `Gamma` sowie `2D/3D Spatial Audio` (`VRVideoAudioLinkBridge`).
- **QR-Web-Remote (16 Räume) & Live-Suche:** Bis zu 16 isolierte Room-Kanäle (`Room 01`–`Room 16` mit eigenem QR-Code und optionaler 4-stelliger PIN) sowie mobile Live-Suche über angebundene Jellyfin-Bibliotheken, Kataloge und YouTube direkt im öffentlichen NS8-Web-Portal (`/remote/{room}`).
- **Synchronisierte Untertitel (`VRVideoSubtitleController`):** SRT/VTT-Untertitel (YouTube & Jellyfin) als kompaktes Udon-JSON mit O(log N)-Sync, lokalem `CC: On/Off` und Schriftgrößenwahl (`S`/`M`/`L`).
- **Kapitel & optionales SponsorBlock:** YouTube-Kapitel direkt aus `catalog.json` sowie opt-in SponsorBlock-Segmente (Owner-synchronisierter Sprung).
- **Social Fair-Play & Moderation:** Round-Robin-**Fair Queue**, Quorum-basiertes **Vote-to-Skip** (bereinigt getrennte Spieler automatisch) und **Approval-Modus (`LOCK_APPROVAL`)** für moderierte Gäste-Vorschläge.

## Schnellstart in Unity (VCC)

1. Paket über euer VPM-Repository in der VRChat Creator Companion (VCC) App hinzufügen.
2. Entweder eines der 3 fertigen Prefabs unter `Packages/com.vrvideo.player/Runtime/Prefabs/` direkt in die Szene ziehen **oder** in Unity `Tools → VR-Video → Player Setup & NS8 Baker` öffnen.
3. Gewünschten Skin (`ModernGlass` / `CinemaConsole` / `ClubDJDeck`) wählen und **Create Complete VR-Video Player Rig in Scene** klicken (bei bestehenden Rigs optional **Wire Ambilight & Subtitles** nutzen).
4. Optional: Unter **2. NethServer 8 v1 Slot Baker** eure NS8-URL (z. B. `https://media.example.com`) eintragen und **Bake NS8 v1 Endpoints & Platform Slots** klicken (backt Katalog-, Server-Listen-, Thumbnail-, Untertitel- und 16 Room-Remote-Slots).
5. Welt für PC, Android/Quest und iOS bauen & hochladen.
