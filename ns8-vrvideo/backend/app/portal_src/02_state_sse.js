// ---- DOM References & Shared State ----
var SINGER_STORAGE_KEY = "vrvideo_singer_name";
var LAST_ROOM_STORAGE_KEY = "vrvideo_last_room";
var FAVORITES_STORAGE_KEY = "vrvideo_favorites";
var HISTORY_STORAGE_KEY = "vrvideo_history";
var MAX_FAVORITES = 200;
var MAX_HISTORY = 30;
var REACTION_COOLDOWN_MS = 3000;

var headerRoomBtn = document.getElementById("headerRoomBtn");
var heroBrandMark = document.getElementById("heroBrandMark");
var heroBrandSvg = document.getElementById("heroBrandSvg");
var heroBrandLogoImg = document.getElementById("heroBrandLogoImg");
var heroEventTitlePill = document.getElementById("heroEventTitlePill");
var headerRoomQuickText = document.getElementById("headerRoomQuickText");
var roomQuickPopover = document.getElementById("roomQuickPopover");
var roomQuickInput = document.getElementById("roomQuickInput");
var roomQuickGoBtn = document.getElementById("roomQuickGoBtn");
var hostLockBtn = document.getElementById("hostLockBtn");
var hostLockIcon = document.getElementById("hostLockIcon");
var hostLockLabel = document.getElementById("hostLockLabel");
var infoToggleBtn = document.getElementById("infoToggleBtn");
var universalInfoBanner = document.getElementById("universalInfoBanner");

var navBtnStage = document.getElementById("navBtnStage");
var navBtnDiscover = document.getElementById("navBtnDiscover");
var navBtnDirect = document.getElementById("navBtnDirect");
var navBtnHost = document.getElementById("navBtnHost");
var navHostIcon = document.getElementById("navHostIcon");

var tabBtnRemote = document.getElementById("tabBtnRemote");
var tabBtnRadio = document.getElementById("tabBtnRadio");
var tabBtnLists = document.getElementById("tabBtnLists");
var tabBtnCatalog = document.getElementById("tabBtnCatalog");
var tabBtnRelay = document.getElementById("tabBtnRelay");
var tabRemote = document.getElementById("tabRemote");
var tabRadio = document.getElementById("tabRadio");
var tabLists = document.getElementById("tabLists");
var tabCatalog = document.getElementById("tabCatalog");
var tabRelay = document.getElementById("tabRelay");
var tabHost = document.getElementById("tabHost");

var discoverQuickPills = document.getElementById("discoverQuickPills");
var roomPrevBtn = document.getElementById("roomPrevBtn");
var roomNumberInput = document.getElementById("roomNumberInput");
var roomNextBtn = document.getElementById("roomNextBtn");
var stagePinBar = document.getElementById("stagePinBar");
var stageRoomPinInput = document.getElementById("stageRoomPinInput");
var stagePinApplyBtn = document.getElementById("stagePinApplyBtn");
var stagePinClearBtn = document.getElementById("stagePinClearBtn");
var stagePinStatusPill = document.getElementById("stagePinStatusPill");
var roomPin = document.getElementById("roomPin");
var setPinBtn = document.getElementById("setPinBtn");
var roomLabelInput = document.getElementById("roomLabelInput");
var saveRoomLabelBtn = document.getElementById("saveRoomLabelBtn");
var roomLivePill = document.getElementById("roomLivePill");
var roomSsePill = document.getElementById("roomSsePill");
var roomListenersPill = document.getElementById("roomListenersPill");
var roomLabelTag = document.getElementById("roomLabelTag");
var roomHostBadge = document.getElementById("roomHostBadge");
var roomEventSyncBadge = document.getElementById("roomEventSyncBadge");
var roomUpvoteBadge = document.getElementById("roomUpvoteBadge");
var roomAutoSkipBadge = document.getElementById("roomAutoSkipBadge");
var roomRepeatBadge = document.getElementById("roomRepeatBadge");
var roomAutoDjBadge = document.getElementById("roomAutoDjBadge");

var nowPlayingCard = document.getElementById("nowPlayingCard");
var nowPlayingThumbImg = document.getElementById("nowPlayingThumbImg");
var nowPlayingTitle = document.getElementById("nowPlayingTitle");
var nowPlayingStatusBadge = document.getElementById("nowPlayingStatusBadge");
var nowPlayingMeta = document.getElementById("nowPlayingMeta");
var nowPlayingDedication = document.getElementById("nowPlayingDedication");
var stageTransportDeck = document.getElementById("stageTransportDeck");
var transportTimeCur = document.getElementById("transportTimeCur");
var transportSeekRange = document.getElementById("transportSeekRange");
var transportTimeDur = document.getElementById("transportTimeDur");
var transportRestartBtn = document.getElementById("transportRestartBtn");
var transportPlayPauseBtn = document.getElementById("transportPlayPauseBtn");
var transportNextBtn = document.getElementById("transportNextBtn");
var transportVolumeRange = document.getElementById("transportVolumeRange");
var voteSkipBtn = document.getElementById("voteSkipBtn");
var nowPlayingLyricsBtn = document.getElementById("nowPlayingLyricsBtn");
var nowPlayingLyricsPanel = document.getElementById("nowPlayingLyricsPanel");
var lyricsLangSelect = document.getElementById("lyricsLangSelect");
var nowPlayingLyricsBody = document.getElementById("nowPlayingLyricsBody");
var nowPlayingChaptersWrap = document.getElementById("nowPlayingChaptersWrap");
var nowPlayingErrorBanner = document.getElementById("nowPlayingErrorBanner");
var nowPlayingErrorTitle = document.getElementById("nowPlayingErrorTitle");
var nowPlayingErrorDetail = document.getElementById("nowPlayingErrorDetail");
var nowPlayingRetryBtn = document.getElementById("nowPlayingRetryBtn");
var nowPlayingSkipBtn = document.getElementById("nowPlayingSkipBtn");
var roomAutoSkipNotice = document.getElementById("roomAutoSkipNotice");
var roomAutoSkipNoticeText = document.getElementById("roomAutoSkipNoticeText");
var roomAutoSkipDismissBtn = document.getElementById("roomAutoSkipDismissBtn");
var floatingReactionsLayer = document.getElementById("floatingReactionsLayer");
var previewDrawer = document.getElementById("previewDrawer");
var previewTitle = document.getElementById("previewTitle");
var previewSendStageBtn = document.getElementById("previewSendStageBtn");
var previewCloseBtn = document.getElementById("previewCloseBtn");
var previewMediaEl = document.getElementById("previewMediaEl");
var portalToast = document.getElementById("portalToast");
var portalToastText = document.getElementById("portalToastText");
var portalToastActionBtn = document.getElementById("portalToastActionBtn");
var portalToastSecondaryBtn = document.getElementById("portalToastSecondaryBtn");
var portalToastCloseBtn = document.getElementById("portalToastCloseBtn");
var reactionsBarWrap = document.getElementById("reactionsBarWrap");
var reactionsBar = document.getElementById("reactionsBar");
var reactionCooldownText = document.getElementById("reactionCooldownText");
var reactionBurstBanner = document.getElementById("reactionBurstBanner");
var reactionMsg = document.getElementById("reactionMsg");
var roomPollCard = document.getElementById("roomPollCard");
var roomPollTotal = document.getElementById("roomPollTotal");
var roomPollQuestion = document.getElementById("roomPollQuestion");
var roomPollOptions = document.getElementById("roomPollOptions");
var roomPollMsg = document.getElementById("roomPollMsg");
var roomQueueDuration = document.getElementById("roomQueueDuration");
var shuffleQueueBtn = document.getElementById("shuffleQueueBtn");
var clearErrorItemsBtn = document.getElementById("clearErrorItemsBtn");
var exportSetlistBtn = document.getElementById("exportSetlistBtn");
var quickStartStrip = document.getElementById("quickStartStrip");
var quickStartTabs = document.getElementById("quickStartTabs");
var quickStartCards = document.getElementById("quickStartCards");

var hostGateWrap = document.getElementById("hostGateWrap");
var hostGateDesc = document.getElementById("hostGateDesc");
var hostUnlockPinInput = document.getElementById("hostUnlockPinInput");
var hostUnlockBtn = document.getElementById("hostUnlockBtn");
var hostClaimBtn = document.getElementById("hostClaimBtn");
var hostGateSetPinWrap = document.getElementById("hostGateSetPinWrap");
var hostGateNewPinInput = document.getElementById("hostGateNewPinInput");
var hostGateSetPinBtn = document.getElementById("hostGateSetPinBtn");
var hostGateMsg = document.getElementById("hostGateMsg");
var hostStudioUnlockedWrap = document.getElementById("hostStudioUnlockedWrap");
var hostLockOutBtn = document.getElementById("hostLockOutBtn");
var hostSubBtnRoom = document.getElementById("hostSubBtnRoom");
var hostSubBtnBranding = document.getElementById("hostSubBtnBranding");
var hostSubBtnShow = document.getElementById("hostSubBtnShow");
var hostSubBtnMod = document.getElementById("hostSubBtnMod");
var hostSubBtnMixer = document.getElementById("hostSubBtnMixer");
var hostSubPanelRoom = document.getElementById("hostSubPanelRoom");
var hostSubPanelBranding = document.getElementById("hostSubPanelBranding");
var hostSubPanelShow = document.getElementById("hostSubPanelShow");
var hostSubPanelMod = document.getElementById("hostSubPanelMod");
var hostSubPanelMixer = document.getElementById("hostSubPanelMixer");

var stageMonitorBar = document.getElementById("stageMonitorBar");
var stageTimecode = document.getElementById("stageTimecode");
var stageActiveCuePill = document.getElementById("stageActiveCuePill");
var stageTransportPill = document.getElementById("stageTransportPill");
var stageBlackoutBtn = document.getElementById("stageBlackoutBtn");
var stageCurtainBtn = document.getElementById("stageCurtainBtn");
var stageDuckingBtn = document.getElementById("stageDuckingBtn");
var stageQuickCueBar = document.getElementById("stageQuickCueBar");
var stageTransportBar = document.getElementById("stageTransportBar");
var stageTransportPlayBtn = document.getElementById("stageTransportPlayBtn");
var stageTransportPauseBtn = document.getElementById("stageTransportPauseBtn");
var stageTransportSkipBtn = document.getElementById("stageTransportSkipBtn");
var stageTransportRestartBtn = document.getElementById("stageTransportRestartBtn");
var stageMonitorMsg = document.getElementById("stageMonitorMsg");

var hostOnlyToggle = document.getElementById("hostOnlyToggle");
var guestMaxInput = document.getElementById("guestMaxInput");
var eventSyncToggle = document.getElementById("eventSyncToggle");
var upvoteQueueToggle = document.getElementById("upvoteQueueToggle");
var roomAutoSkipToggle = document.getElementById("roomAutoSkipToggle");
var roomRepeatQueueToggle = document.getElementById("roomRepeatQueueToggle");
var roomDiscordNowPlayingToggle = document.getElementById("roomDiscordNowPlayingToggle");
var roomVoteSkipSelect = document.getElementById("roomVoteSkipSelect");
var saveHostPolicyBtn = document.getElementById("saveHostPolicyBtn");
var hostSetlistsWrap = document.getElementById("hostSetlistsWrap");
var hostSetlistNameInput = document.getElementById("hostSetlistNameInput");
var hostSetlistSaveBtn = document.getElementById("hostSetlistSaveBtn");
var hostSetlistList = document.getElementById("hostSetlistList");
var hostSetlistMsg = document.getElementById("hostSetlistMsg");
var hostPollWrap = document.getElementById("hostPollWrap");
var hostPollStatusPill = document.getElementById("hostPollStatusPill");
var hostPollQuestionInput = document.getElementById("hostPollQuestionInput");
var hostPollOpt0 = document.getElementById("hostPollOpt0");
var hostPollOpt1 = document.getElementById("hostPollOpt1");
var hostPollOpt2 = document.getElementById("hostPollOpt2");
var hostPollOpt3 = document.getElementById("hostPollOpt3");
var hostPollStartBtn = document.getElementById("hostPollStartBtn");
var hostPollCloseBtn = document.getElementById("hostPollCloseBtn");
var hostPollMsg = document.getElementById("hostPollMsg");
var reactionsEnabledToggle = document.getElementById("reactionsEnabledToggle");
var guestDspAllowedToggle = document.getElementById("guestDspAllowedToggle");
var saveShowSafetyBtn = document.getElementById("saveShowSafetyBtn");
var showSafetyMsg = document.getElementById("showSafetyMsg");

var roomAutoDjWrap = document.getElementById("roomAutoDjWrap");
var roomAutoDjStatePill = document.getElementById("roomAutoDjStatePill");
var roomAutoDjModeSelect = document.getElementById("roomAutoDjModeSelect");
var roomAutoDjPresetSelect = document.getElementById("roomAutoDjPresetSelect");
var roomAutoDjCustomFields = document.getElementById("roomAutoDjCustomFields");
var roomAutoDjUrlInput = document.getElementById("roomAutoDjUrlInput");
var roomAutoDjTitleInput = document.getElementById("roomAutoDjTitleInput");
var roomAutoDjSaveBtn = document.getElementById("roomAutoDjSaveBtn");
var roomAutoDjOffBtn = document.getElementById("roomAutoDjOffBtn");
var roomAutoDjMsg = document.getElementById("roomAutoDjMsg");

var radioInWorldBadge = document.getElementById("radioInWorldBadge");
var radioValidationBadge = document.getElementById("radioValidationBadge");
var radioTargetRoomBadge = document.getElementById("radioTargetRoomBadge");
var radioSearchForm = document.getElementById("radioSearchForm");
var radioSearchInput = document.getElementById("radioSearchInput");
var radioSearchBtn = document.getElementById("radioSearchBtn");
var radioGenreChips = document.getElementById("radioGenreChips");
var radioValidationChips = document.getElementById("radioValidationChips");
var radioMsg = document.getElementById("radioMsg");
var radioResults = document.getElementById("radioResults");
var radioPager = document.getElementById("radioPager");
var radioPrevBtn = document.getElementById("radioPrevBtn");
var radioPageInfo = document.getElementById("radioPageInfo");
var radioNextBtn = document.getElementById("radioNextBtn");
var searchValidationChips = document.getElementById("searchValidationChips");

var listsCountBadge = document.getElementById("listsCountBadge");
var listsValidationBadge = document.getElementById("listsValidationBadge");
var listsTargetRoomBadge = document.getElementById("listsTargetRoomBadge");
var listsSearchForm = document.getElementById("listsSearchForm");
var listsSearchInput = document.getElementById("listsSearchInput");
var listsSearchBtn = document.getElementById("listsSearchBtn");
var listsRefreshBtn = document.getElementById("listsRefreshBtn");
var listsSourceChips = document.getElementById("listsSourceChips");
var listsValidationChips = document.getElementById("listsValidationChips");
var listsMsg = document.getElementById("listsMsg");
var listsResults = document.getElementById("listsResults");
var listsPager = document.getElementById("listsPager");
var listsPrevBtn = document.getElementById("listsPrevBtn");
var listsPageInfo = document.getElementById("listsPageInfo");
var listsNextBtn = document.getElementById("listsNextBtn");

