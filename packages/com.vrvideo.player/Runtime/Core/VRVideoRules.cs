using System;

namespace VRVideo
{
    /// <summary>
    /// Pure, UdonSharp 1.x-compatible playback rules shared between Unity/UdonSharp
    /// runtime scripts and standalone .NET unit tests.
    /// Avoids non-const static fields and culture-invariant string APIs not exposed in Udon VM.
    /// </summary>
    public static class VRVideoRules
    {
        public const int BACKEND_AUTO = 0;
        public const int BACKEND_AVPRO = 1;
        public const int BACKEND_UNITY = 2;

        public const int MEDIA_VIDEO = 0;
        public const int MEDIA_AUDIO = 1;
        public const int MEDIA_LIVE = 2;

        public const int LOCK_EVERYONE = 0;
        public const int LOCK_MASTER = 1;
        public const int LOCK_INSTANCE_OWNER = 2;
        public const int LOCK_APPROVAL = 3;

        public const int PLATFORM_PC = 0;
        public const int PLATFORM_ANDROID = 1;
        public const int PLATFORM_IOS = 2;

        public const int MAX_SLOTS = 256;
        public const int MAX_SERVER_LIST_SLOTS = 2048;
        public const int SERVER_LIST_PAGE_SIZE = 64;
        public const int MAX_SERVER_LIST_PAGES = 32;
        public const int MAX_QUEUE_SIZE = 32;
        public const int MAX_ROOMS = 512;
        public const int MAX_DYNAMIC_SLOTS = 512;
        public const int MAX_ROOM_SLOTS = 16;
        public const int MAX_PENDING_QUEUE = 8;

        public const int STEREO_2D = 0;
        public const int STEREO_SBS = 1;
        public const int STEREO_OU = 2;
        public const int STEREO_MODE_COUNT = 3;

        public const int ASPECT_AUTO = 0;
        public const int ASPECT_16_9 = 1;
        public const int ASPECT_21_9 = 2;
        public const int ASPECT_4_3 = 3;
        public const int ASPECT_9_16 = 4;
        public const int ASPECT_FILL = 5;
        public const int ASPECT_MODE_COUNT = 6;

        public const int VIS_MODE_SPECTRUM = 0;
        public const int VIS_MODE_RADIAL = 1;
        public const int VIS_MODE_WAVE = 2;
        public const int VIS_MODE_SYNTHWAVE = 3;
        public const int VIS_MODE_PLASMA = 4;
        public const int VIS_MODE_COUNT = 5;

        public const int LOOP_OFF = 0;
        public const int LOOP_SINGLE = 1;
        public const int LOOP_QUEUE = 2;
        public const int LOOP_MODE_COUNT = 3;

        public const int BRANDING_GLOBAL = 0;
        public const int BRANDING_CUSTOM = 1;
        public const int BRANDING_NONE = 2;

        // ---- v2.6.0 Live Room Branding Atlas & Venue Theme Constants ----
        public const int BRANDING_LAYOUT_SINGLE = 0;
        public const int BRANDING_LAYOUT_ATLAS_2048 = 1;

        public const int BRANDING_SLOT_LOGO = 0;
        public const int BRANDING_SLOT_POSTER = 1;
        public const int BRANDING_SLOT_BANNER = 2;
        public const int BRANDING_SLOT_FULL = 3;

        public const int VENUE_MODE_DEFAULT = 0;
        public const int VENUE_MODE_CLUB = 1;
        public const int VENUE_MODE_BAR = 2;
        public const int VENUE_MODE_CINEMA = 3;
        public const int VENUE_MODE_KARAOKE = 4;
        public const int VENUE_MODE_PANEL = 5;
        public const int VENUE_MODE_EXPO = 6;
        public const int VENUE_MODE_COUNT = 7;

        // ---- v2.4.0 Fast Multiplayer Sync & Latency Turbo Constants ----
        public const float DEFAULT_SYNC_INTERVAL_SECONDS = 2.0f;
        public const float DEFAULT_SYNC_DRIFT_THRESHOLD_SECONDS = 1.0f;
        public const float FAST_CONVERGE_DRIFT_THRESHOLD_SECONDS = 0.6f;
        public const float AVPRO_SEEK_COMPENSATION_SECONDS = 0.25f;
        public const float MIN_DRIFT_SEEK_COOLDOWN_SECONDS = 4.0f;

        // ---- v2.5.0 Club & Disco Lightshow Constants ----
        public const int LIGHTSHOW_AUTO = 0;
        public const int LIGHTSHOW_RAVE = 1;
        public const int LIGHTSHOW_LASER = 2;
        public const int LIGHTSHOW_CHILL = 3;
        public const int LIGHTSHOW_STROBE = 4;
        public const int LIGHTSHOW_OFF = 5;
        public const int LIGHTSHOW_PRESET_COUNT = 6;

        // ---- v2.7.2 Synced Ambilight Preset Constants ----
        public const int AMBILIGHT_OFF = 0;
        public const int AMBILIGHT_SUBTLE = 1;
        public const int AMBILIGHT_VIVID = 2;
        public const int AMBILIGHT_PRESET_COUNT = 3;

        // ---- v2.8.0 Remote Moderation, Group Control & Lobby Kill-Switch Constants ----
        public const int MOD_TOGGLE_INHERIT = -1;
        public const int MOD_TOGGLE_OFF = 0;
        public const int MOD_TOGGLE_ON = 1;

        public const int GROUP_CONTROL_INHERIT = -1;
        public const int GROUP_CONTROL_OPEN = 0;
        public const int GROUP_CONTROL_STAFF_ONLY = 1;
        public const int GROUP_CONTROL_LEAD_ONLY = 2;

        // ---- v2.12.0 Local Quality/Eco-Mode & Audience Reactions Constants ----
        public const int QUALITY_AUTO = 0;
        public const int QUALITY_720P = 1;
        public const int QUALITY_480P = 2;
        public const int QUALITY_AUDIO_ONLY = 3;
        public const int QUALITY_MODE_COUNT = 4;

        public const int REACTION_NONE = 0;
        public const int REACTION_APPLAUSE = 1;
        public const int REACTION_HEART = 2;
        public const int REACTION_STAR = 3;
        public const int REACTION_FIRE = 4;
        public const int REACTION_CHEER = 5;

        // ---- v2.13.0 Show-Design Fixture Bitmasks & BPM/Transition Constants ----
        public const int FIXTURE_MOVING_HEADS = 1;
        public const int FIXTURE_BEAMS = 2;
        public const int FIXTURE_LASERS = 4;
        public const int FIXTURE_LED_BARS = 8;
        public const int FIXTURE_DANCEFLOOR = 16;
        public const int FIXTURE_ALL = 31;

        // ---- v2.22.0 Branding Engine v2 Packed Bitfields & Signage Constants ----
        public const int BRANDING_FX_DEFAULT = 134217664; // (127 << 6) | (127 << 13) | (127 << 20)
        public const int BRANDING_EXTRAS_DEFAULT = 0;
        public const int BRANDING_PCT_INHERIT = 127;

        public const int SIGNAGE_FX_STATIC = 0;
        public const int SIGNAGE_FX_PULSE = 1;
        public const int SIGNAGE_FX_SCANLINE = 2;
        public const int SIGNAGE_FX_SWEEP = 3;
        public const int SIGNAGE_FX_AUDIOLINK = 4;
        public const int SIGNAGE_FX_COUNT = 5;

        public const int FRAME_STYLE_NEON = 0;
        public const int FRAME_STYLE_MINIMAL = 1;
        public const int FRAME_STYLE_NONE = 2;
        public const int FRAME_STYLE_COUNT = 3;

        public const int BRAND_DROP_CONFETTI = 0;
        public const int BRAND_DROP_SPARK = 1;
        public const int BRAND_DROP_BURST = 2;
        public const int BRAND_DROP_COUNT = 3;

        public const int MAX_CUSTOM_SCENE_LAYERS = 8;

        // ---- v3.0.0 API v2 Real-Time Stream & Multi-Player Burst Relay Constants ----
        public const int V2_PROTOCOL_VERSION = 2;
        public const int V2_PNG_HEADER_SIZE = 12;
        public const int V2_PNG_FLAG_HEARTBEAT = 1;
        public const int V2_PNG_HEADER_VERSION = 1;
        public const int V2_PNG_DIM_HEARTBEAT = 16;
        public const int V2_PNG_DIM_SMALL = 64;
        public const int V2_PNG_DIM_LARGE = 128;
        public const int V2_PNG_MAX_SMALL_PAYLOAD = 12276;
        public const int V2_PNG_MAX_PAYLOAD_BYTES = 49140;
        public const int V2_RELAY_MAX_JSON_CHARS = 4096;
        public const int V2_IMAGE_FAIL_DISABLE_THRESHOLD = 2;

        public static string[] GetDefaultAudioExtensions()
        {
            return new string[]
            {
                ".mp3", ".ogg", ".wav", ".flac", ".aac", ".m4a", ".opus"
            };
        }

        public static string ExtractHost(string url)
        {
            if (string.IsNullOrEmpty(url))
            {
                return "";
            }

            string trimmed = url.Trim();
            int schemeIdx = trimmed.IndexOf("://");
            int hostStart = schemeIdx >= 0 ? schemeIdx + 3 : 0;
            if (hostStart >= trimmed.Length)
            {
                return "";
            }

            int hostEnd = trimmed.Length;
            for (int i = hostStart; i < trimmed.Length; i++)
            {
                char c = trimmed[i];
                if (c == '/' || c == '?' || c == '#' || c == ':')
                {
                    hostEnd = i;
                    break;
                }
            }

            if (hostEnd <= hostStart)
            {
                return "";
            }

            return trimmed.Substring(hostStart, hostEnd - hostStart).ToLower();
        }

        public static string ExtractPathLower(string url)
        {
            if (string.IsNullOrEmpty(url))
            {
                return "";
            }

            string trimmed = url.Trim();
            int schemeIdx = trimmed.IndexOf("://");
            int searchStart = schemeIdx >= 0 ? schemeIdx + 3 : 0;
            int pathStart = trimmed.IndexOf('/', searchStart);
            if (pathStart < 0)
            {
                return "";
            }

            int pathEnd = trimmed.Length;
            for (int i = pathStart; i < trimmed.Length; i++)
            {
                char c = trimmed[i];
                if (c == '?' || c == '#')
                {
                    pathEnd = i;
                    break;
                }
            }

            return trimmed.Substring(pathStart, pathEnd - pathStart).ToLower();
        }

        public static bool IsAudioOnlyUrl(string url, string[] audioExtensions)
        {
            if (string.IsNullOrEmpty(url))
            {
                return false;
            }

            string path = ExtractPathLower(url);
            string[] exts = (audioExtensions != null && audioExtensions.Length > 0)
                ? audioExtensions
                : GetDefaultAudioExtensions();

            for (int i = 0; i < exts.Length; i++)
            {
                string ext = exts[i];
                if (!string.IsNullOrEmpty(ext) && path.EndsWith(ext.ToLower()))
                {
                    return true;
                }
            }

            string host = ExtractHost(url);
            if (HostMatches(host, "soundcloud.com"))
            {
                return true;
            }

            string lower = url.ToLower();
            if (lower.IndexOf("media=audio") >= 0)
            {
                return true;
            }

            return false;
        }

        public static bool IsLiveStreamUrl(string url)
        {
            if (string.IsNullOrEmpty(url))
            {
                return false;
            }

            string trimmed = url.Trim();
            string lower = trimmed.ToLower();
            if (lower.StartsWith("rtsp://") || lower.StartsWith("rtmp://"))
            {
                return true;
            }

            string path = ExtractPathLower(trimmed);
            if (path.EndsWith(".m3u8"))
            {
                return true;
            }

            string trimmedPath = path;
            while (trimmedPath.Length > 1 && trimmedPath.EndsWith("/"))
            {
                trimmedPath = trimmedPath.Substring(0, trimmedPath.Length - 1);
            }

            string host = ExtractHost(trimmed);
            if (host == "clips.twitch.tv")
            {
                return false;
            }

            if (host == "twitch.tv" || host == "www.twitch.tv" || host == "m.twitch.tv")
            {
                if (string.IsNullOrEmpty(trimmedPath) || trimmedPath == "/")
                {
                    return false;
                }

                if (path.StartsWith("/videos/") ||
                    trimmedPath == "/videos" ||
                    path.StartsWith("/clip/") ||
                    trimmedPath == "/clip" ||
                    path.StartsWith("/collections/") ||
                    trimmedPath == "/collections" ||
                    path.StartsWith("/directory") ||
                    path.StartsWith("/search") ||
                    path.StartsWith("/settings") ||
                    path.StartsWith("/downloads") ||
                    path.IndexOf("/clip/") >= 0 ||
                    path.IndexOf("/video/") >= 0 ||
                    path.IndexOf("/videos/") >= 0 ||
                    trimmedPath.EndsWith("/videos") ||
                    trimmedPath.EndsWith("/clips"))
                {
                    return false;
                }

                return true;
            }

            if (host == "kick.com" || host == "www.kick.com" || host == "m.kick.com")
            {
                if (string.IsNullOrEmpty(trimmedPath) || trimmedPath == "/")
                {
                    return false;
                }

                if (path.StartsWith("/video/") ||
                    trimmedPath == "/video" ||
                    path.StartsWith("/clip/") ||
                    trimmedPath == "/clip" ||
                    path.StartsWith("/videos/") ||
                    trimmedPath == "/videos" ||
                    path.StartsWith("/clips/") ||
                    trimmedPath == "/clips" ||
                    path.IndexOf("/video/") >= 0 ||
                    path.IndexOf("/clip/") >= 0 ||
                    path.IndexOf("/videos/") >= 0 ||
                    path.IndexOf("/clips/") >= 0 ||
                    trimmedPath.EndsWith("/videos") ||
                    trimmedPath.EndsWith("/clips"))
                {
                    return false;
                }

                return true;
            }

            if (host == "youtube.com" || host == "www.youtube.com" || host == "m.youtube.com")
            {
                if (path.StartsWith("/live/") || trimmedPath.EndsWith("/live"))
                {
                    return true;
                }

                return false;
            }

            return false;
        }

        public static int DetectMediaType(string url, int explicitMediaType, string[] audioExtensions)
        {
            if (explicitMediaType == MEDIA_AUDIO || explicitMediaType == MEDIA_LIVE)
            {
                return explicitMediaType;
            }

            if (IsAudioOnlyUrl(url, audioExtensions))
            {
                return MEDIA_AUDIO;
            }

            if (IsLiveStreamUrl(url))
            {
                return MEDIA_LIVE;
            }

            return MEDIA_VIDEO;
        }

        public static bool HostMatches(string host, string pattern)
        {
            if (string.IsNullOrEmpty(host) || string.IsNullOrEmpty(pattern))
            {
                return false;
            }

            string h = host.ToLower();
            string p = pattern.ToLower();
            if (p.StartsWith("."))
            {
                p = p.Substring(1);
            }

            if (h == p)
            {
                return true;
            }

            return h.EndsWith("." + p);
        }

        /// <summary>
        /// Chooses the optimal VRChat video backend (AVPro vs UnityVideo).
        /// Audio-only media (.mp3, .flac, .ogg, .aac, .m4a, .opus) prefers AVPro because
        /// VRCUnityVideoPlayer (Windows MediaFoundation) rejects audio-only files without a video track,
        /// while AVPro plays audio-only reliably across PC/Quest/iOS and feeds AudioLink via VRCAVProVideoSpeaker.
        /// </summary>
        public static int ResolveBackend(
            int requestedBackend,
            int mediaType,
            string url,
            int platformDefaultBackend,
            string[] domainKeys,
            int[] domainBackends,
            bool hasAvPro,
            bool hasUnity)
        {
            if (!hasAvPro && !hasUnity)
            {
                return BACKEND_AUTO;
            }

            if (!hasAvPro)
            {
                return BACKEND_UNITY;
            }

            if (!hasUnity)
            {
                return BACKEND_AVPRO;
            }

            if (requestedBackend == BACKEND_AVPRO || requestedBackend == BACKEND_UNITY)
            {
                return requestedBackend;
            }

            if (mediaType == MEDIA_LIVE || IsLiveStreamUrl(url))
            {
                return BACKEND_AVPRO;
            }

            if (mediaType == MEDIA_AUDIO)
            {
                return BACKEND_AVPRO;
            }

            string host = ExtractHost(url);
            if (!string.IsNullOrEmpty(host) && domainKeys != null && domainBackends != null)
            {
                int count = domainKeys.Length < domainBackends.Length ? domainKeys.Length : domainBackends.Length;
                for (int i = 0; i < count; i++)
                {
                    if (HostMatches(host, domainKeys[i]))
                    {
                        int mapped = domainBackends[i];
                        if (mapped == BACKEND_AVPRO || mapped == BACKEND_UNITY)
                        {
                            return mapped;
                        }
                    }
                }
            }

            if (platformDefaultBackend == BACKEND_AVPRO || platformDefaultBackend == BACKEND_UNITY)
            {
                return platformDefaultBackend;
            }

            return BACKEND_AVPRO;
        }

