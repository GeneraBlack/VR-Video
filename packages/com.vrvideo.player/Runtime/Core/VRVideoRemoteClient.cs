using UdonSharp;
using UnityEngine;
using VRC.SDK3.Data;
using VRC.SDK3.Image;
using VRC.SDK3.Rendering;
using VRC.SDK3.StringLoading;
using VRC.SDKBase;
using VRC.Udon.Common.Interfaces;

namespace VRVideo
{
    /// <summary>
    /// Update-stable v1 protocol client for the optional NethServer 8 media relay.
    /// Uses centralized 5.2s prioritized schedulers for VRCStringDownloader and
    /// VRCImageDownloader (with strict IVRCImageDownload.Dispose() cleanup) so config,
    /// catalog, server-list pages, subtitles, web-remote rooms, covers, and QR codes
    /// never collide with VRChat's 5-second rate limits or leak Quest VRAM.
    /// Source: https://creators.vrchat.com/worlds/udon/string-loading/
    /// Source: https://creators.vrchat.com/worlds/udon/image-loading/
    /// Source: https://creators.vrchat.com/worlds/udon/data-containers/vrcjson/
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoRemoteClient : UdonSharpBehaviour
    {
        private const float STRING_DOWNLOAD_INTERVAL = 5.1f;
        private const float IMAGE_DOWNLOAD_INTERVAL = 5.2f;
        private const float INFLIGHT_SAFETY_TIMEOUT = 25.0f;
        private const float CONFIG_HEARTBEAT_IDLE_SECONDS = 20.0f;
        private const float CONFIG_HEARTBEAT_ACTIVE_ROOM_SECONDS = 45.0f;
        private const float CONFIG_HEARTBEAT_MAINT_SECONDS = 12.0f;
        private const float ROOM_STATE_FRESH_WINDOW_SECONDS = 15.0f;

        private const int STRING_QUEUE_CAPACITY = 16;
        private const int IMAGE_QUEUE_CAPACITY = 6;

        private const int STR_KIND_NONE = 0;
        private const int STR_KIND_CONFIG = 1;
        private const int STR_KIND_CATALOG = 2;
        private const int STR_KIND_SL_INDEX = 3;
        private const int STR_KIND_SL_PAGE = 4;
        private const int STR_KIND_SUBTITLES = 5;
        private const int STR_KIND_ROOM_STATE = 6;
        private const int STR_KIND_SL_SEARCH_INDEX = 7;
        private const int STR_KIND_BOOTSTRAP = 8;

        private const int STR_PRIO_BOOTSTRAP = 0;   // First-time initial config / catalog / server-list index & page 0
        private const int STR_PRIO_INTERACTIVE = 1; // Active room poll / server-list page
        private const int STR_PRIO_PLAYBACK = 2;    // Subtitles for active track
        private const int STR_PRIO_BACKGROUND = 3;  // Periodic background refreshes

        private const int IMG_KIND_NONE = 0;
        private const int IMG_KIND_COVER = 1;
        private const int IMG_KIND_QR = 2;
        private const int IMG_KIND_BRANDING = 3;
        private const int IMG_KIND_V2_STREAM = 4;

        private const int IMG_PRIO_QR = 0;
        private const int IMG_PRIO_BRANDING = 1;
        private const int IMG_PRIO_COVER = 2;
        private const int IMG_PRIO_V2_STREAM = 3;

        [Header("NS8 Service Endpoints (Baked by Editor Tool)")]
        public bool enableRemoteService = false;
        public string fallbackHelperHost = "";
        public VRCUrl bootstrapUrl;
        public VRCUrl configUrl;
        public VRCUrl catalogUrl;

        [Header("Pre-Baked Platform Slot Pools (0..255)")]
        public VRCUrl[] pcSlotUrls;
        public VRCUrl[] androidSlotUrls;
        public VRCUrl[] iosSlotUrls;

        [Header("NS8 Server Lists (Up to 2,048 Slots / 32 Pages)")]
        public VRCUrl serverListIndexUrl;
        public VRCUrl serverListSearchIndexUrl;
        public VRCUrl[] serverListPageUrls;
        public VRCUrl[] serverListPcSlots;
        public VRCUrl[] serverListAndroidSlots;
        public VRCUrl[] serverListIosSlots;

        [Header("Optional Pre-Baked Thumbnails & Subtitles (v1.3+ / v1.5+)")]
        public VRCUrl[] thumbnailSlotUrls;
        public VRCUrl[] serverListThumbnailSlotUrls;
        public VRCUrl[] subtitleSlotUrls;
        public VRCUrl[] serverListSubtitleSlotUrls;

        [Header("Optional Pre-Baked Web-Remote Rooms (Up to 512 Rooms, v1.4+/v1.7+)")]
        public VRCUrl[] roomStateUrls;
        public VRCUrl[] roomQrUrls;
        public VRCUrl[] roomPcSlots;
        public VRCUrl[] roomAndroidSlots;
        public VRCUrl[] roomIosSlots;

        [Header("Optional Pre-Baked API v2 Real-Time Room Stream (512 Rooms, v3.0+)")]
        public VRCUrl[] roomV2StreamJsonUrls;
        public VRCUrl[] roomV2StreamPngUrls;

        [Header("Optional Pre-Baked Shared Dynamic Media Pool (512 Slots, v1.7+)")]
        public VRCUrl[] dynamicPcSlots;
        public VRCUrl[] dynamicAndroidSlots;
        public VRCUrl[] dynamicIosSlots;
        public VRCUrl[] dynamicSubtitleSlotUrls;

        [Header("Optional Pre-Baked Idle Event Branding (v1.9+)")]
        public VRCUrl idleBrandingUrl;

        [Header("Optional Pre-Baked Per-Room Branding (v2.1+)")]
        public VRCUrl[] roomBrandingUrls;

        [Header("Connected Core Controller")]
        public VRVideoPlayerCore core;

        // Remote config state (safe defaults when offline/unconfigured)
        [HideInInspector] public bool remoteConfigLoaded = false;
        [HideInInspector] public int remoteConfigRevision = -1;
        [HideInInspector] public bool remoteCatalogLoaded = false;
        [HideInInspector] public string remoteServerVersion = "";
        [HideInInspector] public string remoteYtdlpVersion = "";
        [HideInInspector] public string remoteNotice = "";
        [HideInInspector] public int remotePcBackend = VRVideoRules.BACKEND_AVPRO;
        [HideInInspector] public int remoteAndroidBackend = VRVideoRules.BACKEND_UNITY;
        [HideInInspector] public int remoteIosBackend = VRVideoRules.BACKEND_UNITY;
        [HideInInspector] public float remoteRetryDelay = 5f;
        [HideInInspector] public int remoteMaxRetries = 3;
        [HideInInspector] public float remoteSyncInterval = 2f;
        [HideInInspector] public float remoteSyncDriftThreshold = 1.0f;
        [HideInInspector] public int remoteCatalogRefreshSeconds = 300;
        [HideInInspector] public bool remoteAudioVisualizerEnabled = true;
        [HideInInspector] public string[] remoteAudioExtensions;
        [HideInInspector] public string[] domainOverrideKeys;
        [HideInInspector] public int[] domainOverrideBackends;

        // Additive remote feature flags (v1.3-v1.7)
        [HideInInspector] public int remoteRoomsCount = VRVideoRules.MAX_ROOMS;
        [HideInInspector] public int remoteDynamicSlotCount = 0;
        [HideInInspector] public int[] remoteSuggestedFreeRooms = new int[0];
        [HideInInspector] public bool remoteSubtitlesEnabled = true;
        [HideInInspector] public bool remoteSponsorBlockEnabled = false;
        [HideInInspector] public bool remoteMobileTranscodeEnabled = false;
        [HideInInspector] public string remotePreferredAudioLang = "auto";
        [HideInInspector] public bool remoteHasIdleBranding = false;
        [HideInInspector] public string remoteIdleBrandingVersion = "";
        [HideInInspector] public int remoteIdleBrandingLayout = VRVideoRules.BRANDING_LAYOUT_SINGLE;
        [HideInInspector] public int remoteDefaultVenueMode = VRVideoRules.VENUE_MODE_DEFAULT;
        [HideInInspector] public string remoteDefaultBrandColorA = "";
        [HideInInspector] public string remoteDefaultBrandColorB = "";
        [HideInInspector] public string remoteDefaultBrandColorSurface = "";
        [HideInInspector] public int remoteDefaultBrandingFxPacked = VRVideoRules.BRANDING_FX_DEFAULT;
        [HideInInspector] public int remoteDefaultBrandingExtrasPacked = VRVideoRules.BRANDING_EXTRAS_DEFAULT;
        [HideInInspector] public string remoteDefaultEventTitle = "";
        [HideInInspector] public string remoteDefaultEventTicker = "";

        // Additive remote feature flags (v2.0.0)
        [HideInInspector] public bool remoteLiveIngestEnabled = false;
        [HideInInspector] public bool remoteAudioDspEnabled = false;
        [HideInInspector] public string remoteWorldProfileSlug = "";

        // Additive remote feature flags (v2.1.0)
        [HideInInspector] public bool remoteRoomBrandingEnabled = true;
        [HideInInspector] public bool remoteRoomBrandingRequirePin = false;

        // Additive remote moderation state (v2.8.0, Protocol v1)
        [HideInInspector] public bool remoteModerationEnabled = false;
        [HideInInspector] public bool remoteModerationLoaded = false;
        [HideInInspector] public int remoteModerationRevision = -1;
        [HideInInspector] public bool remoteModerationHashMode = true;
        [HideInInspector] public string remoteModerationHashSalt = "";
        [HideInInspector] public bool remotePolicySpawnProtectionDefault = false;
        [HideInInspector] public bool remotePolicyControlBoothStaffOnly = true;
        [HideInInspector] public bool remotePolicyMasterFallbackAllowed = true;
        [HideInInspector] public bool remotePolicyAllowLocalPinUnlock = true;
        [HideInInspector] public bool remotePolicyWorldShutdown = false;
        [HideInInspector] public string remoteShutdownMessage = "";
        [HideInInspector] public string[] remoteLeadStaffTokens = new string[0];
        [HideInInspector] public string[] remoteStaffTokens = new string[0];
        [HideInInspector] public string[] remoteVipTokens = new string[0];
        [HideInInspector] public string[] remoteBlockedUsers = new string[0];

        // Additive remote maintenance state (v2.9.0, Protocol v1)
        [HideInInspector] public bool remoteMaintenanceActive = false;
        [HideInInspector] public string remoteMaintenanceMessage = "";

        // Flattened live catalog state (zero-GC Udon-friendly arrays)
        [HideInInspector] public int catalogRevision = -1;
        [HideInInspector] public string catalogUpdatedAt = "";
        [HideInInspector] public int playlistCount = 0;
        [HideInInspector] public string[] playlistIds = new string[0];
        [HideInInspector] public string[] playlistTitles = new string[0];
        [HideInInspector] public string[] playlistKinds = new string[0];

        [HideInInspector] public int trackCount = 0;
        [HideInInspector] public int[] trackSlots = new int[0];
        [HideInInspector] public string[] trackTitles = new string[0];
        [HideInInspector] public string[] trackArtists = new string[0];
        [HideInInspector] public float[] trackDurations = new float[0];
        [HideInInspector] public int[] trackMediaTypes = new int[0];
        [HideInInspector] public int[] trackPreferredBackends = new int[0];
        [HideInInspector] public int[] trackPlaylistIndices = new int[0];
        [HideInInspector] public string[] trackSourceUrls = new string[0];
        [HideInInspector] public bool[] trackHasThumbnails = new bool[0];
        [HideInInspector] public bool[] trackHasSubtitles = new bool[0];

        // Flattened per-track chapters & SponsorBlock skip segments (CSR offsets/counts)
        [HideInInspector] public int[] trackChapterOffsets = new int[0];
        [HideInInspector] public int[] trackChapterCounts = new int[0];
        [HideInInspector] public float[] allChapterTimes = new float[0];
        [HideInInspector] public string[] allChapterTitles = new string[0];

        [HideInInspector] public int[] trackSkipOffsets = new int[0];
        [HideInInspector] public int[] trackSkipCounts = new int[0];
        [HideInInspector] public float[] allSkipStarts = new float[0];
        [HideInInspector] public float[] allSkipEnds = new float[0];

        // Server Lists index state (lightweight metadata)
        [HideInInspector] public bool serverListsLoaded = false;
        [HideInInspector] public bool serverListIndexLoaded = false;
        [HideInInspector] public int serverListsRevision = -1;
        [HideInInspector] public int serverListsTotalItems = 0;
        [HideInInspector] public int serverListsTotalPages = 0;
        [HideInInspector] public int serverListCount = 0;
        [HideInInspector] public string[] serverListIds = new string[0];
        [HideInInspector] public string[] serverListTitles = new string[0];
        [HideInInspector] public string[] serverListKinds = new string[0];
        [HideInInspector] public int[] serverListStartSlots = new int[0];
        [HideInInspector] public int[] serverListItemCounts = new int[0];

        // Flattened CSR Series Group arrays parsed from server-lists/index.json lists[i].groups[]
        [HideInInspector] public int[] serverListGroupOffsets = new int[0];
        [HideInInspector] public int[] serverListGroupCounts = new int[0];
        [HideInInspector] public string[] allServerGroupNames = new string[0];
        [HideInInspector] public int[] allServerGroupStartSlots = new int[0];
        [HideInInspector] public int[] allServerGroupItemCounts = new int[0];
        [HideInInspector] public int[] allServerGroupSeasonCounts = new int[0];

        // Flat global search index state parsed from /api/v1/server-lists/search-index.json
        [HideInInspector] public bool serverSearchIndexLoaded = false;
        [HideInInspector] public int serverSearchIndexRevision = -1;
        [HideInInspector] public string[] allServerSlotTitles = new string[0];
        [HideInInspector] public int[] allServerSlotMediaTypes = new int[0];

        // Active 64-item server list page cache (loaded on demand for low memory / Quest safety)
        [HideInInspector] public int loadedServerListPage = -1;
        [HideInInspector] public int requestedServerListPage = -1;
        [HideInInspector] public bool isLoadingServerListPage = false;
        [HideInInspector] public int pageItemCount = 0;
        [HideInInspector] public int[] pageItemSlots = new int[0];
        [HideInInspector] public string[] pageItemTitles = new string[0];
        [HideInInspector] public string[] pageItemSubtitles = new string[0];
        [HideInInspector] public int[] pageItemMediaTypes = new int[0];
        [HideInInspector] public int[] pageItemPreferredBackends = new int[0];
        [HideInInspector] public string[] pageItemSourceUrls = new string[0];
        [HideInInspector] public bool[] pageItemHasThumbnails = new bool[0];
        [HideInInspector] public bool[] pageItemHasSubtitles = new bool[0];

        // Active Web-Remote Room state (last parsed /api/v1/rooms/{id}/state.json)
        [HideInInspector] public int roomStateId = -1;
        [HideInInspector] public int roomStateRevision = -1;
        [HideInInspector] public bool roomStatePinProtected = false;
        [HideInInspector] public bool roomStateWorldConnected = false;
        [HideInInspector] public string roomStateLabel = "";
        [HideInInspector] public bool roomStateHostOnlyControl = false;
        [HideInInspector] public bool roomStateEventSyncEnabled = false;
        [HideInInspector] public bool roomStateUpvoteQueueEnabled = false;
        [HideInInspector] public double roomStateEventStartedAtUnix = 0.0;
        [HideInInspector] public double roomStateServerNowUnix = 0.0;
        [HideInInspector] public float roomStatePollLocalTime = 0f;
        [HideInInspector] public int roomStateBrandingMode = VRVideoRules.BRANDING_GLOBAL;
        [HideInInspector] public string roomStateBrandingVersion = "";
        [HideInInspector] public int roomStateBrandingSeq = 0;
        [HideInInspector] public string roomStateBrandingPinTag = "";
        [HideInInspector] public int roomStateBrandingLayout = VRVideoRules.BRANDING_LAYOUT_SINGLE;
        [HideInInspector] public int roomStateVenueMode = VRVideoRules.VENUE_MODE_DEFAULT;
        [HideInInspector] public string roomStateBrandColorA = "";
        [HideInInspector] public string roomStateBrandColorB = "";
        [HideInInspector] public string roomStateBrandColorSurface = "";
        [HideInInspector] public int roomStateBrandingFxPacked = VRVideoRules.BRANDING_FX_DEFAULT;
        [HideInInspector] public int roomStateBrandingExtrasPacked = VRVideoRules.BRANDING_EXTRAS_DEFAULT;
        [HideInInspector] public int roomStateBrandDropSeq = 0;
        [HideInInspector] public string roomStateEventTitle = "";
        [HideInInspector] public string roomStateEventTicker = "";
        [HideInInspector] public int roomStateDisplaySeq = 0;
        [HideInInspector] public string roomStateDisplayPinTag = "";
        [HideInInspector] public int roomStateVisualizerMode = -1;
        [HideInInspector] public int roomStateLightshowPreset = -1;
        [HideInInspector] public int roomStateStereoMode = -1;
        [HideInInspector] public int roomStateAspectMode = -1;
        [HideInInspector] public int roomStateAmbilightPreset = -1;
        [HideInInspector] public int roomStateItemCount = 0;
        [HideInInspector] public int[] roomStateItemSlots = new int[0];
        [HideInInspector] public int[] roomStateItemDynSlots = new int[0];
        [HideInInspector] public int[] roomStateItemSeqs = new int[0];
        [HideInInspector] public string[] roomStateItemTitles = new string[0];
        [HideInInspector] public int[] roomStateItemMediaTypes = new int[0];
        [HideInInspector] public int[] roomStateItemPreferredBackends = new int[0];
        [HideInInspector] public bool[] roomStateItemHasThumbnails = new bool[0];
        [HideInInspector] public bool[] roomStateItemHasSubtitles = new bool[0];
        [HideInInspector] public string[] roomStateItemSubmitters = new string[0];
        [HideInInspector] public bool[] roomStateItemPlayNow = new bool[0];
        [HideInInspector] public string[] roomStateItemPinTags = new string[0];
        [HideInInspector] public int[] roomStateItemPitchSemitones = new int[0];
        [HideInInspector] public float[] roomStateItemPlaybackSpeeds = new float[0];
        [HideInInspector] public bool[] roomStateItemVocalReduces = new bool[0];
        [HideInInspector] public int[] roomStateItemVotes = new int[0];

        // Active Room Moderation, Group Control & Kill-Switch State (v2.8.0, Protocol v1)
        [HideInInspector] public int roomModerationSeq = 0;
        [HideInInspector] public string roomModerationPinTag = "";
        [HideInInspector] public bool roomModerationHashMode = true;
        [HideInInspector] public string roomModerationHashSalt = "";
        [HideInInspector] public int roomSpawnProtectionOverride = VRVideoRules.MOD_TOGGLE_INHERIT;
        [HideInInspector] public int roomControlBoothLockOverride = VRVideoRules.MOD_TOGGLE_INHERIT;
        [HideInInspector] public int roomPanicLockdownOverride = VRVideoRules.MOD_TOGGLE_INHERIT;
        [HideInInspector] public int roomGroupControlMode = VRVideoRules.GROUP_CONTROL_INHERIT;
        [HideInInspector] public string[] roomStaffTokens = new string[0];
        [HideInInspector] public string[] roomVipTokens = new string[0];
        [HideInInspector] public string[] roomBlockedUsers = new string[0];
        [HideInInspector] public string[] roomAdminStaffTokens = new string[0];
        [HideInInspector] public int roomBroadcastSeq = 0;
        [HideInInspector] public string roomBroadcastText = "";
        [HideInInspector] public bool roomShutdown = false;
        [HideInInspector] public string roomShutdownReason = "";

        // Additive Audience Reactions (v2.12.0, Protocol v1)
        [HideInInspector] public int roomStateReactionSeq = 0;
        [HideInInspector] public string roomStateReactionPinTag = "";
        [HideInInspector] public string roomStateLastReactionKind = "";

        // Additive Show-Design & Live Program Mixer state (v2.13.0, Protocol v1)
        [HideInInspector] public int roomStateCueSeq = 0;
        [HideInInspector] public string roomStateCuePinTag = "";
        [HideInInspector] public float roomStateFadeSeconds = 1.5f;
        [HideInInspector] public float roomStateLightIntensity = 1.0f;
        [HideInInspector] public float roomStateLightSpeed = 1.0f;
        [HideInInspector] public float roomStateShowBpm = 0f;
        [HideInInspector] public int roomStateFixtureMask = VRVideoRules.FIXTURE_ALL;
        [HideInInspector] public bool roomStateBlackoutActive = false;
        [HideInInspector] public bool roomStateCurtainActive = false;
        [HideInInspector] public float roomStateScreenBrightness = 1.0f;
        [HideInInspector] public bool roomStateAudioDucking = false;
        [HideInInspector] public string roomStateCountdownTitle = "";
        [HideInInspector] public double roomStateCountdownUntilUnix = 0.0;
        [HideInInspector] public int roomStateNextSlot = -1;
        [HideInInspector] public bool roomStateProgramMixerEnabled = false;

        // Additive Spotify-Connect Two-Way Transport state (v2.21.0, Protocol v1)
        [HideInInspector] public int roomStateTransportSeq = 0;
        [HideInInspector] public bool roomStateTransportPaused = false;
        [HideInInspector] public float roomStateTransportPositionSec = 0f;
        [HideInInspector] public double roomStateTransportUpdatedAtUnix = 0.0;
        [HideInInspector] public int roomStateTransportSeekSeq = 0;
        [HideInInspector] public float roomStateTransportVolume = -1f;
        [HideInInspector] public string roomStateTransportPinTag = "";

        // Active track subtitle cues (parsed from /api/v1/subs/{slot}.json, /api/v1/server-lists/subs/{slot}.json, or /api/v1/dyn/subs/{slot}.json)
        [HideInInspector] public string activeSubLang = "";
        [HideInInspector] public int activeSubSlot = -1;
        [HideInInspector] public bool activeSubIsServerList = false;
        [HideInInspector] public bool activeSubIsDynamic = false;
        [HideInInspector] public bool activeSubIsLyrics = false;
        [HideInInspector] public float[] activeSubStarts = new float[0];
        [HideInInspector] public float[] activeSubEnds = new float[0];
        [HideInInspector] public string[] activeSubTexts = new string[0];
        [HideInInspector] public int activeSubCount = 0;

        // ---- Centralized 5.2s VRCStringDownloader Priority Queue ----
        private bool _schedulersInitialized = false;
        private VRCUrl[] _strQueueUrls;
        private int[] _strQueueKinds;
        private int[] _strQueuePrios;
        private int[] _strQueueMeta;
        private bool[] _strQueueIsServerList;
        private bool[] _strQueueIsDynamic;
        private bool[] _strQueueIsV2;
        private int[] _strQueueGens;
        private int _strQueueCount = 0;

        private bool _strInFlight = false;
        private int _strInFlightKind = STR_KIND_NONE;
        private int _strInFlightMeta = -1;
        private bool _strInFlightIsServerList = false;
        private bool _strInFlightIsDynamic = false;
        private bool _strInFlightIsV2 = false;
        private int _strInFlightGen = 0;
        private string _strInFlightUrlStr = "";
        private float _strInFlightStartTime = 0f;
        private float _strLastSendTime = -100f;
        private bool _strPumpScheduled = false;
        private int _lastDispatchedStrKind = STR_KIND_NONE;
        private int _subRequestGen = 0;

        // ---- Centralized 5.2s VRCImageDownloader Queue & Texture Lifetime Management ----
        private VRCImageDownloader _imageDownloader;
        private VRCUrl[] _imgQueueUrls;
        private int[] _imgQueueKinds;
        private int[] _imgQueuePrios;
        private int[] _imgQueueMeta;
        private bool[] _imgQueueIsServerList;
        private int[] _imgQueueGens;
        private int _imgQueueCount = 0;

        private bool _imgInFlight = false;
        private int _imgInFlightKind = IMG_KIND_NONE;
        private int _imgInFlightMeta = -1;
        private bool _imgInFlightIsServerList = false;
        private int _imgInFlightGen = 0;
        private float _imgInFlightStartTime = 0f;
        private float _imgLastSendTime = -100f;
        private bool _imgPumpScheduled = false;
        private bool _imgWatchdogScheduled = false;
        private IVRCImageDownload _inFlightImageDownload;

        private Texture2D _currentCoverTexture;
        private IVRCImageDownload _activeCoverDownload;
        private int _currentCoverSlot = -1;
        private bool _currentCoverIsServerList = false;
        private int _coverRequestGen = 0;

        private Texture2D _currentRoomQrTexture;
        private IVRCImageDownload _activeRoomQrDownload;
        private int _currentRoomQrId = -1;
        private int _desiredRoomQrId = -1;
        private int _qrRequestGen = 0;
        private int _qrRetryCount = 0;
        private bool _qrRetryScheduled = false;
        private int _qrRetryScheduledGen = 0;
        private float _qrLastAttemptTime = -100f;

        private Texture2D _currentIdleBrandingTexture;
        private IVRCImageDownload _activeBrandingDownload;
        private string _loadedBrandingVersion = "";
        private string _pendingBrandingVersion = "";
        private int _brandingRequestGen = 0;
        private float _lastConfigParsedTime = -999.0f;
        private float _lastRoomStateParsedTime = -999.0f;
        private bool _roomMetaRevsSeen = false;
        private bool _configHeartbeatScheduled = false;

        // ---- API v2 Dual-Bucket Stream & GPU Readback State (v3.0.0) ----
        private bool _v2StreamConfirmed = false;
        private bool _v2StringFallbackToV1 = false;
        private int _v2StringErrorStreak = 0;
        private bool _v2ImageStreamDisabled = false;
        private int _v2ImageErrorStreak = 0;
        private int _v2ImageRequestGen = 0;
        private IVRCImageDownload _pendingV2ImageDownload;
        private bool _v2ReadbackInFlight = false;
        private int _v2ReadbackRoomId = -1;
        private int _v2ReadbackPixelCount = 0;
        private float _v2ReadbackStartTime = 0f;
        private Color32[] _v2Pixels16;
        private Color32[] _v2Pixels64;
        private Color32[] _v2Pixels128;
        private Color32[] _v2PixelsOther;
        private byte[] _v2RgbBytes;
        private char[] _v2Utf8Chars;

        private void Start()
        {
            EnsureSchedulersInitialized();
            remoteAudioExtensions = VRVideoRules.GetDefaultAudioExtensions();
            domainOverrideKeys = new string[0];
            domainOverrideBackends = new int[0];

            if (enableRemoteService)
            {
                if (bootstrapUrl != null && !string.IsNullOrEmpty(bootstrapUrl.Get()))
                {
                    FetchBootstrap();
                }
                else
                {
                    FetchConfig();
                    FetchCatalog();
                    FetchServerListIndex();
                }
                ScheduleNextRefresh();
                ScheduleNextConfigHeartbeat();
            }
        }

        private void OnDestroy()
        {
            _currentCoverTexture = null;
            _currentRoomQrTexture = null;
            _currentIdleBrandingTexture = null;

            if (_activeCoverDownload != null)
            {
                _activeCoverDownload.Dispose();
                _activeCoverDownload = null;
            }
            if (_activeRoomQrDownload != null)
            {
                _activeRoomQrDownload.Dispose();
                _activeRoomQrDownload = null;
            }
            if (_activeBrandingDownload != null)
            {
                _activeBrandingDownload.Dispose();
                _activeBrandingDownload = null;
            }
            if (_inFlightImageDownload != null)
            {
                _inFlightImageDownload.Dispose();
                _inFlightImageDownload = null;
            }
            if (_pendingV2ImageDownload != null)
            {
                _pendingV2ImageDownload.Dispose();
                _pendingV2ImageDownload = null;
            }
            if (_imageDownloader != null)
            {
                _imageDownloader.Dispose();
                _imageDownloader = null;
            }
        }

        private void EnsureSchedulersInitialized()
        {
            if (_schedulersInitialized) return;
            _schedulersInitialized = true;

            _strQueueUrls = new VRCUrl[STRING_QUEUE_CAPACITY];
            _strQueueKinds = new int[STRING_QUEUE_CAPACITY];
            _strQueuePrios = new int[STRING_QUEUE_CAPACITY];
            _strQueueMeta = new int[STRING_QUEUE_CAPACITY];
            _strQueueIsServerList = new bool[STRING_QUEUE_CAPACITY];
            _strQueueIsDynamic = new bool[STRING_QUEUE_CAPACITY];
            _strQueueIsV2 = new bool[STRING_QUEUE_CAPACITY];
            _strQueueGens = new int[STRING_QUEUE_CAPACITY];

            _imgQueueUrls = new VRCUrl[IMAGE_QUEUE_CAPACITY];
            _imgQueueKinds = new int[IMAGE_QUEUE_CAPACITY];
            _imgQueuePrios = new int[IMAGE_QUEUE_CAPACITY];
            _imgQueueMeta = new int[IMAGE_QUEUE_CAPACITY];
            _imgQueueIsServerList = new bool[IMAGE_QUEUE_CAPACITY];
            _imgQueueGens = new int[IMAGE_QUEUE_CAPACITY];
        }

        private void EnsureImageDownloader()
        {
            EnsureSchedulersInitialized();
            if (_imageDownloader == null)
            {
                _imageDownloader = new VRCImageDownloader();
            }
        }

        // ---- Platform & Slot Accessors ----

        public int GetCurrentPlatformId()
        {
#if UNITY_ANDROID
            return VRVideoRules.PLATFORM_ANDROID;
#elif UNITY_IOS
            return VRVideoRules.PLATFORM_IOS;
#else
            return VRVideoRules.PLATFORM_PC;
#endif
        }

        public int GetPlatformDefaultBackend()
        {
#if UNITY_ANDROID
            return remoteAndroidBackend;
#elif UNITY_IOS
            return remoteIosBackend;
#else
            return remotePcBackend;
#endif
        }

        public VRCUrl GetSlotUrl(int slotIndex)
        {
            if (slotIndex < 0 || slotIndex >= VRVideoRules.MAX_SLOTS)
            {
                return VRCUrl.Empty;
            }

            VRCUrl[] activePool = GetActiveSlotPool();
            if (activePool == null || slotIndex >= activePool.Length)
            {
                return VRCUrl.Empty;
            }

            return activePool[slotIndex] != null ? activePool[slotIndex] : VRCUrl.Empty;
        }

        private VRCUrl[] GetActiveSlotPool()
        {
#if UNITY_ANDROID
            if (androidSlotUrls != null && androidSlotUrls.Length > 0) return androidSlotUrls;
            return pcSlotUrls;
#elif UNITY_IOS
            if (iosSlotUrls != null && iosSlotUrls.Length > 0) return iosSlotUrls;
            return pcSlotUrls;
#else
            return pcSlotUrls;
#endif
        }

        public int FindTrackIndexBySlot(int slotIndex)
        {
            for (int i = 0; i < trackCount; i++)
            {
                if (trackSlots[i] == slotIndex)
                {
                    return i;
                }
            }
            return -1;
        }

        public int FindSlotBySourceUrl(string rawUrl)
        {
            return VRVideoRules.FindMatchingSlot(rawUrl, trackSourceUrls, trackSlots, trackCount);
        }

        public int FindServerListSlotBySourceUrl(string rawUrl)
        {
            if (string.IsNullOrEmpty(rawUrl) || pageItemCount <= 0) return -1;
            string targetKey = VRVideoRules.NormalizeUrlForMatch(rawUrl);
            if (string.IsNullOrEmpty(targetKey)) return -1;
            for (int i = 0; i < pageItemCount && i < pageItemSourceUrls.Length && i < pageItemSlots.Length; i++)
            {
                if (!string.IsNullOrEmpty(pageItemSourceUrls[i]) &&
                    VRVideoRules.NormalizeUrlForMatch(pageItemSourceUrls[i]) == targetKey)
                {
                    return pageItemSlots[i];
                }
            }
            return -1;
        }

        public VRCUrl GetServerListSlotUrl(int slotIndex)
        {
            if (slotIndex < 0 || slotIndex >= VRVideoRules.MAX_SERVER_LIST_SLOTS)
            {
                return VRCUrl.Empty;
            }
            VRCUrl[] activePool = GetActiveServerListSlotPool();
            if (activePool == null || slotIndex >= activePool.Length)
            {
                return VRCUrl.Empty;
            }
            return activePool[slotIndex] != null ? activePool[slotIndex] : VRCUrl.Empty;
        }

        private VRCUrl[] GetActiveServerListSlotPool()
        {
#if UNITY_ANDROID
            if (serverListAndroidSlots != null && serverListAndroidSlots.Length > 0) return serverListAndroidSlots;
            return serverListPcSlots;
#elif UNITY_IOS
            if (serverListIosSlots != null && serverListIosSlots.Length > 0) return serverListIosSlots;
            return serverListPcSlots;
#else
            return serverListPcSlots;
#endif
        }

        public bool HasBakedServerListSlots()
        {
            VRCUrl[] pool = GetActiveServerListSlotPool();
            return enableRemoteService && pool != null && pool.Length > 0;
        }

        public VRCUrl GetRoomSlotUrl(int roomId, int roomSlot)
        {
            if (roomId < 0 || roomId >= VRVideoRules.MAX_ROOMS) return VRCUrl.Empty;
            if (roomSlot < 0 || roomSlot >= VRVideoRules.MAX_ROOM_SLOTS) return VRCUrl.Empty;

            VRCUrl[] activePool = GetActiveRoomSlotPool();
            int flatIdx = roomId * VRVideoRules.MAX_ROOM_SLOTS + roomSlot;
            if (activePool == null || flatIdx < 0 || flatIdx >= activePool.Length)
            {
                return VRCUrl.Empty;
            }
            return activePool[flatIdx] != null ? activePool[flatIdx] : VRCUrl.Empty;
        }

        private VRCUrl[] GetActiveRoomSlotPool()
        {
#if UNITY_ANDROID
            if (roomAndroidSlots != null && roomAndroidSlots.Length > 0) return roomAndroidSlots;
            return roomPcSlots;
#elif UNITY_IOS
            if (roomIosSlots != null && roomIosSlots.Length > 0) return roomIosSlots;
            return roomPcSlots;
#else
            return roomPcSlots;
#endif
        }

        private VRCUrl[] GetActiveDynamicSlotPool()
        {
#if UNITY_ANDROID
            if (dynamicAndroidSlots != null && dynamicAndroidSlots.Length > 0) return dynamicAndroidSlots;
            return dynamicPcSlots;
#elif UNITY_IOS
            if (dynamicIosSlots != null && dynamicIosSlots.Length > 0) return dynamicIosSlots;
            return dynamicPcSlots;
#else
            return dynamicPcSlots;
#endif
        }

        public bool HasBakedDynamicSlots()
        {
            if (!enableRemoteService) return false;
            VRCUrl[] activePool = GetActiveDynamicSlotPool();
            return activePool != null &&
                   activePool.Length > 0 &&
                   activePool[0] != null &&
                   !string.IsNullOrEmpty(activePool[0].Get());
        }

        public VRCUrl GetDynamicSlotUrl(int dynSlot)
        {
            if (dynSlot < 0 || dynSlot >= VRVideoRules.MAX_DYNAMIC_SLOTS) return VRCUrl.Empty;
            VRCUrl[] activePool = GetActiveDynamicSlotPool();
            if (activePool == null || dynSlot >= activePool.Length)
            {
                return VRCUrl.Empty;
            }
            return activePool[dynSlot] != null ? activePool[dynSlot] : VRCUrl.Empty;
        }

        public bool HasBakedRoomSlots()
        {
            if (!enableRemoteService) return false;
            if (roomStateUrls == null || roomStateUrls.Length == 0) return false;
            if (HasBakedDynamicSlots()) return true;
            VRCUrl[] pool = GetActiveRoomSlotPool();
            return pool != null && pool.Length > 0;
        }

        public string GetRoomPortalUrlDisplay(int roomId)
        {
            if (roomId < 0 || roomId >= VRVideoRules.MAX_ROOMS) return "";
            string host = GetFallbackHostDisplay();
            if (string.IsNullOrEmpty(host)) return "";
            return "https://" + host + "/r/" + (roomId + 1).ToString();
        }

        public int FindPageItemIndexBySlot(int slotIndex)
        {
            return VRVideoRules.FindServerListItemIndexBySlot(pageItemSlots, pageItemCount, slotIndex);
        }

        public bool HasBakedSlots()
        {
            VRCUrl[] activePool = GetActiveSlotPool();
            return enableRemoteService && activePool != null && activePool.Length > 0;
        }

        public string GetFallbackHostDisplay()
        {
            if (!string.IsNullOrEmpty(fallbackHelperHost))
            {
                return fallbackHelperHost;
            }
            if (configUrl != null && !string.IsNullOrEmpty(configUrl.Get()))
            {
                return VRVideoRules.ExtractHost(configUrl.Get());
            }
            return "";
        }

        // ---- Track Metadata Accessors (Chapters, Skip Segments, Thumbnails, Subtitles) ----

        public bool HasThumbnailForSlot(int slot, bool isServerList)
        {
            if (!enableRemoteService || slot < 0) return false;
            VRCUrl[] pool = isServerList ? serverListThumbnailSlotUrls : thumbnailSlotUrls;
            if (pool == null || slot >= pool.Length || pool[slot] == null || string.IsNullOrEmpty(pool[slot].Get()))
            {
                return false;
            }

            if (isServerList)
            {
                int pageIdx = FindPageItemIndexBySlot(slot);
                if (pageIdx >= 0 && pageItemHasThumbnails != null && pageIdx < pageItemHasThumbnails.Length)
                {
                    return pageItemHasThumbnails[pageIdx];
                }
                return true;
            }

            int trackIdx = FindTrackIndexBySlot(slot);
            if (trackIdx >= 0 && trackHasThumbnails != null && trackIdx < trackHasThumbnails.Length)
            {
                return trackHasThumbnails[trackIdx];
            }
            return true;
        }

        public bool HasSubtitlesForSlot(int slot, bool isServerList)
        {
            if (!enableRemoteService || !remoteSubtitlesEnabled || slot < 0) return false;
            VRCUrl[] pool = isServerList ? serverListSubtitleSlotUrls : subtitleSlotUrls;
            if (pool == null || slot >= pool.Length || pool[slot] == null || string.IsNullOrEmpty(pool[slot].Get()))
            {
                return false;
            }

            if (isServerList)
            {
                int pageIdx = FindPageItemIndexBySlot(slot);
                if (pageIdx >= 0 && pageItemHasSubtitles != null && pageIdx < pageItemHasSubtitles.Length)
                {
                    return pageItemHasSubtitles[pageIdx];
                }
                return true;
            }

            int trackIdx = FindTrackIndexBySlot(slot);
            if (trackIdx >= 0 && trackHasSubtitles != null && trackIdx < trackHasSubtitles.Length)
            {
                return trackHasSubtitles[trackIdx];
            }
            return true;
        }

        public int GetTrackChapterCount(int trackIdx)
        {
            if (trackIdx < 0 || trackIdx >= trackCount || trackChapterCounts == null || trackIdx >= trackChapterCounts.Length)
            {
                return 0;
            }
            return trackChapterCounts[trackIdx];
        }

        public float[] GetTrackChapterTimes(int trackIdx)
        {
            int count = GetTrackChapterCount(trackIdx);
            if (count <= 0 || trackChapterOffsets == null || allChapterTimes == null) return new float[0];
            int offset = trackChapterOffsets[trackIdx];
            if (offset < 0 || offset + count > allChapterTimes.Length) return new float[0];

            float[] result = new float[count];
            for (int i = 0; i < count; i++)
            {
                result[i] = allChapterTimes[offset + i];
            }
            return result;
        }

        public string[] GetTrackChapterTitles(int trackIdx)
        {
            int count = GetTrackChapterCount(trackIdx);
            if (count <= 0 || trackChapterOffsets == null || allChapterTitles == null) return new string[0];
            int offset = trackChapterOffsets[trackIdx];
            if (offset < 0 || offset + count > allChapterTitles.Length) return new string[0];

            string[] result = new string[count];
            for (int i = 0; i < count; i++)
            {
                result[i] = allChapterTitles[offset + i];
            }
            return result;
        }

        public int GetTrackSkipCount(int trackIdx)
        {
            if (trackIdx < 0 || trackIdx >= trackCount || trackSkipCounts == null || trackIdx >= trackSkipCounts.Length)
            {
                return 0;
            }
            return trackSkipCounts[trackIdx];
        }

        public float[] GetTrackSkipStarts(int trackIdx)
        {
            int count = GetTrackSkipCount(trackIdx);
            if (count <= 0 || trackSkipOffsets == null || allSkipStarts == null) return new float[0];
            int offset = trackSkipOffsets[trackIdx];
            if (offset < 0 || offset + count > allSkipStarts.Length) return new float[0];

            float[] result = new float[count];
            for (int i = 0; i < count; i++)
            {
                result[i] = allSkipStarts[offset + i];
            }
            return result;
        }

        public float[] GetTrackSkipEnds(int trackIdx)
        {
            int count = GetTrackSkipCount(trackIdx);
            if (count <= 0 || trackSkipOffsets == null || allSkipEnds == null) return new float[0];
            int offset = trackSkipOffsets[trackIdx];
            if (offset < 0 || offset + count > allSkipEnds.Length) return new float[0];

            float[] result = new float[count];
            for (int i = 0; i < count; i++)
            {
                result[i] = allSkipEnds[offset + i];
            }
            return result;
        }

        // ---- Public String-Download Request APIs (Routed Through 5.1s Priority Queue) ----

        public void FetchBootstrap()
        {
            if (!enableRemoteService || bootstrapUrl == null || string.IsNullOrEmpty(bootstrapUrl.Get()))
            {
                FetchConfig();
                FetchCatalog();
                FetchServerListIndex();
                return;
            }
            EnqueueStringRequest(bootstrapUrl, STR_KIND_BOOTSTRAP, STR_PRIO_BOOTSTRAP, 0, false, 0, true);
        }

        public void FetchConfig()
        {
            if (!enableRemoteService || configUrl == null || string.IsNullOrEmpty(configUrl.Get()))
            {
                return;
            }
            int prio = remoteConfigLoaded ? STR_PRIO_BACKGROUND : STR_PRIO_BOOTSTRAP;
            EnqueueStringRequest(configUrl, STR_KIND_CONFIG, prio, 0, false, 0, false);
        }

        public void FetchCatalog()
        {
            if (!enableRemoteService || catalogUrl == null || string.IsNullOrEmpty(catalogUrl.Get()))
            {
                return;
            }
            int prio = remoteCatalogLoaded ? STR_PRIO_BACKGROUND : STR_PRIO_BOOTSTRAP;
            EnqueueStringRequest(catalogUrl, STR_KIND_CATALOG, prio, 0, false, 0, false);
        }

        public void FetchServerListIndex()
        {
            if (!enableRemoteService || serverListIndexUrl == null || string.IsNullOrEmpty(serverListIndexUrl.Get()))
            {
                return;
            }
            int prio = serverListIndexLoaded ? STR_PRIO_BACKGROUND : STR_PRIO_BOOTSTRAP;
            EnqueueStringRequest(serverListIndexUrl, STR_KIND_SL_INDEX, prio, 0, false, 0, false);
        }

        public void FetchServerListSearchIndex()
        {
            if (!enableRemoteService || serverListSearchIndexUrl == null || string.IsNullOrEmpty(serverListSearchIndexUrl.Get()))
            {
                return;
            }
            EnqueueStringRequest(serverListSearchIndexUrl, STR_KIND_SL_SEARCH_INDEX, STR_PRIO_BACKGROUND, 0, false, 0, false);
        }

        public void FetchServerListSearchIndexInteractive()
        {
            if (!enableRemoteService || serverListSearchIndexUrl == null || string.IsNullOrEmpty(serverListSearchIndexUrl.Get()))
            {
                return;
            }
            EnqueueStringRequest(serverListSearchIndexUrl, STR_KIND_SL_SEARCH_INDEX, STR_PRIO_INTERACTIVE, 0, false, 0, true);
        }

        public void FetchServerListPage(int pageIndex)
        {
            FetchServerListPageWithPriority(pageIndex, STR_PRIO_INTERACTIVE);
        }

        private void FetchServerListPageWithPriority(int pageIndex, int prio)
        {
            if (!enableRemoteService || serverListPageUrls == null) return;
            if (pageIndex < 0 || pageIndex >= serverListPageUrls.Length) return;
            VRCUrl pageUrl = serverListPageUrls[pageIndex];
            if (pageUrl == null || string.IsNullOrEmpty(pageUrl.Get())) return;

            requestedServerListPage = pageIndex;
            isLoadingServerListPage = true;
            EnqueueStringRequest(pageUrl, STR_KIND_SL_PAGE, prio, pageIndex, false, 0, true);
        }

        public bool HasDynamicSubtitlesForSlot(int dynSlot)
        {
            if (!enableRemoteService || !remoteSubtitlesEnabled) return false;
            if (dynSlot < 0 || dynSlot >= VRVideoRules.MAX_DYNAMIC_SLOTS) return false;
            if (dynamicSubtitleSlotUrls == null || dynSlot >= dynamicSubtitleSlotUrls.Length) return false;
            return dynamicSubtitleSlotUrls[dynSlot] != null && !string.IsNullOrEmpty(dynamicSubtitleSlotUrls[dynSlot].Get());
        }

        public void RequestDynamicSubtitles(int dynSlot)
        {
            if (!HasDynamicSubtitlesForSlot(dynSlot))
            {
                ClearActiveSubtitles();
                return;
            }

            if (activeSubCount > 0 && activeSubSlot == dynSlot && activeSubIsDynamic)
            {
                if (core != null) core.HandleRemoteSubtitlesUpdated();
                return;
            }

            _subRequestGen++;
            EnqueueStringRequestInternal(
                dynamicSubtitleSlotUrls[dynSlot],
                STR_KIND_SUBTITLES,
                STR_PRIO_PLAYBACK,
                dynSlot,
                false,
                true,
                _subRequestGen,
                true);
        }

        public void RequestSubtitlesForSlot(int slot, bool isServerList)
        {
            if (!enableRemoteService || !remoteSubtitlesEnabled || slot < 0)
            {
                ClearActiveSubtitles();
                return;
            }

            VRCUrl[] pool = isServerList ? serverListSubtitleSlotUrls : subtitleSlotUrls;
            if (pool == null || slot >= pool.Length || pool[slot] == null || string.IsNullOrEmpty(pool[slot].Get()))
            {
                ClearActiveSubtitles();
                return;
            }

            if (activeSubCount > 0 && activeSubSlot == slot && activeSubIsServerList == isServerList && !activeSubIsDynamic)
            {
                if (core != null) core.HandleRemoteSubtitlesUpdated();
                return;
            }

            _subRequestGen++;
            EnqueueStringRequestInternal(pool[slot], STR_KIND_SUBTITLES, STR_PRIO_PLAYBACK, slot, isServerList, false, _subRequestGen, true);
        }

        public void ClearActiveSubtitles()
        {
            _subRequestGen++;
            RemoveQueuedStringKind(STR_KIND_SUBTITLES);

            bool hadSubs = activeSubCount > 0 || activeSubSlot >= 0 || !string.IsNullOrEmpty(activeSubLang) || activeSubIsLyrics;
            activeSubLang = "";
            activeSubSlot = -1;
            activeSubIsServerList = false;
            activeSubIsDynamic = false;
            activeSubIsLyrics = false;
            activeSubStarts = new float[0];
            activeSubEnds = new float[0];
            activeSubTexts = new string[0];
            activeSubCount = 0;

            if (hadSubs && core != null)
            {
                core.HandleRemoteSubtitlesUpdated();
            }
        }

        public bool HasBakedV2StreamUrls()
        {
            return enableRemoteService &&
                roomV2StreamJsonUrls != null &&
                roomV2StreamJsonUrls.Length > 0 &&
                roomV2StreamJsonUrls[0] != null &&
                !string.IsNullOrEmpty(roomV2StreamJsonUrls[0].Get());
        }

        public bool HasBakedV2ImageStreamUrls()
        {
            return enableRemoteService &&
                roomV2StreamPngUrls != null &&
                roomV2StreamPngUrls.Length > 0 &&
                roomV2StreamPngUrls[0] != null &&
                !string.IsNullOrEmpty(roomV2StreamPngUrls[0].Get());
        }

        public bool IsV2StreamActive()
        {
            return HasBakedV2StreamUrls() && !_v2StringFallbackToV1;
        }

        public bool IsV2ImageStreamEnabled()
        {
            return IsV2StreamActive() && HasBakedV2ImageStreamUrls() && !_v2ImageStreamDisabled;
        }

        public bool IsV2ImageStreamDisabled()
        {
            return _v2ImageStreamDisabled;
        }

        public bool HasHigherPriorityImagePending()
        {
            if (_imgInFlight && _imgInFlightKind != IMG_KIND_NONE && _imgInFlightKind != IMG_KIND_V2_STREAM)
            {
                return true;
            }
            if (_schedulersInitialized && _imgQueueKinds != null)
            {
                for (int i = 0; i < _imgQueueCount; i++)
                {
                    if (_imgQueueKinds[i] != IMG_KIND_NONE && _imgQueueKinds[i] != IMG_KIND_V2_STREAM)
                    {
                        return true;
                    }
                }
            }
            return false;
        }

        public bool IsStringSchedulerBusyOrCoolingDown()
        {
            if (_strInFlight || _strQueueCount > 0)
            {
                return true;
            }
            return (Time.realtimeSinceStartup - _strLastSendTime) < STRING_DOWNLOAD_INTERVAL;
        }

        public bool IsImageSchedulerBusyOrCoolingDown()
        {
            if (HasHigherPriorityImagePending())
            {
                return true;
            }
            if (_imgInFlight || _imgQueueCount > 0)
            {
                return true;
            }
            return (Time.realtimeSinceStartup - _imgLastSendTime) < IMAGE_DOWNLOAD_INTERVAL;
        }

        public void RequestRoomState(int roomId)
        {
            if (!enableRemoteService || roomId < 0 || roomId >= VRVideoRules.MAX_ROOMS) return;

            if (IsV2StreamActive() &&
                roomV2StreamJsonUrls != null &&
                roomId < roomV2StreamJsonUrls.Length &&
                roomV2StreamJsonUrls[roomId] != null &&
                !string.IsNullOrEmpty(roomV2StreamJsonUrls[roomId].Get()))
            {
                EnqueueStringRequestInternal(
                    roomV2StreamJsonUrls[roomId],
                    STR_KIND_ROOM_STATE,
                    STR_PRIO_INTERACTIVE,
                    roomId,
                    false,
                    false,
                    true,
                    0,
                    true);
                return;
            }

            RequestRoomStateV1Fallback(roomId);
        }

        private void RequestRoomStateV1Fallback(int roomId)
        {
            if (!enableRemoteService || roomId < 0 || roomId >= VRVideoRules.MAX_ROOMS) return;
            if (roomStateUrls == null || roomId >= roomStateUrls.Length) return;
            VRCUrl stateUrl = roomStateUrls[roomId];
            if (stateUrl == null || string.IsNullOrEmpty(stateUrl.Get())) return;

            EnqueueStringRequestInternal(
                stateUrl,
                STR_KIND_ROOM_STATE,
                STR_PRIO_INTERACTIVE,
                roomId,
                false,
                false,
                false,
                0,
                true);
        }

        public void RequestRoomV2ImageStream(int roomId)
        {
            if (!IsV2ImageStreamEnabled()) return;
            if (roomId < 0 || roomId >= VRVideoRules.MAX_ROOMS) return;
            if (roomV2StreamPngUrls == null || roomId >= roomV2StreamPngUrls.Length) return;
            VRCUrl pngUrl = roomV2StreamPngUrls[roomId];
            if (pngUrl == null || string.IsNullOrEmpty(pngUrl.Get())) return;

            // Strict zero-starvation yield: Channel B (a.png) NEVER competes with QR, Branding, or Cover
            if (HasHigherPriorityImagePending()) return;

            if (_v2ReadbackInFlight)
            {
                if ((Time.realtimeSinceStartup - _v2ReadbackStartTime) < 10.0f)
                {
                    return;
                }
                if (_pendingV2ImageDownload != null)
                {
                    _pendingV2ImageDownload.Dispose();
                    _pendingV2ImageDownload = null;
                }
                _v2ReadbackInFlight = false;
                _v2ReadbackPixelCount = 0;
                RecordV2ImageStreamFailure();
                if (_v2ImageStreamDisabled) return;
            }

            _v2ImageRequestGen++;
            EnqueueImageRequest(pngUrl, IMG_KIND_V2_STREAM, IMG_PRIO_V2_STREAM, roomId, false, _v2ImageRequestGen);
        }

        public void ApplyRelayedV2Payload(int roomId, int rev, string json)
        {
            if (!enableRemoteService || core == null || string.IsNullOrEmpty(json)) return;
            if (roomId < 0 || roomId >= VRVideoRules.MAX_ROOMS) return;
            if (core.GetRemoteRoom() != roomId) return;
            if (!Networking.IsOwner(core.gameObject)) return;

            // Fast drop strictly older revisions before JSON parsing
            if (roomStateId == roomId && roomStateRevision >= 0 && rev >= 0 && rev < roomStateRevision)
            {
                return;
            }

            ParseV2CompactRoomStateJson(json, roomId);
        }

        public void ClearRoomState()
        {
            _v2ImageRequestGen++;
            RemoveQueuedImageKind(IMG_KIND_V2_STREAM);
            roomStateId = -1;
            roomStateRevision = -1;
            roomStatePinProtected = false;
            roomStateWorldConnected = false;
            roomStateLabel = "";
            roomStateHostOnlyControl = false;
            roomStateEventSyncEnabled = false;
            roomStateUpvoteQueueEnabled = false;
            roomStateEventStartedAtUnix = 0.0;
            roomStateServerNowUnix = 0.0;
            roomStatePollLocalTime = 0f;
            roomStateBrandingMode = VRVideoRules.BRANDING_GLOBAL;
            roomStateBrandingVersion = "";
            roomStateBrandingSeq = 0;
            roomStateBrandingPinTag = "";
            roomStateBrandingLayout = VRVideoRules.BRANDING_LAYOUT_SINGLE;
            roomStateVenueMode = VRVideoRules.VENUE_MODE_DEFAULT;
            roomStateBrandColorA = "";
            roomStateBrandColorB = "";
            roomStateBrandColorSurface = "";
            roomStateBrandingFxPacked = VRVideoRules.BRANDING_FX_DEFAULT;
            roomStateBrandingExtrasPacked = VRVideoRules.BRANDING_EXTRAS_DEFAULT;
            roomStateBrandDropSeq = 0;
            roomStateEventTitle = "";
            roomStateEventTicker = "";
            roomStateDisplaySeq = 0;
            roomStateDisplayPinTag = "";
            roomStateVisualizerMode = -1;
            roomStateLightshowPreset = -1;
            roomStateStereoMode = -1;
            roomStateAspectMode = -1;
            roomStateAmbilightPreset = -1;
            roomStateItemCount = 0;
            roomStateItemSlots = new int[0];
            roomStateItemDynSlots = new int[0];
            roomStateItemSeqs = new int[0];
            roomStateItemTitles = new string[0];
            roomStateItemMediaTypes = new int[0];
            roomStateItemPreferredBackends = new int[0];
            roomStateItemHasThumbnails = new bool[0];
            roomStateItemHasSubtitles = new bool[0];
            roomStateItemSubmitters = new string[0];
            roomStateItemPlayNow = new bool[0];
            roomStateItemPinTags = new string[0];
            roomStateItemPitchSemitones = new int[0];
            roomStateItemPlaybackSpeeds = new float[0];
            roomStateItemVocalReduces = new bool[0];
            roomStateItemVotes = new int[0];
            roomModerationSeq = 0;
            roomModerationPinTag = "";
            roomModerationHashMode = true;
            roomModerationHashSalt = "";
            roomSpawnProtectionOverride = VRVideoRules.MOD_TOGGLE_INHERIT;
            roomControlBoothLockOverride = VRVideoRules.MOD_TOGGLE_INHERIT;
            roomPanicLockdownOverride = VRVideoRules.MOD_TOGGLE_INHERIT;
            roomGroupControlMode = VRVideoRules.GROUP_CONTROL_INHERIT;
            roomStaffTokens = new string[0];
            roomVipTokens = new string[0];
            roomBlockedUsers = new string[0];
            roomAdminStaffTokens = new string[0];
            roomBroadcastSeq = 0;
            roomBroadcastText = "";
            roomShutdown = false;
            roomShutdownReason = "";
            roomStateReactionSeq = 0;
            roomStateReactionPinTag = "";
            roomStateLastReactionKind = "";
            roomStateCueSeq = 0;
            roomStateCuePinTag = "";
            roomStateFadeSeconds = 1.5f;
            roomStateLightIntensity = 1.0f;
            roomStateLightSpeed = 1.0f;
            roomStateShowBpm = 0f;
            roomStateFixtureMask = VRVideoRules.FIXTURE_ALL;
            roomStateBlackoutActive = false;
            roomStateCurtainActive = false;
            roomStateScreenBrightness = 1.0f;
            roomStateAudioDucking = false;
            roomStateCountdownTitle = "";
            roomStateCountdownUntilUnix = 0.0;
            roomStateNextSlot = -1;
            roomStateProgramMixerEnabled = false;
            roomStateTransportSeq = 0;
            roomStateTransportPaused = false;
            roomStateTransportPositionSec = 0f;
            roomStateTransportUpdatedAtUnix = 0.0;
            roomStateTransportSeekSeq = 0;
            roomStateTransportVolume = -1f;
            roomStateTransportPinTag = "";
        }

        // ---- Show-Design & Mixer Getters (v2.13.0) ----

        public int GetRoomCueSeq() { return roomStateCueSeq; }
        public float GetRoomFadeSeconds() { return roomStateFadeSeconds; }
        public float GetRoomLightIntensity() { return roomStateLightIntensity; }
        public float GetRoomLightSpeed() { return roomStateLightSpeed; }
        public float GetRoomShowBpm() { return roomStateShowBpm; }
        public int GetRoomFixtureMask() { return roomStateFixtureMask; }
        public bool IsRoomBlackoutActive() { return roomStateBlackoutActive; }
        public bool IsRoomCurtainActive() { return roomStateCurtainActive; }
        public float GetRoomScreenBrightness() { return roomStateScreenBrightness; }
        public bool IsRoomAudioDucking() { return roomStateAudioDucking; }
        public string GetRoomCountdownTitle() { return roomStateCountdownTitle; }
        public double GetRoomCountdownUntilUnix() { return roomStateCountdownUntilUnix; }
        public int GetRoomNextSlot() { return roomStateNextSlot; }
        public bool IsRoomProgramMixerEnabled() { return roomStateProgramMixerEnabled; }

        // ---- Public Image-Download Request APIs (Routed Through 5.2s Image Queue) ----

        public Texture2D GetCurrentCoverTexture()
        {
            return _currentCoverTexture;
        }

        public Texture2D GetCurrentRoomQrTexture()
        {
            return _currentRoomQrTexture;
        }

        public Texture2D GetCurrentIdleBrandingTexture()
        {
            return _currentIdleBrandingTexture;
        }

        public bool HasBakedRoomBrandingUrls()
        {
            return enableRemoteService &&
                roomBrandingUrls != null &&
                roomBrandingUrls.Length > 0 &&
                roomBrandingUrls[0] != null &&
                !string.IsNullOrEmpty(roomBrandingUrls[0].Get());
        }

        private bool HasPendingBrandingRequest()
        {
            if (_imgInFlight && _imgInFlightKind == IMG_KIND_BRANDING && _imgInFlightGen == _brandingRequestGen)
            {
                return true;
            }
            if (_schedulersInitialized && _imgQueueKinds != null && _imgQueueGens != null)
            {
                for (int i = 0; i < _imgQueueCount; i++)
                {
                    if (_imgQueueKinds[i] == IMG_KIND_BRANDING && _imgQueueGens[i] == _brandingRequestGen)
                    {
                        return true;
                    }
                }
            }
            return false;
        }

        public void RequestIdleBranding()
        {
            if (!enableRemoteService || !remoteHasIdleBranding || idleBrandingUrl == null || string.IsNullOrEmpty(idleBrandingUrl.Get()))
            {
                ClearIdleBrandingTexture();
                return;
            }

            string key = "global:" + remoteIdleBrandingVersion;
            if (_currentIdleBrandingTexture != null && _loadedBrandingVersion == key)
            {
                if (core != null) core.OnRemoteIdleBrandingUpdated(_currentIdleBrandingTexture);
                return;
            }

            if (_pendingBrandingVersion == key && HasPendingBrandingRequest())
            {
                return;
            }

            _brandingRequestGen++;
            _pendingBrandingVersion = key;
            EnqueueImageRequest(idleBrandingUrl, IMG_KIND_BRANDING, IMG_PRIO_BRANDING, -1, false, _brandingRequestGen);
        }

        public void RequestRoomIdleBranding(int roomId, string version)
        {
            if (!enableRemoteService)
            {
                ClearIdleBrandingTexture();
                return;
            }

            if (roomId < 0 || roomId >= VRVideoRules.MAX_ROOMS || string.IsNullOrEmpty(version))
            {
                RequestIdleBranding();
                return;
            }

            if (roomBrandingUrls == null || roomId >= roomBrandingUrls.Length ||
                roomBrandingUrls[roomId] == null || string.IsNullOrEmpty(roomBrandingUrls[roomId].Get()))
            {
                // Older scene without pre-baked roomBrandingUrls falls back cleanly to global branding
                RequestIdleBranding();
                return;
            }

            string key = "room:" + roomId.ToString() + ":" + version;
            if (_currentIdleBrandingTexture != null && _loadedBrandingVersion == key)
            {
                if (core != null) core.OnRemoteIdleBrandingUpdated(_currentIdleBrandingTexture);
                return;
            }

            if (_pendingBrandingVersion == key && HasPendingBrandingRequest())
            {
                return;
            }

            _brandingRequestGen++;
            _pendingBrandingVersion = key;
            EnqueueImageRequest(roomBrandingUrls[roomId], IMG_KIND_BRANDING, IMG_PRIO_BRANDING, roomId, false, _brandingRequestGen);
        }

        public void ClearIdleBrandingTexture()
        {
            _brandingRequestGen++;
            _pendingBrandingVersion = "";
            RemoveQueuedImageKind(IMG_KIND_BRANDING);

            bool hadBranding = _currentIdleBrandingTexture != null || !string.IsNullOrEmpty(_loadedBrandingVersion);
            _currentIdleBrandingTexture = null;
            _loadedBrandingVersion = "";

            if (hadBranding && core != null)
            {
                core.OnRemoteIdleBrandingUpdated(null);
            }

            if (_activeBrandingDownload != null)
            {
                _activeBrandingDownload.Dispose();
                _activeBrandingDownload = null;
            }
        }

        public void RequestCoverForSlot(int slot, bool isServerList)
        {
            if (!enableRemoteService || slot < 0)
            {
                ClearCoverTexture();
                return;
            }

            VRCUrl[] pool = isServerList ? serverListThumbnailSlotUrls : thumbnailSlotUrls;
            if (pool == null || slot >= pool.Length || pool[slot] == null || string.IsNullOrEmpty(pool[slot].Get()))
            {
                ClearCoverTexture();
                return;
            }

            if (_currentCoverTexture != null && _currentCoverSlot == slot && _currentCoverIsServerList == isServerList)
            {
                return;
            }

            _coverRequestGen++;
            EnqueueImageRequest(pool[slot], IMG_KIND_COVER, IMG_PRIO_COVER, slot, isServerList, _coverRequestGen);
        }

        public void ClearCoverTexture()
        {
            _coverRequestGen++;
            RemoveQueuedImageKind(IMG_KIND_COVER);

            bool hadCover = _currentCoverTexture != null || _currentCoverSlot >= 0;
            _currentCoverTexture = null;
            _currentCoverSlot = -1;
            _currentCoverIsServerList = false;

            if (hadCover && core != null)
            {
                core.HandleRemoteCoverUpdated();
            }

            if (_activeCoverDownload != null)
            {
                _activeCoverDownload.Dispose();
                _activeCoverDownload = null;
            }
        }

        private bool HasPendingQrRequest()
        {
            if (_imgInFlight && _imgInFlightKind == IMG_KIND_QR && _imgInFlightGen == _qrRequestGen)
            {
                return true;
            }
            if (_schedulersInitialized && _imgQueueKinds != null && _imgQueueGens != null)
            {
                for (int i = 0; i < _imgQueueCount; i++)
                {
                    if (_imgQueueKinds[i] == IMG_KIND_QR && _imgQueueGens[i] == _qrRequestGen)
                    {
                        return true;
                    }
                }
            }
            return false;
        }

        public void EnsureRoomQrLoaded(int roomId)
        {
            if (!enableRemoteService || roomId < 0 || roomId >= VRVideoRules.MAX_ROOMS) return;
            if (_currentRoomQrTexture != null && _currentRoomQrId == roomId) return;
            if (_desiredRoomQrId == roomId && HasPendingQrRequest()) return;
            RequestRoomQr(roomId);
        }

        public void RequestRoomQr(int roomId)
        {
            if (!enableRemoteService || roomId < 0 || roomId >= VRVideoRules.MAX_ROOMS)
            {
                ClearRoomQrTexture();
                return;
            }

            if (roomQrUrls == null || roomId >= roomQrUrls.Length || roomQrUrls[roomId] == null || string.IsNullOrEmpty(roomQrUrls[roomId].Get()))
            {
                ClearRoomQrTexture();
                return;
            }

            if (_currentRoomQrTexture != null && _currentRoomQrId == roomId)
            {
                _desiredRoomQrId = roomId;
                _qrRetryCount = 0;
                _qrRetryScheduled = false;
                _qrRetryScheduledGen = 0;
                if (core != null) core.HandleRemoteRoomQrUpdated();
                return;
            }

            if (_desiredRoomQrId == roomId && HasPendingQrRequest())
            {
                return;
            }

            bool switchedRoom = (_desiredRoomQrId != roomId);
            if (switchedRoom)
            {
                _qrRetryCount = 0;
                _qrRetryScheduled = false;
                _qrRetryScheduledGen = 0;
            }

            if (_currentRoomQrId >= 0 && _currentRoomQrId != roomId)
            {
                _currentRoomQrTexture = null;
                _currentRoomQrId = -1;
                if (_activeRoomQrDownload != null)
                {
                    _activeRoomQrDownload.Dispose();
                    _activeRoomQrDownload = null;
                }
                if (core != null) core.HandleRemoteRoomQrUpdated();
            }

            _desiredRoomQrId = roomId;
            _qrRequestGen++;
            _qrLastAttemptTime = Time.realtimeSinceStartup;
            EnqueueImageRequest(roomQrUrls[roomId], IMG_KIND_QR, IMG_PRIO_QR, roomId, false, _qrRequestGen);
        }

        public void ClearRoomQrTexture()
        {
            _desiredRoomQrId = -1;
            _qrRetryCount = 0;
            _qrRetryScheduled = false;
            _qrRetryScheduledGen = 0;
            _qrRequestGen++;
            RemoveQueuedImageKind(IMG_KIND_QR);

            bool hadQr = _currentRoomQrTexture != null || _currentRoomQrId >= 0;
            _currentRoomQrTexture = null;
            _currentRoomQrId = -1;

            if (hadQr && core != null)
            {
                core.HandleRemoteRoomQrUpdated();
            }

            if (_activeRoomQrDownload != null)
            {
                _activeRoomQrDownload.Dispose();
                _activeRoomQrDownload = null;
            }
        }

        private void ScheduleRoomQrRetry()
        {
            if (!enableRemoteService || _desiredRoomQrId < 0 || _desiredRoomQrId >= VRVideoRules.MAX_ROOMS)
            {
                return;
            }
            if (_currentRoomQrTexture != null && _currentRoomQrId == _desiredRoomQrId)
            {
                return;
            }
            if (_qrRetryScheduled && _qrRetryScheduledGen == _qrRequestGen)
            {
                return;
            }

            _qrRetryScheduled = true;
            _qrRetryScheduledGen = _qrRequestGen;
            float delay = VRVideoRules.ComputeAssetRetryDelaySeconds(_qrRetryCount);
            SendCustomEventDelayedSeconds(nameof(_RetryRoomQrDownload), delay);
        }

        public void _RetryRoomQrDownload()
        {
            _qrRetryScheduled = false;
            if (!enableRemoteService || _desiredRoomQrId < 0 || _desiredRoomQrId >= VRVideoRules.MAX_ROOMS)
            {
                return;
            }
            if (_currentRoomQrTexture != null && _currentRoomQrId == _desiredRoomQrId)
            {
                return;
            }
            if (HasPendingQrRequest())
            {
                return;
            }
            if ((Time.realtimeSinceStartup - _qrLastAttemptTime) < IMAGE_DOWNLOAD_INTERVAL)
            {
                ScheduleRoomQrRetry();
                return;
            }

            int roomId = _desiredRoomQrId;
            if (roomQrUrls == null || roomId >= roomQrUrls.Length || roomQrUrls[roomId] == null || string.IsNullOrEmpty(roomQrUrls[roomId].Get()))
            {
                return;
            }

            _qrRequestGen++;
            _qrLastAttemptTime = Time.realtimeSinceStartup;
            EnqueueImageRequest(roomQrUrls[roomId], IMG_KIND_QR, IMG_PRIO_QR, roomId, false, _qrRequestGen);
        }

        // ---- Periodic Refresh ----

        public void _ScheduledRefresh()
        {
            if (!enableRemoteService) return;
            bool hasActiveRoom = core != null && core.GetRemoteRoom() >= 0;
            bool roomStateFresh = _roomMetaRevsSeen &&
                VRVideoRules.ShouldSkipPeriodicMetaPoll(
                    hasActiveRoom,
                    Time.time - _lastRoomStateParsedTime,
                    ROOM_STATE_FRESH_WINDOW_SECONDS);
            if (!roomStateFresh)
            {
                // Enqueued via 5.1s scheduler at Priority 3 so background refreshes never collide
                FetchConfig();
                FetchCatalog();
                FetchServerListIndex();
            }
            ScheduleNextRefresh();
        }

        private void ScheduleNextRefresh()
        {
            float delay = remoteCatalogRefreshSeconds < 30 ? 30f : (float)remoteCatalogRefreshSeconds;
            SendCustomEventDelayedSeconds(nameof(_ScheduledRefresh), delay);
        }

        public void _ScheduledConfigHeartbeat()
        {
            _configHeartbeatScheduled = false;
            if (!enableRemoteService) return;

            VRCPlayerApi localPlayer = Networking.LocalPlayer;
            bool isStandalone = !Utilities.IsValid(localPlayer);
            bool isOwnerPoller = isStandalone || (core != null ? Networking.IsOwner(core.gameObject) : Networking.IsOwner(gameObject));
            bool hasActiveRoom = core != null && core.GetRemoteRoom() >= 0;
            bool roomStateFresh = _roomMetaRevsSeen &&
                VRVideoRules.ShouldSkipPeriodicMetaPoll(
                    hasActiveRoom,
                    Time.time - _lastRoomStateParsedTime,
                    ROOM_STATE_FRESH_WINDOW_SECONDS);
            if (isOwnerPoller && !roomStateFresh && (Time.time - _lastConfigParsedTime) >= 8.0f)
            {
                FetchConfig();
            }
            ScheduleNextConfigHeartbeat();
        }

        private void ScheduleNextConfigHeartbeat()
        {
            if (!enableRemoteService || _configHeartbeatScheduled) return;
            _configHeartbeatScheduled = true;
            bool hasActiveRoom = core != null && core.GetRemoteRoom() >= 0;
            float delay = remoteMaintenanceActive
                ? CONFIG_HEARTBEAT_MAINT_SECONDS
                : (hasActiveRoom ? CONFIG_HEARTBEAT_ACTIVE_ROOM_SECONDS : CONFIG_HEARTBEAT_IDLE_SECONDS);
            SendCustomEventDelayedSeconds(nameof(_ScheduledConfigHeartbeat), delay);
        }

        // ---- Centralized 5.2s String Scheduler Internals ----

        private void EnqueueStringRequest(VRCUrl url, int kind, int prio, int meta, bool isServerList, int gen, bool replaceExistingKind)
        {
            EnqueueStringRequestInternal(url, kind, prio, meta, isServerList, false, false, gen, replaceExistingKind);
        }

        private void EnqueueStringRequestInternal(VRCUrl url, int kind, int prio, int meta, bool isServerList, bool isDynamic, int gen, bool replaceExistingKind)
        {
            EnqueueStringRequestInternal(url, kind, prio, meta, isServerList, isDynamic, false, gen, replaceExistingKind);
        }

        private void EnqueueStringRequestInternal(VRCUrl url, int kind, int prio, int meta, bool isServerList, bool isDynamic, bool isV2, int gen, bool replaceExistingKind)
        {
            EnsureSchedulersInitialized();
            if (url == null || string.IsNullOrEmpty(url.Get())) return;

            for (int i = 0; i < _strQueueCount; i++)
            {
                if (_strQueueKinds[i] == kind)
                {
                    if (replaceExistingKind)
                    {
                        _strQueueUrls[i] = url;
                        _strQueuePrios[i] = prio;
                        _strQueueMeta[i] = meta;
                        _strQueueIsServerList[i] = isServerList;
                        _strQueueIsDynamic[i] = isDynamic;
                        _strQueueIsV2[i] = isV2;
                        _strQueueGens[i] = gen;
                    }
                    else if (prio < _strQueuePrios[i])
                    {
                        _strQueuePrios[i] = prio;
                    }
                    ScheduleStringPump();
                    return;
                }
            }

            if (_strQueueCount >= STRING_QUEUE_CAPACITY)
            {
                // Evict lowest-priority (highest prio number) tail item if incoming has strictly higher priority
                int worstIdx = -1;
                int worstPrio = prio;
                for (int i = 0; i < _strQueueCount; i++)
                {
                    if (_strQueuePrios[i] > worstPrio)
                    {
                        worstPrio = _strQueuePrios[i];
                        worstIdx = i;
                    }
                }
                if (worstIdx < 0)
                {
                    return;
                }
                _strQueueUrls[worstIdx] = url;
                _strQueueKinds[worstIdx] = kind;
                _strQueuePrios[worstIdx] = prio;
                _strQueueMeta[worstIdx] = meta;
                _strQueueIsServerList[worstIdx] = isServerList;
                _strQueueIsDynamic[worstIdx] = isDynamic;
                _strQueueIsV2[worstIdx] = isV2;
                _strQueueGens[worstIdx] = gen;
                ScheduleStringPump();
                return;
            }

            int idx = _strQueueCount;
            _strQueueUrls[idx] = url;
            _strQueueKinds[idx] = kind;
            _strQueuePrios[idx] = prio;
            _strQueueMeta[idx] = meta;
            _strQueueIsServerList[idx] = isServerList;
            _strQueueIsDynamic[idx] = isDynamic;
            _strQueueIsV2[idx] = isV2;
            _strQueueGens[idx] = gen;
            _strQueueCount++;

            ScheduleStringPump();
        }

        private void RemoveQueuedStringKind(int kind)
        {
            if (!_schedulersInitialized || _strQueueCount <= 0) return;
            for (int i = _strQueueCount - 1; i >= 0; i--)
            {
                if (_strQueueKinds[i] == kind)
                {
                    RemoveStringQueueAt(i);
                }
            }
        }

        private void RemoveStringQueueAt(int index)
        {
            if (index < 0 || index >= _strQueueCount) return;
            for (int i = index + 1; i < _strQueueCount; i++)
            {
                _strQueueUrls[i - 1] = _strQueueUrls[i];
                _strQueueKinds[i - 1] = _strQueueKinds[i];
                _strQueuePrios[i - 1] = _strQueuePrios[i];
                _strQueueMeta[i - 1] = _strQueueMeta[i];
                _strQueueIsServerList[i - 1] = _strQueueIsServerList[i];
                _strQueueIsDynamic[i - 1] = _strQueueIsDynamic[i];
                _strQueueIsV2[i - 1] = _strQueueIsV2[i];
                _strQueueGens[i - 1] = _strQueueGens[i];
            }
            _strQueueCount--;
            _strQueueUrls[_strQueueCount] = null;
            _strQueueKinds[_strQueueCount] = STR_KIND_NONE;
            _strQueuePrios[_strQueueCount] = STR_PRIO_BACKGROUND;
            _strQueueMeta[_strQueueCount] = 0;
            _strQueueIsServerList[_strQueueCount] = false;
            _strQueueIsDynamic[_strQueueCount] = false;
            _strQueueIsV2[_strQueueCount] = false;
            _strQueueGens[_strQueueCount] = 0;
        }

        private void ScheduleStringPump()
        {
            if (_strQueueCount <= 0) return;

            float elapsed = Time.realtimeSinceStartup - _strLastSendTime;
            float wait = STRING_DOWNLOAD_INTERVAL - elapsed;
            if (!_strInFlight && wait <= 0.05f)
            {
                _PumpStringQueue();
                return;
            }

            if (_strPumpScheduled) return;
            _strPumpScheduled = true;
            float delay = wait > 0.1f ? wait : 0.25f;
            SendCustomEventDelayedSeconds(nameof(_PumpStringQueue), delay);
        }

        public void _PumpStringQueue()
        {
            _strPumpScheduled = false;
            if (!enableRemoteService || _strQueueCount <= 0) return;

            if (_strInFlight)
            {
                if (Time.realtimeSinceStartup - _strInFlightStartTime < INFLIGHT_SAFETY_TIMEOUT)
                {
                    if (!_strPumpScheduled)
                    {
                        _strPumpScheduled = true;
                        SendCustomEventDelayedSeconds(nameof(_PumpStringQueue), 1.0f);
                    }
                    return;
                }
                _strInFlight = false;
            }

            float wait = STRING_DOWNLOAD_INTERVAL - (Time.realtimeSinceStartup - _strLastSendTime);
            if (wait > 0.05f)
            {
                if (!_strPumpScheduled)
                {
                    _strPumpScheduled = true;
                    SendCustomEventDelayedSeconds(nameof(_PumpStringQueue), wait);
                }
                return;
            }

            // Zero-starvation fair-yield selector (lowest numeric prio; FIFO on tie; room polling yields after running)
            int bestIdx = VRVideoRules.SelectNextStringQueueIndex(
                _strQueueKinds,
                _strQueuePrios,
                _strQueueCount,
                _lastDispatchedStrKind,
                STR_KIND_ROOM_STATE);
            if (bestIdx < 0 || bestIdx >= _strQueueCount)
            {
                return;
            }

            VRCUrl url = _strQueueUrls[bestIdx];
            int kind = _strQueueKinds[bestIdx];
            int meta = _strQueueMeta[bestIdx];
            bool isSl = _strQueueIsServerList[bestIdx];
            bool isDyn = _strQueueIsDynamic[bestIdx];
            bool isV2 = _strQueueIsV2[bestIdx];
            int gen = _strQueueGens[bestIdx];
            RemoveStringQueueAt(bestIdx);

            if (url == null || string.IsNullOrEmpty(url.Get()))
            {
                if (_strQueueCount > 0) ScheduleStringPump();
                return;
            }

            _strInFlight = true;
            _strInFlightKind = kind;
            _strInFlightMeta = meta;
            _strInFlightIsServerList = isSl;
            _strInFlightIsDynamic = isDyn;
            _strInFlightIsV2 = isV2;
            _strInFlightGen = gen;
            _strInFlightUrlStr = url.Get();
            _strInFlightStartTime = Time.realtimeSinceStartup;
            _strLastSendTime = Time.realtimeSinceStartup;
            _lastDispatchedStrKind = kind;

            VRCStringDownloader.LoadUrl(url, (IUdonEventReceiver)this);

            if (_strQueueCount > 0 && !_strPumpScheduled)
            {
                _strPumpScheduled = true;
                SendCustomEventDelayedSeconds(nameof(_PumpStringQueue), STRING_DOWNLOAD_INTERVAL);
            }
        }

        // ---- Centralized 5.2s Image Scheduler Internals ----

        private void EnqueueImageRequest(VRCUrl url, int kind, int prio, int meta, bool isServerList, int gen)
        {
            EnsureImageDownloader();
            if (url == null || string.IsNullOrEmpty(url.Get())) return;

            if (kind == IMG_KIND_V2_STREAM)
            {
                if (_v2ImageStreamDisabled || HasHigherPriorityImagePending())
                {
                    return;
                }
            }
            else
            {
                // Higher-priority QR / Branding / Cover immediately evicts any queued v2 image stream poll
                RemoveQueuedImageKind(IMG_KIND_V2_STREAM);
            }

            for (int i = 0; i < _imgQueueCount; i++)
            {
                if (_imgQueueKinds[i] == kind)
                {
                    _imgQueueUrls[i] = url;
                    _imgQueuePrios[i] = prio;
                    _imgQueueMeta[i] = meta;
                    _imgQueueIsServerList[i] = isServerList;
                    _imgQueueGens[i] = gen;
                    ScheduleImagePump();
                    return;
                }
            }

            if (_imgQueueCount >= IMAGE_QUEUE_CAPACITY)
            {
                return;
            }

            int idx = _imgQueueCount;
            _imgQueueUrls[idx] = url;
            _imgQueueKinds[idx] = kind;
            _imgQueuePrios[idx] = prio;
            _imgQueueMeta[idx] = meta;
            _imgQueueIsServerList[idx] = isServerList;
            _imgQueueGens[idx] = gen;
            _imgQueueCount++;

            ScheduleImagePump();
        }

        private void RemoveQueuedImageKind(int kind)
        {
            if (!_schedulersInitialized || _imgQueueCount <= 0) return;
            for (int i = _imgQueueCount - 1; i >= 0; i--)
            {
                if (_imgQueueKinds[i] == kind)
                {
                    RemoveImageQueueAt(i);
                }
            }
        }

        private void RemoveImageQueueAt(int index)
        {
            if (index < 0 || index >= _imgQueueCount) return;
            for (int i = index + 1; i < _imgQueueCount; i++)
            {
                _imgQueueUrls[i - 1] = _imgQueueUrls[i];
                _imgQueueKinds[i - 1] = _imgQueueKinds[i];
                _imgQueuePrios[i - 1] = _imgQueuePrios[i];
                _imgQueueMeta[i - 1] = _imgQueueMeta[i];
                _imgQueueIsServerList[i - 1] = _imgQueueIsServerList[i];
                _imgQueueGens[i - 1] = _imgQueueGens[i];
            }
            _imgQueueCount--;
            _imgQueueUrls[_imgQueueCount] = null;
            _imgQueueKinds[_imgQueueCount] = IMG_KIND_NONE;
            _imgQueuePrios[_imgQueueCount] = IMG_PRIO_QR;
            _imgQueueMeta[_imgQueueCount] = -1;
            _imgQueueIsServerList[_imgQueueCount] = false;
            _imgQueueGens[_imgQueueCount] = 0;
        }

        private void ScheduleImagePump()
        {
            if (_imgQueueCount <= 0) return;

            float elapsed = Time.realtimeSinceStartup - _imgLastSendTime;
            float wait = IMAGE_DOWNLOAD_INTERVAL - elapsed;
            if (!_imgInFlight && wait <= 0.05f)
            {
                _PumpImageQueue();
                return;
            }

            if (_imgPumpScheduled) return;
            _imgPumpScheduled = true;
            float delay = wait > 0.1f ? wait : 0.25f;
            SendCustomEventDelayedSeconds(nameof(_PumpImageQueue), delay);
        }

        public void _PumpImageQueue()
        {
            _imgPumpScheduled = false;
            if (!enableRemoteService || _imgQueueCount <= 0) return;

            EnsureImageDownloader();

            if (_imgInFlight)
            {
                if (Time.realtimeSinceStartup - _imgInFlightStartTime < INFLIGHT_SAFETY_TIMEOUT)
                {
                    if (!_imgPumpScheduled)
                    {
                        _imgPumpScheduled = true;
                        SendCustomEventDelayedSeconds(nameof(_PumpImageQueue), 1.0f);
                    }
                    return;
                }
                int timedOutKind = _imgInFlightKind;
                int timedOutGen = _imgInFlightGen;
                if (_inFlightImageDownload != null)
                {
                    _inFlightImageDownload.Dispose();
                    _inFlightImageDownload = null;
                }
                _imgInFlight = false;
                _imgInFlightKind = IMG_KIND_NONE;
                if (timedOutKind == IMG_KIND_QR && timedOutGen == _qrRequestGen)
                {
                    _qrRetryCount++;
                    ScheduleRoomQrRetry();
                }
            }

            float wait = IMAGE_DOWNLOAD_INTERVAL - (Time.realtimeSinceStartup - _imgLastSendTime);
            if (wait > 0.05f)
            {
                if (!_imgPumpScheduled)
                {
                    _imgPumpScheduled = true;
                    SendCustomEventDelayedSeconds(nameof(_PumpImageQueue), wait);
                }
                return;
            }

            // Pick highest-priority (lowest numeric prio)
            int bestIdx = 0;
            int bestPrio = _imgQueuePrios[0];
            for (int i = 1; i < _imgQueueCount; i++)
            {
                if (_imgQueuePrios[i] < bestPrio)
                {
                    bestPrio = _imgQueuePrios[i];
                    bestIdx = i;
                }
            }

            VRCUrl url = _imgQueueUrls[bestIdx];
            int kind = _imgQueueKinds[bestIdx];
            int meta = _imgQueueMeta[bestIdx];
            bool isSl = _imgQueueIsServerList[bestIdx];
            int gen = _imgQueueGens[bestIdx];
            RemoveImageQueueAt(bestIdx);

            if (url == null || string.IsNullOrEmpty(url.Get()))
            {
                if (_imgQueueCount > 0) ScheduleImagePump();
                return;
            }

            if (kind == IMG_KIND_V2_STREAM && _v2ImageStreamDisabled)
            {
                if (_imgQueueCount > 0) ScheduleImagePump();
                return;
            }

            TextureInfo texInfo = new TextureInfo();
            texInfo.GenerateMipMaps = false;
            texInfo.FilterMode = (kind == IMG_KIND_QR || kind == IMG_KIND_V2_STREAM) ? FilterMode.Point : FilterMode.Bilinear;
            texInfo.WrapModeU = TextureWrapMode.Clamp;
            texInfo.WrapModeV = TextureWrapMode.Clamp;
            texInfo.WrapModeW = TextureWrapMode.Clamp;

            _imgInFlight = true;
            _imgInFlightKind = kind;
            _imgInFlightMeta = meta;
            _imgInFlightIsServerList = isSl;
            _imgInFlightGen = gen;
            _imgInFlightStartTime = Time.realtimeSinceStartup;
            _imgLastSendTime = Time.realtimeSinceStartup;

            _inFlightImageDownload = _imageDownloader.DownloadImage(url, null, (IUdonEventReceiver)this, texInfo);
            ScheduleImageWatchdog();

            if (_imgQueueCount > 0 && !_imgPumpScheduled)
            {
                _imgPumpScheduled = true;
                SendCustomEventDelayedSeconds(nameof(_PumpImageQueue), IMAGE_DOWNLOAD_INTERVAL);
            }
        }

        private void ScheduleImageWatchdog()
        {
            if (_imgWatchdogScheduled) return;
            _imgWatchdogScheduled = true;
            SendCustomEventDelayedSeconds(nameof(_CheckStuckImageDownload), INFLIGHT_SAFETY_TIMEOUT + 1.0f);
        }

        public void _CheckStuckImageDownload()
        {
            _imgWatchdogScheduled = false;
            if (!enableRemoteService || !_imgInFlight) return;

            float elapsed = Time.realtimeSinceStartup - _imgInFlightStartTime;
            if (elapsed < INFLIGHT_SAFETY_TIMEOUT)
            {
                _imgWatchdogScheduled = true;
                float remaining = (INFLIGHT_SAFETY_TIMEOUT - elapsed) + 1.0f;
                SendCustomEventDelayedSeconds(nameof(_CheckStuckImageDownload), remaining > 1.0f ? remaining : 1.0f);
                return;
            }

            int stuckKind = _imgInFlightKind;
            int stuckGen = _imgInFlightGen;
            if (_inFlightImageDownload != null)
            {
                _inFlightImageDownload.Dispose();
                _inFlightImageDownload = null;
            }
            _imgInFlight = false;
            _imgInFlightKind = IMG_KIND_NONE;

            Debug.LogWarning("[VRVideo] Image download watchdog timed out (kind=" + stuckKind.ToString() + ").");

            if (stuckKind == IMG_KIND_QR && stuckGen == _qrRequestGen)
            {
                _qrRetryCount++;
                ScheduleRoomQrRetry();
            }

            if (_imgQueueCount > 0)
            {
                ScheduleImagePump();
            }
        }

        // ---- VRCStringDownloader Callbacks ----

        public override void OnStringLoadSuccess(IVRCStringDownload result)
        {
            int inFlightKind = _strInFlightKind;
            int inFlightMeta = _strInFlightMeta;
            bool inFlightIsSl = _strInFlightIsServerList;
            bool inFlightIsDyn = _strInFlightIsDynamic;
            bool inFlightIsV2 = _strInFlightIsV2;
            int inFlightGen = _strInFlightGen;
            string expectedUrl = _strInFlightUrlStr;

            _strInFlight = false;
            _strInFlightKind = STR_KIND_NONE;
            _strInFlightIsDynamic = false;
            _strInFlightIsV2 = false;
            _strInFlightUrlStr = "";

            if (result != null && !string.IsNullOrEmpty(result.Result))
            {
                string loadedUrl = result.Url != null ? result.Url.Get() : "";

                if (inFlightKind == STR_KIND_BOOTSTRAP && (string.IsNullOrEmpty(loadedUrl) || loadedUrl == expectedUrl))
                {
                    ParseBootstrapJson(result.Result);
                }
                else if (inFlightKind == STR_KIND_SUBTITLES && (string.IsNullOrEmpty(loadedUrl) || loadedUrl == expectedUrl))
                {
                    if (inFlightGen == _subRequestGen)
                    {
                        ParseSubtitlesJson(result.Result, inFlightMeta, inFlightIsSl, inFlightIsDyn);
                    }
                }
                else if (inFlightKind == STR_KIND_ROOM_STATE && (string.IsNullOrEmpty(loadedUrl) || loadedUrl == expectedUrl))
                {
                    if (inFlightIsV2)
                    {
                        if (ParseV2CompactRoomStateJson(result.Result, inFlightMeta))
                        {
                            _v2StreamConfirmed = true;
                            _v2StringErrorStreak = 0;
                        }
                        else
                        {
                            _v2StringErrorStreak++;
                            if (VRVideoRules.ShouldFallbackV2ToV1(_v2StreamConfirmed, _v2StringErrorStreak, false))
                            {
                                _v2StringFallbackToV1 = true;
                                RemoveQueuedImageKind(IMG_KIND_V2_STREAM);
                                RequestRoomStateV1Fallback(inFlightMeta);
                            }
                        }
                    }
                    else
                    {
                        ParseRoomStateJson(result.Result, inFlightMeta);
                    }
                }
                else if (configUrl != null && loadedUrl == configUrl.Get())
                {
                    ParseConfigJson(result.Result);
                }
                else if (catalogUrl != null && loadedUrl == catalogUrl.Get())
                {
                    ParseCatalogJson(result.Result);
                }
                else if (serverListIndexUrl != null && !string.IsNullOrEmpty(serverListIndexUrl.Get()) && loadedUrl == serverListIndexUrl.Get())
                {
                    ParseServerListIndexJson(result.Result);
                }
                else if ((inFlightKind == STR_KIND_SL_SEARCH_INDEX && (string.IsNullOrEmpty(loadedUrl) || loadedUrl == expectedUrl)) ||
                         (serverListSearchIndexUrl != null && !string.IsNullOrEmpty(serverListSearchIndexUrl.Get()) && loadedUrl == serverListSearchIndexUrl.Get()))
                {
                    ParseServerListSearchIndexJson(result.Result);
                }
                else if (inFlightKind == STR_KIND_SL_PAGE && (string.IsNullOrEmpty(loadedUrl) || loadedUrl == expectedUrl))
                {
                    ParseServerListPageJson(result.Result, inFlightMeta);
                }
                else
                {
                    bool handled = false;
                    if (serverListPageUrls != null)
                    {
                        for (int p = 0; p < serverListPageUrls.Length; p++)
                        {
                            if (serverListPageUrls[p] != null && loadedUrl == serverListPageUrls[p].Get())
                            {
                                ParseServerListPageJson(result.Result, p);
                                handled = true;
                                break;
                            }
                        }
                    }
                    if (!handled && roomStateUrls != null)
                    {
                        for (int r = 0; r < roomStateUrls.Length; r++)
                        {
                            if (roomStateUrls[r] != null && loadedUrl == roomStateUrls[r].Get())
                            {
                                ParseRoomStateJson(result.Result, r);
                                handled = true;
                                break;
                            }
                        }
                    }
                    if (!handled && roomV2StreamJsonUrls != null)
                    {
                        for (int r = 0; r < roomV2StreamJsonUrls.Length; r++)
                        {
                            if (roomV2StreamJsonUrls[r] != null && loadedUrl == roomV2StreamJsonUrls[r].Get())
                            {
                                ParseV2CompactRoomStateJson(result.Result, r);
                                break;
                            }
                        }
                    }
                }
            }

            if (_strQueueCount > 0)
            {
                ScheduleStringPump();
            }
        }

        public override void OnStringLoadError(IVRCStringDownload result)
        {
            int failedKind = _strInFlightKind;
            int failedMeta = _strInFlightMeta;
            bool failedIsV2 = _strInFlightIsV2;
            _strInFlight = false;
            _strInFlightKind = STR_KIND_NONE;
            _strInFlightIsV2 = false;
            _strInFlightUrlStr = "";

            if (failedKind == STR_KIND_SL_PAGE)
            {
                isLoadingServerListPage = false;
            }
            else if (failedKind == STR_KIND_BOOTSTRAP)
            {
                // Older server without /api/v1/bootstrap.json: fall back cleanly to individual v1 endpoints
                FetchConfig();
                FetchCatalog();
                FetchServerListIndex();
            }
            else if (failedKind == STR_KIND_ROOM_STATE && failedIsV2)
            {
                _v2StringErrorStreak++;
                string errText = result != null && result.Error != null ? result.Error : "";
                bool is404 = errText.IndexOf("404") >= 0;
                if (VRVideoRules.ShouldFallbackV2ToV1(_v2StreamConfirmed, _v2StringErrorStreak, is404))
                {
                    _v2StringFallbackToV1 = true;
                    RemoveQueuedImageKind(IMG_KIND_V2_STREAM);
                    RequestRoomStateV1Fallback(failedMeta);
                }
            }

            Debug.LogWarning("[VRVideo] Remote service request failed (" +
                (result != null ? result.Error : "unknown") + "). Continuing gracefully.");

            if (_strQueueCount > 0)
            {
                ScheduleStringPump();
            }
        }

        // ---- VRCImageDownloader Callbacks ----

        public override void OnImageLoadSuccess(IVRCImageDownload result)
        {
            if (_inFlightImageDownload != null && result != null && _inFlightImageDownload != result)
            {
                result.Dispose();
                return;
            }

            int kind = _imgInFlightKind;
            int meta = _imgInFlightMeta;
            bool isSl = _imgInFlightIsServerList;
            int gen = _imgInFlightGen;

            _imgInFlight = false;
            _imgInFlightKind = IMG_KIND_NONE;
            if (_inFlightImageDownload == result)
            {
                _inFlightImageDownload = null;
            }

            if (result != null)
            {
                if (kind == IMG_KIND_COVER && gen == _coverRequestGen && result.Result != null)
                {
                    IVRCImageDownload previous = _activeCoverDownload;
                    _activeCoverDownload = result;
                    _currentCoverTexture = result.Result;
                    _currentCoverSlot = meta;
                    _currentCoverIsServerList = isSl;

                    if (core != null)
                    {
                        core.HandleRemoteCoverUpdated();
                    }

                    if (previous != null && previous != result)
                    {
                        previous.Dispose();
                    }
                }
                else if (kind == IMG_KIND_QR && gen == _qrRequestGen && result.Result != null)
                {
                    IVRCImageDownload previous = _activeRoomQrDownload;
                    _activeRoomQrDownload = result;
                    _currentRoomQrTexture = result.Result;
                    _currentRoomQrId = meta;
                    _qrRetryCount = 0;
                    _qrRetryScheduled = false;
                    _qrRetryScheduledGen = 0;

                    if (core != null)
                    {
                        core.HandleRemoteRoomQrUpdated();
                    }

                    if (previous != null && previous != result)
                    {
                        previous.Dispose();
                    }
                }
                else if (kind == IMG_KIND_BRANDING && gen == _brandingRequestGen && result.Result != null)
                {
                    IVRCImageDownload previous = _activeBrandingDownload;
                    _activeBrandingDownload = result;
                    _currentIdleBrandingTexture = result.Result;
                    _loadedBrandingVersion = _pendingBrandingVersion;
                    _pendingBrandingVersion = "";

                    if (core != null)
                    {
                        core.OnRemoteIdleBrandingUpdated(_currentIdleBrandingTexture);
                    }

                    if (previous != null && previous != result)
                    {
                        previous.Dispose();
                    }
                }
                else if (kind == IMG_KIND_V2_STREAM && gen == _v2ImageRequestGen && !_v2ImageStreamDisabled && result.Result != null)
                {
                    bool roomMatches = core == null || core.GetRemoteRoom() == meta;
                    Texture2D tex = result.Result;
                    int pixelCount = tex.width * tex.height;
                    if (!roomMatches || tex.width <= 0 || tex.height <= 0 || pixelCount < 4 || pixelCount > 16384)
                    {
                        result.Dispose();
                        if (roomMatches)
                        {
                            RecordV2ImageStreamFailure();
                        }
                    }
                    else
                    {
                        if (_pendingV2ImageDownload != null)
                        {
                            _pendingV2ImageDownload.Dispose();
                            _pendingV2ImageDownload = null;
                        }
                        _pendingV2ImageDownload = result;
                        _v2ReadbackInFlight = true;
                        _v2ReadbackRoomId = meta;
                        _v2ReadbackPixelCount = pixelCount;
                        _v2ReadbackStartTime = Time.realtimeSinceStartup;
                        VRCAsyncGPUReadback.Request(tex, 0, TextureFormat.RGBA32, (IUdonEventReceiver)this);
                    }
                }
                else
                {
                    // Stale or superseded download: immediately release texture memory
                    result.Dispose();
                }
            }

            if (_imgQueueCount > 0)
            {
                ScheduleImagePump();
            }
        }

        public override void OnImageLoadError(IVRCImageDownload result)
        {
            if (_inFlightImageDownload != null && result != null && _inFlightImageDownload != result)
            {
                result.Dispose();
                return;
            }

            int kind = _imgInFlightKind;
            int meta = _imgInFlightMeta;
            int gen = _imgInFlightGen;

            _imgInFlight = false;
            _imgInFlightKind = IMG_KIND_NONE;
            if (_inFlightImageDownload == result)
            {
                _inFlightImageDownload = null;
            }

            if (result != null)
            {
                Debug.LogWarning("[VRVideo] Image load failed (" + result.Error.ToString() + "): " + result.ErrorMessage);
                result.Dispose();
            }

            if (kind == IMG_KIND_COVER && gen == _coverRequestGen)
            {
                ClearCoverTexture();
            }
            else if (kind == IMG_KIND_QR && gen == _qrRequestGen)
            {
                _qrRetryCount++;
                ScheduleRoomQrRetry();
            }
            else if (kind == IMG_KIND_BRANDING && gen == _brandingRequestGen)
            {
                _pendingBrandingVersion = "";
                if (meta >= 0)
                {
                    // Missing/evicted per-room branding falls back cleanly to global branding
                    RequestIdleBranding();
                }
                else if (_currentIdleBrandingTexture == null)
                {
                    _loadedBrandingVersion = "";
                }
            }
            else if (kind == IMG_KIND_V2_STREAM && gen == _v2ImageRequestGen)
            {
                RecordV2ImageStreamFailure();
            }

            if (_imgQueueCount > 0)
            {
                ScheduleImagePump();
            }
        }

        public override void OnAsyncGpuReadbackComplete(VRCAsyncGPUReadbackRequest request)
        {
            IVRCImageDownload dl = _pendingV2ImageDownload;
            _pendingV2ImageDownload = null;

            int roomId = _v2ReadbackRoomId;
            int pixelCount = _v2ReadbackPixelCount;
            _v2ReadbackInFlight = false;
            _v2ReadbackRoomId = -1;
            _v2ReadbackPixelCount = 0;

            bool gotData = false;
            Color32[] buf = null;
            if (!request.hasError && request.done && pixelCount >= 4 && pixelCount <= 16384)
            {
                buf = GetV2PixelBuffer(pixelCount);
                if (buf != null)
                {
                    gotData = request.TryGetData(buf);
                }
            }

            // IMMEDIATELY dispose downloaded texture to keep Quest VRAM zero-leak
            if (dl != null)
            {
                dl.Dispose();
            }

            if (!gotData || buf == null)
            {
                RecordV2ImageStreamFailure();
                return;
            }

            EnsureV2DecodeBuffers(pixelCount);

            // Extract pixels 0..3 (12-byte VRV2 header) first
            for (int p = 0; p < 4; p++)
            {
                Color32 c = buf[p];
                int o = p * 3;
                _v2RgbBytes[o] = c.r;
                _v2RgbBytes[o + 1] = c.g;
                _v2RgbBytes[o + 2] = c.b;
            }

            int payloadLen = (int)_v2RgbBytes[4] | ((int)_v2RgbBytes[5] << 8);
            int totalBytes = VRVideoRules.V2_PNG_HEADER_SIZE + payloadLen;
            int neededPixels = (totalBytes + 2) / 3;
            if (payloadLen < 0 || payloadLen > VRVideoRules.V2_PNG_MAX_PAYLOAD_BYTES || neededPixels > pixelCount)
            {
                RecordV2ImageStreamFailure();
                return;
            }

            for (int p = 4; p < neededPixels; p++)
            {
                Color32 c = buf[p];
                int o = p * 3;
                _v2RgbBytes[o] = c.r;
                _v2RgbBytes[o + 1] = c.g;
                _v2RgbBytes[o + 2] = c.b;
            }

            bool isHeartbeat;
            string jsonPayload;
            if (!VRVideoRules.TryDecodeV2PngPacket(_v2RgbBytes, totalBytes, _v2Utf8Chars, out isHeartbeat, out jsonPayload))
            {
                RecordV2ImageStreamFailure();
                return;
            }

            _v2ImageErrorStreak = 0;
            if (isHeartbeat)
            {
                _lastRoomStateParsedTime = Time.time;
                return;
            }

            if (core == null || core.GetRemoteRoom() == roomId)
            {
                ParseV2CompactRoomStateJson(jsonPayload, roomId);
            }
        }

        private Color32[] GetV2PixelBuffer(int pixelCount)
        {
            if (pixelCount == 256)
            {
                if (_v2Pixels16 == null) _v2Pixels16 = new Color32[256];
                return _v2Pixels16;
            }
            if (pixelCount == 4096)
            {
                if (_v2Pixels64 == null) _v2Pixels64 = new Color32[4096];
                return _v2Pixels64;
            }
            if (pixelCount == 16384)
            {
                if (_v2Pixels128 == null) _v2Pixels128 = new Color32[16384];
                return _v2Pixels128;
            }
            if (_v2PixelsOther == null || _v2PixelsOther.Length != pixelCount)
            {
                _v2PixelsOther = new Color32[pixelCount];
            }
            return _v2PixelsOther;
        }

        private void EnsureV2DecodeBuffers(int pixelCount)
        {
            int neededRgb = pixelCount * 3;
            if (_v2RgbBytes == null || _v2RgbBytes.Length < neededRgb)
            {
                int allocRgb = neededRgb < 12288 ? 12288 : neededRgb;
                if (allocRgb > 49152) allocRgb = 49152;
                _v2RgbBytes = new byte[allocRgb];
            }
            if (_v2Utf8Chars == null || _v2Utf8Chars.Length < VRVideoRules.V2_PNG_MAX_SMALL_PAYLOAD)
            {
                _v2Utf8Chars = new char[VRVideoRules.V2_PNG_MAX_SMALL_PAYLOAD];
            }
        }

        private void RecordV2ImageStreamFailure()
        {
            _v2ImageErrorStreak++;
            if (VRVideoRules.ShouldDisableV2ImageStream(_v2ImageErrorStreak))
            {
                _v2ImageStreamDisabled = true;
                RemoveQueuedImageKind(IMG_KIND_V2_STREAM);
                Debug.LogWarning("[VRVideo] API v2 Channel B (a.png) disabled after 2 consecutive readback/CRC failures; staying on Channel A (a.json).");
            }
        }

        // ---- JSON Parsers (Protocol v1 Strictly Additive) ----

        private void ParseBootstrapJson(string json)
        {
            DataToken rootToken;
            if (!VRCJson.TryDeserializeFromJson(json, out rootToken) || rootToken.TokenType != TokenType.DataDictionary)
            {
                FetchConfig();
                FetchCatalog();
                FetchServerListIndex();
                return;
            }

            DataDictionary root = rootToken.DataDictionary;
            if (!IsSupportedProtocolV1OrV2(root))
            {
                return;
            }

            // Parse catalog and serverListsIndex BEFORE config so ParseConfigDict sees
            // remoteCatalogLoaded and serverListIndexLoaded == true and never queues
            // redundant catalog.json / server-lists/index.json fetches ahead of room sync.
            bool parsedCatalog = false;
            DataToken catTok;
            if (root.TryGetValue("catalog", out catTok) && catTok.TokenType == TokenType.DataDictionary)
            {
                ParseCatalogDict(catTok.DataDictionary);
                parsedCatalog = remoteCatalogLoaded;
            }

            bool parsedSlIndex = false;
            DataToken slTok;
            if (root.TryGetValue("serverListsIndex", out slTok) && slTok.TokenType == TokenType.DataDictionary)
            {
                ParseServerListIndexDict(slTok.DataDictionary);
                parsedSlIndex = serverListIndexLoaded;
            }

            DataToken cfgTok;
            if (root.TryGetValue("config", out cfgTok) && cfgTok.TokenType == TokenType.DataDictionary)
            {
                ParseConfigDict(cfgTok.DataDictionary);
            }
            else
            {
                FetchConfig();
            }

            if (!parsedCatalog && !remoteCatalogLoaded)
            {
                FetchCatalog();
            }
            if (!parsedSlIndex && !serverListIndexLoaded)
            {
                FetchServerListIndex();
            }
        }

        private void ParseConfigJson(string json)
        {
            DataToken rootToken;
            if (!VRCJson.TryDeserializeFromJson(json, out rootToken) || rootToken.TokenType != TokenType.DataDictionary)
            {
                return;
            }

            ParseConfigDict(rootToken.DataDictionary);
        }

        private void ParseConfigDict(DataDictionary root)
        {
            if (root == null || !IsSupportedProtocolV1(root))
            {
                return;
            }

            RemoveQueuedStringKind(STR_KIND_CONFIG);

            remoteConfigRevision = ReadInt(root, "configRev", remoteConfigRevision, 0, 2147483647);
            remoteServerVersion = ReadString(root, "serverVersion", remoteServerVersion);
            remoteYtdlpVersion = ReadString(root, "ytdlpVersion", remoteYtdlpVersion);
            remoteNotice = ReadString(root, "notice", "");

            // Optional top-level and/or nested features flags (Protocol v1 additive)
            bool prevHasIdleBranding = remoteHasIdleBranding;
            remoteRoomsCount = ReadInt(root, "remoteRoomsCount", VRVideoRules.MAX_ROOMS, 0, VRVideoRules.MAX_ROOMS);
            remoteDynamicSlotCount = ReadInt(root, "dynamicSlotCount", 0, 0, VRVideoRules.MAX_DYNAMIC_SLOTS);
            remoteSubtitlesEnabled = ReadBool(root, "subtitlesEnabled", remoteSubtitlesEnabled);
            remoteSponsorBlockEnabled = ReadBool(root, "sponsorBlockEnabled", remoteSponsorBlockEnabled);
            remoteMobileTranscodeEnabled = ReadBool(root, "mobileTranscodeEnabled", remoteMobileTranscodeEnabled);
            remotePreferredAudioLang = ReadString(root, "preferredAudioLang", remotePreferredAudioLang);
            remoteHasIdleBranding = ReadBool(root, "hasIdleBranding", false);
            remoteIdleBrandingVersion = ReadString(root, "idleBrandingVersion", "");
            remoteIdleBrandingLayout = VRVideoRules.ParseBrandingLayout(ReadString(root, "idleBrandingLayout", "single"));
            remoteDefaultVenueMode = VRVideoRules.ParseVenueMode(ReadString(root, "defaultVenueMode", "default"));
            remoteDefaultBrandColorA = NormalizeHexColor6(ReadString(root, "defaultBrandColorA", ""));
            remoteDefaultBrandColorB = NormalizeHexColor6(ReadString(root, "defaultBrandColorB", ""));
            remoteDefaultBrandColorSurface = NormalizeHexColor6(ReadString(root, "defaultBrandColorSurface", ""));
            remoteDefaultBrandingFxPacked = VRVideoRules.SanitizeBrandingFxPacked(
                ReadInt(root, "defaultBrandingFxPacked", VRVideoRules.BRANDING_FX_DEFAULT, 0, 2147483647));
            remoteDefaultBrandingExtrasPacked = VRVideoRules.SanitizeBrandingExtrasPacked(
                ReadInt(root, "defaultBrandingExtrasPacked", VRVideoRules.BRANDING_EXTRAS_DEFAULT, 0, 1073741823));
            remoteDefaultEventTitle = VRVideoRules.TrimSyncedTitle(ReadString(root, "defaultEventTitle", ""), 80);
            remoteDefaultEventTicker = VRVideoRules.TrimSyncedTitle(ReadString(root, "defaultEventTicker", ""), 160);
            remoteLiveIngestEnabled = ReadBool(root, "liveIngestEnabled", remoteLiveIngestEnabled);
            remoteAudioDspEnabled = ReadBool(root, "audioDspEnabled", remoteAudioDspEnabled);
            remoteWorldProfileSlug = ReadString(root, "worldProfileSlug", "");
            remoteRoomBrandingEnabled = ReadBool(root, "roomBrandingEnabled", true);
            remoteRoomBrandingRequirePin = ReadBool(root, "roomBrandingRequirePin", false);
            remoteModerationEnabled = ReadBool(root, "remoteModerationEnabled", remoteModerationEnabled);

            DataToken featToken;
            if (root.TryGetValue("features", out featToken) && featToken.TokenType == TokenType.DataDictionary)
            {
                DataDictionary feats = featToken.DataDictionary;
                remoteRoomsCount = ReadInt(feats, "remoteRoomsCount", remoteRoomsCount, 0, VRVideoRules.MAX_ROOMS);
                remoteDynamicSlotCount = ReadInt(feats, "dynamicSlotCount", remoteDynamicSlotCount, 0, VRVideoRules.MAX_DYNAMIC_SLOTS);
                remoteSubtitlesEnabled = ReadBool(feats, "subtitlesEnabled", remoteSubtitlesEnabled);
                remoteSponsorBlockEnabled = ReadBool(feats, "sponsorBlockEnabled", remoteSponsorBlockEnabled);
                remoteMobileTranscodeEnabled = ReadBool(feats, "mobileTranscodeEnabled", remoteMobileTranscodeEnabled);
                remotePreferredAudioLang = ReadString(feats, "preferredAudioLang", remotePreferredAudioLang);
                remoteHasIdleBranding = ReadBool(feats, "hasIdleBranding", remoteHasIdleBranding);
                remoteIdleBrandingVersion = ReadString(feats, "idleBrandingVersion", remoteIdleBrandingVersion);
                string featIdleLayout = ReadString(feats, "idleBrandingLayout", null);
                if (featIdleLayout != null)
                {
                    remoteIdleBrandingLayout = VRVideoRules.ParseBrandingLayout(featIdleLayout);
                }
                string featVenueMode = ReadString(feats, "defaultVenueMode", null);
                if (featVenueMode != null)
                {
                    remoteDefaultVenueMode = VRVideoRules.ParseVenueMode(featVenueMode);
                }
                string featColorA = ReadString(feats, "defaultBrandColorA", null);
                if (featColorA != null)
                {
                    remoteDefaultBrandColorA = NormalizeHexColor6(featColorA);
                }
                string featColorB = ReadString(feats, "defaultBrandColorB", null);
                if (featColorB != null)
                {
                    remoteDefaultBrandColorB = NormalizeHexColor6(featColorB);
                }
                string featColorSurface = ReadString(feats, "defaultBrandColorSurface", null);
                if (featColorSurface != null)
                {
                    remoteDefaultBrandColorSurface = NormalizeHexColor6(featColorSurface);
                }
                int featFxPacked = ReadInt(feats, "defaultBrandingFxPacked", -1, -1, 2147483647);
                if (featFxPacked >= 0)
                {
                    remoteDefaultBrandingFxPacked = VRVideoRules.SanitizeBrandingFxPacked(featFxPacked);
                }
                int featExtrasPacked = ReadInt(feats, "defaultBrandingExtrasPacked", -1, -1, 1073741823);
                if (featExtrasPacked >= 0)
                {
                    remoteDefaultBrandingExtrasPacked = VRVideoRules.SanitizeBrandingExtrasPacked(featExtrasPacked);
                }
                string featTitle = ReadString(feats, "defaultEventTitle", null);
                if (featTitle != null)
                {
                    remoteDefaultEventTitle = VRVideoRules.TrimSyncedTitle(featTitle, 80);
                }
                string featTicker = ReadString(feats, "defaultEventTicker", null);
                if (featTicker != null)
                {
                    remoteDefaultEventTicker = VRVideoRules.TrimSyncedTitle(featTicker, 160);
                }
                remoteLiveIngestEnabled = ReadBool(feats, "liveIngestEnabled", remoteLiveIngestEnabled);
                remoteAudioDspEnabled = ReadBool(feats, "audioDspEnabled", remoteAudioDspEnabled);
                remoteWorldProfileSlug = ReadString(feats, "worldProfileSlug", remoteWorldProfileSlug);
                remoteRoomBrandingEnabled = ReadBool(feats, "roomBrandingEnabled", remoteRoomBrandingEnabled);
                remoteRoomBrandingRequirePin = ReadBool(feats, "roomBrandingRequirePin", remoteRoomBrandingRequirePin);
                remoteModerationEnabled = ReadBool(feats, "remoteModerationEnabled", remoteModerationEnabled);
            }

            DataToken freeRoomsToken;
            if (root.TryGetValue("suggestedFreeRooms", out freeRoomsToken) && freeRoomsToken.TokenType == TokenType.DataList)
            {
                DataList freeList = freeRoomsToken.DataList;
                int rawCount = freeList.Count;
                if (rawCount > VRVideoRules.MAX_ROOMS) rawCount = VRVideoRules.MAX_ROOMS;
                int[] tempFree = new int[rawCount];
                int validFree = 0;
                for (int i = 0; i < rawCount; i++)
                {
                    DataToken item = freeList[i];
                    if (item.TokenType == TokenType.Double)
                    {
                        int rVal = (int)item.Double;
                        if (rVal < 0) rVal = 0;
                        if (rVal >= VRVideoRules.MAX_ROOMS) rVal = VRVideoRules.MAX_ROOMS - 1;
                        tempFree[validFree] = rVal;
                        validFree++;
                    }
                }
                int[] trimmedFree = new int[validFree];
                for (int i = 0; i < validFree; i++)
                {
                    trimmedFree[i] = tempFree[i];
                }
                remoteSuggestedFreeRooms = trimmedFree;
            }
            else
            {
                remoteSuggestedFreeRooms = new int[0];
            }

            DataToken defaultsToken;
            if (root.TryGetValue("defaults", out defaultsToken) && defaultsToken.TokenType == TokenType.DataDictionary)
            {
                DataDictionary defs = defaultsToken.DataDictionary;
                remotePcBackend = VRVideoRules.ParseBackendString(ReadString(defs, "pcBackend", "avpro"), VRVideoRules.BACKEND_AVPRO);
                remoteAndroidBackend = VRVideoRules.ParseBackendString(ReadString(defs, "androidBackend", "unity"), VRVideoRules.BACKEND_UNITY);
                remoteIosBackend = VRVideoRules.ParseBackendString(ReadString(defs, "iosBackend", "unity"), VRVideoRules.BACKEND_UNITY);
                remoteRetryDelay = ReadFloat(defs, "retryDelaySeconds", 5f, 1f, 60f);
                remoteMaxRetries = ReadInt(defs, "maxRetries", 3, 0, 10);
                remoteSyncInterval = ReadFloat(defs, "syncIntervalSeconds", VRVideoRules.DEFAULT_SYNC_INTERVAL_SECONDS, 1f, 60f);
                remoteSyncDriftThreshold = ReadFloat(defs, "syncDriftThresholdSeconds", VRVideoRules.DEFAULT_SYNC_DRIFT_THRESHOLD_SECONDS, 0.5f, 30f);
                remoteCatalogRefreshSeconds = ReadInt(defs, "catalogRefreshSeconds", 300, 30, 86400);
                remoteAudioVisualizerEnabled = ReadBool(defs, "audioVisualizerEnabled", true);

                DataToken extToken;
                if (defs.TryGetValue("audioExtensions", out extToken) && extToken.TokenType == TokenType.DataList)
                {
                    DataList extList = extToken.DataList;
                    if (extList.Count > 0)
                    {
                        string[] parsedExts = new string[extList.Count];
                        for (int i = 0; i < extList.Count; i++)
                        {
                            DataToken item = extList[i];
                            parsedExts[i] = item.TokenType == TokenType.String ? item.String : "";
                        }
                        remoteAudioExtensions = parsedExts;
                    }
                }
            }

            DataToken overridesToken;
            if (root.TryGetValue("domainBackendOverrides", out overridesToken) &&
                overridesToken.TokenType == TokenType.DataDictionary)
            {
                DataDictionary map = overridesToken.DataDictionary;
                DataList keys = map.GetKeys();
                string[] outKeys = new string[keys.Count];
                int[] outBackends = new int[keys.Count];
                int validCount = 0;
                for (int i = 0; i < keys.Count; i++)
                {
                    DataToken kToken = keys[i];
                    if (kToken.TokenType != TokenType.String || string.IsNullOrEmpty(kToken.String))
                    {
                        continue;
                    }
                    DataToken vToken;
                    if (map.TryGetValue(kToken, out vToken) && vToken.TokenType == TokenType.String)
                    {
                        outKeys[validCount] = kToken.String;
                        outBackends[validCount] = VRVideoRules.ParseBackendString(vToken.String, VRVideoRules.BACKEND_AUTO);
                        validCount++;
                    }
                }
                string[] trimmedKeys = new string[validCount];
                int[] trimmedBackends = new int[validCount];
                for (int i = 0; i < validCount; i++)
                {
                    trimmedKeys[i] = outKeys[i];
                    trimmedBackends[i] = outBackends[i];
                }
                domainOverrideKeys = trimmedKeys;
                domainOverrideBackends = trimmedBackends;
            }

            DataToken modToken;
            if (root.TryGetValue("moderation", out modToken) && modToken.TokenType == TokenType.DataDictionary)
            {
                DataDictionary mod = modToken.DataDictionary;
                remoteModerationLoaded = true;
                remoteModerationRevision = ReadInt(mod, "revision", 0, 0, 2000000000);
                string modMatchMode = ReadString(mod, "matchMode", "hash");
                remoteModerationHashMode = modMatchMode.Trim().ToLower() != "plain";
                remoteModerationHashSalt = ReadString(mod, "hashSalt", "").Trim();

                DataToken polToken;
                if (mod.TryGetValue("policy", out polToken) && polToken.TokenType == TokenType.DataDictionary)
                {
                    DataDictionary pol = polToken.DataDictionary;
                    remotePolicySpawnProtectionDefault = ReadBool(pol, "spawnProtectionDefault", false);
                    remotePolicyControlBoothStaffOnly = ReadBool(pol, "controlBoothStaffOnlyDefault", true);
                    remotePolicyMasterFallbackAllowed = ReadBool(pol, "masterFallbackAllowed", true);
                    remotePolicyAllowLocalPinUnlock = ReadBool(pol, "allowLocalPinUnlock", true);
                    remotePolicyWorldShutdown = ReadBool(pol, "worldShutdown", false);
                    remoteShutdownMessage = VRVideoRules.TrimSyncedTitle(ReadString(pol, "shutdownMessage", ""), 160);
                }
                else
                {
                    remotePolicySpawnProtectionDefault = false;
                    remotePolicyControlBoothStaffOnly = true;
                    remotePolicyMasterFallbackAllowed = true;
                    remotePolicyAllowLocalPinUnlock = true;
                    remotePolicyWorldShutdown = false;
                    remoteShutdownMessage = "";
                }

                remoteLeadStaffTokens = ReadStringArray(mod, "leadStaff", 32);
                remoteStaffTokens = ReadStringArray(mod, "staff", 64);
                remoteVipTokens = ReadStringArray(mod, "vipAutoApprove", 64);
                remoteBlockedUsers = ReadStringArray(mod, "blockedUsers", 128);
            }
            else
            {
                remoteModerationLoaded = false;
                remoteModerationRevision = -1;
                remoteModerationHashMode = true;
                remoteModerationHashSalt = "";
                remotePolicySpawnProtectionDefault = false;
                remotePolicyControlBoothStaffOnly = true;
                remotePolicyMasterFallbackAllowed = true;
                remotePolicyAllowLocalPinUnlock = true;
                remotePolicyWorldShutdown = false;
                remoteShutdownMessage = "";
                remoteLeadStaffTokens = new string[0];
                remoteStaffTokens = new string[0];
                remoteVipTokens = new string[0];
                remoteBlockedUsers = new string[0];
            }

            bool nextMaintActive = false;
            string nextMaintMsg = "";
            DataToken maintToken;
            if (root.TryGetValue("maintenance", out maintToken) && maintToken.TokenType == TokenType.DataDictionary)
            {
                DataDictionary maint = maintToken.DataDictionary;
                nextMaintActive = ReadBool(maint, "active", false);
                if (nextMaintActive)
                {
                    nextMaintMsg = VRVideoRules.TrimSyncedTitle(ReadString(maint, "message", ""), 240);
                }
            }
            remoteMaintenanceActive = nextMaintActive;
            remoteMaintenanceMessage = nextMaintMsg;
            _lastConfigParsedTime = Time.time;

            bool wasConfigLoaded = remoteConfigLoaded;
            remoteConfigLoaded = true;
            if (_desiredRoomQrId >= 0)
            {
                EnsureRoomQrLoaded(_desiredRoomQrId);
            }
            if (!wasConfigLoaded)
            {
                if (!remoteCatalogLoaded)
                {
                    FetchCatalog();
                }
                if (!serverListIndexLoaded)
                {
                    FetchServerListIndex();
                }
            }
            if (core != null)
            {
                core.OnRemoteMaintenanceUpdated();
                core.HandleRemoteConfigUpdated();
            }
            else if (remoteHasIdleBranding)
            {
                string globalKey = "global:" + remoteIdleBrandingVersion;
                if (_currentIdleBrandingTexture == null || _loadedBrandingVersion != globalKey)
                {
                    RequestIdleBranding();
                }
            }
            else if (prevHasIdleBranding || _currentIdleBrandingTexture != null || !string.IsNullOrEmpty(_loadedBrandingVersion))
            {
                ClearIdleBrandingTexture();
            }
        }

        private void ParseCatalogJson(string json)
        {
            DataToken rootToken;
            if (!VRCJson.TryDeserializeFromJson(json, out rootToken) || rootToken.TokenType != TokenType.DataDictionary)
            {
                return;
            }

            ParseCatalogDict(rootToken.DataDictionary);
        }

        private void ParseCatalogDict(DataDictionary root)
        {
            if (root == null || !IsSupportedProtocolV1(root))
            {
                return;
            }

            RemoveQueuedStringKind(STR_KIND_CATALOG);

            int rev = ReadInt(root, "revision", 0, 0, 2000000000);
            string updatedAt = ReadString(root, "updatedAt", "");
            if (remoteCatalogLoaded && rev == catalogRevision && updatedAt == catalogUpdatedAt)
            {
                return;
            }

            DataToken plToken;
            if (!root.TryGetValue("playlists", out plToken) || plToken.TokenType != TokenType.DataList)
            {
                return;
            }

            DataList plList = plToken.DataList;
            int pCount = plList.Count;
            string[] pIds = new string[pCount];
            string[] pTitles = new string[pCount];
            string[] pKinds = new string[pCount];

            // Pass 1: count tracks, chapters, and skip segments for exact zero-resize allocation
            int totalTracks = 0;
            int totalChapters = 0;
            int totalSkips = 0;
            for (int p = 0; p < pCount; p++)
            {
                DataToken pItem = plList[p];
                if (pItem.TokenType != TokenType.DataDictionary) continue;
                DataDictionary pDict = pItem.DataDictionary;
                pIds[p] = ReadString(pDict, "id", "pl-" + p.ToString());
                pTitles[p] = ReadString(pDict, "title", "Playlist " + (p + 1).ToString());
                pKinds[p] = ReadString(pDict, "kind", "playlist");

                DataToken itemsToken;
                if (pDict.TryGetValue("items", out itemsToken) && itemsToken.TokenType == TokenType.DataList)
                {
                    DataList items = itemsToken.DataList;
                    totalTracks += items.Count;
                    for (int i = 0; i < items.Count; i++)
                    {
                        DataToken itemTok = items[i];
                        if (itemTok.TokenType != TokenType.DataDictionary) continue;
                        DataDictionary item = itemTok.DataDictionary;

                        DataToken chTok;
                        if (item.TryGetValue("chapters", out chTok) && chTok.TokenType == TokenType.DataList)
                        {
                            totalChapters += chTok.DataList.Count;
                        }

                        DataToken skTok;
                        if (item.TryGetValue("skipSegments", out skTok) && skTok.TokenType == TokenType.DataList)
                        {
                            totalSkips += skTok.DataList.Count;
                        }
                    }
                }
            }

            int[] tSlots = new int[totalTracks];
            string[] tTitles = new string[totalTracks];
            string[] tArtists = new string[totalTracks];
            float[] tDurations = new float[totalTracks];
            int[] tMediaTypes = new int[totalTracks];
            int[] tBackends = new int[totalTracks];
            int[] tPlIndices = new int[totalTracks];
            string[] tSourceUrls = new string[totalTracks];
            bool[] tHasThumbs = new bool[totalTracks];
            bool[] tHasSubs = new bool[totalTracks];

            int[] tChOffsets = new int[totalTracks];
            int[] tChCounts = new int[totalTracks];
            float[] flatChTimes = new float[totalChapters];
            string[] flatChTitles = new string[totalChapters];

            int[] tSkOffsets = new int[totalTracks];
            int[] tSkCounts = new int[totalTracks];
            float[] flatSkStarts = new float[totalSkips];
            float[] flatSkEnds = new float[totalSkips];

            int cursor = 0;
            int chCursor = 0;
            int skCursor = 0;

            for (int p = 0; p < pCount; p++)
            {
                DataToken pItem = plList[p];
                if (pItem.TokenType != TokenType.DataDictionary) continue;
                DataDictionary pDict = pItem.DataDictionary;

                DataToken itemsToken;
                if (!pDict.TryGetValue("items", out itemsToken) || itemsToken.TokenType != TokenType.DataList)
                {
                    continue;
                }

                DataList items = itemsToken.DataList;
                for (int i = 0; i < items.Count; i++)
                {
                    DataToken itemTok = items[i];
                    if (itemTok.TokenType != TokenType.DataDictionary) continue;
                    DataDictionary item = itemTok.DataDictionary;

                    int slot = ReadInt(item, "slot", -1, -1, VRVideoRules.MAX_SLOTS - 1);
                    if (slot < 0) continue;

                    tSlots[cursor] = slot;
                    tTitles[cursor] = ReadString(item, "title", "Slot " + slot.ToString());
                    tArtists[cursor] = ReadString(item, "artist", "");
                    tDurations[cursor] = ReadFloat(item, "duration", 0f, 0f, 86400f);
                    tMediaTypes[cursor] = VRVideoRules.ParseMediaTypeString(ReadString(item, "mediaType", "video"));
                    tBackends[cursor] = VRVideoRules.ParseBackendString(ReadString(item, "preferredBackend", "auto"), VRVideoRules.BACKEND_AUTO);
                    tPlIndices[cursor] = p;
                    tSourceUrls[cursor] = ReadString(item, "sourceUrl", "");
                    tHasThumbs[cursor] = ReadBool(item, "hasThumbnail", false);
                    tHasSubs[cursor] = ReadBool(item, "hasSubtitles", false);

                    // Parse optional chapters: [{"t": number, "title": string}]
                    tChOffsets[cursor] = chCursor;
                    int chAdded = 0;
                    DataToken chTok;
                    if (item.TryGetValue("chapters", out chTok) && chTok.TokenType == TokenType.DataList)
                    {
                        DataList chList = chTok.DataList;
                        for (int c = 0; c < chList.Count && chCursor < totalChapters; c++)
                        {
                            DataToken cItem = chList[c];
                            if (cItem.TokenType != TokenType.DataDictionary) continue;
                            DataDictionary cDict = cItem.DataDictionary;
                            float ct = ReadFloat(cDict, "t", -1f, -1f, 86400f);
                            if (ct < 0f) continue;
                            string cTitle = ReadString(cDict, "title", "Chapter " + (chAdded + 1).ToString());
                            flatChTimes[chCursor] = ct;
                            flatChTitles[chCursor] = cTitle;
                            chCursor++;
                            chAdded++;
                        }
                    }
                    tChCounts[cursor] = chAdded;

                    // Parse optional skipSegments: [[start, end], ...]
                    tSkOffsets[cursor] = skCursor;
                    int skAdded = 0;
                    DataToken skTok;
                    if (item.TryGetValue("skipSegments", out skTok) && skTok.TokenType == TokenType.DataList)
                    {
                        DataList skList = skTok.DataList;
                        for (int s = 0; s < skList.Count && skCursor < totalSkips; s++)
                        {
                            DataToken pairTok = skList[s];
                            if (pairTok.TokenType != TokenType.DataList) continue;
                            DataList pair = pairTok.DataList;
                            if (pair.Count < 2) continue;
                            if (pair[0].TokenType != TokenType.Double || pair[1].TokenType != TokenType.Double) continue;
                            float segS = (float)pair[0].Double;
                            float segE = (float)pair[1].Double;
                            if (segE > segS && segE > 0f)
                            {
                                flatSkStarts[skCursor] = segS < 0f ? 0f : segS;
                                flatSkEnds[skCursor] = segE;
                                skCursor++;
                                skAdded++;
                            }
                        }
                    }
                    tSkCounts[cursor] = skAdded;

                    cursor++;
                }
            }

            playlistCount = pCount;
            playlistIds = pIds;
            playlistTitles = pTitles;
            playlistKinds = pKinds;

            trackCount = cursor;
            trackSlots = tSlots;
            trackTitles = tTitles;
            trackArtists = tArtists;
            trackDurations = tDurations;
            trackMediaTypes = tMediaTypes;
            trackPreferredBackends = tBackends;
            trackPlaylistIndices = tPlIndices;
            trackSourceUrls = tSourceUrls;
            trackHasThumbnails = tHasThumbs;
            trackHasSubtitles = tHasSubs;

            trackChapterOffsets = tChOffsets;
            trackChapterCounts = tChCounts;
            allChapterTimes = flatChTimes;
            allChapterTitles = flatChTitles;

            trackSkipOffsets = tSkOffsets;
            trackSkipCounts = tSkCounts;
            allSkipStarts = flatSkStarts;
            allSkipEnds = flatSkEnds;

            catalogRevision = rev;
            catalogUpdatedAt = updatedAt;
            remoteCatalogLoaded = true;

            if (core != null)
            {
                core.HandleRemoteCatalogUpdated();
            }
        }

        private void ParseServerListIndexJson(string json)
        {
            DataToken rootToken;
            if (!VRCJson.TryDeserializeFromJson(json, out rootToken) || rootToken.TokenType != TokenType.DataDictionary)
            {
                return;
            }

            ParseServerListIndexDict(rootToken.DataDictionary);
        }

        private void ParseServerListIndexDict(DataDictionary root)
        {
            if (root == null || !IsSupportedProtocolV1(root)) return;

            RemoveQueuedStringKind(STR_KIND_SL_INDEX);

            int rev = ReadInt(root, "revision", 0, 0, 2000000000);
            bool revisionChanged = !serverListsLoaded || !serverListIndexLoaded || rev != serverListsRevision;
            if (!revisionChanged)
            {
                if (serverListCount > 0 && (rev != serverSearchIndexRevision || !serverSearchIndexLoaded))
                {
                    FetchServerListSearchIndex();
                }
                return;
            }

            DataToken listsTok;
            if (!root.TryGetValue("lists", out listsTok) || listsTok.TokenType != TokenType.DataList)
            {
                return;
            }

            DataList listArr = listsTok.DataList;
            int lCount = listArr.Count;
            string[] ids = new string[lCount];
            string[] titles = new string[lCount];
            string[] kinds = new string[lCount];
            int[] startSlots = new int[lCount];
            int[] itemCounts = new int[lCount];
            int[] groupOffsets = new int[lCount];
            int[] groupCounts = new int[lCount];

            // Pass 1: parse list headers and count optional groups[] entries for exact CSR allocation
            int totalGroups = 0;
            for (int i = 0; i < lCount; i++)
            {
                DataToken item = listArr[i];
                if (item.TokenType != TokenType.DataDictionary)
                {
                    ids[i] = "list-" + i.ToString();
                    titles[i] = "Server List " + (i + 1).ToString();
                    kinds[i] = "jellyfin";
                    continue;
                }
                DataDictionary d = item.DataDictionary;
                ids[i] = ReadString(d, "id", "list-" + i.ToString());
                titles[i] = ReadString(d, "title", "Server List " + (i + 1).ToString());
                kinds[i] = ReadString(d, "kind", "jellyfin");
                startSlots[i] = ReadInt(d, "startSlot", 0, 0, VRVideoRules.MAX_SERVER_LIST_SLOTS - 1);
                itemCounts[i] = ReadInt(d, "itemCount", 0, 0, VRVideoRules.MAX_SERVER_LIST_SLOTS);

                DataToken groupsTok;
                if (d.TryGetValue("groups", out groupsTok) && groupsTok.TokenType == TokenType.DataList)
                {
                    totalGroups += groupsTok.DataList.Count;
                }
            }

            // Pass 2: populate flattened CSR Series Group arrays
            string[] flatGroupNames = new string[totalGroups];
            int[] flatGroupStartSlots = new int[totalGroups];
            int[] flatGroupItemCounts = new int[totalGroups];
            int[] flatGroupSeasonCounts = new int[totalGroups];
            int groupCursor = 0;

            for (int i = 0; i < lCount; i++)
            {
                groupOffsets[i] = groupCursor;
                int groupAdded = 0;
                DataToken item = listArr[i];
                if (item.TokenType == TokenType.DataDictionary)
                {
                    DataDictionary d = item.DataDictionary;
                    DataToken groupsTok;
                    if (d.TryGetValue("groups", out groupsTok) && groupsTok.TokenType == TokenType.DataList)
                    {
                        DataList gList = groupsTok.DataList;
                        for (int g = 0; g < gList.Count && groupCursor < totalGroups; g++)
                        {
                            DataToken gTok = gList[g];
                            if (gTok.TokenType != TokenType.DataDictionary) continue;
                            DataDictionary gd = gTok.DataDictionary;
                            string gName = ReadString(gd, "name", "");
                            int gStart = ReadInt(gd, "startSlot", -1, -1, VRVideoRules.MAX_SERVER_LIST_SLOTS - 1);
                            int gItems = ReadInt(gd, "itemCount", 0, 0, VRVideoRules.MAX_SERVER_LIST_SLOTS);
                            if (string.IsNullOrEmpty(gName) || gStart < 0 || gItems <= 0) continue;
                            int gSeasons = ReadInt(gd, "seasonCount", 1, 1, 999);

                            flatGroupNames[groupCursor] = gName;
                            flatGroupStartSlots[groupCursor] = gStart;
                            flatGroupItemCounts[groupCursor] = gItems;
                            flatGroupSeasonCounts[groupCursor] = gSeasons;
                            groupCursor++;
                            groupAdded++;
                        }
                    }
                }
                groupCounts[i] = groupAdded;
            }

            serverListCount = lCount;
            serverListIds = ids;
            serverListTitles = titles;
            serverListKinds = kinds;
            serverListStartSlots = startSlots;
            serverListItemCounts = itemCounts;
            serverListGroupOffsets = groupOffsets;
            serverListGroupCounts = groupCounts;
            allServerGroupNames = flatGroupNames;
            allServerGroupStartSlots = flatGroupStartSlots;
            allServerGroupItemCounts = flatGroupItemCounts;
            allServerGroupSeasonCounts = flatGroupSeasonCounts;
            serverListsTotalItems = ReadInt(root, "totalItems", 0, 0, VRVideoRules.MAX_SERVER_LIST_SLOTS);
            serverListsTotalPages = ReadInt(root, "totalPages", 0, 0, VRVideoRules.MAX_SERVER_LIST_PAGES);
            serverListsRevision = rev;
            serverListsLoaded = true;
            serverListIndexLoaded = true;
            loadedServerListPage = -1;

            if (serverListsTotalPages > 0)
            {
                int initialPage = (requestedServerListPage >= 0 && requestedServerListPage < serverListsTotalPages)
                    ? requestedServerListPage
                    : 0;
                // Background priority so initial room state (STR_PRIO_INTERACTIVE) always fires first after bootstrap.
                FetchServerListPageWithPriority(initialPage, STR_PRIO_BACKGROUND);
            }

            if (serverListCount > 0 && (rev != serverSearchIndexRevision || !serverSearchIndexLoaded))
            {
                FetchServerListSearchIndex();
            }
            else if (serverListCount == 0)
            {
                serverSearchIndexLoaded = false;
                serverSearchIndexRevision = rev;
                allServerSlotTitles = new string[0];
                allServerSlotMediaTypes = new int[0];
            }

            if (core != null)
            {
                core.HandleRemoteServerListsUpdated();
            }
        }

        private void ParseServerListSearchIndexJson(string json)
        {
            DataToken rootToken;
            if (!VRCJson.TryDeserializeFromJson(json, out rootToken) || rootToken.TokenType != TokenType.DataDictionary)
            {
                return;
            }

            DataDictionary root = rootToken.DataDictionary;
            if (!IsSupportedProtocolV1(root)) return;

            int rev = ReadInt(root, "revision", 0, 0, 2000000000);
            DataToken titlesTok;
            if (!root.TryGetValue("titles", out titlesTok) || titlesTok.TokenType != TokenType.DataList)
            {
                return;
            }

            DataList titleList = titlesTok.DataList;
            int count = titleList.Count;
            if (count > VRVideoRules.MAX_SERVER_LIST_SLOTS)
            {
                count = VRVideoRules.MAX_SERVER_LIST_SLOTS;
            }

            DataList mediaTypeList = null;
            DataToken mediaTypesTok;
            if (root.TryGetValue("mediaTypes", out mediaTypesTok) && mediaTypesTok.TokenType == TokenType.DataList)
            {
                mediaTypeList = mediaTypesTok.DataList;
            }

            string[] titles = new string[count];
            int[] mediaTypes = new int[count];
            for (int i = 0; i < count; i++)
            {
                DataToken tTok = titleList[i];
                titles[i] = tTok.TokenType == TokenType.String ? tTok.String : "";

                int mType = VRVideoRules.MEDIA_VIDEO;
                if (mediaTypeList != null && i < mediaTypeList.Count)
                {
                    DataToken mtTok = mediaTypeList[i];
                    if (mtTok.TokenType == TokenType.Double)
                    {
                        int mtVal = (int)mtTok.Double;
                        if (mtVal == VRVideoRules.MEDIA_AUDIO || mtVal == VRVideoRules.MEDIA_LIVE)
                        {
                            mType = mtVal;
                        }
                    }
                    else if (mtTok.TokenType == TokenType.String)
                    {
                        mType = VRVideoRules.ParseMediaTypeString(mtTok.String);
                    }
                }
                mediaTypes[i] = mType;
            }

            allServerSlotTitles = titles;
            allServerSlotMediaTypes = mediaTypes;
            serverSearchIndexRevision = rev;
            serverSearchIndexLoaded = true;

            if (core != null)
            {
                core.HandleRemoteServerListsUpdated();
            }
        }

        private void ParseServerListPageJson(string json, int fallbackPageIndex)
        {
            isLoadingServerListPage = false;
            DataToken rootToken;
            if (!VRCJson.TryDeserializeFromJson(json, out rootToken) || rootToken.TokenType != TokenType.DataDictionary)
            {
                return;
            }

            DataDictionary root = rootToken.DataDictionary;
            if (!IsSupportedProtocolV1(root)) return;

            int pageIdx = ReadInt(root, "page", fallbackPageIndex, 0, VRVideoRules.MAX_SERVER_LIST_PAGES - 1);
            DataToken itemsTok;
            if (!root.TryGetValue("items", out itemsTok) || itemsTok.TokenType != TokenType.DataList)
            {
                return;
            }

            DataList items = itemsTok.DataList;
            int count = items.Count;
            int[] slots = new int[count];
            string[] titles = new string[count];
            string[] subtitles = new string[count];
            int[] mTypes = new int[count];
            int[] backends = new int[count];
            string[] srcUrls = new string[count];
            bool[] hasThumbs = new bool[count];
            bool[] hasSubs = new bool[count];

            int cursor = 0;
            for (int i = 0; i < count; i++)
            {
                DataToken tok = items[i];
                if (tok.TokenType != TokenType.DataDictionary) continue;
                DataDictionary d = tok.DataDictionary;
                int slot = ReadInt(d, "slot", -1, -1, VRVideoRules.MAX_SERVER_LIST_SLOTS - 1);
                if (slot < 0) continue;

                slots[cursor] = slot;
                titles[cursor] = ReadString(d, "title", "Item " + slot.ToString());
                subtitles[cursor] = ReadString(d, "subtitle", "");
                mTypes[cursor] = VRVideoRules.ParseMediaTypeString(ReadString(d, "mediaType", "video"));
                backends[cursor] = VRVideoRules.ParseBackendString(ReadString(d, "preferredBackend", "auto"), VRVideoRules.BACKEND_AUTO);
                srcUrls[cursor] = ReadString(d, "sourceUrl", "");
                hasThumbs[cursor] = ReadBool(d, "hasThumbnail", false);
                hasSubs[cursor] = ReadBool(d, "hasSubtitles", false);
                cursor++;
            }

            pageItemCount = cursor;
            pageItemSlots = slots;
            pageItemTitles = titles;
            pageItemSubtitles = subtitles;
            pageItemMediaTypes = mTypes;
            pageItemPreferredBackends = backends;
            pageItemSourceUrls = srcUrls;
            pageItemHasThumbnails = hasThumbs;
            pageItemHasSubtitles = hasSubs;
            loadedServerListPage = pageIdx;

            if (core != null)
            {
                core.HandleRemoteServerListsUpdated();
            }
        }

        private void ParseRoomStateJson(string json, int fallbackRoomId)
        {
            DataToken rootToken;
            if (!VRCJson.TryDeserializeFromJson(json, out rootToken) || rootToken.TokenType != TokenType.DataDictionary)
            {
                return;
            }

            DataDictionary root = rootToken.DataDictionary;
            if (!IsSupportedProtocolV1(root)) return;

            int room = ReadInt(root, "room", fallbackRoomId, 0, VRVideoRules.MAX_ROOMS - 1);
            int rev = ReadInt(root, "revision", 0, 0, 2000000000);
            bool pinProtected = ReadBool(root, "pinProtected", false);
            bool worldConnected = ReadBool(root, "worldConnected", false);
            string rLabel = ReadString(root, "roomLabel", "");
            bool hostOnlyControl = ReadBool(root, "hostOnlyControl", false);
            bool eventSyncEnabled = ReadBool(root, "eventSyncEnabled", false);
            bool upvoteQueueEnabled = ReadBool(root, "upvoteQueueEnabled", false);
            double eventStartedAtUnix = ReadDouble(root, "eventStartedAtUnix", 0.0);
            double serverNowUnix = ReadDouble(root, "serverNowUnix", 0.0);
            int brandingMode = VRVideoRules.ParseRoomBrandingMode(ReadString(root, "brandingMode", "global"));
            string brandingVersion = ReadString(root, "brandingVersion", "");
            int brandingSeq = ReadInt(root, "brandingSeq", 0, 0, 2000000000);
            string brandingPinTag = ReadString(root, "brandingPinTag", "");
            int brandingLayout = VRVideoRules.ParseBrandingLayout(ReadString(root, "brandingLayout", "single"));
            int venueMode = VRVideoRules.ParseVenueMode(ReadString(root, "venueMode", "default"));
            string brandColorA = NormalizeHexColor6(ReadString(root, "brandColorA", ""));
            string brandColorB = NormalizeHexColor6(ReadString(root, "brandColorB", ""));
            string brandColorSurface = NormalizeHexColor6(ReadString(root, "brandColorSurface", ""));
            int brandingFxPacked = VRVideoRules.SanitizeBrandingFxPacked(
                ReadInt(root, "brandingFxPacked", VRVideoRules.BRANDING_FX_DEFAULT, 0, 2147483647));
            int brandingExtrasPacked = VRVideoRules.SanitizeBrandingExtrasPacked(
                ReadInt(root, "brandingExtrasPacked", VRVideoRules.BRANDING_EXTRAS_DEFAULT, 0, 1073741823));
            int brandDropSeq = ReadInt(root, "brandDropSeq", 0, 0, 2000000000);
            string eventTitle = VRVideoRules.TrimSyncedTitle(ReadString(root, "eventTitle", ""), 80);
            string eventTicker = VRVideoRules.TrimSyncedTitle(ReadString(root, "eventTicker", ""), 160);
            int displaySeq = ReadInt(root, "displaySeq", 0, 0, 2000000000);
            string displayPinTag = ReadString(root, "displayPinTag", "");
            int visualizerMode = VRVideoRules.ParseRemoteVisualizerMode(ReadString(root, "visualizerMode", "inherit"));
            int lightshowPreset = VRVideoRules.ParseRemoteLightshowPreset(ReadString(root, "lightshowPreset", "inherit"));
            int stereoMode = VRVideoRules.ParseRemoteStereoMode(ReadString(root, "stereoMode", "inherit"));
            int aspectMode = VRVideoRules.ParseRemoteAspectMode(ReadString(root, "aspectMode", "inherit"));
            int ambilightPreset = VRVideoRules.ParseRemoteAmbilightPreset(ReadString(root, "ambilightPreset", "inherit"));
            int modSeq = ReadInt(root, "moderationSeq", 0, 0, 2000000000);
            string modPinTag = ReadString(root, "moderationPinTag", "");
            string modMatchMode = ReadString(root, "moderationMatchMode", "hash");
            bool modHashMode = modMatchMode.Trim().ToLower() != "plain";
            string modHashSalt = ReadString(root, "moderationHashSalt", "").Trim();
            int spawnProt = VRVideoRules.ParseModerationToggle(ReadString(root, "roomSpawnProtection", "inherit"));
            int boothLock = VRVideoRules.ParseModerationToggle(ReadString(root, "roomControlBoothLock", "inherit"));
            int panicLock = VRVideoRules.ParseModerationToggle(ReadString(root, "roomPanicLockdown", "inherit"));
            int groupCtrlMode = VRVideoRules.ParseGroupControlMode(ReadString(root, "roomGroupControlMode", "inherit"));
            string[] rStaff = ReadStringArray(root, "roomStaff", 32);
            string[] rVip = ReadStringArray(root, "roomVipAutoApprove", 64);
            string[] rBlocked = ReadStringArray(root, "roomBlockedUsers", 128);
            string[] rAdminStaff = ReadStringArray(root, "adminRoomStaff", 32);
            int broadcastSeq = ReadInt(root, "roomBroadcastSeq", 0, 0, 2000000000);
            string broadcastText = VRVideoRules.TrimSyncedTitle(ReadString(root, "roomBroadcastText", ""), 120);
            bool rShutdown = ReadBool(root, "roomShutdown", false);
            string rShutdownReason = VRVideoRules.TrimSyncedTitle(ReadString(root, "roomShutdownReason", ""), 160);
            bool nextMaintActive = ReadBool(root, "maintenanceActive", false);
            string nextMaintMsg = nextMaintActive
                ? VRVideoRules.TrimSyncedTitle(ReadString(root, "maintenanceMessage", ""), 240)
                : "";
            int reactionSeq = ReadInt(root, "reactionSeq", 0, 0, 2000000000);
            string reactionPinTag = ReadString(root, "reactionPinTag", "");
            string lastReactionKind = ReadString(root, "lastReactionKind", "").Trim();

            int cueSeq = ReadInt(root, "cueSeq", 0, 0, 2000000000);
            string cuePinTag = ReadString(root, "cuePinTag", "");
            float fadeSeconds = VRVideoRules.ClampFadeSeconds(ReadFloat(root, "fadeSeconds", 1.5f, 0f, 8.0f));
            float lightIntensity = VRVideoRules.ClampLightIntensity(ReadFloat(root, "lightIntensity", 1.0f, 0f, 2.0f));
            float lightSpeed = VRVideoRules.ClampLightSpeed(ReadFloat(root, "lightSpeed", 1.0f, 0.25f, 3.0f));
            float showBpm = VRVideoRules.ClampShowBpm(ReadFloat(root, "showBpm", 0f, 0f, 220.0f));
            int fixtureMask = VRVideoRules.ClampFixtureMask(ReadInt(root, "fixtureMask", VRVideoRules.FIXTURE_ALL, 0, VRVideoRules.FIXTURE_ALL));
            bool blackoutActive = ReadBool(root, "blackoutActive", false);
            bool curtainActive = ReadBool(root, "curtainActive", false);
            float screenBrightness = VRVideoRules.ClampScreenDimmer(ReadFloat(root, "screenBrightness", 1.0f, 0.1f, 1.5f));
            bool audioDucking = ReadBool(root, "audioDucking", false);
            string countdownTitle = VRVideoRules.TrimSyncedTitle(ReadString(root, "countdownTitle", ""), 60);
            double countdownUntilUnix = ReadDouble(root, "countdownUntilUnix", 0.0);
            int nextSlot = ReadInt(root, "nextSlot", -1, -1, VRVideoRules.MAX_ROOM_SLOTS - 1);
            if (nextSlot < 0)
            {
                DataToken prewarmTok;
                if (root.TryGetValue("nextPrewarmHint", out prewarmTok) && prewarmTok.TokenType == TokenType.DataDictionary)
                {
                    DataDictionary hintDict = prewarmTok.DataDictionary;
                    nextSlot = ReadInt(hintDict, "nextSlot", -1, -1, VRVideoRules.MAX_ROOM_SLOTS - 1);
                    if (nextSlot < 0)
                    {
                        nextSlot = ReadInt(hintDict, "slot", -1, -1, VRVideoRules.MAX_ROOM_SLOTS - 1);
                    }
                }
            }
            bool programMixerEnabled = ReadBool(root, "programMixerEnabled", false);

            int transportSeq = ReadInt(root, "transportSeq", 0, 0, 2000000000);
            bool transportPaused = ReadBool(root, "transportPaused", false);
            float transportPositionSec = ReadFloat(root, "transportPositionSec", 0f, 0f, 864000f);
            double transportUpdatedAtUnix = ReadDouble(root, "transportUpdatedAtUnix", 0.0);
            int transportSeekSeq = ReadInt(root, "transportSeekSeq", 0, 0, 2000000000);
            float transportVolume = VRVideoRules.ClampTransportVolume(ReadFloat(root, "transportVolume", -1f, -1f, 1.0f));
            string transportPinTag = ReadString(root, "transportPinTag", "");

            DataToken itemsTok;
            if (!root.TryGetValue("items", out itemsTok) || itemsTok.TokenType != TokenType.DataList)
            {
                return;
            }

            DataList items = itemsTok.DataList;
            int count = items.Count;
            if (count > VRVideoRules.MAX_ROOM_SLOTS) count = VRVideoRules.MAX_ROOM_SLOTS;

            int[] slots = new int[count];
            int[] dynSlots = new int[count];
            int[] seqs = new int[count];
            string[] titles = new string[count];
            int[] mTypes = new int[count];
            int[] backends = new int[count];
            bool[] hasThumbs = new bool[count];
            bool[] hasSubs = new bool[count];
            string[] submitters = new string[count];
            bool[] playNowFlags = new bool[count];
            string[] pinTags = new string[count];
            int[] pitchSemitones = new int[count];
            float[] playbackSpeeds = new float[count];
            bool[] vocalReduces = new bool[count];
            int[] votes = new int[count];

            int cursor = 0;
            for (int i = 0; i < count; i++)
            {
                DataToken tok = items[i];
                if (tok.TokenType != TokenType.DataDictionary) continue;
                DataDictionary d = tok.DataDictionary;
                int slot = ReadInt(d, "slot", -1, -1, VRVideoRules.MAX_ROOM_SLOTS - 1);
                if (slot < 0) continue;

                slots[cursor] = slot;
                dynSlots[cursor] = ReadInt(d, "dynSlot", -1, -1, VRVideoRules.MAX_DYNAMIC_SLOTS - 1);
                seqs[cursor] = ReadInt(d, "seq", 0, 0, 2000000000);
                titles[cursor] = ReadString(d, "title", "Room #" + (room + 1).ToString() + " Slot " + slot.ToString());
                mTypes[cursor] = VRVideoRules.ParseMediaTypeString(ReadString(d, "mediaType", "video"));
                backends[cursor] = VRVideoRules.ParseBackendString(ReadString(d, "preferredBackend", "auto"), VRVideoRules.BACKEND_AUTO);
                hasThumbs[cursor] = ReadBool(d, "hasThumbnail", false);
                hasSubs[cursor] = ReadBool(d, "hasSubtitles", false);
                submitters[cursor] = ReadString(d, "submittedBy", "");
                playNowFlags[cursor] = ReadBool(d, "playNow", false);
                pinTags[cursor] = ReadString(d, "pinTag", "");
                pitchSemitones[cursor] = ReadInt(d, "pitchSemitones", 0, -4, 4);
                playbackSpeeds[cursor] = ReadFloat(d, "playbackSpeed", 1.0f, 0.5f, 2.0f);
                vocalReduces[cursor] = ReadBool(d, "vocalReduce", false);
                votes[cursor] = ReadInt(d, "votes", 0, 0, 1000000);
                cursor++;
            }

            roomStateId = room;
            roomStateRevision = rev;
            roomStatePinProtected = pinProtected;
            roomStateWorldConnected = worldConnected;
            roomStateLabel = rLabel;
            roomStateHostOnlyControl = hostOnlyControl;
            roomStateEventSyncEnabled = eventSyncEnabled;
            roomStateUpvoteQueueEnabled = upvoteQueueEnabled;
            roomStateEventStartedAtUnix = eventStartedAtUnix;
            roomStateServerNowUnix = serverNowUnix;
            roomStatePollLocalTime = Time.time;
            roomStateBrandingMode = brandingMode;
            roomStateBrandingVersion = brandingVersion;
            roomStateBrandingSeq = brandingSeq;
            roomStateBrandingPinTag = brandingPinTag;
            roomStateBrandingLayout = brandingLayout;
            roomStateVenueMode = venueMode;
            roomStateBrandColorA = brandColorA;
            roomStateBrandColorB = brandColorB;
            roomStateBrandColorSurface = brandColorSurface;
            roomStateBrandingFxPacked = brandingFxPacked;
            roomStateBrandingExtrasPacked = brandingExtrasPacked;
            roomStateBrandDropSeq = brandDropSeq;
            roomStateEventTitle = eventTitle;
            roomStateEventTicker = eventTicker;
            roomStateDisplaySeq = displaySeq;
            roomStateDisplayPinTag = displayPinTag;
            roomStateVisualizerMode = visualizerMode;
            roomStateLightshowPreset = lightshowPreset;
            roomStateStereoMode = stereoMode;
            roomStateAspectMode = aspectMode;
            roomStateAmbilightPreset = ambilightPreset;
            roomStateItemCount = cursor;
            roomStateItemSlots = slots;
            roomStateItemDynSlots = dynSlots;
            roomStateItemSeqs = seqs;
            roomStateItemTitles = titles;
            roomStateItemMediaTypes = mTypes;
            roomStateItemPreferredBackends = backends;
            roomStateItemHasThumbnails = hasThumbs;
            roomStateItemHasSubtitles = hasSubs;
            roomStateItemSubmitters = submitters;
            roomStateItemPlayNow = playNowFlags;
            roomStateItemPinTags = pinTags;
            roomStateItemPitchSemitones = pitchSemitones;
            roomStateItemPlaybackSpeeds = playbackSpeeds;
            roomStateItemVocalReduces = vocalReduces;
            roomStateItemVotes = votes;
            roomModerationSeq = modSeq;
            roomModerationPinTag = modPinTag;
            roomModerationHashMode = modHashMode;
            roomModerationHashSalt = modHashSalt;
            roomSpawnProtectionOverride = spawnProt;
            roomControlBoothLockOverride = boothLock;
            roomPanicLockdownOverride = panicLock;
            roomGroupControlMode = groupCtrlMode;
            roomStaffTokens = rStaff;
            roomVipTokens = rVip;
            roomBlockedUsers = rBlocked;
            roomAdminStaffTokens = rAdminStaff;
            roomBroadcastSeq = broadcastSeq;
            roomBroadcastText = broadcastText;
            roomShutdown = rShutdown;
            roomShutdownReason = rShutdownReason;
            roomStateReactionSeq = reactionSeq;
            roomStateReactionPinTag = reactionPinTag;
            roomStateLastReactionKind = lastReactionKind;
            roomStateCueSeq = cueSeq;
            roomStateCuePinTag = cuePinTag;
            roomStateFadeSeconds = fadeSeconds;
            roomStateLightIntensity = lightIntensity;
            roomStateLightSpeed = lightSpeed;
            roomStateShowBpm = showBpm;
            roomStateFixtureMask = fixtureMask;
            roomStateBlackoutActive = blackoutActive;
            roomStateCurtainActive = curtainActive;
            roomStateScreenBrightness = screenBrightness;
            roomStateAudioDucking = audioDucking;
            roomStateCountdownTitle = countdownTitle;
            roomStateCountdownUntilUnix = countdownUntilUnix;
            roomStateNextSlot = nextSlot;
            roomStateProgramMixerEnabled = programMixerEnabled;
            roomStateTransportSeq = transportSeq;
            roomStateTransportPaused = transportPaused;
            roomStateTransportPositionSec = transportPositionSec;
            roomStateTransportUpdatedAtUnix = transportUpdatedAtUnix;
            roomStateTransportSeekSeq = transportSeekSeq;
            roomStateTransportVolume = transportVolume;
            roomStateTransportPinTag = transportPinTag;
            bool prevMaintActive = remoteMaintenanceActive;
            remoteMaintenanceActive = nextMaintActive;
            remoteMaintenanceMessage = nextMaintMsg;
            _lastRoomStateParsedTime = Time.time;

            bool triggeredConfigFetch = false;
            DataToken metaRevsTok;
            if (root.TryGetValue("metaRevs", out metaRevsTok) && metaRevsTok.TokenType == TokenType.DataDictionary)
            {
                _roomMetaRevsSeen = true;
                DataDictionary metaRevs = metaRevsTok.DataDictionary;
                int nextCfgRev = ReadInt(metaRevs, "configRev", 0, 0, 2147483647);
                int nextCatRev = ReadInt(metaRevs, "catalogRev", 0, 0, 2147483647);
                int nextSlRev = ReadInt(metaRevs, "serverListsRev", 0, 0, 2147483647);
                int nextModRev = ReadInt(metaRevs, "moderationRev", 0, 0, 2147483647);

                if (VRVideoRules.ShouldRefreshMetaRevision(remoteConfigLoaded, remoteConfigRevision, nextCfgRev) ||
                    VRVideoRules.ShouldRefreshMetaRevision(remoteModerationLoaded, remoteModerationRevision, nextModRev))
                {
                    FetchConfig();
                    triggeredConfigFetch = true;
                }
                if (VRVideoRules.ShouldRefreshMetaRevision(remoteCatalogLoaded, catalogRevision, nextCatRev))
                {
                    FetchCatalog();
                }
                if (VRVideoRules.ShouldRefreshMetaRevision(serverListIndexLoaded, serverListsRevision, nextSlRev))
                {
                    FetchServerListIndex();
                }
            }

            if (prevMaintActive && !nextMaintActive)
            {
                if (!triggeredConfigFetch)
                {
                    FetchConfig();
                }
            }
            if (_desiredRoomQrId == room)
            {
                EnsureRoomQrLoaded(room);
            }

            if (core != null)
            {
                core.OnRemoteMaintenanceUpdated();
                core.HandleRemoteRoomStateUpdated();
            }
        }

        private void ParseSubtitlesJson(string json, int slot, bool isServerList, bool isDynamic)
        {
            DataToken rootToken;
            if (!VRCJson.TryDeserializeFromJson(json, out rootToken) || rootToken.TokenType != TokenType.DataDictionary)
            {
                return;
            }

            DataDictionary root = rootToken.DataDictionary;
            if (!IsSupportedProtocolV1(root)) return;

            string lang = ReadString(root, "lang", "");
            bool isLyrics = ReadBool(root, "isLyrics", false);
            DataToken cuesTok;
            if (!root.TryGetValue("cues", out cuesTok) || cuesTok.TokenType != TokenType.DataList)
            {
                return;
            }

            DataList cueList = cuesTok.DataList;
            int rawCount = cueList.Count;
            if (rawCount > 2500) rawCount = 2500;

            float[] starts = new float[rawCount];
            float[] ends = new float[rawCount];
            string[] texts = new string[rawCount];

            int cursor = 0;
            for (int i = 0; i < rawCount; i++)
            {
                DataToken rowTok = cueList[i];
                if (rowTok.TokenType != TokenType.DataList) continue;
                DataList row = rowTok.DataList;
                if (row.Count < 3) continue;
                if (row[0].TokenType != TokenType.Double ||
                    row[1].TokenType != TokenType.Double ||
                    row[2].TokenType != TokenType.String)
                {
                    continue;
                }

                float s = (float)row[0].Double;
                float e = (float)row[1].Double;
                string txt = row[2].String;
                if (e <= s || string.IsNullOrEmpty(txt)) continue;

                starts[cursor] = s < 0f ? 0f : s;
                ends[cursor] = e;
                texts[cursor] = txt;
                cursor++;
            }

            activeSubLang = lang;
            activeSubSlot = slot;
            activeSubIsServerList = isServerList;
            activeSubIsDynamic = isDynamic;
            activeSubIsLyrics = isLyrics;
            activeSubStarts = starts;
            activeSubEnds = ends;
            activeSubTexts = texts;
            activeSubCount = cursor;

            if (core != null)
            {
                core.HandleRemoteSubtitlesUpdated();
            }
        }

        // ---- API v2 Compact Room State Parser (v3.0.0) ----

        public bool ParseV2CompactRoomStateJson(string json, int fallbackRoomId)
        {
            if (string.IsNullOrEmpty(json))
            {
                return false;
            }

            DataToken rootToken;
            if (!VRCJson.TryDeserializeFromJson(json, out rootToken) || rootToken.TokenType != TokenType.DataDictionary)
            {
                return false;
            }

            DataDictionary root = rootToken.DataDictionary;
            int protoV = ReadInt(root, "v", -1, -1, 100);
            if (protoV != VRVideoRules.V2_PROTOCOL_VERSION)
            {
                return false;
            }

            // Fast-exit on compact v2 heartbeat: {"v":2,"hb":1,"r":room,"rev":rev,"t":serverNowUnix}
            if (ReadInt(root, "hb", 0, 0, 1) != 0 || ReadBool(root, "hb", false))
            {
                _lastRoomStateParsedTime = Time.time;
                return true;
            }

            int room = ReadInt(root, "r", fallbackRoomId, 0, VRVideoRules.MAX_ROOMS - 1);
            int rev = ReadInt(root, "rev", 0, 0, 2000000000);

            // Deduplicate strictly stale revisions on the same room
            if (roomStateId == room && roomStateRevision >= 0 && rev < roomStateRevision)
            {
                return true;
            }

            // Same room & same rev (not first load, not room switched): update freshness + meta/maintenance only
            if (!VRVideoRules.ShouldAcceptV2RoomRevision(roomStateId, roomStateRevision, room, rev))
            {
                _lastRoomStateParsedTime = Time.time;
                ApplyV2MaintenanceAndMetaRevs(root, room, false);
                return true;
            }

            DataToken itemsTok;
            if (!root.TryGetValue("q", out itemsTok) || itemsTok.TokenType != TokenType.DataList)
            {
                return false;
            }

            double serverNowUnix = ReadDouble(root, "t", 0.0);
            bool pinProtected = ReadBool(root, "pin", false);
            bool worldConnected = ReadBool(root, "wc", false);
            string rLabel = ReadString(root, "lbl", "");
            bool hostOnlyControl = ReadBool(root, "ho", false);
            bool eventSyncEnabled = ReadBool(root, "es", false);
            bool upvoteQueueEnabled = ReadBool(root, "uv", false);
            double eventStartedAtUnix = ReadDouble(root, "esa", 0.0);

            // Branding (br)
            int brandingMode = VRVideoRules.BRANDING_GLOBAL;
            string brandingVersion = "";
            int brandingSeq = 0;
            string brandingPinTag = "";
            int brandingLayout = VRVideoRules.BRANDING_LAYOUT_SINGLE;
            int venueMode = VRVideoRules.VENUE_MODE_DEFAULT;
            string brandColorA = "";
            string brandColorB = "";
            string brandColorSurface = "";
            int brandingFxPacked = VRVideoRules.BRANDING_FX_DEFAULT;
            int brandingExtrasPacked = VRVideoRules.BRANDING_EXTRAS_DEFAULT;
            int brandDropSeq = 0;
            string eventTitle = "";
            string eventTicker = "";

            DataToken brTok;
            if (root.TryGetValue("br", out brTok) && brTok.TokenType == TokenType.DataDictionary)
            {
                DataDictionary br = brTok.DataDictionary;
                brandingMode = VRVideoRules.ParseRoomBrandingMode(ReadString(br, "m", "global"));
                brandingVersion = ReadString(br, "v", "");
                brandingSeq = ReadInt(br, "s", 0, 0, 2000000000);
                brandingPinTag = ReadString(br, "p", "");
                brandingLayout = VRVideoRules.ParseBrandingLayout(ReadString(br, "l", "single"));
                venueMode = VRVideoRules.ParseVenueMode(ReadString(br, "vm", "default"));
                brandColorA = NormalizeHexColor6(ReadString(br, "ca", ""));
                brandColorB = NormalizeHexColor6(ReadString(br, "cb", ""));
                brandColorSurface = NormalizeHexColor6(ReadString(br, "cs", ""));
                brandingFxPacked = VRVideoRules.SanitizeBrandingFxPacked(
                    ReadInt(br, "fx", VRVideoRules.BRANDING_FX_DEFAULT, 0, 2147483647));
                brandingExtrasPacked = VRVideoRules.SanitizeBrandingExtrasPacked(
                    ReadInt(br, "ex", VRVideoRules.BRANDING_EXTRAS_DEFAULT, 0, 1073741823));
                brandDropSeq = ReadInt(br, "ds", 0, 0, 2000000000);
                eventTitle = VRVideoRules.TrimSyncedTitle(ReadString(br, "tt", ""), 80);
                eventTicker = VRVideoRules.TrimSyncedTitle(ReadString(br, "tk", ""), 160);
            }

            // Display (dp)
            int displaySeq = 0;
            string displayPinTag = "";
            int visualizerMode = -1;
            int lightshowPreset = -1;
            int stereoMode = -1;
            int aspectMode = -1;
            int ambilightPreset = -1;

            DataToken dpTok;
            if (root.TryGetValue("dp", out dpTok) && dpTok.TokenType == TokenType.DataDictionary)
            {
                DataDictionary dp = dpTok.DataDictionary;
                displaySeq = ReadInt(dp, "s", 0, 0, 2000000000);
                displayPinTag = ReadString(dp, "p", "");
                visualizerMode = VRVideoRules.ParseRemoteVisualizerMode(ReadString(dp, "vis", "inherit"));
                lightshowPreset = VRVideoRules.ParseRemoteLightshowPreset(ReadString(dp, "ls", "inherit"));
                stereoMode = VRVideoRules.ParseRemoteStereoMode(ReadString(dp, "st", "inherit"));
                aspectMode = VRVideoRules.ParseRemoteAspectMode(ReadString(dp, "as", "inherit"));
                ambilightPreset = VRVideoRules.ParseRemoteAmbilightPreset(ReadString(dp, "am", "inherit"));
            }

            // Moderation (md)
            int modSeq = 0;
            string modPinTag = "";
            bool modHashMode = true;
            string modHashSalt = "";
            int spawnProt = VRVideoRules.MOD_TOGGLE_INHERIT;
            int boothLock = VRVideoRules.MOD_TOGGLE_INHERIT;
            int panicLock = VRVideoRules.MOD_TOGGLE_INHERIT;
            int groupCtrlMode = VRVideoRules.GROUP_CONTROL_INHERIT;
            string[] rStaff = new string[0];
            string[] rVip = new string[0];
            string[] rBlocked = new string[0];
            string[] rAdminStaff = new string[0];
            int broadcastSeq = 0;
            string broadcastText = "";
            bool rShutdown = false;
            string rShutdownReason = "";

            DataToken mdTok;
            if (root.TryGetValue("md", out mdTok) && mdTok.TokenType == TokenType.DataDictionary)
            {
                DataDictionary md = mdTok.DataDictionary;
                modSeq = ReadInt(md, "s", 0, 0, 2000000000);
                modPinTag = ReadString(md, "p", "");
                string modMatchMode = ReadString(md, "mm", "hash");
                modHashMode = modMatchMode.Trim().ToLower() != "plain";
                modHashSalt = ReadString(md, "hs", "").Trim();
                spawnProt = VRVideoRules.ParseModerationToggle(ReadString(md, "sp", "inherit"));
                boothLock = VRVideoRules.ParseModerationToggle(ReadString(md, "cb", "inherit"));
                panicLock = VRVideoRules.ParseModerationToggle(ReadString(md, "pl", "inherit"));
                groupCtrlMode = VRVideoRules.ParseGroupControlMode(ReadString(md, "gc", "inherit"));
                rStaff = ReadStringArray(md, "st", 32);
                rVip = ReadStringArray(md, "vp", 64);
                rBlocked = ReadStringArray(md, "bl", 128);
                rAdminStaff = ReadStringArray(md, "as", 32);
                broadcastSeq = ReadInt(md, "bs", 0, 0, 2000000000);
                broadcastText = VRVideoRules.TrimSyncedTitle(ReadString(md, "bt", ""), 120);
                rShutdown = ReadBool(md, "sh", false);
                rShutdownReason = VRVideoRules.TrimSyncedTitle(ReadString(md, "sr", ""), 160);
            }

            // Audience Reactions (rx)
            int reactionSeq = 0;
            string reactionPinTag = "";
            string lastReactionKind = "";
            DataToken rxTok;
            if (root.TryGetValue("rx", out rxTok) && rxTok.TokenType == TokenType.DataDictionary)
            {
                DataDictionary rx = rxTok.DataDictionary;
                reactionSeq = ReadInt(rx, "s", 0, 0, 2000000000);
                reactionPinTag = ReadString(rx, "p", "");
                lastReactionKind = ReadString(rx, "k", "").Trim();
            }

            // Show-Design & Mixer (sh)
            int cueSeq = 0;
            string cuePinTag = "";
            float fadeSeconds = 1.5f;
            float lightIntensity = 1.0f;
            float lightSpeed = 1.0f;
            float showBpm = 0f;
            int fixtureMask = VRVideoRules.FIXTURE_ALL;
            bool blackoutActive = false;
            bool curtainActive = false;
            float screenBrightness = 1.0f;
            bool audioDucking = false;
            string countdownTitle = "";
            double countdownUntilUnix = 0.0;
            int nextSlot = -1;
            bool programMixerEnabled = false;

            DataToken shTok;
            if (root.TryGetValue("sh", out shTok) && shTok.TokenType == TokenType.DataDictionary)
            {
                DataDictionary sh = shTok.DataDictionary;
                cueSeq = ReadInt(sh, "s", 0, 0, 2000000000);
                cuePinTag = ReadString(sh, "p", "");
                fadeSeconds = VRVideoRules.ClampFadeSeconds(ReadFloat(sh, "f", 1.5f, 0f, 8.0f));
                lightIntensity = VRVideoRules.ClampLightIntensity(ReadFloat(sh, "li", 1.0f, 0f, 2.0f));
                lightSpeed = VRVideoRules.ClampLightSpeed(ReadFloat(sh, "ls", 1.0f, 0.25f, 3.0f));
                showBpm = VRVideoRules.ClampShowBpm(ReadFloat(sh, "bpm", 0f, 0f, 220.0f));
                fixtureMask = VRVideoRules.ClampFixtureMask(ReadInt(sh, "fm", VRVideoRules.FIXTURE_ALL, 0, VRVideoRules.FIXTURE_ALL));
                blackoutActive = ReadBool(sh, "bo", false);
                curtainActive = ReadBool(sh, "cu", false);
                screenBrightness = VRVideoRules.ClampScreenDimmer(ReadFloat(sh, "sb", 1.0f, 0.1f, 1.5f));
                audioDucking = ReadBool(sh, "dk", false);
                countdownTitle = VRVideoRules.TrimSyncedTitle(ReadString(sh, "ct", ""), 60);
                countdownUntilUnix = ReadDouble(sh, "cuu", 0.0);
                nextSlot = ReadInt(sh, "ns", -1, -1, VRVideoRules.MAX_ROOM_SLOTS - 1);
                programMixerEnabled = ReadBool(sh, "mx", false);
            }

            // Two-Way Transport (tr)
            int transportSeq = 0;
            bool transportPaused = false;
            float transportPositionSec = 0f;
            double transportUpdatedAtUnix = 0.0;
            int transportSeekSeq = 0;
            float transportVolume = -1f;
            string transportPinTag = "";

            DataToken trTok;
            if (root.TryGetValue("tr", out trTok) && trTok.TokenType == TokenType.DataDictionary)
            {
                DataDictionary tr = trTok.DataDictionary;
                transportSeq = ReadInt(tr, "s", 0, 0, 2000000000);
                transportPaused = ReadBool(tr, "pa", false);
                transportPositionSec = ReadFloat(tr, "pos", 0f, 0f, 864000f);
                transportUpdatedAtUnix = ReadDouble(tr, "at", 0.0);
                transportSeekSeq = ReadInt(tr, "ss", 0, 0, 2000000000);
                transportVolume = VRVideoRules.ClampTransportVolume(ReadFloat(tr, "vol", -1f, -1f, 1.0f));
                transportPinTag = ReadString(tr, "p", "");
            }

            // Compact Queue Items (q)
            DataList items = itemsTok.DataList;
            int count = items.Count;
            if (count > VRVideoRules.MAX_ROOM_SLOTS) count = VRVideoRules.MAX_ROOM_SLOTS;

            int[] slots = new int[count];
            int[] dynSlots = new int[count];
            int[] seqs = new int[count];
            string[] titles = new string[count];
            int[] mTypes = new int[count];
            int[] backends = new int[count];
            bool[] hasThumbs = new bool[count];
            bool[] hasSubs = new bool[count];
            string[] submitters = new string[count];
            bool[] playNowFlags = new bool[count];
            string[] pinTags = new string[count];
            int[] pitchSemitones = new int[count];
            float[] playbackSpeeds = new float[count];
            bool[] vocalReduces = new bool[count];
            int[] votes = new int[count];

            int cursor = 0;
            for (int i = 0; i < count; i++)
            {
                DataToken tok = items[i];
                if (tok.TokenType != TokenType.DataDictionary) continue;
                DataDictionary d = tok.DataDictionary;
                int slot = ReadInt(d, "sl", -1, -1, VRVideoRules.MAX_ROOM_SLOTS - 1);
                if (slot < 0) continue;

                slots[cursor] = slot;
                dynSlots[cursor] = ReadInt(d, "ds", -1, -1, VRVideoRules.MAX_DYNAMIC_SLOTS - 1);
                seqs[cursor] = ReadInt(d, "sq", 0, 0, 2000000000);
                titles[cursor] = ReadString(d, "ti", "Room #" + (room + 1).ToString() + " Slot " + slot.ToString());
                mTypes[cursor] = VRVideoRules.ParseMediaTypeString(ReadString(d, "mt", "video"));
                backends[cursor] = VRVideoRules.ParseBackendString(ReadString(d, "pb", "auto"), VRVideoRules.BACKEND_AUTO);
                hasThumbs[cursor] = ReadBool(d, "ht", false);
                hasSubs[cursor] = ReadBool(d, "hs", false);
                submitters[cursor] = ReadString(d, "by", "");
                playNowFlags[cursor] = ReadBool(d, "pn", false);
                pinTags[cursor] = ReadString(d, "pt", "");
                pitchSemitones[cursor] = ReadInt(d, "pi", 0, -4, 4);
                playbackSpeeds[cursor] = ReadFloat(d, "sp", 1.0f, 0.5f, 2.0f);
                vocalReduces[cursor] = ReadBool(d, "vr", false);
                votes[cursor] = ReadInt(d, "vo", 0, 0, 1000000);
                cursor++;
            }

            roomStateId = room;
            roomStateRevision = rev;
            roomStatePinProtected = pinProtected;
            roomStateWorldConnected = worldConnected;
            roomStateLabel = rLabel;
            roomStateHostOnlyControl = hostOnlyControl;
            roomStateEventSyncEnabled = eventSyncEnabled;
            roomStateUpvoteQueueEnabled = upvoteQueueEnabled;
            roomStateEventStartedAtUnix = eventStartedAtUnix;
            roomStateServerNowUnix = serverNowUnix;
            roomStatePollLocalTime = Time.time;
            roomStateBrandingMode = brandingMode;
            roomStateBrandingVersion = brandingVersion;
            roomStateBrandingSeq = brandingSeq;
            roomStateBrandingPinTag = brandingPinTag;
            roomStateBrandingLayout = brandingLayout;
            roomStateVenueMode = venueMode;
            roomStateBrandColorA = brandColorA;
            roomStateBrandColorB = brandColorB;
            roomStateBrandColorSurface = brandColorSurface;
            roomStateBrandingFxPacked = brandingFxPacked;
            roomStateBrandingExtrasPacked = brandingExtrasPacked;
            roomStateBrandDropSeq = brandDropSeq;
            roomStateEventTitle = eventTitle;
            roomStateEventTicker = eventTicker;
            roomStateDisplaySeq = displaySeq;
            roomStateDisplayPinTag = displayPinTag;
            roomStateVisualizerMode = visualizerMode;
            roomStateLightshowPreset = lightshowPreset;
            roomStateStereoMode = stereoMode;
            roomStateAspectMode = aspectMode;
            roomStateAmbilightPreset = ambilightPreset;
            roomStateItemCount = cursor;
            roomStateItemSlots = slots;
            roomStateItemDynSlots = dynSlots;
            roomStateItemSeqs = seqs;
            roomStateItemTitles = titles;
            roomStateItemMediaTypes = mTypes;
            roomStateItemPreferredBackends = backends;
            roomStateItemHasThumbnails = hasThumbs;
            roomStateItemHasSubtitles = hasSubs;
            roomStateItemSubmitters = submitters;
            roomStateItemPlayNow = playNowFlags;
            roomStateItemPinTags = pinTags;
            roomStateItemPitchSemitones = pitchSemitones;
            roomStateItemPlaybackSpeeds = playbackSpeeds;
            roomStateItemVocalReduces = vocalReduces;
            roomStateItemVotes = votes;
            roomModerationSeq = modSeq;
            roomModerationPinTag = modPinTag;
            roomModerationHashMode = modHashMode;
            roomModerationHashSalt = modHashSalt;
            roomSpawnProtectionOverride = spawnProt;
            roomControlBoothLockOverride = boothLock;
            roomPanicLockdownOverride = panicLock;
            roomGroupControlMode = groupCtrlMode;
            roomStaffTokens = rStaff;
            roomVipTokens = rVip;
            roomBlockedUsers = rBlocked;
            roomAdminStaffTokens = rAdminStaff;
            roomBroadcastSeq = broadcastSeq;
            roomBroadcastText = broadcastText;
            roomShutdown = rShutdown;
            roomShutdownReason = rShutdownReason;
            roomStateReactionSeq = reactionSeq;
            roomStateReactionPinTag = reactionPinTag;
            roomStateLastReactionKind = lastReactionKind;
            roomStateCueSeq = cueSeq;
            roomStateCuePinTag = cuePinTag;
            roomStateFadeSeconds = fadeSeconds;
            roomStateLightIntensity = lightIntensity;
            roomStateLightSpeed = lightSpeed;
            roomStateShowBpm = showBpm;
            roomStateFixtureMask = fixtureMask;
            roomStateBlackoutActive = blackoutActive;
            roomStateCurtainActive = curtainActive;
            roomStateScreenBrightness = screenBrightness;
            roomStateAudioDucking = audioDucking;
            roomStateCountdownTitle = countdownTitle;
            roomStateCountdownUntilUnix = countdownUntilUnix;
            roomStateNextSlot = nextSlot;
            roomStateProgramMixerEnabled = programMixerEnabled;
            roomStateTransportSeq = transportSeq;
            roomStateTransportPaused = transportPaused;
            roomStateTransportPositionSec = transportPositionSec;
            roomStateTransportUpdatedAtUnix = transportUpdatedAtUnix;
            roomStateTransportSeekSeq = transportSeekSeq;
            roomStateTransportVolume = transportVolume;
            roomStateTransportPinTag = transportPinTag;
            _lastRoomStateParsedTime = Time.time;

            ApplyV2MaintenanceAndMetaRevs(root, room, true);

            if (core != null)
            {
                core.OnRemoteMaintenanceUpdated();
                core.HandleRemoteRoomStateUpdated();
            }

            return true;
        }

        private void ApplyV2MaintenanceAndMetaRevs(DataDictionary root, int room, bool callerNotifiesCore)
        {
            bool prevMaintActive = remoteMaintenanceActive;
            string prevMaintMsg = remoteMaintenanceMessage != null ? remoteMaintenanceMessage : "";
            bool nextMaintActive = false;
            string nextMaintMsg = "";

            DataToken mtTok;
            if (root.TryGetValue("mt", out mtTok) && mtTok.TokenType == TokenType.DataDictionary)
            {
                DataDictionary mt = mtTok.DataDictionary;
                nextMaintActive = ReadBool(mt, "a", false);
                if (nextMaintActive)
                {
                    nextMaintMsg = VRVideoRules.TrimSyncedTitle(ReadString(mt, "m", ""), 240);
                }
            }

            remoteMaintenanceActive = nextMaintActive;
            remoteMaintenanceMessage = nextMaintMsg;

            bool triggeredConfigFetch = false;
            DataToken mrTok;
            if (root.TryGetValue("mr", out mrTok) && mrTok.TokenType == TokenType.DataDictionary)
            {
                _roomMetaRevsSeen = true;
                DataDictionary mr = mrTok.DataDictionary;
                int nextCfgRev = ReadInt(mr, "cfg", 0, 0, 2147483647);
                int nextCatRev = ReadInt(mr, "cat", 0, 0, 2147483647);
                int nextSlRev = ReadInt(mr, "sl", 0, 0, 2147483647);
                int nextModRev = ReadInt(mr, "mod", 0, 0, 2147483647);

                if (VRVideoRules.ShouldRefreshMetaRevision(remoteConfigLoaded, remoteConfigRevision, nextCfgRev) ||
                    VRVideoRules.ShouldRefreshMetaRevision(remoteModerationLoaded, remoteModerationRevision, nextModRev))
                {
                    FetchConfig();
                    triggeredConfigFetch = true;
                }
                if (VRVideoRules.ShouldRefreshMetaRevision(remoteCatalogLoaded, catalogRevision, nextCatRev))
                {
                    FetchCatalog();
                }
                if (VRVideoRules.ShouldRefreshMetaRevision(serverListIndexLoaded, serverListsRevision, nextSlRev))
                {
                    FetchServerListIndex();
                }
            }

            if (prevMaintActive && !nextMaintActive && !triggeredConfigFetch)
            {
                FetchConfig();
            }

            if (_desiredRoomQrId == room)
            {
                EnsureRoomQrLoaded(room);
            }

            if (!callerNotifiesCore && core != null &&
                (prevMaintActive != nextMaintActive || prevMaintMsg != nextMaintMsg))
            {
                core.OnRemoteMaintenanceUpdated();
            }
        }

        // ---- DataDictionary Helpers ----

        private static bool IsSupportedProtocolV1(DataDictionary root)
        {
            return IsSupportedProtocolV1OrV2(root);
        }

        private static bool IsSupportedProtocolV1OrV2(DataDictionary root)
        {
            DataToken protoToken;
            if (root.TryGetValue("protocolVersion", out protoToken) && protoToken.TokenType == TokenType.Double)
            {
                int ver = (int)protoToken.Double;
                if (ver != 1 && ver != VRVideoRules.V2_PROTOCOL_VERSION)
                {
                    Debug.LogWarning("[VRVideo] Unsupported remote protocolVersion; keeping local state.");
                    return false;
                }
            }
            return true;
        }

        private static string NormalizeHexColor6(string raw)
        {
            float tmpR;
            float tmpG;
            float tmpB;
            if (!VRVideoRules.TryParseHexColor6(raw, out tmpR, out tmpG, out tmpB))
            {
                return "";
            }
            return raw.Trim();
        }

        private static string ReadString(DataDictionary dict, string key, string fallback)
        {
            DataToken tok;
            if (dict.TryGetValue(key, out tok) && tok.TokenType == TokenType.String)
            {
                return tok.String;
            }
            return fallback;
        }

        private static double ReadDouble(DataDictionary dict, string key, double fallback)
        {
            DataToken tok;
            if (dict.TryGetValue(key, out tok) && tok.TokenType == TokenType.Double)
            {
                double v = tok.Double;
                if (!double.IsNaN(v) && !double.IsInfinity(v))
                {
                    return v;
                }
            }
            return fallback;
        }

        private static float ReadFloat(DataDictionary dict, string key, float fallback, float min, float max)
        {
            DataToken tok;
            if (dict.TryGetValue(key, out tok) && tok.TokenType == TokenType.Double)
            {
                float v = (float)tok.Double;
                if (v < min) return min;
                if (v > max) return max;
                return v;
            }
            return fallback;
        }

        private static int ReadInt(DataDictionary dict, string key, int fallback, int min, int max)
        {
            DataToken tok;
            if (dict.TryGetValue(key, out tok) && tok.TokenType == TokenType.Double)
            {
                int v = (int)tok.Double;
                if (v < min) return min;
                if (v > max) return max;
                return v;
            }
            return fallback;
        }

        private static bool ReadBool(DataDictionary dict, string key, bool fallback)
        {
            DataToken tok;
            if (dict.TryGetValue(key, out tok) && tok.TokenType == TokenType.Boolean)
            {
                return tok.Boolean;
            }
            return fallback;
        }

        private static string[] ReadStringArray(DataDictionary dict, string key, int maxItems)
        {
            DataToken tok;
            if (!dict.TryGetValue(key, out tok) || tok.TokenType != TokenType.DataList)
            {
                return new string[0];
            }

            DataList list = tok.DataList;
            int rawCount = list.Count;
            if (maxItems > 0 && rawCount > maxItems)
            {
                rawCount = maxItems;
            }
            if (rawCount <= 0)
            {
                return new string[0];
            }

            string[] temp = new string[rawCount];
            int valid = 0;
            for (int i = 0; i < rawCount; i++)
            {
                DataToken item = list[i];
                if (item.TokenType == TokenType.String && !string.IsNullOrEmpty(item.String))
                {
                    string trimmed = item.String.Trim();
                    if (trimmed.Length > 0)
                    {
                        temp[valid] = trimmed;
                        valid++;
                    }
                }
            }

            if (valid == rawCount)
            {
                return temp;
            }

            string[] result = new string[valid];
            for (int i = 0; i < valid; i++)
            {
                result[i] = temp[i];
            }
            return result;
        }
    }
}
