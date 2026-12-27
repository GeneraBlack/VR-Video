using TMPro;
using UdonSharp;
using UnityEngine;
using UnityEngine.UI;
using VRC.SDK3.Components;
using VRC.SDKBase;
using VRC.Udon;

namespace VRVideo
{
    /// <summary>
    /// VR-Video v2.8.0 Group Moderation Suite, Optional Spawn Protection,
    /// Airtight 4-Layer Staff-Only Host Control Booth &amp; Creator Kill-Switch Manager.
    /// Ported from FurWorld Waterfall Cove v9.4-v9.6 into pure ASCII, UdonSharp-safe VRVideo.
    ///
    /// Security Model (zero guest bypasses):
    ///   - Tier 1 Lead Staff (non-revocable): local.isInstanceOwner || (masterFallbackAllowed &amp;&amp; local.isMaster)
    ///     || vrVideoCore.IsRemoteLeadStaff(displayName)
    ///   - Tier 2 Staff: synced _staffPlayerIds[16] || vrVideoCore.IsRemoteStaff(displayName) || local PIN unlock
    ///   - Tier 3 Optional 4-Digit Staff PIN: synced non-zero hash (_staffPinHash) with 5-attempt 60s lockout
    ///   - OnOwnershipRequest: strictly rejects non-staff ownership requests
    ///   - Creator Lobby Shutdown: locks booth/doors/colliders, disables pickups/QvPens, mutes muteAudioSources[],
    ///     and shows red Creator Lockdown alert on broadcast banners.
    /// </summary>
    [AddComponentMenu("VR-Video/Moderation/VRVideo Moderation Manager")]
    [UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]
    public class VRVideoModerationManager : UdonSharpBehaviour
    {
        // =====================================================================
        // Public Action Constants for VRVideoModerationActionButton
        // =====================================================================
        public const int ACTION_PAGE_PREV = 1;
        public const int ACTION_PAGE_NEXT = 2;
        public const int ACTION_SELECT_ROW = 3;
        public const int ACTION_SELECT_PREV_PLAYER = 4;
        public const int ACTION_SELECT_NEXT_PLAYER = 5;

        public const int ACTION_TOGGLE_SPAWN_PROTECTION = 10;
        public const int ACTION_APPROVE_SELECTED = 11;
        public const int ACTION_APPROVE_ALL_WAITING = 12;
        public const int ACTION_RETURN_SELECTED_TO_SPAWN = 13;
        public const int ACTION_TELEPORT_TO_SELECTED = 14;

        public const int ACTION_PROMOTE_OR_REVOKE_SELECTED = 20;
        public const int ACTION_PIN_DIGIT = 21;
        public const int ACTION_PIN_CLEAR = 22;
        public const int ACTION_PIN_UNLOCK_STAFF = 23;
        public const int ACTION_PIN_SET = 24;
        public const int ACTION_PIN_CLEAR_SAVED = 25;
        public const int ACTION_PIN_INCREMENT_SLOT = 26;
        public const int ACTION_CYCLE_SELECTED_PERMISSION = 27;

        public const int ACTION_TOGGLE_BOOTH_STAFF_ONLY = 30;

        public const int ACTION_TOGGLE_PENS_LOCK = 40;
        public const int ACTION_TOGGLE_PICKUPS_LOCK = 41;
        public const int ACTION_GLOBAL_RESET_PICKUPS = 42;
        public const int ACTION_TOGGLE_CROWD_DUCKING = 43;
        public const int ACTION_CYCLE_BROADCAST = 44;
        public const int ACTION_SEND_BROADCAST = 45;
        public const int ACTION_TRIGGER_PANIC_LOCKDOWN = 46;
        public const int ACTION_RELEASE_PANIC_LOCKDOWN = 47;
        public const int ACTION_SUMMON_CLIPBOARD = 48;
        public const int ACTION_TOGGLE_CLIPBOARD = 49;

        public const int ACTION_WARN_BONK = 50;
        public const int ACTION_WARN_BAN_THREAT = 51;
        public const int ACTION_STOW_CLIPBOARD = 52;
        public const int ACTION_CYCLE_WRISTBAND_FIT = 53;

        public const int PLAYERS_PER_PAGE = 6;
        public const int BROADCAST_PRESET_COUNT = 6;
        public const int MAX_FAILED_PIN_ATTEMPTS = 5;
        public const float PIN_LOCKOUT_SECONDS = 60.0f;

        // =====================================================================
        // Synced Security & Moderation State (Manual Sync)
        // =====================================================================
        [Header("Default Security Policies (Synced & Overridable via NS8 Config)")]
        [Tooltip("Strictly DEFAULT OFF. When enabled by Staff, unapproved guests wait at Arrival Check-In.")]
        [UdonSynced]
        public bool spawnProtectionEnabled = false;

        [Tooltip("Strictly DEFAULT ON. Seals Host Control Booth barriers, UI raycasters, colliders & Udon panels to verified Staff only.")]
        [UdonSynced]
        public bool controlBoothStaffOnly = true;

        [Tooltip("When false, a guest who becomes VRChat isMaster after the owner leaves does NOT receive Lead Staff authority.")]
        public bool masterFallbackAllowed = true;

        [Tooltip("When false, the local 4-digit guest PIN unlock panel is disabled and hidden.")]
        public bool allowLocalPinUnlock = true;

        [UdonSynced] private int[] _staffPlayerIds = new int[16];
        [UdonSynced] private int[] _approvedPlayerIds = new int[80];
        [UdonSynced] private int[] _djPlayerIds = new int[32];
        [UdonSynced] private int[] _blockedControlPlayerIds = new int[32];
        [UdonSynced] private int _staffPinHash = 0;

        [UdonSynced] private int _returnTargetPlayerId = 0;
        [UdonSynced] private int _returnEventSeq = 0;

        [UdonSynced] private bool _pensLocked = false;
        [UdonSynced] private bool _pickupsLocked = false;
        [UdonSynced] private int _globalResetSeq = 0;
        [UdonSynced] private bool _crowdDuckingActive = false;
        [UdonSynced] private int _broadcastIndex = 0;
        [UdonSynced] private int _broadcastSeq = 0;
        [UdonSynced] private bool _panicLockdownActive = false;

        [UdonSynced] private int _warnTargetPlayerId = 0;
        [UdonSynced] private int _warnTier = 0;
        [UdonSynced] private int _warnEventSeq = 0;

        // =====================================================================
        // VR-Video Core Integration (v2.8.0 Option C & Creator Kill-Switch)
        // =====================================================================
        [Header("VR-Video Core Integration (Optional, Option C & Kill-Switch)")]
        [Tooltip("Optional VRVideoPlayerCore providing remote Staff/VIP/Blocklist, Policies, Broadcasts & Lobby Shutdown.")]
        public VRVideoPlayerCore vrVideoCore;

        [Tooltip("Objects disabled locally during Creator Lobby Shutdown (e.g., extra teleports, interactive props).")]
        public GameObject[] lockdownDisableObjects;

        [Tooltip("Objects enabled locally during Creator Lobby Shutdown (e.g., Lockdown barrier walls or signs).")]
        public GameObject[] lockdownEnableObjects;

        [Tooltip("AudioSources muted locally while Creator Lobby Shutdown is active.")]
        public AudioSource[] muteAudioSources;

        // Cached flags read by VRVideoPlayerCore.IsLinkedModerationBoothUnlocked / IsLinkedModerationStaff / Media Permissions
        [HideInInspector] public bool coreCachedControlBoothUnlocked = true;
        [HideInInspector] public bool coreCachedLocalIsStaff = false;
        [HideInInspector] public bool coreCachedLocalHasMediaGrant = false;
        [HideInInspector] public bool coreCachedLocalMediaBlocked = false;

        // =====================================================================
        // Module 1: Optional Spawn Protection References
        // =====================================================================
        [Header("Module 1 - Spawn Protection (Check-In Zone)")]
        [Tooltip("Barrier GameObject enabled locally only for unapproved guests when Spawn Protection is ON (or during Shutdown).")]
        public GameObject spawnGateBarrier;

        [Tooltip("Return destination inside Check-In zone when returning or holding unapproved guests.")]
        public Transform spawnHoldReturnPoint;

        [Tooltip("Optional scalable BoxCollider trigger volume defining the Spawn Check-In safe zone. Falls back to spawnSafeBoundsMin/Max when null.")]
        public BoxCollider spawnSafeZoneBox;

        [Tooltip("Fallback world-space minimum corner of Spawn Check-In holding bounds (used when spawnSafeZoneBox is null and Max > Min).")]
        public Vector3 spawnSafeBoundsMin = Vector3.zero;

        [Tooltip("Fallback world-space maximum corner of Spawn Check-In holding bounds (used when spawnSafeZoneBox is null and Max > Min).")]
        public Vector3 spawnSafeBoundsMax = Vector3.zero;

        // =====================================================================
        // Module 2: Airtight 4-Layer Staff-Only Host Control Booth References
        // =====================================================================
        [Header("Module 2 - Staff-Only Host Control Booth")]
        [Tooltip("Physical door/barrier GameObjects sealing Host Control Booth for non-staff.")]
        public GameObject[] controlBoothBarrierObjects;

        [Tooltip("Safe exterior destination outside Host Control Booth where unauthorized guests are ejected.")]
        public Transform controlBoothEjectPoint;

        [Tooltip("Optional scalable BoxCollider trigger volume defining the Staff-Only Control Booth volume. Falls back to controlBoothBoundsMin/Max when null.")]
        public BoxCollider controlBoothBox;

        [Tooltip("Fallback world-space minimum corner of Host Control Booth restricted volume (used when controlBoothBox is null and Max > Min).")]
        public Vector3 controlBoothBoundsMin = Vector3.zero;

        [Tooltip("Fallback world-space maximum corner of Host Control Booth restricted volume (used when controlBoothBox is null and Max > Min).")]
        public Vector3 controlBoothBoundsMax = Vector3.zero;

        [Tooltip("Layer 2 Lockout: ALL GraphicRaycasters on Control Booth / VR-Video world canvases.")]
        public GraphicRaycaster[] controlBoothGraphicRaycasters;

        [Tooltip("Layer 2 Lockout: ALL interactive Colliders inside Host Control Booth panels (excluding structural floors/walls).")]
        public Collider[] controlBoothColliders;

        [Tooltip("Layer 2 Lockout: ALL UdonBehaviours on Control Booth panels whose DisableInteractive is toggled locally.")]
        public UdonBehaviour[] controlBoothUdonBehaviours;

        [Tooltip("Layer 3 Lockout: Staff-only GameObjects hidden completely from guests.")]
        public GameObject[] staffOnlyObjects;

        [Tooltip("Portable Mod Clipboard pickup summoned by Staff or dropped if Staff access is revoked.")]
        public VRCPickup portableClipboardPickup;

        [Tooltip("Optional resting cradle Transform for Mod_PortableClipboard.")]
        public Transform portableClipboardHomeAnchor;

        [Tooltip("Optional VRVideoStaffWristbandTracker mounted on local Staff left wrist for anywhere Spawn/Stow.")]
        public VRVideoStaffWristbandTracker staffWristband;

        // =====================================================================
        // Module 3: Anti-Griefing, Crowd Ducking, Broadcasts & Console Views
        // =====================================================================
        [Header("Module 3 - Anti-Griefing, Broadcasts & Console Views")]
        [Tooltip("QvPen station root GameObjects disabled locally when QvPens are locked or during Shutdown.")]
        public GameObject[] qvPenRoots;

        [Tooltip("Synced VRCPickup props disabled and dropped when Pickups are locked or during Shutdown.")]
        public VRCPickup[] worldPickups;

        [Tooltip("Optional UdonSharpBehaviour whose RespawnAllPickups event is sent on Global Reset Pickups or Panic Lockdown.")]
        public UdonSharpBehaviour pickupRespawnTarget;