var roomBrandingWrap = document.getElementById("roomBrandingWrap");
var roomBrandingBadge = document.getElementById("roomBrandingBadge");
var studioLayoutBadge = document.getElementById("studioLayoutBadge");
var roomBrandingModeSelect = document.getElementById("roomBrandingModeSelect");
var roomBrandingPreviewBox = document.getElementById("roomBrandingPreviewBox");
var roomBrandingPreviewImg = document.getElementById("roomBrandingPreviewImg");
var roomBrandingPreviewEmpty = document.getElementById("roomBrandingPreviewEmpty");
var studioLiveThemeBar = document.getElementById("studioLiveThemeBar");
var studioLiveTitleText = document.getElementById("studioLiveTitleText");
var studioLiveVenuePill = document.getElementById("studioLiveVenuePill");
var studioLiveTickerText = document.getElementById("studioLiveTickerText");
var studioTileLogo = document.getElementById("studioTileLogo");
var studioTilePoster = document.getElementById("studioTilePoster");
var studioTileBanner = document.getElementById("studioTileBanner");
var studioPreviewLogo = document.getElementById("studioPreviewLogo");
var studioPreviewPoster = document.getElementById("studioPreviewPoster");
var studioPreviewBanner = document.getElementById("studioPreviewBanner");
var studioEmptyLogo = document.getElementById("studioEmptyLogo");
var studioEmptyPoster = document.getElementById("studioEmptyPoster");
var studioEmptyBanner = document.getElementById("studioEmptyBanner");
var studioFileLogo = document.getElementById("studioFileLogo");
var studioFilePoster = document.getElementById("studioFilePoster");
var studioFileBanner = document.getElementById("studioFileBanner");
var studioClearLogoBtn = document.getElementById("studioClearLogoBtn");
var studioClearPosterBtn = document.getElementById("studioClearPosterBtn");
var studioClearBannerBtn = document.getElementById("studioClearBannerBtn");
var studioVenueChips = document.getElementById("studioVenueChips");
var studioColorAInput = document.getElementById("studioColorAInput");
var studioColorBInput = document.getElementById("studioColorBInput");
var studioColorAHex = document.getElementById("studioColorAHex");
var studioColorBHex = document.getElementById("studioColorBHex");
var studioClearColorsBtn = document.getElementById("studioClearColorsBtn");
var studioPaletteChips = document.getElementById("studioPaletteChips");
var studioEventTitleInput = document.getElementById("studioEventTitleInput");
var studioEventTickerInput = document.getElementById("studioEventTickerInput");
var studioSaveThemeBtn = document.getElementById("studioSaveThemeBtn");
var studioLiveSyncToggle = document.getElementById("studioLiveSyncToggle");
var studioApplyAtlasBtn = document.getElementById("studioApplyAtlasBtn");
var studioLiveActionsBar = document.getElementById("studioLiveActionsBar");
var studioBrandDropKindSelect = document.getElementById("studioBrandDropKindSelect");
var studioBrandDropBtn = document.getElementById("studioBrandDropBtn");
var studioStingerControlsWrap = document.getElementById("studioStingerControlsWrap");
var studioPlayStingerBtn = document.getElementById("studioPlayStingerBtn");
var studioStingerJingleFile = document.getElementById("studioStingerJingleFile");
var studioStingerUploadBtn = document.getElementById("studioStingerUploadBtn");
var studioStingerClearBtn = document.getElementById("studioStingerClearBtn");
var studioStingerJingleBadge = document.getElementById("studioStingerJingleBadge");
var studioBrandKitsDetails = document.getElementById("studioBrandKitsDetails");
var studioKitsCountPill = document.getElementById("studioKitsCountPill");
var studioBrandKitSelect = document.getElementById("studioBrandKitSelect");
var studioKitApplyBtn = document.getElementById("studioKitApplyBtn");
var studioKitExportBtn = document.getElementById("studioKitExportBtn");
var studioKitImportBtn = document.getElementById("studioKitImportBtn");
var studioKitImportFile = document.getElementById("studioKitImportFile");
var studioKitDeleteBtn = document.getElementById("studioKitDeleteBtn");
var studioKitNameInput = document.getElementById("studioKitNameInput");
var studioKitDescInput = document.getElementById("studioKitDescInput");
var studioKitSaveBtn = document.getElementById("studioKitSaveBtn");
var studioExtractColorsBtn = document.getElementById("studioExtractColorsBtn");
var studioTransformSlotTabs = document.getElementById("studioTransformSlotTabs");
var studioScaleLiveStage = document.getElementById("studioScaleLiveStage");
var studioScalePreviewBg = document.getElementById("studioScalePreviewBg");
var studioScalePreviewFgWrap = document.getElementById("studioScalePreviewFgWrap");
var studioScalePreviewImg = document.getElementById("studioScalePreviewImg");
var studioScalePreviewBadge = document.getElementById("studioScalePreviewBadge");
var studioScalePreviewCaption = document.getElementById("studioScalePreviewCaption");
var studioFitModeSelect = document.getElementById("studioFitModeSelect");
var studioFitModeCards = document.getElementById("studioFitModeCards");
var studioZoomRange = document.getElementById("studioZoomRange");
var studioZoomVal = document.getElementById("studioZoomVal");
var studioPaddingCard = document.getElementById("studioPaddingCard");
var studioPaddingRange = document.getElementById("studioPaddingRange");
var studioPaddingVal = document.getElementById("studioPaddingVal");
var studioOffsetXRange = document.getElementById("studioOffsetXRange");
var studioOffsetXVal = document.getElementById("studioOffsetXVal");
var studioOffsetYRange = document.getElementById("studioOffsetYRange");
var studioOffsetYVal = document.getElementById("studioOffsetYVal");
var studioAutoTrimToggle = document.getElementById("studioAutoTrimToggle");
var studioLogoTransparentToggle = document.getElementById("studioLogoTransparentToggle");
var studioFrameStyleChips = document.getElementById("studioFrameStyleChips");
var studioFontStyleChips = document.getElementById("studioFontStyleChips");
var studioPosterModeSelect = document.getElementById("studioPosterModeSelect");
var studioBannerModeSelect = document.getElementById("studioBannerModeSelect");
var studioLineupEditor = document.getElementById("studioLineupEditor");
var studioLineupHeadingInput = document.getElementById("studioLineupHeadingInput");
var studioLineupRows = document.getElementById("studioLineupRows");
var studioLineupAddBtn = document.getElementById("studioLineupAddBtn");
var studioQrRulesEditor = document.getElementById("studioQrRulesEditor");
var studioQrUrlInput = document.getElementById("studioQrUrlInput");
var studioQrLabelInput = document.getElementById("studioQrLabelInput");
var studioRulesFieldsWrap = document.getElementById("studioRulesFieldsWrap");
var studioRulesHeadingInput = document.getElementById("studioRulesHeadingInput");
var studioRulesLinesInput = document.getElementById("studioRulesLinesInput");
var studioCarouselEditor = document.getElementById("studioCarouselEditor");
var studioCarouselIntervalSelect = document.getElementById("studioCarouselIntervalSelect");
var studioPartnersEditor = document.getElementById("studioPartnersEditor");
var studioColorSurfaceInput = document.getElementById("studioColorSurfaceInput");
var studioColorSurfaceHex = document.getElementById("studioColorSurfaceHex");
var studioClearSurfaceColorBtn = document.getElementById("studioClearSurfaceColorBtn");
var studioBrightnessAutoToggle = document.getElementById("studioBrightnessAutoToggle");
var studioBrightnessRange = document.getElementById("studioBrightnessRange");
var studioBrightnessVal = document.getElementById("studioBrightnessVal");
var studioNeonAutoToggle = document.getElementById("studioNeonAutoToggle");
var studioNeonRange = document.getElementById("studioNeonRange");
var studioNeonVal = document.getElementById("studioNeonVal");
var studioFogAutoToggle = document.getElementById("studioFogAutoToggle");
var studioFogRange = document.getElementById("studioFogRange");
var studioFogVal = document.getElementById("studioFogVal");
var studioPhotoWallTilesSelect = document.getElementById("studioPhotoWallTilesSelect");
var studioSignageFxChips = document.getElementById("studioSignageFxChips");
var studioGoboEnabledToggle = document.getElementById("studioGoboEnabledToggle");
var studioGoboRotateToggle = document.getElementById("studioGoboRotateToggle");
var studioWelcomeBannerToggle = document.getElementById("studioWelcomeBannerToggle");
var studioSceneLayerChips = document.getElementById("studioSceneLayerChips");
var roomBrandingFileInput = document.getElementById("roomBrandingFileInput");
var roomBrandingUploadBtn = document.getElementById("roomBrandingUploadBtn");
var roomBrandingResetBtn = document.getElementById("roomBrandingResetBtn");
var roomBrandingPinNote = document.getElementById("roomBrandingPinNote");
var roomBrandingMsg = document.getElementById("roomBrandingMsg");

var roomDisplayStudioWrap = document.getElementById("roomDisplayStudioWrap");
var roomDisplaySeqBadge = document.getElementById("roomDisplaySeqBadge");
var displayVisChips = document.getElementById("displayVisChips");
var displayLightshowChips = document.getElementById("displayLightshowChips");
var displayAmbilightChips = document.getElementById("displayAmbilightChips");
var displayStereoChips = document.getElementById("displayStereoChips");
var displayAspectChips = document.getElementById("displayAspectChips");
var roomDisplayResetBtn = document.getElementById("roomDisplayResetBtn");
var roomDisplayPinNote = document.getElementById("roomDisplayPinNote");
var roomDisplayMsg = document.getElementById("roomDisplayMsg");

var showDirectorWrap = document.getElementById("showDirectorWrap");
var showCueSeqBadge = document.getElementById("showCueSeqBadge");
var showPrewarmBadge = document.getElementById("showPrewarmBadge");
var showCueNameInput = document.getElementById("showCueNameInput");
var showCueDeckGrid = document.getElementById("showCueDeckGrid");
var showFadeRange = document.getElementById("showFadeRange");
var showFadeValue = document.getElementById("showFadeValue");
var showLightIntensityRange = document.getElementById("showLightIntensityRange");
var showLightIntensityValue = document.getElementById("showLightIntensityValue");
var showLightSpeedRange = document.getElementById("showLightSpeedRange");
var showLightSpeedValue = document.getElementById("showLightSpeedValue");
var showScreenDimmerRange = document.getElementById("showScreenDimmerRange");
var showScreenDimmerValue = document.getElementById("showScreenDimmerValue");
var showTapBpmBtn = document.getElementById("showTapBpmBtn");
var showBpmInput = document.getElementById("showBpmInput");
var showBpmApplyBtn = document.getElementById("showBpmApplyBtn");
var showBpmOffBtn = document.getElementById("showBpmOffBtn");
var showFixtureChips = document.getElementById("showFixtureChips");
var showBlackoutBtn = document.getElementById("showBlackoutBtn");
var showCurtainBtn = document.getElementById("showCurtainBtn");
var showDuckingBtn = document.getElementById("showDuckingBtn");
var showApplyEngineBtn = document.getElementById("showApplyEngineBtn");
var showCountdownRemainingBadge = document.getElementById("showCountdownRemainingBadge");
var showCountdownTitleInput = document.getElementById("showCountdownTitleInput");
var showCountdownSecondsInput = document.getElementById("showCountdownSecondsInput");
var showCountdownStartBtn = document.getElementById("showCountdownStartBtn");
var showCountdownClearBtn = document.getElementById("showCountdownClearBtn");
var showDirectorMsg = document.getElementById("showDirectorMsg");

var mixerDisabledNotice = document.getElementById("mixerDisabledNotice");
var mixerStudioWrap = document.getElementById("mixerStudioWrap");
var mixerStatusPill = document.getElementById("mixerStatusPill");
var mixerToggleBtn = document.getElementById("mixerToggleBtn");
var mixerProgramUrlWrap = document.getElementById("mixerProgramUrlWrap");
var mixerProgramUrlInput = document.getElementById("mixerProgramUrlInput");
var mixerCopyProgramUrlBtn = document.getElementById("mixerCopyProgramUrlBtn");
var mixerLastErrorBar = document.getElementById("mixerLastErrorBar");
var mixerDeckACard = document.getElementById("mixerDeckACard");
var mixerDeckARoleBadge = document.getElementById("mixerDeckARoleBadge");
var mixerDeckAStatusBadge = document.getElementById("mixerDeckAStatusBadge");
var mixerDeckACodecBadge = document.getElementById("mixerDeckACodecBadge");
var mixerDeckAPreviewBox = document.getElementById("mixerDeckAPreviewBox");
var mixerDeckAPreviewImg = document.getElementById("mixerDeckAPreviewImg");
var mixerDeckAPreviewEmpty = document.getElementById("mixerDeckAPreviewEmpty");
var mixerDeckATitle = document.getElementById("mixerDeckATitle");
var mixerDeckAUrlInput = document.getElementById("mixerDeckAUrlInput");
var mixerDeckAPreloadBtn = document.getElementById("mixerDeckAPreloadBtn");
var mixerDeckAPreloadNextBtn = document.getElementById("mixerDeckAPreloadNextBtn");
var mixerDeckAPflBtn = document.getElementById("mixerDeckAPflBtn");
var mixerDeckBCard = document.getElementById("mixerDeckBCard");
var mixerDeckBRoleBadge = document.getElementById("mixerDeckBRoleBadge");
var mixerDeckBStatusBadge = document.getElementById("mixerDeckBStatusBadge");
var mixerDeckBCodecBadge = document.getElementById("mixerDeckBCodecBadge");
var mixerDeckBPreviewBox = document.getElementById("mixerDeckBPreviewBox");
var mixerDeckBPreviewImg = document.getElementById("mixerDeckBPreviewImg");
var mixerDeckBPreviewEmpty = document.getElementById("mixerDeckBPreviewEmpty");
var mixerDeckBTitle = document.getElementById("mixerDeckBTitle");
var mixerDeckBUrlInput = document.getElementById("mixerDeckBUrlInput");
var mixerDeckBPreloadBtn = document.getElementById("mixerDeckBPreloadBtn");
var mixerDeckBPreloadNextBtn = document.getElementById("mixerDeckBPreloadNextBtn");
var mixerDeckBPflBtn = document.getElementById("mixerDeckBPflBtn");
var mixerPflWrap = document.getElementById("mixerPflWrap");
var mixerPflLabel = document.getElementById("mixerPflLabel");
var mixerPflStopBtn = document.getElementById("mixerPflStopBtn");
var mixerPflPlayer = document.getElementById("mixerPflPlayer");
var mixerTBarRange = document.getElementById("mixerTBarRange");
var mixerTBarValue = document.getElementById("mixerTBarValue");
var mixerMixModeChips = document.getElementById("mixerMixModeChips");
var mixerTransitionStyleSelect = document.getElementById("mixerTransitionStyleSelect");
var mixerTransitionSecInput = document.getElementById("mixerTransitionSecInput");
var mixerTakeBtn = document.getElementById("mixerTakeBtn");
var mixerAudioGainARange = document.getElementById("mixerAudioGainARange");
var mixerAudioGainAVal = document.getElementById("mixerAudioGainAVal");
var mixerMuteABtn = document.getElementById("mixerMuteABtn");
var mixerAudioGainBRange = document.getElementById("mixerAudioGainBRange");
var mixerAudioGainBVal = document.getElementById("mixerAudioGainBVal");
var mixerMuteBBtn = document.getElementById("mixerMuteBBtn");
var mixerAfvToggle = document.getElementById("mixerAfvToggle");
var mixerMicDuckingBtn = document.getElementById("mixerMicDuckingBtn");
var mixerMsg = document.getElementById("mixerMsg");

var roomMaintenanceBanner = document.getElementById("roomMaintenanceBanner");
var roomMaintenanceMessageText = document.getElementById("roomMaintenanceMessageText");
var roomMaintenanceReconnectText = document.getElementById("roomMaintenanceReconnectText");
var roomShutdownBanner = document.getElementById("roomShutdownBanner");
var roomShutdownReasonText = document.getElementById("roomShutdownReasonText");
var roomShutdownBadge = document.getElementById("roomShutdownBadge");
var roomPanicBadge = document.getElementById("roomPanicBadge");
var roomModerationWrap = document.getElementById("roomModerationWrap");
var roomModSeqBadge = document.getElementById("roomModSeqBadge");
var roomModMatchBadge = document.getElementById("roomModMatchBadge");
var roomModRosterCountBadge = document.getElementById("roomModRosterCountBadge");
var modGroupControlSelect = document.getElementById("modGroupControlSelect");
var modSpawnProtectionSelect = document.getElementById("modSpawnProtectionSelect");
var modControlBoothSelect = document.getElementById("modControlBoothSelect");
var modPanicLockdownSelect = document.getElementById("modPanicLockdownSelect");
var modStaffInput = document.getElementById("modStaffInput");
var modVipInput = document.getElementById("modVipInput");
var modBlockedInput = document.getElementById("modBlockedInput");
var modBroadcastInput = document.getElementById("modBroadcastInput");
var modBroadcastBtn = document.getElementById("modBroadcastBtn");
var modLastBroadcastBar = document.getElementById("modLastBroadcastBar");
var roomPushBox = document.getElementById("roomPushBox");
var roomPushInput = document.getElementById("roomPushInput");
var roomPushBtn = document.getElementById("roomPushBtn");
var roomPushSeqBadge = document.getElementById("roomPushSeqBadge");
var roomPushLastBar = document.getElementById("roomPushLastBar");
var roomPushMsg = document.getElementById("roomPushMsg");
var portalPushToast = document.getElementById("portalPushToast");
var portalPushToastText = document.getElementById("portalPushToastText");
var portalPushToastCloseBtn = document.getElementById("portalPushToastCloseBtn");
var modSaveBtn = document.getElementById("modSaveBtn");
var modResetBtn = document.getElementById("modResetBtn");
var modPinNote = document.getElementById("modPinNote");
var modMsg = document.getElementById("modMsg");