        public static int GetFallbackBackend(int failedBackend, bool hasAvPro, bool hasUnity)
        {
            if (failedBackend == BACKEND_AVPRO && hasUnity)
            {
                return BACKEND_UNITY;
            }

            if (failedBackend == BACKEND_UNITY && hasAvPro)
            {
                return BACKEND_AVPRO;
            }

            return failedBackend;
        }

        public static float ComputeTargetTime(
            double startServerTime,
            double currentServerTime,
            bool isPaused,
            float pauseTime,
            float duration,
            bool loop)
        {
            if (isPaused)
            {
                return pauseTime < 0f ? 0f : pauseTime;
            }

            double elapsed = currentServerTime - startServerTime;
            if (elapsed < 0.0)
            {
                elapsed = 0.0;
            }

            if (duration > 0.01f && !float.IsInfinity(duration))
            {
                if (loop)
                {
                    elapsed = elapsed % (double)duration;
                }
                else if (elapsed > (double)duration)
                {
                    elapsed = (double)duration;
                }
            }

            return (float)elapsed;
        }

        public static bool ShouldCorrectDrift(
            float localTime,
            float targetTime,
            float thresholdSeconds,
            bool isLive)
        {
            return ShouldCorrectDriftLoopAware(localTime, targetTime, thresholdSeconds, isLive, false, 0f);
        }

        public static bool ShouldCorrectDriftLoopAware(
            float localTime,
            float targetTime,
            float thresholdSeconds,
            bool isLive,
            bool loop,
            float duration)
        {
            if (isLive)
            {
                return false;
            }

            float threshold = thresholdSeconds < 0.5f ? 0.5f : thresholdSeconds;
            float diff = localTime - targetTime;
            if (diff < 0f)
            {
                diff = -diff;
            }

            if (loop && duration > 0.01f && !float.IsInfinity(duration))
            {
                float wrapped = duration - diff;
                if (wrapped < 0f) wrapped = -wrapped;
                if (wrapped < diff) diff = wrapped;
            }

            return diff >= threshold;
        }

        public static bool CanControl(int lockMode, bool isMaster, bool isInstanceOwner)
        {
            if (lockMode == LOCK_EVERYONE)
            {
                return true;
            }

            if (lockMode == LOCK_MASTER)
            {
                return isMaster || isInstanceOwner;
            }

            if (lockMode == LOCK_INSTANCE_OWNER)
            {
                return isInstanceOwner;
            }

            if (lockMode == LOCK_APPROVAL)
            {
                return isMaster || isInstanceOwner;
            }

            return false;
        }

        public static bool CanSubmitPending(int lockMode, bool isMaster, bool isInstanceOwner)
        {
            return lockMode == LOCK_APPROVAL && !isMaster && !isInstanceOwner;
        }

        public static float ClampVolume(float value)
        {
            if (value < 0f) return 0f;
            if (value > 1f) return 1f;
            return value;
        }

        public static int ParseBackendString(string value, int fallback)
        {
            if (string.IsNullOrEmpty(value))
            {
                return fallback;
            }

            string lower = value.Trim().ToLower();
            if (lower == "avpro") return BACKEND_AVPRO;
            if (lower == "unity") return BACKEND_UNITY;
            if (lower == "auto") return BACKEND_AUTO;
            return fallback;
        }

        public static int ParseMediaTypeString(string value)
        {
            if (string.IsNullOrEmpty(value))
            {
                return MEDIA_VIDEO;
            }

            string lower = value.Trim().ToLower();
            if (lower == "audio") return MEDIA_AUDIO;
            if (lower == "live") return MEDIA_LIVE;
            return MEDIA_VIDEO;
        }

        public static string FormatTime(float seconds)
        {
            if (float.IsNaN(seconds) || float.IsInfinity(seconds) || seconds < 0f)
            {
                return "LIVE";
            }

            int total = (int)seconds;
            int hours = total / 3600;
            int mins = (total % 3600) / 60;
            int secs = total % 60;

            string mStr = mins < 10 ? ("0" + mins.ToString()) : mins.ToString();
            string sStr = secs < 10 ? ("0" + secs.ToString()) : secs.ToString();
            if (hours > 0)
            {
                return hours.ToString() + ":" + mStr + ":" + sStr;
            }

            return mStr + ":" + sStr;
        }

        public static int ShiftQueueOnPop(int count)
        {
            if (count <= 0)
            {
                return 0;
            }

            return count - 1;
        }

        public static string ExtractYouTubeVideoId(string url)
        {
            if (string.IsNullOrEmpty(url))
            {
                return "";
            }

            string trimmed = url.Trim();
            string host = ExtractHost(trimmed);
            if (!HostMatches(host, "youtube.com") && !HostMatches(host, "youtu.be"))
            {
                return "";
            }

            int schemeIdx = trimmed.IndexOf("://");
            int searchStart = schemeIdx >= 0 ? schemeIdx + 3 : 0;
            int pathStart = trimmed.IndexOf('/', searchStart);
            if (pathStart < 0)
            {
                return "";
            }

            string candidate = "";
            if (HostMatches(host, "youtu.be"))
            {
                candidate = trimmed.Substring(pathStart + 1);
            }
            else
            {
                string pathLower = ExtractPathLower(trimmed);
                if (pathLower.StartsWith("/shorts/"))
                {
                    candidate = trimmed.Substring(pathStart + 8);
                }
                else if (pathLower.StartsWith("/live/"))
                {
                    candidate = trimmed.Substring(pathStart + 6);
                }
                else if (pathLower.StartsWith("/embed/"))
                {
                    candidate = trimmed.Substring(pathStart + 7);
                }
                else
                {
                    int qIdx = trimmed.IndexOf('?', pathStart);
                    if (qIdx >= 0)
                    {
                        string query = trimmed.Substring(qIdx + 1);
                        int vIdx = -1;
                        if (query.StartsWith("v="))
                        {
                            vIdx = 2;
                        }
                        else
                        {
                            int ampV = query.IndexOf("&v=");
                            if (ampV >= 0)
                            {
                                vIdx = ampV + 3;
                            }
                        }
                        if (vIdx >= 0 && vIdx < query.Length)
                        {
                            candidate = query.Substring(vIdx);
                        }
                    }
                }
            }

            if (string.IsNullOrEmpty(candidate))
            {
                return "";
            }

            int endIdx = candidate.Length;
            for (int i = 0; i < candidate.Length; i++)
            {
                char c = candidate[i];
                if (c == '&' || c == '?' || c == '#' || c == '/')
                {
                    endIdx = i;
                    break;
                }
            }

            string id = candidate.Substring(0, endIdx);
            if (id.Length < 6 || id.Length > 20)
            {
                return "";
            }
            return id;
        }

        public static string NormalizeUrlForMatch(string url)
        {
            if (string.IsNullOrEmpty(url))
            {
                return "";
            }

            string trimmed = url.Trim();
            string ytId = ExtractYouTubeVideoId(trimmed);
            if (!string.IsNullOrEmpty(ytId))
            {
                return "yt:" + ytId;
            }

            int schemeIdx = trimmed.IndexOf("://");
            if (schemeIdx > 0)
            {
                int hostStart = schemeIdx + 3;
                int pathStart = trimmed.IndexOf('/', hostStart);
                if (pathStart < 0)
                {
                    return trimmed.ToLower();
                }

                string head = trimmed.Substring(0, pathStart).ToLower();
                string tail = trimmed.Substring(pathStart);
                while (tail.Length > 1 && tail.EndsWith("/"))
                {
                    tail = tail.Substring(0, tail.Length - 1);
                }
                return head + tail;
            }

            return trimmed.ToLower();
        }

        public static int FindMatchingSlot(string rawUrl, string[] catalogSourceUrls, int[] catalogSlots, int trackCount)
        {
            if (string.IsNullOrEmpty(rawUrl) || catalogSourceUrls == null || catalogSlots == null || trackCount <= 0)
            {
                return -1;
            }

            string targetKey = NormalizeUrlForMatch(rawUrl);
            if (string.IsNullOrEmpty(targetKey))
            {
                return -1;
            }

            int limit = trackCount;
            if (catalogSourceUrls.Length < limit) limit = catalogSourceUrls.Length;
            if (catalogSlots.Length < limit) limit = catalogSlots.Length;

            for (int i = 0; i < limit; i++)
            {
                string candidate = catalogSourceUrls[i];
                if (string.IsNullOrEmpty(candidate)) continue;
                if (NormalizeUrlForMatch(candidate) == targetKey)
                {
                    int slot = catalogSlots[i];
                    if (slot >= 0 && slot < MAX_SLOTS)
                    {
                        return slot;
                    }
                }
            }

            return -1;
        }

        public static int ComputeServerListPage(int globalSlot)
        {
            if (globalSlot < 0) return 0;
            int page = globalSlot / SERVER_LIST_PAGE_SIZE;
            if (page >= MAX_SERVER_LIST_PAGES) return MAX_SERVER_LIST_PAGES - 1;
            return page;
        }

        public static int FindServerListItemIndexBySlot(int[] pageSlots, int pageItemCount, int targetSlot)
        {
            if (pageSlots == null || pageItemCount <= 0 || targetSlot < 0) return -1;
            int limit = pageItemCount < pageSlots.Length ? pageItemCount : pageSlots.Length;
            for (int i = 0; i < limit; i++)
            {
                if (pageSlots[i] == targetSlot)
                {
                    return i;
                }
            }
            return -1;
        }

        /// <summary>
        /// Selects the next queue index to play.
        /// When fairQueueEnabled is false, always returns 0 (FIFO).
        /// When fairQueueEnabled is true, performs deterministic round-robin across unique
        /// owner player IDs (ordered circularly after lastOwnerId), preserving FIFO order
        /// among items owned by the same player.
        /// </summary>
        public static int SelectNextQueueIndex(int[] ownerIds, int count, int lastOwnerId, bool fairQueueEnabled)
        {
            if (count <= 0)
            {
                return -1;
            }

            if (!fairQueueEnabled || ownerIds == null || ownerIds.Length == 0)
            {
                return 0;
            }

            int limit = count < ownerIds.Length ? count : ownerIds.Length;
            if (limit <= 1 || lastOwnerId < 0)
            {
                return 0;
            }

            int bestAboveIdx = -1;
            int bestAboveOwner = int.MaxValue;
            int bestWrapIdx = -1;
            int bestWrapOwner = int.MaxValue;

            for (int i = 0; i < limit; i++)
            {
                int oid = ownerIds[i];
                if (oid > lastOwnerId)
                {
                    if (bestAboveIdx < 0 || oid < bestAboveOwner)
                    {
                        bestAboveOwner = oid;
                        bestAboveIdx = i;
                    }
                }
                else if (oid < lastOwnerId)
                {
                    if (bestWrapIdx < 0 || oid < bestWrapOwner)
                    {
                        bestWrapOwner = oid;
                        bestWrapIdx = i;
                    }
                }
            }

            if (bestAboveIdx >= 0)
            {
                return bestAboveIdx;
            }

            if (bestWrapIdx >= 0)
            {
                return bestWrapIdx;
            }

            return 0;
        }

        /// <summary>
        /// Computes the minimum number of skip votes needed (at least 1, rounded up via ceil).
        /// </summary>
        public static int ComputeSkipVotesNeeded(int activePlayerCount, float ratio)
        {
            if (activePlayerCount <= 1)
            {
                return 1;
            }

            float r = ratio;
            if (float.IsNaN(r) || float.IsInfinity(r) || r <= 0f)
            {
                r = 0.5f;
            }
            else if (r > 1f)
            {
                r = 1f;
            }

            float exact = (float)activePlayerCount * r;
            int floorVal = (int)exact;
            int needed = (exact - (float)floorVal > 0.0001f) ? (floorVal + 1) : floorVal;
            if (needed < 1) needed = 1;
            if (needed > activePlayerCount) needed = activePlayerCount;
            return needed;
        }

        /// <summary>
        /// Counts unique voter IDs that are currently present in the active player ID list.
        /// Automatically excludes disconnected voters and duplicate entries.
        /// </summary>
        public static int CountActiveVoters(int[] voterIds, int voterCount, int[] activePlayerIds, int activeCount)
        {
            if (voterIds == null || activePlayerIds == null || voterCount <= 0 || activeCount <= 0)
            {
                return 0;
            }

            int vLimit = voterCount < voterIds.Length ? voterCount : voterIds.Length;
            int aLimit = activeCount < activePlayerIds.Length ? activeCount : activePlayerIds.Length;
            int valid = 0;

            for (int i = 0; i < vLimit; i++)
            {
                int vid = voterIds[i];

                bool duplicate = false;
                for (int prev = 0; prev < i; prev++)
                {
                    if (voterIds[prev] == vid)
                    {
                        duplicate = true;
                        break;
                    }
                }
                if (duplicate)
                {
                    continue;
                }

                for (int j = 0; j < aLimit; j++)
                {
                    if (activePlayerIds[j] == vid)
                    {
                        valid++;
                        break;
                    }
                }
            }

            return valid;
        }

        /// <summary>
        /// Finds the active subtitle cue index for currentTime using an O(1) hint check
        /// followed by O(log N) binary search over ascending start times. Returns -1 if none active.
        /// </summary>
        public static int FindSubtitleCueIndex(float[] starts, float[] ends, int count, float currentTime, int hintIndex)
        {
            if (starts == null || ends == null || count <= 0 || float.IsNaN(currentTime) || float.IsInfinity(currentTime))
            {
                return -1;
            }

            int limit = count;
            if (starts.Length < limit) limit = starts.Length;
            if (ends.Length < limit) limit = ends.Length;
            if (limit <= 0)
            {
                return -1;
            }

            if (hintIndex >= 0 && hintIndex < limit)
            {
                if (currentTime >= starts[hintIndex] && currentTime < ends[hintIndex])
                {
                    if (hintIndex + 1 >= limit || currentTime < starts[hintIndex + 1])
                    {
                        return hintIndex;
                    }
                }

                int next = hintIndex + 1;
                if (next < limit)
                {
                    if (currentTime >= starts[next] && currentTime < ends[next])
                    {
                        if (next + 1 >= limit || currentTime < starts[next + 1])
                        {
                            return next;
                        }
                    }

                    if (currentTime >= ends[hintIndex] && currentTime < starts[next])
                    {
                        return -1;
                    }
                }
            }

            int lo = 0;
            int hi = limit - 1;
            int candidate = -1;
            while (lo <= hi)
            {
                int mid = lo + ((hi - lo) >> 1);
                if (starts[mid] <= currentTime)
                {
                    candidate = mid;
                    lo = mid + 1;
                }
                else
                {
                    hi = mid - 1;
                }
            }

            if (candidate < 0)
            {
                return -1;
            }

            if (currentTime < ends[candidate])
            {
                return candidate;
            }

            // Bounded lookback in case a preceding cue spans over a shorter nested cue
            int lookback = candidate - 4;
            if (lookback < 0) lookback = 0;
            for (int i = candidate - 1; i >= lookback; i--)
            {
                if (currentTime >= starts[i] && currentTime < ends[i])
                {
                    return i;
                }
            }

            return -1;
        }

        /// <summary>
        /// Finds the active chapter index (largest index i with chapterTimes[i] <= currentTime).
        /// Returns -1 if no chapters exist or currentTime is before the first chapter.
        /// </summary>
        public static int FindChapterIndex(float[] chapterTimes, int count, float currentTime)
        {
            if (chapterTimes == null || count <= 0 || float.IsNaN(currentTime) || float.IsInfinity(currentTime))
            {
                return -1;
            }

            int limit = count < chapterTimes.Length ? count : chapterTimes.Length;
            if (limit <= 0)
            {
                return -1;
            }

            int lo = 0;
            int hi = limit - 1;
            int result = -1;
            while (lo <= hi)
            {
                int mid = lo + ((hi - lo) >> 1);
                if (chapterTimes[mid] <= currentTime)
                {
                    result = mid;
                    lo = mid + 1;
                }
                else
                {
                    hi = mid - 1;
                }
            }

            return result;
        }

