# Übergabe-Paket (Prefab- & Code-Wiederverwendung): World Moderation & Admin Suite aus FurWorld (`v9.4–v9.6`)

**Empfänger:** `VR-Video` / `ns8-vrvideo` Team (`com.vrvideo.player` `v2.8.0`)  
**Quelle:** **FurWorld — Waterfall Cove** (`d:\Avatare\FurWorld`)  
**Ergänzt:** Backend- & Protocol-`v1`-Spezifikation ([vrvideo_option_c_moderation_spec.md](file:///C:/Users/Gener/.gemini/antigravity/brain/7cdc36cc-e191-4fcf-a34f-7bdb8ca90c5a/vrvideo_option_c_moderation_spec.md))

---

## 1. Kurzüberblick — Was das VR-Video-Team 1:1 übernehmen kann

Im Rahmen von **Waterfall Cove v9.4, v9.5 und v9.6** wurde bereits eine komplette, produktionsreife, **100 % reine UdonSharp- & Quest-sichere World-Moderation- & Admin-Suite** entwickelt, unabhängig gegen alle Compiler-/Udon-Regeln geprüft (`7/7` strikte Roslyn-Builds, `0` Warnungen, `0` Fremd-Dependencies außer VRChat SDK3 + UdonSharp + TextMeshPro) und visuell validiert.

Das VR-Video-Team muss **nichts davon from scratch neu schreiben** — sowohl die **3.311 Zeilen UdonSharp-Runtime**, die **Blender-5.3-PBR-Comic-Props**, die **2 prozeduralen Comic-Soundeffekte** als auch das **UI-/Prefab-Baukasten-Layout** lassen sich direkt extrahieren, in den Namespace `VRVideo` portieren und als neue **Drop-In Moderation Creator Prefabs** in `com.vrvideo.player v2.8.0` (inkl. *1-Click Auto-Attach* im `VRVideoSetupWindow`) ausliefern.

---

## 2. Komplettes Asset- & Code-Inventar (sofort wiederverwendbar)

### 2.1 Reine UdonSharp-Runtime (`3.311` Zeilen — `0` LINQ, `0` `foreach`, `0` `List<T>`, `0` Per-Frame-GC)

| Datei | Umfang | Verantwortung & Wiederverwendbarkeit |
| :--- | :---: | :--- |
| [ResortModerationManager.cs](file:///d:/Avatare/FurWorld/Assets/FurWorld/Runtime/ResortModerationManager.cs) | `2.120` Zeilen (`73,7 KB`) | Zentrale `[UdonBehaviourSyncMode(Manual)]`-Engine: 3-Stufen-Rechtesystem, paginierte 80-Spieler-Liste (Waiting → Approved → Staff sortiert), Spawn-Protection-Gate, 4-Layer Control-Booth-Lockout, QvPen-/Pickup-Lock, Global Reset, Crowd-Voice-Ducking, 3 Broadcast-Banner, 1-Klick Panic Lockdown, persönliches Clipboard, 2-Stufen Comic-Warnungen (**27 fertige `ACTION_*`-Codes**). |
| [ModerationWarningAnimator.cs](file:///d:/Avatare/FurWorld/Assets/FurWorld/Runtime/ModerationWarningAnimator.cs) | `802` Zeilen (`31,1 KB`) | Netzwerksynchronisierte, prozedural keyframte **2-Stufen Comic-Warnanimation** (`Tier 1: Bonk Warn 8,8 s` / `Tier 2: Ban Threat 9,5 s`) mit Head-Bone-Tracking (`0,8 m` bis `2,30 m+` Avatare), `MaterialPropertyBlock`-Alarm-Puls (`0` Echtzeitlichter, `0` Material-Clones), Billboard-Tafel & 3D-Spatial-Audio. |
| [ModerationConsoleView.cs](file:///d:/Avatare/FurWorld/Assets/FurWorld/Runtime/ModerationConsoleView.cs) | `180` Zeilen (`6,7 KB`) | Event-getriebener, `0`-`Update()` UI-Binder für beliebig viele Konsolen gleichzeitig (Arrival Desk, Control Booth, Handheld Clipboard): Guest/Staff-Sichtbarkeits-Split (`staffOnlyControlsRoot` vs. `guestPinPanelRoot`), 6-Zeilen-Highlight via `MPB`, 6 Status-LED-Paare. |
| [StaffWristbandTracker.cs](file:///d:/Avatare/FurWorld/Assets/FurWorld/Runtime/StaffWristbandTracker.cs) | `170` Zeilen (`6,5 KB`) | Post-IK `LateUpdate()` **Staff-Armband-Tracker am linken Handgelenk** (`Lerp(LeftHand, LeftLowerArm, 0.22f)` + Non-Humanoid-Fallback), Open/Stowed Status-LEDs, Desktop-Hotkey **`M`** (`0,35 s` Debounce), Instant-Fast-Exit für Nicht-Staff (`0` CPU für Gäste). |
| [ModerationActionButton.cs](file:///d:/Avatare/FurWorld/Assets/FurWorld/Runtime/ModerationActionButton.cs) | `39` Zeilen (`1,3 KB`) | Ultraleichter `0`-`Update()` Tactile-Button-Proxy (`actionCode`, `actionArg`, `promptText`) — entkoppelt beliebige 3D- oder Canvas-Buttons sauber vom Manager. |

### 2.2 Integrations-Hooks (Referenz-Beispiele für Fremdsysteme)

| Datei | Relevante Anbindung |
| :--- | :--- |
| [ResortTeleportMap.cs](file:///d:/Avatare/FurWorld/Assets/FurWorld/Runtime/ResortTeleportMap.cs) | Zeigt den 3-Zeilen-Check `moderationManager.IsLocalPlayerTeleportAllowed()`, um Teleport-Bypass bei aktiver Spawn Protection zu blockieren. |
| [ArenaEventHostController.cs](file:///d:/Avatare/FurWorld/Assets/FurWorld/Runtime/ArenaEventHostController.cs) | Zeigt die `CanControl()`-Anbindung über `moderationManager.IsControlBoothUnlockedForLocal()` — exakt das gleiche Pattern passt 1:1 in `VRVideoRules.CanControl()` / `VRVideoPlayerCore`! |

### 2.3 3D-Assets, Prozedurale SFX & Builder-/QA-Referenz

| Asset / Script | Umfang & Specs |
| :--- | :--- |
| [build_moderation_hammers.py](file:///d:/Avatare/FurWorld/blender/build_moderation_hammers.py) → [PROP_Mod_ComicHammers.fbx](file:///d:/Avatare/FurWorld/Assets/FurWorld/Models/Blender/PROP_Mod_ComicHammers.fbx) | **Blender 5.3.1 Generator + fertiges FBX (`116 KB`, `2.172` Tris total, `0/66` invertierte Shells, UV0+UV1):** 4 separate Meshes mit exakten Pivots — `Comic_BonkMallet` (`632` t), `Comic_BanHammer` (`688` t), `Comic_AlarmHalo` (`512` t), `Comic_StarCrown` (`340` t). Reines PBR-Material-Sharing (`+0` neue Materialien), **`+0` Idle-Tris**. |
| [SFX_Mod_BonkWarn.wav](file:///d:/Avatare/FurWorld/Assets/FurWorld/Audio/SFX_Mod_BonkWarn.wav) & [SFX_Mod_BanThreat.wav](file:///d:/Avatare/FurWorld/Assets/FurWorld/Audio/SFX_Mod_BanThreat.wav) | 2 lizenzfreie, vollständig prozedural generierte 16-Bit Mono `22050 Hz` WAV-Effekte (`51,7 KB` Cartoon-Wood-Bonk + Dizzy-Chime; `77,6 KB` Klaxon-Siren + Anvil-Gong) — Generator-Code liegt direkt in [WaterfallCoveCommunityPresetsBuilder.cs](file:///d:/Avatare/FurWorld/Assets/FurWorld/Editor/ArtPipeline/WaterfallCoveCommunityPresetsBuilder.cs#L8076). |
| [WaterfallCoveCommunityPresetsBuilder.cs](file:///d:/Avatare/FurWorld/Assets/FurWorld/Editor/ArtPipeline/WaterfallCoveCommunityPresetsBuilder.cs#L6601-L8400) | Komplette Unity-Referenz für alle 7 Baugruppen (`BuildModerationAndSpawnProtectionSuite`, `BuildArrivalModConsole`, `BuildControlBoothModConsole`, `BuildPortableModClipboard`, `BuildControlBoothStaffBarriers`, `BuildModBroadcastBanners`, `BuildModWarningRig`, `BuildModStaffWristband`). |
| [ArtQualityValidator.cs](file:///d:/Avatare/FurWorld/Assets/FurWorld/Editor/ArtPipeline/ArtQualityValidator.cs#L3695) | Automatisierter Step-14-Gate-Validator (prüft Spawn-Default OFF, Booth-Lock Default ON, Layer-2 Raycaster/Collider/Udon-Wiring, Clipboard-Sichtbarkeit & 0-Overlap). |
| Visuelle Referenz-Renders | [V94_01](file:///d:/Avatare/FurWorld/blender/renders/V94_01_moderation_suite_and_booth_lock.png) (Suite & Booth-Lock), [V95_01](file:///d:/Avatare/FurWorld/blender/renders/V95_01_comic_bonk_and_ban_hammer_preview.png) (Bonk & Ban Hammer), [V96_01](file:///d:/Avatare/FurWorld/blender/renders/V96_01_staff_wristband_and_clipboard_preview.png) (Armband & Toggle-Clipboard). |

---

## 3. Vorgeschlagener VR-Video Prefab-Baukasten (analog zu den 16 VR-Video-Prefabs)

Auf Basis der oben gelisteten Komponenten kann das `VR-Video`-Team **6 modulare Drop-In Moderation Prefabs** (1-Click Auto-Attach im `VRVideoSetupWindow`) schnüren:

1. **`VRVideo_Moderation_Core.prefab`**
   - Enthält `VRVideoModerationManager` (portiert aus `ResortModerationManager`) + optionalen Link auf `VRVideoPlayerCore` / `VRVideoRemoteClient` (`v2.8.0` Option C) + aktive Controller-Container (`Mod_WarningController`, `Mod_StaffWristbandController`).
2. **`VRVideo_ModConsole_CheckInDesk.prefab`**
   - Kompakte Tischkonsole für den Spawn/Check-In mit striktem **Guest/Staff-Split**: Gäste sehen nur die optionale PIN-Leiste (bzw. gar keine Controls, wenn Remote-Staff aktiv ist); Staff sieht Spielerliste + `Approve` / `Approve All` / `To Spawn` / `Staff +/-` / `Spawn Prot` / `Panic Lock` / `Clipboard` / `Bonk Warn` / `Ban Threat`.
3. **`VRVideo_ModConsole_ControlBooth.prefab`**
   - Vollwertige Admin-Standkonsole (alle 27 Aktionen inkl. PIN-Konfiguration, `Booth Lock`, `Lock QvPens`, `Lock Pickups`, `Reset Pickups`, `Crowd Duck`, Broadcast-Sender, `Panic Lock / Release`, `Bonk Warn`, `Ban Threat`).
4. **`VRVideo_Mod_HandheldAndWristband.prefab`**
   - **Persönliches lokales Handheld-Clipboard** (`VRCPickup`, `0` `VRCObjectSync`, bis zu 16 Mods gleichzeitig, `Hide`-Button oben rechts, `Bonk Warn` & `Ban Threat`) **+** das **Staff-Armband am linken Handgelenk** (`MOD`-Badge, Open/Stowed-LED, nicht-fester Trigger, Desktop-Taste **`M`**) **+** optionaler Ständer mit Toggle-Trigger.
5. **`VRVideo_Mod_ComicWarningRig.prefab`**
   - Das komplette **2-Stufen Comic Bonk & Ban Hammer VFX-Rig** (`PROP_Mod_ComicHammers.fbx` + `ModerationWarningAnimator` + 2 Partikelsysteme + Unlit Spotlight-Kegel + Billboard-Plaque + 3D-Audio mit den 2 WAV-SFX). Startet deaktiviert → **`0` aktive Tris im Ruhezustand**.
6. **`VRVideo_Mod_StaffBarrier_And_Banner.prefab`** *(oder getrennt)*
   - Skalierbare **Spawn-Gate- / Staff-Only-Barriere** + **Auto-Hide Broadcast-Banner (`14 s`)** + automatische **Layer-2-Lockout-Komponente**, die beliebige `VRVideo_ControlPanelCanvas` / `VRVideo_VenueTheme_Controller` lokal für Nicht-Staff abschaltet (`GraphicRaycaster`, `Collider`, `UdonBehaviour.DisableInteractive`).

---

## 4. Alle implementierten Features & Action-Codes (`27` Aktionen)

| Modul | Action-Codes (`ResortModerationManager`) | Funktion |
| :--- | :--- | :--- |
| **Roster-Navigation** | `1` Prev Page, `2` Next Page, `3` Select Row (`0..5`), `4` Prev Player, `5` Next Player | 80-Spieler-Puffer, Zero-GC, automatische 3-Bucket-Sortierung: `[WAIT]` zuerst → `[OK]` → `[STAFF]/[LEAD]`. |
| **Modul 1: Optionales Spawn-Gate** | `10` Toggle Spawn Prot, `11` Approve, `12` Approve All, `13` Return To Spawn | Standard **AUS**; schließt Barriere lokal für Ungeprüfte, `0,4 s` Anti-Bypass-Bounds-Check, blockiert Teleporter, per-Player Rückführung zum Spawn. |
| **Modul 2: Rollen, PIN & Booth-Lock** | `20` Staff +/-, `21–26` PIN-Pad/Set/Clear, `30` Toggle Booth Lock | Tier 1 (`Owner/Master`), Tier 2 (gesynctes `_staffPlayerIds[16]`), Tier 3 (optionaler 4-stelliger PIN, Default AUS). **4-Layer Booth-Lock (Default AN):** Physische Türen + `0,4 s` Eject + lokale Deaktivierung aller `GraphicRaycaster`/`Collider`/`UdonBehaviour.DisableInteractive` + `CanControl()`. |
| **Modul 3: Anti-Griefing & Event** | `40` Lock QvPens, `41` Lock Pickups, `42` Reset Pickups, `43` Crowd Ducking, `44/45` Cycle/Send Broadcast, `46/47` Panic Lock / Release | Sofortiges Drop & Sperren aller Pickups/Pens, `VRCPlayerApi.SetVoiceGain`-Ducking für Durchsagen, `14 s` Auto-Hide-Banner, 1-Klick-Raid-Lockdown. |
| **Modul 4: Comic-Warnungen (v9.5)** | `50` Bonk Warn, `51` Ban Threat | Public `~9 s` 2-Stufen-Animation über dem Kopf des Spielers (`2,0 s` Staff-Cooldown, Late-Joiner-sicher via `_warnEventSeq`). |
| **Modul 5: Armband & Handheld (v9.6)** | `48` Summon, `49` Toggle Clipboard, `52` Stow/Hide | Rein lokal pro Mod, VR-Armband-Tap + Desktop `M` + `Hide`-Button + Ständer-Trigger; Auto-Hide bei Staff-Entzug. |

---

## 5. Bereits gelöste VRChat-/Udon-/Quest-Stolpersteine (spart dem Team Tage!)

Diese 6 Praxis-Fallen wurden während v9.4–v9.6 bereits gefunden, gelöst und verifiziert:

1. **Active Controller / Inactive Visual Split:** In VRChat Udon dürfen UdonSharpBehaviours, die erst später aktiviert werden (`Mod_WarningRig`, `Mod_StaffWristband`), **nicht** auf dem deaktivierten Root liegen — sonst schlägt der erste Aufruf fehl oder `Start()` lief noch nicht. Lösung: Aktiver leerer Parent-Controller (`0` Meshes, `0` Idle-Tris) + deaktiviertes Visual-Child (`SetActive(false)`).
2. **Unity Left-Handed `+X`-Pitch-Sign für Hammer-Pivots:** `Quaternion.Euler(+pitch, 0, 0) * (0, L, 0)` schwingt nach **`+Z`**! Deshalb liegen `BonkMalletPivot` bei `Z = -0.42` und `BanHammerPivot` bei `Z = -0.56`, sodass der Einschlag (`+28°` / `+32°`) exakt über der Kopfmitte landet (`Z ≈ 0.00`).
3. **Post-IK Wrist Tracking (`LateUpdate`):** Tracking im normalen `Update()` hinkt VRChats Avatar-IK um 1 Frame hinterher. `LateUpdate()` mit `Lerp(LeftHand, LeftLowerArm, 0.22f)` + Blickrichtungs-Projektion hält das `MOD`-Armband wackelfrei am Handgelenk (auch bei `2,30 m+` Avataren), und `isTrigger = true` ohne `Rigidbody` + `ShadowCastingMode.Off` verhindert jegliche Kollisions- oder Quest-Schatten-Bugs.
4. **Persönliches Handheld statt Netzwerk-Tauziehen:** Ein `VRCPickup` **ohne** `VRCObjectSync` und **ohne** `Networking.SetOwner` erlaubt bis zu 16 Mods gleichzeitig ihr eigenes lokales Mod-Clipboard zu spawnen und wegzustecken, ohne es Kollegen aus der Hand zu reißen.
5. **`CreateWorldText` TMP-Achsen & `SummonPortableClipboard`:** World-Space-TMP zeigt lokal nach **`-Z`** — auf dem Armband braucht es `Quaternion.Euler(+90, 0, 0)` (nicht `-90`), und beim Spawnen vor dem Gesicht muss die `-Z`-Front zum Spieler zeigen (`+14°` Neigung nach oben).
6. **Quest-Null-Budget-Strategie:** `0` Echtzeitlichter (Crimson-Spotlight via unlit additivem Cone + `MPB`), `0` GrabPass, `0` Material-Clones, `0` Idle-Tris für Warning-Rig, Armband, Clipboard & Banner.

---

## 6. Was das VR-Video-Team für das allgemeine Package nur noch anpassen sollte

Um den Code von *FurWorld-spezifisch* auf *generisches VR-Video-Creator-Prefab (`com.vrvideo.player v2.8.0`)* zu heben, sind nur noch **5 überschaubare Anpassungen** nötig:

1. **Namespace & Assembly:** `FurWorld.Runtime` → `VRVideo` (oder `VRVideo.Moderation`), Integration in `VRVideo.Runtime.asmdef` + `VRVideoSetupWindow` (*1-Click Auto-Attach* an `VRVideoPlayerCore` + automatisches Einsammeln von `ControlPanelCanvas` / `VenueTheme_Controller` für Layer-2-Lockout).
2. **Generische Zonen statt fester FurWorld-Koordinaten:** `spawnSafeBoundsMin/Max` und `controlBoothBoundsMin/Max` optional aus skalierbaren **`BoxCollider` Trigger-Volumes** (z. B. `SpawnSafeZone_Box`, `ControlBooth_Box`) lesen, damit jeder World-Creator die Sicherheitsbereiche im Unity-Editor einfach per Gizmo ziehen kann.
3. **3 Security-Härtungen für öffentliche Dritt-Welten** *(aus unserem Security-Audit)*:
   - **`OnOwnershipRequest`-Override** im Manager: Ownership-Übernahme strikt nur erlauben, wenn `IsPlayerStaff(requestingPlayer)` (verhindert Sync-Tampering durch gemoddete Clients).
   - **`masterFallbackAllowed`-Schalter** (Standard in Group-Public-Profilen `false`): Verhindert, dass ein nachrückender Gast-`isMaster` automatisch Lead-Staff wird, wenn alle Mods die Instanz verlassen.
   - **PIN-Option / 5-Fehlversuche-Sperre:** `allowLocalPinUnlock`-Flag (aus `config.json` oder Inspector) + `60 s` Lockout nach 5 falschen PIN-Versuchen; bei aktiver Remote-Staff-Liste kann Gast-PIN komplett aus bleiben.
4. **Anbindung an `VRVideoPlayerCore` / `ns8-vrvideo v2.8.0` (Option C):**
   - `VRVideoRemoteClient` / `VRVideoPlayerCore` um die in [vrvideo_option_c_moderation_spec.md](file:///C:/Users/Gener/.gemini/antigravity/brain/7cdc36cc-e191-4fcf-a34f-7bdb8ca90c5a/vrvideo_option_c_moderation_spec.md) spezifizierten additiven `config.json`- & `state.json`-Felder (Remote `leadStaff` / `staff` / `vipAutoApprove`, Hash-Matching, `WorldPIN`-isolierte Live-Mod-Overrides & Custom-Broadcasts) erweitern und per `creatorEventListeners[]` an den `ModerationManager` melden.
   - In `VRVideoRules.CanControl()` / `VRVideoPlayerCore` optional abfragen, ob ein `ModerationManager` verknüpft ist, sodass **Videoplayer + Branding + Lightshow** automatisch demselben Staff-Rechtesystem gehorchen.
5. **Material-Slots entkoppeln:** Für `PROP_Mod_ComicHammers.fbx` und die Konsolen/Armband-Prefabs die 6 FurWorld-PBR-Materialien auf die 9 bestehenden shared VR-Video-PBR-Materialien (`Packages/com.vrvideo.player/Runtime/...`) mappen → ebenfalls **`+0` neue Materialien** im VR-Video-Package!