var singerNameInput = document.getElementById("singerNameInput");
var dedicationInput = document.getElementById("dedicationInput");
var clearRoomBtn = document.getElementById("clearRoomBtn");
var pinActionMsg = document.getElementById("pinActionMsg");
var roomBadge = document.getElementById("roomBadge");
var roomBoundBanner = document.getElementById("roomBoundBanner");
var roomBoundLabel = document.getElementById("roomBoundLabel");
var sharedLinkBanner = document.getElementById("sharedLinkBanner");
var sharedLinkPreview = document.getElementById("sharedLinkPreview");
var sharedPlayNowBtn = document.getElementById("sharedPlayNowBtn");
var sharedQueueBtn = document.getElementById("sharedQueueBtn");
var sharedDismissBtn = document.getElementById("sharedDismissBtn");
var liveChannelsCard = document.getElementById("liveChannelsCard");
var liveChannelsList = document.getElementById("liveChannelsList");
var refreshLiveChannelsBtn = document.getElementById("refreshLiveChannelsBtn");
var pinRequiredNote = document.getElementById("pinRequiredNote");
var roomsDisabledNotice = document.getElementById("roomsDisabledNotice");
var searchDisabledNotice = document.getElementById("searchDisabledNotice");
var roomStatusText = document.getElementById("roomStatusText");
var roomRevText = document.getElementById("roomRevText");
var roomQueueItems = document.getElementById("roomQueueItems");
var refreshRoomBtn = document.getElementById("refreshRoomBtn");
var liveSearchForm = document.getElementById("liveSearchForm");
var liveQuery = document.getElementById("liveQuery");
var liveSearchBtn = document.getElementById("liveSearchBtn");
var filterChips = document.getElementById("filterChips");
var filterChipRadio = document.getElementById("filterChipRadio");
var vocalReduceWrap = document.getElementById("vocalReduceWrap");
var vocalReduceToggle = document.getElementById("vocalReduceToggle");
var audioDspWrap = document.getElementById("audioDspWrap");
var dspPitchSelect = document.getElementById("dspPitchSelect");
var dspSpeedSelect = document.getElementById("dspSpeedSelect");
var dspNormalizeToggle = document.getElementById("dspNormalizeToggle");
var dspLockedHint = document.getElementById("dspLockedHint");
var liveUrlHintBar = document.getElementById("liveUrlHintBar");
var directUrlBar = document.getElementById("directUrlBar");
var directTwitchBadge = document.getElementById("directTwitchBadge");
var directSoundcloudBadge = document.getElementById("directSoundcloudBadge");
var directSpotifyBadge = document.getElementById("directSpotifyBadge");
var directRtspBadge = document.getElementById("directRtspBadge");
var directRtmpBadge = document.getElementById("directRtmpBadge");
var directTsBadge = document.getElementById("directTsBadge");
var directM3uBadge = document.getElementById("directM3uBadge");
var directWebBadge = document.getElementById("directWebBadge");
var directPlaylistBadge = document.getElementById("directPlaylistBadge");
var directSpotifyResolveBtn = document.getElementById("directSpotifyResolveBtn");
var directPlaylistResolveBtn = document.getElementById("directPlaylistResolveBtn");
var directUrlPreview = document.getElementById("directUrlPreview");
var directPlayNowBtn = document.getElementById("directPlayNowBtn");
var directSendRoomBtn = document.getElementById("directSendRoomBtn");
var directAddCatalogBtn = document.getElementById("directAddCatalogBtn");
var m3uImportToggleBtn = document.getElementById("m3uImportToggleBtn");
var m3uImportPanel = document.getElementById("m3uImportPanel");
var m3uFileInput = document.getElementById("m3uFileInput");
var m3uFileBtn = document.getElementById("m3uFileBtn");
var m3uResolveTextBtn = document.getElementById("m3uResolveTextBtn");
var m3uClearTextBtn = document.getElementById("m3uClearTextBtn");
var m3uTextInput = document.getElementById("m3uTextInput");
var remoteMsg = document.getElementById("remoteMsg");
var searchResults = document.getElementById("searchResults");
var personalLibraryDetails = document.getElementById("personalLibraryDetails");
var personalLibSummaryCount = document.getElementById("personalLibSummaryCount");
var libTabFavs = document.getElementById("libTabFavs");
var libTabHist = document.getElementById("libTabHist");
var favBatchToolbar = document.getElementById("favBatchToolbar");
var favQueueAllBtn = document.getElementById("favQueueAllBtn");
var favExportBtn = document.getElementById("favExportBtn");
var favImportBtn = document.getElementById("favImportBtn");
var favImportInput = document.getElementById("favImportInput");
var clearHistoryBtn = document.getElementById("clearHistoryBtn");
var personalLibList = document.getElementById("personalLibList");

var directTabUrlInput = document.getElementById("directTabUrlInput");
var directBulkBadge = document.getElementById("directBulkBadge");
var directTabUrlHint = document.getElementById("directTabUrlHint");
var directTabPlayNowBtn = document.getElementById("directTabPlayNowBtn");
var directTabQueueBtn = document.getElementById("directTabQueueBtn");
var directTabMsg = document.getElementById("directTabMsg");
var roomQrImg = document.getElementById("roomQrImg");
var roomShareUrlInput = document.getElementById("roomShareUrlInput");
var copyRoomShareLinkBtn = document.getElementById("copyRoomShareLinkBtn");
var shareRoomLinkBtn = document.getElementById("shareRoomLinkBtn");
var roomOverlayUrlInput = document.getElementById("roomOverlayUrlInput");
var copyRoomOverlayLinkBtn = document.getElementById("copyRoomOverlayLinkBtn");
var qrShareMsg = document.getElementById("qrShareMsg");

var srvEl = document.getElementById("srvInfo");
var verEl = document.getElementById("verBadge");
var donateHeaderEl = document.getElementById("donateLinkHeader");
var donateFooterWrapEl = document.getElementById("donateFooterWrap");
var donateFooterEl = document.getElementById("donateLinkFooter");

// ---- Shared Runtime State ----
var activeNav = "stage";
var lastDiscoverTab = "remote";
var activeHostSubTab = "room";
var hostUnlocked = false;
var requirePinForHostControls = false;
var enableAudienceReactions = true;
var roomReactionsEnabled = true;
var roomGuestDspAllowed = true;
var reactionCooldownUntilMs = 0;
var reactionCooldownTimer = null;
var reactionBurstTimer = null;
var lastReactionSeq = -1;

var activeFilter = "all";
var activeSearchStatus = "all";
var searchDebounceTimer = null;
var lastSearchSeq = 0;
var roomsEnabled = true;
var searchEnabled = true;
var radioDirectoryEnabled = true;
var globalPublishRadioCatalog = true;
var globalRadioCatalogCount = 0;
var globalAutoDjEnabled = false;
var globalAutoDjDefaultTitle = "24/7 Auto-DJ";
var roomAutoDjMode = "global";
var roomAutoDjUrl = "";
var roomAutoDjTitle = "";
var roomAutoDjActive = false;
var roomAutoDjEffectiveTitle = "";
var roomAutoDjBusy = false;
var activeRadioGenre = "top";
var activeRadioStatus = "all";
var radioCurrentPage = 0;
var radioLastPageIndex = 1;
var radioLastPageTotal = 1;
var radioValidationSummary = null;
var radioStationsData = [];
var radioCuratedPresets = [];
var radioTabLoaded = false;
var radioLastLiveAvailable = true;
var radioLastSummaryKind = "none";
var radioSearchSeq = 0;
var radioSearchDebounceTimer = null;
var vocalReductionAvailable = false;
var liveIngestEnabled = true;
var audioDspAvailable = false;
var MAX_ROOM_BRANDING_BYTES = 2 * 1024 * 1024;
var STUDIO_AUTO_RESIZE_THRESHOLD_BYTES = 1536 * 1024;
var MAX_STUDIO_CLIENT_FILE_BYTES = 25 * 1024 * 1024;
var STUDIO_SLOTS = ["logo", "poster", "banner"];
var STUDIO_ALL_SLOTS = ["logo", "poster", "banner", "partner1", "partner2", "partner3", "slide1", "slide2", "slide3", "slide4"];
var STUDIO_VENUE_MODES = ["default", "club", "bar", "cinema", "karaoke", "panel", "expo"];
var STUDIO_SLOT_LIMITS = {
  logo: { maxW: 768, maxH: 768 },
  poster: { maxW: 1280, maxH: 1280 },
  banner: { maxW: 1600, maxH: 800 },
  partner1: { maxW: 768, maxH: 768 },
  partner2: { maxW: 768, maxH: 768 },
  partner3: { maxW: 768, maxH: 768 },
  slide1: { maxW: 1024, maxH: 1024 },
  slide2: { maxW: 1024, maxH: 1024 },
  slide3: { maxW: 1024, maxH: 1024 },
  slide4: { maxW: 1024, maxH: 1024 }
};
var roomBrandingEnabled = true;
var roomBrandingRequirePin = false;
var enableRoomBrandKits = true;
var enableBrandStinger = true;
var configSceneLayerLabels = [];
var roomSceneLayerLabels = [];
var globalIdleBrandingAvailable = false;
var roomBrandingMode = "global";
var roomBrandingLayout = "single";
var roomBrandingVersion = "";
var roomBrandingMediaType = "image/jpeg";
var roomHasCustomBranding = false;
var roomHasStingerJingle = false;
var roomBrandDropSeq = 0;
var roomBrandDropKind = "confetti";
var roomBrandingBusy = false;
var studioBrandKits = [];
var studioBrandKitsLoaded = false;
var studioVenueMode = "default";
var studioBrandColorA = "";
var studioBrandColorB = "";
var studioBrandColorSurface = "";
var studioEventTitle = "";
var studioEventTicker = "";
var studioActiveTransformSlot = "logo";
var studioPendingSlots = { logo: "", poster: "", banner: "", partner1: "", partner2: "", partner3: "", slide1: "", slide2: "", slide3: "", slide4: "" };
var studioPendingDataUrls = { logo: "", poster: "", banner: "", partner1: "", partner2: "", partner3: "", slide1: "", slide2: "", slide3: "", slide4: "" };
var studioClearedSlots = { logo: false, poster: false, banner: false, partner1: false, partner2: false, partner3: false, slide1: false, slide2: false, slide3: false, slide4: false };
var studioSlotBroken = { logo: false, poster: false, banner: false, partner1: false, partner2: false, partner3: false, slide1: false, slide2: false, slide3: false, slide4: false };
var whiteLabelLogoUrl = "";
var whiteLabelLogoBroken = false;
var lastBrandingV2Fingerprint = "";
var studioV2Config = {
  fontStyle: "modern",
  frameStyle: "neon",
  logoBgMode: "studio",
  posterMode: "image",
  bannerMode: "image",
  slotTransforms: {
    logo: { fit: "contain", zoom: 1.0, offsetX: 0.0, offsetY: 0.0, padding: 36, autoTrim: true },
    poster: { fit: "contain", zoom: 1.0, offsetX: 0.0, offsetY: 0.0, padding: 0, autoTrim: false },
    banner: { fit: "contain", zoom: 1.0, offsetX: 0.0, offsetY: 0.0, padding: 0, autoTrim: false }
  },
  boardConfig: {
    lineupHeading: "",
    lineup: [],
    rulesHeading: "",
    rulesLines: [],
    qrUrl: "",
    qrLabel: "",
    partnersHeading: "",
    carouselSources: ["poster", "lineup", "info_qr", "auto"]
  },
  atmosphere: {
    signageEffect: "static",
    roomBrightnessPct: 127,
    neonIntensityPct: 127,
    fogDensityPct: 127,
    goboEnabled: false,
    goboRotate: false
  },
  sceneLayerMask: 0,
  sceneLayerOverrideMask: 0,
  carouselSlides: 0,
  carouselIntervalSec: 15,
  welcomeBannerEnabled: false,
  brandDropKind: "confetti",
  photoWallTileCount: 3
};
var roomDisplayState = {
  visualizerMode: "inherit",
  lightshowPreset: "inherit",
  stereoMode: "inherit",
  aspectMode: "inherit",
  ambilightPreset: "inherit"
};
var roomDisplaySeq = 0;
var roomDisplayBusy = false;
var programMixerAvailable = true;
var maxProgramMixerRooms = 2;
var roomProgramMixerEnabled = false;
var roomProgramMixerUrl = "";
var serverClockOffsetMs = 0;
var stageTickerTimer = null;
var tapBpmTimestamps = [];
var showDirectorBusy = false;
var roomShowState = {
  cueSeq: 0,
  activeCueName: "",
  fadeSeconds: 1.5,
  lightIntensity: 1.0,
  lightSpeed: 1.0,
  showBpm: 0,
  fixtureMask: 31,
  blackoutActive: false,
  curtainActive: false,
  screenBrightness: 1.0,
  audioDucking: false,
  countdownTitle: "",
  countdownUntilUnix: 0,
  cues: [],
  playbackTransport: "playing",
  transportSeq: 0,
  nextSlot: -1,
  nextTitle: "",
  nextPrewarmHint: {},
  eventStartedAtUnix: 0,
  serverNowUnix: 0
};
var mixerBusy = false;
var mixerPreviewTimer = null;
var mixerActivePflDeck = "";
var mixerState = {
  enabled: false,
  activeDeck: "A",
  deckA: { status: "empty", url: "", resolvedUrl: "", title: "", mediaType: "video", duration: 0, videoCodec: "", audioCodec: "", resolution: "", error: "" },
  deckB: { status: "empty", url: "", resolvedUrl: "", title: "", mediaType: "video", duration: 0, videoCodec: "", audioCodec: "", resolution: "", error: "" },
  transitionStyle: "crossfade",
  transitionSeconds: 2.0,
  mixRatio: 0,
  mixMode: "fade",
  afv: true,
  audioGainA: 1.0,
  audioGainB: 1.0,
  muteA: false,
  muteB: false,
  micDucking: false,
  inTransition: false,
  lastError: ""
};
var roomShutdown = false;
var roomShutdownReason = "";
var maintenanceActive = false;
var maintenanceMessage = "";
var maintenanceStartedAtUnix = 0;
var maintenanceExpiresAtUnix = 0;
var maintenanceReconnecting = false;
var DEFAULT_MAINTENANCE_MESSAGE = "Scheduled maintenance: VR-Video backend is updating (~2-5 min brief interruption). Currently playing videos continue; new links will work again shortly.";
var MAINTENANCE_RECONNECT_TEXT = "Backend is restarting during scheduled maintenance \u2014 reconnecting automatically\u2026";
var roomModerationSeq = 0;
var roomModMatchMode = "hash";
var roomGroupControlMode = "inherit";
var roomSpawnProtection = "inherit";
var roomControlBoothLock = "inherit";
var roomPanicLockdown = "inherit";
var roomStaffCount = 0;
var roomVipCount = 0;
var roomBlockedCount = 0;
var roomBroadcastSeq = 0;
var roomBroadcastText = "";
var lastSeenPushToastSeq = -1;
var pushToastTimer = null;
var roomModBusy = false;
var modListTouched = { staff: false, vip: false, blocked: false };
var studioThemeTouched = false;
var communityPasscodeRequired = false;
var activeRoomPin = "";
var activeRoomLabel = "";
var roomPinProtected = false;
var roomHostOnlyControl = false;
var roomEventSyncEnabled = false;
var roomUpvoteQueueEnabled = false;
var roomAutoSkipOnError = false;
var roomLastAutoSkipNotice = "";
var roomLastAutoSkipAt = "";
var dismissedAutoSkipKey = "";
var lastAutoSkipKeySeen = "";
var autoSkipShownOnSeq = -1;
var currentActiveStageSeq = -1;
var currentActiveDynSlot = -1;
var stageRetryInFlight = false;
var stageBrokenThumbUrl = "";
var votedSeqsByRoom = {};
var votedSkipByRoomSeq = {};
var votedPollByRoom = {};
var roomActiveListeners = 0;
var roomVoteSkipThreshold = 0;
var roomRepeatQueue = false;
var roomDiscordNowPlaying = false;
var roomSavedSetlists = [];
var roomActivePoll = null;
var roomRecentPlayed = [];
var roomTransportState = {
  seq: 0,
  paused: false,
  positionSec: 0,
  updatedAtUnix: 0,
  seekSeq: 0,
  volume: -1,
  durationSec: 0,
  isLive: false
};
var transportSeekDragging = false;
var stageTransportClockTimer = null;
var activeLyricsDynSlot = -1;
var activeLyricsCues = [];
var activeLyricsOpen = false;
var activeLyricsCueIndex = -1;
var lyricsFetchSeq = 0;
var activePreviewEntry = null;
var quickStartData = null;
var quickStartLoaded = false;
var activeQuickStartTab = "topCharts";
var pendingSharedLink = null;
var liveChannelsData = [];
var activeQueueActionBtns = [];
var activeSearchFavBtns = [];
var activeCatalogFavBtns = [];
var activePlaylistQueueAllBtns = [];
var lastRoomStateData = null;
var lastRoomStateStatus = "checking";
var lastRoomStateFingerprint = "";
var roomPollInFlight = false;
var lastRoomFetchAtMs = 0;
var ROOM_SYNC_POLL_INTERVAL_MS = 5000;
var roomLivePollTimer = null;
var lastSearchState = { mode: "flat", items: [], series: [], spotify: null, playlist: null, query: "" };
var lastSearchSummary = { kind: "none", count: 0, warnings: [] };
var activePersonalLibTab = "favorites";
var localFavorites = [];
var localHistory = [];
var lastHealthData = null;
var lastHealthFailed = false;

