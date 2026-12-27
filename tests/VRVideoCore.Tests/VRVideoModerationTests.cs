using System;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;
using VRVideo;
using Xunit;

namespace VRVideoCore.Tests
{
    public class VRVideoModerationTests
    {
        private static readonly string[] ModerationScriptNames = new string[]
        {
            "VRVideoModerationManager.cs",
            "VRVideoModerationWarningAnimator.cs",
            "VRVideoModerationConsoleView.cs",
            "VRVideoStaffWristbandTracker.cs",
            "VRVideoModerationActionButton.cs"
        };

        [Fact]
        public void ModerationScriptsArePureAsciiAndUdonSharpSafe()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string modDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Moderation");
            string setupWinPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Editor", "VRVideoSetupWindow.cs");

            foreach (string scriptName in ModerationScriptNames)
            {
                string path = Path.Combine(modDir, scriptName);
                Assert.True(File.Exists(path), "Missing ported moderation script: " + path);
                Assert.True(File.Exists(path + ".meta"), "Missing .meta file: " + path + ".meta");

                byte[] rawBytes = File.ReadAllBytes(path);
                foreach (byte b in rawBytes)
                {
                    Assert.True(b <= 127, scriptName + " contains non-ASCII byte: " + b);
                }

                string src = File.ReadAllText(path);
                Assert.Contains("namespace VRVideo", src);
                Assert.DoesNotContain("FurWorld.Runtime", src);
                Assert.DoesNotContain("ResortModerationManager", src);
                Assert.DoesNotContain("PickupRespawnManager", src);
                Assert.DoesNotContain("ArenaEventHostController", src);

                Assert.False(Regex.IsMatch(src, @"\bforeach\s*\("), scriptName + " must not use foreach (Zero-GC UdonSharp)");
                Assert.False(Regex.IsMatch(src, @"\bSystem\.Linq\b"), scriptName + " must not use LINQ");
                Assert.False(Regex.IsMatch(src, @"\bList\s*<"), scriptName + " must not use List<T>");
                Assert.False(Regex.IsMatch(src, @"\bToLowerInvariant\b"), scriptName + " must not use ToLowerInvariant");
                Assert.False(Regex.IsMatch(src, @"\bStringComparison\."), scriptName + " must not use StringComparison");
                Assert.False(Regex.IsMatch(src, @"\bArray\.Resize\b"), scriptName + " must not use Array.Resize");
                Assert.False(Regex.IsMatch(src, @"\bout\s+_\b"), scriptName + " must not use out _ discards");
                Assert.False(Regex.IsMatch(src, @"(?<![A-Za-z0-9_])Shader\.PropertyToID\("), scriptName + " must not use Shader.PropertyToID");
            }

            byte[] setupBytes = File.ReadAllBytes(setupWinPath);
            foreach (byte b in setupBytes)
            {
                Assert.True(b <= 127, "VRVideoSetupWindow.cs contains non-ASCII byte: " + b);
            }
        }

        [Fact]
        public void ModerationAssetsAndUniqueMetaGuidsExist()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string pkgRoot = Path.Combine(repoRoot, "packages", "com.vrvideo.player");
            string modDir = Path.Combine(pkgRoot, "Runtime", "Moderation");

            string[] requiredAssets = new string[]
            {
                Path.Combine(modDir, "Models", "PROP_Mod_ComicHammers.fbx"),
                Path.Combine(modDir, "Models", "PROP_Mod_ComicHammers.fbx.meta"),
                Path.Combine(modDir, "Audio", "SFX_Mod_BonkWarn.wav"),
                Path.Combine(modDir, "Audio", "SFX_Mod_BonkWarn.wav.meta"),
                Path.Combine(modDir, "Audio", "SFX_Mod_BanThreat.wav"),
                Path.Combine(modDir, "Audio", "SFX_Mod_BanThreat.wav.meta")
            };

