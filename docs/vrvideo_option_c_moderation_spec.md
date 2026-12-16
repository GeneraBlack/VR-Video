# Übergabe-Spezifikation (Option C): VR-Video Remote Moderation & Staff Roster Engine (`v2.8.0`)

**Empfänger:** `VR-Video` / `ns8-vrvideo` Team (`com.vrvideo.player` + NethServer 8 Relay `v2.7.3` → `v2.8.0`)  
**Auftraggeber / Zielwelt:** **FurWorld — Waterfall Cove** (`d:\Avatare\FurWorld`, `ResortModerationManager.cs`)  
**Kompatibilität:** **100 % Protocol `v1` additiv** (voll abwärtskompatibel zu allen `v1.6–v2.7.3` Welten, **0 neue `VRCStringDownloader`-Polls**, **0 Re-Uploads** bei Mod-Team-Änderungen)

---

## 1. Ziel & Architektur-Prinzip

Bisher besitzt **FurWorld — Waterfall Cove** bereits eine vollständige In-World-Moderationssuite (**v9.4**, [ResortModerationManager.cs](file:///d:/Avatare/FurWorld/Assets/FurWorld/Runtime/ResortModerationManager.cs)):
- Optionales **Spawn-Protection-Gate** (Check-In-Schleuse, Anti-Bypass, Teleport-Map-Sperre)
- **4-Layer Staff-Only Host Control Booth** (physische Türen, Bounds-Eject, lokale UI/Collider-Abschaltung auf allen 7 Panels, `ArenaEventHostController.CanControl()`)
- **Anti-Griefing & Event-Tools** (QvPen-/Pickup-Lock, Global Reset, Panic Lockdown, Crowd-Ducking, 3 Broadcast-Banner, tragbares Mod-Clipboard)

**Das Problem ohne Backend:** VRChat stellt Udon **keine VRChat-Gruppenrollen-API** zur Verfügung — nur `isInstanceOwner`, `isMaster` und `VRCPlayerApi.displayName`. Feste Gruppen-Mod-Teams müssen deshalb bislang in jeder neuen Instanz erst vom Instance Owner per `Staff +/-` manuell ernannt (oder über einen lokalen 4-stelligen PIN freigeschaltet) werden.

**Die Lösung (Option C über `VR-Video`):**  
`VRVideoRemoteClient` lädt ohnehin bereits `/api/v1/config.json` (beim Join + zyklisch) und pollt bei verbundenem Raum alle `5,5 s` `/api/v1/rooms/{id}/state.json`. Indem wir das bestehende **3-Tier-Vererbungsmuster aus `v2.7.3` (`Room Override → World Profile Default → Global Default → Safe Default`)** auf **Moderation & Staff-Listen** erweitern, erhält **jede** VR-Video-Welt (und speziell FurWorld) ohne einen einzigen zusätzlichen HTTP-Request:

1. **Automatische Staff- & Lead-Staff-Erkennung beim World-Join** (zentral im NS8-Cockpit pro Server oder pro **World Profile** pflegbar — null World-Reupload!).
2. **Automatische VIP-/DJ-/Speaker-Freigabe** (Auto-Pass am Spawn-Protection-Gate ohne Mod-Rechte).
3. **Zentrale Default-Policies pro World Profile** (z. B. `spawnProtectionDefault`, `controlBoothStaffOnlyDefault`, `masterFallbackAllowed`).
4. **Live-Event-Moderation per Smartphone-PWA (`/r/{room}`)** — geschützt durch die bestehende `WorldPIN`-Isolation (`moderationPinTag`, identisch zu `brandingPinTag` / `displayPinTag`):
   - Temporäre **Event-Mods / Türsteher / DJs** für den aktuellen Abend hinzufügen
   - **Freie Live-Broadcast-Meldungen** an die Welt-Banner senden (statt nur starrer Presets)
   - Optional Remote-Toggles für **Spawn Protection**, **Control Booth Lock** und **Panic Lockdown** auslösen

> [!IMPORTANT]
> **Kein zusätzlicher `VRCStringDownloader`-Traffic!**  
> Alle Daten reiten additiv auf den bestehenden `config.json`- und `rooms/{id}/state.json`-Responses mit. VRChats 5-Sekunden-Rate-Limit und der `STR_PRIO_BOOTSTRAP`-Startvorgang (`~15 s`) bleiben vollständig unberührt.

---

## 2. Datenmodell & 3-Tier-Vererbung (`Protocol v1` additiv)

Analog zum Global & World Profile Default Branding Studio (`v2.7.3`) gilt strikt:

```mermaid
flowchart LR
    A["Safe Local Default<br/>(Offline / Standalone)"] --> B["NS8 Global Default<br/>(Cockpit Card 7)"]
    B --> C["NS8 World Profile<br/>(Cockpit Card 8, z. B. furworld-cove)"]
    C --> D["Active Room Override<br/>(PWA /r/{room}, WorldPIN-geprüft)"]
    D --> E["Effektive Mod-Policy & Staff-Liste<br/>in VRVideoRemoteClient / ResortModerationManager"]
```

- **Staff-Listen werden gemerged (Union):** `Global Staff ∪ World Profile Staff ∪ PIN-verifizierter Room Event-Staff` (mit optionalem `inheritGlobalModeration: true/false` pro World Profile, genau wie beim Branding).
- **Boolean-Policies werden überschrieben (Override):** `Room Override (falls != "inherit" und PIN gültig) → World Profile → Global → Safe Default`.
- **World-PIN-Isolation:** Ist in Unity am `VRVideoPlayerCore` ein `WorldPIN` konfiguriert, werden **nur** Room-Felder aus `state.json` akzeptiert, deren `moderationPinTag` zum `WorldPIN` passt. Global-/Profile-Listen aus `config.json` (die ausschließlich der NS8-Admin im Cockpit setzt) bleiben immer aktiv.

---

## 3. Protocol `v1` JSON-Spezifikation (100 % additiv)

### 3.1 Erweiterung von `GET /api/v1/config.json` (bzw. `/api/v1/profiles/{slug}/config.json`)

Neuer optionaler Top-Level-Block `"moderation"` (ältere Clients ignorieren ihn automatisch):

```json
{
  "protocolVersion": 1,
  "serverVersion": "2.8.0",
  "worldProfileSlug": "furworld-cove",
  "features": {
    "remoteModerationEnabled": true
  },
  "moderation": {
    "revision": 12,
    "matchMode": "hash",
    "hashSalt": "fwc_9f3a21",
    "policy": {
      "spawnProtectionDefault": false,
      "controlBoothStaffOnlyDefault": true,
      "masterFallbackAllowed": false,
      "allowLocalPinUnlock": false
    },
    "leadStaff": [
      "a4c91f0b7e2d8314",
      "81b04e2c5f9a1033"
    ],
    "staff": [
      "3d7e19a0c4128b5e",
      "9c210f4a6b83e172"
    ],
    "vipAutoApprove": [
      "55a8f1c209e74b11"
    ]
  }
}
```

#### Felddefinitionen (`config.json → moderation`)

| Feld | Typ | Pflicht | Beschreibung |
| :--- | :--- | :---: | :--- |
| `revision` | `int` | ja | Monoton steigende Revisionsnummer; verhindert unnötige Udon-Re-Updates bei identischer Config. |
| `matchMode` | `"hash" \| "plain"` | nein (Default `"hash"`) | `"hash"`: Einträge in `leadStaff` / `staff` / `vipAutoApprove` sind 16-stellige Hex-Hashes (Privacy-Schutz für öffentliche `config.json`!). `"plain"`: Klartext-VRChat-DisplayNames (für einfaches Debugging). |
| `hashSalt` | `string` | bei `"hash"` | Kurzer profilspezifischer Salt (z. B. 8–16 Zeichen), der vor dem Hashen an den normalisierten DisplayName angehängt wird. |
| `policy.spawnProtectionDefault` | `bool` | nein (`false`) | Startzustand der Arrival-Check-In-Schleuse beim Instanzstart. |
| `policy.controlBoothStaffOnlyDefault` | `bool` | nein (`true`) | Startzustand der Host-Control-Booth-Sperre. |
| `policy.masterFallbackAllowed` | `bool` | nein (`true`) | **Wichtig für Group-Public-Instanzen:** Bei `false` erhält ein zufällig nachrückender VRChat-`isMaster` **keine** Lead-Staff-Rechte — nur `isInstanceOwner`, Remote-`leadStaff` und manuell ernannter Staff zählen! |
| `policy.allowLocalPinUnlock` | `bool` | nein (`true`) | Bei `false` wird der lokale 4-stellige Gast-PIN am Arrival-Desk ausgeblendet/deaktiviert (maximale Sicherheit bei gepflegter Remote-Staff-Liste). |
| `leadStaff` | `string[]` (max. 32) | nein (`[]`) | Tier-1-Leitung (darf Staff befördern/entfernen, Booth-Lock & Policies umschalten, nie revokierbar). |
| `staff` | `string[]` (max. 64) | nein (`[]`) | Tier-2-Moderatoren (Gate-Freigabe, Control Booth, Anti-Griefing, Mod-Clipboard, Broadcasts). |
| `vipAutoApprove` | `string[]` (max. 64) | nein (`[]`) | DJs / Speaker / VIPs: Werden bei aktivem Spawn-Protection-Gate automatisch freigegeben (`[OK]`), erhalten aber **keine** Mod- oder Control-Booth-Rechte. |

---

### 3.2 Erweiterung von `GET /api/v1/rooms/{id}/state.json`

Neue additive Felder direkt im Room-State-Objekt (analog zu `brandingSeq` / `brandingPinTag` / `displaySeq` / `displayPinTag`):

```json
{
  "protocolVersion": 1,
  "room": 0,
  "revision": 42,
  "moderationSeq": 7,
  "moderationPinTag": "sha256_or_existing_vrv_pin_tag",
  "moderationMatchMode": "hash",
  "moderationHashSalt": "room0_48a1",
  "roomSpawnProtection": "on",
  "roomControlBoothLock": "inherit",
  "roomPanicLockdown": "inherit",
  "roomStaff": [
    "7e11b2a944c0d81f"
  ],
  "roomVipAutoApprove": [
    "20f9c8a13e7b5542"
  ],
  "roomBroadcastSeq": 3,
  "roomBroadcastText": "DJ Set starts in 5 minutes in the Deep-Mountain Arena!"
}
```

#### Felddefinitionen (`rooms/{id}/state.json`)

| Feld | Typ | Wertebereich | Beschreibung |
| :--- | :--- | :--- | :--- |
| `moderationSeq` | `int` | `>= 0` | Steigt bei jeder Moderationsänderung im Raum; Udon reagiert nur bei `moderationSeq != _lastHandledModSeq`. |
| `moderationPinTag` | `string` | wie `brandingPinTag` | Identische World-PIN-Signatur wie im bestehenden Branding/Display-Flow. Leer wenn Raum keinen PIN hat. |
| `moderationMatchMode` | `string` | `"hash" \| "plain"` | Matching-Modus für `roomStaff` und `roomVipAutoApprove`. |
| `moderationHashSalt` | `string` | `string` | Salt für Room-Staff-Hashes (leer bei `"plain"`). |
| `roomSpawnProtection` | `string` | `"inherit" \| "on" \| "off"` | Live-Override für das Spawn-Protection-Gate aus der PWA. |
| `roomControlBoothLock` | `string` | `"inherit" \| "on" \| "off"` | Live-Override für die Control-Booth-Sperre. |
| `roomPanicLockdown` | `string` | `"inherit" \| "on" \| "off"` | Notfall-Lockdown (Spawn-Gate ZU + QvPens AUS + Pickups AUS) vom Handy aus. |
| `roomStaff` | `string[]` (max. 32) | Hashes oder Namen | Temporäre Event-Mods / Türsteher für diesen Raum. |
| `roomVipAutoApprove` | `string[]` (max. 64) | Hashes oder Namen | Temporäre Gästeliste / DJs (Auto-Pass am Spawn-Gate). |
| `roomBroadcastSeq` | `int` | `>= 0` | Steigt nur bei neuem Broadcast (verhindert Dauer-Einblendung beim Polling). |
| `roomBroadcastText` | `string` | max. `120` Zeichen | Freier, live getippter Hinweis-Text für die 3 Resort-Broadcast-Banner (`14 s` Auto-Hide). |

---

## 4. Datenschutz & Hash-Algorithmus (UdonSharp- & Python-kompatibel)

Da `VRCStringDownloader` in VRChat **keine HTTP-Authorization-Header** senden kann, ist `config.json` öffentlich abrufbar. Damit keine Klartext-Namen des Mod-Teams geleakt werden, empfehlen wir als Default **`matchMode: "hash"`** mit einem simplen, 100 % deterministischen, Zero-GC **Dual-FNV-1a-32-Hash** (2× `uint` → 16-Hex-Zeichen, problemlos in Python **und** UdonSharp ohne `System.Security.Cryptography` umsetzbar!):

### Referenz-Algorithmus (identisch in Python/NS8 & C#/UdonSharp)

1. **Normalisierung des VRChat-DisplayNames:**
   ```text
   normalized = displayName.Trim().ToLowerInvariant()
   payload    = hashSalt + ":" + normalized     (UTF-8 Bytes)
   ```
   *(Case-insensitive + Trim verhindert Aussperrungen durch Tippfehler wie `GeneraBlack` vs. `generablack`.)*
2. **Hash-Berechnung (64-Bit via zwei unabhängige FNV-1a-32-Durchläufe — keine `ulong`-UdonSharp-Fallstricke!):**
   - **Pass A (Standard FNV-1a 32):** `h1 = 2166136261u`; für jedes UTF-8-Byte `b`: `h1 = (h1 ^ b) * 16777619u`
   - **Pass B (Salted FNV-1a 32):** `h2 = 3735928559u`; für jedes UTF-8-Byte `b` in `normalized + "#" + hashSalt`: `h2 = (h2 ^ b) * 2654435761u`
   - **Hex-Ausgabe:** `h1.ToString("x8") + h2.ToString("x8")` (immer exakt 16 Kleinbuchstaben-Hex-Zeichen)

> [!TIP]
> **Warum Dual-32-Bit statt `SHA256`?**  
> `System.Security.Cryptography.SHA256` ist in VRChat UdonSharp **nicht freigegeben**. Dual-FNV-1a-32 nutzt ausschließlich `uint`-Arithmetik (`^` und `*`), braucht in Udon < 0,05 ms pro Check, erzeugt 0 Heap-Allokationen (abgesehen vom String-Vergleich) und verhindert zuverlässig, dass Außenstehende die Staff-Liste im Klartext aus `config.json` lesen.

---

## 5. Änderungen im `ns8-vrvideo` Backend & UI (`v2.8.0`)

### 5.1 Neue / Erweiterte REST-Endpunkte

1. **Cockpit / Admin-Konfiguration (Global & World Profile):**
   - Erweiterung der bestehenden Config- & World-Profile-Persistenz um `moderation` (`inheritGlobal`, `matchMode`, `hashSalt`, `policy`, `leadStaffNames[]`, `staffNames[]`, `vipNames[]`).
   - Im Cockpit gibt der Admin ganz normal **Klartext-DisplayNames** (1 Name pro Zeile) ein; der Backend-Serializer (`config.json`) hasht sie bei `matchMode == "hash"` automatisch vor der Auslieferung!
2. **Smartphone-PWA Room-Moderation:**
   - `POST /api/v1/rooms/{room}/moderation` (PIN-geschützt analog zu `/branding/meta` und `/display`)
   - Akzeptiert: `roomSpawnProtection`, `roomControlBoothLock`, `roomPanicLockdown`, `roomStaffNames[]`, `roomVipNames[]`, optional `broadcastText` (inkrementiert `roomBroadcastSeq` nur wenn nicht leer).
   - Generiert `moderationPinTag` exakt über die bestehende `WorldPIN`-Tagging-Funktion (`brandingPinTag`-Mechanik) und inkrementiert `moderationSeq`.
   - `POST /api/v1/rooms/{room}/moderation/clear` zum Zurücksetzen aller temporären Raum-Overrides nach Event-Ende.

### 5.2 NS8 Cockpit UI (`ui/` — Vue 3 / Carbon)

- Neue wiederverwendbare Komponente **`ModerationRosterCard.vue`** (analog zu `BrandingStudioCard.vue`):
  - **Card 7 (Global Defaults):** Globale Lead-Staff-, Staff- & VIP-Listen (Multiline-Textfelder, 1 VRChat-Name pro Zeile), Default-Policy-Toggles (`Spawn Protection`, `Control Booth Lock`, `Master Fallback`, `Allow Local PIN`), `Privacy Hash Mode` Toggle (Default: AN).
  - **Card 8 (World Profile Studio):** Gleiche Karte pro World Profile (z. B. `furworld-cove`) mit Schalter **`Inherit Global Staff & Policies`** + profilspezifischen Zusatz-Mods / Policy-Overrides.

### 5.3 Smartphone-PWA (`/r/{room}`)

- Neuer Bereich **"Event Moderation"** (nur sichtbar, wenn Raum-PIN entsperrt oder kein PIN gesetzt):
  - Quick-Toggles: **Spawn Protection (`Inherit / ON / OFF`)**, **Control Booth (`Inherit / ON / OFF`)**, **Panic Lockdown (`OFF / ON`)**
  - Feld **Event-Mods / Türsteher (Namen)** & **VIP / DJ Gästeliste (Namen)**
  - **Live Broadcast senden** (Textfeld max. 120 Zeichen + Button *„An Welt senden“*)

---

## 6. Unity-Schnittstelle in `com.vrvideo.player` (`v2.8.0`)

### 6.1 Additive Felder & Methoden in `VRVideoRemoteClient.cs`

In [VRVideoRemoteClient.cs](file:///d:/Avatare/FurWorld/Packages/com.vrvideo.player/Runtime/Core/VRVideoRemoteClient.cs) werden folgende Felder ergänzt (Zero-GC, analog zu den `v2.7.3`-Branding-Feldern):

```csharp
// ---- Additive Remote Moderation State (v2.8.0, Protocol v1) ----
[HideInInspector] public bool remoteModerationLoaded = false;
[HideInInspector] public int remoteModerationRevision = -1;
[HideInInspector] public bool remoteModerationHashMode = true;
[HideInInspector] public string remoteModerationHashSalt = "";
[HideInInspector] public bool remotePolicySpawnProtectionDefault = false;
[HideInInspector] public bool remotePolicyControlBoothStaffOnly = true;
[HideInInspector] public bool remotePolicyMasterFallbackAllowed = true;
[HideInInspector] public bool remotePolicyAllowLocalPinUnlock = true;
[HideInInspector] public string[] remoteLeadStaffTokens = new string[0];
[HideInInspector] public string[] remoteStaffTokens = new string[0];
[HideInInspector] public string[] remoteVipTokens = new string[0];

// Active Room Moderation State (aus rooms/{id}/state.json)
[HideInInspector] public int roomModerationSeq = 0;
[HideInInspector] public string roomModerationPinTag = "";
[HideInInspector] public bool roomModerationHashMode = true;
[HideInInspector] public string roomModerationHashSalt = "";
[HideInInspector] public int roomSpawnProtectionOverride = -1;     // -1=inherit, 0=off, 1=on
[HideInInspector] public int roomControlBoothLockOverride = -1;    // -1=inherit, 0=off, 1=on
[HideInInspector] public int roomPanicLockdownOverride = -1;       // -1=inherit, 0=off, 1=on
[HideInInspector] public string[] roomStaffTokens = new string[0];
[HideInInspector] public string[] roomVipTokens = new string[0];
[HideInInspector] public int roomBroadcastSeq = 0;
[HideInInspector] public string roomBroadcastText = "";
```

### 6.2 Public Helper-API auf `VRVideoPlayerCore.cs` (oder `VRVideoRemoteClient.cs`)

Damit **jede** Welt (nicht nur FurWorld!) die Engine mit 3 Zeilen Code nutzen kann:

```csharp
// Prüft gegen Global/Profile (config.json) + PIN-verifizierten Room Override (state.json):
public bool IsRemoteLeadStaff(string displayName);
public bool IsRemoteStaff(string displayName);         // true wenn LeadStaff ODER Staff
public bool IsRemoteVipAutoApprove(string displayName);

// Effektive Policies (3-Tier aufgelöst inkl. WorldPIN-Prüfung):
public bool GetEffectiveSpawnProtectionDefault(bool localFallback);
public bool GetEffectiveControlBoothStaffOnly(bool localFallback);
public bool GetEffectiveMasterFallbackAllowed(bool localFallback);
public bool GetEffectiveAllowLocalPinUnlock(bool localFallback);

// Live Custom Broadcast aus dem verbundenen Raum (PIN-geprüft):
public int GetVerifiedRoomBroadcastSeq();
public string GetVerifiedRoomBroadcastText();
```

### 6.3 Neue Creator Event-API Callbacks (`VRVideoPlayerCore.creatorEventListeners[]`)

Exakt nach dem bestehenden Muster von `OnVRVideoVenueThemeChanged()` in [VRVideoVenueThemeDriver.cs](file:///d:/Avatare/FurWorld/Packages/com.vrvideo.player/Runtime/Visualizer/VRVideoVenueThemeDriver.cs#L122-L131):

| Callback-Name | Auslöser |
| :--- | :--- |
| `OnVRVideoModerationConfigUpdated()` | Nach jedem neuen `config.json`-Parse mit geänderter `moderation.revision`. |
| `OnVRVideoRoomModerationUpdated()` | Nach jedem `state.json`-Parse mit geänderter `moderationSeq` (erst **nach** erfolgreicher `WorldPIN`-Prüfung in `VRVideoPlayerCore`!). |
| `OnVRVideoRoomBroadcastReceived()` | Wenn `roomBroadcastSeq` gestiegen ist und `WorldPIN` gültig ist. |

---

## 7. Anbindung in FurWorld (`ResortModerationManager.cs`)

Sobald `com.vrvideo.player v2.8.0` im Projekt landet, braucht unsere Welt-Seite nur eine minimale, vollständig rückwärtskompatible Erweiterung in [ResortModerationManager.cs](file:///d:/Avatare/FurWorld/Assets/FurWorld/Runtime/ResortModerationManager.cs):

1. Optionales Inspector-Feld `public VRVideo.VRVideoPlayerCore vrVideoCore;` hinzufügen und `ResortModerationManager` in `vrVideoCore.creatorEventListeners[]` eintragen.
2. In `IsPlayerLeadStaff` / `IsPlayerStaff` / `IsPlayerApproved`:
   - `LeadStaff`: `player.isInstanceOwner` **ODER** (`masterFallbackAllowed && player.isMaster`) **ODER** `vrVideoCore.IsRemoteLeadStaff(player.displayName)`
   - `Staff`: `IsPlayerLeadStaff(player)` **ODER** `ContainsPlayerId(_staffPlayerIds, player.playerId)` **ODER** `vrVideoCore.IsRemoteStaff(player.displayName)`
   - `Approved` (Spawn-Gate): `IsPlayerStaff(player)` **ODER** `ContainsPlayerId(_approvedPlayerIds, player.playerId)` **ODER** `vrVideoCore.IsRemoteVipAutoApprove(player.displayName)`
3. In den 3 Callbacks (`OnVRVideoModerationConfigUpdated`, `OnVRVideoRoomModerationUpdated`, `OnVRVideoRoomBroadcastReceived`):
   - `RecomputeLocalAuthorityCache()` → `ApplyAllLocalSecurityAndState()` → `RefreshAllViews()`
   - Wenn lokaler Spieler Owner/LeadStaff ist, aktive Room-Overrides (`roomSpawnProtection`, `roomControlBoothLock`, `roomPanicLockdown`) einmalig auf die `[UdonSynced]`-Felder spiegeln (damit auch Spieler, die gerade nicht im Web-Remote-Poll sind, sofort synchron sind) und `roomBroadcastText` direkt auf den 3 Resort-Bannern anzeigen.
4. **Offline-/Standalone-Garantie:** Ist `vrVideoCore == null` oder der NS8-Server nicht erreichbar, greift automatisch 100 % unverändert die lokale v9.4-Logik.

---

## 8. Akzeptanzkriterien & Testplan für das VR-Video-Team

- [ ] **Protocol `v1` Abwärtskompatibilität:** Eine bestehende `v2.7.3`-Unity-Welt funktioniert fehlerfrei gegen den neuen `ns8-vrvideo v2.8.0`-Server (ignoriert additive Felder ohne JSON-Fehler).
- [ ] **Zero-Starvation-Test:** Initialer Welt-Bootstrap (`config.json`, `catalog.json`, `server-lists/index.json`, `page 0`) bleibt `<= 15 s`; kein zusätzlicher `VRCStringDownloader`-Slot notwendig.
- [ ] **Hash-Parität (Python ↔ C#/UdonSharp):** Unit-Test verifiziert identische 16-Hex-Hashes für mindestens 10 Testnamen (inkl. Leerzeichen, Groß-/Kleinschreibung, Umlaute/UTF-8, japanische/Unicode-DisplayNames).
- [ ] **World-PIN-Isolation:** Mit gesetztem `WorldPIN` werden manipulierte `state.json`-Mod-Overrides mit falschem/fehlendem `moderationPinTag` strikt verworfen, während `config.json`-Defaults aktiv bleiben.
- [ ] **3-Tier-Vererbung:** `Room Override → World Profile → Global Default → Safe Default` greift deterministisch für alle Policy-Booleans und Roster-Listen.
- [ ] **Quest-Performance:** `0` neue `Update()`-Loops, `0` neue Texturen/Materialien, `0` per-Frame-Allokationen beim Matching.
- [ ] **Master-Fallback-Test:** Bei `masterFallbackAllowed: false` erhält ein Gast, der nach Verlassen des Owners zum VRChat-`isMaster` wird, **keine** Lead-Staff- oder Control-Booth-Rechte.