var listsIndexData = null;
var listsTabLoaded = false;
var activeListId = "all";
var activeListValidation = "all";
var listsCurrentPage = 0;
var listsPageCache = {};
var listsSearchSeq = 0;
var listsSearchDebounceTimer = null;
var listsLastItems = [];
var listsLastSummaryKind = "none";
var listsLastSummaryCount = 0;
var listsLastMatchedTotal = 0;
var listsLastPageIndex = 1;
var listsLastPageTotal = 1;

var sseSource = null;
var sseConnected = false;
var sseRoomId = -1;
var lastSseEventAtMs = 0;
var sseReconnectTimer = null;
var sseErrorCount = 0;

// ---- Navigation & 4-Tab Switching ----
function syncBodyNavAttr(navName) {
  if (typeof document !== "undefined" && document && document.body && typeof document.body.setAttribute === "function") {
    document.body.setAttribute("data-nav", navName);
  }
}

function setNav(navName) {
  var next = (navName === "discover" || navName === "direct" || navName === "host") ? navName : "stage";
  activeNav = next;
  syncBodyNavAttr(next);
  if (navBtnStage) navBtnStage.classList.toggle("active", next === "stage");
  if (navBtnDiscover) navBtnDiscover.classList.toggle("active", next === "discover");
  if (navBtnDirect) navBtnDirect.classList.toggle("active", next === "direct");
  if (navBtnHost) navBtnHost.classList.toggle("active", next === "host");
  if (next === "stage") {
    setTab("remote", { keepNav: true });
  } else if (next === "discover") {
    setTab(lastDiscoverTab || "remote", { keepNav: true });
  } else if (next === "direct") {
    setTab("relay", { keepNav: true });
  } else if (next === "host") {
    setTab("host", { keepNav: true });
  }
  if (typeof syncMixerPreviewPolling === "function") syncMixerPreviewPolling();
}

function setTab(which, opts) {
  var keepNav = Boolean(opts && opts.keepNav);
  var isRem = which === "remote";
  var isRad = which === "radio";
  var isLst = which === "lists";
  var isCat = which === "catalog";
  var isRel = which === "relay";
  var isHst = which === "host";
  if (isRem || isRad || isLst || isCat) {
    lastDiscoverTab = which;
  }
  if (!keepNav) {
    if (isRel) {
      activeNav = "direct";
    } else if (isHst) {
      activeNav = "host";
    } else if (isRad || isLst || isCat) {
      activeNav = "discover";
    } else if (activeNav !== "discover") {
      activeNav = "stage";
    }
    syncBodyNavAttr(activeNav);
    if (navBtnStage) navBtnStage.classList.toggle("active", activeNav === "stage");
    if (navBtnDiscover) navBtnDiscover.classList.toggle("active", activeNav === "discover");
    if (navBtnDirect) navBtnDirect.classList.toggle("active", activeNav === "direct");
    if (navBtnHost) navBtnHost.classList.toggle("active", activeNav === "host");
  }
  if (tabBtnRemote) {
    tabBtnRemote.classList.toggle("active", isRem);
    tabBtnRemote.setAttribute("aria-selected", isRem ? "true" : "false");
  }
  if (tabBtnRadio) {
    tabBtnRadio.classList.toggle("active", isRad);
    tabBtnRadio.setAttribute("aria-selected", isRad ? "true" : "false");
  }
  if (tabBtnLists) {
    tabBtnLists.classList.toggle("active", isLst);
    tabBtnLists.setAttribute("aria-selected", isLst ? "true" : "false");
  }
  if (tabBtnCatalog) {
    tabBtnCatalog.classList.toggle("active", isCat);
    tabBtnCatalog.setAttribute("aria-selected", isCat ? "true" : "false");
  }
  if (tabBtnRelay) {
    tabBtnRelay.classList.toggle("active", isRel);
    tabBtnRelay.setAttribute("aria-selected", isRel ? "true" : "false");
  }
  if (tabRemote) tabRemote.classList.toggle("hidden", !isRem);
  if (tabRadio) tabRadio.classList.toggle("hidden", !isRad);
  if (tabLists) tabLists.classList.toggle("hidden", !isLst);
  if (tabCatalog) tabCatalog.classList.toggle("hidden", !isCat);
  if (tabRelay) tabRelay.classList.toggle("hidden", !isRel);
  if (tabHost) tabHost.classList.toggle("hidden", !isHst);
  if (isRad && !radioTabLoaded && typeof loadRadioStations === "function") {
    loadRadioStations(activeRadioGenre, (radioSearchInput && radioSearchInput.value) || "", false);
  }
  if (isLst && !listsTabLoaded && typeof loadServerListsIndex === "function") {
    loadServerListsIndex(false);
  }
  if (isRel && typeof updateRoomQrShareCard === "function") {
    updateRoomQrShareCard();
  }
}

function setHostSubTab(subName) {
  var next = (subName === "branding" || subName === "show" || subName === "mod" || subName === "mixer") ? subName : "room";
  activeHostSubTab = next;
  var map = [
    { name: "room", btn: hostSubBtnRoom, panel: hostSubPanelRoom },
    { name: "branding", btn: hostSubBtnBranding, panel: hostSubPanelBranding },
    { name: "show", btn: hostSubBtnShow, panel: hostSubPanelShow },
    { name: "mod", btn: hostSubBtnMod, panel: hostSubPanelMod },
    { name: "mixer", btn: hostSubBtnMixer, panel: hostSubPanelMixer }
  ];
  for (var i = 0; i < map.length; i++) {
    var isAct = map[i].name === next;
    if (map[i].btn) {
      map[i].btn.classList.toggle("active", isAct);
      map[i].btn.setAttribute("aria-selected", isAct ? "true" : "false");
    }
    if (map[i].panel) {
      map[i].panel.classList.toggle("hidden", !isAct);
    }
  }
  if (next === "branding" && hostUnlocked && enableRoomBrandKits && typeof loadBrandKits === "function") {
    loadBrandKits({ silent: true });
  }
  if (next === "mixer" && hostUnlocked && programMixerAvailable && typeof loadMixerStatus === "function") {
    loadMixerStatus({ silent: true });
  }
  if (typeof syncMixerPreviewPolling === "function") {
    syncMixerPreviewPolling();
  }
}

if (navBtnStage) navBtnStage.addEventListener("click", function () { setNav("stage"); });
if (navBtnDiscover) navBtnDiscover.addEventListener("click", function () { setNav("discover"); });
if (navBtnDirect) navBtnDirect.addEventListener("click", function () { setNav("direct"); });
if (navBtnHost) navBtnHost.addEventListener("click", function () { setNav("host"); });

if (tabBtnRemote) tabBtnRemote.addEventListener("click", function () { setTab("remote"); });
if (tabBtnRadio) tabBtnRadio.addEventListener("click", function () { setTab("radio"); });
if (tabBtnLists) tabBtnLists.addEventListener("click", function () { setTab("lists"); });
if (tabBtnCatalog) tabBtnCatalog.addEventListener("click", function () { setTab("catalog"); });
if (tabBtnRelay) tabBtnRelay.addEventListener("click", function () { setTab("relay"); });

if (hostSubBtnRoom) hostSubBtnRoom.addEventListener("click", function () { setHostSubTab("room"); });
if (hostSubBtnBranding) hostSubBtnBranding.addEventListener("click", function () { setHostSubTab("branding"); });
if (hostSubBtnShow) hostSubBtnShow.addEventListener("click", function () { setHostSubTab("show"); });
if (hostSubBtnMod) hostSubBtnMod.addEventListener("click", function () { setHostSubTab("mod"); });
if (hostSubBtnMixer) hostSubBtnMixer.addEventListener("click", function () { setHostSubTab("mixer"); });

if (hostLockBtn) {
  hostLockBtn.addEventListener("click", function () {
    setNav("host");
  });
}
if (infoToggleBtn && universalInfoBanner) {
  infoToggleBtn.addEventListener("click", function () {
    var willShow = universalInfoBanner.classList.contains("hidden");
    universalInfoBanner.classList.toggle("hidden", !willShow);
    infoToggleBtn.setAttribute("aria-expanded", willShow ? "true" : "false");
  });
}

// ---- Personal Favorites & History ----
function readStoredList(storageKey, maxLen) {
  try {
    var st = getStorageSafe();
    if (!st || typeof st.getItem !== "function") return [];
    var raw = st.getItem(storageKey);
    if (!raw) return [];
    var parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    var out = [];
    for (var i = 0; i < parsed.length && out.length < maxLen; i++) {
      var it = parsed[i];
      if (!it || typeof it !== "object") continue;
      var u = String(it.url || "").trim();
      if (!u) continue;
      out.push({
        url: u,
        title: String(it.title || u).slice(0, 160),
        artist: String(it.artist || "").slice(0, 120),
        mediaType: normalizeMediaType(it.mediaType || "auto"),
        duration: Number(it.duration || 0) || 0,
        thumbnailUrl: String(it.thumbnailUrl || "").trim()
      });
    }
    return out;
  } catch (_e) {
    return [];
  }
}

function writeStoredList(storageKey, list, maxLen) {
  try {
    var st = getStorageSafe();
    if (st && typeof st.setItem === "function") {
      st.setItem(storageKey, JSON.stringify((list || []).slice(0, maxLen)));
    }
  } catch (_e) {}
}

function isFavoritedUrl(url) {
  var clean = String(url || "").trim();
  if (!clean) return false;
  for (var i = 0; i < localFavorites.length; i++) {
    if (localFavorites[i].url === clean) return true;
  }
  return false;
}

function updateFavButtonVisual(btn, url) {
  if (!btn) return;
  var fav = isFavoritedUrl(url);
  btn.textContent = fav ? "\u2605" : "\u2606";
  btn.classList.toggle("fav-active", fav);
  var lbl = fav ? t("btnFavRemove") : t("btnFavAdd");
  btn.title = lbl;
  if (typeof btn.setAttribute === "function") {
    btn.setAttribute("aria-label", lbl);
    btn.setAttribute("aria-pressed", fav ? "true" : "false");
  }
}

function syncAllFavoriteButtons() {
  for (var i = 0; i < activeSearchFavBtns.length; i++) {
    updateFavButtonVisual(activeSearchFavBtns[i].btn, activeSearchFavBtns[i].url);
  }
  for (var j = 0; j < activeCatalogFavBtns.length; j++) {
    updateFavButtonVisual(activeCatalogFavBtns[j].btn, activeCatalogFavBtns[j].url);
  }
}

function toggleFavoriteEntry(entry) {
  var cleanUrl = String((entry && entry.url) || "").trim();
  if (!cleanUrl) return;
  var next = [];
  var existed = false;
  for (var i = 0; i < localFavorites.length; i++) {
    if (localFavorites[i].url === cleanUrl) {
      existed = true;
    } else {
      next.push(localFavorites[i]);
    }
  }
  if (!existed) {
    next.unshift({
      url: cleanUrl,
      title: String((entry && entry.title) || cleanUrl).slice(0, 160),
      artist: String((entry && entry.artist) || "").slice(0, 120),
      mediaType: normalizeMediaType((entry && entry.mediaType) || "auto"),
      duration: Number((entry && entry.duration) || 0) || 0,
      thumbnailUrl: String((entry && entry.thumbnailUrl) || "").trim()
    });
  }
  localFavorites = next.slice(0, MAX_FAVORITES);
  writeStoredList(FAVORITES_STORAGE_KEY, localFavorites, MAX_FAVORITES);
  syncAllFavoriteButtons();
  renderPersonalLibrary();
}

function recordHistoryEntry(entry) {
  var cleanUrl = String((entry && entry.url) || "").trim();
  if (!cleanUrl) return;
  var next = [];
  for (var i = 0; i < localHistory.length; i++) {
    if (localHistory[i].url !== cleanUrl) {
      next.push(localHistory[i]);
    }
  }
  next.unshift({
    url: cleanUrl,
    title: String((entry && entry.title) || cleanUrl).slice(0, 160),
    artist: String((entry && entry.artist) || "").slice(0, 120),
    mediaType: normalizeMediaType((entry && entry.mediaType) || "auto"),
    duration: Number((entry && entry.duration) || 0) || 0,
    thumbnailUrl: String((entry && entry.thumbnailUrl) || "").trim()
  });
  localHistory = next.slice(0, MAX_HISTORY);
  writeStoredList(HISTORY_STORAGE_KEY, localHistory, MAX_HISTORY);
  renderPersonalLibrary();
}

function removePersonalEntry(kind, url) {
  var cleanUrl = String(url || "").trim();
  if (kind === "favorites") {
    localFavorites = localFavorites.filter(function (it) { return it.url !== cleanUrl; });
    writeStoredList(FAVORITES_STORAGE_KEY, localFavorites, MAX_FAVORITES);
    syncAllFavoriteButtons();
  } else {
    localHistory = localHistory.filter(function (it) { return it.url !== cleanUrl; });
    writeStoredList(HISTORY_STORAGE_KEY, localHistory, MAX_HISTORY);
  }
  renderPersonalLibrary();
}

function createFavoriteToggleButton(entryObj, scope) {
  var favBtn = document.createElement("button");
  favBtn.type = "button";
  favBtn.className = "sec sm fav-btn";
  favBtn.setAttribute("data-role", "fav-toggle");
  var entryUrl = String((entryObj && entryObj.url) || "").trim();
  favBtn.disabled = !entryUrl;
  updateFavButtonVisual(favBtn, entryUrl);
  favBtn.addEventListener("click", function () {
    toggleFavoriteEntry(entryObj);
  });
  if (scope === "catalog") {
    activeCatalogFavBtns.push({ btn: favBtn, url: entryUrl });
  } else {
    activeSearchFavBtns.push({ btn: favBtn, url: entryUrl });
  }
  return favBtn;
}