        [Tooltip("Moderation Broadcast banner roots (default hidden unless broadcasting or in Shutdown lockdown).")]
        public GameObject[] broadcastBannerRoots;

        [Tooltip("TMP_Text labels matching broadcastBannerRoots.")]
        public TMP_Text[] broadcastBannerTexts;

        [Tooltip("Optional Renderer[] on broadcast banners tinted crimson during Creator Lockdown via MaterialPropertyBlock.")]
        public Renderer[] broadcastBannerBgRenderers;

        [Tooltip("All synchronized VRVideoModerationConsoleView components (Check-In Desk, Control Booth, Portable Clipboard).")]
        public VRVideoModerationConsoleView[] consoleViews;

        [Tooltip("Optional AudioSource played on moderation console actions.")]
        public AudioSource feedbackAudio;

        [Tooltip("Optional AudioClip played via PlayOneShot on moderation actions.")]
        public AudioClip feedbackClip;

        [Header("Module 4 - 2-Tier Comic Bonk & Ban Hammer Warning Rig")]
        [Tooltip("Optional VRVideoModerationWarningAnimator displaying synced Tier 1 (BONK) and Tier 2 (BAN THREAT) warnings above targeted players.")]
        public VRVideoModerationWarningAnimator warningAnimator;

        // =====================================================================
        // Local Zero-GC State Buffers
        // =====================================================================
        private VRCPlayerApi[] _playerBuffer = new VRCPlayerApi[80];
        private int[] _sortedPlayerIds = new int[80];
        private string[] _sortedPlayerNames = new string[80];
        private string[] _pageRowTexts = new string[PLAYERS_PER_PAGE];
        private int _sortedPlayerCount = 0;

        private int _currentPage = 0;
        private int _selectedPlayerId = 0;
        private int _localBroadcastPreview = 0;

        private int[] _pinDigits = new int[4];
        private int _pinLength = 0;
        private bool _pinSlotModeUsed = false;
        private float _nextPinAttemptTime = 0.0f;
        private int _failedPinAttempts = 0;
        private float _pinLockoutUntilTime = 0.0f;
        private bool _localPinUnlockedStaff = false;

        private float _nextBoundsCheckTime = 0.0f;
        private float _broadcastHideTime = -1.0f;
        private bool _broadcastVisible = false;
        private string _localNoticeMessage = "";
        private float _localNoticeExpireTime = -1.0f;

        private int _lastHandledReturnSeq = 0;
        private int _lastHandledResetSeq = 0;
        private int _lastHandledBroadcastSeq = 0;
        private int _lastHandledRemoteBroadcastSeq = 0;
        private int _lastHandledWarnSeq = 0;
        private float _nextWarnAllowedTime = 0.0f;
        private bool _clipboardOpen = false;
        private float _nextClipboardToggleTime = 0.0f;

        private bool _appliedInitialConfigPolicies = false;
        private bool _wasShutdownActive = false;

        private bool _cachedLocalIsStaff = false;
        private bool _cachedLocalIsLeadStaff = false;
        private bool _cachedLocalIsApproved = false;
        private bool _cachedLocalIsBlocked = false;

        private MaterialPropertyBlock _bannerMpb;

        // =====================================================================
        // Unity / Udon Lifecycle & Ownership Security
        // =====================================================================
        private void Start()
        {
            EnsureArraysInitialized();
            _lastHandledReturnSeq = _returnEventSeq;
            _lastHandledResetSeq = _globalResetSeq;
            _lastHandledBroadcastSeq = _broadcastSeq;
            _lastHandledWarnSeq = _warnEventSeq;
            if (vrVideoCore != null)
            {
                _lastHandledRemoteBroadcastSeq = vrVideoCore.GetVerifiedRoomBroadcastSeq();
            }

            SetBroadcastBannersVisible(false, string.Empty, false);

            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
        }

        public override bool OnOwnershipRequest(VRCPlayerApi requestingPlayer, VRCPlayerApi requestedOwner)
        {
            return IsPlayerStaff(requestingPlayer);
        }

        private void Update()
        {
            // Fast-exit when local player is verified Staff and no shutdown/bounds watch applies (0 per-frame work for Staff!).
            bool shutdownActive = IsLobbyShutdownActive();
            bool needBoothWatch = (controlBoothStaffOnly || shutdownActive) && (!_cachedLocalIsStaff || shutdownActive);
            bool needSpawnWatch = (spawnProtectionEnabled && !_cachedLocalIsStaff && !_cachedLocalIsApproved) || _cachedLocalIsBlocked;
            if (!needBoothWatch && !needSpawnWatch)
            {
                return;
            }

            if (Time.time < _nextBoundsCheckTime)
            {
                return;
            }

            _nextBoundsCheckTime = Time.time + 0.4f;

            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (!Utilities.IsValid(localPlayer))
            {
                return;
            }

            Vector3 playerPos = localPlayer.GetPosition();

            // Layer 1 Anti-Bypass: eject any unauthorized player who enters Host Control Booth
            if (needBoothWatch && IsPointInsideControlBooth(playerPos))
            {
                TeleportLocalToBoothEject(localPlayer);
                ShowLocalNotice(shutdownActive ? "Lobby Locked by Creator" : "Staff Only - Host Control Booth", 4.0f);
                return;
            }

            // Module 1 Anti-Bypass: return unapproved/blocked guest if they leave Check-In safe zone while Spawn Protection is ON
            if (needSpawnWatch && IsPointOutsideSpawnSafeZone(playerPos))
            {
                TeleportLocalToSpawnHold(localPlayer);
                ShowLocalNotice("Please Wait at Arrival Check-In", 4.0f);
            }
        }

        public override void OnDeserialization()
        {
            EnsureArraysInitialized();
            RecomputeLocalAuthorityCache();
            HandleSyncedEventsOnLocalClient();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
        }

        public override void OnPlayerJoined(VRCPlayerApi player)
        {
            if (Utilities.IsValid(player) && !player.isLocal &&
                Utilities.IsValid(Networking.LocalPlayer) && Networking.IsOwner(gameObject))
            {
                RequestSerialization();
            }

            RecomputeLocalAuthorityCache();
            ApplyCrowdDuckingLocal();
            RefreshAllViews();
        }

        public override void OnPlayerLeft(VRCPlayerApi player)
        {
            if (Utilities.IsValid(player))
            {
                int leftId = player.playerId;
                VRCPlayerApi localPlayer = Networking.LocalPlayer;
                if (Utilities.IsValid(localPlayer) && Networking.IsOwner(gameObject))
                {
                    bool changed = false;
                    if (ContainsPlayerId(_staffPlayerIds, leftId))
                    {
                        RemovePlayerId(_staffPlayerIds, leftId);
                        changed = true;
                    }
                    if (ContainsPlayerId(_approvedPlayerIds, leftId))
                    {
                        RemovePlayerId(_approvedPlayerIds, leftId);
                        changed = true;
                    }
                    if (ContainsPlayerId(_djPlayerIds, leftId))
                    {
                        RemovePlayerId(_djPlayerIds, leftId);
                        changed = true;
                    }
                    if (ContainsPlayerId(_blockedControlPlayerIds, leftId))
                    {
                        RemovePlayerId(_blockedControlPlayerIds, leftId);
                        changed = true;
                    }
                    if (changed)
                    {
                        SerializeIfInWorld();
                    }
                }
            }

            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
        }

        public override void OnMasterTransferred(VRCPlayerApi newMaster)
        {
            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
        }

        // =====================================================================
        // VRVideoPlayerCore Creator Event-API Callbacks (v2.8.0 Option C)
        // =====================================================================
        public void OnVRVideoModerationConfigUpdated()
        {
            if (vrVideoCore != null && !_appliedInitialConfigPolicies)
            {
                _appliedInitialConfigPolicies = true;
                bool cfgSpawn = vrVideoCore.GetEffectiveSpawnProtectionDefault(spawnProtectionEnabled);
                bool cfgBooth = vrVideoCore.GetEffectiveControlBoothStaffOnly(controlBoothStaffOnly);
                if (Utilities.IsValid(Networking.LocalPlayer) && Networking.IsOwner(gameObject))
                {
                    spawnProtectionEnabled = cfgSpawn;
                    controlBoothStaffOnly = cfgBooth;
                    SerializeIfInWorld();
                }
            }

            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
        }

        public void OnVRVideoRoomModerationUpdated()
        {
            RecomputeLocalAuthorityCache();

            if (vrVideoCore != null)
            {
                bool effSpawn = vrVideoCore.GetEffectiveSpawnProtectionDefault(spawnProtectionEnabled);
                bool effBooth = vrVideoCore.GetEffectiveControlBoothStaffOnly(controlBoothStaffOnly);
                int panicOverride = vrVideoCore.GetVerifiedRoomPanicLockdownOverride();

                if (Utilities.IsValid(Networking.LocalPlayer) &&
                    (Networking.IsOwner(gameObject) || IsLocalPlayerLeadStaff()))
                {
                    bool changed = false;
                    if (spawnProtectionEnabled != effSpawn)
                    {
                        spawnProtectionEnabled = effSpawn;
                        changed = true;
                    }
                    if (controlBoothStaffOnly != effBooth)
                    {
                        controlBoothStaffOnly = effBooth;
                        changed = true;
                    }
                    if (panicOverride == 1 && !_panicLockdownActive)
                    {
                        _panicLockdownActive = true;
                        spawnProtectionEnabled = true;
                        controlBoothStaffOnly = true;
                        _pensLocked = true;
                        _pickupsLocked = true;
                        changed = true;
                    }
                    else if (panicOverride == 0 && _panicLockdownActive)
                    {
                        _panicLockdownActive = false;
                        _pensLocked = false;
                        _pickupsLocked = false;
                        changed = true;
                    }

                    if (changed)
                    {
                        TakeOwnershipIfNeeded();
                        SerializeIfInWorld();
                    }
                }
            }

            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
        }

        public void OnVRVideoRoomBroadcastReceived()
        {
            if (vrVideoCore == null)
            {
                return;
            }

            int seq = vrVideoCore.GetVerifiedRoomBroadcastSeq();
            string msg = vrVideoCore.GetVerifiedRoomBroadcastText();
            if (seq > 0 && seq != _lastHandledRemoteBroadcastSeq && !string.IsNullOrEmpty(msg))
            {
                _lastHandledRemoteBroadcastSeq = seq;
                if (!IsLobbyShutdownActive())
                {
                    TriggerLocalCustomBroadcastBanner(msg);
                }
            }
        }

        public void OnVRVideoMaintenanceChanged()
        {
            if (vrVideoCore == null || IsLobbyShutdownActive())
            {
                return;
            }

            if (vrVideoCore.IsMaintenanceActive())
            {
                string msg = vrVideoCore.GetMaintenanceMessage();
                string banner = string.IsNullOrEmpty(msg)
                    ? "[MAINTENANCE] Scheduled maintenance in progress."
                    : ("[MAINTENANCE] " + msg);
                ShowLocalNotice(banner, 8.0f);
                if (!_broadcastVisible)
                {
                    SetBroadcastBannersVisible(true, banner, false);
                }
            }
            else if (!_broadcastVisible)
            {
                SetBroadcastBannersVisible(false, string.Empty, false);
            }
        }

        public void OnVRVideoLobbyShutdown()
        {
            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
        }

        // =====================================================================
        // Public Authority & Policy Queries (Used by Hooks, Views & Buttons)
        // =====================================================================
        public bool IsLobbyShutdownActive()
        {
            return vrVideoCore != null && vrVideoCore.IsLobbyShutdownActive();
        }

        public bool GetEffectiveMasterFallbackAllowed()
        {
            if (vrVideoCore != null)
            {
                return vrVideoCore.GetEffectiveMasterFallbackAllowed(masterFallbackAllowed);
            }
            return masterFallbackAllowed;
        }

