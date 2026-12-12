# VR-Video Player (`com.vrvideo.player`)

Update-stabiler VRChat-World-Video- & Audio-Player (PC, Quest/Android, iOS) mit:
- Dual-Backend (`VRCAVProVideoPlayer` + `VRCUnityVideoPlayer`) inkl. automatischem Fallback
- Synchronisierter Wiedergabe (Late-Joiner-Sync, Queue, Master/Owner-Lock, Multi-Screen)
- AudioLink-Anbindung (0.3.x & 1.x ohne harte Paket-Abhängigkeit)
- Automatischem GPU-Audio-Visualizer direkt auf allen Videoplayer-Flächen bei reinen Audio-Formaten (MP3, OGG, WAV, FLAC, Radio)
- Fest versioniertem `v1`-Protokoll für den optionalen NethServer-8-Media-Relay (`ns8-vrvideo`), sodass YouTube-/Playlist-/Stream-Updates zentral auf NS8 eingespielt werden können, ohne Welten neu hochzuladen.

## Schnellstart in Unity (VCC)
1. Paket über euer VPM-Repository in der VRChat Creator Companion (VCC) App hinzufügen.
2. In Unity `Tools → VR-Video → Player Setup & NS8 Baker` öffnen.
3. **Create Complete VR-Video Player Rig in Scene** klicken.
4. Optional: Unter **2. NethServer 8 v1 Slot Baker** eure NS8-URL (z. B. `https://media.example.com`) eintragen und **Bake NS8 v1 Endpoints & Platform Slots** klicken.
5. Welt für PC, Android/Quest und iOS bauen & hochladen.