function renderPersonalLibrary() {
  if (personalLibSummaryCount) {
    personalLibSummaryCount.textContent = String(localFavorites.length) + " \u2605 \u00b7 " + String(localHistory.length);
  }
  var isFavTab = activePersonalLibTab === "favorites";
  if (libTabFavs) {
    libTabFavs.classList.toggle("active", isFavTab);
    libTabFavs.setAttribute("aria-pressed", isFavTab ? "true" : "false");
  }
  if (libTabHist) {
    libTabHist.classList.toggle("active", !isFavTab);
    libTabHist.setAttribute("aria-pressed", !isFavTab ? "true" : "false");
  }
  if (clearHistoryBtn) {
    clearHistoryBtn.classList.toggle("hidden", isFavTab || !localHistory.length);
  }
  if (favBatchToolbar) {
    favBatchToolbar.classList.toggle("hidden", !isFavTab);
  }
  if (favQueueAllBtn) {
    favQueueAllBtn.disabled = !localFavorites.length || isRoomControlBlocked();
  }
  if (favExportBtn) {
    favExportBtn.disabled = !localFavorites.length;
  }
  if (!personalLibList) return;
  clearNode(personalLibList);
  var list = isFavTab ? localFavorites : localHistory;
  if (!list.length) {
    var empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = isFavTab ? t("personalLibFavsEmpty") : t("personalLibHistEmpty");
    personalLibList.appendChild(empty);
    return;
  }
  var rLabel = formatRoomLabel(getSelectedRoom());
  for (var i = 0; i < list.length; i++) {
    (function (it) {
      var row = document.createElement("div");
      row.className = "personal-lib-row";

      var main = document.createElement("div");
      main.className = "item-main";

      var titleLine = document.createElement("div");
      titleLine.className = "item-title";
      var mt = String(it.mediaType || "auto").toLowerCase();
      if (mt !== "auto") {
        var tp = document.createElement("span");
        tp.className = "pill " + (mt === "audio" ? "audio" : (mt === "live" ? "live" : ""));
        tp.textContent = mt.toUpperCase();
        titleLine.appendChild(tp);
      }
      titleLine.appendChild(document.createTextNode(it.title || it.url));
      main.appendChild(titleLine);

      if (it.artist) {
        var meta = document.createElement("div");
        meta.className = "item-meta";
        meta.textContent = it.artist;
        main.appendChild(meta);
      }
      row.appendChild(main);

      var acts = document.createElement("div");
      acts.className = "item-actions";

      acts.appendChild(createPreviewMediaButton(it));

      var pBtn = document.createElement("button");
      pBtn.type = "button";
      pBtn.className = "play-now sm";
      pBtn.textContent = t("btnPlayNow");
      pBtn.title = t("titlePlayNowInRoom", { room: rLabel });
      pBtn.disabled = !roomsEnabled || roomShutdown;
      pBtn.addEventListener("click", function () {
        sendToRoom(it, pBtn, remoteMsg, true);
      });
      acts.appendChild(pBtn);

      var qBtn = document.createElement("button");
      qBtn.type = "button";
      qBtn.className = "primary sm";
      qBtn.textContent = t("btnQueue");
      qBtn.title = t("titleQueueInRoom", { room: rLabel });
      qBtn.disabled = !roomsEnabled || roomShutdown;
      qBtn.addEventListener("click", function () {
        sendToRoom(it, qBtn, remoteMsg, false);
      });
      acts.appendChild(qBtn);

      var rmBtn = document.createElement("button");
      rmBtn.type = "button";
      rmBtn.className = "sec danger sm queue-act-btn";
      rmBtn.textContent = "\u2715";
      rmBtn.title = t("btnRemoveFavTitle");
      rmBtn.setAttribute("aria-label", t("btnRemoveFavTitle"));
      rmBtn.addEventListener("click", function () {
        removePersonalEntry(isFavTab ? "favorites" : "history", it.url);
      });
      acts.appendChild(rmBtn);

      row.appendChild(acts);
      personalLibList.appendChild(row);
    })(list[i]);
  }
}

localFavorites = readStoredList(FAVORITES_STORAGE_KEY, MAX_FAVORITES);
localHistory = readStoredList(HISTORY_STORAGE_KEY, MAX_HISTORY);

if (libTabFavs) {
  libTabFavs.addEventListener("click", function () {
    activePersonalLibTab = "favorites";
    renderPersonalLibrary();
  });
}
if (libTabHist) {
  libTabHist.addEventListener("click", function () {
    activePersonalLibTab = "history";
    renderPersonalLibrary();
  });
}
if (clearHistoryBtn) {
  clearHistoryBtn.addEventListener("click", function () {
    localHistory = [];
    writeStoredList(HISTORY_STORAGE_KEY, localHistory, MAX_HISTORY);
    renderPersonalLibrary();
  });
}

function queueAllFavorites(triggerBtn) {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (!roomsEnabled) {
    showPortalToast(t("errRoomsDisabled"), { kind: "err" });
    return;
  }
  if (roomShutdown) {
    showPortalToast(t("errRoomShutdown"), { kind: "err" });
    return;
  }
  var playable = [];
  for (var i = 0; i < localFavorites.length; i++) {
    var fav = localFavorites[i];
    var favUrl = String((fav && fav.url) || "").trim();
    if (favUrl) playable.push(fav);
  }
  if (!playable.length) return;
  if (triggerBtn) {
    triggerBtn.disabled = true;
    triggerBtn.textContent = t("btnSending");
  }
  var pinVal = getCleanPin();
  var singerVal = getActiveSubmittedBy();
  var queuedCount = 0;
  var idx = 0;

  function finishFavQueue(errMsg) {
    if (triggerBtn) {
      triggerBtn.disabled = !localFavorites.length || isRoomControlBlocked();
      triggerBtn.textContent = t("btnFavQueueAll");
    }
    if (queuedCount > 0) {
      var okTxt = t("msgFavQueuedAll", { count: queuedCount, room: rLabel });
      if (remoteMsg) {
        remoteMsg.className = "msg ok";
        remoteMsg.textContent = okTxt;
      }
      showPortalToast(okTxt, { kind: "ok" });
      triggerHaptic(18);
      loadRoomState();
    } else if (errMsg) {
      if (remoteMsg) {
        remoteMsg.className = "msg err";
        remoteMsg.textContent = errMsg;
      }
      showPortalToast(errMsg, { kind: "err" });
    }
  }

  function nextFav() {
    if (idx >= playable.length) {
      finishFavQueue("");
      return;
    }
    var cur = playable[idx];
    idx += 1;
    var rawThumb = String(cur.thumbnailUrl || "").trim();
    var safeThumb = /^https?:\/\//i.test(rawThumb) ? rawThumb : "";
    var mt = normalizeMediaType(cur.mediaType || "auto");
    var payload = {
      url: String(cur.url || "").trim(),
      title: String(cur.title || "").slice(0, 160),
      artist: String(cur.artist || "").slice(0, 120),
      mediaType: mt,
      pin: pinVal,
      duration: Number(cur.duration || 0) || 0,
      thumbnailUrl: safeThumb,
      submittedBy: singerVal,
      sourceId: "",
      jellyfinItemId: "",
      playNow: false,
      allowDuplicate: true
    };
    if (typeof shouldApplyVocalReduce === "function" && shouldApplyVocalReduce(cur, mt)) {
      payload.vocalReduce = true;
    }
    if (typeof applyDspOptionsToPayload === "function") {
      applyDspOptionsToPayload(payload, mt);
    }
    fetch("/api/v1/rooms/" + roomId + "/enqueue", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    })
      .then(readJsonSafe)
      .then(function (res) {
        if (res.status >= 200 && res.status < 300) {
          queuedCount += 1;
          nextFav();
        } else if (res.status === 403 || res.status === 429) {
          finishFavQueue(extractErrorMsg(res.body, t("errSendRoomFallback", { room: rLabel, status: res.status })));
        } else {
          nextFav();
        }
      })
      .catch(function () {
        finishFavQueue(t("errSendRoomNetwork", { room: rLabel }));
      });
  }
  nextFav();
}

function exportFavoritesJson() {
  if (!localFavorites.length) return;
  var jsonStr = JSON.stringify({ version: 1, favorites: localFavorites }, null, 2);
  try {
    if (typeof Blob === "function" && typeof URL !== "undefined" && typeof URL.createObjectURL === "function") {
      var blob = new Blob([jsonStr], { type: "application/json;charset=utf-8" });
      var objUrl = URL.createObjectURL(blob);
      var link = document.createElement("a");
      link.href = objUrl;
      link.download = "vrvideo-favorites.json";
      if (document.body && typeof document.body.appendChild === "function") {
        document.body.appendChild(link);
        if (typeof link.click === "function") link.click();
        document.body.removeChild(link);
      } else if (typeof link.click === "function") {
        link.click();
      }
      if (typeof URL.revokeObjectURL === "function") {
        setTimeout(function () { URL.revokeObjectURL(objUrl); }, 1000);
      }
    }
  } catch (_expErr) {}
  showPortalToast(t("msgFavExported", { count: localFavorites.length }), { kind: "ok" });
}

function importFavoritesJson(rawJsonText) {
  var parsed = null;
  try {
    parsed = JSON.parse(String(rawJsonText || ""));
  } catch (_parseErr) {
    showPortalToast(t("errFavImportInvalid"), { kind: "err" });
    return 0;
  }
  var arr = Array.isArray(parsed)
    ? parsed
    : ((parsed && Array.isArray(parsed.favorites))
      ? parsed.favorites
      : ((parsed && Array.isArray(parsed.items)) ? parsed.items : null));
  if (!arr) {
    showPortalToast(t("errFavImportInvalid"), { kind: "err" });
    return 0;
  }
  var seen = {};
  var merged = [];
  for (var e = 0; e < localFavorites.length && merged.length < MAX_FAVORITES; e++) {
    var existing = localFavorites[e];
    if (existing && existing.url && !seen[existing.url]) {
      seen[existing.url] = true;
      merged.push(existing);
    }
  }
  var importedCount = 0;
  for (var i = 0; i < arr.length && merged.length < MAX_FAVORITES; i++) {
    var rec = arr[i];
    if (!rec || typeof rec !== "object") continue;
    var validUrl = parsePrefillHttpUrl(rec.url || "");
    if (!validUrl) continue;
    if (seen[validUrl]) continue;
    seen[validUrl] = true;
    var rawThumb = String(rec.thumbnailUrl || "").trim();
    var safeThumb = parsePrefillHttpUrl(rawThumb);
    merged.push({
      url: validUrl,
      title: String(rec.title || validUrl).slice(0, 160),
      artist: String(rec.artist || "").slice(0, 120),
      mediaType: normalizeMediaType(rec.mediaType || "auto"),
      duration: Math.max(0, Number(rec.duration || 0) || 0),
      thumbnailUrl: safeThumb
    });
    importedCount += 1;
  }
  if (importedCount <= 0) {
    showPortalToast(t("errFavImportInvalid"), { kind: "err" });
    return 0;
  }
  localFavorites = merged.slice(0, MAX_FAVORITES);
  writeStoredList(FAVORITES_STORAGE_KEY, localFavorites, MAX_FAVORITES);
  syncAllFavoriteButtons();
  renderPersonalLibrary();
  showPortalToast(t("msgFavImported", { count: importedCount }), { kind: "ok" });
  return importedCount;
}

if (favQueueAllBtn) {
  favQueueAllBtn.addEventListener("click", function () {
    queueAllFavorites(favQueueAllBtn);
  });
}
if (favExportBtn) {
  favExportBtn.addEventListener("click", exportFavoritesJson);
}
if (favImportBtn && favImportInput) {
  favImportBtn.addEventListener("click", function () {
    if (typeof favImportInput.click === "function") favImportInput.click();
  });
  favImportInput.addEventListener("change", function () {
    var file = favImportInput.files && favImportInput.files[0];
    if (!file || typeof FileReader === "undefined") return;
    var reader = new FileReader();
    reader.onload = function () {
      importFavoritesJson(String(reader.result || ""));
      favImportInput.value = "";
    };
    reader.onerror = function () {
      showPortalToast(t("errFavImportInvalid"), { kind: "err" });
      favImportInput.value = "";
    };
    reader.readAsText(file);
  });
}

if (portalToastActionBtn) {
  portalToastActionBtn.addEventListener("click", function () {
    var fn = portalToastActionFn;
    hidePortalToast();
    if (typeof fn === "function") fn();
  });
}
if (portalToastSecondaryBtn) {
  portalToastSecondaryBtn.addEventListener("click", function () {
    var fn = portalToastSecondaryFn;
    hidePortalToast();
    if (typeof fn === "function") fn();
  });
}
if (portalToastCloseBtn) {
  portalToastCloseBtn.addEventListener("click", hidePortalToast);
}

function readStoredSingerName() {
  try {
    var st = getStorageSafe();
    if (st && typeof st.getItem === "function") {
      return String(st.getItem(SINGER_STORAGE_KEY) || "").trim().slice(0, 40);
    }
  } catch (_e) {}
  return "";
}

function writeStoredSingerName(name) {
  try {
    var st = getStorageSafe();
    if (st && typeof st.setItem === "function") {
      st.setItem(SINGER_STORAGE_KEY, String(name || "").trim().slice(0, 40));
    }
  } catch (_e) {}
}

function getActiveSubmittedBy() {
  var singerVal = ((singerNameInput && singerNameInput.value) || "").trim();
  if (singerVal) return singerVal.slice(0, 40);
  var subByEl = document.getElementById("subBy");
  return ((subByEl && subByEl.value) || "").trim().slice(0, 40);
}

function getActiveDedication() {
  return String((dedicationInput && dedicationInput.value) || "").trim().slice(0, 80);
}

function clearActiveDedication() {
  if (dedicationInput) dedicationInput.value = "";
}

// ---- Live Pre-Listen / Video Preview Mini-Player ----
function buildPreviewStreamUrl(rawUrl, mediaType) {
  var clean = String(rawUrl || "").trim();
  if (!clean) return "";
  var normMt = normalizeMediaType(mediaType || "auto");
  var url = "/api/v1/r/pc?u=" + encodeURIComponent(clean);
  if (normMt === "audio") {
    url += "&media=audio";
  }
  return url;
}

function closeMediaPreview() {
  activePreviewEntry = null;
  if (previewMediaEl) {
    if (typeof previewMediaEl.pause === "function") {
      try { previewMediaEl.pause(); } catch (_pErr) {}
    }
    if (typeof previewMediaEl.removeAttribute === "function") {
      previewMediaEl.removeAttribute("src");
    }
    if (typeof previewMediaEl.load === "function") {
      try { previewMediaEl.load(); } catch (_lErr) {}
    }
  }
  if (previewDrawer && previewDrawer.classList) {
    previewDrawer.classList.add("hidden");
  }
}

function openMediaPreview(entry) {
  var rawUrl = String((entry && (entry.url || entry.sourceUrl)) || "").trim();
  if (!rawUrl) return;
  var normMt = normalizeMediaType((entry && entry.mediaType) || "auto");
  var streamUrl = buildPreviewStreamUrl(rawUrl, normMt);
  if (!streamUrl) return;
  activePreviewEntry = {
    url: rawUrl,
    title: String((entry && entry.title) || rawUrl).slice(0, 160),
    artist: String((entry && entry.artist) || "").slice(0, 120),
    mediaType: normMt,
    duration: Number((entry && entry.duration) || 0) || 0,
    thumbnailUrl: String((entry && entry.thumbnailUrl) || "").trim()
  };
  if (previewTitle) {
    previewTitle.textContent = activePreviewEntry.title;
  }
  if (previewSendStageBtn) {
    previewSendStageBtn.disabled = isRoomControlBlocked();
  }
  if (previewMediaEl) {
    previewMediaEl.src = streamUrl;
    if (typeof previewMediaEl.load === "function") {
      try { previewMediaEl.load(); } catch (_plErr) {}
    }
    if (typeof previewMediaEl.play === "function") {
      try {
        var pRes = previewMediaEl.play();
        if (pRes && typeof pRes.catch === "function") {
          pRes.catch(function () {});
        }
      } catch (_ppErr) {}
    }
  }
  if (previewDrawer && previewDrawer.classList) {
    previewDrawer.classList.remove("hidden");
  }
}