        public bool GetEffectiveAllowLocalPinUnlock()
        {
            if (vrVideoCore != null)
            {
                return vrVideoCore.GetEffectiveAllowLocalPinUnlock(allowLocalPinUnlock);
            }
            return allowLocalPinUnlock;
        }

        /// <summary>
        /// Tier 1 Lead Staff: Instance Owner, allowed Instance Master, or Remote Lead Staff.
        /// Blocked users are strictly denied.
        /// </summary>
        public bool IsPlayerLeadStaff(VRCPlayerApi player)
        {
            if (!Utilities.IsValid(player))
            {
                return false;
            }

            string dName = player.displayName;
            if (vrVideoCore != null && vrVideoCore.IsRemoteUserBlocked(dName))
            {
                return false;
            }

            if (player.isInstanceOwner)
            {
                return true;
            }

            if (GetEffectiveMasterFallbackAllowed() && player.isMaster)
            {
                return true;
            }

            if (vrVideoCore != null && vrVideoCore.IsRemoteLeadStaff(dName))
            {
                return true;
            }

            return false;
        }

        /// <summary>
        /// Tier 1 automatic Lead Staff for the local player.
        /// </summary>
        public bool IsLocalPlayerLeadStaff()
        {
            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (!Utilities.IsValid(localPlayer))
            {
                return true;
            }

            return IsPlayerLeadStaff(localPlayer);
        }

        /// <summary>
        /// Returns true if the local player is Lead Staff (Tier 1), synced/remote Staff (Tier 2),
        /// or locally PIN-unlocked Staff (Tier 3). Blocked users always return false.
        /// </summary>
        public bool IsLocalPlayerStaff()
        {
            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (!Utilities.IsValid(localPlayer))
            {
                return true;
            }

            if (vrVideoCore != null && vrVideoCore.IsRemoteUserBlocked(localPlayer.displayName))
            {
                return false;
            }

            if (IsPlayerLeadStaff(localPlayer))
            {
                return true;
            }

            if (_localPinUnlockedStaff && GetEffectiveAllowLocalPinUnlock())
            {
                return true;
            }

            if (ContainsPlayerId(_staffPlayerIds, localPlayer.playerId))
            {
                return true;
            }

            if (vrVideoCore != null && vrVideoCore.IsRemoteStaff(localPlayer.displayName))
            {
                return true;
            }

            return false;
        }

        /// <summary>
        /// Returns true if the specified player is Lead Staff, synced Promoted Staff, or Remote Staff.
        /// Blocked users always return false.
        /// </summary>
        public bool IsPlayerStaff(VRCPlayerApi player)
        {
            if (!Utilities.IsValid(player))
            {
                return false;
            }

            string dName = player.displayName;
            if (vrVideoCore != null && vrVideoCore.IsRemoteUserBlocked(dName))
            {
                return false;
            }

            if (IsPlayerLeadStaff(player))
            {
                return true;
            }

            if (ContainsPlayerId(_staffPlayerIds, player.playerId))
            {
                return true;
            }

            if (vrVideoCore != null && vrVideoCore.IsRemoteStaff(dName))
            {
                return true;
            }

            return false;
        }

        /// <summary>
        /// Returns true if the local player is approved to pass Spawn Protection (Staff and Remote VIPs are auto-approved).
        /// </summary>
        public bool IsLocalPlayerApproved()
        {
            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (!Utilities.IsValid(localPlayer))
            {
                return true;
            }

            if (vrVideoCore != null && vrVideoCore.IsRemoteUserBlocked(localPlayer.displayName))
            {
                return false;
            }

            if (IsLocalPlayerStaff())
            {
                return true;
            }

            if (vrVideoCore != null && vrVideoCore.IsRemoteVipAutoApprove(localPlayer.displayName))
            {
                return true;
            }

            return ContainsPlayerId(_approvedPlayerIds, localPlayer.playerId);
        }

        /// <summary>
        /// Blocks teleport bypass when Spawn Protection is active or local user is blocked.
        /// </summary>
        public bool IsLocalPlayerTeleportAllowed()
        {
            if (IsLobbyShutdownActive())
            {
                return false;
            }

            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (Utilities.IsValid(localPlayer) && vrVideoCore != null && vrVideoCore.IsRemoteUserBlocked(localPlayer.displayName))
            {
                return false;
            }

            if (!spawnProtectionEnabled)
            {
                return true;
            }

            return IsLocalPlayerStaff() || IsLocalPlayerApproved();
        }

        /// <summary>
        /// Used by VRVideoPlayerCore / Layer 2 Control Booth lockouts.
        /// </summary>
        public bool IsControlBoothUnlockedForLocal()
        {
            if (IsLobbyShutdownActive())
            {
                return false;
            }

            if (!controlBoothStaffOnly)
            {
                return true;
            }

            return IsLocalPlayerStaff();
        }

        // =====================================================================
        // Unified Action Dispatcher for VRVideoModerationActionButton
        // =====================================================================
        public void HandleButtonAction(int actionCode, int arg)
        {
            if (IsLobbyShutdownActive())
            {
                ShowLocalNotice("Lobby Locked by Creator", 3.0f);
                return;
            }

            // PIN entry & unlock actions are accessible to non-staff guests when allowed
            if (actionCode == ACTION_PIN_DIGIT)
            {
                EnterPinDigit(arg);
                return;
            }
            if (actionCode == ACTION_PIN_INCREMENT_SLOT)
            {
                IncrementPinSlot(arg);
                return;
            }
            if (actionCode == ACTION_PIN_CLEAR)
            {
                ClearLocalPinEntry();
                return;
            }
            if (actionCode == ACTION_PIN_UNLOCK_STAFF)
            {
                TryUnlockStaffWithPin();
                return;
            }

            // Lead Staff ONLY actions
            if (actionCode == ACTION_PIN_SET)
            {
                SetStaffPinFromEntry();
                return;
            }
            if (actionCode == ACTION_PIN_CLEAR_SAVED)
            {
                ClearSavedStaffPin();
                return;
            }
            if (actionCode == ACTION_TOGGLE_BOOTH_STAFF_ONLY)
            {
                ToggleControlBoothStaffOnly();
                return;
            }
            if (actionCode == ACTION_PROMOTE_OR_REVOKE_SELECTED)
            {
                PromoteOrRevokeSelectedPlayer();
                return;
            }
            if (actionCode == ACTION_CYCLE_SELECTED_PERMISSION)
            {
                CycleSelectedPlayerPermission();
                return;
            }

            // All remaining moderation & navigation controls strictly require verified Staff
            if (!IsLocalPlayerStaff())
            {
                ShowLocalNotice("Staff Access Required", 2.5f);
                return;
            }

            if (actionCode == ACTION_PAGE_PREV)
            {
                ChangePage(-1);
                return;
            }
            if (actionCode == ACTION_PAGE_NEXT)
            {
                ChangePage(1);
                return;
            }
            if (actionCode == ACTION_SELECT_ROW)
            {
                SelectRowOnCurrentPage(arg);
                return;
            }
            if (actionCode == ACTION_SELECT_PREV_PLAYER)
            {
                StepSelectedPlayer(-1);
                return;
            }
            if (actionCode == ACTION_SELECT_NEXT_PLAYER)
            {
                StepSelectedPlayer(1);
                return;
            }
            if (actionCode == ACTION_TOGGLE_SPAWN_PROTECTION)
            {
                ToggleSpawnProtection();
                return;
            }
            if (actionCode == ACTION_APPROVE_SELECTED)
            {
                ApproveSelectedPlayer();
                return;
            }
            if (actionCode == ACTION_APPROVE_ALL_WAITING)
            {
                ApproveAllWaiting();
                return;
            }
            if (actionCode == ACTION_RETURN_SELECTED_TO_SPAWN)
            {
                ReturnSelectedPlayerToSpawn();
                return;
            }
            if (actionCode == ACTION_TELEPORT_TO_SELECTED)
            {
                TeleportToSelectedPlayer();
                return;
            }
            if (actionCode == ACTION_TOGGLE_PENS_LOCK)
            {
                TogglePensLocked();
                return;
            }
            if (actionCode == ACTION_TOGGLE_PICKUPS_LOCK)
            {
                TogglePickupsLocked();
                return;
            }
            if (actionCode == ACTION_GLOBAL_RESET_PICKUPS)
            {
                TriggerGlobalResetPickups();
                return;
            }
            if (actionCode == ACTION_TOGGLE_CROWD_DUCKING)
            {
                ToggleCrowdDucking();
                return;
            }
            if (actionCode == ACTION_CYCLE_BROADCAST)
            {
                CycleBroadcastPreview();
                return;
            }
            if (actionCode == ACTION_SEND_BROADCAST)
            {
                SendSelectedBroadcast();
                return;
            }
            if (actionCode == ACTION_TRIGGER_PANIC_LOCKDOWN)
            {
                if (_panicLockdownActive)
                {
                    ReleasePanicLockdown();
                }
                else
                {
                    TriggerPanicLockdown();
                }
                return;
            }
            if (actionCode == ACTION_RELEASE_PANIC_LOCKDOWN)
            {
                ReleasePanicLockdown();
                return;
            }
            if (actionCode == ACTION_SUMMON_CLIPBOARD || actionCode == ACTION_TOGGLE_CLIPBOARD)
            {
                TogglePortableClipboard();
                return;
            }
            if (actionCode == ACTION_STOW_CLIPBOARD)
            {
                StowPortableClipboard();
                return;
            }
            if (actionCode == ACTION_CYCLE_WRISTBAND_FIT)
            {
                CycleStaffWristbandFit();
                return;
            }
            if (actionCode == ACTION_WARN_BONK)
            {
                TriggerWarningForSelected(1);
                return;
            }
            if (actionCode == ACTION_WARN_BAN_THREAT)
            {
                TriggerWarningForSelected(2);
            }
        }

        // =====================================================================
        // Module 1 Actions - Spawn Protection & Check-In Approval
        // =====================================================================
        public void ToggleSpawnProtection()
        {
            if (!IsLocalPlayerStaff())
            {
                return;
            }

            TakeOwnershipIfNeeded();
            spawnProtectionEnabled = !spawnProtectionEnabled;
            if (!spawnProtectionEnabled)
            {
                _panicLockdownActive = false;
            }

            PlayFeedbackAudio();
            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
            SerializeIfInWorld();
        }

        public void ApproveSelectedPlayer()
        {
            if (!IsLocalPlayerStaff())
            {
                return;
            }

            RebuildPlayerCache();
            if (_selectedPlayerId <= 0)
            {
                ShowLocalNotice("No Player Selected", 2.0f);
                return;
            }

            TakeOwnershipIfNeeded();
            AddPlayerId(_approvedPlayerIds, _selectedPlayerId);
            PlayFeedbackAudio();
            ShowLocalNotice("Approved: " + GetCachedPlayerName(_selectedPlayerId), 2.5f);
            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
            SerializeIfInWorld();
        }

        public void ApproveAllWaiting()
        {
            if (!IsLocalPlayerStaff())
            {
                return;
            }

            RebuildPlayerCache();
            TakeOwnershipIfNeeded();

            int approvedCount = 0;
            for (int i = 0; i < _sortedPlayerCount; i++)
            {
                int pid = _sortedPlayerIds[i];
                if (pid > 0 && !ContainsPlayerId(_approvedPlayerIds, pid))
                {
                    if (AddPlayerId(_approvedPlayerIds, pid))
                    {
                        approvedCount++;
                    }
                }
            }

            PlayFeedbackAudio();
            ShowLocalNotice("Approved All Waiting (" + approvedCount + ")", 2.5f);
            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
            SerializeIfInWorld();
        }