        /// <summary>
        /// Checks whether currentTime falls inside any SponsorBlock skip segment [start, end).
        /// Returns the segment end time (> 0) to seek to, or -1f if not inside any skip segment.
        /// </summary>
        public static float FindActiveSkipSegment(float[] segStarts, float[] segEnds, int count, float currentTime)
        {
            if (segStarts == null || segEnds == null || count <= 0 || float.IsNaN(currentTime) || float.IsInfinity(currentTime))
            {
                return -1f;
            }

            int limit = count;
            if (segStarts.Length < limit) limit = segStarts.Length;
            if (segEnds.Length < limit) limit = segEnds.Length;
            if (limit <= 0)
            {
                return -1f;
            }

            float targetEnd = -1f;
            for (int i = 0; i < limit; i++)
            {
                float s = segStarts[i];
                float e = segEnds[i];
                if (e > s && e > 0f && currentTime >= s && currentTime < e)
                {
                    if (e > targetEnd)
                    {
                        targetEnd = e;
                    }
                }
            }

            return targetEnd;
        }

        /// <summary>
        /// Case-insensitive substring search against title or subtitle without StringComparison
        /// overloads (strict UdonSharp 1.x compatibility). Empty/whitespace query always matches.
        /// </summary>
        public static bool MatchesFilterQuery(string title, string subtitle, string query)
        {
            if (string.IsNullOrEmpty(query))
            {
                return true;
            }

            string q = query.Trim();
            if (q.Length == 0)
            {
                return true;
            }

            q = q.ToLower();
            if (!string.IsNullOrEmpty(title) && title.ToLower().IndexOf(q) >= 0)
            {
                return true;
            }

            if (!string.IsNullOrEmpty(subtitle) && subtitle.ToLower().IndexOf(q) >= 0)
            {
                return true;
            }

            return false;
        }

        /// <summary>
        /// Computes the 0-based UI page index for jumping into bucketIndex (0..bucketCount-1)
        /// of an alphabetically sorted Server List, clamped cleanly to 0..totalPages-1.
        /// </summary>
        public static int ComputeServerListBucketPage(int listItems, int rowCount, int bucketIndex, int bucketCount)
        {
            if (listItems <= 0 || rowCount <= 0 || bucketCount <= 1 || bucketIndex <= 0)
            {
                return 0;
            }

            int totalPages = (listItems - 1) / rowCount + 1;
            if (totalPages <= 1)
            {
                return 0;
            }

            int clampedBucket = bucketIndex;
            if (clampedBucket >= bucketCount)
            {
                clampedBucket = bucketCount - 1;
            }

            int page = (clampedBucket * totalPages) / bucketCount;
            if (page < 0) page = 0;
            if (page >= totalPages) page = totalPages - 1;
            return page;
        }

        /// <summary>
        /// Picks a collision-free remote room index in [0..maxRooms-1] from the server's
        /// suggestedFreeRooms list, starting at a deterministic offset from fallbackRandomIndex
        /// so concurrent joining instances spread out cleanly. Falls back to modulo random
        /// when the list is empty or contains no in-range room IDs.
        /// </summary>
        public static int PickSuggestedFreeRoom(int[] suggestedRooms, int maxRooms, int fallbackRandomIndex)
        {
            if (maxRooms <= 0)
            {
                return -1;
            }

            int safeIndex = fallbackRandomIndex;
            if (safeIndex == int.MinValue)
            {
                safeIndex = 0;
            }
            else if (safeIndex < 0)
            {
                safeIndex = -safeIndex;
            }

            if (suggestedRooms != null && suggestedRooms.Length > 0)
            {
                int len = suggestedRooms.Length;
                int start = safeIndex % len;
                for (int i = 0; i < len; i++)
                {
                    int candidate = suggestedRooms[(start + i) % len];
                    if (candidate >= 0 && candidate < maxRooms)
                    {
                        return candidate;
                    }
                }
            }

            return safeIndex % maxRooms;
        }

        /// <summary>
        /// Formats a 0-based room ID into a 1-based display string ("01".."09" for 0..8,
        /// and "10".."512" for >= 9).
        /// </summary>
        public static string FormatRoomNumber(int roomId)
        {
            if (roomId < 0)
            {
                return "00";
            }

            int displayNum = roomId + 1;
            if (displayNum < 10)
            {
                return "0" + displayNum.ToString();
            }

            return displayNum.ToString();
        }

        /// <summary>
        /// Returns a short display label for any of the 6 screen aspect ratio modes (v1.8.0+).
        /// </summary>
        public static string GetAspectModeLabel(int mode)
        {
            if (mode == ASPECT_16_9) return "16:9";
            if (mode == ASPECT_21_9) return "21:9";
            if (mode == ASPECT_4_3) return "4:3";
            if (mode == ASPECT_9_16) return "9:16";
            if (mode == ASPECT_FILL) return "Fill";
            return "Auto";
        }

        /// <summary>
        /// Computes an unsigned 32-bit FNV-1a hash over the UTF-8 byte sequence of text
        /// using the specified offset basis and prime. Pure C# / UdonSharp 1.x compatible.
        /// </summary>
        private static uint ComputeFnv1a32Utf8(string text, uint offsetBasis, uint prime)
        {
            uint h = offsetBasis;
            if (!string.IsNullOrEmpty(text))
            {
                int len = text.Length;
                for (int i = 0; i < len; i++)
                {
                    uint cp = (uint)text[i];
                    if (cp < 0x80u)
                    {
                        h = (h ^ cp) * prime;
                    }
                    else if (cp < 0x800u)
                    {
                        h = (h ^ (0xC0u | (cp >> 6))) * prime;
                        h = (h ^ (0x80u | (cp & 0x3Fu))) * prime;
                    }
                    else if (cp >= 0xD800u && cp <= 0xDBFFu && i + 1 < len)
                    {
                        uint low = (uint)text[i + 1];
                        if (low >= 0xDC00u && low <= 0xDFFFu)
                        {
                            cp = 0x10000u + (((cp - 0xD800u) << 10) | (low - 0xDC00u));
                            i++;
                            h = (h ^ (0xF0u | (cp >> 18))) * prime;
                            h = (h ^ (0x80u | ((cp >> 12) & 0x3Fu))) * prime;
                            h = (h ^ (0x80u | ((cp >> 6) & 0x3Fu))) * prime;
                            h = (h ^ (0x80u | (cp & 0x3Fu))) * prime;
                        }
                        else
                        {
                            h = (h ^ (0xE0u | (cp >> 12))) * prime;
                            h = (h ^ (0x80u | ((cp >> 6) & 0x3Fu))) * prime;
                            h = (h ^ (0x80u | (cp & 0x3Fu))) * prime;
                        }
                    }
                    else
                    {
                        h = (h ^ (0xE0u | (cp >> 12))) * prime;
                        h = (h ^ (0x80u | ((cp >> 6) & 0x3Fu))) * prime;
                        h = (h ^ (0x80u | (cp & 0x3Fu))) * prime;
                    }
                }
            }
            return h;
        }

        private static string FormatUintHex8(uint value)
        {
            const string hexDigits = "0123456789abcdef";
            string result = "";
            for (int shift = 28; shift >= 0; shift -= 4)
            {
                int nibble = (int)((value >> shift) & 0xFu);
                result = result + hexDigits.Substring(nibble, 1);
            }
            return result;
        }

        /// <summary>
        /// Computes a 32-bit FNV-1a hash over the UTF-8 byte sequence of text and returns
        /// an 8-character lowercase hexadecimal string. Pure C# / UdonSharp 1.x compatible
        /// (no System.Text.Encoding dependency; matches Python fnv1a_32 bit-for-bit).
        /// </summary>
        public static string ComputeFnv1a32Hex8(string text)
        {
            return FormatUintHex8(ComputeFnv1a32Utf8(text, 2166136261u, 16777619u));
        }

        /// <summary>
        /// Computes the 16-char lowercase Dual-FNV-1a-32 moderation identity hash over UTF-8
        /// bytes of (salt + ":" + norm) and (norm + "#" + salt), matching Python moderation_store.py bit-for-bit.
        /// </summary>
        public static string ComputeModerationIdentityHash(string displayName, string hashSalt)
        {
            if (string.IsNullOrEmpty(displayName))
            {
                return "";
            }

            string normalized = displayName.Trim().ToLower();
            if (normalized.Length == 0)
            {
                return "";
            }

            string salt = string.IsNullOrEmpty(hashSalt) ? "" : hashSalt.Trim();
            uint h1 = ComputeFnv1a32Utf8(salt + ":" + normalized, 2166136261u, 16777619u);
            uint h2 = ComputeFnv1a32Utf8(normalized + "#" + salt, 3735928559u, 2654435761u);
            return FormatUintHex8(h1) + FormatUintHex8(h2);
        }

        /// <summary>
        /// Computes the non-reversible 8-char hex room PIN verification tag shared bit-for-bit
        /// with the NS8 backend (rooms.py compute_room_pin_tag). Returns "" when pin is blank.
        /// </summary>
        public static string ComputeRoomPinTag(int room, int seq, string pin)
        {
            if (string.IsNullOrEmpty(pin))
            {
                return "";
            }

            string clean = pin.Trim();
            if (clean.Length == 0)
            {
                return "";
            }

            string payload = "vrv-pin-v1:" + room.ToString() + ":" + seq.ToString() + ":" + clean;
            string hex8 = ComputeFnv1a32Hex8(payload);
            for (int round = 0; round < 3; round++)
            {
                hex8 = ComputeFnv1a32Hex8(hex8 + ":" + payload);
            }
            return hex8;
        }

        private static string SanitizeKaraokeLine(string raw)
        {
            if (string.IsNullOrEmpty(raw))
            {
                return "";
            }

            string s = raw.Replace("\r\n", " ").Replace("\n", " ").Replace("\r", " ");
            s = s.Replace("<", "").Replace(">", "");
            return s.Trim();
        }

        /// <summary>
        /// Builds 3-line TMP rich text for Karaoke Stage Mode:
        /// previous line dimmed (#94A3B8 76%), active line bold (#38BDF8 118%),
        /// next line upcoming (#CBD5E1 84%), plus an intro preview before the first cue.
        /// </summary>
        public static string FormatKaraokeThreeLineText(
            string[] texts,
            int count,
            int activeIndex,
            float currentTime,
            float firstCueStart)
        {
            if (texts == null || count <= 0)
            {
                return "";
            }

            int limit = count < texts.Length ? count : texts.Length;
            if (limit <= 0)
            {
                return "";
            }

            if (activeIndex >= 0 && activeIndex < limit)
            {
                string prevLine = "";
                if (activeIndex - 1 >= 0)
                {
                    prevLine = SanitizeKaraokeLine(texts[activeIndex - 1]);
                }
                string currLine = SanitizeKaraokeLine(texts[activeIndex]);
                if (string.IsNullOrEmpty(currLine))
                {
                    return "";
                }
                string nextLine = "";
                if (activeIndex + 1 < limit)
                {
                    nextLine = SanitizeKaraokeLine(texts[activeIndex + 1]);
                }

                string output = "";
                if (!string.IsNullOrEmpty(prevLine))
                {
                    output = "<size=76%><color=#94A3B8>" + prevLine + "</color></size>\n";
                }
                output = output + "<b><size=118%><color=#38BDF8>" + currLine + "</color></size></b>";
                if (!string.IsNullOrEmpty(nextLine))
                {
                    output = output + "\n<size=84%><color=#CBD5E1>" + nextLine + "</color></size>";
                }
                return output;
            }

            // Intro preview before the first cue starts
            if (!float.IsNaN(currentTime) && !float.IsInfinity(currentTime) &&
                !float.IsNaN(firstCueStart) && !float.IsInfinity(firstCueStart) &&
                currentTime < firstCueStart)
            {
                string line0 = SanitizeKaraokeLine(texts[0]);
                if (string.IsNullOrEmpty(line0))
                {
                    return "";
                }

                float remaining = firstCueStart - currentTime;
                string introHeader;
                if (remaining > 0.5f)
                {
                    int secs = (int)(remaining + 0.999f);
                    introHeader = "<size=76%><color=#94A3B8>[Intro - " + secs.ToString() + "s]</color></size>";
                }
                else
                {
                    introHeader = "<size=76%><color=#94A3B8>[Intro]</color></size>";
                }

                string introOut = introHeader + "\n<size=84%><color=#CBD5E1>" + line0 + "</color></size>";
                if (limit > 1)
                {
                    string line1 = SanitizeKaraokeLine(texts[1]);
                    if (!string.IsNullOrEmpty(line1))
                    {
                        introOut = introOut + "\n<size=76%><color=#94A3B8>" + line1 + "</color></size>";
                    }
                }
                return introOut;
            }

            return "";
        }

        /// <summary>
        /// Formats a queued or active track title with an optional pure-ASCII singer/submitter prefix
        /// (e.g. "[Alice] Song Title"). Returns title unchanged if submittedBy is blank.
        /// </summary>
        public static string FormatTrackTitleWithSubmitter(string title, string submittedBy)
        {
            string safeTitle = string.IsNullOrEmpty(title) ? "" : title.Trim();
            if (string.IsNullOrEmpty(submittedBy))
            {
                return safeTitle;
            }

            string cleanSinger = submittedBy.Trim();
            if (cleanSinger.Length == 0)
            {
                return safeTitle;
            }

            string prefix = "[" + cleanSinger + "]";
            if (safeTitle.StartsWith(prefix))
            {
                return safeTitle;
            }

            if (string.IsNullOrEmpty(safeTitle))
            {
                return prefix;
            }

            return prefix + " " + safeTitle;
        }

        /// <summary>
        /// Computes the multi-instance watch-party ("Event-Sync") target playback position in seconds
        /// from NS8 room state Unix timestamps plus local elapsed time since the poll completed.
        /// Returns -1f if serverNowUnix or eventStartedAtUnix are invalid or zero.
        /// </summary>
        public static float ComputeEventSyncTargetTime(
            double serverNowUnix,
            double eventStartedAtUnix,
            float localElapsedSincePoll,
            float duration)
        {
            if (double.IsNaN(serverNowUnix) || double.IsInfinity(serverNowUnix) || serverNowUnix <= 0.0)
            {
                return -1f;
            }
            if (double.IsNaN(eventStartedAtUnix) || double.IsInfinity(eventStartedAtUnix) || eventStartedAtUnix <= 0.0)
            {
                return -1f;
            }

            float safeLocal = localElapsedSincePoll;
            if (float.IsNaN(safeLocal) || float.IsInfinity(safeLocal) || safeLocal < 0f)
            {
                safeLocal = 0f;
            }

            double target = (serverNowUnix - eventStartedAtUnix) + (double)safeLocal;
            if (target < 0.0)
            {
                target = 0.0;
            }

            if (duration > 0.01f && !float.IsNaN(duration) && !float.IsInfinity(duration))
            {
                if (target > (double)duration)
                {
                    target = (double)duration;
                }
            }

            return (float)target;
        }

        private static string SanitizeToastSegment(string raw, int maxContentLen)
        {
            if (string.IsNullOrEmpty(raw) || maxContentLen <= 0)
            {
                return "";
            }

            string s = raw.Replace("\r\n", " ").Replace("\n", " ").Replace("\r", " ").Replace("\t", " ");
            s = s.Replace("<", "").Replace(">", "").Trim();
            while (s.IndexOf("  ") >= 0)
            {
                s = s.Replace("  ", " ");
            }
            if (s.Length == 0)
            {
                return "";
            }

            if (s.Length > maxContentLen)
            {
                if (maxContentLen > 3)
                {
                    s = s.Substring(0, maxContentLen - 3).Trim() + "...";
                }
                else
                {
                    s = s.Substring(0, maxContentLen);
                }
            }

            return s;
        }

        /// <summary>
        /// Formats a pure-ASCII 1- or 2-line Now-Playing / Up-Next screen toast string,
        /// sanitizing markup/newlines and truncating each line safely to at most 96 characters.
        /// Returns empty string when currentTitle is blank.
        /// </summary>
        public static string FormatNowPlayingToast(string currentTitle, string nextTitle)
        {
            const int maxLineChars = 96;
            const string nowPrefix = "NOW PLAYING: ";
            const string nextPrefix = "UP NEXT: ";

            string cleanCurrent = SanitizeToastSegment(currentTitle, maxLineChars - nowPrefix.Length);
            if (string.IsNullOrEmpty(cleanCurrent))
            {
                return "";
            }

            string line1 = nowPrefix + cleanCurrent;
            string cleanNext = SanitizeToastSegment(nextTitle, maxLineChars - nextPrefix.Length);
            if (string.IsNullOrEmpty(cleanNext))
            {
                return line1;
            }

            return line1 + "\n" + nextPrefix + cleanNext;
        }

        // ---- v2.0.0 Pure Playback, Fade, A-B Repeat & Karaoke Pro Rules ----

