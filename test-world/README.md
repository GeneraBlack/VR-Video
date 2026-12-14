# VR-Video Interactive Showcase & Documentation World (`v2.5.0`)

Ready-to-upload Unity `2022.3.22f1` VRChat Worlds SDK (`3.10+`) showcase project demonstrating the reusable **`com.vrvideo.player` (`v2.5.0`)** VPM package, all **13 sculpted 3D Creator Prefabs** (**4 Complete All-In-One Rigs** pre-baked with the free public community relay `https://vrvideo.bls-isp.net` + **4 Modular Plug-In Add-Ons** + **5 Club & Disco Lightshow Prefabs**), **23 Blender 5.3 PBR `.fbx` models**, **13 UdonSharp programs**, **Zero-Starvation Startup Loading (~15s)**, and **Fast Multiplayer Sync (`< 1–2s`)** (100% Protocol `v1` compatible with NethServer 8 `v2.4.3`).

- **Try the Live Public Showcase World in VRChat:** **[Launch VR-Video Showcase World](https://vrchat.com/home/world/wrld_a833682f-e554-4ef4-9664-9f2cad2c32a7)**
- **Clean Upload Slot:** The cloned `test-world/` scene intentionally ships **without a bound VRChat Blueprint ID**, so creators can open, customize, and upload it directly to their own VRChat world slot without ID conflicts.

> **Publishing a Public VRChat World? (1-Domain Setup):**
> Creators only need **ONE** domain (`vrvideo.bls-isp.net` or their own self-hosted NethServer 8 domain) in **Video Player Allowed Domains** on `vrchat.com` — because all 40,000+ radios, Jellyfin/Plex/Subsonic media servers, YouTube & Twitch streams proxy cleanly through that single domain!

---

## What Visitors Experience Inside the 3-Zone World

Powered by **1 synchronized Master `VR-Video` (`v2.5.0`) Player** spanning **3 distinct architectural zones** connected via illuminated portal archways:

- **CENTER HALL — Cozy Cabin & Product Showroom:**
  - Warm honey-oak timber plank floor (`Tex_CabinWoodFloor.png`), heavy cedar/walnut ceiling beams, warm amber cove lighting, and a **sculpted alpine stone fireplace (`TW_Cabin_Fireplace.fbx`)** with 4 **`TW_Cabin_Armchair.fbx`** lounge armchairs and main lounge sofas.
  - **Interactive 4-Tab Control Deck** seated on `VRV_Cinema_Podium`, paired with `VRVideo_SecondaryScreen_TV`, the grabbable unibody aluminum **`VRVideo_PortableRemote`** on its Magnetic Charging Dock, live **`VRVideo_QRStand_Tabletop`**, **Creator Inputs & Outputs Lab Pods**, **10 curated Feature Overview Boards**, and the **Rear 3D Prefab Hardware Showroom** (`VRVideo_WallMountTV`, `VRV_Club_DJBooth`, `VRV_Club_SubStack`, `VRV_ModernGlass_Pedestal`).
- **LEFT WING (`<- PRIVATE CINEMA THEATER`) — Dedicated Luxury Cinema (`17.0m x 24.4m`):**
  - Walk through the warm-gold acoustic entry tunnel (with beveled brass-and-walnut doorway saddles and zero-overlap portal jambs) into a dedicated intimate multiplex featuring a giant **9.6m x 5.4m Screen** framed by **crimson velvet theater curtains**, **scalloped overhead valance**, and **Real-Time GPU Ambilight**, dual **`VRV_StudioSpeakerTower`** surround speakers, **walnut wainscoting**, **8 sculpted art-deco wall sconces (`TW_Cinema_WallSconce.fbx`)**, **4 illuminated feature poster lightboxes**, **starlight floating acoustic ceiling clouds**, and **3 elevated `11.2m` stadium seating tiers** with **24 sculpted crimson VIP recliners (`TW_Cinema_Recliner.fbx`)** and **gunmetal-and-brass stair handrails**.
  - **Live `VRVideoCinemaLightingHook`:** Smoothly dims `CinemaHouseLight` (`1.45 -> 0.14`) during movie playback while keeping the Cozy Cabin bright.
  - **Welcoming Cinema Foyer & Control Pod:** Sleek walnut-and-obsidian **Cinema Concession / Lobby Counter** with glowing warm showcase vitrine, plush velvet foyer bench, and centered quick-control `VRV_Cinema_Podium` looking straight down the center aisle toward the 9.6m screen (`Play / Pause`, `Next Track`, `Subtitles CC`, `Ambilight`, `3D SBS / OU`, `Aspect Ratio`).
- **RIGHT WING (`NIGHTCLUB & DISCO ARENA ->`) — Full-Scale EDM Superclub (`21.0m x 24.4m`):**
  - Enter through the neon cyan/magenta bass tunnel and **velvet-rope club stanchion foyer** into a superclub arena featuring a **raised `0.72m` DJ Stage** with **`VRV_Club_DJBooth`** (+ live DJ quick-control deck), **8.4m x 4.72m Club LED Backdrop Screen** (`secondaryScreens[]`), **2 flanking AudioLink Visualizer Towers** (`visualizerOnlyRenderers[]`), **4 Club Sound-System Stacks** (`2x VRV_Club_SubStack` + `2x VRV_StudioSpeakerTower` on `extraSpeakers[]`), and **AudioLink**.
  - **4-Corner Box-Truss Mega-Rig Canopy & Wall VU Pillars:** 4 vertical structural `VRV_Light_TrussBridge_6m` goalpost towers supporting a full overhead rectangular truss canopy (primary front **`VRVideo_ClubLightshow_TrussRig`** + rear/side `VRV_Light_TrussBridge_6m` spans) + **concentric Cyan/Magenta suspended octagonal neon canopy halo**, all driven together by **`VRVideoClubLightshowDriver`** (`idleIntensity = 0.72`, `audioClubIntensity = 1.25`) — **10 articulated Moving Heads + volumetric Fresnel beams**, **2 opposing 6-Aperture Laser Fans**, **6 overhead + 4 vertical wall Equalizer VU 16-Cell LED Strobe Bars**, and a **giant 8m x 8m (2x2 tiled) Reactive Dancefloor** (`4x VRVideo_Dancefloor_Visualizer`).
  - **Interactive Club Lightshow DMX Console:** Control synced DMX presets (**`Auto` / `Rave` / `Laser` / `Chill` / `Strobe` / `Off`**) plus strictly local **`Strobe-Safe` Comfort Mode** and **Brightness (`100%` / `60%` / `25%` / `Off`)**.
  - **Right Elevated Neon Club Bar Terrace & Left Elevated VIP Lounge Deck:** Walkable elevated right terrace (`Y = 0.54m`) with **4.8m `TW_Club_BarCounter.fbx`**, **5 `TW_Club_Barstool.fbx`** barstools, **illuminated multi-shelf backbar bottle wall**, and live **`VRV_SecondaryMonitor` Club Bar TV** (`secondaryScreens[]`); walkable elevated left VIP bottle-service deck (`Y = 0.54m`) with glass & neon balustrade, club sofas, and obsidian bottle tables, plus rear VIP lounge booths.
- **6 Sculpted Room Props + 13 VPM Creator Prefabs:**
  - Combines the **6 dedicated 3-Zone Showcase Blender 5.3 `.fbx` props** (`TW_Cabin_Fireplace`, `TW_Cabin_Armchair`, `TW_Cinema_Recliner`, `TW_Cinema_WallSconce`, `TW_Club_BarCounter`, `TW_Club_Barstool`) with all **13 VPM Creator Prefabs** (**23 package `.fbx` models**, **13 UdonSharp programs**).
- **Fast Multiplayer Sync (`< 1–2s`, `v2.4.0`) & Zero-Starvation Loading:**
  - Demonstrates ~90% smaller dynamic `[UdonSynced]` payloads, Owner Ready-Anchor, `2.0s`/`1.0s` drift lock, `1.2s` post-start fast-converge, `+0.25s` AVPro seek compensation, `4.0s` anti-thrash cooldown, `5.5s` room polling, `ResyncNow()` / `ReloadLocal()`, **3-State Loop**, **Synced A-B Repeat**, **512-Room QR Web Remote (`Room 001`–`Room 512`)**, **In-World PIN Lock**, **Per-Room Idle Branding**, **2,048-Item Server-List Search**, and **3-Line Karaoke Stage Mode**.

---

## Opening & Rebuilding in Unity (`2022.3.22f1`)

1. Open `test-world/` via **VRChat Creator Companion (VCC)** or **ALCOM** (`Unity 2022.3.22f1` with VRChat Worlds SDK `3.10+` and AudioLink `3.1+`).
2. If prompted on a fresh clone, import **TextMeshPro Essential Resources** (`Window -> TextMeshPro -> Import TMP Essential Resources`).
3. Open `Assets/Scenes/VRVideoTestWorld.unity` — or regenerate the scene, all **13 UdonSharp programs**, and all **13 sculpted 3D Creator Prefabs** cleanly via **`Tools -> VR-Video -> Build Test World Scene`**.
4. Build & Upload to your own VRChat world slot via the **VRChat SDK Control Panel** (**PC**, **Meta Quest/Android**, and **iOS**).