            foreach (string assetPath in requiredAssets)
            {
                Assert.True(File.Exists(assetPath), "Missing moderation asset: " + assetPath);
                Assert.True(new FileInfo(assetPath).Length > 0, "Empty moderation asset: " + assetPath);
            }

            var seenGuids = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            foreach (string metaPath in Directory.GetFiles(pkgRoot, "*.meta", SearchOption.AllDirectories))
            {
                string text = File.ReadAllText(metaPath);
                Match m = Regex.Match(text, @"(?m)^guid:\s*([0-9a-fA-F]{32})\s*$");
                Assert.True(m.Success, "Missing 32-hex GUID in " + metaPath);
                string guid = m.Groups[1].Value.ToLowerInvariant();
                Assert.False(seenGuids.ContainsKey(guid), "Duplicate GUID " + guid + " in " + metaPath);
                seenGuids[guid] = metaPath;
            }
        }

        [Fact]
        public void ModerationManagerPreservesAll27ActionCodesAndSecurityUpgrades()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string mgrPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Moderation", "VRVideoModerationManager.cs");
            string src = File.ReadAllText(mgrPath);

            Assert.Contains("[UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]", src);

            // All action constants preserved
            string[] requiredConstants = new string[]
            {
                "public const int ACTION_PAGE_PREV = 1;",
                "public const int ACTION_PAGE_NEXT = 2;",
                "public const int ACTION_SELECT_ROW = 3;",
                "public const int ACTION_SELECT_PREV_PLAYER = 4;",
                "public const int ACTION_SELECT_NEXT_PLAYER = 5;",
                "public const int ACTION_TOGGLE_SPAWN_PROTECTION = 10;",
                "public const int ACTION_APPROVE_SELECTED = 11;",
                "public const int ACTION_APPROVE_ALL_WAITING = 12;",
                "public const int ACTION_RETURN_SELECTED_TO_SPAWN = 13;",
                "public const int ACTION_PROMOTE_OR_REVOKE_SELECTED = 20;",
                "public const int ACTION_PIN_DIGIT = 21;",
                "public const int ACTION_PIN_CLEAR = 22;",
                "public const int ACTION_PIN_UNLOCK_STAFF = 23;",
                "public const int ACTION_PIN_SET = 24;",
                "public const int ACTION_PIN_CLEAR_SAVED = 25;",
                "public const int ACTION_PIN_INCREMENT_SLOT = 26;",
                "public const int ACTION_TOGGLE_BOOTH_STAFF_ONLY = 30;",
                "public const int ACTION_TOGGLE_PENS_LOCK = 40;",
                "public const int ACTION_TOGGLE_PICKUPS_LOCK = 41;",
                "public const int ACTION_GLOBAL_RESET_PICKUPS = 42;",
                "public const int ACTION_TOGGLE_CROWD_DUCKING = 43;",
                "public const int ACTION_CYCLE_BROADCAST = 44;",
                "public const int ACTION_SEND_BROADCAST = 45;",
                "public const int ACTION_TRIGGER_PANIC_LOCKDOWN = 46;",
                "public const int ACTION_RELEASE_PANIC_LOCKDOWN = 47;",
                "public const int ACTION_SUMMON_CLIPBOARD = 48;",
                "public const int ACTION_TOGGLE_CLIPBOARD = 49;",
                "public const int ACTION_WARN_BONK = 50;",
                "public const int ACTION_WARN_BAN_THREAT = 51;",
                "public const int ACTION_STOW_CLIPBOARD = 52;"
            };
            foreach (string c in requiredConstants)
            {
                Assert.Contains(c, src);
            }

            // Upgrade 1: Optional scalable BoxCollider trigger bounds with Vector3 fallback
            Assert.Contains("public BoxCollider spawnSafeZoneBox;", src);
            Assert.Contains("public BoxCollider controlBoothBox;", src);
            Assert.Contains("box.transform.InverseTransformPoint(worldPos)", src);
            Assert.Contains("IsPointInsideBounds(worldPos, controlBoothBoundsMin, controlBoothBoundsMax)", src);
            Assert.Contains("IsPointInsideBounds(worldPos, spawnSafeBoundsMin, spawnSafeBoundsMax)", src);

            // Upgrade 2: OnOwnershipRequest strictly rejects non-staff
            Assert.Matches(
                @"public override bool OnOwnershipRequest\(VRCPlayerApi requestingPlayer, VRCPlayerApi requestedOwner\)\s*\{\s*return IsPlayerStaff\(requestingPlayer\);\s*\}",
                src);

            // Upgrade 3: masterFallbackAllowed, allowLocalPinUnlock & 5-attempt 60s PIN lockout
            Assert.Contains("public bool masterFallbackAllowed = true;", src);
            Assert.Contains("public bool allowLocalPinUnlock = true;", src);
            Assert.Contains("public const int MAX_FAILED_PIN_ATTEMPTS = 5;", src);
            Assert.Contains("public const float PIN_LOCKOUT_SECONDS = 60.0f;", src);
            Assert.Contains("GetEffectiveMasterFallbackAllowed()", src);
            Assert.Contains("GetEffectiveAllowLocalPinUnlock()", src);
            Assert.Contains("_pinLockoutUntilTime = Time.time + PIN_LOCKOUT_SECONDS;", src);

            // Upgrade 4: VRVideoPlayerCore integration + Kill-Switch Lockdown
            string[] coreIntegrationSnippets = new string[]
            {
                "public VRVideoPlayerCore vrVideoCore;",
                "public GameObject[] lockdownDisableObjects;",
                "public GameObject[] lockdownEnableObjects;",
                "public AudioSource[] muteAudioSources;",
                "public bool coreCachedControlBoothUnlocked = true;",
                "public bool coreCachedLocalIsStaff = false;",
                "public void OnVRVideoModerationConfigUpdated()",
                "public void OnVRVideoRoomModerationUpdated()",
                "public void OnVRVideoRoomBroadcastReceived()",
                "public void OnVRVideoLobbyShutdown()",
                "vrVideoCore.IsRemoteLeadStaff(",
                "vrVideoCore.IsRemoteStaff(",
                "vrVideoCore.IsRemoteVipAutoApprove(",
                "vrVideoCore.IsRemoteUserBlocked(",
                "vrVideoCore.GetEffectiveSpawnProtectionDefault(",
                "vrVideoCore.GetEffectiveControlBoothStaffOnly(",
                "vrVideoCore.GetEffectiveMasterFallbackAllowed(",
                "vrVideoCore.GetEffectiveAllowLocalPinUnlock(",
                "vrVideoCore.GetVerifiedRoomPanicLockdownOverride()",
                "vrVideoCore.GetVerifiedRoomBroadcastSeq()",
                "vrVideoCore.GetVerifiedRoomBroadcastText()",
                "vrVideoCore.IsLobbyShutdownActive()",
                "vrVideoCore.GetLobbyShutdownReason()",
                "CREATOR LOCKDOWN"
            };
            foreach (string s in coreIntegrationSnippets)
            {
                Assert.Contains(s, src);
            }
        }

        [Fact]
        public void SupportingModerationScriptsPreserveKeyArchitectureInvariants()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string modDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Moderation");

            string animSrc = File.ReadAllText(Path.Combine(modDir, "VRVideoModerationWarningAnimator.cs"));
            Assert.Contains("[UdonBehaviourSyncMode(BehaviourSyncMode.None)]", animSrc);
            Assert.Contains("public float tier1Duration = 8.8f;", animSrc);
            Assert.Contains("public float tier2Duration = 9.5f;", animSrc);
            Assert.Contains("new MaterialPropertyBlock()", animSrc);
            Assert.Contains("warningRigRoot.SetActive(false)", animSrc);
            Assert.Contains("_VRV_ColorA", animSrc);

            string wristSrc = File.ReadAllText(Path.Combine(modDir, "VRVideoStaffWristbandTracker.cs"));
            Assert.Contains("[UdonBehaviourSyncMode(BehaviourSyncMode.None)]", wristSrc);
            Assert.Contains("private void LateUpdate()", wristSrc);
            Assert.Contains("public override void PostLateUpdate()", wristSrc);
            Assert.Contains("public override void OnAvatarChanged(VRCPlayerApi player)", wristSrc);
            Assert.Contains("Vector3.Lerp(handPos, armPos, 0.22f)", wristSrc);
            Assert.Contains("public KeyCode desktopToggleKey = KeyCode.M;", wristSrc);
            Assert.Contains("_nextHotkeyTime = Time.time + 0.35f;", wristSrc);
            Assert.Contains("if (!_isStaffActive)", wristSrc);
            Assert.Contains("public void OnWristbandButtonPressed()", wristSrc);
            Assert.Contains("private void UpdateWristInteractGate(", wristSrc);
            Assert.Contains("public bool requireDoubleTapInVr = true;", wristSrc);

            string viewSrc = File.ReadAllText(Path.Combine(modDir, "VRVideoModerationConsoleView.cs"));
            Assert.Contains("[UdonBehaviourSyncMode(BehaviourSyncMode.None)]", viewSrc);
            Assert.Contains("public void ApplyViewState(", viewSrc);
            Assert.Contains("staffOnlyControlsRoot.SetActive(isLocalStaff);", viewSrc);
            Assert.Contains("guestPinPanelRoot.SetActive(showPinPanel);", viewSrc);
            Assert.Contains("new MaterialPropertyBlock()", viewSrc);

            string btnSrc = File.ReadAllText(Path.Combine(modDir, "VRVideoModerationActionButton.cs"));
            Assert.Contains("[UdonBehaviourSyncMode(BehaviourSyncMode.None)]", btnSrc);
            Assert.Contains("manager.HandleButtonAction(actionCode, actionArg);", btnSrc);
            Assert.Contains("public void OnUiButtonClicked()", btnSrc);
        }

        [Fact]
        public void SetupWindowIncludesAllSixModerationPrefabsAndOneClickAutoAttach()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string setupWinPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Editor", "VRVideoSetupWindow.cs");
            string src = File.ReadAllText(setupWinPath);

            string[] requiredPrefabs = new string[]
            {
                "VRVideo_Moderation_Core",
                "VRVideo_ModConsole_CheckInDesk",
                "VRVideo_ModConsole_ControlBooth",
                "VRVideo_Mod_HandheldAndWristband",
                "VRVideo_Mod_ComicWarningRig",
                "VRVideo_Mod_StaffBarrier_And_Banner"
            };
            foreach (string prefabName in requiredPrefabs)
            {
                Assert.Contains("SaveStandaloneAddonPrefab(\"" + prefabName + "\"", src);
            }

            string[] requiredMethodsAndContracts = new string[]
            {
                "public static GameObject CreateModerationCorePrefabObject(",
                "public static GameObject CreateModConsoleCheckInDeskPrefabObject(",
                "public static GameObject CreateModConsoleControlBoothPrefabObject(",
                "public static GameObject CreateModHandheldAndWristbandPrefabObject(",
                "public static GameObject CreateModComicWarningRigPrefabObject(",
                "public static GameObject CreateModStaffBarrierAndBannerPrefabObject(",
                "public static VRVideoModerationManager EnsureSceneModerationManager(",
                "public static void AttachModerationManagerToCore(",
                "public static void CollectControlBoothLockoutTargets(",
                "public static void AutoWireSceneModerationSubsystems(",
                "core.moderationManager = modMgr;",
                "modMgr.vrVideoCore = core;",
                "core.creatorEventListeners = eventListeners.ToArray();",
                "\"ControlPanelCanvas\"",
                "FindObjectsOfType<VRVideoVenueThemeDriver>(true)",
                "PROP_Mod_ComicHammers.fbx",
                "SFX_Mod_BonkWarn.wav",
                "SFX_Mod_BanThreat.wav",
                "new Vector3(0.0f, 0.25f, -0.42f)",
                "new Vector3(0.0f, 0.32f, -0.56f)",
                "Quaternion.Euler(90.0f, 0.0f, 0.0f)",
                "SpawnSafeZone_Box",
                "ControlBooth_Box",
                "CHECK-IN REQUIRED\\nPLEASE WAIT FOR STAFF",
                "\"Sign_OpaqueDivider\"",
                "\"Sign_TMP\" + suffix",
                "\"_Back\"",
                "EnsureWorldTextSingleSidedMaterial",
                "CullMode.Back"
            };
            foreach (string item in requiredMethodsAndContracts)
            {
                Assert.Contains(item, src);
            }

            // Personal handheld clipboard must NOT attach VRCObjectSync
            Assert.DoesNotContain("AddComponent<VRCObjectSync>", src);
        }

        [Fact]
        public void BarrierSignageHasOpaqueDividerAndSingleSidedDepthTestedShader()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string pkgDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player");

            // 1. Custom Quest/PC/iOS-safe single-sided depth-tested SDF shader (immune to VRChat Overlay HUD unity_GUIZTestMode = Always)
            string shaderPath = Path.Combine(pkgDir, "Runtime", "Shaders", "VRVideoWorldTextSDF.shader");
            Assert.True(File.Exists(shaderPath), "Missing VRVideoWorldTextSDF.shader");
            Assert.True(File.Exists(shaderPath + ".meta"), "Missing VRVideoWorldTextSDF.shader.meta");
            string shaderSrc = File.ReadAllText(shaderPath);
            string shaderCodeNoComments = Regex.Replace(shaderSrc, @"//[^\r\n]*", string.Empty);
            Assert.False(Regex.IsMatch(shaderSrc, @"[^\x00-\x7F]"), "VRVideoWorldTextSDF.shader must stay pure ASCII");
            Assert.Contains("Shader \"VRVideo/WorldTextSDF\"", shaderCodeNoComments);
            Assert.Contains("ZTest LEqual", shaderCodeNoComments);
            Assert.DoesNotContain("unity_GUIZTestMode", shaderCodeNoComments);
            Assert.Contains("_CullMode", shaderCodeNoComments);
            Assert.Contains("Cull [_CullMode]", shaderCodeNoComments);
            Assert.Contains("UNITY_VERTEX_OUTPUT_STEREO", shaderCodeNoComments);
            Assert.Contains("UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX", shaderCodeNoComments);

            // 2. Shared single-sided world text material uses VRVideoWorldTextSDF with CullMode.Back (2)
            string matPath = Path.Combine(pkgDir, "Runtime", "Prefabs", "Assets", "VRV_Mat_WorldText_SingleSided.mat");
            Assert.True(File.Exists(matPath), "Missing VRV_Mat_WorldText_SingleSided.mat");
            Assert.True(File.Exists(matPath + ".meta"), "Missing VRV_Mat_WorldText_SingleSided.mat.meta");
            string matSrc = File.ReadAllText(matPath);
            Assert.Contains("_CullMode: 2", matSrc);

            Match matGuidMatch = Regex.Match(File.ReadAllText(matPath + ".meta"), @"(?m)^guid:\s*([0-9a-fA-F]{32})\s*$");
            Assert.True(matGuidMatch.Success, "Missing GUID in VRV_Mat_WorldText_SingleSided.mat.meta");
            string singleSidedMatGuid = matGuidMatch.Groups[1].Value;

            // 3. VRVideo_Mod_StaffBarrier_And_Banner.prefab embeds opaque Sign_OpaqueDivider on both doors and binds the single-sided material
            string barrierPrefabPath = Path.Combine(pkgDir, "Runtime", "Prefabs", "VRVideo_Mod_StaffBarrier_And_Banner.prefab");
            Assert.True(File.Exists(barrierPrefabPath), "Missing VRVideo_Mod_StaffBarrier_And_Banner.prefab");
            string prefabSrc = File.ReadAllText(barrierPrefabPath);
            Assert.Equal(2, Regex.Matches(prefabSrc, @"m_Name:\s*Sign_OpaqueDivider\b").Count);
            Assert.True(Regex.Matches(prefabSrc, Regex.Escape(singleSidedMatGuid)).Count >= 8,
                "Expected Sign_TMP, Sign_TMP_Back (x2 barriers) and ModBanner_TMP to reference VRV_Mat_WorldText_SingleSided.mat");
        }

        [Fact]
        public void ModerationHashAndThreeTierPolicyRulesEnforceIsolation()
        {
            // Master fallback policy resolution when remote config sets false
            Assert.False(VRVideoRules.ResolveEffectivePolicyBool(
                VRVideoRules.MOD_TOGGLE_INHERIT,
                true,
                false,
                true));

            // Room override beats config default when PIN-verified
            Assert.True(VRVideoRules.ResolveEffectivePolicyBool(
                VRVideoRules.MOD_TOGGLE_ON,
                true,
                false,
                false));

            // Identity hash normalization is trim + case-insensitive and salt-isolated
            string h1 = VRVideoRules.ComputeModerationIdentityHash("HostUser", "saltA");
            string h2 = VRVideoRules.ComputeModerationIdentityHash("  hostuser  ", "saltA");
            string h3 = VRVideoRules.ComputeModerationIdentityHash("HostUser", "saltB");
            Assert.Equal(16, h1.Length);
            Assert.Equal(h1, h2);
            Assert.NotEqual(h1, h3);
        }

        [Fact]
        public void V2220StaffWristbandOverhaulAndModerationManagerContracts()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string modDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Moderation");
            string wristSrc = File.ReadAllText(Path.Combine(modDir, "VRVideoStaffWristbandTracker.cs"));
            string mgrSrc = File.ReadAllText(Path.Combine(modDir, "VRVideoModerationManager.cs"));

            // Ergonomic asymmetric wrist scaling, axial offset, eye-height floor, fit presets, role & live branding
            foreach (string snippet in new string[]
            {
                "Vector3.Lerp(handPos, armPos, 0.22f)",
                "public float cuffAxialOffset = 0.02f;",
                "public float cuffCircumferenceMultiplier = 1.15f;",
                "public Renderer[] logoBadgeRenderers;",
                "public Renderer[] brandAccentRenderers;",
                "private void ApplyTargetWristScale(float radialScale, float axialScale)",
                "localPlayer.GetAvatarEyeHeightAsMeters()",
                "(eyeHeight / 1.55f) * 0.90f",
                "public void CycleWristbandFitSize()",
                "public string GetWristbandFitLabel()",
                "public void SetStaffRoleLabel(string roleLabel)",
                "public void ApplyBrandTheme(Texture atlasTex, int layout, Color colA, Color colB)"
            })
            {
                Assert.Contains(snippet, wristSrc);
            }

            // ModerationManager wristband fit action & Lead vs Staff role propagation
            foreach (string snippet in new string[]
            {
                "public const int ACTION_CYCLE_WRISTBAND_FIT = 53;",
                "actionCode == ACTION_CYCLE_WRISTBAND_FIT",
                "public void CycleStaffWristbandFit()",
                "staffWristband.CycleWristbandFitSize();",
                "staffWristband.GetWristbandFitLabel()",
                "staffWristband.SetStaffRoleLabel(_cachedLocalIsLeadStaff ? \"LEAD\" : \"STAFF\");"
            })
            {
                Assert.Contains(snippet, mgrSrc);
            }
        }

        [Fact]
        public void V2220BakedWristbandPrefabFixesTruncationCuffGeometryLogoAndFitButton()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string pkgDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player");
            string setupWinSrc = File.ReadAllText(Path.Combine(pkgDir, "Editor", "VRVideoSetupWindow.cs"));
            string prefabPath = Path.Combine(pkgDir, "Runtime", "Prefabs", "VRVideo_Mod_HandheldAndWristband.prefab");

            Assert.True(File.Exists(prefabPath), "Missing VRVideo_Mod_HandheldAndWristband.prefab");
            string yaml = File.ReadAllText(prefabPath);

            // 1. SetupWindow ergonomics, sculpted Blender cuff & zero-truncation contracts
            Assert.Contains("\"VRV_Mod_StaffWristband\"", setupWinSrc);
            Assert.Contains("badgeModTmp.margin = Vector4.zero;", setupWinSrc);
            Assert.Contains("TextOverflowModes.Overflow", setupWinSrc);
            Assert.Contains("VRVideoModerationManager.ACTION_CYCLE_WRISTBAND_FIT", setupWinSrc);
            Assert.Contains("tracker.logoBadgeRenderers =", setupWinSrc);
            Assert.Contains("tracker.brandAccentRenderers =", setupWinSrc);

            // 2. Smooth 24-segment sculpted Blender FBX ergonomic cuff baked into prefab
            string wristFbx = Path.Combine(pkgDir, "Runtime", "Prefabs", "Models", "VRV_Mod_StaffWristband.fbx");
            Assert.True(File.Exists(wristFbx), "Missing VRV_Mod_StaffWristband.fbx");
            Assert.True(File.Exists(wristFbx + ".meta"), "Missing VRV_Mod_StaffWristband.fbx.meta");
            Assert.Contains("m_Name: VRV_Mod_StaffWristband", yaml);
            Assert.Contains("m_Name: Wristband_CuffBody", yaml);
            Assert.Contains("m_Name: WristAccent_Rings", yaml);

            // 3. Group Logo micro-plate & Clipboard Wrist Fit button (actionCode 53)
            Assert.Contains("m_Name: Badge_GroupLogo", yaml);
            Assert.Contains("m_Name: ClipBtn_WristFit", yaml);
            Assert.Contains("actionCode: 53", yaml);

            // 4. Inspect the exact Badge_MOD_TMP TextMeshPro YAML block (eliminates "M..." truncation!)
            string[] docs = Regex.Split(yaml, @"(?m)^--- !u!");
            string badgeGoFileId = null;
            foreach (string doc in docs)
            {
                if (doc.StartsWith("1 &") && Regex.IsMatch(doc, @"(?m)^\s*m_Name:\s*Badge_MOD_TMP\s*$"))
                {
                    Match idMatch = Regex.Match(doc, @"^1 &(\d+)");
                    if (idMatch.Success)
                    {
                        badgeGoFileId = idMatch.Groups[1].Value;
                        break;
                    }
                }
            }
            Assert.False(string.IsNullOrEmpty(badgeGoFileId), "Could not locate Badge_MOD_TMP GameObject in baked Wristband prefab");

            string tmpBlock = null;
            foreach (string doc in docs)
            {
                if (doc.StartsWith("114 &") &&
                    doc.Contains("m_GameObject: {fileID: " + badgeGoFileId + "}") &&
                    doc.Contains("m_fontSizeMin:"))
                {
                    tmpBlock = doc;
                    break;
                }
            }
            Assert.False(string.IsNullOrEmpty(tmpBlock), "Could not locate Badge_MOD_TMP TextMeshPro component for fileID " + badgeGoFileId);

            Match minSizeMatch = Regex.Match(tmpBlock, @"m_fontSizeMin:\s*([0-9.]+)");
            Assert.True(minSizeMatch.Success, "Missing m_fontSizeMin on Badge_MOD_TMP");
            double fontSizeMin = double.Parse(minSizeMatch.Groups[1].Value, System.Globalization.CultureInfo.InvariantCulture);
            Assert.True(fontSizeMin <= 0.015, "Expected Badge_MOD_TMP m_fontSizeMin <= 0.015, got " + fontSizeMin);

            Assert.Contains("m_enableAutoSizing: 1", tmpBlock);
            Assert.Contains("m_overflowMode: 0", tmpBlock);
            Assert.Contains("m_margin: {x: 0, y: 0, z: 0, w: 0}", tmpBlock);
        }
    }
}