        /// <summary>
        /// Clamps a visualizer shader mode strictly into [0..VIS_MODE_COUNT - 1].
        /// </summary>
        public static int ClampVisualizerMode(int mode)
        {
            if (mode < VIS_MODE_SPECTRUM) return VIS_MODE_SPECTRUM;
            if (mode >= VIS_MODE_COUNT) return VIS_MODE_COUNT - 1;
            return mode;
        }

        /// <summary>
        /// Cycles visualizer shader mode cleanly through [0..VIS_MODE_COUNT - 1].
        /// </summary>
        public static int CycleVisualizerMode(int mode)
        {
            return (ClampVisualizerMode(mode) + 1) % VIS_MODE_COUNT;
        }

        /// <summary>
        /// Returns the pure-ASCII display label for a visualizer shader mode.
        /// </summary>
        public static string GetVisualizerModeLabel(int mode)
        {
            int m = ClampVisualizerMode(mode);
            if (m == VIS_MODE_RADIAL) return "Radial";
            if (m == VIS_MODE_WAVE) return "Wave";
            if (m == VIS_MODE_SYNTHWAVE) return "Synthwave";
            if (m == VIS_MODE_PLASMA) return "Plasma";
            return "Spectrum";
        }

        /// <summary>
        /// Clamps a 3D stereo mode strictly into [STEREO_2D..STEREO_MODE_COUNT - 1].
        /// </summary>
        public static int ClampStereoMode(int mode)
        {
            if (mode < STEREO_2D) return STEREO_2D;
            if (mode >= STEREO_MODE_COUNT) return STEREO_MODE_COUNT - 1;
            return mode;
        }

        /// <summary>
        /// Cycles 3D stereo mode cleanly through [0..STEREO_MODE_COUNT - 1].
        /// </summary>
        public static int CycleStereoMode(int mode)
        {
            return (ClampStereoMode(mode) + 1) % STEREO_MODE_COUNT;
        }

        /// <summary>
        /// Clamps a screen aspect ratio mode strictly into [ASPECT_AUTO..ASPECT_MODE_COUNT - 1].
        /// </summary>
        public static int ClampAspectMode(int mode)
        {
            if (mode < ASPECT_AUTO) return ASPECT_AUTO;
            if (mode >= ASPECT_MODE_COUNT) return ASPECT_MODE_COUNT - 1;
            return mode;
        }

        /// <summary>
        /// Cycles screen aspect ratio mode cleanly through [0..ASPECT_MODE_COUNT - 1].
        /// </summary>
        public static int CycleAspectMode(int mode)
        {
            return (ClampAspectMode(mode) + 1) % ASPECT_MODE_COUNT;
        }

        /// <summary>
        /// Returns the Owner's already-resolved working backend (AVPro or UnityVideo) when
        /// resolvedNonce matches playbackNonce so late joiners skip repeating failed waterfalls.
        /// </summary>
        public static int ResolveEffectiveJoinerBackend(
            int backendOverride,
            int resolvedBackend,
            int playbackNonce,
            int resolvedNonce)
        {
            if (resolvedNonce >= 0 &&
                resolvedNonce == playbackNonce &&
                (resolvedBackend == BACKEND_AVPRO || resolvedBackend == BACKEND_UNITY))
            {
                return resolvedBackend;
            }

            return backendOverride;
        }

        /// <summary>
        /// Cycles 3-state loop mode cleanly: LOOP_OFF (0) -> LOOP_SINGLE (1) -> LOOP_QUEUE (2) -> LOOP_OFF (0).
        /// </summary>
        public static int CycleLoopMode(int mode)
        {
            if (mode == LOOP_OFF) return LOOP_SINGLE;
            if (mode == LOOP_SINGLE) return LOOP_QUEUE;
            return LOOP_OFF;
        }

        /// <summary>
        /// Returns a pure-ASCII display label for the 3-state loop mode ("Off", "Single", "Queue").
        /// </summary>
        public static string GetLoopModeLabel(int mode)
        {
            if (mode == LOOP_SINGLE) return "Single";
            if (mode == LOOP_QUEUE) return "Queue";
            return "Off";
        }

        /// <summary>
        /// Evaluates whether A-B repeat should wrap playback back to loopStart.
        /// Returns true only for non-live media when loopStart >= 0, loopEnd > loopStart + 1.0s,
        /// and currentTime has reached or passed loopEnd.
        /// </summary>
        public static bool EvaluateAbLoop(float currentTime, float loopStart, float loopEnd, bool isLive)
        {
            if (isLive)
            {
                return false;
            }
            if (float.IsNaN(currentTime) || float.IsInfinity(currentTime) ||
                float.IsNaN(loopStart) || float.IsInfinity(loopStart) ||
                float.IsNaN(loopEnd) || float.IsInfinity(loopEnd))
            {
                return false;
            }
            return loopStart >= 0f && loopEnd > loopStart + 1.0f && currentTime >= loopEnd;
        }

        /// <summary>
        /// Advances an audio fade gain smoothly from currentGain toward targetGain over fadeDuration.
        /// Output is strictly clamped to [0, 1] and handles fadeDuration &lt;= 0 by snapping to targetGain.
        /// </summary>
        public static float ComputeFadeGain(float currentGain, float targetGain, float deltaTime, float fadeDuration)
        {
            float target = (float.IsNaN(targetGain) || float.IsInfinity(targetGain)) ? 1f : ClampVolume(targetGain);
            float current = (float.IsNaN(currentGain) || float.IsInfinity(currentGain)) ? target : ClampVolume(currentGain);

            if (float.IsNaN(fadeDuration) || float.IsInfinity(fadeDuration) || fadeDuration <= 0f)
            {
                return target;
            }
            if (float.IsNaN(deltaTime) || float.IsInfinity(deltaTime) || deltaTime <= 0f)
            {
                return current;
            }

            float step = deltaTime / fadeDuration;
            if (current < target)
            {
                float nextUp = current + step;
                return nextUp > target ? target : ClampVolume(nextUp);
            }
            if (current > target)
            {
                float nextDown = current - step;
                return nextDown < target ? target : ClampVolume(nextDown);
            }
            return target;
        }

        private static string FormatPlaybackSpeedBadge(float playbackSpeed)
        {
            if (float.IsNaN(playbackSpeed) || float.IsInfinity(playbackSpeed) || playbackSpeed <= 0.1f)
            {
                return "";
            }
            float diff = playbackSpeed - 1.0f;
            if (diff < 0f) diff = -diff;
            if (diff <= 0.01f)
            {
                return "";
            }

            int hundredths = (int)(playbackSpeed * 100f + 0.5f);
            int whole = hundredths / 100;
            int frac = hundredths % 100;
            if (frac == 0)
            {
                return "[" + whole.ToString() + ".0x]";
            }
            if ((frac % 10) == 0)
            {
                return "[" + whole.ToString() + "." + (frac / 10).ToString() + "x]";
            }
            string fracStr = frac < 10 ? ("0" + frac.ToString()) : frac.ToString();
            return "[" + whole.ToString() + "." + fracStr + "x]";
        }

        /// <summary>
        /// Formats a pure-ASCII 1- or 2-line Karaoke Stage / DSP banner toast,
        /// including optional singer name, instrumental/pitch/speed badges, and upcoming track.
        /// Sanitizes markup/newlines and guarantees every line is at most 96 characters.
        /// </summary>
        public static string FormatKaraokeStageToast(
            string singer,
            string title,
            int pitchSemitones,
            float playbackSpeed,
            bool vocalReduce,
            string nextTitle)
        {
            const int maxLineChars = 96;
            const string nextPrefix = "UP NEXT: ";

            string cleanSinger = SanitizeToastSegment(singer, 24);
            string rawTitle = string.IsNullOrEmpty(title) ? "" : title.Trim();
            if (!string.IsNullOrEmpty(cleanSinger))
            {
                string bracketPrefix = "[" + cleanSinger + "]";
                if (rawTitle.StartsWith(bracketPrefix))
                {
                    rawTitle = rawTitle.Substring(bracketPrefix.Length).Trim();
                }
            }

            string badges = "";
            if (vocalReduce)
            {
                badges = badges + " [INST]";
            }
            if (pitchSemitones != 0)
            {
                string pitchSign = pitchSemitones > 0 ? "+" : "";
                badges = badges + " [" + pitchSign + pitchSemitones.ToString() + "st]";
            }
            string speedBadge = FormatPlaybackSpeedBadge(playbackSpeed);
            if (!string.IsNullOrEmpty(speedBadge))
            {
                badges = badges + " " + speedBadge;
            }

            string line1Prefix = !string.IsNullOrEmpty(cleanSinger)
                ? ("KARAOKE [" + cleanSinger + "]: ")
                : "KARAOKE: ";

            int titleBudget = maxLineChars - line1Prefix.Length - badges.Length;
            if (titleBudget < 4) titleBudget = 4;
            string cleanTitle = SanitizeToastSegment(rawTitle, titleBudget);
            if (string.IsNullOrEmpty(cleanTitle) && string.IsNullOrEmpty(cleanSinger))
            {
                return "";
            }

            string line1;
            if (!string.IsNullOrEmpty(cleanTitle))
            {
                line1 = line1Prefix + cleanTitle + badges;
            }
            else
            {
                line1 = "KARAOKE: " + cleanSinger + badges;
            }
            if (line1.Length > maxLineChars)
            {
                line1 = line1.Substring(0, maxLineChars - 3).Trim() + "...";
            }

            string cleanNext = SanitizeToastSegment(nextTitle, maxLineChars - nextPrefix.Length);
            if (string.IsNullOrEmpty(cleanNext))
            {
                return line1;
            }

            return line1 + "\n" + nextPrefix + cleanNext;
        }

        // ---- v2.1.0 Per-Room Idle Branding Rules ----

        /// <summary>
        /// Parses a room idle branding mode string ("global", "custom", "none") into
        /// BRANDING_GLOBAL (0), BRANDING_CUSTOM (1), or BRANDING_NONE (2).
        /// Null, blank, or unrecognized values default safely to BRANDING_GLOBAL.
        /// </summary>
        public static int ParseRoomBrandingMode(string rawMode)
        {
            if (string.IsNullOrEmpty(rawMode))
            {
                return BRANDING_GLOBAL;
            }

            string lower = rawMode.Trim().ToLower();
            if (lower == "custom") return BRANDING_CUSTOM;
            if (lower == "none") return BRANDING_NONE;
            return BRANDING_GLOBAL;
        }

        // ---- v2.4.0 Fast Multiplayer Sync & Latency Turbo Helpers ----

        /// <summary>
        /// Applies forward seek-latency compensation (e.g. +0.25s for AVPro decoder flush)
        /// to targetSeconds, clamping safely within [0, duration - 0.25f] for finite non-looping
        /// media or wrapping cleanly modulo duration when looping with duration > 1.0f.
        /// Always returns >= 0f.
        /// </summary>
        public static float ComputeCompensatedSeekTarget(
            float targetSeconds,
            float durationSeconds,
            float compensationSeconds,
            bool isLooping)
        {
            if (float.IsNaN(targetSeconds) || float.IsInfinity(targetSeconds))
            {
                return 0f;
            }

            float result = targetSeconds;
            if (!float.IsNaN(compensationSeconds) && !float.IsInfinity(compensationSeconds) && compensationSeconds > 0f)
            {
                result += compensationSeconds;
            }

            if (result < 0f)
            {
                result = 0f;
            }

            bool hasFiniteDuration = !float.IsNaN(durationSeconds) && !float.IsInfinity(durationSeconds) && durationSeconds > 0.01f;
            if (hasFiniteDuration)
            {
                if (isLooping && durationSeconds > 1.0f)
                {
                    if (result >= durationSeconds)
                    {
                        result = result % durationSeconds;
                    }
                    if (result < 0f)
                    {
                        result = 0f;
                    }
                }
                else
                {
                    float maxSeek = durationSeconds - 0.25f;
                    if (maxSeek < 0f)
                    {
                        maxSeek = 0f;
                    }
                    if (result > maxSeek)
                    {
                        result = maxSeek;
                    }
                }
            }

            return result < 0f ? 0f : result;
        }

        /// <summary>
        /// Anti-thrash drift check that enforces a minimum cooldown between automatic drift seeks
        /// before delegating to loop-aware drift evaluation.
        /// </summary>
        public static bool ShouldCorrectDriftWithCooldown(
            float currentTime,
            float targetTime,
            float thresholdSeconds,
            float secondsSinceLastSeek,
            float minSeekCooldownSeconds,
            bool isLive,
            bool isLooping,
            float durationSeconds)
        {
            if (isLive)
            {
                return false;
            }

            if (!float.IsNaN(minSeekCooldownSeconds) &&
                !float.IsInfinity(minSeekCooldownSeconds) &&
                minSeekCooldownSeconds > 0f)
            {
                if (float.IsNaN(secondsSinceLastSeek) || secondsSinceLastSeek < minSeekCooldownSeconds)
                {
                    return false;
                }
            }

            return ShouldCorrectDriftLoopAware(
                currentTime,
                targetTime,
                thresholdSeconds,
                false,
                isLooping,
                durationSeconds);
        }

        /// <summary>
        /// Pure-ASCII-safe trim for synced track titles (default maxLen = 80) to keep Udon
        /// manual serialization payloads lean without splitting UTF-16 surrogate pairs.
        /// </summary>
        public static string TrimSyncedTitle(string title, int maxLen = 80)
        {
            if (string.IsNullOrEmpty(title))
            {
                return "";
            }

            int limit = maxLen > 0 ? maxLen : 80;
            string s = title.Replace("\r\n", " ").Replace("\n", " ").Replace("\r", " ").Replace("\t", " ").Trim();
            if (s.Length <= limit)
            {
                return s;
            }

            if (limit > 3)
            {
                int cut = limit - 3;
                if (cut > 0 && cut < s.Length)
                {
                    uint last = (uint)s[cut - 1];
                    if (last >= 0xD800u && last <= 0xDBFFu)
                    {
                        cut--;
                    }
                }
                return s.Substring(0, cut).Trim() + "...";
            }

            int rawCut = limit;
            if (rawCut > 0 && rawCut < s.Length)
            {
                uint last = (uint)s[rawCut - 1];
                if (last >= 0xD800u && last <= 0xDBFFu)
                {
                    rawCut--;
                }
            }
            return s.Substring(0, rawCut);
        }

        /// <summary>
        /// Zero-starvation string download scheduler selector (v2.4.2).
        /// Prevents frequent room-state polling from running twice in a row while any
        /// non-room-state request (config, catalog, server-list index/page/search, or
        /// subtitles) is waiting in the queue. Picks the lowest numeric priority
        /// (FIFO on tie) among non-room-state entries when lastDispatchedKind == roomStateKind,
        /// or across all entries otherwise.
        /// </summary>
        public static int SelectNextStringQueueIndex(
            int[] kinds,
            int[] prios,
            int count,
            int lastDispatchedKind,
            int roomStateKind)
        {
            if (count <= 0 || kinds == null || prios == null)
            {
                return -1;
            }

            int limit = count;
            if (kinds.Length < limit) limit = kinds.Length;
            if (prios.Length < limit) limit = prios.Length;
            if (limit <= 0)
            {
                return -1;
            }

            if (lastDispatchedKind == roomStateKind)
            {
                int yieldIdx = -1;
                int yieldPrio = int.MaxValue;
                for (int i = 0; i < limit; i++)
                {
                    if (kinds[i] == roomStateKind)
                    {
                        continue;
                    }
                    if (yieldIdx < 0 || prios[i] < yieldPrio)
                    {
                        yieldPrio = prios[i];
                        yieldIdx = i;
                    }
                }
                if (yieldIdx >= 0)
                {
                    return yieldIdx;
                }
            }

            int bestIdx = 0;
            int bestPrio = prios[0];
            for (int i = 1; i < limit; i++)
            {
                if (prios[i] < bestPrio)
                {
                    bestPrio = prios[i];
                    bestIdx = i;
                }
            }
            return bestIdx;
        }

        // ---- v2.5.0 Club & Disco Lightshow Pure Rules & Kinematics ----

        /// <summary>
        /// Clamps a lightshow preset ID strictly into [LIGHTSHOW_AUTO..LIGHTSHOW_OFF] (0..5).
        /// </summary>
        public static int ClampLightshowPreset(int preset)
        {
            if (preset < LIGHTSHOW_AUTO) return LIGHTSHOW_AUTO;
            if (preset > LIGHTSHOW_OFF) return LIGHTSHOW_OFF;
            return preset;
        }