        public void ReturnSelectedPlayerToSpawn()
        {
            if (!IsLocalPlayerStaff())
            {
                return;
            }

            RebuildPlayerCache();
            if (_selectedPlayerId <= 0)
            {
                ShowLocalNotice("No Player Selected", 2.0f);
                return;
            }

            VRCPlayerApi target = VRCPlayerApi.GetPlayerById(_selectedPlayerId);
            if (Utilities.IsValid(target) && IsPlayerLeadStaff(target))
            {
                ShowLocalNotice("Cannot Return Lead Staff", 2.5f);
                return;
            }

            TakeOwnershipIfNeeded();
            RemovePlayerId(_approvedPlayerIds, _selectedPlayerId);
            _returnTargetPlayerId = _selectedPlayerId;
            _returnEventSeq++;
            _lastHandledReturnSeq = _returnEventSeq;

            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (Utilities.IsValid(localPlayer) && localPlayer.playerId == _selectedPlayerId && !IsLocalPlayerLeadStaff())
            {
                TeleportLocalToSpawnHold(localPlayer);
            }

            PlayFeedbackAudio();
            ShowLocalNotice("Returned to Check-In: " + GetCachedPlayerName(_selectedPlayerId), 2.5f);
            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
            SerializeIfInWorld();
        }

        public void TeleportToSelectedPlayer()
        {
            if (!IsLocalPlayerStaff())
            {
                return;
            }

            RebuildPlayerCache();
            if (_selectedPlayerId <= 0)
            {
                ShowLocalNotice("No Player Selected", 2.0f);
                return;
            }

            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (!Utilities.IsValid(localPlayer))
            {
                ShowLocalNotice("Teleport Offline (Test Mode)", 2.0f);
                return;
            }

            if (localPlayer.playerId == _selectedPlayerId)
            {
                ShowLocalNotice("Already At Target", 2.0f);
                return;
            }

            VRCPlayerApi target = VRCPlayerApi.GetPlayerById(_selectedPlayerId);
            if (!Utilities.IsValid(target))
            {
                ShowLocalNotice("Player Not In Instance", 2.0f);
                return;
            }

            Vector3 targetPos = target.GetPosition();
            Quaternion targetRot = target.GetRotation();
            Vector3 forwardFlat = targetRot * Vector3.forward;
            forwardFlat.y = 0.0f;
            if (forwardFlat.sqrMagnitude < 0.001f)
            {
                forwardFlat = Vector3.forward;
            }
            else
            {
                forwardFlat.Normalize();
            }

            Vector3 destPos = targetPos + forwardFlat * 1.25f;
            Vector3 chestStart = targetPos + Vector3.up * 0.65f;
            Vector3 chestDest = destPos + Vector3.up * 0.65f;
            if (Physics.Linecast(chestStart, chestDest, ~0, QueryTriggerInteraction.Ignore))
            {
                destPos = targetPos + Vector3.up * 0.05f;
            }

            Vector3 lookDir = targetPos - destPos;
            lookDir.y = 0.0f;
            Quaternion faceRot = lookDir.sqrMagnitude > 0.001f ? Quaternion.LookRotation(lookDir.normalized, Vector3.up) : targetRot;

            localPlayer.TeleportTo(destPos, faceRot);
            PlayFeedbackAudio();
            ShowLocalNotice("Teleported To: " + GetCachedPlayerName(_selectedPlayerId), 2.5f);
        }

        // =====================================================================
        // Module 2 Actions - Staff Promotion, 4-Digit PIN & Control Booth Lock
        // =====================================================================
        public void PromoteOrRevokeSelectedPlayer()
        {
            if (!IsLocalPlayerLeadStaff())
            {
                ShowLocalNotice("Lead Staff Only", 2.5f);
                return;
            }

            RebuildPlayerCache();
            if (_selectedPlayerId <= 0)
            {
                ShowLocalNotice("No Player Selected", 2.0f);
                return;
            }

            VRCPlayerApi target = VRCPlayerApi.GetPlayerById(_selectedPlayerId);
            if (Utilities.IsValid(target) && IsPlayerLeadStaff(target))
            {
                ShowLocalNotice("Lead Staff Cannot Be Revoked", 2.5f);
                return;
            }

            TakeOwnershipIfNeeded();
            string targetName = GetCachedPlayerName(_selectedPlayerId);
            if (ContainsPlayerId(_staffPlayerIds, _selectedPlayerId))
            {
                RemovePlayerId(_staffPlayerIds, _selectedPlayerId);
                ShowLocalNotice("Revoked Staff: " + targetName, 2.5f);
            }
            else
            {
                if (AddPlayerId(_staffPlayerIds, _selectedPlayerId))
                {
                    RemovePlayerId(_djPlayerIds, _selectedPlayerId);
                    RemovePlayerId(_blockedControlPlayerIds, _selectedPlayerId);
                    AddPlayerId(_approvedPlayerIds, _selectedPlayerId);
                    ShowLocalNotice("Promoted Staff: " + targetName, 2.5f);
                }
                else
                {
                    ShowLocalNotice("Staff Roster Full (Max 16)", 2.5f);
                }
            }

            PlayFeedbackAudio();
            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
            SerializeIfInWorld();
        }

        public void CycleSelectedPlayerPermission()
        {
            if (!IsLocalPlayerStaff())
            {
                ShowLocalNotice("Staff Access Required", 2.5f);
                return;
            }

            RebuildPlayerCache();
            if (_selectedPlayerId <= 0)
            {
                ShowLocalNotice("No Player Selected", 2.0f);
                return;
            }

            VRCPlayerApi target = VRCPlayerApi.GetPlayerById(_selectedPlayerId);
            if (Utilities.IsValid(target) && IsPlayerLeadStaff(target))
            {
                ShowLocalNotice("Lead Staff Permissions Fixed", 2.5f);
                return;
            }

            bool isLead = IsLocalPlayerLeadStaff();
            string targetName = GetCachedPlayerName(_selectedPlayerId);
            bool currentlyStaff = ContainsPlayerId(_staffPlayerIds, _selectedPlayerId);
            bool currentlyDj = ContainsPlayerId(_djPlayerIds, _selectedPlayerId);
            bool currentlyBlocked = ContainsPlayerId(_blockedControlPlayerIds, _selectedPlayerId);

            if (currentlyStaff && !isLead)
            {
                ShowLocalNotice("Lead Staff Only For Staff", 2.5f);
                return;
            }

            TakeOwnershipIfNeeded();

            // Cycle: PLAYER (Default) -> DJ (Media+) -> [STAFF (Lead only)] -> LOCK (No Media) -> PLAYER
            if (!currentlyStaff && !currentlyDj && !currentlyBlocked)
            {
                if (AddPlayerId(_djPlayerIds, _selectedPlayerId))
                {
                    AddPlayerId(_approvedPlayerIds, _selectedPlayerId);
                    ShowLocalNotice("Perm [DJ / Media+]: " + targetName, 2.5f);
                }
                else
                {
                    ShowLocalNotice("DJ Roster Full (Max 32)", 2.5f);
                }
            }
            else if (currentlyDj)
            {
                RemovePlayerId(_djPlayerIds, _selectedPlayerId);
                if (isLead && AddPlayerId(_staffPlayerIds, _selectedPlayerId))
                {
                    AddPlayerId(_approvedPlayerIds, _selectedPlayerId);
                    ShowLocalNotice("Perm [STAFF]: " + targetName, 2.5f);
                }
                else if (AddPlayerId(_blockedControlPlayerIds, _selectedPlayerId))
                {
                    ShowLocalNotice("Perm [NO-MEDIA]: " + targetName, 2.5f);
                }
                else
                {
                    ShowLocalNotice("Perm [PLAYER]: " + targetName, 2.5f);
                }
            }
            else if (currentlyStaff)
            {
                RemovePlayerId(_staffPlayerIds, _selectedPlayerId);
                RemovePlayerId(_djPlayerIds, _selectedPlayerId);
                if (AddPlayerId(_blockedControlPlayerIds, _selectedPlayerId))
                {
                    ShowLocalNotice("Perm [NO-MEDIA]: " + targetName, 2.5f);
                }
                else
                {
                    ShowLocalNotice("Perm [PLAYER]: " + targetName, 2.5f);
                }
            }
            else
            {
                RemovePlayerId(_blockedControlPlayerIds, _selectedPlayerId);
                RemovePlayerId(_djPlayerIds, _selectedPlayerId);
                ShowLocalNotice("Perm [PLAYER]: " + targetName, 2.5f);
            }

            PlayFeedbackAudio();
            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
            SerializeIfInWorld();
        }

        public void ToggleControlBoothStaffOnly()
        {
            if (!IsLocalPlayerLeadStaff())
            {
                ShowLocalNotice("Lead Staff Only", 2.5f);
                return;
            }

            TakeOwnershipIfNeeded();
            controlBoothStaffOnly = !controlBoothStaffOnly;
            if (!controlBoothStaffOnly)
            {
                _panicLockdownActive = false;
            }

            PlayFeedbackAudio();
            ShowLocalNotice(controlBoothStaffOnly ? "Control Booth: STAFF ONLY" : "Control Booth: OPEN", 2.5f);
            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
            SerializeIfInWorld();
        }

        private void EnterPinDigit(int digit)
        {
            if (!GetEffectiveAllowLocalPinUnlock() && !IsLocalPlayerLeadStaff())
            {
                ShowLocalNotice("Local PIN Unlock Disabled", 2.5f);
                return;
            }
            if (digit < 0 || digit > 9)
            {
                return;
            }

            _pinSlotModeUsed = false;
            if (_pinLength >= 4)
            {
                _pinLength = 0;
            }

            _pinDigits[_pinLength] = digit;
            _pinLength++;
            PlayFeedbackAudio();
            RefreshAllViews();
        }

        private void IncrementPinSlot(int slot)
        {
            if (!GetEffectiveAllowLocalPinUnlock() && !IsLocalPlayerLeadStaff())
            {
                ShowLocalNotice("Local PIN Unlock Disabled", 2.5f);
                return;
            }
            if (slot < 0 || slot > 3)
            {
                return;
            }

            if (!_pinSlotModeUsed && _pinLength < 4)
            {
                for (int i = _pinLength; i < 4; i++)
                {
                    _pinDigits[i] = 0;
                }
            }

            _pinSlotModeUsed = true;
            _pinLength = 4;
            _pinDigits[slot] = (_pinDigits[slot] + 1) % 10;
            PlayFeedbackAudio();
            RefreshAllViews();
        }

        private void ClearLocalPinEntry()
        {
            for (int i = 0; i < 4; i++)
            {
                _pinDigits[i] = 0;
            }
            _pinLength = 0;
            _pinSlotModeUsed = false;
            PlayFeedbackAudio();
            RefreshAllViews();
        }

        private void SetStaffPinFromEntry()
        {
            if (!IsLocalPlayerLeadStaff())
            {
                ShowLocalNotice("Lead Staff Only", 2.5f);
                return;
            }

            if (_pinLength < 4)
            {
                ShowLocalNotice("Enter 4 Digits First", 2.5f);
                return;
            }

            int newHash = HashPin4(_pinDigits[0], _pinDigits[1], _pinDigits[2], _pinDigits[3]);
            TakeOwnershipIfNeeded();
            _staffPinHash = newHash;
            ClearLocalPinEntryInternal();

            PlayFeedbackAudio();
            ShowLocalNotice("Staff PIN Saved (Active)", 3.0f);
            RefreshAllViews();
            SerializeIfInWorld();
        }

        private void ClearSavedStaffPin()
        {
            if (!IsLocalPlayerLeadStaff())
            {
                ShowLocalNotice("Lead Staff Only", 2.5f);
                return;
            }

            TakeOwnershipIfNeeded();
            _staffPinHash = 0;
            ClearLocalPinEntryInternal();

            PlayFeedbackAudio();
            ShowLocalNotice("Staff PIN Cleared", 3.0f);
            RefreshAllViews();
            SerializeIfInWorld();
        }

