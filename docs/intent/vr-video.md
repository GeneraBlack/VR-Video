# Statement of Intent: VR-Video (VRChat World Plugin + NethServer 8 Media Service)

**Status:** Bestätigt (2026-12-12)

## Ziel (Outcome)
Ein langfristig update-stabiles, wiederverwendbares VRChat-World-Plugin (VCC/VPM) für synchronisierte Video- und Audio-Wiedergabe (YouTube, Playlists, generelle Streams) auf PC, Quest/Android und iOS mit AudioLink-Anbindung und automatischer Visualisierung auf den Videoplayer-Flächen bei reinen Audio-Formaten (MP3 usw.) — gekoppelt an ein schlankes NethServer-8-Modul, über das laufende Updates zentral eingespielt werden, ohne dass World-Creator ihre Welten neu hochladen müssen.

## Nutzer (User)
VRChat-World-Creator (inkl. eigener Welten), die den Player einmal einbauen und dauerhaft ohne ständige Unity-Reuploads betreiben wollen.

## Warum jetzt (Why now)
Bestehende VRChat-Videoplayer bleiben oft monatelang ohne Updates, brechen bei YouTube-/Stream-Änderungen oder plattformübergreifend (Quest/Android, iOS) ab und lassen die Videoplayer-Flächen bei reinen Audio-Formaten (MP3, Audio-Streams) schwarz/leer.

## Erfolgskriterien (Success)
1. **Stabiler In-World-Kern (eigenständig lauffähig ohne Server):**
   - Drop-in VCC/VPM-Paket für VRChat Worlds (UdonSharp).
   - Synchronisierte Wiedergabe für alle Spieler inkl. Late-Joiner.
   - Bedienung über In-World-UI (URL-Eingabe, Play/Pause/Seek, Lautstärke, Queue/Playlist, Master/Owner/Alle-Lock).
   - Multi-Screen-Unterstützung (mehrere Flächen teilen sich denselben Player).
   - Editor-YouTube-Playlist-Importer (Editor-seitig als `VRCUrl[]` einbackbar) + In-World-Queue.
   - Plattformübergreifender Backend-Wechsel (AVPro / UnityVideo) für PC, Quest/Android und iOS.
   - AudioLink-Anbindung (optional, standardkonform).
   - Automatischer Audio-Visualizer direkt auf den Videoplayer-Flächen bei Audio-only-Medien (MP3, OGG, Audio-Streams usw.).
   - Direkt-URL-Fallback ohne Serverpflicht.
   - Fest versioniertes, langfristig stabiles Protokoll zum NS8-Dienst.
2. **Zentrale Updates ausschließlich über NethServer 8 (ohne Welt-Reupload):**
   - YouTube-/Stream-Extraktion (inkl. `yt-dlp`-Auto-Update), dynamische Playlist-Auflösung, PC/Quest/iOS-Stream-Kompatibilität und Remote-Konfiguration werden zentral auf dem NethServer-8-Modul aktualisiert.
   - Bereits hochgeladene VRChat-Welten profitieren sofort von NS8-Updates ohne erneuten Unity-Upload.

## Rahmenbedingungen (Constraints)
- **In-World first:** Alles Stabile läuft direkt in VRChat/Udon; Standardbetrieb mit Direkt-URLs benötigt keinen laufenden Server.
- **Update-Stabilität:** Strikt rückwärtskompatibler, versionierter Vertrag zwischen VRChat-Plugin und NS8-Modul.
- **NethServer 8:** Der optionale Serverdienst wird als schlankes, selbst hostbares NS8-Rootless-Container-Modul umgesetzt.
- **VRChat-Plattformgrenzen:** Harte SDK-/Engine-Grenzen (`VRCUrl`-Sandbox, AVPro vs. UnityVideo, Quest/Android/iOS-Performance und Audio-Pipelines) werden strikt beachtet.

## Bewusst nicht im Scope (v1)
- Serverpflicht für einfachen Direktbetrieb.
- Externes Web-Dashboard mit Benutzerkonten/Logins.
- Untertitel / Karaoke-Texte.
- Komplexe 3D-Visualizer-/DMX-Bühnenlicht-Rigs neben den Player-Flächen.
- Patreon-/Rollen-/externe Whitelist-Integrationen.
