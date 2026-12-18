using System;
using System.IO;
using System.Text.Json;
using System.Text.RegularExpressions;
using VRVideo;
using Xunit;

namespace VRVideoCore.Tests
{
    public class VRVideoMaintenanceTests
    {
        [Fact]
        public void ModifiedRuntimeScriptsArePureAsciiAndUdonSharpSafe()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string pkgRuntime = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime");

            string[] paths = new string[]
            {
                Path.Combine(pkgRuntime, "Core", "VRVideoRemoteClient.cs"),
                Path.Combine(pkgRuntime, "Core", "VRVideoPlayerCore.cs"),
                Path.Combine(pkgRuntime, "UI", "VRVideoUIController.cs"),
                Path.Combine(repoRoot, "tests", "VRVideoCore.Tests", "VRVideoMaintenanceTests.cs")
            };

            foreach (string path in paths)
            {
                Assert.True(File.Exists(path), "Missing file: " + path);
                string src = File.ReadAllText(path);
                Assert.False(Regex.IsMatch(src, @"[^\x00-\x7F]"), path + " must remain pure ASCII");
            }

            for (int i = 0; i < 3; i++)
            {
                string src = File.ReadAllText(paths[i]);
                Assert.False(Regex.IsMatch(src, @"\bSystem\.Linq\b"), paths[i] + " must not use LINQ");
                Assert.False(Regex.IsMatch(src, @"\bList\s*<"), paths[i] + " must not use List<T>");
                Assert.False(Regex.IsMatch(src, @"\bDictionary\s*<"), paths[i] + " must not use Dictionary<K,V>");
                Assert.False(Regex.IsMatch(src, @"\bArray\.Resize\b"), paths[i] + " must not use Array.Resize");
                Assert.False(Regex.IsMatch(src, @"\bToLowerInvariant\b"), paths[i] + " must not use ToLowerInvariant");
                Assert.False(Regex.IsMatch(src, @"\bStringComparison\."), paths[i] + " must not use StringComparison");
                Assert.False(Regex.IsMatch(src, @"\bout\s+_\b"), paths[i] + " must not use out _ discards");
                Assert.False(Regex.IsMatch(src, @"(?<![A-Za-z0-9_])Shader\.PropertyToID\("), paths[i] + " must not use Shader.PropertyToID");
            }
        }

        [Fact]
        public void RemoteClientParsesConfigAndRoomStateMaintenanceAndNotifiesCore()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string remotePath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoRemoteClient.cs");
            string remoteSrc = File.ReadAllText(remotePath);

            Assert.Contains("[HideInInspector] public bool remoteMaintenanceActive = false;", remoteSrc);
            Assert.Contains("[HideInInspector] public string remoteMaintenanceMessage = \"\";", remoteSrc);

            // ParseConfigJson contract: parses maintenance.{active, message}, resets when absent, notifies core.OnRemoteMaintenanceUpdated()
            int cfgStart = remoteSrc.IndexOf("private void ParseConfigJson(string json)", StringComparison.Ordinal);
            int cfgEnd = remoteSrc.IndexOf("private void ParseCatalogJson(string json)", cfgStart, StringComparison.Ordinal);
            Assert.True(cfgStart >= 0 && cfgEnd > cfgStart);
            string cfgBody = remoteSrc.Substring(cfgStart, cfgEnd - cfgStart);

            Assert.Contains("root.TryGetValue(\"maintenance\", out maintToken)", cfgBody);
            Assert.Contains("ReadBool(maint, \"active\", false)", cfgBody);
            Assert.Contains("VRVideoRules.TrimSyncedTitle(ReadString(maint, \"message\", \"\"), 240)", cfgBody);
            Assert.Contains("remoteMaintenanceActive = nextMaintActive;", cfgBody);
            Assert.Contains("remoteMaintenanceMessage = nextMaintMsg;", cfgBody);
            Assert.Contains("core.OnRemoteMaintenanceUpdated();", cfgBody);

