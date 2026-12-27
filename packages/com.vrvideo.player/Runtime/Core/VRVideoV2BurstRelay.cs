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
    /// v3.0.0 API v2 Multi-Player Burst Relay (separate child GameObject).
    /// Deterministically elects the lowest PlayerId != coreOwner.playerId when
    /// playerCount >= 2 and an active Web-Remote room is assigned.
    /// Polls /api/v2/rooms/{id}/b.json (+1.275s offset, 5.10s cadence) and
    /// /api/v2/rooms/{id}/b.png (+3.825s offset, 5.25s cadence, yielding whenever
    /// any higher-priority image download is queued/cooling down) and relays
    /// compact non-heartbeat v2 JSON payloads (<= 4096 chars) via [UdonSynced]
    /// manual serialization on THIS child GameObject ONLY.
    /// NEVER steals or touches VRVideoPlayerCore ownership!
    /// </summary>
    [UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]
    public class VRVideoV2BurstRelay : UdonSharpBehaviour
    {
        private const float BURST_JSON_OFFSET_SECONDS = 1.275f;
        private const float BURST_JSON_INTERVAL_SECONDS = 5.10f;
        private const float BURST_PNG_OFFSET_SECONDS = 3.825f;
        private const float BURST_PNG_INTERVAL_SECONDS = 5.25f;
        private const float BUDDY_WATCH_INTERVAL_SECONDS = 4.0f;
        private const float INFLIGHT_SAFETY_TIMEOUT = 25.0f;
        private const float READBACK_SAFETY_TIMEOUT = 10.0f;

        [Header("Connected Core & Remote Client")]
        public VRVideoPlayerCore core;
        public VRVideoRemoteClient remoteClient;

        [Header("Pre-Baked API v2 Burst-Relay Endpoints (0..511)")]
        public VRCUrl[] roomV2BurstJsonUrls;
        public VRCUrl[] roomV2BurstPngUrls;

        // ---- Synced Relay State (Owned ONLY by THIS Child GameObject) ----
        [UdonSynced] private int _syncedRelayRoomId = -1;
        [UdonSynced] private int _syncedRelayRev = -1;
        [UdonSynced] private int _syncedRelaySeq = 0;
        [UdonSynced] private string _syncedRelayJson = "";

        // ---- Local Runtime State ----
        private bool _watchScheduled = false;
        private bool _jsonPollScheduled = false;
        private bool _pngPollScheduled = false;
        private bool _wasBuddy = false;
        private bool _pendingOwnershipSerialization = false;
        private int _lastAppliedRelaySeq = 0;
        private int _lastRelayedRoomId = -1;
        private int _lastRelayedRev = -1;
        private string _lastRelayedJson = "";

        // String burst download state (b.json)
        private bool _strInFlight = false;
        private int _strInFlightRoomId = -1;
        private float _strInFlightStartTime = 0f;
        private float _strLastSendTime = -100f;
        private bool _v2BurstJsonConfirmed = false;
        private int _v2BurstJsonErrorStreak = 0;
        private bool _v2BurstJsonDisabled = false;

        // Image burst download + GPU readback state (b.png)
        private VRCImageDownloader _imageDownloader;
        private IVRCImageDownload _inFlightImageDownload;
        private IVRCImageDownload _pendingReadbackDownload;
        private bool _imgInFlight = false;
        private int _imgInFlightRoomId = -1;
        private int _imgRequestGen = 0;
        private int _imgInFlightGen = 0;
        private float _imgInFlightStartTime = 0f;
        private float _imgLastSendTime = -100f;
        private bool _readbackInFlight = false;
        private int _readbackRoomId = -1;
        private int _readbackPixelCount = 0;
        private float _readbackStartTime = 0f;
        private int _v2BurstImageErrorStreak = 0;
        private bool _v2BurstImageDisabled = false;

        // Preallocated zero-GC buffers for player election and GPU readback
        private VRCPlayerApi[] _playerCache;
        private int[] _playerIdCache;
        private Color32[] _pixels16;
        private Color32[] _pixels64;
        private Color32[] _pixels128;
        private Color32[] _pixelsOther;
        private byte[] _rgbBytes;
        private char[] _utf8Chars;

        private void Start()
        {
            _lastAppliedRelaySeq = _syncedRelaySeq;
            EvaluateBuddyRoleAndSchedule();
            EnsureWatchScheduled();
        }

        private void OnDestroy()
        {
            if (_inFlightImageDownload != null)
            {
                _inFlightImageDownload.Dispose();
                _inFlightImageDownload = null;
            }
            if (_pendingReadbackDownload != null)
            {
                _pendingReadbackDownload.Dispose();
                _pendingReadbackDownload = null;
            }
            if (_imageDownloader != null)
            {
                _imageDownloader.Dispose();
                _imageDownloader = null;
            }
        }

        public bool HasBakedBurstJsonUrls()
        {
            return roomV2BurstJsonUrls != null &&
                roomV2BurstJsonUrls.Length > 0 &&
                roomV2BurstJsonUrls[0] != null &&
                !string.IsNullOrEmpty(roomV2BurstJsonUrls[0].Get());
        }

        public bool HasBakedBurstPngUrls()
        {
            return roomV2BurstPngUrls != null &&
                roomV2BurstPngUrls.Length > 0 &&
                roomV2BurstPngUrls[0] != null &&
                !string.IsNullOrEmpty(roomV2BurstPngUrls[0].Get());
        }

        public bool IsV2BurstImageDisabled()
        {
            return _v2BurstImageDisabled;
        }

        public bool IsLocalPlayerElectedBuddy()
        {
            if (core == null || remoteClient == null || !remoteClient.enableRemoteService) return false;
            if (!HasBakedBurstJsonUrls() || _v2BurstJsonDisabled) return false;
            if (core.GetRemoteRoom() < 0) return false;

            VRCPlayerApi local = Networking.LocalPlayer;
            if (!Utilities.IsValid(local)) return false;

            int playerCount = VRCPlayerApi.GetPlayerCount();
            if (playerCount < 2) return false;

            VRCPlayerApi coreOwner = Networking.GetOwner(core.gameObject);
            if (!Utilities.IsValid(coreOwner)) return false;
            if (coreOwner.playerId == local.playerId) return false;

            int capacity = playerCount > 16 ? playerCount : 16;
            if (_playerCache == null || _playerCache.Length < capacity)
            {
                _playerCache = new VRCPlayerApi[capacity];
                _playerIdCache = new int[capacity];
            }

            VRCPlayerApi.GetPlayers(_playerCache);
            int validCount = 0;
            for (int i = 0; i < _playerCache.Length && validCount < playerCount; i++)
            {
                VRCPlayerApi p = _playerCache[i];
                if (Utilities.IsValid(p))
                {
                    _playerIdCache[validCount] = p.playerId;
                    validCount++;
                }
            }

            int buddyPlayerId = VRVideoRules.SelectV2BurstBuddyPlayerId(
                _playerIdCache,
                validCount,
                coreOwner.playerId);
            return buddyPlayerId >= 0 && buddyPlayerId == local.playerId;
        }

        public override void OnPlayerJoined(VRCPlayerApi player)
        {
            EvaluateBuddyRoleAndSchedule();
            EnsureWatchScheduled();
        }

        public override void OnPlayerLeft(VRCPlayerApi player)
        {
            EvaluateBuddyRoleAndSchedule();
            EnsureWatchScheduled();
        }

        public override void OnOwnershipTransferred(VRCPlayerApi player)
        {
            if (Networking.IsOwner(gameObject))
            {
                if (_pendingOwnershipSerialization)
                {
                    _pendingOwnershipSerialization = false;
                    RequestSerialization();
                }
            }
            else
            {
                _pendingOwnershipSerialization = false;
            }
        }

        public override void OnDeserialization()
        {
            if (_syncedRelaySeq <= 0 || _syncedRelaySeq == _lastAppliedRelaySeq)
            {
                return;
            }
            _lastAppliedRelaySeq = _syncedRelaySeq;

            if (core == null || remoteClient == null) return;
            if (!Networking.IsOwner(core.gameObject)) return;
            if (_syncedRelayRoomId < 0 || string.IsNullOrEmpty(_syncedRelayJson)) return;

            remoteClient.ApplyRelayedV2Payload(_syncedRelayRoomId, _syncedRelayRev, _syncedRelayJson);
        }

        private void EnsureWatchScheduled()
        {
            if (_watchScheduled) return;
            _watchScheduled = true;
            SendCustomEventDelayedSeconds(nameof(_WatchBuddyRole), BUDDY_WATCH_INTERVAL_SECONDS);
        }

        public void _WatchBuddyRole()
        {
            _watchScheduled = false;
            EvaluateBuddyRoleAndSchedule();
            EnsureWatchScheduled();
        }

        private void EvaluateBuddyRoleAndSchedule()
        {
            bool isBuddy = IsLocalPlayerElectedBuddy();
            if (!isBuddy)
            {
                _wasBuddy = false;
                return;
            }

            bool newlyElected = !_wasBuddy;
            _wasBuddy = true;

            if (!_jsonPollScheduled)
            {
                _jsonPollScheduled = true;
                float jsonDelay = newlyElected ? BURST_JSON_OFFSET_SECONDS : BURST_JSON_INTERVAL_SECONDS;
                SendCustomEventDelayedSeconds(nameof(_PollBurstJson), jsonDelay);
            }

            if (!_pngPollScheduled && !_v2BurstImageDisabled && HasBakedBurstPngUrls())
            {
                _pngPollScheduled = true;
                float pngDelay = newlyElected ? BURST_PNG_OFFSET_SECONDS : BURST_PNG_INTERVAL_SECONDS;
                SendCustomEventDelayedSeconds(nameof(_PollBurstPng), pngDelay);
            }
        }

        public void _PollBurstJson()
        {
            _jsonPollScheduled = false;
            if (!IsLocalPlayerElectedBuddy())
            {
                _wasBuddy = false;
                return;
            }

            int roomId = core.GetRemoteRoom();
            if (roomId >= 0 && roomId < roomV2BurstJsonUrls.Length)
            {
                if (_strInFlight && (Time.realtimeSinceStartup - _strInFlightStartTime) >= INFLIGHT_SAFETY_TIMEOUT)
                {
                    _strInFlight = false;
                    _strInFlightRoomId = -1;
                }

                bool remoteStringBusy = remoteClient != null && remoteClient.IsStringSchedulerBusyOrCoolingDown();
                bool localCooldownOk = (Time.realtimeSinceStartup - _strLastSendTime) >= 5.05f;
                if (!_strInFlight && !remoteStringBusy && localCooldownOk)
                {
                    VRCUrl url = roomV2BurstJsonUrls[roomId];
                    if (url != null && !string.IsNullOrEmpty(url.Get()))
                    {
                        _strInFlight = true;
                        _strInFlightRoomId = roomId;
                        _strInFlightStartTime = Time.realtimeSinceStartup;
                        _strLastSendTime = Time.realtimeSinceStartup;
                        VRCStringDownloader.LoadUrl(url, (IUdonEventReceiver)this);
                    }
                }
            }

            if (!_v2BurstJsonDisabled && IsLocalPlayerElectedBuddy())
            {
                _jsonPollScheduled = true;
                SendCustomEventDelayedSeconds(nameof(_PollBurstJson), BURST_JSON_INTERVAL_SECONDS);
            }
        }

        public void _PollBurstPng()
        {
            _pngPollScheduled = false;
            if (_v2BurstImageDisabled || !HasBakedBurstPngUrls()) return;
            if (!IsLocalPlayerElectedBuddy())
            {
                _wasBuddy = false;
                return;
            }

            int roomId = core.GetRemoteRoom();
            if (roomId >= 0 && roomId < roomV2BurstPngUrls.Length)
            {
                if (_imgInFlight && (Time.realtimeSinceStartup - _imgInFlightStartTime) >= INFLIGHT_SAFETY_TIMEOUT)
                {
                    if (_inFlightImageDownload != null)
                    {
                        _inFlightImageDownload.Dispose();
                        _inFlightImageDownload = null;
                    }
                    _imgInFlight = false;
                    _imgInFlightRoomId = -1;
                }

                if (_readbackInFlight && (Time.realtimeSinceStartup - _readbackStartTime) >= READBACK_SAFETY_TIMEOUT)
                {
                    if (_pendingReadbackDownload != null)
                    {
                        _pendingReadbackDownload.Dispose();
                        _pendingReadbackDownload = null;
                    }
                    _readbackInFlight = false;
                    _readbackPixelCount = 0;
                    RecordBurstImageFailure();
                    if (_v2BurstImageDisabled) return;
                }

                // Strictly yield whenever QR, Branding, Cover, or local image cooldown is active!
                bool remoteImageBusy = remoteClient != null && remoteClient.IsImageSchedulerBusyOrCoolingDown();
                bool localCooldownOk = (Time.realtimeSinceStartup - _imgLastSendTime) >= 5.20f;
                if (!_imgInFlight && !_readbackInFlight && !remoteImageBusy && localCooldownOk)
                {
                    VRCUrl url = roomV2BurstPngUrls[roomId];
                    if (url != null && !string.IsNullOrEmpty(url.Get()))
                    {
                        if (_imageDownloader == null)
                        {
                            _imageDownloader = new VRCImageDownloader();
                        }

                        TextureInfo texInfo = new TextureInfo();
                        texInfo.GenerateMipMaps = false;
                        texInfo.FilterMode = FilterMode.Point;
                        texInfo.WrapModeU = TextureWrapMode.Clamp;
                        texInfo.WrapModeV = TextureWrapMode.Clamp;
                        texInfo.WrapModeW = TextureWrapMode.Clamp;

                        _imgRequestGen++;
                        _imgInFlight = true;
                        _imgInFlightRoomId = roomId;
                        _imgInFlightGen = _imgRequestGen;
                        _imgInFlightStartTime = Time.realtimeSinceStartup;
                        _imgLastSendTime = Time.realtimeSinceStartup;
                        _inFlightImageDownload = _imageDownloader.DownloadImage(
                            url,
                            null,
                            (IUdonEventReceiver)this,
                            texInfo);
                    }
                }
            }

            if (!_v2BurstImageDisabled && IsLocalPlayerElectedBuddy())
            {
                _pngPollScheduled = true;
                SendCustomEventDelayedSeconds(nameof(_PollBurstPng), BURST_PNG_INTERVAL_SECONDS);
            }
        }

        // ---- VRCStringDownloader Callbacks (b.json) ----

        public override void OnStringLoadSuccess(IVRCStringDownload result)
        {
            int roomId = _strInFlightRoomId;
            _strInFlight = false;
            _strInFlightRoomId = -1;

            if (result == null || string.IsNullOrEmpty(result.Result)) return;
            _v2BurstJsonConfirmed = true;
            _v2BurstJsonErrorStreak = 0;
            HandleBurstJsonPayload(result.Result, roomId);
        }

        public override void OnStringLoadError(IVRCStringDownload result)
        {
            _strInFlight = false;
            _strInFlightRoomId = -1;

            _v2BurstJsonErrorStreak++;
            string err = result != null && result.Error != null ? result.Error : "";
            bool is404 = err.IndexOf("404") >= 0;
            if (VRVideoRules.ShouldFallbackV2ToV1(_v2BurstJsonConfirmed, _v2BurstJsonErrorStreak, is404))
            {
                _v2BurstJsonDisabled = true;
                _v2BurstImageDisabled = true;
            }
        }

        // ---- VRCImageDownloader & GPU Readback Callbacks (b.png) ----

        public override void OnImageLoadSuccess(IVRCImageDownload result)
        {
            if (_inFlightImageDownload != null && result != null && _inFlightImageDownload != result)
            {
                result.Dispose();
                return;
            }

            int roomId = _imgInFlightRoomId;
            int gen = _imgInFlightGen;
            _imgInFlight = false;
            _imgInFlightRoomId = -1;
            if (_inFlightImageDownload == result)
            {
                _inFlightImageDownload = null;
            }

            if (result == null) return;

            if (gen != _imgRequestGen || _v2BurstImageDisabled || result.Result == null ||
                core == null || core.GetRemoteRoom() != roomId || !IsLocalPlayerElectedBuddy())
            {
                result.Dispose();
                return;
            }

            Texture2D tex = result.Result;
            int pixelCount = tex.width * tex.height;
            if (tex.width <= 0 || tex.height <= 0 || pixelCount < 4 || pixelCount > 16384)
            {
                result.Dispose();
                RecordBurstImageFailure();
                return;
            }

            if (_pendingReadbackDownload != null)
            {
                _pendingReadbackDownload.Dispose();
                _pendingReadbackDownload = null;
            }

            _pendingReadbackDownload = result;
            _readbackInFlight = true;
            _readbackRoomId = roomId;
            _readbackPixelCount = pixelCount;
            _readbackStartTime = Time.realtimeSinceStartup;

            VRCAsyncGPUReadback.Request(tex, 0, TextureFormat.RGBA32, (IUdonEventReceiver)this);
        }

        public override void OnImageLoadError(IVRCImageDownload result)
        {
            if (_inFlightImageDownload != null && result != null && _inFlightImageDownload != result)
            {
                result.Dispose();
                return;
            }

            _imgInFlight = false;
            _imgInFlightRoomId = -1;
            if (_inFlightImageDownload == result)
            {
                _inFlightImageDownload = null;
            }

            if (result != null)
            {
                result.Dispose();
            }

            RecordBurstImageFailure();
        }

        public override void OnAsyncGpuReadbackComplete(VRCAsyncGPUReadbackRequest request)
        {
            IVRCImageDownload dl = _pendingReadbackDownload;
            _pendingReadbackDownload = null;

            int roomId = _readbackRoomId;
            int pixelCount = _readbackPixelCount;
            _readbackInFlight = false;
            _readbackRoomId = -1;
            _readbackPixelCount = 0;

            bool gotData = false;
            Color32[] buf = null;
            if (!request.hasError && request.done && pixelCount >= 4 && pixelCount <= 16384)
            {
                buf = GetPreallocatedPixelBuffer(pixelCount);
                if (buf != null)
                {
                    gotData = request.TryGetData(buf);
                }
            }

            // IMMEDIATELY release downloaded texture VRAM in all paths
            if (dl != null)
            {
                dl.Dispose();
            }

            if (!gotData || buf == null)
            {
                RecordBurstImageFailure();
                return;
            }

            EnsureDecodeBuffers(pixelCount);

            // Extract first 4 pixels (12-byte header) first to avoid scanning unused padding
            for (int p = 0; p < 4; p++)
            {
                Color32 c = buf[p];
                int o = p * 3;
                _rgbBytes[o] = c.r;
                _rgbBytes[o + 1] = c.g;
                _rgbBytes[o + 2] = c.b;
            }

            int payloadLen = (int)_rgbBytes[4] | ((int)_rgbBytes[5] << 8);
            int totalBytes = VRVideoRules.V2_PNG_HEADER_SIZE + payloadLen;
            int neededPixels = (totalBytes + 2) / 3;
            if (payloadLen < 0 || payloadLen > VRVideoRules.V2_PNG_MAX_PAYLOAD_BYTES || neededPixels > pixelCount)
            {
                RecordBurstImageFailure();
                return;
            }

            for (int p = 4; p < neededPixels; p++)
            {
                Color32 c = buf[p];
                int o = p * 3;
                _rgbBytes[o] = c.r;
                _rgbBytes[o + 1] = c.g;
                _rgbBytes[o + 2] = c.b;
            }

            bool isHeartbeat;
            string jsonPayload;
            if (!VRVideoRules.TryDecodeV2PngPacket(_rgbBytes, totalBytes, _utf8Chars, out isHeartbeat, out jsonPayload))
            {
                RecordBurstImageFailure();
                return;
            }

            _v2BurstImageErrorStreak = 0;
            if (isHeartbeat)
            {
                return;
            }

            HandleBurstJsonPayload(jsonPayload, roomId);
        }

        private Color32[] GetPreallocatedPixelBuffer(int pixelCount)
        {
            if (pixelCount == 256)
            {
                if (_pixels16 == null) _pixels16 = new Color32[256];
                return _pixels16;
            }
            if (pixelCount == 4096)
            {
                if (_pixels64 == null) _pixels64 = new Color32[4096];
                return _pixels64;
            }
            if (pixelCount == 16384)
            {
                if (_pixels128 == null) _pixels128 = new Color32[16384];
                return _pixels128;
            }
            if (_pixelsOther == null || _pixelsOther.Length != pixelCount)
            {
                _pixelsOther = new Color32[pixelCount];
            }
            return _pixelsOther;
        }

        private void EnsureDecodeBuffers(int pixelCount)
        {
            int neededRgb = pixelCount * 3;
            if (_rgbBytes == null || _rgbBytes.Length < neededRgb)
            {
                int allocRgb = neededRgb < 12288 ? 12288 : neededRgb;
                if (allocRgb > 49152) allocRgb = 49152;
                _rgbBytes = new byte[allocRgb];
            }
            if (_utf8Chars == null || _utf8Chars.Length < VRVideoRules.V2_RELAY_MAX_JSON_CHARS)
            {
                _utf8Chars = new char[VRVideoRules.V2_PNG_MAX_SMALL_PAYLOAD];
            }
        }

        private void RecordBurstImageFailure()
        {
            _v2BurstImageErrorStreak++;
            if (VRVideoRules.ShouldDisableV2ImageStream(_v2BurstImageErrorStreak))
            {
                _v2BurstImageDisabled = true;
            }
        }

        private void HandleBurstJsonPayload(string json, int fallbackRoomId)
        {
            if (!VRVideoRules.ShouldRelayV2Payload(false, json))
            {
                return;
            }
            if (!IsLocalPlayerElectedBuddy()) return;

            DataToken rootToken;
            if (!VRCJson.TryDeserializeFromJson(json, out rootToken) || rootToken.TokenType != TokenType.DataDictionary)
            {
                return;
            }

            DataDictionary root = rootToken.DataDictionary;
            DataToken vTok;
            if (!root.TryGetValue("v", out vTok) || vTok.TokenType != TokenType.Double || (int)vTok.Double != VRVideoRules.V2_PROTOCOL_VERSION)
            {
                return;
            }

            // Fast-exit on heartbeat without syncing
            DataToken hbTok;
            if (root.TryGetValue("hb", out hbTok))
            {
                if ((hbTok.TokenType == TokenType.Double && (int)hbTok.Double != 0) ||
                    (hbTok.TokenType == TokenType.Boolean && hbTok.Boolean))
                {
                    return;
                }
            }

            int room = fallbackRoomId;
            DataToken rTok;
            if (root.TryGetValue("r", out rTok) && rTok.TokenType == TokenType.Double)
            {
                room = (int)rTok.Double;
            }
            if (room < 0 || room >= VRVideoRules.MAX_ROOMS) return;
            if (core == null || core.GetRemoteRoom() != room) return;

            int rev = 0;
            DataToken revTok;
            if (root.TryGetValue("rev", out revTok) && revTok.TokenType == TokenType.Double)
            {
                rev = (int)revTok.Double;
                if (rev < 0) rev = 0;
            }

            if (_lastRelayedRoomId == room && _lastRelayedRev == rev && _lastRelayedJson == json)
            {
                return;
            }

            // Take ownership ONLY of THIS child GameObject (NEVER touch core.gameObject!)
            VRCPlayerApi local = Networking.LocalPlayer;
            if (!Utilities.IsValid(local)) return;
            if (!Networking.IsOwner(gameObject))
            {
                Networking.SetOwner(local, gameObject);
                _pendingOwnershipSerialization = true;
            }

            _syncedRelayRoomId = room;
            _syncedRelayRev = rev;
            _syncedRelaySeq++;
            _syncedRelayJson = json;
            _lastRelayedRoomId = room;
            _lastRelayedRev = rev;
            _lastRelayedJson = json;
            RequestSerialization();
        }
    }
}