function createPreviewMediaButton(entryObj) {
  var btn = document.createElement("button");
  btn.type = "button";
  btn.className = "sec sm preview-btn";
  btn.setAttribute("data-role", "preview-media");
  btn.textContent = "\uD83C\uDFA7";
  var lbl = t("btnPreviewTitle");
  btn.title = lbl;
  if (typeof btn.setAttribute === "function") {
    btn.setAttribute("aria-label", lbl);
  }
  var cleanUrl = String((entryObj && (entryObj.url || entryObj.sourceUrl)) || "").trim();
  btn.disabled = !cleanUrl;
  btn.addEventListener("click", function () {
    openMediaPreview(entryObj);
  });
  return btn;
}

if (previewCloseBtn) {
  previewCloseBtn.addEventListener("click", closeMediaPreview);
}
if (previewSendStageBtn) {
  previewSendStageBtn.addEventListener("click", function () {
    if (!activePreviewEntry) return;
    var snap = activePreviewEntry;
    closeMediaPreview();
    if (typeof sendToRoom === "function") {
      sendToRoom(snap, null, remoteMsg, true);
    }
  });
}

if (singerNameInput) {
  var initialSinger = readStoredSingerName();
  if (initialSinger) {
    singerNameInput.value = initialSinger;
  }
  singerNameInput.addEventListener("input", function () {
    writeStoredSingerName(singerNameInput.value);
  });
}

if (roomNumberInput && !roomNumberInput.value) {
  roomNumberInput.value = "1";
}

function getSelectedRoom() {
  var parsed = parseInt((roomNumberInput && roomNumberInput.value) || "1", 10);
  if (isNaN(parsed) || parsed < 1) return 0;
  if (parsed > MAX_ROOMS) return MAX_ROOMS - 1;
  return parsed - 1;
}

function getPinInputClean() {
  return String((roomPin && roomPin.value) || "").replace(/[^A-Za-z0-9]+/g, "").slice(0, 8);
}

function getStagePinInputClean() {
  return String((stageRoomPinInput && stageRoomPinInput.value) || "").replace(/[^A-Za-z0-9]+/g, "").slice(0, 8);
}

function getCleanPin() {
  var typed = getPinInputClean();
  if (typed) return typed;
  var stageTyped = getStagePinInputClean();
  if (stageTyped) return stageTyped;
  if (activeRoomPin) return activeRoomPin;
  return "";
}

function isRoomControlBlocked() {
  return !roomsEnabled || roomShutdown;
}

function isStageControlLockedByPin() {
  return Boolean((roomPinProtected || roomHostOnlyControl) && getCleanPin().length < 4);
}

function isFullRoomLockedByPin() {
  return Boolean(roomPinProtected && !roomHostOnlyControl && getCleanPin().length < 4);
}

function updateStagePinBarUi() {
  var pinVal = getCleanPin();
  var hasValidPin = pinVal.length >= 4;
  var needsPin = Boolean(roomPinProtected && !hasValidPin);
  if (stagePinBar) {
    stagePinBar.classList.toggle("is-required", needsPin);
    stagePinBar.classList.toggle("is-active", hasValidPin);
  }
  if (stagePinClearBtn) {
    stagePinClearBtn.classList.toggle("hidden", !pinVal);
  }
  if (stagePinStatusPill) {
    stagePinStatusPill.classList.remove("is-required", "is-active");
    if (needsPin) {
      stagePinStatusPill.textContent = t("stagePinBadgeRequired");
      stagePinStatusPill.classList.add("is-required");
      stagePinStatusPill.classList.remove("hidden");
    } else if (hasValidPin) {
      stagePinStatusPill.textContent = roomPinProtected
        ? t("stagePinBadgeActive")
        : t("stagePinBadgeWorldActive");
      stagePinStatusPill.classList.add("is-active");
      stagePinStatusPill.classList.remove("hidden");
    } else {
      stagePinStatusPill.textContent = "";
      stagePinStatusPill.classList.add("hidden");
    }
  }
}

function clearActivePinSession() {
  hostUnlocked = false;
  activeRoomPin = "";
  if (roomPin) roomPin.value = "";
  if (stageRoomPinInput) stageRoomPinInput.value = "";
  if (hostUnlockPinInput) hostUnlockPinInput.value = "";
  updateHostGateUi();
  updateDspLockUi();
  updateStagePinBarUi();
  updateQueueActionLockState();
  if (typeof renderRoomDisplayControls === "function") renderRoomDisplayControls();
  if (typeof renderRoomModerationControls === "function") renderRoomModerationControls();
  if (typeof renderShowDirectorControls === "function") renderShowDirectorControls();
  if (typeof renderProgramMixerState === "function") renderProgramMixerState();
  if (typeof renderReactionsState === "function") renderReactionsState();
  if (typeof renderNowPlayingStage === "function") renderNowPlayingStage(lastRoomStateData);
}

function updateQueueActionLockState() {
  var lockedByPin = isStageControlLockedByPin();
  for (var i = 0; i < activeQueueActionBtns.length; i++) {
    var rec = activeQueueActionBtns[i];
    rec.btn.disabled = isRoomControlBlocked() || rec.seq < 0 || lockedByPin || Boolean(rec.edgeDisabled);
  }
  if (shuffleQueueBtn) {
    var qLen = Array.isArray(lastRoomStateData && lastRoomStateData.items) ? lastRoomStateData.items.length : 0;
    shuffleQueueBtn.disabled = isRoomControlBlocked() || lockedByPin || qLen < 2;
  }
  if (clearErrorItemsBtn) {
    var errCnt = 0;
    var qItems = Array.isArray(lastRoomStateData && lastRoomStateData.items) ? lastRoomStateData.items : [];
    for (var j = 0; j < qItems.length; j++) {
      if (qItems[j] && String(qItems[j].playbackStatus || "").toLowerCase() === "error") errCnt += 1;
    }
    clearErrorItemsBtn.disabled = isRoomControlBlocked() || lockedByPin || errCnt < 1;
  }
  if (clearRoomBtn) {
    var clrLen = Array.isArray(lastRoomStateData && lastRoomStateData.items) ? lastRoomStateData.items.length : 0;
    clearRoomBtn.disabled = isRoomControlBlocked() || lockedByPin || !clrLen;
  }
}

function updateHostGateUi() {
  if (hostGateWrap) {
    hostGateWrap.classList.toggle("hidden", hostUnlocked);
  }
  if (hostStudioUnlockedWrap) {
    hostStudioUnlockedWrap.classList.toggle("hidden", !hostUnlocked);
  }
  if (hostClaimBtn) {
    var canClaimWithoutPin = !roomPinProtected && !requirePinForHostControls;
    hostClaimBtn.classList.toggle("hidden", !canClaimWithoutPin);
  }
  if (hostGateSetPinWrap) {
    var mustSetPinFirst = !roomPinProtected && requirePinForHostControls;
    hostGateSetPinWrap.classList.toggle("hidden", !mustSetPinFirst);
  }
  if (hostLockBtn) {
    hostLockBtn.classList.toggle("unlocked", hostUnlocked);
  }
  if (hostLockIcon) {
    hostLockIcon.textContent = hostUnlocked ? "\uD83D\uDD13" : "\uD83D\uDD12";
  }
  if (navHostIcon) {
    navHostIcon.textContent = hostUnlocked ? "\uD83D\uDD13" : "\uD83D\uDD12";
  }
  if (hostLockLabel) {
    hostLockLabel.textContent = hostUnlocked ? t("hostRoleHost") : t("hostRoleGuest");
  }
}

function updateDspLockUi() {
  var dspAllowed = Boolean(roomGuestDspAllowed || hostUnlocked);
  if (audioDspWrap) {
    audioDspWrap.classList.toggle("hidden", !audioDspAvailable || !dspAllowed);
  }
  if (vocalReduceWrap) {
    vocalReduceWrap.classList.toggle("hidden", !vocalReductionAvailable || !dspAllowed);
  }
  if (dspLockedHint) {
    var showHint = (audioDspAvailable || vocalReductionAvailable) && !dspAllowed;
    dspLockedHint.classList.toggle("hidden", !showHint);
  }
}

if (roomPin) {
  roomPin.addEventListener("input", function () {
    var cleaned = getPinInputClean();
    if (roomPin.value !== cleaned) roomPin.value = cleaned;
    if (stageRoomPinInput && stageRoomPinInput.value !== cleaned) {
      stageRoomPinInput.value = cleaned;
    }
    updateStagePinBarUi();
    updateQueueActionLockState();
    if (typeof renderNowPlayingStage === "function") renderNowPlayingStage(lastRoomStateData);
    if (typeof renderReactionsState === "function") renderReactionsState();
    if (typeof renderRoomDisplayControls === "function") renderRoomDisplayControls();
    if (typeof renderRoomModerationControls === "function") renderRoomModerationControls();
    if (typeof renderShowDirectorControls === "function") renderShowDirectorControls();
    if (typeof renderProgramMixerState === "function") renderProgramMixerState();
  });
}

// ---- Route Binding & Room Labels ----
function parseRoomNumberParam(rawVal) {
  if (rawVal === null || rawVal === undefined) return null;
  var s = String(rawVal).trim();
  if (!/^\d{1,3}$/.test(s)) return null;
  var n = parseInt(s, 10);
  if (n === MAX_ROOMS) return MAX_ROOMS - 1;
  if (n >= 0 && n <= MAX_ROOMS - 1) return n;
  return null;
}

function parseOneBasedRoomParam(rawVal) {
  if (rawVal === null || rawVal === undefined) return null;
  var s = String(rawVal).trim();
  if (!/^\d{1,3}$/.test(s)) return null;
  var n = parseInt(s, 10);
  if (n === 0) return 0;
  if (n >= 1 && n <= MAX_ROOMS) return n - 1;
  return null;
}

function parsePrefillHttpUrl(rawVal) {
  var val = String(rawVal || "").trim();
  if (!val || val.length > 2048 || !/^https?:\/\/\S+$/i.test(val)) return "";
  try {
    var parsed = new URL(val);
    if ((parsed.protocol === "http:" || parsed.protocol === "https:") && parsed.hostname) {
      return val;
    }
  } catch (_e) {
    return "";
  }
  return "";
}

function parsePrefillMediaUrl(rawVal) {
  var val = String(rawVal || "").trim();
  if (!val || val.length > 2048 || !/^(?:https?|rtsps?|rtmps?|srt):\/\/\S+$/i.test(val)) return "";
  try {
    var parsed = new URL(val);
    if (
      (parsed.protocol === "http:" ||
        parsed.protocol === "https:" ||
        parsed.protocol === "rtsp:" ||
        parsed.protocol === "rtsps:" ||
        parsed.protocol === "rtmp:" ||
        parsed.protocol === "rtmps:" ||
        parsed.protocol === "srt:") &&
      parsed.hostname
    ) {
      return val;
    }
  } catch (_e) {
    return "";
  }
  return "";
}

function extractFirstHttpUrl(rawText) {
  var text = String(rawText || "").trim();
  if (!text) return "";
  var match = /https?:\/\/[^\s<>"'`]+/i.exec(text);
  if (!match) return "";
  var candidate = match[0].replace(/[).,;!?]+$/, "");
  return parsePrefillHttpUrl(candidate);
}

function extractFirstMediaUrl(rawText) {
  var text = String(rawText || "").trim();
  if (!text) return "";
  var match = /(?:https?|rtsps?|rtmps?|srt):\/\/[^\s<>"'`]+/i.exec(text);
  if (!match) return "";
  var candidate = match[0].replace(/[).,;!?]+$/, "");
  return parsePrefillMediaUrl(candidate);
}

function readStoredLastRoom() {
  try {
    var st = getStorageSafe();
    if (!st || typeof st.getItem !== "function") return null;
    var raw = st.getItem(LAST_ROOM_STORAGE_KEY);
    if (raw === null || raw === undefined || raw === "") return null;
    return parseRoomNumberParam(raw);
  } catch (_e) {
    return null;
  }
}

function writeStoredLastRoom(roomId) {
  try {
    var st = getStorageSafe();
    if (st && typeof st.setItem === "function") {
      var clamped = Math.max(0, Math.min(MAX_ROOMS - 1, Number(roomId) || 0));
      st.setItem(LAST_ROOM_STORAGE_KEY, String(clamped));
    }
  } catch (_e) {}
}

function updateSharedLinkBanner() {
  if (!sharedLinkBanner) return;
  if (!pendingSharedLink || !pendingSharedLink.url) {
    sharedLinkBanner.classList.add("hidden");
    return;
  }
  var rLabel = formatRoomLabel(getSelectedRoom());
  if (sharedLinkPreview) {
    sharedLinkPreview.textContent = pendingSharedLink.title
      ? (pendingSharedLink.title + " \u2014 " + pendingSharedLink.url)
      : pendingSharedLink.url;
  }
  if (sharedPlayNowBtn && !sharedPlayNowBtn.disabled) {
    sharedPlayNowBtn.textContent = t("btnPlayNowInRoom", { room: rLabel });
    sharedPlayNowBtn.title = t("titlePlayNowInRoom", { room: rLabel });
  }
  if (sharedQueueBtn && !sharedQueueBtn.disabled) {
    sharedQueueBtn.textContent = t("btnQueueInRoom", { room: rLabel });
    sharedQueueBtn.title = t("titleQueueInRoom", { room: rLabel });
  }
  sharedLinkBanner.classList.remove("hidden");
}

function updateRoomLabels() {
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  if (roomBoundLabel) {
    roomBoundLabel.textContent = activeRoomLabel ? (rLabel + " \u00b7 " + activeRoomLabel) : rLabel;
  }
  if (roomBadge) {
    roomBadge.textContent = rLabel;
  }
  if (headerRoomQuickText) {
    headerRoomQuickText.textContent = pad2(roomId + 1) + " \u25be";
  }
  if (roomQuickInput && (!document.activeElement || document.activeElement !== roomQuickInput)) {
    roomQuickInput.value = String(roomId + 1);
  }
  if (roomLabelTag) {
    roomLabelTag.textContent = activeRoomLabel;
    roomLabelTag.classList.toggle("hidden", !activeRoomLabel);
  }
  if (directPlayNowBtn && !directPlayNowBtn.disabled) {
    directPlayNowBtn.textContent = t("btnPlayNowInRoom", { room: rLabel });
  }
  if (directPlayNowBtn) directPlayNowBtn.title = t("titlePlayNowInRoom", { room: rLabel });
  if (directSendRoomBtn && !directSendRoomBtn.disabled) {
    directSendRoomBtn.textContent = t("btnQueue");
  }
  if (directSendRoomBtn) directSendRoomBtn.title = t("titleQueueInRoom", { room: rLabel });
  if (radioTargetRoomBadge) {
    radioTargetRoomBadge.textContent = t("radioTargetRoom", { room: rLabel });
  }
  if (listsTargetRoomBadge) {
    listsTargetRoomBadge.textContent = t("radioTargetRoom", { room: rLabel });
  }
  updateSharedLinkBanner();
  if (typeof renderLiveChannels === "function") renderLiveChannels();
  if (typeof updateRoomQrShareCard === "function") updateRoomQrShareCard();
}