            // ParseRoomStateJson contract: parses top-level maintenanceActive & maintenanceMessage, resets when absent, notifies core.OnRemoteMaintenanceUpdated()
            int stateStart = remoteSrc.IndexOf("private void ParseRoomStateJson(string json, int fallbackRoomId)", StringComparison.Ordinal);
            int stateEnd = remoteSrc.IndexOf("private void ParseSubtitlesJson(", stateStart, StringComparison.Ordinal);
            Assert.True(stateStart >= 0 && stateEnd > stateStart);
            string stateBody = remoteSrc.Substring(stateStart, stateEnd - stateStart);

            Assert.Contains("ReadBool(root, \"maintenanceActive\", false)", stateBody);
            Assert.Contains("VRVideoRules.TrimSyncedTitle(ReadString(root, \"maintenanceMessage\", \"\"), 240)", stateBody);
            Assert.Contains("remoteMaintenanceActive = nextMaintActive;", stateBody);
            Assert.Contains("remoteMaintenanceMessage = nextMaintMsg;", stateBody);
            Assert.Contains("if (prevMaintActive && !nextMaintActive)", stateBody);
            Assert.Contains("FetchConfig();", stateBody);
            Assert.Contains("core.OnRemoteMaintenanceUpdated();", stateBody);
        }

        [Fact]
        public void PlayerCoreSyncsMaintenanceNonDisruptivelyAndEmitsCreatorEvent()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string corePath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Core", "VRVideoPlayerCore.cs");
            string coreSrc = File.ReadAllText(corePath);

            Assert.Contains("[UdonSynced] private bool _syncedMaintenanceActive = false;", coreSrc);
            Assert.Contains("[UdonSynced] private string _syncedMaintenanceMessage = \"\";", coreSrc);
            Assert.Contains("public bool IsMaintenanceActive()", coreSrc);
            Assert.Contains("public string GetMaintenanceMessage()", coreSrc);
            Assert.Contains("public void OnRemoteMaintenanceUpdated()", coreSrc);
            Assert.Contains("NotifyCreatorEvent(\"OnVRVideoMaintenanceChanged\")", coreSrc);
            Assert.Contains("VRVideoRules.TrimSyncedTitle(_syncedMaintenanceMessage, 240)", coreSrc);

            int maintStart = coreSrc.IndexOf("public void OnRemoteMaintenanceUpdated()", StringComparison.Ordinal);
            int maintEnd = coreSrc.IndexOf("public void HandleRemoteCatalogUpdated()", maintStart, StringComparison.Ordinal);
            Assert.True(maintStart >= 0 && maintEnd > maintStart);
            string maintBody = coreSrc.Substring(maintStart, maintEnd - maintStart);

            Assert.Contains("Networking.IsOwner(gameObject)", maintBody);
            Assert.Contains("RequestCompactSerialization();", maintBody);
            Assert.Contains("EvaluateMaintenanceChangedEvent();", maintBody);
            Assert.Contains("NotifyUiStateChanged();", maintBody);

            // Must NOT stop playback or lock controls during maintenance
            Assert.DoesNotContain("StopAllBackends", maintBody);
            Assert.DoesNotContain("StopPlayback", maintBody);
            Assert.DoesNotContain("Pause", maintBody);

            int canCtrlStart = coreSrc.IndexOf("public bool CanLocalPlayerControl()", StringComparison.Ordinal);
            int canCtrlEnd = coreSrc.IndexOf("public bool CanLocalPlayerModerate()", canCtrlStart, StringComparison.Ordinal);
            Assert.True(canCtrlStart >= 0 && canCtrlEnd > canCtrlStart);
            string canCtrlBody = coreSrc.Substring(canCtrlStart, canCtrlEnd - canCtrlStart);
            Assert.DoesNotContain("Maintenance", canCtrlBody);

            // OnDeserialization syncs non-owner local mirror & emits creator event
            int deserStart = coreSrc.IndexOf("public override void OnDeserialization()", StringComparison.Ordinal);
            int deserEnd = coreSrc.IndexOf("public override void OnPlayerJoined(", deserStart, StringComparison.Ordinal);
            Assert.True(deserStart >= 0 && deserEnd > deserStart);
            string deserBody = coreSrc.Substring(deserStart, deserEnd - deserStart);
            Assert.Contains("_localMaintenanceActive = _syncedMaintenanceActive;", deserBody);
            Assert.Contains("EvaluateMaintenanceChangedEvent();", deserBody);
        }

        [Fact]
        public void UIControllerRefreshNoticeDisplaysMaintenanceBannerAndRecoversCleanly()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string uiPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "UI", "VRVideoUIController.cs");
            string uiSrc = File.ReadAllText(uiPath);

            int refreshStart = uiSrc.IndexOf("private void RefreshNotice()", StringComparison.Ordinal);
            int refreshEnd = uiSrc.IndexOf("private void RefreshTimeAndSeek()", refreshStart, StringComparison.Ordinal);
            Assert.True(refreshStart >= 0 && refreshEnd > refreshStart);
            string refreshBody = uiSrc.Substring(refreshStart, refreshEnd - refreshStart);

            Assert.Contains("if (core != null && core.IsMaintenanceActive())", refreshBody);
            Assert.Contains("core.GetMaintenanceMessage()", refreshBody);
            Assert.Contains("noticeText.text = \"[MAINTENANCE] \" + maintMsg;", refreshBody);
            Assert.Contains("noticeText.text = remoteClient.remoteNotice;", refreshBody);

            int maintIdx = refreshBody.IndexOf("core.IsMaintenanceActive()", StringComparison.Ordinal);
            int normalIdx = refreshBody.IndexOf("remoteClient.remoteNotice", StringComparison.Ordinal);
            Assert.True(maintIdx >= 0 && normalIdx > maintIdx, "Maintenance notice must take priority over remoteNotice");
        }

        [Fact]
        public void ConfigAndStateJsonParsingBehaviorMatchesProtocolV1AndResetsWhenAbsent()
        {
            var sim = new MaintenancePipelineHarness();

            // 1. config.json enables maintenance with multiline + >240 char message -> normalized & clamped to 240
            string longMsg = "  Server\nupdate\t" + new string('X', 260) + "  ";
            string cfgWithMaint = JsonSerializer.Serialize(new
            {
                protocolVersion = 1,
                notice = "Server update in progress",
                maintenance = new
                {
                    active = true,
                    message = longMsg
                }
            });
            sim.SimulateParseConfigJson(cfgWithMaint);

            Assert.True(sim.RemoteMaintenanceActive);
            Assert.Equal(240, sim.RemoteMaintenanceMessage.Length);
            Assert.DoesNotContain("\n", sim.RemoteMaintenanceMessage);
            Assert.DoesNotContain("\t", sim.RemoteMaintenanceMessage);
            Assert.True(sim.OwnerCore.IsMaintenanceActive());
            Assert.Equal(sim.RemoteMaintenanceMessage, sim.OwnerCore.GetMaintenanceMessage());
            Assert.Equal(1, sim.OwnerCore.MaintenanceEventCount);
            Assert.StartsWith("[MAINTENANCE] Server update ", sim.OwnerNoticeText);

            // 2. config.json without maintenance object resets cleanly to false / ""
            string cfgAbsent = JsonSerializer.Serialize(new
            {
                protocolVersion = 1,
                notice = "Welcome to VR-Video",
                ytdlpVersion = "2026.01.01"
            });
            sim.SimulateParseConfigJson(cfgAbsent);

            Assert.False(sim.RemoteMaintenanceActive);
            Assert.Equal("", sim.RemoteMaintenanceMessage);
            Assert.False(sim.OwnerCore.IsMaintenanceActive());
            Assert.Equal("", sim.OwnerCore.GetMaintenanceMessage());
            Assert.Equal(2, sim.OwnerCore.MaintenanceEventCount);
            Assert.Equal("Welcome to VR-Video", sim.OwnerNoticeText);

            // 3. state.json 5.5s live poll enables maintenance mid-playback without stopping playback or locking controls
            string stateStart = JsonSerializer.Serialize(new
            {
                protocolVersion = 1,
                room = 3,
                revision = 10,
                maintenanceActive = true,
                maintenanceMessage = "Backend restarting (~2 min). Playback continues.",
                items = Array.Empty<object>()
            });
            sim.SimulateParseRoomStateJson(stateStart);

            Assert.True(sim.RemoteMaintenanceActive);
            Assert.Equal("Backend restarting (~2 min). Playback continues.", sim.RemoteMaintenanceMessage);
            Assert.True(sim.OwnerCore.IsPlaying);
            Assert.True(sim.OwnerCore.CanLocalPlayerControl);
            Assert.Equal(3, sim.OwnerCore.MaintenanceEventCount);
            Assert.Equal("[MAINTENANCE] Backend restarting (~2 min). Playback continues.", sim.OwnerNoticeText);

            // 4. Repeated identical 5.5s poll does not spam OnVRVideoMaintenanceChanged
            sim.SimulateParseRoomStateJson(stateStart);
            Assert.Equal(3, sim.OwnerCore.MaintenanceEventCount);

            // 5. Non-owner receives synced state via OnDeserialization and recovers when owner clears via absent maintenanceActive
            sim.SyncOwnerToJoiner();
            Assert.True(sim.JoinerCore.IsMaintenanceActive());
            Assert.Equal("Backend restarting (~2 min). Playback continues.", sim.JoinerCore.GetMaintenanceMessage());
            Assert.Equal(1, sim.JoinerCore.MaintenanceEventCount);
            Assert.Equal("[MAINTENANCE] Backend restarting (~2 min). Playback continues.", sim.JoinerNoticeText);

            string stateCleared = JsonSerializer.Serialize(new
            {
                protocolVersion = 1,
                room = 3,
                revision = 11,
                items = Array.Empty<object>()
            });
            sim.SimulateParseRoomStateJson(stateCleared);
            Assert.True(sim.ConfigRefreshRequestedOnClear);
            Assert.False(sim.OwnerCore.IsMaintenanceActive());
            Assert.Equal("Welcome to VR-Video", sim.OwnerNoticeText);
            Assert.Equal(4, sim.OwnerCore.MaintenanceEventCount);

            sim.SyncOwnerToJoiner();
            Assert.False(sim.JoinerCore.IsMaintenanceActive());
            Assert.Equal("", sim.JoinerCore.GetMaintenanceMessage());
            Assert.Equal(2, sim.JoinerCore.MaintenanceEventCount);
            Assert.Equal("Welcome to VR-Video", sim.JoinerNoticeText);
        }

        [Fact]
        public void RefreshNoticeRecoveryCoversRemoteNoticeAndFallbackLabels()
        {
            var sim = new MaintenancePipelineHarness
            {
                FallbackHost = "relay.example.org",
                RemoteConfigLoaded = true,
                RemoteYtdlpVersion = "2026.02.01",
                RemoteNotice = ""
            };

            // Normal fallback without remoteNotice
            sim.RefreshOwnerNotice();
            Assert.Equal("Direct Player + NS8 Fallback (relay.example.org | yt-dlp 2026.02.01)", sim.OwnerNoticeText);

            // Active maintenance with empty message uses safe non-empty fallback
            sim.SimulateParseRoomStateJson("{\"protocolVersion\":1,\"room\":0,\"revision\":1,\"maintenanceActive\":true,\"maintenanceMessage\":\"\",\"items\":[]}");
            Assert.Equal("[MAINTENANCE] Scheduled maintenance in progress.", sim.OwnerNoticeText);

            // Clearing maintenance restores normal fallback label
            sim.SimulateParseRoomStateJson("{\"protocolVersion\":1,\"room\":0,\"revision\":2,\"maintenanceActive\":false,\"maintenanceMessage\":\"\",\"items\":[]}");
            Assert.Equal("Direct Player + NS8 Fallback (relay.example.org | yt-dlp 2026.02.01)", sim.OwnerNoticeText);

            // Standalone mode (no config loaded, no host)
            sim.RemoteConfigLoaded = false;
            sim.FallbackHost = "";
            sim.RefreshOwnerNotice();
            Assert.Equal("Direct Player (Standalone)", sim.OwnerNoticeText);
        }

        private sealed class CoreMirror
        {
            public bool IsOwner;
            public bool SyncedMaintenanceActive;
            public string SyncedMaintenanceMessage = "";
            public bool LocalMaintenanceActive;
            public string LocalMaintenanceMessage = "";
            public bool LastCreatorMaintenanceActive;
            public string LastCreatorMaintenanceMessage = "";
            public int MaintenanceEventCount;
            public bool IsPlaying = true;
            public bool CanLocalPlayerControl = true;

            private readonly MaintenancePipelineHarness _harness;

            public CoreMirror(MaintenancePipelineHarness harness, bool isOwner)
            {
                _harness = harness;
                IsOwner = isOwner;
            }

            public bool IsMaintenanceActive()
            {
                if (IsOwner) return SyncedMaintenanceActive;
                return LocalMaintenanceActive || SyncedMaintenanceActive;
            }

            public string GetMaintenanceMessage()
            {
                if (!IsMaintenanceActive()) return "";
                if (IsOwner)
                {
                    if (!string.IsNullOrEmpty(SyncedMaintenanceMessage)) return SyncedMaintenanceMessage;
                }
                else if (!string.IsNullOrEmpty(LocalMaintenanceMessage))
                {
                    return LocalMaintenanceMessage;
                }
                else if (!string.IsNullOrEmpty(SyncedMaintenanceMessage))
                {
                    return SyncedMaintenanceMessage;
                }
                if (_harness.RemoteMaintenanceActive && !string.IsNullOrEmpty(_harness.RemoteMaintenanceMessage))
                {
                    return _harness.RemoteMaintenanceMessage;
                }
                return "";
            }

            public void OnRemoteMaintenanceUpdated()
            {
                bool nextActive = _harness.RemoteMaintenanceActive;
                string nextMsg = nextActive ? VRVideoRules.TrimSyncedTitle(_harness.RemoteMaintenanceMessage, 240) : "";

                LocalMaintenanceActive = nextActive;
                LocalMaintenanceMessage = nextMsg;

                if (IsOwner)
                {
                    SyncedMaintenanceActive = nextActive;
                    SyncedMaintenanceMessage = nextMsg;
                }

                EvaluateMaintenanceChangedEvent();
            }

            public void OnDeserialization(bool syncedActive, string syncedMsg)
            {
                SyncedMaintenanceActive = syncedActive;
                SyncedMaintenanceMessage = syncedMsg ?? "";
                if (!IsOwner)
                {
                    LocalMaintenanceActive = SyncedMaintenanceActive;
                    LocalMaintenanceMessage = SyncedMaintenanceMessage;
                }
                EvaluateMaintenanceChangedEvent();
            }

            private void EvaluateMaintenanceChangedEvent()
            {
                bool activeNow = IsMaintenanceActive();
                string msgNow = GetMaintenanceMessage();
                if (activeNow != LastCreatorMaintenanceActive || msgNow != LastCreatorMaintenanceMessage)
                {
                    LastCreatorMaintenanceActive = activeNow;
                    LastCreatorMaintenanceMessage = msgNow;
                    MaintenanceEventCount++;
                }
            }
        }

        private sealed class MaintenancePipelineHarness
        {
            public bool RemoteConfigLoaded;
            public string RemoteNotice = "";
            public string RemoteYtdlpVersion = "";
            public string FallbackHost = "";
            public bool RemoteMaintenanceActive;
            public string RemoteMaintenanceMessage = "";
            public bool ConfigRefreshRequestedOnClear;

            public CoreMirror OwnerCore { get; }
            public CoreMirror JoinerCore { get; }
            public string OwnerNoticeText { get; private set; } = "";
            public string JoinerNoticeText { get; private set; } = "";

            public MaintenancePipelineHarness()
            {
                OwnerCore = new CoreMirror(this, true);
                JoinerCore = new CoreMirror(this, false);
            }

            public void SimulateParseConfigJson(string json)
            {
                using (JsonDocument doc = JsonDocument.Parse(json))
                {
                    JsonElement root = doc.RootElement;
                    if (root.TryGetProperty("notice", out JsonElement nEl) && nEl.ValueKind == JsonValueKind.String)
                    {
                        RemoteNotice = nEl.GetString() ?? "";
                    }
                    else
                    {
                        RemoteNotice = "";
                    }

                    if (root.TryGetProperty("ytdlpVersion", out JsonElement yEl) && yEl.ValueKind == JsonValueKind.String)
                    {
                        RemoteYtdlpVersion = yEl.GetString() ?? "";
                    }

                    bool nextActive = false;
                    string nextMsg = "";
                    if (root.TryGetProperty("maintenance", out JsonElement mEl) && mEl.ValueKind == JsonValueKind.Object)
                    {
                        if (mEl.TryGetProperty("active", out JsonElement aEl) &&
                            (aEl.ValueKind == JsonValueKind.True || aEl.ValueKind == JsonValueKind.False))
                        {
                            nextActive = aEl.GetBoolean();
                        }
                        if (nextActive && mEl.TryGetProperty("message", out JsonElement msgEl) && msgEl.ValueKind == JsonValueKind.String)
                        {
                            nextMsg = VRVideoRules.TrimSyncedTitle(msgEl.GetString() ?? "", 240);
                        }
                    }

                    RemoteMaintenanceActive = nextActive;
                    RemoteMaintenanceMessage = nextMsg;
                    RemoteConfigLoaded = true;
                    OwnerCore.OnRemoteMaintenanceUpdated();
                    RefreshOwnerNotice();
                }
            }

            public void SimulateParseRoomStateJson(string json)
            {
                using (JsonDocument doc = JsonDocument.Parse(json))
                {
                    JsonElement root = doc.RootElement;
                    bool nextActive = false;
                    if (root.TryGetProperty("maintenanceActive", out JsonElement aEl) &&
                        (aEl.ValueKind == JsonValueKind.True || aEl.ValueKind == JsonValueKind.False))
                    {
                        nextActive = aEl.GetBoolean();
                    }

                    string nextMsg = "";
                    if (nextActive && root.TryGetProperty("maintenanceMessage", out JsonElement msgEl) && msgEl.ValueKind == JsonValueKind.String)
                    {
                        nextMsg = VRVideoRules.TrimSyncedTitle(msgEl.GetString() ?? "", 240);
                    }

                    bool prevActive = RemoteMaintenanceActive;
                    RemoteMaintenanceActive = nextActive;
                    RemoteMaintenanceMessage = nextMsg;
                    if (prevActive && !nextActive)
                    {
                        ConfigRefreshRequestedOnClear = true;
                    }

                    OwnerCore.OnRemoteMaintenanceUpdated();
                    RefreshOwnerNotice();
                }
            }

            public void SyncOwnerToJoiner()
            {
                JoinerCore.OnDeserialization(OwnerCore.SyncedMaintenanceActive, OwnerCore.SyncedMaintenanceMessage);
                JoinerNoticeText = ComputeNotice(JoinerCore);
            }

            public void RefreshOwnerNotice()
            {
                OwnerNoticeText = ComputeNotice(OwnerCore);
            }

            private string ComputeNotice(CoreMirror core)
            {
                if (core != null && core.IsMaintenanceActive())
                {
                    string maintMsg = core.GetMaintenanceMessage();
                    if (string.IsNullOrEmpty(maintMsg))
                    {
                        maintMsg = "Scheduled maintenance in progress.";
                    }
                    return "[MAINTENANCE] " + maintMsg;
                }
                if (RemoteConfigLoaded && !string.IsNullOrEmpty(RemoteNotice))
                {
                    return RemoteNotice;
                }
                if (RemoteConfigLoaded)
                {
                    return "Direct Player + NS8 Fallback (" + FallbackHost + " | yt-dlp " + RemoteYtdlpVersion + ")";
                }
                if (!string.IsNullOrEmpty(FallbackHost))
                {
                    return "Direct Player (NS8 Fallback: " + FallbackHost + ")";
                }
                return "Direct Player (Standalone)";
            }
        }
    }
}