        private void TryUnlockStaffWithPin()
        {
            if (!GetEffectiveAllowLocalPinUnlock())
            {
                ClearLocalPinEntryInternal();
                ShowLocalNotice("Local PIN Unlock Disabled", 2.5f);
                return;
            }

            if (IsLocalPlayerStaff())
            {
                ClearLocalPinEntryInternal();
                ShowLocalNotice("Already Verified Staff", 2.5f);
                return;
            }

            if (Time.time < _pinLockoutUntilTime)
            {
                int rem = Mathf.CeilToInt(_pinLockoutUntilTime - Time.time);
                ShowLocalNotice("PIN Locked (" + rem + "s remaining)", 2.5f);
                return;
            }

            if (Time.time < _nextPinAttemptTime)
            {
                ShowLocalNotice("Please Wait Before Retry", 2.0f);
                return;
            }

            if (_staffPinHash == 0)
            {
                ShowLocalNotice("No Staff PIN Configured", 2.5f);
                return;
            }

            if (_pinLength < 4)
            {
                ShowLocalNotice("Enter 4-Digit Staff PIN", 2.5f);
                return;
            }

            int enteredHash = HashPin4(_pinDigits[0], _pinDigits[1], _pinDigits[2], _pinDigits[3]);
            ClearLocalPinEntryInternal();

            if (enteredHash != _staffPinHash)
            {
                _failedPinAttempts++;
                if (_failedPinAttempts >= MAX_FAILED_PIN_ATTEMPTS)
                {
                    _failedPinAttempts = 0;
                    _pinLockoutUntilTime = Time.time + PIN_LOCKOUT_SECONDS;
                    _nextPinAttemptTime = _pinLockoutUntilTime;
                    ShowLocalNotice("PIN Locked for 60s (5 Failed Attempts)", 5.0f);
                }
                else
                {
                    _nextPinAttemptTime = Time.time + 2.0f;
                    ShowLocalNotice("Invalid Staff PIN (" + _failedPinAttempts + "/" + MAX_FAILED_PIN_ATTEMPTS + ")", 2.5f);
                }
                return;
            }

            _failedPinAttempts = 0;
            _pinLockoutUntilTime = 0.0f;
            _localPinUnlockedStaff = true;

            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (Utilities.IsValid(localPlayer) && Networking.IsOwner(gameObject))
            {
                AddPlayerId(_staffPlayerIds, localPlayer.playerId);
                AddPlayerId(_approvedPlayerIds, localPlayer.playerId);
                SerializeIfInWorld();
            }

            PlayFeedbackAudio();
            ShowLocalNotice("Staff Access Unlocked!", 3.5f);
            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
        }

        // =====================================================================
        // Module 3 Actions - Anti-Griefing, Ducking, Broadcasts, Panic & Clipboard
        // =====================================================================
        public void TogglePensLocked()
        {
            if (!IsLocalPlayerStaff())
            {
                return;
            }

            TakeOwnershipIfNeeded();
            _pensLocked = !_pensLocked;
            if (!_pensLocked)
            {
                _panicLockdownActive = false;
            }

            PlayFeedbackAudio();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
            SerializeIfInWorld();
        }

        public void TogglePickupsLocked()
        {
            if (!IsLocalPlayerStaff())
            {
                return;
            }

            TakeOwnershipIfNeeded();
            _pickupsLocked = !_pickupsLocked;
            if (!_pickupsLocked)
            {
                _panicLockdownActive = false;
            }

            PlayFeedbackAudio();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
            SerializeIfInWorld();
        }

        public void TriggerGlobalResetPickups()
        {
            if (!IsLocalPlayerStaff())
            {
                return;
            }

            TakeOwnershipIfNeeded();
            _globalResetSeq++;
            _lastHandledResetSeq = _globalResetSeq;

            if (pickupRespawnTarget != null)
            {
                pickupRespawnTarget.SendCustomEvent("RespawnAllPickups");
            }

            PlayFeedbackAudio();
            ShowLocalNotice("All Pickups Reset", 2.5f);
            RefreshAllViews();
            SerializeIfInWorld();
        }

        public void ToggleCrowdDucking()
        {
            if (!IsLocalPlayerStaff())
            {
                return;
            }

            TakeOwnershipIfNeeded();
            _crowdDuckingActive = !_crowdDuckingActive;

            PlayFeedbackAudio();
            ApplyCrowdDuckingLocal();
            RefreshAllViews();
            SerializeIfInWorld();
        }

        public void CycleBroadcastPreview()
        {
            if (!IsLocalPlayerStaff())
            {
                return;
            }

            _localBroadcastPreview = (_localBroadcastPreview + 1) % BROADCAST_PRESET_COUNT;
            PlayFeedbackAudio();
            RefreshAllViews();
        }

        public void SendSelectedBroadcast()
        {
            if (!IsLocalPlayerStaff())
            {
                return;
            }

            BroadcastPresetIndex(_localBroadcastPreview);
        }

        public void TriggerPanicLockdown()
        {
            if (!IsLocalPlayerStaff())
            {
                return;
            }

            TakeOwnershipIfNeeded();
            _panicLockdownActive = true;
            spawnProtectionEnabled = true;
            controlBoothStaffOnly = true;
            _pensLocked = true;
            _pickupsLocked = true;
            _globalResetSeq++;
            _lastHandledResetSeq = _globalResetSeq;
            _broadcastIndex = 5;
            _broadcastSeq++;
            _lastHandledBroadcastSeq = _broadcastSeq;

            if (pickupRespawnTarget != null)
            {
                pickupRespawnTarget.SendCustomEvent("RespawnAllPickups");
            }

            PlayFeedbackAudio();
            TriggerLocalBroadcastBanner(5);
            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
            SerializeIfInWorld();
        }

        public void ReleasePanicLockdown()
        {
            if (!IsLocalPlayerStaff())
            {
                return;
            }

            TakeOwnershipIfNeeded();
            _panicLockdownActive = false;
            spawnProtectionEnabled = false;
            _pensLocked = false;
            _pickupsLocked = false;
            _crowdDuckingActive = false;
            // Keep controlBoothStaffOnly = true for security!

            PlayFeedbackAudio();
            ShowLocalNotice("Lockdown Released (Booth Still Staff-Only)", 3.5f);
            RecomputeLocalAuthorityCache();
            ApplyAllLocalSecurityAndState();
            RefreshAllViews();
            SerializeIfInWorld();
        }

        public void TogglePortableClipboard()
        {
            if (IsLobbyShutdownActive() || !IsLocalPlayerStaff())
            {
                ShowLocalNotice("Staff Access Required", 2.5f);
                return;
            }

            if (Time.time < _nextClipboardToggleTime)
            {
                return;
            }

            _nextClipboardToggleTime = Time.time + 0.35f;

            if (_clipboardOpen)
            {
                StowPortableClipboard();
            }
            else
            {
                SummonPortableClipboard();
            }
        }

        public void StowPortableClipboard()
        {
            _clipboardOpen = false;

            if (portableClipboardPickup != null)
            {
                if (portableClipboardPickup.IsHeld)
                {
                    portableClipboardPickup.Drop();
                }

                portableClipboardPickup.pickupable = false;
                portableClipboardPickup.gameObject.SetActive(false);
            }

            if (staffWristband != null)
            {
                staffWristband.SetStaffRoleLabel(_cachedLocalIsLeadStaff ? "LEAD" : "STAFF");
                staffWristband.SetWristbandState(_cachedLocalIsStaff && !IsLobbyShutdownActive(), false);
            }

            if (_cachedLocalIsStaff)
            {
                PlayFeedbackAudio();
                ShowLocalNotice("Mod Clipboard Stowed (Tap Wristband or M)", 2.5f);
            }
        }

        public void CycleStaffWristbandFit()
        {
            if (IsLobbyShutdownActive() || !IsLocalPlayerStaff() || staffWristband == null)
            {
                return;
            }

            staffWristband.CycleWristbandFitSize();
            PlayFeedbackAudio();
            ShowLocalNotice("Wristband Fit: " + staffWristband.GetWristbandFitLabel(), 2.5f);
        }

        public void SummonPortableClipboard()
        {
            if (IsLobbyShutdownActive() || !IsLocalPlayerStaff() || portableClipboardPickup == null)
            {
                return;
            }

            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (!Utilities.IsValid(localPlayer))
            {
                return;
            }

            _clipboardOpen = true;

            // Strictly local & personal per verified Staff member (never calls Networking.SetOwner!)
            GameObject clipGo = portableClipboardPickup.gameObject;
            clipGo.SetActive(true);
            portableClipboardPickup.pickupable = true;

            if (portableClipboardPickup.IsHeld)
            {
                portableClipboardPickup.Drop();
            }

            VRCPlayerApi.TrackingData head = localPlayer.GetTrackingData(VRCPlayerApi.TrackingDataType.Head);
            Vector3 flatForward = head.rotation * Vector3.forward;
            flatForward.y = 0.0f;
            if (flatForward.sqrMagnitude < 0.001f)
            {
                flatForward = Vector3.forward;
            }
            flatForward.Normalize();

            Vector3 spawnPos = head.position + flatForward * 0.62f + new Vector3(0.0f, -0.20f, 0.0f);
            // Front buttons/TMP face local -Z, so +Z looks along flatForward and +14 deg X tilts front face gently up toward eyes
            Quaternion spawnRot = Quaternion.LookRotation(flatForward, Vector3.up) * Quaternion.Euler(14.0f, 0.0f, 0.0f);
            clipGo.transform.SetPositionAndRotation(spawnPos, spawnRot);

            if (staffWristband != null)
            {
                staffWristband.SetStaffRoleLabel(_cachedLocalIsLeadStaff ? "LEAD" : "STAFF");
                staffWristband.SetWristbandState(true, true);
            }

            PlayFeedbackAudio();
            ShowLocalNotice("Mod Clipboard Open (Tap Hide, Wristband or M)", 2.5f);
        }

        // =====================================================================
        // Module 4 Actions - 2-Tier Comic Bonk & Ban Hammer Public Warnings
        // =====================================================================
        public void TriggerWarningForSelected(int tier)
        {
            if (!IsLocalPlayerStaff())
            {
                ShowLocalNotice("Staff Access Required", 2.5f);
                return;
            }

            if (Time.time < _nextWarnAllowedTime)
            {
                ShowLocalNotice("Warning Cooldown (2s)", 1.5f);
                return;
            }

            RebuildPlayerCache();
            if (_selectedPlayerId <= 0)
            {
                ShowLocalNotice("No Player Selected", 2.0f);
                return;
            }

            int safeTier = (tier == 2) ? 2 : 1;
            string targetName = GetCachedPlayerName(_selectedPlayerId);

            _nextWarnAllowedTime = Time.time + 2.0f;

            TakeOwnershipIfNeeded();
            _warnTargetPlayerId = _selectedPlayerId;
            _warnTier = safeTier;
            _warnEventSeq++;
            _lastHandledWarnSeq = _warnEventSeq;

            if (warningAnimator != null)
            {
                warningAnimator.TriggerWarning(_warnTargetPlayerId, _warnTier, targetName);
            }

            PlayFeedbackAudio();
            ShowLocalNotice(
                safeTier == 2
                    ? ("BAN THREAT Sent -> " + targetName)
                    : ("BONK Warning Sent -> " + targetName),
                3.0f);
            SerializeIfInWorld();
        }