        /// <summary>
        /// Returns the pure-ASCII display label for a club lightshow preset.
        /// </summary>
        public static string GetLightshowPresetLabel(int preset)
        {
            int p = ClampLightshowPreset(preset);
            if (p == LIGHTSHOW_RAVE) return "Rave";
            if (p == LIGHTSHOW_LASER) return "Laser";
            if (p == LIGHTSHOW_CHILL) return "Chill";
            if (p == LIGHTSHOW_STROBE) return "Strobe";
            if (p == LIGHTSHOW_OFF) return "Off";
            return "Auto";
        }

        private static float SanitizeLightshowIntensity(float value)
        {
            if (float.IsNaN(value) || float.IsInfinity(value) || value < 0f)
            {
                return 0f;
            }
            if (value > 2.0f)
            {
                return 2.0f;
            }
            return value;
        }

        /// <summary>
        /// Computes the target club lightshow intensity based on synced preset, active playback
        /// state, media type (audio-only vs video/live), and creator tuning parameters.
        /// </summary>
        public static float ComputeLightshowTargetIntensity(
            int preset,
            bool isPlaying,
            int mediaType,
            float audioClubIntensity,
            float cinemaVideoIntensity,
            float idleIntensity)
        {
            int p = ClampLightshowPreset(preset);
            if (p == LIGHTSHOW_OFF)
            {
                return 0f;
            }

            float club = SanitizeLightshowIntensity(audioClubIntensity);
            float cinema = SanitizeLightshowIntensity(cinemaVideoIntensity);
            float idle = SanitizeLightshowIntensity(idleIntensity);

            if (p == LIGHTSHOW_AUTO)
            {
                if (!isPlaying)
                {
                    return idle;
                }
                if (mediaType == MEDIA_AUDIO)
                {
                    return club;
                }
                return cinema;
            }

            if (p == LIGHTSHOW_CHILL)
            {
                float chill = club * 0.55f;
                if (chill < 0.25f) chill = 0.25f;
                if (chill > 0.65f) chill = 0.65f;
                return chill;
            }

            // RAVE, LASER, STROBE
            if (isPlaying)
            {
                return club;
            }

            float standbyFloor = club * 0.65f;
            return idle > standbyFloor ? idle : standbyFloor;
        }

        /// <summary>
        /// Computes deterministic, smooth DMX pan and tilt angles (in degrees) for articulated
        /// moving-head lighting fixtures, strictly clamped inside safe mechanical limits:
        /// panDeg in [-135, +135], tiltDeg in [-75, +75].
        /// </summary>
        public static void ComputeMovingHeadPanTilt(
            int pattern,
            float timeSeconds,
            float phaseOffset,
            out float panDeg,
            out float tiltDeg)
        {
            int p = ClampLightshowPreset(pattern);
            if (p == LIGHTSHOW_OFF)
            {
                panDeg = 0f;
                tiltDeg = 0f;
                return;
            }

            double t = (float.IsNaN(timeSeconds) || float.IsInfinity(timeSeconds)) ? 0.0 : (double)timeSeconds;
            double ph = (float.IsNaN(phaseOffset) || float.IsInfinity(phaseOffset)) ? 0.0 : (double)phaseOffset;

            double pan = 0.0;
            double tilt = 0.0;

            if (p == LIGHTSHOW_AUTO)
            {
                // Smooth figure-8 sweep across audience and dancefloor
                pan = 68.0 * Math.Sin(t * 0.80 + ph) + 16.0 * Math.Cos(t * 0.40 - ph * 0.5);
                tilt = -24.0 + 30.0 * Math.Sin(t * 1.60 + ph * 2.0);
            }
            else if (p == LIGHTSHOW_RAVE)
            {
                // Energetic wide figure-8 club sweep
                pan = 95.0 * Math.Sin(t * 1.45 + ph) + 25.0 * Math.Sin(t * 2.90 + ph * 1.5);
                tilt = -20.0 + 44.0 * Math.Sin(t * 2.15 + ph * 1.7) + 10.0 * Math.Cos(t * 0.95 - ph);
            }
            else if (p == LIGHTSHOW_LASER)
            {
                // Wide synchronized cross-fan sweep
                pan = 112.0 * Math.Sin(t * 1.10 + ph * 1.57079632679);
                tilt = -28.0 + 22.0 * Math.Cos(t * 0.75 + ph);
            }
            else if (p == LIGHTSHOW_CHILL)
            {
                // Slow cinematic lounge drift
                pan = 48.0 * Math.Sin(t * 0.32 + ph);
                tilt = -26.0 + 18.0 * Math.Sin(t * 0.24 + ph * 1.3 + 0.7);
            }
            else
            {
                // LIGHTSHOW_STROBE: snappy rhythmic DMX beat-sweep
                double sPan = Math.Sin(t * 2.35 + ph);
                double sTilt = Math.Cos(t * 1.85 + ph * 1.5);
                pan = 105.0 * (0.65 * sPan + 0.35 * sPan * sPan * sPan);
                tilt = -18.0 + 48.0 * (0.65 * sTilt + 0.35 * sTilt * sTilt * sTilt);
            }

            if (pan < -135.0) pan = -135.0;
            else if (pan > 135.0) pan = 135.0;

            if (tilt < -75.0) tilt = -75.0;
            else if (tilt > 75.0) tilt = 75.0;

            panDeg = (float)pan;
            tiltDeg = (float)tilt;
        }

        // ---- v2.6.0 Live Room Branding Atlas & Venue Theme Pure Helpers ----

        /// <summary>
        /// Parses a room branding layout string ("atlas2048" vs "single") into
        /// BRANDING_LAYOUT_ATLAS_2048 (1) or BRANDING_LAYOUT_SINGLE (0).
        /// Null, blank, or unrecognized values default safely to BRANDING_LAYOUT_SINGLE.
        /// </summary>
        public static int ParseBrandingLayout(string raw)
        {
            if (string.IsNullOrEmpty(raw))
            {
                return BRANDING_LAYOUT_SINGLE;
            }

            string lower = raw.Trim().ToLower();
            if (lower == "atlas2048")
            {
                return BRANDING_LAYOUT_ATLAS_2048;
            }
            return BRANDING_LAYOUT_SINGLE;
        }

        /// <summary>
        /// Parses a venue mode string ("default", "club", "bar", "cinema", "karaoke",
        /// "panel", "expo") case-insensitively into [VENUE_MODE_DEFAULT..VENUE_MODE_EXPO].
        /// Unknown or blank strings fall back safely to VENUE_MODE_DEFAULT.
        /// </summary>
        public static int ParseVenueMode(string raw)
        {
            if (string.IsNullOrEmpty(raw))
            {
                return VENUE_MODE_DEFAULT;
            }

            string lower = raw.Trim().ToLower();
            if (lower == "club") return VENUE_MODE_CLUB;
            if (lower == "bar") return VENUE_MODE_BAR;
            if (lower == "cinema") return VENUE_MODE_CINEMA;
            if (lower == "karaoke") return VENUE_MODE_KARAOKE;
            if (lower == "panel") return VENUE_MODE_PANEL;
            if (lower == "expo") return VENUE_MODE_EXPO;
            return VENUE_MODE_DEFAULT;
        }

        /// <summary>
        /// Clamps a venue mode ID strictly into [VENUE_MODE_DEFAULT..VENUE_MODE_EXPO] (0..6).
        /// </summary>
        public static int ClampVenueMode(int mode)
        {
            if (mode < VENUE_MODE_DEFAULT) return VENUE_MODE_DEFAULT;
            if (mode >= VENUE_MODE_COUNT) return VENUE_MODE_COUNT - 1;
            return mode;
        }

        /// <summary>
        /// Returns the pure-ASCII display label for a venue mode.
        /// </summary>
        public static string GetVenueModeLabel(int mode)
        {
            if (mode == VENUE_MODE_CLUB) return "Club";
            if (mode == VENUE_MODE_BAR) return "Bar";
            if (mode == VENUE_MODE_CINEMA) return "Cinema";
            if (mode == VENUE_MODE_KARAOKE) return "Karaoke";
            if (mode == VENUE_MODE_PANEL) return "Panel";
            if (mode == VENUE_MODE_EXPO) return "Expo";
            return "Default";
        }

        private static int ParseHexNibble(char c)
        {
            if (c >= '0' && c <= '9') return (int)(c - '0');
            if (c >= 'a' && c <= 'f') return 10 + (int)(c - 'a');
            if (c >= 'A' && c <= 'F') return 10 + (int)(c - 'A');
            return -1;
        }

        /// <summary>
        /// Parses a strict #RRGGBB hex color string into normalized [0..1] RGB floats
        /// without throwing or using Udon-incompatible System.Globalization APIs.
        /// Returns false and zeroes RGB on null, empty, or malformed input.
        /// </summary>
        public static bool TryParseHexColor6(string hex, out float r, out float g, out float b)
        {
            r = 0f;
            g = 0f;
            b = 0f;
            if (string.IsNullOrEmpty(hex))
            {
                return false;
            }

            string s = hex.Trim();
            if (s.Length != 7 || s[0] != '#')
            {
                return false;
            }

            int rHi = ParseHexNibble(s[1]);
            int rLo = ParseHexNibble(s[2]);
            int gHi = ParseHexNibble(s[3]);
            int gLo = ParseHexNibble(s[4]);
            int bHi = ParseHexNibble(s[5]);
            int bLo = ParseHexNibble(s[6]);

            if (rHi < 0 || rLo < 0 || gHi < 0 || gLo < 0 || bHi < 0 || bLo < 0)
            {
                return false;
            }

            r = (float)((rHi << 4) | rLo) / 255.0f;
            g = (float)((gHi << 4) | gLo) / 255.0f;
            b = (float)((bHi << 4) | bLo) / 255.0f;
            return true;
        }

        /// <summary>
        /// Computes Unity shader ST (scaleX, scaleY, offsetX, offsetY) for sampling a slot
        /// inside the 2048x2048 live branding atlas (matching Unity bottom-left UV origin):
        /// - LOGO (top-left 1024x1024): (0.5, 0.5, 0.0, 0.5)
        /// - POSTER (top-right 1024x1024): (0.5, 0.5, 0.5, 0.5)
        /// - BANNER (bottom 2048x1024): (1.0, 0.5, 0.0, 0.0)
        /// - Single layout or FULL slot: (1.0, 1.0, 0.0, 0.0)
        /// </summary>
        public static void GetBrandingSlotUvRect(
            int layout,
            int slot,
            out float scaleX,
            out float scaleY,
            out float offsetX,
            out float offsetY)
        {
            if (layout != BRANDING_LAYOUT_ATLAS_2048 || slot == BRANDING_SLOT_FULL)
            {
                scaleX = 1.0f;
                scaleY = 1.0f;
                offsetX = 0.0f;
                offsetY = 0.0f;
                return;
            }

            if (slot == BRANDING_SLOT_LOGO)
            {
                scaleX = 0.5f;
                scaleY = 0.5f;
                offsetX = 0.0f;
                offsetY = 0.5f;
                return;
            }

            if (slot == BRANDING_SLOT_POSTER)
            {
                scaleX = 0.5f;
                scaleY = 0.5f;
                offsetX = 0.5f;
                offsetY = 0.5f;
                return;
            }

            if (slot == BRANDING_SLOT_BANNER)
            {
                scaleX = 1.0f;
                scaleY = 0.5f;
                offsetX = 0.0f;
                offsetY = 0.0f;
                return;
            }

            scaleX = 1.0f;
            scaleY = 1.0f;
            offsetX = 0.0f;
            offsetY = 0.0f;
        }

        /// <summary>
        /// Maps a venue mode to its recommended Club Lightshow DMX preset.
        /// </summary>
        public static int MapVenueModeToLightshowPreset(int venueMode)
        {
            if (venueMode == VENUE_MODE_CLUB) return LIGHTSHOW_RAVE;
            if (venueMode == VENUE_MODE_BAR) return LIGHTSHOW_CHILL;
            if (venueMode == VENUE_MODE_CINEMA) return LIGHTSHOW_AUTO;
            if (venueMode == VENUE_MODE_KARAOKE) return LIGHTSHOW_LASER;
            if (venueMode == VENUE_MODE_PANEL) return LIGHTSHOW_OFF;
            if (venueMode == VENUE_MODE_EXPO) return LIGHTSHOW_CHILL;
            return LIGHTSHOW_AUTO;
        }

        // ---- v2.7.2 Synced Ambilight & Web-Remote Display Control Helpers ----

        /// <summary>
        /// Clamps an Ambilight preset strictly into [AMBILIGHT_OFF..AMBILIGHT_VIVID] (0..2).
        /// </summary>
        public static int ClampAmbilightPreset(int preset)
        {
            if (preset < AMBILIGHT_OFF) return AMBILIGHT_OFF;
            if (preset >= AMBILIGHT_PRESET_COUNT) return AMBILIGHT_PRESET_COUNT - 1;
            return preset;
        }

        /// <summary>
        /// Cycles Ambilight preset cleanly through [0..AMBILIGHT_PRESET_COUNT - 1].
        /// </summary>
        public static int CycleAmbilightPreset(int preset)
        {
            return (ClampAmbilightPreset(preset) + 1) % AMBILIGHT_PRESET_COUNT;
        }

        /// <summary>
        /// Returns the pure-ASCII display label for an Ambilight preset.
        /// </summary>
        public static string GetAmbilightPresetLabel(int preset)
        {
            int p = ClampAmbilightPreset(preset);
            if (p == AMBILIGHT_OFF) return "Off";
            if (p == AMBILIGHT_VIVID) return "Vivid";
            return "Subtle";
        }

        /// <summary>
        /// Parses a Web-Remote state.json visualizerMode string into [0..VIS_MODE_COUNT - 1],
        /// or -1 when set to "inherit", blank, or unknown.
        /// </summary>
        public static int ParseRemoteVisualizerMode(string raw)
        {
            if (string.IsNullOrEmpty(raw)) return -1;
            string lower = raw.Trim().ToLower();
            if (lower == "spectrum") return VIS_MODE_SPECTRUM;
            if (lower == "radial") return VIS_MODE_RADIAL;
            if (lower == "wave") return VIS_MODE_WAVE;
            if (lower == "synthwave") return VIS_MODE_SYNTHWAVE;
            if (lower == "plasma") return VIS_MODE_PLASMA;
            return -1;
        }

        /// <summary>
        /// Parses a Web-Remote state.json lightshowPreset string into [0..LIGHTSHOW_PRESET_COUNT - 1],
        /// or -1 when set to "inherit", blank, or unknown.
        /// </summary>
        public static int ParseRemoteLightshowPreset(string raw)
        {
            if (string.IsNullOrEmpty(raw)) return -1;
            string lower = raw.Trim().ToLower();
            if (lower == "auto") return LIGHTSHOW_AUTO;
            if (lower == "rave") return LIGHTSHOW_RAVE;
            if (lower == "laser") return LIGHTSHOW_LASER;
            if (lower == "chill") return LIGHTSHOW_CHILL;
            if (lower == "strobe") return LIGHTSHOW_STROBE;
            if (lower == "off") return LIGHTSHOW_OFF;
            return -1;
        }

        /// <summary>
        /// Parses a Web-Remote state.json stereoMode string ("2d", "sbs", "over_under", "ou")
        /// into [0..STEREO_MODE_COUNT - 1], or -1 when set to "inherit", blank, or unknown.
        /// </summary>
        public static int ParseRemoteStereoMode(string raw)
        {
            if (string.IsNullOrEmpty(raw)) return -1;
            string lower = raw.Trim().ToLower();
            if (lower == "2d") return STEREO_2D;
            if (lower == "sbs") return STEREO_SBS;
            if (lower == "ou" || lower == "over_under" || lower == "over-under") return STEREO_OU;
            return -1;
        }

        /// <summary>
        /// Parses a Web-Remote state.json aspectMode string ("auto", "16:9", "16_9", etc.)
        /// into [0..ASPECT_MODE_COUNT - 1], or -1 when set to "inherit", blank, or unknown.
        /// </summary>
        public static int ParseRemoteAspectMode(string raw)
        {
            if (string.IsNullOrEmpty(raw)) return -1;
            string lower = raw.Trim().ToLower();
            if (lower == "auto") return ASPECT_AUTO;
            if (lower == "16_9" || lower == "16:9") return ASPECT_16_9;
            if (lower == "21_9" || lower == "21:9") return ASPECT_21_9;
            if (lower == "4_3" || lower == "4:3") return ASPECT_4_3;
            if (lower == "9_16" || lower == "9:16") return ASPECT_9_16;
            if (lower == "fill") return ASPECT_FILL;
            return -1;
        }

