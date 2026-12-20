from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import (
    DEFAULT_RADIO_CATALOG_MAX_ITEMS,
    MAX_CUSTOM_RADIO_STATIONS,
    MAX_RADIO_CATALOG_ITEMS,
)

Platform = Literal["pc", "android", "ios"]
BackendChoice = Literal["avpro", "unity"]
PreferredBackend = Literal["auto", "avpro", "unity"]
PreferredAudioLang = Literal["auto", "deu", "eng"]
MediaType = Literal["video", "audio", "live"]
PlaylistKind = Literal["playlist", "live", "radio"]
ServerListKind = Literal[
    "jellyfin",
    "plex",
    "subsonic",
    "json_catalog",
    "m3u_catalog",
    "rss_feed",
    "archive_org",
    "http_index",
    "peertube",
    "funkwhale",
    "xtream",
    "manual",
]
RoomBrandingMode = Literal["global", "custom", "none"]
BrandingLayout = Literal["single", "atlas2048"]
BrandingSlotName = Literal["logo", "poster", "banner"]
VenueMode = Literal["default", "club", "bar", "cinema", "karaoke", "panel", "expo"]
ProfileVenueMode = Literal["", "default", "club", "bar", "cinema", "karaoke", "panel", "expo"]
AutoDjMode = Literal["global", "custom", "off"]
RemoteVisualizerMode = Literal["inherit", "spectrum", "radial", "wave", "synthwave", "plasma"]
RemoteLightshowPreset = Literal["inherit", "auto", "rave", "laser", "chill", "strobe", "off"]
RemoteStereoMode = Literal["inherit", "2d", "sbs", "over_under"]
RemoteAspectMode = Literal["inherit", "auto", "16:9", "21:9", "4:3", "9:16", "fill"]
RemoteAmbilightPreset = Literal["inherit", "off", "subtle", "vivid"]
ModerationMatchMode = Literal["hash", "plain"]
RoomModerationToggle = Literal["inherit", "on", "off"]
RoomGroupControlMode = Literal["inherit", "open", "staff_only", "lead_only"]
ErrorCode = Literal[
    "INVALID_URL",
    "SLOT_NOT_FOUND",
    "UNSUPPORTED_PLATFORM",
    "EXTRACTION_FAILED",
    "RATE_LIMITED",
    "UPSTREAM_UNAVAILABLE",
    "INTERNAL_ERROR",
]

DEFAULT_MAINTENANCE_MESSAGE = (
    "Scheduled maintenance: VR-Video backend is updating (~2-5 min brief interruption). "
    "Currently playing videos continue; new links will work again shortly."
)

DEFAULT_DONATION_URL = "https://www.paypal.com/donate/?hosted_button_id=55M7ZPQVFKV76"


def sanitize_donation_url(value: Any) -> str:
    """Normalize an optional HTTPS donation URL while preserving explicit empty opt-out."""
    if value is None:
        return DEFAULT_DONATION_URL
    clean = str(value).strip()
    if not clean:
        return ""
    if not clean.lower().startswith("https://") or len(clean) < 9:
        return ""
    if any(ch.isspace() for ch in clean):
        return ""
    return clean[:512]

DEFAULT_AUDIO_EXTENSIONS: list[str] = [
    ".mp3",
    ".ogg",
    ".wav",
    ".flac",
    ".aac",
    ".m4a",
    ".opus",
    ".wma",
    ".alac",
    ".aiff",
    ".aif",
    ".mka",
]