        // =====================================================================
        // Local Security Enforcement (4-Layer Control Booth, Spawn, Anti-Grief & Shutdown)
        // =====================================================================
        private void ApplyAllLocalSecurityAndState()
        {
            bool shutdownActive = IsLobbyShutdownActive();
            bool isStaff = _cachedLocalIsStaff && !shutdownActive;
            bool isApproved = _cachedLocalIsApproved && !shutdownActive;
            bool boothUnlocked = !shutdownActive && (!controlBoothStaffOnly || isStaff);

            coreCachedLocalIsStaff = isStaff;
            coreCachedControlBoothUnlocked = boothUnlocked;
            VRCPlayerApi localAuthCheck = Networking.LocalPlayer;
            int localAuthPid = Utilities.IsValid(localAuthCheck) ? localAuthCheck.playerId : 0;
            coreCachedLocalHasMediaGrant = !shutdownActive && !_cachedLocalIsBlocked &&
                (isStaff || ContainsPlayerId(_djPlayerIds, localAuthPid));
            coreCachedLocalMediaBlocked = _cachedLocalIsBlocked ||
                (!isStaff && ContainsPlayerId(_blockedControlPlayerIds, localAuthPid));

            // 1. Spawn Protection Arrival Gate Barrier (visible & solid for unapproved guests or during Shutdown)
            if (spawnGateBarrier != null)
            {
                bool blockArrivalGate = shutdownActive || _cachedLocalIsBlocked || (spawnProtectionEnabled && !isStaff && !isApproved);
                spawnGateBarrier.SetActive(blockArrivalGate);
            }

            // 2. Host Control Booth Layer 1: Physical Staff-Only Door Barriers
            if (controlBoothBarrierObjects != null)
            {
                bool showBoothBarrier = !boothUnlocked;
                for (int i = 0; i < controlBoothBarrierObjects.Length; i++)
                {
                    if (controlBoothBarrierObjects[i] != null)
                    {
                        controlBoothBarrierObjects[i].SetActive(showBoothBarrier);
                    }
                }
            }

            // 3. Host Control Booth Layer 2A: GraphicRaycasters on ALL Booth / VR-Video Canvases
            if (controlBoothGraphicRaycasters != null)
            {
                for (int i = 0; i < controlBoothGraphicRaycasters.Length; i++)
                {
                    if (controlBoothGraphicRaycasters[i] != null)
                    {
                        controlBoothGraphicRaycasters[i].enabled = boothUnlocked;
                    }
                }
            }

            // 4. Host Control Booth Layer 2B: Interactive Colliders across ALL Booth Consoles
            if (controlBoothColliders != null)
            {
                for (int i = 0; i < controlBoothColliders.Length; i++)
                {
                    if (controlBoothColliders[i] != null)
                    {
                        controlBoothColliders[i].enabled = boothUnlocked;
                    }
                }
            }

            // 5. Host Control Booth Layer 2C: UdonBehaviours DisableInteractive Lockout
            if (controlBoothUdonBehaviours != null)
            {
                bool disableInteract = !boothUnlocked;
                for (int i = 0; i < controlBoothUdonBehaviours.Length; i++)
                {
                    if (controlBoothUdonBehaviours[i] != null)
                    {
                        controlBoothUdonBehaviours[i].DisableInteractive = disableInteract;
                    }
                }
            }

            // 6. Host Control Booth Layer 3: Staff-Only Objects & Personal Toggleable Mod Clipboard + Wristband
            if (!isStaff)
            {
                _clipboardOpen = false;
            }

            bool showClip = isStaff && _clipboardOpen;

            if (staffOnlyObjects != null)
            {
                for (int i = 0; i < staffOnlyObjects.Length; i++)
                {
                    if (staffOnlyObjects[i] != null)
                    {
                        staffOnlyObjects[i].SetActive(isStaff);
                    }
                }
            }

            if (portableClipboardPickup != null)
            {
                if (!showClip && portableClipboardPickup.IsHeld)
                {
                    VRCPlayerApi localPlayer = Networking.LocalPlayer;
                    if (!Utilities.IsValid(localPlayer) || portableClipboardPickup.currentPlayer == localPlayer)
                    {
                        portableClipboardPickup.Drop();
                    }
                }

                portableClipboardPickup.pickupable = showClip;
                portableClipboardPickup.gameObject.SetActive(showClip);
            }

            if (staffWristband != null)
            {
                staffWristband.SetStaffRoleLabel(_cachedLocalIsLeadStaff ? "LEAD" : "STAFF");
                staffWristband.SetWristbandState(isStaff, showClip);
            }

            // 7. Anti-Griefing & Shutdown: QvPen Lock
            if (qvPenRoots != null)
            {
                bool pensActive = !shutdownActive && !_pensLocked;
                for (int i = 0; i < qvPenRoots.Length; i++)
                {
                    if (qvPenRoots[i] != null)
                    {
                        qvPenRoots[i].SetActive(pensActive);
                    }
                }
            }

            // 8. Anti-Griefing & Shutdown: World Pickups Lock & Drop
            if (worldPickups != null)
            {
                bool canPickup = !shutdownActive && !_pickupsLocked;
                VRCPlayerApi localPlayer = Networking.LocalPlayer;
                for (int i = 0; i < worldPickups.Length; i++)
                {
                    VRCPickup p = worldPickups[i];
                    if (p == null)
                    {
                        continue;
                    }

                    if (!canPickup && p.IsHeld && (!Utilities.IsValid(localPlayer) || p.currentPlayer == localPlayer))
                    {
                        p.Drop();
                    }
                    p.pickupable = canPickup;
                }
            }

            // 9. Creator Lobby Shutdown objects & Audio Mute
            if (lockdownDisableObjects != null)
            {
                bool enabledNormal = !shutdownActive;
                for (int i = 0; i < lockdownDisableObjects.Length; i++)
                {
                    if (lockdownDisableObjects[i] != null)
                    {
                        lockdownDisableObjects[i].SetActive(enabledNormal);
                    }
                }
            }

            if (lockdownEnableObjects != null)
            {
                for (int i = 0; i < lockdownEnableObjects.Length; i++)
                {
                    if (lockdownEnableObjects[i] != null)
                    {
                        lockdownEnableObjects[i].SetActive(shutdownActive);
                    }
                }
            }

            if (muteAudioSources != null)
            {
                for (int i = 0; i < muteAudioSources.Length; i++)
                {
                    if (muteAudioSources[i] != null)
                    {
                        muteAudioSources[i].mute = shutdownActive;
                    }
                }
            }

            if (shutdownActive)
            {
                _wasShutdownActive = true;
                string reason = vrVideoCore != null ? vrVideoCore.GetLobbyShutdownReason() : "";
                string alert = string.IsNullOrEmpty(reason)
                    ? "CREATOR LOCKDOWN - Lobby Closed by World Creator / Admin"
                    : ("CREATOR LOCKDOWN: " + reason);
                _broadcastVisible = true;
                SetBroadcastBannersVisible(true, alert, true);
            }
            else if (_wasShutdownActive)
            {
                _wasShutdownActive = false;
                _broadcastVisible = false;
                SetBroadcastBannersVisible(false, string.Empty, false);
            }

            // 10. Crowd Ducking Voice Rules
            ApplyCrowdDuckingLocal();

            // 11. Immediate Bounds Check
            VRCPlayerApi lp = Networking.LocalPlayer;
            if (Utilities.IsValid(lp))
            {
                Vector3 pos = lp.GetPosition();
                if (!boothUnlocked && IsPointInsideControlBooth(pos))
                {
                    TeleportLocalToBoothEject(lp);
                    ShowLocalNotice(shutdownActive ? "Lobby Locked by Creator" : "Staff Only - Host Control Booth", 4.0f);
                }
                else if ((_cachedLocalIsBlocked || (spawnProtectionEnabled && !isStaff && !isApproved)) &&
                         IsPointOutsideSpawnSafeZone(pos))
                {
                    TeleportLocalToSpawnHold(lp);
                    ShowLocalNotice("Please Wait at Arrival Check-In", 4.0f);
                }
            }
        }

        private void ApplyCrowdDuckingLocal()
        {
            int count = VRCPlayerApi.GetPlayerCount();
            if (count <= 0)
            {
                return;
            }

            if (_playerBuffer == null || _playerBuffer.Length < 80)
            {
                _playerBuffer = new VRCPlayerApi[80];
            }

            VRCPlayerApi.GetPlayers(_playerBuffer);
            for (int i = 0; i < _playerBuffer.Length; i++)
            {
                VRCPlayerApi p = _playerBuffer[i];
                if (!Utilities.IsValid(p) || p.isLocal)
                {
                    continue;
                }

                if (_crowdDuckingActive)
                {
                    bool pIsStaff = IsPlayerStaff(p);
                    p.SetVoiceGain(pIsStaff ? 18.0f : 4.0f);
                    p.SetVoiceDistanceFar(pIsStaff ? 60.0f : 12.0f);
                }
                else
                {
                    p.SetVoiceGain(15.0f);
                    p.SetVoiceDistanceFar(25.0f);
                }
            }
        }

        private void HandleSyncedEventsOnLocalClient()
        {
            if (_returnEventSeq != _lastHandledReturnSeq)
            {
                _lastHandledReturnSeq = _returnEventSeq;
                VRCPlayerApi localPlayer = Networking.LocalPlayer;
                if (Utilities.IsValid(localPlayer) &&
                    localPlayer.playerId == _returnTargetPlayerId &&
                    !IsLocalPlayerLeadStaff())
                {
                    TeleportLocalToSpawnHold(localPlayer);
                    ShowLocalNotice("Returned to Arrival Check-In by Staff", 4.5f);
                }
            }

            if (_globalResetSeq != _lastHandledResetSeq)
            {
                _lastHandledResetSeq = _globalResetSeq;
                if (worldPickups != null)
                {
                    VRCPlayerApi localPlayer = Networking.LocalPlayer;
                    for (int i = 0; i < worldPickups.Length; i++)
                    {
                        VRCPickup p = worldPickups[i];
                        if (p != null && p.IsHeld && (!Utilities.IsValid(localPlayer) || p.currentPlayer == localPlayer))
                        {
                            p.Drop();
                        }
                    }
                }
            }

            if (_broadcastSeq != _lastHandledBroadcastSeq)
            {
                _lastHandledBroadcastSeq = _broadcastSeq;
                if (!IsLobbyShutdownActive())
                {
                    TriggerLocalBroadcastBanner(_broadcastIndex);
                }
            }

            if (_warnEventSeq != _lastHandledWarnSeq)
            {
                _lastHandledWarnSeq = _warnEventSeq;
                if (warningAnimator != null && _warnTargetPlayerId > 0 && (_warnTier == 1 || _warnTier == 2))
                {
                    VRCPlayerApi target = VRCPlayerApi.GetPlayerById(_warnTargetPlayerId);
                    string targetName = Utilities.IsValid(target) && !string.IsNullOrEmpty(target.displayName)
                        ? target.displayName
                        : ("Player #" + _warnTargetPlayerId);
                    warningAnimator.TriggerWarning(_warnTargetPlayerId, _warnTier, targetName);
                }
            }
        }