        /// <summary>
        /// Parses a Web-Remote state.json ambilightPreset string ("off", "subtle", "vivid")
        /// into [0..AMBILIGHT_PRESET_COUNT - 1], or -1 when set to "inherit", blank, or unknown.
        /// </summary>
        public static int ParseRemoteAmbilightPreset(string raw)
        {
            if (string.IsNullOrEmpty(raw)) return -1;
            string lower = raw.Trim().ToLower();
            if (lower == "off") return AMBILIGHT_OFF;
            if (lower == "subtle") return AMBILIGHT_SUBTLE;
            if (lower == "vivid") return AMBILIGHT_VIVID;
            return -1;
        }

        /// <summary>
        /// Computes the non-reversible 8-char hex room PIN verification tag for Web-Remote
        /// display/stage updates (matches NS8 backend compute_room_pin_tag bit-for-bit).
        /// </summary>
        public static string ComputeDisplayPinTag(int roomId, int displaySeq, string pin)
        {
            return ComputeRoomPinTag(roomId, displaySeq, pin);
        }

        // ---- v2.8.0 Remote Moderation, Group Control & Token Matching Helpers ----

        /// <summary>
        /// Computes the non-reversible 8-char hex room PIN verification tag for Web-Remote
        /// room moderation updates (matches NS8 backend compute_room_pin_tag bit-for-bit).
        /// </summary>
        public static string ComputeModerationPinTag(int roomId, int moderationSeq, string pin)
        {
            return ComputeRoomPinTag(roomId, moderationSeq, pin);
        }

        /// <summary>
        /// Parses a room moderation tri-state override ("inherit", "on", "off") into
        /// MOD_TOGGLE_INHERIT (-1), MOD_TOGGLE_OFF (0), or MOD_TOGGLE_ON (1).
        /// </summary>
        public static int ParseModerationToggle(string raw)
        {
            if (string.IsNullOrEmpty(raw)) return MOD_TOGGLE_INHERIT;
            string lower = raw.Trim().ToLower();
            if (lower == "on" || lower == "true" || lower == "1") return MOD_TOGGLE_ON;
            if (lower == "off" || lower == "false" || lower == "0") return MOD_TOGGLE_OFF;
            return MOD_TOGGLE_INHERIT;
        }

        /// <summary>
        /// Parses roomGroupControlMode ("inherit", "open", "staff_only", "lead_only") into
        /// GROUP_CONTROL_* constants.
        /// </summary>
        public static int ParseGroupControlMode(string raw)
        {
            if (string.IsNullOrEmpty(raw)) return GROUP_CONTROL_INHERIT;
            string lower = raw.Trim().ToLower();
            if (lower == "open" || lower == "everyone") return GROUP_CONTROL_OPEN;
            if (lower == "staff_only" || lower == "staff-only" || lower == "staffonly" || lower == "staff") return GROUP_CONTROL_STAFF_ONLY;
            if (lower == "lead_only" || lower == "lead-only" || lower == "leadonly" || lower == "lead") return GROUP_CONTROL_LEAD_ONLY;
            return GROUP_CONTROL_INHERIT;
        }

        /// <summary>
        /// Resolves a 3-tier boolean moderation policy:
        /// Room Override (when != INHERIT) -> Remote Config Policy (when loaded) -> Local Fallback.
        /// </summary>
        public static bool ResolveEffectivePolicyBool(
            int roomOverrideToggle,
            bool remoteConfigLoaded,
            bool remotePolicyValue,
            bool localFallback)
        {
            if (roomOverrideToggle == MOD_TOGGLE_ON) return true;
            if (roomOverrideToggle == MOD_TOGGLE_OFF) return false;
            return remoteConfigLoaded ? remotePolicyValue : localFallback;
        }

        /// <summary>
        /// Returns true if displayName matches any entry in tokens under the specified
        /// hashMode and hashSalt (case-insensitive, trimmed).
        /// </summary>
        public static bool MatchesIdentityTokenList(
            string displayName,
            string[] tokens,
            bool hashMode,
            string hashSalt)
        {
            if (string.IsNullOrEmpty(displayName) || tokens == null || tokens.Length == 0)
            {
                return false;
            }

            string target = hashMode
                ? ComputeModerationIdentityHash(displayName, hashSalt)
                : displayName.Trim().ToLower();
            if (string.IsNullOrEmpty(target))
            {
                return false;
            }

            for (int i = 0; i < tokens.Length; i++)
            {
                string tok = tokens[i];
                if (string.IsNullOrEmpty(tok))
                {
                    continue;
                }
                if (tok == target || tok.Trim().ToLower() == target)
                {
                    return true;
                }
            }
            return false;
        }

        /// <summary>
        /// Packs normalized moderation identity tokens into a newline-delimited string for
        /// compact UdonSynced transport without array sync overhead.
        /// </summary>
        public static string PackIdentityTokens(string[] tokens)
        {
            if (tokens == null || tokens.Length == 0)
            {
                return "";
            }

            string packed = "";
            for (int i = 0; i < tokens.Length; i++)
            {
                string tok = tokens[i];
                if (string.IsNullOrEmpty(tok))
                {
                    continue;
                }
                string clean = tok.Trim().ToLower();
                if (clean.Length == 0)
                {
                    continue;
                }
                packed = packed.Length == 0 ? clean : (packed + "\n" + clean);
            }
            return packed;
        }

        /// <summary>
        /// Matches displayName against a newline-packed token string with zero array allocations.
        /// </summary>
        public static bool MatchesPackedIdentityTokens(
            string displayName,
            string packedTokens,
            bool hashMode,
            string hashSalt)
        {
            if (string.IsNullOrEmpty(displayName) || string.IsNullOrEmpty(packedTokens))
            {
                return false;
            }

            string target = hashMode
                ? ComputeModerationIdentityHash(displayName, hashSalt)
                : displayName.Trim().ToLower();
            if (string.IsNullOrEmpty(target))
            {
                return false;
            }

            int len = packedTokens.Length;
            int start = 0;
            while (start <= len)
            {
                int nl = packedTokens.IndexOf('\n', start);
                int end = nl >= 0 ? nl : len;
                int tokLen = end - start;
                if (tokLen > 0)
                {
                    string tok = packedTokens.Substring(start, tokLen);
                    if (tok == target || tok.Trim().ToLower() == target)
                    {
                        return true;
                    }
                }
                if (nl < 0)
                {
                    break;
                }
                start = nl + 1;
            }
            return false;
        }

        // ---- v2.12.0 Quality/Eco-Mode, Room PIN Validation & Audience Reaction Helpers ----

        /// <summary>
        /// Clamps a local Quality/Eco-Mode ID strictly into [QUALITY_AUTO..QUALITY_AUDIO_ONLY] (0..3).
        /// </summary>
        public static int ClampQualityMode(int mode)
        {
            if (mode < QUALITY_AUTO) return QUALITY_AUTO;
            if (mode >= QUALITY_MODE_COUNT) return QUALITY_MODE_COUNT - 1;
            return mode;
        }

        /// <summary>
        /// Cycles local Quality/Eco-Mode cleanly through [0..QUALITY_MODE_COUNT - 1].
        /// </summary>
        public static int CycleQualityMode(int mode)
        {
            return (ClampQualityMode(mode) + 1) % QUALITY_MODE_COUNT;
        }

        /// <summary>
        /// Returns the pure-ASCII display label for a local Quality/Eco-Mode.
        /// </summary>
        public static string GetQualityModeLabel(int mode)
        {
            int m = ClampQualityMode(mode);
            if (m == QUALITY_720P) return "720p";
            if (m == QUALITY_480P) return "480p";
            if (m == QUALITY_AUDIO_ONLY) return "Audio-Only";
            return "Auto";
        }

        /// <summary>
        /// Returns the target maximum vertical resolution for a Quality/Eco-Mode
        /// (720 for QUALITY_720P, 480 for QUALITY_480P, 0 for Auto / Audio-Only).
        /// </summary>
        public static int GetQualityMaxHeight(int mode)
        {
            int m = ClampQualityMode(mode);
            if (m == QUALITY_720P) return 720;
            if (m == QUALITY_480P) return 480;
            return 0;
        }

        /// <summary>
        /// Returns true if the URL targets an NS8 relay /api/v1/r or /api/v1/s/ media endpoint
        /// eligible for per-player maxHeight/audioOnly query parameters.
        /// </summary>
        public static bool IsRelayQualityUrl(string url)
        {
            if (string.IsNullOrEmpty(url))
            {
                return false;
            }

            string path = ExtractPathLower(url);
            if (path == "/api/v1/r" || path.StartsWith("/api/v1/r/") || path.StartsWith("/api/v1/s/"))
            {
                return true;
            }
            return false;
        }

        /// <summary>
        /// Idempotently appends or updates maxHeight=720|480 or audioOnly=1 ONLY for NS8 relay
        /// /api/v1/r or /api/v1/s/ URLs when qualityMode != QUALITY_AUTO (0).
        /// Non-relay URLs and QUALITY_AUTO return the input URL unchanged.
        /// </summary>
        public static string AppendRelayQualityQuery(string url, int qualityMode)
        {
            if (string.IsNullOrEmpty(url))
            {
                return "";
            }

            int mode = ClampQualityMode(qualityMode);
            if (mode == QUALITY_AUTO || !IsRelayQualityUrl(url))
            {
                return url;
            }

            string param = mode == QUALITY_AUDIO_ONLY
                ? "audioOnly=1"
                : ("maxHeight=" + GetQualityMaxHeight(mode).ToString());

            int hashIdx = url.IndexOf('#');
            string baseAndQuery = hashIdx >= 0 ? url.Substring(0, hashIdx) : url;
            string fragment = hashIdx >= 0 ? url.Substring(hashIdx) : "";

            int qIdx = baseAndQuery.IndexOf('?');
            string basePath = qIdx >= 0 ? baseAndQuery.Substring(0, qIdx) : baseAndQuery;
            string existingQuery = qIdx >= 0 ? baseAndQuery.Substring(qIdx + 1) : "";

            string rebuilt = "";
            if (!string.IsNullOrEmpty(existingQuery))
            {
                int pos = 0;
                int len = existingQuery.Length;
                while (pos <= len)
                {
                    int amp = existingQuery.IndexOf('&', pos);
                    int end = amp >= 0 ? amp : len;
                    if (end > pos)
                    {
                        string seg = existingQuery.Substring(pos, end - pos);
                        string segLower = seg.ToLower();
                        bool isQualityParam = segLower == "maxheight" ||
                                              segLower.StartsWith("maxheight=") ||
                                              segLower == "audioonly" ||
                                              segLower.StartsWith("audioonly=");
                        if (!isQualityParam)
                        {
                            rebuilt = rebuilt.Length == 0 ? seg : (rebuilt + "&" + seg);
                        }
                    }
                    if (amp < 0)
                    {
                        break;
                    }
                    pos = amp + 1;
                }
            }

            string finalQuery = rebuilt.Length == 0 ? param : (rebuilt + "&" + param);
            return basePath + "?" + finalQuery + fragment;
        }

        /// <summary>
        /// Validates a Web-Remote room PIN: 4 to 8 ASCII alphanumeric characters ([A-Za-z0-9]{4,8}).
        /// </summary>
        public static bool IsValidRoomPin(string pin)
        {
            if (string.IsNullOrEmpty(pin))
            {
                return false;
            }

            string clean = pin.Trim();
            if (clean.Length < 4 || clean.Length > 8)
            {
                return false;
            }

            for (int i = 0; i < clean.Length; i++)
            {
                char c = clean[i];
                bool isDigit = c >= '0' && c <= '9';
                bool isUpper = c >= 'A' && c <= 'Z';
                bool isLower = c >= 'a' && c <= 'z';
                if (!isDigit && !isUpper && !isLower)
                {
                    return false;
                }
            }

            return true;
        }

        /// <summary>
        /// Parses an audience reaction keyword ("applause", "heart", "star", "fire", "cheer")
        /// into REACTION_* constants, returning REACTION_NONE (0) for blank or unknown values.
        /// </summary>
        public static int ParseAudienceReactionKind(string raw)
        {
            if (string.IsNullOrEmpty(raw))
            {
                return REACTION_NONE;
            }

            string lower = raw.Trim().ToLower();
            if (lower == "applause") return REACTION_APPLAUSE;
            if (lower == "heart") return REACTION_HEART;
            if (lower == "star") return REACTION_STAR;
            if (lower == "fire") return REACTION_FIRE;
            if (lower == "cheer") return REACTION_CHEER;
            return REACTION_NONE;
        }

        // ---- v2.13.0 Show-Design Fixture Mask, BPM & Clamping Helpers ----

        public static int ClampFixtureMask(int mask)
        {
            if (mask < 0) return 0;
            if (mask > FIXTURE_ALL) return FIXTURE_ALL;
            return mask & FIXTURE_ALL;
        }

        public static bool HasFixtureLayer(int mask, int layerBit)
        {
            if (layerBit <= 0) return false;
            return (ClampFixtureMask(mask) & layerBit) != 0;
        }

        public static float ClampShowBpm(float bpm)
        {
            if (float.IsNaN(bpm) || float.IsInfinity(bpm) || bpm <= 0f) return 0f;
            if (bpm < 40f) return 40f;
            if (bpm > 220f) return 220f;
            return bpm;
        }

        public static float ClampFadeSeconds(float sec)
        {
            if (float.IsNaN(sec) || float.IsInfinity(sec) || sec < 0f) return 0f;
            if (sec > 8f) return 8f;
            return sec;
        }

        public static float ClampLightIntensity(float v)
        {
            if (float.IsNaN(v) || float.IsInfinity(v) || v < 0f) return 0f;
            if (v > 2f) return 2f;
            return v;
        }

        public static float ClampLightSpeed(float v)
        {
            if (float.IsNaN(v) || float.IsInfinity(v)) return 1.0f;
            if (v < 0.25f) return 0.25f;
            if (v > 3.0f) return 3.0f;
            return v;
        }

        public static float ClampScreenDimmer(float v)
        {
            if (float.IsNaN(v) || float.IsInfinity(v)) return 1.0f;
            if (v < 0.1f) return 0.1f;
            if (v > 1.5f) return 1.5f;
            return v;
        }

        public static float ComputeBpmBeatPhase(double serverTimeSeconds, float bpm)
        {
            float cleanBpm = ClampShowBpm(bpm);
            if (cleanBpm <= 0f || double.IsNaN(serverTimeSeconds) || double.IsInfinity(serverTimeSeconds))
            {
                return 0f;
            }

            double totalBeats = serverTimeSeconds * ((double)cleanBpm / 60.0);
            double phase = totalBeats - Math.Floor(totalBeats);
            float fPhase = (float)phase;
            if (fPhase < 0f || fPhase >= 1f) return 0f;
            return fPhase;
        }

        public static string FormatCountdownText(string title, double untilUnix, double serverNowUnix)
        {
            if (untilUnix <= 0.0 || serverNowUnix <= 0.0 ||
                double.IsNaN(untilUnix) || double.IsInfinity(untilUnix) ||
                double.IsNaN(serverNowUnix) || double.IsInfinity(serverNowUnix))
            {
                return "";
            }

            double remaining = untilUnix - serverNowUnix;
            if (remaining <= 0.0)
            {
                return "";
            }

            string cleanTitle = TrimSyncedTitle(title, 60);
            string timeStr = FormatTime((float)remaining);
            if (!string.IsNullOrEmpty(cleanTitle))
            {
                return cleanTitle + ": " + timeStr;
            }
            return "COUNTDOWN: " + timeStr;
        }

        // ---- v2.21.0 Spotify-Connect Two-Way Transport Helpers ----

        /// <summary>
        /// Computes the non-reversible 8-char hex room PIN verification tag for Web-Remote
        /// transport updates (matches NS8 backend compute_room_pin_tag bit-for-bit).
        /// </summary>
        public static string ComputeTransportPinTag(int roomId, int transportSeq, string pin)
        {
            return ComputeRoomPinTag(roomId, transportSeq, pin);
        }

        /// <summary>
        /// Computes the non-reversible 8-char hex room PIN verification tag for Web-Remote
        /// Show-Design cue updates (matches NS8 backend compute_room_pin_tag bit-for-bit).
        /// </summary>
        public static string ComputeShowCuePinTag(int roomId, int cueSeq, string pin)
        {
            return ComputeRoomPinTag(roomId, cueSeq, pin);
        }

        /// <summary>
        /// Computes the non-reversible 8-char hex room PIN verification tag for Web-Remote
        /// audience reactions (matches NS8 backend compute_room_pin_tag bit-for-bit).
        /// </summary>
        public static string ComputeReactionPinTag(int roomId, int reactionSeq, string pin)
        {
            return ComputeRoomPinTag(roomId, reactionSeq, pin);
        }