function initRouteBinding() {
  var boundRoom = null;
  var pathname = (typeof window !== "undefined" && window.location && window.location.pathname) || "";
  var shortMatch = /^\/r\/(\d{1,3})\/?$/i.exec(pathname);
  var remoteMatch = /^\/remote\/(\d{1,3})\/?$/i.exec(pathname);
  if (shortMatch) {
    boundRoom = parseOneBasedRoomParam(shortMatch[1]);
  } else if (remoteMatch) {
    boundRoom = parseRoomNumberParam(remoteMatch[1]);
  }
  var searchStr = (typeof window !== "undefined" && window.location && window.location.search) || "";
  var params = new URLSearchParams(searchStr);
  if (boundRoom === null && params.has("room")) {
    boundRoom = parseRoomNumberParam(params.get("room"));
  }
  if (params.has("pin")) {
    var initPin = String(params.get("pin") || "").replace(/[^A-Za-z0-9]+/g, "").slice(0, 8);
    if (roomPin) roomPin.value = initPin;
    if (stageRoomPinInput) stageRoomPinInput.value = initPin;
    if (initPin.length >= 4) {
      activeRoomPin = initPin;
    }
  }

  if (boundRoom !== null) {
    if (roomNumberInput) roomNumberInput.value = String(boundRoom + 1);
    writeStoredLastRoom(boundRoom);
    if (roomBoundBanner) roomBoundBanner.classList.remove("hidden");
    if (roomBadge) roomBadge.classList.remove("hidden");
    setNav("stage");
  } else {
    var storedLastRoom = readStoredLastRoom();
    if (storedLastRoom !== null) {
      if (roomNumberInput) roomNumberInput.value = String(storedLastRoom + 1);
    } else if (roomNumberInput && !roomNumberInput.value) {
      roomNumberInput.value = "1";
    }
    var tabParam = String(params.get("tab") || "").toLowerCase();
    if (tabParam === "radio") {
      setTab("radio");
    } else if (tabParam === "lists") {
      setTab("lists");
    } else if (tabParam === "catalog") {
      setTab("catalog");
    } else if (tabParam === "relay") {
      setTab("relay");
    } else if (tabParam === "host") {
      setTab("host");
    } else {
      setNav("stage");
    }
  }

  var sharedUrlParam = params.get("shared_url") || "";
  var sharedTextParam = params.get("shared_text") || "";
  var sharedTitleParam = String(params.get("shared_title") || "").trim().slice(0, 140);
  var hasSharedParams = params.has("shared_url") || params.has("shared_text") || params.has("shared_title");
  var extractedSharedUrl = extractFirstMediaUrl(sharedUrlParam) || extractFirstMediaUrl(sharedTextParam);

  if (extractedSharedUrl) {
    if (liveQuery) liveQuery.value = extractedSharedUrl;
    if (typeof updateDirectUrlBar === "function") updateDirectUrlBar();
    pendingSharedLink = {
      url: extractedSharedUrl,
      title: sharedTitleParam
    };
    setNav("discover");
    setTab("remote");
  } else if (params.has("url")) {
    var prefillUrl = parsePrefillMediaUrl(params.get("url"));
    if (prefillUrl) {
      if (liveQuery) liveQuery.value = prefillUrl;
      if (typeof updateDirectUrlBar === "function") updateDirectUrlBar();
      if (boundRoom === null && !params.has("tab")) {
        setNav("discover");
        setTab("remote");
      }
    }
  }

  if (hasSharedParams) {
    try {
      if (typeof window !== "undefined" && window.history && typeof window.history.replaceState === "function") {
        params.delete("shared_url");
        params.delete("shared_text");
        params.delete("shared_title");
        var cleanQuery = params.toString();
        var cleanPath = (window.location.pathname || "/")
          + (cleanQuery ? ("?" + cleanQuery) : "")
          + (window.location.hash || "");
        window.history.replaceState({}, "", cleanPath);
      }
    } catch (_histErr) {}
  }

  updateRoomLabels();
}

// ---- Real-Time SSE Client with 5s Polling Fallback ----
function updateSsePill() {
  if (!roomSsePill) return;
  roomSsePill.classList.toggle("live", Boolean(sseConnected));
  roomSsePill.textContent = sseConnected ? t("sseLiveLabel") : t("ssePollingLabel");
}

function disconnectRoomEvents() {
  if (sseReconnectTimer && typeof clearTimeout === "function") {
    clearTimeout(sseReconnectTimer);
    sseReconnectTimer = null;
  }
  if (sseSource) {
    try { sseSource.close(); } catch (_e) {}
    sseSource = null;
  }
  sseConnected = false;
  sseRoomId = -1;
  updateSsePill();
}

function scheduleSseReconnect(targetRoomId) {
  if (sseReconnectTimer && typeof clearTimeout === "function") {
    clearTimeout(sseReconnectTimer);
    sseReconnectTimer = null;
  }
  if (typeof setTimeout !== "function" || typeof EventSource !== "function") return;
  if (!roomsEnabled || roomShutdown) return;
  var delayMs = Math.min(15000, 3000 * Math.pow(2, Math.min(2, sseErrorCount)));
  sseReconnectTimer = setTimeout(function () {
    sseReconnectTimer = null;
    if (getSelectedRoom() === targetRoomId) {
      connectRoomEvents();
    }
  }, delayMs);
}

function buildBrandingV2Fingerprint(data) {
  if (!data || typeof data !== "object") return "";
  try {
    return JSON.stringify({
      cs: data.brandColorSurface || "",
      mt: data.brandingMediaType || "",
      fx: data.brandingFxPacked !== undefined ? data.brandingFxPacked : "",
      ex: data.brandingExtrasPacked !== undefined ? data.brandingExtrasPacked : "",
      ds: data.brandDropSeq !== undefined ? data.brandDropSeq : 0,
      dk: data.brandDropKind || "",
      sj: Boolean(data.hasStingerJingle),
      sl: Array.isArray(data.sceneLayerLabels) ? data.sceneLayerLabels : [],
      st: data.brandingStudio || null
    });
  } catch (_fpErr) {
    return "";
  }
}

function connectRoomEvents() {
  if (typeof EventSource !== "function") {
    updateSsePill();
    return;
  }
  if (!roomsEnabled || roomShutdown) {
    disconnectRoomEvents();
    return;
  }
  var roomId = getSelectedRoom();
  if (sseSource && sseRoomId === roomId) {
    return;
  }
  disconnectRoomEvents();
  sseRoomId = roomId;

  try {
    var es = new EventSource("/api/v1/rooms/" + roomId + "/events");
    sseSource = es;

    es.addEventListener("open", function () {
      if (sseSource !== es || getSelectedRoom() !== roomId) return;
      sseConnected = true;
      sseErrorCount = 0;
      lastSseEventAtMs = Date.now();
      updateSsePill();
    });

    function handleStatePayload(rawStr) {
      if (sseSource !== es || getSelectedRoom() !== roomId) return;
      lastSseEventAtMs = Date.now();
      sseConnected = true;
      updateSsePill();
      try {
        var payload = JSON.parse(rawStr || "{}");
        var stateObj = (payload && payload.state && typeof payload.state === "object") ? payload.state : payload;
        if (stateObj && typeof stateObj === "object" && (Array.isArray(stateObj.items) || typeof stateObj.revision === "number")) {
          if (typeof buildRoomStateFingerprint === "function" && typeof renderRoomQueue === "function") {
            var nextFp = buildRoomStateFingerprint(stateObj);
            var nextV2Fp = buildBrandingV2Fingerprint(stateObj);
            if (lastRoomStateStatus !== "loaded" || nextFp !== lastRoomStateFingerprint || nextV2Fp !== lastBrandingV2Fingerprint) {
              lastBrandingV2Fingerprint = nextV2Fp;
              renderRoomQueue(stateObj, { silent: true });
            } else {
              lastRoomStateData = stateObj;
              if (typeof renderRoomLivePill === "function") renderRoomLivePill(stateObj);
            }
          }
        } else if (typeof loadRoomState === "function") {
          loadRoomState({ silent: true });
        }
      } catch (_parseErr) {}
    }

    es.addEventListener("state", function (ev) {
      handleStatePayload(ev && ev.data);
    });
    es.addEventListener("branding", function (ev) {
      handleStatePayload(ev && ev.data);
    });
    es.addEventListener("show", function (ev) {
      if (sseSource !== es || getSelectedRoom() !== roomId) return;
      lastSseEventAtMs = Date.now();
      sseConnected = true;
      updateSsePill();
      try {
        var sRaw = (ev && ev.data) || "{}";
        var sParsed = JSON.parse(sRaw);
        var sObj = (sParsed && sParsed.state && typeof sParsed.state === "object") ? sParsed.state : sParsed;
        if (sObj && typeof sObj === "object" && (Array.isArray(sObj.items) || typeof sObj.revision === "number")) {
          handleStatePayload(sRaw);
        } else if (sObj && typeof sObj === "object") {
          if (lastRoomStateData && typeof lastRoomStateData === "object") {
            for (var sk in sObj) {
              if (Object.prototype.hasOwnProperty.call(sObj, sk)) {
                lastRoomStateData[sk] = sObj[sk];
              }
            }
            if (typeof buildRoomStateFingerprint === "function") {
              lastRoomStateFingerprint = buildRoomStateFingerprint(lastRoomStateData);
            }
          }
          if (typeof applyShowDirectorStateFromRoom === "function") {
            applyShowDirectorStateFromRoom(sObj, { silent: true, partial: true });
          }
        }
      } catch (_sErr) {}
    });
    es.addEventListener("mixer", function (ev) {
      if (sseSource !== es || getSelectedRoom() !== roomId) return;
      lastSseEventAtMs = Date.now();
      sseConnected = true;
      updateSsePill();
      try {
        var mParsed = JSON.parse((ev && ev.data) || "{}");
        var mObj = (mParsed && mParsed.mixer && typeof mParsed.mixer === "object") ? mParsed.mixer : mParsed;
        if (mObj && typeof mObj === "object" && typeof applyMixerStatePayload === "function") {
          applyMixerStatePayload(mObj);
        }
      } catch (_mErr) {}
    });
    es.addEventListener("moderation", function (ev) {
      handleStatePayload(ev && ev.data);
    });
    es.addEventListener("maintenance", function (ev) {
      handleStatePayload(ev && ev.data);
    });
    es.addEventListener("shutdown", function (ev) {
      handleStatePayload(ev && ev.data);
    });
    es.addEventListener("reaction", function (ev) {
      if (sseSource !== es || getSelectedRoom() !== roomId) return;
      lastSseEventAtMs = Date.now();
      sseConnected = true;
      updateSsePill();
      try {
        var rData = JSON.parse((ev && ev.data) || "{}");
        if (rData && typeof rData.reactionSeq === "number" && rData.reactionSeq > lastReactionSeq) {
          lastReactionSeq = rData.reactionSeq;
          if (typeof showReactionBurst === "function") {
            showReactionBurst(rData.kind || "applause", rData.by || "");
          }
        }
        if (rData && rData.state && typeof renderRoomQueue === "function") {
          var nextFp = typeof buildRoomStateFingerprint === "function" ? buildRoomStateFingerprint(rData.state) : "";
          if (!nextFp || nextFp !== lastRoomStateFingerprint) {
            renderRoomQueue(rData.state, { silent: true });
          }
        }
      } catch (_rErr) {}
    });

    es.addEventListener("error", function () {
      if (sseSource !== es) return;
      sseConnected = false;
      sseErrorCount += 1;
      updateSsePill();
      if (es.readyState === 2 || sseErrorCount >= 3) {
        try { es.close(); } catch (_cErr) {}
        if (sseSource === es) sseSource = null;
        scheduleSseReconnect(roomId);
      }
    });
  } catch (_esErr) {
    sseConnected = false;
    updateSsePill();
  }
}

function loadRoomState(opts) {
  var silent = Boolean(opts && opts.silent);
  if (silent) {
    if (roomPollInFlight) return;
    if (typeof document !== "undefined" && document.hidden) return;
    if (sseConnected && (Date.now() - lastSseEventAtMs) < 4500) return;
    if (Date.now() - lastRoomFetchAtMs < 2500) return;
  }
  var roomId = getSelectedRoom();
  var rLabel = formatRoomLabel(roomId);
  roomPollInFlight = true;
  lastRoomFetchAtMs = Date.now();
  if (!silent && roomStatusText) {
    lastRoomStateStatus = "loading";
    roomStatusText.textContent = t("roomStatusLoading", { room: rLabel });
  }
  fetch("/api/v1/rooms/" + roomId + "/state.json?peek=1", { cache: "no-store" })
    .then(readJsonSafe)
    .then(function (res) {
      roomPollInFlight = false;
      lastRoomFetchAtMs = Date.now();
      if (roomId !== getSelectedRoom()) return;
      if (res.status === 403) {
        roomsEnabled = false;
        roomShutdown = false;
        roomShutdownReason = "";
        lastRoomStateData = null;
        lastRoomStateFingerprint = "";
        lastRoomStateStatus = "disabled";
        if (roomsDisabledNotice) roomsDisabledNotice.classList.remove("hidden");
        if (roomStatusText) roomStatusText.textContent = t("roomStatusDisabled", { room: rLabel });
        if (typeof renderRoomLivePill === "function") renderRoomLivePill(null);
        if (typeof renderRoomShutdownState === "function") renderRoomShutdownState();
        if (typeof renderRoomAutoDjState === "function") renderRoomAutoDjState();
        if (typeof renderRoomBrandingState === "function") renderRoomBrandingState();
        if (typeof renderRoomDisplayControls === "function") renderRoomDisplayControls();
        if (typeof renderRoomModerationControls === "function") renderRoomModerationControls();
        if (typeof renderShowDirectorControls === "function") renderShowDirectorControls();
        if (typeof renderStageMonitorBar === "function") renderStageMonitorBar();
        if (typeof renderProgramMixerState === "function") renderProgramMixerState();
        if (typeof stopMixerPreviewPolling === "function") stopMixerPreviewPolling();
        if (clearRoomBtn) clearRoomBtn.disabled = true;
        if (roomQueueItems) clearNode(roomQueueItems);
        return;
      }
      if (res.status >= 200 && res.status < 300) {
        roomsEnabled = true;
        if (roomsDisabledNotice) roomsDisabledNotice.classList.add("hidden");
        maintenanceReconnecting = false;
        if (typeof applyMaintenanceFromPayload === "function") applyMaintenanceFromPayload(res.body);
        if (typeof renderMaintenanceBanner === "function") renderMaintenanceBanner();
        var nextFp = typeof buildRoomStateFingerprint === "function" ? buildRoomStateFingerprint(res.body) : "";
        var nextV2Fp = buildBrandingV2Fingerprint(res.body);
        if (silent && lastRoomStateStatus === "loaded" && nextFp && nextFp === lastRoomStateFingerprint && nextV2Fp === lastBrandingV2Fingerprint) {
          lastRoomStateData = res.body;
          if (typeof renderRoomLivePill === "function") renderRoomLivePill(res.body);
          return;
        }
        lastBrandingV2Fingerprint = nextV2Fp;
        if (typeof renderRoomQueue === "function") renderRoomQueue(res.body, { silent: silent });
      } else if ((res.status === 502 || res.status === 503) && maintenanceActive) {
        maintenanceReconnecting = true;
        if (typeof renderMaintenanceBanner === "function") renderMaintenanceBanner();
        if (lastRoomStateStatus === "loaded") return;
      } else if (!silent || lastRoomStateStatus !== "loaded") {
        lastRoomStateData = null;
        lastRoomStateFingerprint = "";
        lastRoomStateStatus = "ready";
        if (roomStatusText) roomStatusText.textContent = t("roomStatusReady", { room: rLabel });
        if (typeof renderRoomLivePill === "function") renderRoomLivePill(null);
        if (clearRoomBtn) clearRoomBtn.disabled = true;
        if (roomQueueItems) clearNode(roomQueueItems);
      }
    })
    .catch(function () {
      roomPollInFlight = false;
      if (roomId !== getSelectedRoom()) return;
      if (maintenanceActive) {
        maintenanceReconnecting = true;
        if (typeof renderMaintenanceBanner === "function") renderMaintenanceBanner();
        if (lastRoomStateStatus === "loaded") return;
      }
      if (silent && lastRoomStateStatus === "loaded") return;
      lastRoomStateData = null;
      lastRoomStateFingerprint = "";
      lastRoomStateStatus = "unavailable";
      if (roomStatusText) roomStatusText.textContent = t("roomStatusUnavailable", { room: rLabel });
      if (typeof renderRoomLivePill === "function") renderRoomLivePill(null);
      if (clearRoomBtn) clearRoomBtn.disabled = true;
    });
}

function startRoomLiveSync() {
  if (roomLivePollTimer && typeof clearInterval === "function") {
    clearInterval(roomLivePollTimer);
  }
  if (typeof setInterval === "function") {
    roomLivePollTimer = setInterval(function () {
      loadRoomState({ silent: true });
    }, ROOM_SYNC_POLL_INTERVAL_MS);
  }
  if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
    document.addEventListener("visibilitychange", function () {
      if (!document.hidden) {
        loadRoomState({ silent: true });
        connectRoomEvents();
      }
      if (typeof syncMixerPreviewPolling === "function") {
        syncMixerPreviewPolling();
      }
    });
  }
  if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
    window.addEventListener("focus", function () {
      loadRoomState({ silent: true });
    });
    window.addEventListener("online", function () {
      loadRoomState({ silent: true });
      connectRoomEvents();
    });
  }
}