        // =====================================================================
        // View Refresh & Paginated Player Roster
        // =====================================================================
        public void RefreshAllViews()
        {
            RebuildPlayerCache();

            int totalPages = (_sortedPlayerCount + PLAYERS_PER_PAGE - 1) / PLAYERS_PER_PAGE;
            if (totalPages < 1)
            {
                totalPages = 1;
            }
            if (_currentPage >= totalPages)
            {
                _currentPage = totalPages - 1;
            }
            if (_currentPage < 0)
            {
                _currentPage = 0;
            }

            int startIdx = _currentPage * PLAYERS_PER_PAGE;
            int selectedRowOnPage = -1;
            string listSummary = "";

            for (int r = 0; r < PLAYERS_PER_PAGE; r++)
            {
                int idx = startIdx + r;
                if (idx < _sortedPlayerCount)
                {
                    int pid = _sortedPlayerIds[idx];
                    string pName = _sortedPlayerNames[idx];
                    VRCPlayerApi pApi = VRCPlayerApi.GetPlayerById(pid);
                    string roleTag = GetRoleTag(pApi, pid);
                    bool isSel = (pid == _selectedPlayerId);
                    if (isSel)
                    {
                        selectedRowOnPage = r;
                    }

                    string rowStr = (isSel ? "> " : "  ") + roleTag + " " + pName;
                    _pageRowTexts[r] = rowStr;
                    if (r > 0)
                    {
                        listSummary = listSummary + "\n";
                    }
                    listSummary = listSummary + rowStr;
                }
                else
                {
                    _pageRowTexts[r] = "-";
                }
            }

            if (_sortedPlayerCount == 0)
            {
                listSummary = "No Active Players";
            }

            bool shutdownActive = IsLobbyShutdownActive();
            bool isStaff = _cachedLocalIsStaff && !shutdownActive;
            bool isLead = _cachedLocalIsLeadStaff && !shutdownActive;
            bool allowPin = !shutdownActive && GetEffectiveAllowLocalPinUnlock();

            string roleHeader = shutdownActive
                ? "LOCKDOWN"
                : (isLead ? "LEAD STAFF" : (isStaff ? "VERIFIED STAFF" : "GUEST"));
            string headerText = "MODERATION SUITE | " + roleHeader +
                " | Players: " + _sortedPlayerCount + " (Page " + (_currentPage + 1) + "/" + totalPages + ")";
            if (shutdownActive)
            {
                string reason = vrVideoCore != null ? vrVideoCore.GetLobbyShutdownReason() : "";
                headerText = headerText + "\nCREATOR LOCKDOWN" + (string.IsNullOrEmpty(reason) ? "" : (": " + reason));
            }
            else if (!string.IsNullOrEmpty(_localNoticeMessage) && Time.time < _localNoticeExpireTime)
            {
                headerText = headerText + "\n" + _localNoticeMessage;
            }
            else if (!isStaff)
            {
                headerText = headerText + "\n" + (spawnProtectionEnabled
                    ? (_cachedLocalIsApproved ? "Check-In Status: APPROVED" : "Check-In Status: WAITING FOR STAFF")
                    : (allowPin ? "World Open - Staff Enter 4-Digit PIN Below" : "World Open - Remote Staff Mode"));
            }
            else
            {
                string selName = _selectedPlayerId > 0 ? GetCachedPlayerName(_selectedPlayerId) : "None";
                string selPerm = _selectedPlayerId > 0 ? GetRoleTag(VRCPlayerApi.GetPlayerById(_selectedPlayerId), _selectedPlayerId) : "";
                headerText = headerText + "\nSelected: " + selName + (string.IsNullOrEmpty(selPerm) ? "" : (" " + selPerm));
            }

            string pinText = BuildPinDisplayText();
            string modeSummary =
                "Booth: " + (controlBoothStaffOnly ? "STAFF ONLY" : "OPEN") +
                " | Spawn Prot: " + (spawnProtectionEnabled ? "ON" : "OFF") +
                "\nPens: " + (_pensLocked ? "LOCKED" : "OPEN") +
                " | Pickups: " + (_pickupsLocked ? "LOCKED" : "OPEN") +
                " | Duck: " + (_crowdDuckingActive ? "ON" : "OFF") +
                "\nNotice [" + (_localBroadcastPreview + 1) + "/6]: " + GetBroadcastPresetText(_localBroadcastPreview);

            if (consoleViews != null)
            {
                for (int i = 0; i < consoleViews.Length; i++)
                {
                    if (consoleViews[i] != null)
                    {
                        consoleViews[i].ApplyViewState(
                            isStaff,
                            isLead,
                            controlBoothStaffOnly || shutdownActive,
                            spawnProtectionEnabled || shutdownActive,
                            _pensLocked || shutdownActive,
                            _pickupsLocked || shutdownActive,
                            _crowdDuckingActive,
                            _panicLockdownActive || shutdownActive,
                            allowPin,
                            headerText,
                            listSummary,
                            _pageRowTexts,
                            selectedRowOnPage,
                            pinText,
                            modeSummary);
                    }
                }
            }
        }

        private void ChangePage(int delta)
        {
            RebuildPlayerCache();
            int totalPages = (_sortedPlayerCount + PLAYERS_PER_PAGE - 1) / PLAYERS_PER_PAGE;
            if (totalPages < 1)
            {
                totalPages = 1;
            }

            _currentPage = (_currentPage + delta) % totalPages;
            if (_currentPage < 0)
            {
                _currentPage += totalPages;
            }

            PlayFeedbackAudio();
            RefreshAllViews();
        }

        private void SelectRowOnCurrentPage(int rowIndex)
        {
            if (rowIndex < 0 || rowIndex >= PLAYERS_PER_PAGE)
            {
                return;
            }

            RebuildPlayerCache();
            int idx = _currentPage * PLAYERS_PER_PAGE + rowIndex;
            if (idx >= 0 && idx < _sortedPlayerCount)
            {
                _selectedPlayerId = _sortedPlayerIds[idx];
                PlayFeedbackAudio();
                RefreshAllViews();
            }
        }

        private void StepSelectedPlayer(int delta)
        {
            RebuildPlayerCache();
            if (_sortedPlayerCount <= 0)
            {
                return;
            }

            int curIdx = -1;
            for (int i = 0; i < _sortedPlayerCount; i++)
            {
                if (_sortedPlayerIds[i] == _selectedPlayerId)
                {
                    curIdx = i;
                    break;
                }
            }

            int nextIdx = curIdx < 0 ? 0 : (curIdx + delta) % _sortedPlayerCount;
            if (nextIdx < 0)
            {
                nextIdx += _sortedPlayerCount;
            }

            _selectedPlayerId = _sortedPlayerIds[nextIdx];
            _currentPage = nextIdx / PLAYERS_PER_PAGE;
            PlayFeedbackAudio();
            RefreshAllViews();
        }

        private void BroadcastPresetIndex(int index)
        {
            if (index < 0 || index >= BROADCAST_PRESET_COUNT)
            {
                index = 0;
            }

            TakeOwnershipIfNeeded();
            _broadcastIndex = index;
            _broadcastSeq++;
            _lastHandledBroadcastSeq = _broadcastSeq;

            PlayFeedbackAudio();
            TriggerLocalBroadcastBanner(index);
            RefreshAllViews();
            SerializeIfInWorld();
        }

        private void TriggerLocalBroadcastBanner(int index)
        {
            TriggerLocalCustomBroadcastBanner(GetBroadcastPresetText(index));
        }

        private void TriggerLocalCustomBroadcastBanner(string msg)
        {
            _broadcastVisible = true;
            _broadcastHideTime = Time.time + 14.0f;
            SetBroadcastBannersVisible(true, msg, false);
            SendCustomEventDelayedSeconds(nameof(CheckBroadcastExpiry), 14.2f);
        }

        /// <summary>
        /// Auto-hides the broadcast banners after the 14-second display window expires (unless Creator Lockdown is active).
        /// </summary>
        public void CheckBroadcastExpiry()
        {
            if (IsLobbyShutdownActive())
            {
                return;
            }
            if (_broadcastVisible && Time.time >= _broadcastHideTime)
            {
                _broadcastVisible = false;
                if (vrVideoCore != null && vrVideoCore.IsMaintenanceActive())
                {
                    string mMsg = vrVideoCore.GetMaintenanceMessage();
                    string banner = string.IsNullOrEmpty(mMsg)
                        ? "[MAINTENANCE] Scheduled maintenance in progress."
                        : ("[MAINTENANCE] " + mMsg);
                    SetBroadcastBannersVisible(true, banner, false);
                }
                else
                {
                    SetBroadcastBannersVisible(false, string.Empty, false);
                }
            }
        }

        /// <summary>
        /// Clears temporary local notice text from console headers after expiry.
        /// </summary>
        public void ClearExpiredLocalNotice()
        {
            if (!string.IsNullOrEmpty(_localNoticeMessage) && Time.time >= _localNoticeExpireTime)
            {
                _localNoticeMessage = "";
                RefreshAllViews();
            }
        }

        private void SetBroadcastBannersVisible(bool visible, string message, bool isLockdownAlert)
        {
            if (broadcastBannerRoots != null)
            {
                for (int i = 0; i < broadcastBannerRoots.Length; i++)
                {
                    if (broadcastBannerRoots[i] != null)
                    {
                        broadcastBannerRoots[i].SetActive(visible);
                    }
                }
            }

            Color txtColor = isLockdownAlert
                ? new Color(1.00f, 0.24f, 0.20f, 1.0f)
                : new Color(1.00f, 0.90f, 0.56f, 1.0f);

            if (broadcastBannerTexts != null)
            {
                for (int i = 0; i < broadcastBannerTexts.Length; i++)
                {
                    if (broadcastBannerTexts[i] != null)
                    {
                        broadcastBannerTexts[i].text = message;
                        broadcastBannerTexts[i].color = txtColor;
                    }
                }
            }

            if (broadcastBannerBgRenderers != null && broadcastBannerBgRenderers.Length > 0)
            {
                if (_bannerMpb == null)
                {
                    _bannerMpb = new MaterialPropertyBlock();
                }

                Color bgCol = isLockdownAlert
                    ? new Color(0.28f, 0.03f, 0.04f, 1.0f)
                    : new Color(0.05f, 0.07f, 0.12f, 1.0f);
                Color emissCol = isLockdownAlert
                    ? new Color(0.55f, 0.04f, 0.04f, 1.0f)
                    : Color.black;

                for (int i = 0; i < broadcastBannerBgRenderers.Length; i++)
                {
                    Renderer r = broadcastBannerBgRenderers[i];
                    if (r == null)
                    {
                        continue;
                    }
                    r.GetPropertyBlock(_bannerMpb);
                    _bannerMpb.SetColor("_Color", bgCol);
                    _bannerMpb.SetColor("_EmissionColor", emissCol);
                    r.SetPropertyBlock(_bannerMpb);
                }
            }
        }

        private void ShowLocalNotice(string message, float durationSeconds)
        {
            _localNoticeMessage = message;
            _localNoticeExpireTime = Time.time + durationSeconds;
            RefreshAllViews();
            SendCustomEventDelayedSeconds(nameof(ClearExpiredLocalNotice), durationSeconds + 0.1f);
        }

        // =====================================================================
        // Internal Helpers (Zero-GC, UdonSharp-Safe)
        // =====================================================================
        private void EnsureArraysInitialized()
        {
            if (_staffPlayerIds == null || _staffPlayerIds.Length != 16)
            {
                _staffPlayerIds = new int[16];
            }
            if (_approvedPlayerIds == null || _approvedPlayerIds.Length != 80)
            {
                _approvedPlayerIds = new int[80];
            }
            if (_djPlayerIds == null || _djPlayerIds.Length != 32)
            {
                _djPlayerIds = new int[32];
            }
            if (_blockedControlPlayerIds == null || _blockedControlPlayerIds.Length != 32)
            {
                _blockedControlPlayerIds = new int[32];
            }
            if (_playerBuffer == null || _playerBuffer.Length != 80)
            {
                _playerBuffer = new VRCPlayerApi[80];
            }
            if (_sortedPlayerIds == null || _sortedPlayerIds.Length != 80)
            {
                _sortedPlayerIds = new int[80];
            }
            if (_sortedPlayerNames == null || _sortedPlayerNames.Length != 80)
            {
                _sortedPlayerNames = new string[80];
            }
            if (_pageRowTexts == null || _pageRowTexts.Length != PLAYERS_PER_PAGE)
            {
                _pageRowTexts = new string[PLAYERS_PER_PAGE];
            }
            if (_pinDigits == null || _pinDigits.Length != 4)
            {
                _pinDigits = new int[4];
            }
        }

        private void RecomputeLocalAuthorityCache()
        {
            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            _cachedLocalIsBlocked = Utilities.IsValid(localPlayer) &&
                vrVideoCore != null &&
                vrVideoCore.IsRemoteUserBlocked(localPlayer.displayName);

            _cachedLocalIsLeadStaff = !_cachedLocalIsBlocked && IsLocalPlayerLeadStaff();
            _cachedLocalIsStaff = !_cachedLocalIsBlocked && IsLocalPlayerStaff();
            _cachedLocalIsApproved = !_cachedLocalIsBlocked && IsLocalPlayerApproved();

            bool shutdownActive = IsLobbyShutdownActive();
            coreCachedLocalIsStaff = _cachedLocalIsStaff && !shutdownActive;
            coreCachedControlBoothUnlocked = !shutdownActive && (!controlBoothStaffOnly || coreCachedLocalIsStaff);
            int localPid = Utilities.IsValid(localPlayer) ? localPlayer.playerId : 0;
            coreCachedLocalHasMediaGrant = !shutdownActive && !_cachedLocalIsBlocked &&
                (coreCachedLocalIsStaff || ContainsPlayerId(_djPlayerIds, localPid));
            coreCachedLocalMediaBlocked = _cachedLocalIsBlocked ||
                (!coreCachedLocalIsStaff && ContainsPlayerId(_blockedControlPlayerIds, localPid));
        }

