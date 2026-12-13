using UdonSharp;
using UnityEngine;
using VRC.SDK3.Data;
using VRC.SDK3.StringLoading;
using VRC.SDKBase;
using VRC.Udon.Common.Interfaces;

namespace VRVideo
{
    /// <summary>
    /// Update-stable v1 protocol client for the optional NethServer 8 media relay.
    /// Uses VRCStringDownloader + VRCJson (VRChat SDK3) to fetch remote config and
    /// live playlists, and resolves pre-baked platform-specific VRCUrl slots (0..255)
    /// selected at Unity build time (#if UNITY_ANDROID / #if UNITY_IOS / PC).
    /// Source: https://creators.vrchat.com/worlds/udon/string-loading/
    /// Source: https://creators.vrchat.com/worlds/udon/data-containers/vrcjson/
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.None)]
    public class VRVideoRemoteClient : UdonSharpBehaviour
    {
        [Header("NS8 Service Endpoints (Baked by Editor Tool)")]
        public bool enableRemoteService = false;
        public string fallbackHelperHost = "";
        public VRCUrl configUrl;
        public VRCUrl catalogUrl;

        [Header("Pre-Baked Platform Slot Pools (0..255)")]
        public VRCUrl[] pcSlotUrls;
        public VRCUrl[] androidSlotUrls;
        public VRCUrl[] iosSlotUrls;

        [Header("NS8 Server Lists (Up to 2,048 Slots / 32 Pages)")]
        public VRCUrl serverListIndexUrl;
        public VRCUrl[] serverListPageUrls;
        public VRCUrl[] serverListPcSlots;
        public VRCUrl[] serverListAndroidSlots;
        public VRCUrl[] serverListIosSlots;

        [Header("Connected Core Controller")]
        public VRVideoPlayerCore core;

        // Remote config state (safe defaults when offline/unconfigured)
        [HideInInspector] public bool remoteConfigLoaded = false;
        [HideInInspector] public bool remoteCatalogLoaded = false;
        [HideInInspector] public string remoteServerVersion = "";
        [HideInInspector] public string remoteYtdlpVersion = "";
        [HideInInspector] public string remoteNotice = "";
        [HideInInspector] public int remotePcBackend = VRVideoRules.BACKEND_AVPRO;
        [HideInInspector] public int remoteAndroidBackend = VRVideoRules.BACKEND_UNITY;
        [HideInInspector] public int remoteIosBackend = VRVideoRules.BACKEND_UNITY;
        [HideInInspector] public float remoteRetryDelay = 5f;
        [HideInInspector] public int remoteMaxRetries = 3;
        [HideInInspector] public float remoteSyncInterval = 5f;
        [HideInInspector] public float remoteSyncDriftThreshold = 2.5f;
        [HideInInspector] public int remoteCatalogRefreshSeconds = 300;
        [HideInInspector] public bool remoteAudioVisualizerEnabled = true;
        [HideInInspector] public string[] remoteAudioExtensions;
        [HideInInspector] public string[] domainOverrideKeys;
        [HideInInspector] public int[] domainOverrideBackends;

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

        // Server Lists index state (lightweight metadata)
        [HideInInspector] public bool serverListsLoaded = false;
        [HideInInspector] public int serverListsRevision = -1;
        [HideInInspector] public int serverListsTotalItems = 0;
        [HideInInspector] public int serverListsTotalPages = 0;
        [HideInInspector] public int serverListCount = 0;
        [HideInInspector] public string[] serverListIds = new string[0];
        [HideInInspector] public string[] serverListTitles = new string[0];
        [HideInInspector] public string[] serverListKinds = new string[0];
        [HideInInspector] public int[] serverListStartSlots = new int[0];
        [HideInInspector] public int[] serverListItemCounts = new int[0];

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

        private void Start()
        {
            remoteAudioExtensions = VRVideoRules.GetDefaultAudioExtensions();
            domainOverrideKeys = new string[0];
            domainOverrideBackends = new int[0];

            if (enableRemoteService)
            {
                FetchConfig();
                FetchCatalog();
                FetchServerListIndex();
                ScheduleNextRefresh();
            }
        }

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

        public int FindPageItemIndexBySlot(int slotIndex)
        {
            return VRVideoRules.FindServerListItemIndexBySlot(pageItemSlots, pageItemCount, slotIndex);
        }

        public void FetchServerListIndex()
        {
            if (!enableRemoteService || serverListIndexUrl == null || string.IsNullOrEmpty(serverListIndexUrl.Get()))
            {
                return;
            }
            VRCStringDownloader.LoadUrl(serverListIndexUrl, (IUdonEventReceiver)this);
        }

        public void FetchServerListPage(int pageIndex)
        {
            if (!enableRemoteService || serverListPageUrls == null) return;
            if (pageIndex < 0 || pageIndex >= serverListPageUrls.Length) return;
            VRCUrl pageUrl = serverListPageUrls[pageIndex];
            if (pageUrl == null || string.IsNullOrEmpty(pageUrl.Get())) return;

            requestedServerListPage = pageIndex;
            isLoadingServerListPage = true;
            VRCStringDownloader.LoadUrl(pageUrl, (IUdonEventReceiver)this);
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

        public void FetchConfig()
        {
            if (!enableRemoteService || configUrl == null || string.IsNullOrEmpty(configUrl.Get()))
            {
                return;
            }

            VRCStringDownloader.LoadUrl(configUrl, (IUdonEventReceiver)this);
        }

        public void FetchCatalog()
        {
            if (!enableRemoteService || catalogUrl == null || string.IsNullOrEmpty(catalogUrl.Get()))
            {
                return;
            }

            VRCStringDownloader.LoadUrl(catalogUrl, (IUdonEventReceiver)this);
        }

        public void _ScheduledRefresh()
        {
            if (!enableRemoteService) return;
            // Refresh config.json, catalog.json, and server-lists index so NS8 changes take effect live
            FetchConfig();
            FetchCatalog();
            FetchServerListIndex();
            ScheduleNextRefresh();
        }

        private void ScheduleNextRefresh()
        {
            float delay = remoteCatalogRefreshSeconds < 30 ? 30f : (float)remoteCatalogRefreshSeconds;
            SendCustomEventDelayedSeconds(nameof(_ScheduledRefresh), delay);
        }

        public override void OnStringLoadSuccess(IVRCStringDownload result)
        {
            if (result == null || string.IsNullOrEmpty(result.Result))
            {
                return;
            }

            string loadedUrl = result.Url != null ? result.Url.Get() : "";
            if (configUrl != null && loadedUrl == configUrl.Get())
            {
                ParseConfigJson(result.Result);
            }
            else if (catalogUrl != null && loadedUrl == catalogUrl.Get())
            {
                ParseCatalogJson(result.Result);
            }
            else if (serverListIndexUrl != null && loadedUrl == serverListIndexUrl.Get())
            {
                ParseServerListIndexJson(result.Result);
            }
            else if (serverListPageUrls != null)
            {
                for (int p = 0; p < serverListPageUrls.Length; p++)
                {
                    if (serverListPageUrls[p] != null && loadedUrl == serverListPageUrls[p].Get())
                    {
                        ParseServerListPageJson(result.Result, p);
                        return;
                    }
                }
            }
        }

        public override void OnStringLoadError(IVRCStringDownload result)
        {
            isLoadingServerListPage = false;
            Debug.LogWarning("[VRVideo] Remote service request failed (" +
                (result != null ? result.Error : "unknown") + "). Continuing in standalone mode.");
        }

        private void ParseConfigJson(string json)
        {
            DataToken rootToken;
            if (!VRCJson.TryDeserializeFromJson(json, out rootToken) || rootToken.TokenType != TokenType.DataDictionary)
            {
                return;
            }

            DataDictionary root = rootToken.DataDictionary;
            if (!IsSupportedProtocolV1(root))
            {
                return;
            }

            remoteServerVersion = ReadString(root, "serverVersion", remoteServerVersion);
            remoteYtdlpVersion = ReadString(root, "ytdlpVersion", remoteYtdlpVersion);
            remoteNotice = ReadString(root, "notice", "");

            DataToken defaultsToken;
            if (root.TryGetValue("defaults", out defaultsToken) && defaultsToken.TokenType == TokenType.DataDictionary)
            {
                DataDictionary defs = defaultsToken.DataDictionary;
                remotePcBackend = VRVideoRules.ParseBackendString(ReadString(defs, "pcBackend", "avpro"), VRVideoRules.BACKEND_AVPRO);
                remoteAndroidBackend = VRVideoRules.ParseBackendString(ReadString(defs, "androidBackend", "unity"), VRVideoRules.BACKEND_UNITY);
                remoteIosBackend = VRVideoRules.ParseBackendString(ReadString(defs, "iosBackend", "unity"), VRVideoRules.BACKEND_UNITY);
                remoteRetryDelay = ReadFloat(defs, "retryDelaySeconds", 5f, 1f, 60f);
                remoteMaxRetries = ReadInt(defs, "maxRetries", 3, 0, 10);
                remoteSyncInterval = ReadFloat(defs, "syncIntervalSeconds", 5f, 1f, 60f);
                remoteSyncDriftThreshold = ReadFloat(defs, "syncDriftThresholdSeconds", 2.5f, 0.5f, 30f);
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

            remoteConfigLoaded = true;
            if (core != null)
            {
                core.HandleRemoteConfigUpdated();
            }
        }

        private void ParseCatalogJson(string json)
        {
            DataToken rootToken;
            if (!VRCJson.TryDeserializeFromJson(json, out rootToken) || rootToken.TokenType != TokenType.DataDictionary)
            {
                return;
            }

            DataDictionary root = rootToken.DataDictionary;
            if (!IsSupportedProtocolV1(root))
            {
                return;
            }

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

            int totalTracks = 0;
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
                    totalTracks += itemsToken.DataList.Count;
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

            int cursor = 0;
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

            DataDictionary root = rootToken.DataDictionary;
            if (!IsSupportedProtocolV1(root)) return;

            int rev = ReadInt(root, "revision", 0, 0, 2000000000);
            bool revisionChanged = !serverListsLoaded || rev != serverListsRevision;
            if (!revisionChanged) return;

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

            for (int i = 0; i < lCount; i++)
            {
                DataToken item = listArr[i];
                if (item.TokenType != TokenType.DataDictionary) continue;
                DataDictionary d = item.DataDictionary;
                ids[i] = ReadString(d, "id", "list-" + i.ToString());
                titles[i] = ReadString(d, "title", "Server List " + (i + 1).ToString());
                kinds[i] = ReadString(d, "kind", "jellyfin");
                startSlots[i] = ReadInt(d, "startSlot", 0, 0, VRVideoRules.MAX_SERVER_LIST_SLOTS - 1);
                itemCounts[i] = ReadInt(d, "itemCount", 0, 0, VRVideoRules.MAX_SERVER_LIST_SLOTS);
            }

            serverListCount = lCount;
            serverListIds = ids;
            serverListTitles = titles;
            serverListKinds = kinds;
            serverListStartSlots = startSlots;
            serverListItemCounts = itemCounts;
            serverListsTotalItems = ReadInt(root, "totalItems", 0, 0, VRVideoRules.MAX_SERVER_LIST_SLOTS);
            serverListsTotalPages = ReadInt(root, "totalPages", 0, 0, VRVideoRules.MAX_SERVER_LIST_PAGES);
            serverListsRevision = rev;
            serverListsLoaded = true;
            loadedServerListPage = -1;

            if (serverListsTotalPages > 0)
            {
                int initialPage = (requestedServerListPage >= 0 && requestedServerListPage < serverListsTotalPages)
                    ? requestedServerListPage
                    : 0;
                FetchServerListPage(initialPage);
            }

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
                cursor++;
            }

            pageItemCount = cursor;
            pageItemSlots = slots;
            pageItemTitles = titles;
            pageItemSubtitles = subtitles;
            pageItemMediaTypes = mTypes;
            pageItemPreferredBackends = backends;
            pageItemSourceUrls = srcUrls;
            loadedServerListPage = pageIdx;

            if (core != null)
            {
                core.HandleRemoteServerListsUpdated();
            }
        }

        private static bool IsSupportedProtocolV1(DataDictionary root)
        {
            DataToken protoToken;
            if (root.TryGetValue("protocolVersion", out protoToken) && protoToken.TokenType == TokenType.Double)
            {
                if ((int)protoToken.Double != 1)
                {
                    Debug.LogWarning("[VRVideo] Unsupported remote protocolVersion; keeping local state.");
                    return false;
                }
            }
            return true;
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
    }
}