function applyRoomSelection(nextRoomId) {
  var clamped = Math.max(0, Math.min(MAX_ROOMS - 1, Number(nextRoomId) || 0));
  if (roomNumberInput) roomNumberInput.value = String(clamped + 1);
  writeStoredLastRoom(clamped);
  activeRoomPin = "";
  hostUnlocked = false;
  if (roomPin) roomPin.value = "";
  if (stageRoomPinInput) stageRoomPinInput.value = "";
  if (hostUnlockPinInput) hostUnlockPinInput.value = "";
  activeRoomLabel = "";
  roomBrandingMode = "global";
  roomBrandingLayout = "single";
  roomBrandingVersion = "";
  roomBrandingMediaType = "image/jpeg";
  roomHasCustomBranding = false;
  roomHasStingerJingle = false;
  roomBrandDropSeq = 0;
  roomBrandDropKind = "confetti";
  roomSceneLayerLabels = [];
  studioThemeTouched = false;
  lastRoomStateFingerprint = "";
  lastBrandingV2Fingerprint = "";
  lastRoomFetchAtMs = 0;
  studioVenueMode = "default";
  studioBrandColorA = "";
  studioBrandColorB = "";
  studioBrandColorSurface = "";
  studioEventTitle = "";
  studioEventTicker = "";
  whiteLabelLogoUrl = "";
  whiteLabelLogoBroken = false;
  if (typeof resetStudioV2Defaults === "function") resetStudioV2Defaults();
  if (typeof applyWhiteLabelTheme === "function") applyWhiteLabelTheme(null);
  if (studioEventTitleInput) studioEventTitleInput.value = "";
  if (studioEventTickerInput) studioEventTickerInput.value = "";
  if (typeof resetStudioSlotDrafts === "function") resetStudioSlotDrafts();
  roomAutoDjMode = "global";
  roomAutoDjUrl = "";
  roomAutoDjTitle = "";
  roomAutoDjActive = false;
  roomAutoDjEffectiveTitle = "";
  roomDisplayState = {
    visualizerMode: "inherit",
    lightshowPreset: "inherit",
    stereoMode: "inherit",
    aspectMode: "inherit",
    ambilightPreset: "inherit"
  };
  roomDisplaySeq = 0;
  roomProgramMixerEnabled = false;
  roomProgramMixerUrl = "";
  serverClockOffsetMs = 0;
  tapBpmTimestamps = [];
  roomShowState = {
    cueSeq: 0,
    activeCueName: "",
    fadeSeconds: 1.5,
    lightIntensity: 1.0,
    lightSpeed: 1.0,
    showBpm: 0,
    fixtureMask: 31,
    blackoutActive: false,
    curtainActive: false,
    screenBrightness: 1.0,
    audioDucking: false,
    countdownTitle: "",
    countdownUntilUnix: 0,
    cues: [],
    playbackTransport: "playing",
    transportSeq: 0,
    nextSlot: -1,
    nextTitle: "",
    nextPrewarmHint: {},
    eventStartedAtUnix: 0,
    serverNowUnix: 0
  };
  mixerState = {
    enabled: false,
    activeDeck: "A",
    deckA: { status: "empty", url: "", resolvedUrl: "", title: "", mediaType: "video", duration: 0, videoCodec: "", audioCodec: "", resolution: "", error: "" },
    deckB: { status: "empty", url: "", resolvedUrl: "", title: "", mediaType: "video", duration: 0, videoCodec: "", audioCodec: "", resolution: "", error: "" },
    transitionStyle: "crossfade",
    transitionSeconds: 2.0,
    mixRatio: 0,
    mixMode: "fade",
    afv: true,
    audioGainA: 1.0,
    audioGainB: 1.0,
    muteA: false,
    muteB: false,
    micDucking: false,
    inTransition: false,
    lastError: ""
  };
  if (typeof stopMixerPreviewPolling === "function") stopMixerPreviewPolling();
  if (typeof stopMixerPfl === "function") stopMixerPfl(true);
  if (typeof stopStageMonitorTicker === "function") stopStageMonitorTicker();
  if (showCueNameInput) showCueNameInput.value = "";
  if (showCountdownTitleInput) showCountdownTitleInput.value = "";
  if (mixerDeckAUrlInput) mixerDeckAUrlInput.value = "";
  if (mixerDeckBUrlInput) mixerDeckBUrlInput.value = "";
  roomShutdown = false;
  roomShutdownReason = "";
  roomModerationSeq = 0;
  roomModMatchMode = "hash";
  roomGroupControlMode = "inherit";
  roomSpawnProtection = "inherit";
  roomControlBoothLock = "inherit";
  roomPanicLockdown = "inherit";
  roomStaffCount = 0;
  roomVipCount = 0;
  roomBlockedCount = 0;
  roomBroadcastSeq = 0;
  roomBroadcastText = "";
  roomReactionsEnabled = true;
  roomGuestDspAllowed = true;
  roomAutoSkipOnError = false;
  roomLastAutoSkipNotice = "";
  roomLastAutoSkipAt = "";
  dismissedAutoSkipKey = "";
  lastAutoSkipKeySeen = "";
  autoSkipShownOnSeq = -1;
  currentActiveStageSeq = -1;
  currentActiveDynSlot = -1;
  stageRetryInFlight = false;
  stageBrokenThumbUrl = "";
  roomActiveListeners = 0;
  roomVoteSkipThreshold = 0;
  roomRepeatQueue = false;
  roomDiscordNowPlaying = false;
  roomSavedSetlists = [];
  roomActivePoll = null;
  roomRecentPlayed = [];
  roomTransportState = {
    seq: 0,
    paused: false,
    positionSec: 0,
    updatedAtUnix: 0,
    seekSeq: 0,
    volume: -1,
    durationSec: 0,
    isLive: false
  };
  transportSeekDragging = false;
  if (typeof stopStageTransportClock === "function") stopStageTransportClock();
  if (typeof resetStageAmbientGlow === "function") resetStageAmbientGlow();
  activeLyricsDynSlot = -1;
  activeLyricsCues = [];
  activeLyricsOpen = false;
  activeLyricsCueIndex = -1;
  if (nowPlayingLyricsPanel) nowPlayingLyricsPanel.classList.add("hidden");
  if (nowPlayingLyricsBtn) {
    nowPlayingLyricsBtn.classList.remove("is-open");
    if (typeof nowPlayingLyricsBtn.setAttribute === "function") {
      nowPlayingLyricsBtn.setAttribute("aria-expanded", "false");
    }
  }
  if (hostSetlistMsg) {
    hostSetlistMsg.className = "msg hidden";
    hostSetlistMsg.textContent = "";
  }
  if (hostPollMsg) {
    hostPollMsg.className = "msg hidden";
    hostPollMsg.textContent = "";
  }
  if (typeof renderRoomPoll === "function") renderRoomPoll(null);
  if (typeof renderHostSetlists === "function") renderHostSetlists();
  if (typeof renderHostPollControls === "function") renderHostPollControls();
  if (typeof renderQuickStartStrip === "function") renderQuickStartStrip();
  lastReactionSeq = -1;
  lastSeenPushToastSeq = -1;
  if (pushToastTimer) {
    clearTimeout(pushToastTimer);
    pushToastTimer = null;
  }
  if (portalPushToast) portalPushToast.classList.add("hidden");
  modListTouched = { staff: false, vip: false, blocked: false };
  if (modStaffInput) modStaffInput.value = "";
  if (modVipInput) modVipInput.value = "";
  if (modBlockedInput) modBlockedInput.value = "";
  if (modBroadcastInput) modBroadcastInput.value = "";
  if (roomPushInput) roomPushInput.value = "";
  if (roomLabelInput) roomLabelInput.value = "";
  if (hostUnlockPinInput) hostUnlockPinInput.value = "";
  if (hostGateMsg) {
    hostGateMsg.className = "msg hidden";
    hostGateMsg.textContent = "";
  }
  if (typeof clearRoomBrandingFileInput === "function") clearRoomBrandingFileInput();
  if (typeof setRoomBrandingMessage === "function") setRoomBrandingMessage("", "");
  if (typeof setRoomDisplayMessage === "function") setRoomDisplayMessage("", "");
  if (typeof setRoomAutoDjMessage === "function") setRoomAutoDjMessage("", "");
  if (typeof setRoomPushMessage === "function") setRoomPushMessage("", "");
  if (typeof setModMessage === "function") setModMessage("", "");
  if (typeof setShowDirectorMessage === "function") setShowDirectorMessage("", "");
  if (typeof setStageMonitorMessage === "function") setStageMonitorMessage("", "");
  if (typeof setMixerMessage === "function") setMixerMessage("", "");
  if (pinActionMsg) {
    pinActionMsg.className = "msg hidden";
    pinActionMsg.textContent = "";
  }
  updateHostGateUi();
  updateDspLockUi();
  updateRoomLabels();
  if (typeof renderRoomShutdownState === "function") renderRoomShutdownState();
  if (typeof renderRoomAutoDjState === "function") renderRoomAutoDjState();
  if (typeof renderRoomBrandingState === "function") renderRoomBrandingState();
  if (typeof renderRoomDisplayControls === "function") renderRoomDisplayControls();
  if (typeof renderRoomModerationControls === "function") renderRoomModerationControls();
  if (typeof renderShowDirectorControls === "function") renderShowDirectorControls();
  if (typeof renderStageMonitorBar === "function") renderStageMonitorBar();
  if (typeof renderProgramMixerState === "function") renderProgramMixerState();
  if (roomBadge) roomBadge.classList.remove("hidden");
  disconnectRoomEvents();
  loadRoomState();
  connectRoomEvents();
  if (typeof syncCardRoomTitles === "function") syncCardRoomTitles();
  if (radioTabLoaded && typeof renderRadioStations === "function") renderRadioStations();
  renderPersonalLibrary();
  if (typeof renderItems === "function") renderItems();
}

// ---- Health & Donation URL ----
function applyDonationUrl(rawUrl) {
  var clean = typeof rawUrl === "string" ? rawUrl.trim() : "";
  var valid = /^https:\/\/\S+$/i.test(clean);
  if (!valid) {
    if (donateHeaderEl) donateHeaderEl.classList.add("hidden");
    if (donateFooterWrapEl) donateFooterWrapEl.classList.add("hidden");
    return;
  }
  if (donateHeaderEl) {
    donateHeaderEl.setAttribute("href", clean);
    donateHeaderEl.classList.remove("hidden");
  }
  if (donateFooterEl) {
    donateFooterEl.setAttribute("href", clean);
  }
  if (donateFooterWrapEl) {
    donateFooterWrapEl.classList.remove("hidden");
  }
}

function renderHealthFooter() {
  if (!srvEl) return;
  if (lastHealthData) {
    srvEl.textContent = t("footerHealthStatus", {
      ytdlp: lastHealthData.ytdlpVersion || "?",
      catalog: lastHealthData.assignedSlots || 0,
      serverList: lastHealthData.serverListSlots || 0
    });
  } else if (lastHealthFailed) {
    srvEl.textContent = t("footerUnreachable");
  } else {
    srvEl.textContent = t("footerChecking");
  }
}

function loadHealth() {
  fetch("/api/v1/health")
    .then(function (r) {
      if (r && (r.ok === false || (typeof r.status === "number" && r.status >= 400))) {
        throw new Error("HTTP " + r.status);
      }
      return r.json();
    })
    .then(function (h) {
      lastHealthData = h;
      lastHealthFailed = false;
      maintenanceReconnecting = false;
      if (typeof applyMaintenanceFromPayload === "function") applyMaintenanceFromPayload(h);
      if (typeof renderMaintenanceBanner === "function") renderMaintenanceBanner();
      renderHealthFooter();
      if (verEl) verEl.textContent = "v" + (h.serverVersion || "1");
      if (typeof h.donationUrl === "string") {
        applyDonationUrl(h.donationUrl);
      }
      if (h.enablePublicSearch === false) {
        searchEnabled = false;
        if (searchDisabledNotice) searchDisabledNotice.classList.remove("hidden");
      }
      if (h.enableWebRemoteRooms === false) {
        roomsEnabled = false;
        if (roomsDisabledNotice) roomsDisabledNotice.classList.remove("hidden");
      }
      requirePinForHostControls = Boolean(h.requirePinForHostControls);
      enableAudienceReactions = h.enableAudienceReactions !== false;
      radioDirectoryEnabled = h.radioDirectoryEnabled !== false;
      if (filterChipRadio) {
        filterChipRadio.classList.toggle("hidden", !radioDirectoryEnabled);
      }
      globalPublishRadioCatalog = h.publishRadioCatalog !== false;
      if (typeof h.radioCatalogCount === "number" && isFinite(h.radioCatalogCount)) {
        globalRadioCatalogCount = Math.max(0, Math.floor(h.radioCatalogCount));
      }
      globalAutoDjEnabled = Boolean(h.autoDjEnabled);
      if (h.autoDjDefaultTitle) {
        globalAutoDjDefaultTitle = String(h.autoDjDefaultTitle).trim() || "24/7 Auto-DJ";
      }
      if (typeof renderRadioInWorldBadge === "function") renderRadioInWorldBadge();
      if (typeof renderListsSummaryBadge === "function") renderListsSummaryBadge();
      if (typeof renderRoomAutoDjState === "function") renderRoomAutoDjState();
      vocalReductionAvailable = Boolean(h.vocalReductionEnabled);
      audioDspAvailable = Boolean(h.audioDspEnabled);
      liveIngestEnabled = h.liveIngestEnabled !== false;
      roomBrandingEnabled = h.roomBrandingEnabled !== false;
      roomBrandingRequirePin = Boolean(h.roomBrandingRequirePin);
      if (h.enableRoomBrandKits !== undefined) enableRoomBrandKits = Boolean(h.enableRoomBrandKits);
      if (h.enableBrandStinger !== undefined) enableBrandStinger = Boolean(h.enableBrandStinger);
      if (Array.isArray(h.sceneLayerLabels)) configSceneLayerLabels = h.sceneLayerLabels.slice(0, 8);
      globalIdleBrandingAvailable = Boolean(h.hasIdleBranding);
      programMixerAvailable = (h.programMixerEnabled !== undefined)
        ? Boolean(h.programMixerEnabled)
        : (h.enableProgramMixer !== false);
      if (typeof h.maxProgramMixerRooms === "number" && isFinite(h.maxProgramMixerRooms)) {
        maxProgramMixerRooms = Math.max(1, Math.min(4, Math.floor(h.maxProgramMixerRooms)));
      }
      updateHostGateUi();
      updateDspLockUi();
      if (typeof renderReactionsState === "function") renderReactionsState();
      if (typeof renderRoomBrandingState === "function") renderRoomBrandingState();
      if (typeof renderProgramMixerState === "function") renderProgramMixerState();
      if (liveIngestEnabled) {
        if (typeof loadLiveChannels === "function") loadLiveChannels();
      } else {
        liveChannelsData = [];
        if (typeof renderLiveChannels === "function") renderLiveChannels();
      }
      loadPortalRemoteConfig();
    })
    .catch(function () {
      lastHealthData = null;
      lastHealthFailed = true;
      if (maintenanceActive && typeof renderMaintenanceBanner === "function") {
        maintenanceReconnecting = true;
        renderMaintenanceBanner();
      }
      renderHealthFooter();
    });
}

function loadPortalRemoteConfig() {
  fetch("/api/v1/config.json", { cache: "no-store" })
    .then(readJsonSafe)
    .then(function (res) {
      if (res.status < 200 || res.status >= 300 || !res.body || typeof res.body !== "object") return;
      var cfg = res.body;
      if (cfg.enableRoomBrandKits !== undefined) enableRoomBrandKits = Boolean(cfg.enableRoomBrandKits);
      if (cfg.enableBrandStinger !== undefined) enableBrandStinger = Boolean(cfg.enableBrandStinger);
      if (Array.isArray(cfg.sceneLayerLabels)) {
        configSceneLayerLabels = cfg.sceneLayerLabels.slice(0, 8);
      }
      if (typeof renderRoomBrandingState === "function") renderRoomBrandingState();
    })
    .catch(function () {});
}