        private void RebuildPlayerCache()
        {
            EnsureArraysInitialized();
            _sortedPlayerCount = 0;

            int count = VRCPlayerApi.GetPlayerCount();
            if (count <= 0)
            {
                _selectedPlayerId = 0;
                return;
            }

            for (int i = 0; i < _playerBuffer.Length; i++)
            {
                _playerBuffer[i] = null;
            }

            VRCPlayerApi.GetPlayers(_playerBuffer);

            // Pass 1: Waiting unapproved guests first
            // Pass 2: Approved guests / VIPs
            // Pass 3: Verified Staff & Lead Staff
            for (int pass = 0; pass < 3; pass++)
            {
                for (int i = 0; i < _playerBuffer.Length; i++)
                {
                    VRCPlayerApi p = _playerBuffer[i];
                    if (!Utilities.IsValid(p))
                    {
                        continue;
                    }

                    int pid = p.playerId;
                    bool isStaff = IsPlayerStaff(p);
                    bool isVip = vrVideoCore != null && vrVideoCore.IsRemoteVipAutoApprove(p.displayName);
                    bool isApproved = isStaff || isVip || ContainsPlayerId(_approvedPlayerIds, pid);

                    int bucket = isStaff ? 2 : (isApproved ? 1 : 0);
                    if (bucket != pass)
                    {
                        continue;
                    }

                    if (_sortedPlayerCount < _sortedPlayerIds.Length)
                    {
                        _sortedPlayerIds[_sortedPlayerCount] = pid;
                        _sortedPlayerNames[_sortedPlayerCount] = string.IsNullOrEmpty(p.displayName)
                            ? ("Player #" + pid)
                            : p.displayName;
                        _sortedPlayerCount++;
                    }
                }
            }

            bool foundSelected = false;
            for (int i = 0; i < _sortedPlayerCount; i++)
            {
                if (_sortedPlayerIds[i] == _selectedPlayerId)
                {
                    foundSelected = true;
                    break;
                }
            }

            if (!foundSelected)
            {
                _selectedPlayerId = _sortedPlayerCount > 0 ? _sortedPlayerIds[0] : 0;
            }
        }

        private string GetRoleTag(VRCPlayerApi player, int pid)
        {
            if (Utilities.IsValid(player))
            {
                if (vrVideoCore != null && vrVideoCore.IsRemoteUserBlocked(player.displayName))
                {
                    return "[BLK]";
                }
                if (IsPlayerLeadStaff(player))
                {
                    return "[LEAD]";
                }
                if (IsPlayerStaff(player))
                {
                    return "[STAFF]";
                }
                if (ContainsPlayerId(_blockedControlPlayerIds, pid))
                {
                    return "[NO-MEDIA]";
                }
                if (ContainsPlayerId(_djPlayerIds, pid))
                {
                    return "[DJ]";
                }
                if (!spawnProtectionEnabled ||
                    ContainsPlayerId(_approvedPlayerIds, pid) ||
                    (vrVideoCore != null && vrVideoCore.IsRemoteVipAutoApprove(player.displayName)))
                {
                    return "[OK]";
                }
                return "[WAIT]";
            }

            if (ContainsPlayerId(_staffPlayerIds, pid))
            {
                return "[STAFF]";
            }
            if (ContainsPlayerId(_blockedControlPlayerIds, pid))
            {
                return "[NO-MEDIA]";
            }
            if (ContainsPlayerId(_djPlayerIds, pid))
            {
                return "[DJ]";
            }
            if (!spawnProtectionEnabled || ContainsPlayerId(_approvedPlayerIds, pid))
            {
                return "[OK]";
            }
            return "[WAIT]";
        }

        private string GetCachedPlayerName(int pid)
        {
            for (int i = 0; i < _sortedPlayerCount; i++)
            {
                if (_sortedPlayerIds[i] == pid)
                {
                    return _sortedPlayerNames[i];
                }
            }
            return "Player #" + pid;
        }

        private string BuildPinDisplayText()
        {
            if (Time.time < _pinLockoutUntilTime)
            {
                int rem = Mathf.CeilToInt(_pinLockoutUntilTime - Time.time);
                return "PIN LOCKED (" + rem + "s)";
            }

            string pinState = _staffPinHash != 0 ? "PIN: SET" : "PIN: NONE";
            if (_pinSlotModeUsed)
            {
                return pinState + " | Entry: " + _pinDigits[0] + " " + _pinDigits[1] + " " + _pinDigits[2] + " " + _pinDigits[3];
            }

            string masked = "";
            for (int i = 0; i < 4; i++)
            {
                if (i < _pinLength)
                {
                    masked = masked + (_cachedLocalIsLeadStaff ? _pinDigits[i].ToString() : "*");
                }
                else
                {
                    masked = masked + "_";
                }
                if (i < 3)
                {
                    masked = masked + " ";
                }
            }
            return pinState + " | Code: " + masked;
        }

        private string GetBroadcastPresetText(int index)
        {
            if (index == 0) return "Welcome! Please Respect All Guests & Follow World Guidelines";
            if (index == 1) return "Event Starting Soon - Please Take Your Seats!";
            if (index == 2) return "Please Keep Voices Low - Live Announcement in Progress";
            if (index == 3) return "Reminder: Follow Group Guidelines & Respect Personal Space";
            if (index == 4) return "Arrival Check-In Active - Staff Will Admit You Shortly";
            return "Moderation Lockdown Active - Please Standby";
        }

        private void ClearLocalPinEntryInternal()
        {
            for (int i = 0; i < 4; i++)
            {
                _pinDigits[i] = 0;
            }
            _pinLength = 0;
            _pinSlotModeUsed = false;
        }

        private int HashPin4(int d0, int d1, int d2, int d3)
        {
            int code = d0 * 1000 + d1 * 100 + d2 * 10 + d3;
            int h = ((code * 19739) + 5482917) % 20000033;
            if (h <= 0)
            {
                h += 20000033;
            }
            return h;
        }

        private bool IsPointInsideControlBooth(Vector3 worldPos)
        {
            if (controlBoothBox != null)
            {
                return IsPointInsideBoxCollider(worldPos, controlBoothBox);
            }
            if (HasValidBounds(controlBoothBoundsMin, controlBoothBoundsMax))
            {
                return IsPointInsideBounds(worldPos, controlBoothBoundsMin, controlBoothBoundsMax);
            }
            return false;
        }

        private bool IsPointOutsideSpawnSafeZone(Vector3 worldPos)
        {
            if (spawnSafeZoneBox != null)
            {
                return !IsPointInsideBoxCollider(worldPos, spawnSafeZoneBox);
            }
            if (HasValidBounds(spawnSafeBoundsMin, spawnSafeBoundsMax))
            {
                return !IsPointInsideBounds(worldPos, spawnSafeBoundsMin, spawnSafeBoundsMax);
            }
            return false;
        }

        private bool IsPointInsideBoxCollider(Vector3 worldPos, BoxCollider box)
        {
            if (box == null)
            {
                return false;
            }
            Vector3 localPos = box.transform.InverseTransformPoint(worldPos);
            Vector3 c = box.center;
            Vector3 s = box.size;
            float hx = Mathf.Abs(s.x) * 0.5f;
            float hy = Mathf.Abs(s.y) * 0.5f;
            float hz = Mathf.Abs(s.z) * 0.5f;
            if (hx <= 0.0001f || hy <= 0.0001f || hz <= 0.0001f)
            {
                return false;
            }
            return Mathf.Abs(localPos.x - c.x) <= hx &&
                   Mathf.Abs(localPos.y - c.y) <= hy &&
                   Mathf.Abs(localPos.z - c.z) <= hz;
        }

        private bool HasValidBounds(Vector3 minB, Vector3 maxB)
        {
            return maxB.x > minB.x && maxB.y > minB.y && maxB.z > minB.z;
        }

        private bool IsPointInsideBounds(Vector3 p, Vector3 minB, Vector3 maxB)
        {
            return p.x >= minB.x && p.x <= maxB.x &&
                   p.y >= minB.y && p.y <= maxB.y &&
                   p.z >= minB.z && p.z <= maxB.z;
        }

        private void TeleportLocalToSpawnHold(VRCPlayerApi localPlayer)
        {
            if (spawnHoldReturnPoint != null)
            {
                localPlayer.TeleportTo(spawnHoldReturnPoint.position, spawnHoldReturnPoint.rotation);
            }
            else if (spawnSafeZoneBox != null)
            {
                localPlayer.TeleportTo(
                    spawnSafeZoneBox.transform.TransformPoint(spawnSafeZoneBox.center),
                    spawnSafeZoneBox.transform.rotation);
            }
            else
            {
                localPlayer.TeleportTo(Vector3.zero, Quaternion.identity);
            }
        }

        private void TeleportLocalToBoothEject(VRCPlayerApi localPlayer)
        {
            if (controlBoothEjectPoint != null)
            {
                localPlayer.TeleportTo(controlBoothEjectPoint.position, controlBoothEjectPoint.rotation);
            }
            else if (controlBoothBox != null)
            {
                Vector3 outside = controlBoothBox.center + new Vector3(0.0f, 0.0f, -Mathf.Abs(controlBoothBox.size.z) * 0.5f - 1.5f);
                localPlayer.TeleportTo(
                    controlBoothBox.transform.TransformPoint(outside),
                    controlBoothBox.transform.rotation);
            }
            else
            {
                localPlayer.TeleportTo(new Vector3(0.0f, 0.0f, -3.0f), Quaternion.identity);
            }
        }

        private bool ContainsPlayerId(int[] list, int playerId)
        {
            if (list == null || playerId <= 0)
            {
                return false;
            }

            for (int i = 0; i < list.Length; i++)
            {
                if (list[i] == playerId)
                {
                    return true;
                }
            }
            return false;
        }

        private bool AddPlayerId(int[] list, int playerId)
        {
            if (list == null || playerId <= 0)
            {
                return false;
            }

            int freeSlot = -1;
            for (int i = 0; i < list.Length; i++)
            {
                if (list[i] == playerId)
                {
                    return true;
                }
                if (freeSlot < 0 && list[i] <= 0)
                {
                    freeSlot = i;
                }
            }

            if (freeSlot >= 0)
            {
                list[freeSlot] = playerId;
                return true;
            }
            return false;
        }

        private void RemovePlayerId(int[] list, int playerId)
        {
            if (list == null || playerId <= 0)
            {
                return;
            }

            for (int i = 0; i < list.Length; i++)
            {
                if (list[i] == playerId)
                {
                    list[i] = 0;
                }
            }
        }

        private void TakeOwnershipIfNeeded()
        {
            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            if (Utilities.IsValid(localPlayer) && !Networking.IsOwner(gameObject))
            {
                Networking.SetOwner(localPlayer, gameObject);
            }
        }

        private void SerializeIfInWorld()
        {
            if (Utilities.IsValid(Networking.LocalPlayer))
            {
                RequestSerialization();
            }
        }

        private void PlayFeedbackAudio()
        {
            if (feedbackAudio == null)
            {
                return;
            }

            if (feedbackClip != null)
            {
                feedbackAudio.PlayOneShot(feedbackClip);
            }
            else
            {
                feedbackAudio.Play();
            }
        }
    }
}