        /// <summary>
        /// Evaluates whether an incoming room subsystem update passes optional In-World PIN Lock.
        /// Returns true when World PIN Lock is disabled, or when actualTag matches expected tag.
        /// </summary>
        public static bool VerifyWorldPinTag(
            bool worldPinEnabled,
            string worldPin,
            int roomId,
            int seq,
            string actualTag)
        {
            if (!worldPinEnabled || string.IsNullOrEmpty(worldPin))
            {
                return true;
            }
            if (string.IsNullOrEmpty(actualTag))
            {
                return false;
            }
            string expectedTag = ComputeRoomPinTag(roomId, seq, worldPin);
            return !string.IsNullOrEmpty(expectedTag) && actualTag == expectedTag;
        }

        /// <summary>
        /// Sanitizes a remote transport master volume override from state.json.
        /// Returns -1f for inherit/unset (negative, NaN, or Infinity), otherwise clamps to [0f, 1f].
        /// </summary>
        public static float ClampTransportVolume(float raw)
        {
            if (float.IsNaN(raw) || float.IsInfinity(raw) || raw < 0f)
            {
                return -1f;
            }
            if (raw > 1f)
            {
                return 1f;
            }
            return raw;
        }

        /// <summary>
        /// Computes the target playback seek position (seconds) from Web-Remote state.json
        /// transport fields, adding live elapsed playback time when not paused and clamping
        /// cleanly against known finite track duration.
        /// </summary>
        public static float ComputeTransportTargetPosition(
            float basePosSec,
            double updatedAtUnix,
            double serverNowUnix,
            float localElapsedSec,
            bool paused,
            float maxDuration)
        {
            double target = (float.IsNaN(basePosSec) || float.IsInfinity(basePosSec) || basePosSec < 0f)
                ? 0.0
                : (double)basePosSec;

            if (!paused &&
                !double.IsNaN(updatedAtUnix) && !double.IsInfinity(updatedAtUnix) && updatedAtUnix > 0.0 &&
                !double.IsNaN(serverNowUnix) && !double.IsInfinity(serverNowUnix) && serverNowUnix > 0.0)
            {
                double safeLocal = (float.IsNaN(localElapsedSec) || float.IsInfinity(localElapsedSec) || localElapsedSec < 0f)
                    ? 0.0
                    : (double)localElapsedSec;
                double delta = (serverNowUnix - updatedAtUnix) + safeLocal;
                if (delta > 0.0)
                {
                    target += delta;
                }
            }

            if (target < 0.0)
            {
                target = 0.0;
            }

            if (!float.IsNaN(maxDuration) && !float.IsInfinity(maxDuration) && maxDuration > 0f)
            {
                double limit = maxDuration > 0.5f ? ((double)maxDuration - 0.25) : (double)maxDuration;
                if (limit < 0.0)
                {
                    limit = 0.0;
                }
                if (target > limit)
                {
                    target = limit;
                }
            }

            return (float)target;
        }

        // ---- v2.22.0 Branding Engine v2 Bit-Packing & Atmosphere Helpers ----

        public static int ClampBrandingPct(int pct)
        {
            if (pct < 0 || pct >= BRANDING_PCT_INHERIT)
            {
                return BRANDING_PCT_INHERIT;
            }
            if (pct > 100)
            {
                return 100;
            }
            return pct;
        }

        public static int SanitizeBrandingFxPacked(int raw)
        {
            if (raw < 0)
            {
                return BRANDING_FX_DEFAULT;
            }
            return raw & 0x7FFFFFFF;
        }

        public const int FIT_MODE_CONTAIN = 0;
        public const int FIT_MODE_COVER = 1;
        public const int FIT_MODE_BLUR_BACKDROP = 2;
        public const int FIT_MODE_COUNT = 3;

        public static int ClampFitMode(int raw)
        {
            if (raw < FIT_MODE_CONTAIN || raw >= FIT_MODE_COUNT)
            {
                return FIT_MODE_CONTAIN;
            }
            return raw;
        }

        public static int SanitizeBrandingExtrasPacked(int raw)
        {
            if (raw < 0)
            {
                return BRANDING_EXTRAS_DEFAULT;
            }
            return raw & 0x3FFFFFFF;
        }

        /// <summary>
        /// Packs 9 Branding FX / Atmosphere fields into a strictly non-negative 31-bit integer
        /// (bits 0..30, matching Python pack_branding_fx bit-for-bit):
        ///   bits 0..2:   signageEffect (0..4)
        ///   bits 3..4:   frameStyle (0..2)
        ///   bit  5:      logoTransparent (0/1)
        ///   bits 6..12:  roomBrightnessPct (0..100, 127=inherit)
        ///   bits 13..19: neonIntensityPct (0..100 -> 0..2.0, 127=inherit)
        ///   bits 20..26: fogDensityPct (0..100, 127=inherit)
        ///   bit  27:     goboEnabled (0/1)
        ///   bit  28:     goboRotate (0/1)
        ///   bits 29..30: carouselSlides (0=off/1, 1=2, 2=3, 3=4)
        /// </summary>
        public static int PackBrandingFx(
            int signageEffect,
            int frameStyle,
            bool logoTransparent,
            int roomBrightnessPct,
            int neonIntensityPct,
            int fogDensityPct,
            bool goboEnabled,
            bool goboRotate,
            int carouselSlides)
        {
            int fx = signageEffect;
            if (fx < SIGNAGE_FX_STATIC) fx = SIGNAGE_FX_STATIC;
            if (fx >= SIGNAGE_FX_COUNT) fx = SIGNAGE_FX_COUNT - 1;

            int frame = frameStyle;
            if (frame < FRAME_STYLE_NEON) frame = FRAME_STYLE_NEON;
            if (frame >= FRAME_STYLE_COUNT) frame = FRAME_STYLE_COUNT - 1;

            int bright = ClampBrandingPct(roomBrightnessPct);
            int neon = ClampBrandingPct(neonIntensityPct);
            int fog = ClampBrandingPct(fogDensityPct);

            int car = carouselSlides;
            if (car < 0) car = 0;
            if (car > 3) car = 3;

            int packed = (fx & 0x7)
                | ((frame & 0x3) << 3)
                | ((logoTransparent ? 1 : 0) << 5)
                | ((bright & 0x7F) << 6)
                | ((neon & 0x7F) << 13)
                | ((fog & 0x7F) << 20)
                | ((goboEnabled ? 1 : 0) << 27)
                | ((goboRotate ? 1 : 0) << 28)
                | ((car & 0x3) << 29);

            return packed & 0x7FFFFFFF;
        }

        /// <summary>
        /// Unpacks a 31-bit Branding FX packed integer into all 9 fields.
        /// </summary>
        public static void UnpackBrandingFx(
            int packed,
            out int signageEffect,
            out int frameStyle,
            out bool logoTransparent,
            out int roomBrightnessPct,
            out int neonIntensityPct,
            out int fogDensityPct,
            out bool goboEnabled,
            out bool goboRotate,
            out int carouselSlides)
        {
            int p = SanitizeBrandingFxPacked(packed);

            int fx = p & 0x7;
            if (fx >= SIGNAGE_FX_COUNT) fx = SIGNAGE_FX_STATIC;
            signageEffect = fx;

            int frame = (p >> 3) & 0x3;
            if (frame >= FRAME_STYLE_COUNT) frame = FRAME_STYLE_NEON;
            frameStyle = frame;

            logoTransparent = ((p >> 5) & 0x1) != 0;
            roomBrightnessPct = ClampBrandingPct((p >> 6) & 0x7F);
            neonIntensityPct = ClampBrandingPct((p >> 13) & 0x7F);
            fogDensityPct = ClampBrandingPct((p >> 20) & 0x7F);
            goboEnabled = ((p >> 27) & 0x1) != 0;
            goboRotate = ((p >> 28) & 0x1) != 0;
            carouselSlides = (p >> 29) & 0x3;
        }

        /// <summary>
        /// Packs 6 Branding Extras fields into a strictly non-negative 24-bit integer
        /// (bits 0..23, matching Python pack_branding_extras bit-for-bit):
        ///   bits 0..7:   sceneLayerMask (8 layers)
        ///   bits 8..15:  sceneLayerOverrideMask (8 layers)
        ///   bits 16..17: carouselIntervalIdx (0=10s, 1=15s, 2=20s, 3=30s)
        ///   bit  18:     welcomeBannerEnabled (0/1)
        ///   bits 19..20: brandDropKind (0=confetti, 1=spark, 2=burst)
        ///   bits 21..23: photoWallTileIdx (0=3x, 1=2x, 2=4x, 3=5x)
        /// </summary>
        public static int PackBrandingExtras(
            int sceneLayerMask,
            int sceneLayerOverrideMask,
            int carouselIntervalIdx,
            bool welcomeBannerEnabled,
            int brandDropKind,
            int photoWallTileIdx)
        {
            int layerMask = sceneLayerMask & 0xFF;
            int overrideMask = sceneLayerOverrideMask & 0xFF;

            int interval = carouselIntervalIdx;
            if (interval < 0) interval = 0;
            if (interval > 3) interval = 3;

            int drop = brandDropKind;
            if (drop < BRAND_DROP_CONFETTI) drop = BRAND_DROP_CONFETTI;
            if (drop >= BRAND_DROP_COUNT) drop = BRAND_DROP_CONFETTI;

            int tile = photoWallTileIdx;
            if (tile < 0) tile = 0;
            if (tile > 7) tile = 0;

            return PackBrandingExtrasWithFits(
                sceneLayerMask,
                sceneLayerOverrideMask,
                carouselIntervalIdx,
                welcomeBannerEnabled,
                brandDropKind,
                photoWallTileIdx,
                FIT_MODE_CONTAIN,
                FIT_MODE_CONTAIN,
                FIT_MODE_CONTAIN);
        }

        /// <summary>
        /// Packs 6 Branding Extras fields plus 3 per-slot Fit Modes (bits 24..29) into a
        /// strictly non-negative 30-bit integer matching Python pack_branding_extras bit-for-bit.
        ///   bits 24..25: logoFit   (0=contain, 1=cover, 2=blur_backdrop)
        ///   bits 26..27: posterFit (0=contain, 1=cover, 2=blur_backdrop)
        ///   bits 28..29: bannerFit (0=contain, 1=cover, 2=blur_backdrop)
        /// </summary>
        public static int PackBrandingExtrasWithFits(
            int sceneLayerMask,
            int sceneLayerOverrideMask,
            int carouselIntervalIdx,
            bool welcomeBannerEnabled,
            int brandDropKind,
            int photoWallTileIdx,
            int logoFit,
            int posterFit,
            int bannerFit)
        {
            int layerMask = sceneLayerMask & 0xFF;
            int overrideMask = sceneLayerOverrideMask & 0xFF;

            int interval = carouselIntervalIdx;
            if (interval < 0) interval = 0;
            if (interval > 3) interval = 3;

            int drop = brandDropKind;
            if (drop < BRAND_DROP_CONFETTI) drop = BRAND_DROP_CONFETTI;
            if (drop >= BRAND_DROP_COUNT) drop = BRAND_DROP_CONFETTI;

            int tile = photoWallTileIdx;
            if (tile < 0) tile = 0;
            if (tile > 7) tile = 0;

            int lf = ClampFitMode(logoFit);
            int pf = ClampFitMode(posterFit);
            int bf = ClampFitMode(bannerFit);

            int packed = layerMask
                | (overrideMask << 8)
                | ((interval & 0x3) << 16)
                | ((welcomeBannerEnabled ? 1 : 0) << 18)
                | ((drop & 0x3) << 19)
                | ((tile & 0x7) << 21)
                | ((lf & 0x3) << 24)
                | ((pf & 0x3) << 26)
                | ((bf & 0x3) << 28);

            return packed & 0x3FFFFFFF;
        }

        /// <summary>
        /// Unpacks per-slot Fit Modes (bits 24..29) from a Branding Extras packed integer.
        /// </summary>
        public static void UnpackBrandingSlotFits(
            int packed,
            out int logoFit,
            out int posterFit,
            out int bannerFit)
        {
            int p = SanitizeBrandingExtrasPacked(packed);
            logoFit = ClampFitMode((p >> 24) & 0x3);
            posterFit = ClampFitMode((p >> 26) & 0x3);
            bannerFit = ClampFitMode((p >> 28) & 0x3);
        }

        /// <summary>
        /// Unpacks a 24-bit Branding Extras packed integer into all 6 fields.
        /// </summary>
        public static void UnpackBrandingExtras(
            int packed,
            out int sceneLayerMask,
            out int sceneLayerOverrideMask,
            out int carouselIntervalIdx,
            out bool welcomeBannerEnabled,
            out int brandDropKind,
            out int photoWallTileIdx)
        {
            int p = SanitizeBrandingExtrasPacked(packed);
            sceneLayerMask = p & 0xFF;
            sceneLayerOverrideMask = (p >> 8) & 0xFF;
            carouselIntervalIdx = (p >> 16) & 0x3;
            welcomeBannerEnabled = ((p >> 18) & 0x1) != 0;

            int drop = (p >> 19) & 0x3;
            if (drop >= BRAND_DROP_COUNT) drop = BRAND_DROP_CONFETTI;
            brandDropKind = drop;

            photoWallTileIdx = (p >> 21) & 0x7;
        }

        public static int ParseSignageEffect(string raw)
        {
            if (string.IsNullOrEmpty(raw)) return SIGNAGE_FX_STATIC;
            string lower = raw.Trim().ToLower();
            if (lower == "pulse") return SIGNAGE_FX_PULSE;
            if (lower == "scanline" || lower == "scanlines") return SIGNAGE_FX_SCANLINE;
            if (lower == "sweep") return SIGNAGE_FX_SWEEP;
            if (lower == "audiolink" || lower == "audio") return SIGNAGE_FX_AUDIOLINK;
            return SIGNAGE_FX_STATIC;
        }

        public static int ParseFrameStyle(string raw)
        {
            if (string.IsNullOrEmpty(raw)) return FRAME_STYLE_NEON;
            string lower = raw.Trim().ToLower();
            if (lower == "minimal" || lower == "thin") return FRAME_STYLE_MINIMAL;
            if (lower == "none" || lower == "off") return FRAME_STYLE_NONE;
            return FRAME_STYLE_NEON;
        }

        public static int ParseBrandDropKind(string raw)
        {
            if (string.IsNullOrEmpty(raw)) return BRAND_DROP_CONFETTI;
            string lower = raw.Trim().ToLower();
            if (lower == "spark" || lower == "sparks") return BRAND_DROP_SPARK;
            if (lower == "burst") return BRAND_DROP_BURST;
            return BRAND_DROP_CONFETTI;
        }

        public static int GetCarouselSlideCount(int carouselSlidesCode)
        {
            if (carouselSlidesCode <= 0) return 1;
            if (carouselSlidesCode == 1) return 2;
            if (carouselSlidesCode == 2) return 3;
            return 4;
        }

        public static int EncodeCarouselSlideCount(int slideCount)
        {
            if (slideCount <= 1) return 0;
            if (slideCount == 2) return 1;
            if (slideCount == 3) return 2;
            return 3;
        }

        public static float GetCarouselIntervalSeconds(int intervalIdx)
        {
            if (intervalIdx == 1) return 15.0f;
            if (intervalIdx == 2) return 20.0f;
            if (intervalIdx == 3) return 30.0f;
            return 10.0f;
        }

        public static int GetPhotoWallTileCount(int tileIdx)
        {
            if (tileIdx == 1) return 2;
            if (tileIdx == 2) return 4;
            if (tileIdx == 3) return 5;
            return 3;
        }

        public static bool ResolveCustomSceneLayerActive(
            int layerIndex,
            int sceneLayerMask,
            int sceneLayerOverrideMask,
            bool defaultActive)
        {
            if (layerIndex < 0 || layerIndex >= MAX_CUSTOM_SCENE_LAYERS)
            {
                return defaultActive;
            }
            int bit = 1 << layerIndex;
            if ((sceneLayerOverrideMask & bit) != 0)
            {
                return (sceneLayerMask & bit) != 0;
            }
            return defaultActive;
        }

        public static float ComputeAssetRetryDelaySeconds(int attemptNumber)
        {
            if (attemptNumber <= 1) return 6.0f;
            if (attemptNumber == 2) return 12.0f;
            if (attemptNumber == 3) return 24.0f;
            if (attemptNumber == 4) return 40.0f;
            return 60.0f;
        }

        public static bool ShouldRefreshMetaRevision(bool alreadyLoaded, int localRev, int remoteRev)
        {
            if (remoteRev <= 0)
            {
                return false;
            }
            return !alreadyLoaded || localRev != remoteRev;
        }