DEFAULT_SUBTITLE_EXTENSIONS: tuple[str, ...] = (".vtt", ".srt", ".ass", ".ssa")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class ClientDefaults(BaseModel):
    model_config = ConfigDict(extra="allow")

    pcBackend: BackendChoice = "avpro"
    androidBackend: BackendChoice = "unity"
    iosBackend: BackendChoice = "unity"
    retryDelaySeconds: float = Field(default=5.0, ge=1.0, le=60.0)
    maxRetries: int = Field(default=3, ge=0, le=10)
    syncIntervalSeconds: float = Field(default=2.0, ge=1.0, le=60.0)
    syncDriftThresholdSeconds: float = Field(default=1.0, ge=0.4, le=30.0)
    catalogRefreshSeconds: int = Field(default=300, ge=30, le=86400)
    audioVisualizerEnabled: bool = True
    audioExtensions: list[str] = Field(default_factory=lambda: list(DEFAULT_AUDIO_EXTENSIONS))


class ModerationPolicyPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    spawnProtectionDefault: bool = False
    controlBoothStaffOnlyDefault: bool = True
    masterFallbackAllowed: bool = True
    allowLocalPinUnlock: bool = True
    worldShutdown: bool = False
    shutdownMessage: str = Field(default="", max_length=160)


class ModerationConfigPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    revision: int = Field(default=0, ge=0)
    matchMode: ModerationMatchMode = "hash"
    hashSalt: str = Field(default="", max_length=64)
    policy: ModerationPolicyPayload = Field(default_factory=ModerationPolicyPayload)
    leadStaff: list[str] = Field(default_factory=list)
    staff: list[str] = Field(default_factory=list)
    vipAutoApprove: list[str] = Field(default_factory=list)
    blockedUsers: list[str] = Field(default_factory=list)


class MaintenanceConfigPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    active: bool = False
    message: str = Field(default="", max_length=240)
    startedAtUnix: float = Field(default=0.0, ge=0.0)
    expiresAtUnix: float = Field(default=0.0, ge=0.0)
    autoClearOnUpdate: bool = True


class InternalMaintenanceRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action: Literal["start", "stop", "update"]
    message: str | None = Field(default=None, max_length=240)
    autoClearOnUpdate: bool | None = None
    autoExpireMinutes: int | None = Field(default=None, ge=0, le=240)


class RemoteConfigPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    protocolVersion: Literal[1] = 1
    serverVersion: str
    ytdlpVersion: str = ""
    updatedAt: str = Field(default_factory=utc_now_iso)
    slotCount: int = Field(default=256, ge=1, le=256)
    notice: str = Field(default="", max_length=240)
    defaults: ClientDefaults = Field(default_factory=ClientDefaults)
    domainBackendOverrides: dict[str, BackendChoice] = Field(default_factory=dict)
    remoteRoomsCount: int = Field(default=512, ge=0, le=512)
    dynamicSlotCount: int = Field(default=512, ge=0, le=512)
    suggestedFreeRooms: list[int] = Field(default_factory=list)
    subtitlesEnabled: bool = True
    sponsorBlockEnabled: bool = False
    mobileTranscodeEnabled: bool = False
    preferredAudioLang: PreferredAudioLang = "auto"
    hasIdleBranding: bool = False
    idleBrandingVersion: str = ""
    idleBrandingLayout: BrandingLayout = "single"
    defaultVenueMode: VenueMode = "default"
    defaultBrandColorA: str = ""
    defaultBrandColorB: str = ""
    defaultEventTitle: str = Field(default="", max_length=80)
    defaultEventTicker: str = Field(default="", max_length=160)
    roomBrandingEnabled: bool = True
    roomBrandingRequirePin: bool = False
    requirePinForHostControls: bool = False
    enableAudienceReactions: bool = True
    radioDirectoryEnabled: bool = True
    publishRadioCatalog: bool = True
    radioCatalogTitle: str = Field(default="Web Radio (24/7)", max_length=120)
    radioCatalogCount: int = Field(default=0, ge=0, le=256)
    autoDjEnabled: bool = False
    autoDjDefaultTitle: str = Field(default="24/7 Auto-DJ", max_length=160)
    vocalReductionEnabled: bool = False
    liveIngestEnabled: bool = True
    audioDspEnabled: bool = False
    crossPlatformPrewarmEnabled: bool = True
    programMixerEnabled: bool = True
    maxProgramMixerRooms: int = Field(default=2, ge=1, le=4)
    worldProfileSlug: str = ""
    profileDefaultServerListId: str = ""
    features: dict[str, Any] = Field(default_factory=lambda: {"remoteModerationEnabled": True})
    maintenance: MaintenanceConfigPayload = Field(default_factory=MaintenanceConfigPayload)
    moderation: ModerationConfigPayload = Field(default_factory=ModerationConfigPayload)


class ChapterItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    t: float = Field(ge=0.0)
    title: str = Field(min_length=1, max_length=120)


class CatalogItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    slot: int = Field(ge=0, le=255)
    title: str = Field(min_length=1, max_length=160)
    artist: str = Field(default="", max_length=120)
    duration: float = Field(default=0.0, ge=0.0)
    mediaType: MediaType = "video"
    preferredBackend: PreferredBackend = "auto"
    sourceId: str = Field(default="", max_length=128)
    sourceUrl: str = Field(default="", max_length=2048)
    hasThumbnail: bool = False
    hasSubtitles: bool = False
    chapters: list[ChapterItem] = Field(default_factory=list)
    skipSegments: list[list[float]] = Field(default_factory=list)


CatalogTrack = CatalogItem


class CatalogPlaylist(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    title: str = Field(min_length=1, max_length=120)
    kind: PlaylistKind = "playlist"
    items: list[CatalogItem] = Field(default_factory=list)


class CatalogPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    protocolVersion: Literal[1] = 1
    revision: int = Field(default=0, ge=0)
    updatedAt: str = Field(default_factory=utc_now_iso)
    playlists: list[CatalogPlaylist] = Field(default_factory=list)


class ErrorDetail(BaseModel):
    code: ErrorCode
    message: str
    details: Any = None


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


class PlaylistEntrySource(BaseModel):
    url: str
    title: str = ""
    artist: str = ""
    duration: float = 0.0
    mediaType: MediaType | None = None
    preferredBackend: PreferredBackend = "auto"
    thumbnailUrl: str = ""
    hasSubtitles: bool = False
    chapters: list[ChapterItem] = Field(default_factory=list)
    skipSegments: list[list[float]] = Field(default_factory=list)


class PlaylistSourceConfig(BaseModel):
    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    title: str = Field(min_length=1, max_length=120)
    kind: PlaylistKind = "playlist"
    sourceUrl: str | None = None
    maxItems: int = Field(default=50, ge=1, le=256)
    mediaTypeOverride: MediaType | None = None
    preferredBackend: PreferredBackend = "auto"
    entries: list[PlaylistEntrySource] = Field(default_factory=list)


class CustomRadioStation(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str = Field(min_length=1, max_length=120)
    url: str = Field(min_length=8, max_length=2048)
    genre: str = Field(default="", max_length=48)
    country: str = Field(default="", max_length=48)
    favicon: str = Field(default="", max_length=2048)

    @field_validator("name", mode="before")
    @classmethod
    def _norm_name(cls, value: Any) -> str:
        clean = str(value or "").strip()
        if not clean:
            raise ValueError("Radio station name must not be empty.")
        return clean[:120]

    @field_validator("url", mode="before")
    @classmethod
    def _norm_url(cls, value: Any) -> str:
        clean = str(value or "").strip()
        if not clean.lower().startswith(("http://", "https://")):
            raise ValueError("Radio station url must start with http:// or https://.")
        return clean[:2048]

    @field_validator("genre", "country", mode="before")
    @classmethod
    def _norm_short_str(cls, value: Any) -> str:
        return str(value or "").strip()[:48]

    @field_validator("favicon", mode="before")
    @classmethod
    def _norm_favicon(cls, value: Any) -> str:
        clean = str(value or "").strip()
        if clean and not clean.lower().startswith(("http://", "https://")):
            return ""
        return clean[:2048]


class ServerSettings(BaseModel):
    notice: str = Field(default="", max_length=240)
    maintenanceActive: bool = False
    maintenanceMessage: str = Field(default=DEFAULT_MAINTENANCE_MESSAGE, max_length=240)
    maintenanceStartedAtUnix: float = Field(default=0.0, ge=0.0)
    maintenanceExpiresAtUnix: float = Field(default=0.0, ge=0.0)
    maintenanceAutoClearOnUpdate: bool = True
    maintenanceAutoExpireMinutes: int = Field(default=30, ge=0, le=240)
    relayEnabled: bool = True
    proxyMode: bool = False
    enableCrossPlatformPrewarm: bool = True
    maxVideoHeightPc: int = Field(default=1080, ge=240, le=2160)
    maxVideoHeightMobile: int = Field(default=720, ge=240, le=1080)
    streamCacheTtlSeconds: int = Field(default=900, ge=30, le=14400)
    playlistRefreshMinutes: int = Field(default=120, ge=5, le=1440)
    autoUpdateYtdlp: bool = True
    ytdlpUpdateIntervalHours: int = Field(default=12, ge=1, le=168)
    allowedDomains: list[str] = Field(default_factory=list)
    blockedDomains: list[str] = Field(default_factory=list)
    communityEnabled: bool = True
    communityPlaylistTitle: str = Field(default="Community (Global)", max_length=120)
    communityMaxEntries: int = Field(default=0, ge=0, le=50_000)
    communityRateLimitPerHour: int = Field(default=10, ge=1, le=120)
    communityBurstLimitPerMinute: int = Field(default=5, ge=1, le=60)
    communityGlobalRateLimitPerHour: int = Field(default=120, ge=10, le=2000)
    communityPasscodeHash: str = Field(default="", max_length=256)
    enableSubtitles: bool = True
    enableSponsorBlock: bool = False
    enableMobileTranscode: bool = False
    enableLiveRestream: bool = True
    maxConcurrentTranscodes: int = Field(default=2, ge=1, le=4)
    enableProgramMixer: bool = True
    maxProgramMixerRooms: int = Field(default=2, ge=1, le=4)
    validatorEnabled: bool = True
    validatorWorkers: int = Field(default=2, ge=1, le=8)
    validatorHardTimeoutSeconds: int = Field(default=45, ge=15, le=300)
    validatorStallThresholdSeconds: int = Field(default=120, ge=30, le=900)
    validatorCheckDelayMs: int = Field(default=250, ge=0, le=5000)
    preferredAudioLang: PreferredAudioLang = "auto"
    enablePublicSearch: bool = True
    enableWebRemoteRooms: bool = True
    requirePinForHostControls: bool = False
    enableAudienceReactions: bool = True
    enableRoomBranding: bool = True
    roomBrandingRequirePin: bool = False
    abandonedRoomClearMinutes: int = Field(default=15, ge=5, le=720)
    enableSpotifyBridge: bool = True
    enableKaraokeLyrics: bool = True
    twitchPreferMasterHls: bool = False
    enableRadioDirectory: bool = True
    publishRadioCatalog: bool = True
    radioCatalogTitle: str = Field(default="Web Radio (24/7)", max_length=120)
    radioCatalogMaxItems: int = Field(
        default=DEFAULT_RADIO_CATALOG_MAX_ITEMS,
        ge=8,
        le=MAX_RADIO_CATALOG_ITEMS,
    )
    radioCustomStations: list[CustomRadioStation] = Field(
        default_factory=list,
        max_length=MAX_CUSTOM_RADIO_STATIONS,
    )
    enableVocalReduction: bool = False
    enableLiveIngest: bool = True
    enableAudioDsp: bool = False
    enableAutoLoudnessNorm: bool = False
    enableAutoDj: bool = False
    autoDjDefaultUrl: str = Field(default="", max_length=2048)
    autoDjDefaultTitle: str = Field(default="24/7 Auto-DJ", max_length=160)
    ytdlpPoTokenProviderUrl: str = Field(default="", max_length=2048)
    ytdlpProxyUrl: str = Field(default="", max_length=2048)
    discordWebhookUrl: str = Field(default="", max_length=2048)
    discordNotifyEvents: bool = True
    discordNotifyCommunity: bool = False
    discordNotifyAlerts: bool = True
    donationUrl: str = Field(default=DEFAULT_DONATION_URL, max_length=512)

    @field_validator("donationUrl", mode="before")
    @classmethod
    def _norm_donation_url(cls, value: Any) -> str:
        return sanitize_donation_url(value)
    defaults: ClientDefaults = Field(default_factory=ClientDefaults)
    domainBackendOverrides: dict[str, BackendChoice] = Field(
        default_factory=lambda: {
            "twitch.tv": "avpro",
            "youtube.com": "avpro",
            "youtu.be": "avpro",
        }
    )


class ResolvedSlotTarget(BaseModel):
    slot: int
    sourceUrl: str
    title: str
    artist: str = ""
    duration: float = 0.0
    mediaType: MediaType = "video"
    preferredBackend: PreferredBackend = "auto"
    sourceId: str = ""
    thumbnailUrl: str = ""
    hasSubtitles: bool = False
    subtitleUrl: str = ""
    jellyfinItemId: str = ""
    jellyfinBaseUrl: str = ""
    jellyfinApiKey: str = ""
    mediaSource: dict[str, Any] | None = None


class ServerListEntrySource(BaseModel):
    url: str
    title: str = ""
    subtitle: str = ""
    duration: float = 0.0
    mediaType: MediaType | None = None
    preferredBackend: PreferredBackend = "auto"
    thumbnailUrl: str = ""
    hasSubtitles: bool = False
    subtitleUrl: str = ""
    jellyfinItemId: str = ""
    jellyfinBaseUrl: str = ""
    jellyfinApiKey: str = ""
    mediaSource: dict[str, Any] | None = None
    seriesName: str = ""
    seasonNumber: int = 0
    episodeNumber: int = 0


class ServerListSourceConfig(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    title: str = Field(min_length=1, max_length=120)
    kind: ServerListKind = "jellyfin"
    baseUrl: str | None = None
    apiKey: str = ""
    username: str = ""
    sectionId: str = ""
    sourceUrl: str | None = None
    itemTypes: str = "Movie"
    parentId: str = ""
    genres: str = ""
    searchTerm: str = ""
    sortBy: str = "SortName"
    sortOrder: Literal["Ascending", "Descending"] = "Ascending"
    maxItems: int = Field(default=500, ge=1, le=50000)
    mediaTypeOverride: MediaType | None = None
    preferredBackend: PreferredBackend = "auto"
    entries: list[ServerListEntrySource] = Field(default_factory=list)


class ServerListGroupSummary(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    startSlot: int = Field(ge=0, le=2047)
    itemCount: int = Field(ge=1, le=2048)
    seasonCount: int = Field(default=1, ge=1)


class ServerListSummary(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    title: str
    kind: ServerListKind
    startSlot: int = Field(ge=0, le=2047)
    itemCount: int = Field(ge=0, le=2048)
    totalAvailableItems: int = Field(default=0, ge=0)
    truncated: bool = False
    groups: list[ServerListGroupSummary] = Field(default_factory=list)


class ServerListSearchIndexPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    protocolVersion: Literal[1] = 1
    revision: int = Field(default=0, ge=0)
    maxSlots: int = Field(default=2048, ge=1, le=2048)
    totalItems: int = Field(default=0, ge=0)
    titles: list[str] = Field(default_factory=list)
    mediaTypes: list[int] = Field(default_factory=list)


class ServerListIndexPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    protocolVersion: Literal[1] = 1
    revision: int = Field(default=0, ge=0)
    updatedAt: str = Field(default_factory=utc_now_iso)
    pageSize: int = 64
    maxSlots: int = 2048
    totalItems: int = Field(default=0, ge=0)
    totalPages: int = Field(default=0, ge=0, le=32)
    lists: list[ServerListSummary] = Field(default_factory=list)


class ServerListItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    slot: int = Field(ge=0, le=2047)
    listId: str
    title: str = Field(min_length=1, max_length=160)
    subtitle: str = Field(default="", max_length=160)
    duration: float = Field(default=0.0, ge=0.0)
    mediaType: MediaType = "video"
    preferredBackend: PreferredBackend = "auto"
    sourceUrl: str = Field(default="", max_length=2048)
    hasThumbnail: bool = False
    hasSubtitles: bool = False
    subtitleUrl: str = Field(default="", max_length=2048)
    seriesName: str = ""
    seasonNumber: int = 0
    episodeNumber: int = 0


class ServerListPagePayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    protocolVersion: Literal[1] = 1
    revision: int = Field(default=0, ge=0)
    page: int = Field(ge=0, le=31)
    pageSize: int = 64
    totalPages: int = Field(default=0, ge=0, le=32)
    items: list[ServerListItem] = Field(default_factory=list)


class ResolvedServerListTarget(BaseModel):
    slot: int
    listId: str
    sourceUrl: str
    publicSourceUrl: str = ""
    title: str
    subtitle: str = ""
    duration: float = 0.0
    mediaType: MediaType = "video"
    preferredBackend: PreferredBackend = "auto"
    thumbnailUrl: str = ""
    hasSubtitles: bool = False
    subtitleUrl: str = ""
    jellyfinItemId: str = ""
    jellyfinBaseUrl: str = ""
    jellyfinApiKey: str = ""
    mediaSource: dict[str, Any] | None = None
    seriesName: str = ""
    seasonNumber: int = 0
    episodeNumber: int = 0


class CommunitySubmission(BaseModel):
    id: str = Field(min_length=4, max_length=64)
    url: str = Field(min_length=8, max_length=2048)
    title: str = Field(min_length=1, max_length=160)
    artist: str = Field(default="", max_length=120)
    mediaType: MediaType = "video"
    submittedBy: str = Field(default="", max_length=40)
    submittedAt: str = Field(default_factory=utc_now_iso)
    playCount: int = Field(default=0, ge=0)
    linkStatus: Literal["unknown", "ok", "dead"] = "unknown"
    lastCheckedAt: str = ""


class CommunitySubmitRequest(BaseModel):
    url: str = Field(min_length=8, max_length=2048)
    title: str = Field(default="", max_length=160)
    artist: str = Field(default="", max_length=120)
    mediaType: Literal["auto", "video", "audio", "live"] = "auto"
    submittedBy: str = Field(default="", max_length=40)
    passcode: str = Field(default="", max_length=128)


class DefaultBrandingAtlasRequest(BaseModel):
    logoBase64: str | None = None
    posterBase64: str | None = None
    bannerBase64: str | None = None
    clearSlots: list[str] = Field(default_factory=list, max_length=3)
    venueMode: ProfileVenueMode | None = None
    brandColorA: str | None = Field(default=None, max_length=7)
    brandColorB: str | None = Field(default=None, max_length=7)
    eventTitle: str | None = Field(default=None, max_length=80)
    eventTicker: str | None = Field(default=None, max_length=160)


class DefaultBrandingMetaRequest(BaseModel):
    venueMode: ProfileVenueMode | None = None
    brandColorA: str | None = Field(default=None, max_length=7)
    brandColorB: str | None = Field(default=None, max_length=7)
    eventTitle: str | None = Field(default=None, max_length=80)
    eventTicker: str | None = Field(default=None, max_length=160)