        public static bool ShouldSkipPeriodicMetaPoll(
            bool hasActiveRoom,
            float timeSinceLastRoomState,
            float maxFreshWindowSeconds)
        {
            if (!hasActiveRoom || maxFreshWindowSeconds <= 0.0f)
            {
                return false;
            }
            return timeSinceLastRoomState >= 0.0f && timeSinceLastRoomState <= maxFreshWindowSeconds;
        }

        public static float ComputeSmoothDampFactor(float deltaTime, float fadeSeconds)
        {
            if (fadeSeconds <= 0.01f)
            {
                return 1.0f;
            }
            if (deltaTime <= 0.0f)
            {
                return 0.0f;
            }
            double k = 4.5 / (double)fadeSeconds;
            double factor = 1.0 - Math.Exp(-(double)deltaTime * k);
            if (factor < 0.0) return 0.0f;
            if (factor > 1.0) return 1.0f;
            return (float)factor;
        }

        public static float ComputeSoftSwitchDelaySeconds(
            bool isCurrentlyPlaying,
            float loadCooldownRemaining,
            float desiredFadeSeconds)
        {
            if (!isCurrentlyPlaying || desiredFadeSeconds <= 0.01f)
            {
                return 0.0f;
            }
            if (loadCooldownRemaining >= desiredFadeSeconds)
            {
                return 0.0f;
            }
            return desiredFadeSeconds;
        }

        // ---- v3.0.0 API v2 Real-Time Dual-Bucket & Multi-Player Burst Relay Helpers ----

        /// <summary>
        /// Computes unsigned 32-bit FNV-1a checksum over a byte slice
        /// (offset=2166136261u, prime=16777619u; empty slice returns 2166136261u).
        /// Matches Python v2_stream.compute_fnv1a_32 bit-for-bit.
        /// </summary>
        public static uint ComputeFnv1a32Bytes(byte[] data, int offset, int length)
        {
            uint h = 2166136261u;
            const uint prime = 16777619u;
            if (data == null || length <= 0 || offset < 0 || offset >= data.Length)
            {
                return h;
            }

            int end = offset + length;
            if (end > data.Length)
            {
                end = data.Length;
            }

            for (int i = offset; i < end; i++)
            {
                h = (h ^ (uint)data[i]) * prime;
            }
            return h;
        }

        /// <summary>
        /// Pure UdonSharp 1.x-safe UTF-8 byte decoder supporting 1-, 2-, 3-, and 4-byte
        /// UTF-8 sequences (including UTF-16 surrogate pairs) without System.Text.Encoding.
        /// Reuses scratchChars when large enough for minimal GC pressure.
        /// </summary>
        public static string DecodeUtf8Bytes(byte[] data, int offset, int length, char[] scratchChars)
        {
            if (data == null || length <= 0 || offset < 0 || offset >= data.Length)
            {
                return "";
            }

            int end = offset + length;
            if (end > data.Length)
            {
                end = data.Length;
            }
            int actualLen = end - offset;
            if (actualLen <= 0)
            {
                return "";
            }

            char[] chars = (scratchChars != null && scratchChars.Length >= actualLen)
                ? scratchChars
                : new char[actualLen];

            int outIdx = 0;
            int i = offset;
            while (i < end)
            {
                int b0 = (int)data[i];
                if (b0 < 0x80)
                {
                    chars[outIdx] = (char)b0;
                    outIdx++;
                    i++;
                }
                else if (b0 >= 0xC2 && b0 <= 0xDF)
                {
                    if (i + 1 < end)
                    {
                        int b1 = (int)data[i + 1];
                        if ((b1 & 0xC0) == 0x80)
                        {
                            int cp = ((b0 & 0x1F) << 6) | (b1 & 0x3F);
                            chars[outIdx] = (char)cp;
                            outIdx++;
                            i += 2;
                            continue;
                        }
                    }
                    chars[outIdx] = (char)0xFFFD;
                    outIdx++;
                    i++;
                }
                else if (b0 >= 0xE0 && b0 <= 0xEF)
                {
                    if (i + 2 < end)
                    {
                        int b1 = (int)data[i + 1];
                        int b2 = (int)data[i + 2];
                        bool validCont = ((b1 & 0xC0) == 0x80) && ((b2 & 0xC0) == 0x80);
                        bool overlong = (b0 == 0xE0 && b1 < 0xA0);
                        bool surrogate = (b0 == 0xED && b1 >= 0xA0);
                        if (validCont && !overlong && !surrogate)
                        {
                            int cp = ((b0 & 0x0F) << 12) | ((b1 & 0x3F) << 6) | (b2 & 0x3F);
                            chars[outIdx] = (char)cp;
                            outIdx++;
                            i += 3;
                            continue;
                        }
                    }
                    chars[outIdx] = (char)0xFFFD;
                    outIdx++;
                    i++;
                }
                else if (b0 >= 0xF0 && b0 <= 0xF4)
                {
                    if (i + 3 < end)
                    {
                        int b1 = (int)data[i + 1];
                        int b2 = (int)data[i + 2];
                        int b3 = (int)data[i + 3];
                        bool validCont = ((b1 & 0xC0) == 0x80) && ((b2 & 0xC0) == 0x80) && ((b3 & 0xC0) == 0x80);
                        bool overlong = (b0 == 0xF0 && b1 < 0x90);
                        bool aboveMax = (b0 == 0xF4 && b1 >= 0x90);
                        if (validCont && !overlong && !aboveMax)
                        {
                            int cp = ((b0 & 0x07) << 18) | ((b1 & 0x3F) << 12) | ((b2 & 0x3F) << 6) | (b3 & 0x3F);
                            int adj = cp - 0x10000;
                            chars[outIdx] = (char)(0xD800 | (adj >> 10));
                            outIdx++;
                            chars[outIdx] = (char)(0xDC00 | (adj & 0x3FF));
                            outIdx++;
                            i += 4;
                            continue;
                        }
                    }
                    chars[outIdx] = (char)0xFFFD;
                    outIdx++;
                    i++;
                }
                else
                {
                    chars[outIdx] = (char)0xFFFD;
                    outIdx++;
                    i++;
                }
            }

            return new string(chars, 0, outIdx);
        }

        /// <summary>
        /// Decodes and FNV-1a-32 validates a VRV2 lossless PNG RGB byte stream extracted
        /// linearly from Unity bottom-up Color32 pixels.
        /// Header (12 bytes):
        ///   [0..3]  "VRV2" (0x56, 0x52, 0x56, 0x32)
        ///   [4..5]  uint16 LE payloadLen
        ///   [6]     flags (bit 0 = 1 -> heartbeat fast-exit)
        ///   [7]     headerVer (1)
        ///   [8..11] uint32 LE FNV-1a-32 of bytes[12..12+payloadLen]
        /// </summary>
        public static bool TryDecodeV2PngPacket(
            byte[] rgbBytes,
            int byteCount,
            char[] scratchChars,
            out bool isHeartbeat,
            out string jsonPayload)
        {
            isHeartbeat = false;
            jsonPayload = "";

            if (rgbBytes == null || byteCount < V2_PNG_HEADER_SIZE || byteCount > rgbBytes.Length)
            {
                return false;
            }

            if (rgbBytes[0] != 0x56 || rgbBytes[1] != 0x52 || rgbBytes[2] != 0x56 || rgbBytes[3] != 0x32)
            {
                return false;
            }

            if (rgbBytes[7] != V2_PNG_HEADER_VERSION)
            {
                return false;
            }

            int payloadLen = (int)rgbBytes[4] | ((int)rgbBytes[5] << 8);
            bool hb = (rgbBytes[6] & V2_PNG_FLAG_HEARTBEAT) != 0;

            if (payloadLen < 0 || payloadLen > V2_PNG_MAX_PAYLOAD_BYTES || V2_PNG_HEADER_SIZE + payloadLen > byteCount)
            {
                return false;
            }

            uint expectedCrc = (uint)rgbBytes[8]
                | ((uint)rgbBytes[9] << 8)
                | ((uint)rgbBytes[10] << 16)
                | ((uint)rgbBytes[11] << 24);
            uint actualCrc = ComputeFnv1a32Bytes(rgbBytes, V2_PNG_HEADER_SIZE, payloadLen);
            if (actualCrc != expectedCrc)
            {
                return false;
            }

            if (hb)
            {
                isHeartbeat = true;
                jsonPayload = "";
                return true;
            }

            if (payloadLen == 0)
            {
                return false;
            }

            jsonPayload = DecodeUtf8Bytes(rgbBytes, V2_PNG_HEADER_SIZE, payloadLen, scratchChars);
            return true;
        }

        /// <summary>
        /// Deduplicates incoming v2 room states across a.json, a.png, and buddy relay.
        /// Accepts first load or room switch (including rev == 0); on the same room,
        /// rejects strictly older revisions (rev &lt; current) and duplicate same-rev snapshots.
        /// </summary>
        public static bool ShouldAcceptV2RoomRevision(
            int currentRoomId,
            int currentRevision,
            int incomingRoomId,
            int incomingRevision)
        {
            if (incomingRoomId < 0 || incomingRevision < 0)
            {
                return false;
            }
            if (currentRoomId < 0 || currentRevision < 0 || incomingRoomId != currentRoomId)
            {
                return true;
            }
            return incomingRevision > currentRevision;
        }

        /// <summary>
        /// Deterministically elects the lowest valid PlayerId != coreOwnerPlayerId when
        /// playerCount >= 2. Returns -1 for solo instances or invalid inputs.
        /// </summary>
        public static int SelectV2BurstBuddyPlayerId(int[] playerIds, int playerCount, int coreOwnerPlayerId)
        {
            if (playerIds == null || playerCount < 2 || coreOwnerPlayerId < 0)
            {
                return -1;
            }

            int limit = playerCount < playerIds.Length ? playerCount : playerIds.Length;
            if (limit < 2)
            {
                return -1;
            }

            int lowestBuddy = -1;
            for (int i = 0; i < limit; i++)
            {
                int pid = playerIds[i];
                if (pid < 0 || pid == coreOwnerPlayerId)
                {
                    continue;
                }
                if (lowestBuddy < 0 || pid < lowestBuddy)
                {
                    lowestBuddy = pid;
                }
            }
            return lowestBuddy;
        }

        /// <summary>
        /// Returns true when API v2 Channel A (a.json) should seamlessly fall back to v1 state.json:
        /// immediately on HTTP 404 or any error before v2 has ever succeeded, or after 3 consecutive errors.
        /// </summary>
        public static bool ShouldFallbackV2ToV1(bool v2Confirmed, int consecutiveErrors, bool isHttp404)
        {
            if (isHttp404)
            {
                return true;
            }
            if (!v2Confirmed && consecutiveErrors >= 1)
            {
                return true;
            }
            return consecutiveErrors >= 3;
        }

        /// <summary>
        /// Returns true when API v2 Channel B (a.png / b.png) should be silently disabled
        /// after 2 consecutive GPU readback, CRC, or HTTP failures.
        /// </summary>
        public static bool ShouldDisableV2ImageStream(int consecutiveErrors)
        {
            return consecutiveErrors >= V2_IMAGE_FAIL_DISABLE_THRESHOLD;
        }

        /// <summary>
        /// Returns true when a burst buddy payload is non-heartbeat and fits within the
        /// safe 4096-char UdonSynced manual relay budget.
        /// </summary>
        public static bool ShouldRelayV2Payload(bool isHeartbeat, string jsonPayload)
        {
            if (isHeartbeat || string.IsNullOrEmpty(jsonPayload))
            {
                return false;
            }
            return jsonPayload.Length <= V2_RELAY_MAX_JSON_CHARS;
        }

        /// <summary>
        /// Returns true when a room item's submitter string identifies server-driven 24/7 Auto-DJ.
        /// </summary>
        public static bool IsAutoDjSubmitter(string submittedBy)
        {
            if (string.IsNullOrEmpty(submittedBy))
            {
                return false;
            }
            return submittedBy.Trim().ToLower() == "auto-dj";
        }

        /// <summary>
        /// Selects which existing room queue item (if any) should auto-start on the world's
        /// first room state poll or after a room revision reset when the player is idle:
        /// 1. Active Event-Sync watch party -> latest playNow item (or index 0).
        /// 2. Active server Auto-DJ as the latest queue item (seq == maxSeq) -> Auto-DJ item.
        /// 3. Stale manual user history -> -1 (baseline without replaying old tracks).
        /// </summary>
        public static int SelectInitialRoomAutoStartIndex(
            bool eventSyncEnabled,
            double eventStartedAtUnix,
            int[] itemSeqs,
            bool[] itemPlayNow,
            string[] itemSubmitters,
            int itemCount)
        {
            if (itemCount <= 0 || itemSeqs == null || itemSeqs.Length <= 0)
            {
                return -1;
            }

            int limit = itemCount < itemSeqs.Length ? itemCount : itemSeqs.Length;
            int maxSeq = -1;
            int eventJoinIdx = -1;
            int eventJoinPlayNowSeq = -1;
            int autoDjIdx = -1;
            int autoDjSeq = -1;

            for (int i = 0; i < limit; i++)
            {
                int seqVal = itemSeqs[i];
                if (seqVal > maxSeq)
                {
                    maxSeq = seqVal;
                }

                bool isPlayNow = itemPlayNow != null && i < itemPlayNow.Length && itemPlayNow[i];
                if (isPlayNow && seqVal > eventJoinPlayNowSeq)
                {
                    eventJoinPlayNowSeq = seqVal;
                    eventJoinIdx = i;
                }

                string submitter = (itemSubmitters != null && i < itemSubmitters.Length) ? itemSubmitters[i] : "";
                if (IsAutoDjSubmitter(submitter) && seqVal > autoDjSeq)
                {
                    autoDjSeq = seqVal;
                    autoDjIdx = i;
                }
            }

            if (eventSyncEnabled && eventStartedAtUnix > 0.0)
            {
                return eventJoinIdx >= 0 ? eventJoinIdx : 0;
            }

            if (autoDjIdx >= 0 && autoDjSeq >= maxSeq)
            {
                return autoDjIdx;
            }

            return -1;
        }

        public const int AUTO_RECOVERY_MAX_ATTEMPTS = 4;
        public const float AUTO_RECOVERY_POLL_COOLDOWN_SECONDS = 20.0f;
        public const int LIVE_EOF_MAX_RECOVER_ATTEMPTS = 5;

        /// <summary>
        /// Returns true when the active media represents a continuous live or 24/7 radio stream
        /// where an unexpected EOF (e.g. during an ISP forced reconnect) should reconnect rather
        /// than permanently pausing the world.
        /// </summary>
        public static bool IsContinuousLiveMedia(int mediaType, float durationSeconds)
        {
            if (mediaType == MEDIA_LIVE)
            {
                return true;
            }
            if (mediaType == MEDIA_AUDIO)
            {
                if (float.IsNaN(durationSeconds) || float.IsInfinity(durationSeconds) || durationSeconds <= 0.01f)
                {
                    return true;
                }
            }
            return false;
        }

        /// <summary>
        /// Returns true when a failed server-backed stream should automatically attempt recovery
        /// once the backend comes back online after a transient network/WAN-IP outage.
        /// </summary>
        public static bool ShouldAutoRecoverOnPlaybackFailure(
            bool isAccessDenied,
            bool isLobbyShutdown,
            bool isServerBackedMedia,
            int autoRecoveryAttempts,
            int maxAutoRecoveryAttempts)
        {
            if (isAccessDenied || isLobbyShutdown || !isServerBackedMedia)
            {
                return false;
            }
            if (maxAutoRecoveryAttempts <= 0 || autoRecoveryAttempts < 0)
            {
                return false;
            }
            return autoRecoveryAttempts < maxAutoRecoveryAttempts;
        }

        /// <summary>
        /// Slow recovery backoff schedule (20s -> 40s -> 60s -> 90s) covering multi-minute
        /// ISP forced reconnects and DynDNS propagation windows.
        /// </summary>
        public static float ComputeAutoRecoveryDelaySeconds(int attemptNumber)
        {
            if (attemptNumber <= 1) return 20.0f;
            if (attemptNumber == 2) return 40.0f;
            if (attemptNumber == 3) return 60.0f;
            return 90.0f;
        }

        /// <summary>
        /// Reconnect backoff schedule (6s -> 12s -> 20s -> 35s -> 60s) when a continuous live
        /// or 24/7 radio stream terminates unexpectedly with EOF.
        /// </summary>
        public static float ComputeLiveEofReconnectDelaySeconds(int attemptNumber)
        {
            if (attemptNumber <= 1) return 6.0f;
            if (attemptNumber == 2) return 12.0f;
            if (attemptNumber == 3) return 20.0f;
            if (attemptNumber == 4) return 35.0f;
            return 60.0f;
        }
    }
}
