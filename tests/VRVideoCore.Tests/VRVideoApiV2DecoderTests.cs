using System;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;
using VRVideo;
using Xunit;

namespace VRVideoCore.Tests
{
    public class VRVideoApiV2DecoderTests
    {
        private static string FindRepoRoot()
        {
            string dir = AppContext.BaseDirectory;
            for (int i = 0; i < 8 && !string.IsNullOrEmpty(dir); i++)
            {
                if (Directory.Exists(Path.Combine(dir, "packages", "com.vrvideo.player")))
                {
                    return dir;
                }
                DirectoryInfo parent = Directory.GetParent(dir);
                dir = parent != null ? parent.FullName : "";
            }
            throw new DirectoryNotFoundException("Could not locate repository root.");
        }

        private static byte[] BuildV2RgbPacket(string jsonPayload, bool isHeartbeat, int dim)
        {
            byte[] payloadBytes = isHeartbeat ? Array.Empty<byte>() : Encoding.UTF8.GetBytes(jsonPayload ?? "");
            int totalBytes = dim * dim * 3;
            byte[] rgb = new byte[totalBytes];

            // Magic "VRV2"
            rgb[0] = 0x56;
            rgb[1] = 0x52;
            rgb[2] = 0x56;
            rgb[3] = 0x32;

            // uint16 LE payloadLen
            int len = payloadBytes.Length;
            rgb[4] = (byte)(len & 0xFF);
            rgb[5] = (byte)((len >> 8) & 0xFF);

            // flags & headerVer
            rgb[6] = isHeartbeat ? (byte)VRVideoRules.V2_PNG_FLAG_HEARTBEAT : (byte)0;
            rgb[7] = (byte)VRVideoRules.V2_PNG_HEADER_VERSION;

            // uint32 LE FNV-1a-32 of payload bytes
            uint crc = VRVideoRules.ComputeFnv1a32Bytes(payloadBytes, 0, len);
            rgb[8] = (byte)(crc & 0xFFu);
            rgb[9] = (byte)((crc >> 8) & 0xFFu);
            rgb[10] = (byte)((crc >> 16) & 0xFFu);
            rgb[11] = (byte)((crc >> 24) & 0xFFu);

            if (len > 0)
            {
                Array.Copy(payloadBytes, 0, rgb, VRVideoRules.V2_PNG_HEADER_SIZE, len);
            }
            return rgb;
        }

        [Fact]
        public void ComputeFnv1a32BytesMatchesKnownVectorsAndStringHash()
        {
            Assert.Equal(2166136261u, VRVideoRules.ComputeFnv1a32Bytes(null, 0, 0));
            Assert.Equal(2166136261u, VRVideoRules.ComputeFnv1a32Bytes(Array.Empty<byte>(), 0, 0));

            byte[] hello = Encoding.UTF8.GetBytes("hello");
            uint hHello = VRVideoRules.ComputeFnv1a32Bytes(hello, 0, hello.Length);
            Assert.Equal(0x4F9F2CABu, hHello);
            Assert.Equal(VRVideoRules.ComputeFnv1a32Hex8("hello"), hHello.ToString("x8"));

            // Sub-slice with non-zero offset
            byte[] padded = Encoding.UTF8.GetBytes("XXXhelloYYY");
            Assert.Equal(hHello, VRVideoRules.ComputeFnv1a32Bytes(padded, 3, 5));

            // Multi-byte UTF-8 parity with ComputeFnv1a32Hex8 (2-byte, 3-byte, 4-byte)
            string multi = "Club \u00DCber \u20AC \u65E5\u672C\u8A9E \U0001F525\U0001F3B6";
            byte[] multiBytes = Encoding.UTF8.GetBytes(multi);
            uint hMulti = VRVideoRules.ComputeFnv1a32Bytes(multiBytes, 0, multiBytes.Length);
            Assert.Equal(VRVideoRules.ComputeFnv1a32Hex8(multi), hMulti.ToString("x8"));
        }

        [Fact]
        public void DecodeUtf8BytesHandlesOneTwoThreeAndFourByteSequencesLosslessly()
        {
            string sample = "{\"v\":2,\"lbl\":\"M\u00FCnchen \u00DF \u20AC \u3042\u65E5\u672C\u8A9E \uD55C\uAE00 \U0001F525\U0001F3B6\U0001F389\"}";
            byte[] utf8 = Encoding.UTF8.GetBytes(sample);

            char[] scratch = new char[utf8.Length];
            string decodedWithScratch = VRVideoRules.DecodeUtf8Bytes(utf8, 0, utf8.Length, scratch);
            Assert.Equal(sample, decodedWithScratch);

            string decodedWithoutScratch = VRVideoRules.DecodeUtf8Bytes(utf8, 0, utf8.Length, null);
            Assert.Equal(sample, decodedWithoutScratch);

            // Offset slice test
            byte[] wrapped = new byte[utf8.Length + 10];
            Array.Copy(utf8, 0, wrapped, 4, utf8.Length);
            Assert.Equal(sample, VRVideoRules.DecodeUtf8Bytes(wrapped, 4, utf8.Length, scratch));

            // Empty / invalid bounds return ""
            Assert.Equal("", VRVideoRules.DecodeUtf8Bytes(null, 0, 5, null));
            Assert.Equal("", VRVideoRules.DecodeUtf8Bytes(utf8, 0, 0, null));
            Assert.Equal("", VRVideoRules.DecodeUtf8Bytes(utf8, -1, 5, null));
            Assert.Equal("", VRVideoRules.DecodeUtf8Bytes(utf8, utf8.Length, 5, null));
        }

        [Fact]
        public void DecodeUtf8BytesReplacesMalformedAndOverlongSequencesSafely()
        {
            // Overlong 2-byte '/', surrogate U+D800, truncated 3-byte, lone continuation, above U+10FFFF
            byte[] bad = new byte[]
            {
                0x41,             // 'A'
                0xC0, 0xAF,       // overlong 2-byte
                0xED, 0xA0, 0x80, // UTF-16 surrogate
                0xF4, 0x90, 0x80, 0x80, // > U+10FFFF
                0x80,             // stray continuation
                0xE2, 0x82,       // truncated 3-byte
                0x42              // 'B'
            };

            string decoded = VRVideoRules.DecodeUtf8Bytes(bad, 0, bad.Length, null);
            Assert.StartsWith("A", decoded);
            Assert.EndsWith("B", decoded);
            Assert.Contains(((char)0xFFFD).ToString(), decoded);
        }

        [Fact]
        public void TryDecodeV2PngPacketDecodesHeartbeatAndCompactPayloads()
        {
            // 1. 16x16 heartbeat packet
            byte[] hbRgb = BuildV2RgbPacket("", true, VRVideoRules.V2_PNG_DIM_HEARTBEAT);
            bool isHb;
            string json;
            Assert.True(VRVideoRules.TryDecodeV2PngPacket(hbRgb, hbRgb.Length, null, out isHb, out json));
            Assert.True(isHb);
            Assert.Equal("", json);

            // 2. 64x64 compact v2 room state with multi-byte UTF-8
            string compact = "{\"v\":2,\"r\":7,\"rev\":42,\"t\":1735000000.5,\"lbl\":\"B\u00FChne \U0001F3B6\",\"q\":[{\"sl\":0,\"ti\":\"\u65E5\u672C\u8A9E Track\"}]}";
            byte[] smallRgb = BuildV2RgbPacket(compact, false, VRVideoRules.V2_PNG_DIM_SMALL);
            char[] scratch = new char[VRVideoRules.V2_PNG_MAX_SMALL_PAYLOAD];
            Assert.True(VRVideoRules.TryDecodeV2PngPacket(smallRgb, smallRgb.Length, scratch, out isHb, out json));
            Assert.False(isHb);
            Assert.Equal(compact, json);

            // 3. 128x128 large payload (> 12,276 bytes)
            StringBuilder sb = new StringBuilder();
            sb.Append("{\"v\":2,\"r\":1,\"rev\":99,\"q\":[");
            for (int i = 0; i < 400; i++)
            {
                if (i > 0) sb.Append(',');
                sb.Append("{\"sl\":0,\"ti\":\"Track ");
                sb.Append(i);
                sb.Append(" \u00FCber \U0001F525\"}");
            }
            sb.Append("]}");
            string largeJson = sb.ToString();
            Assert.True(Encoding.UTF8.GetByteCount(largeJson) > VRVideoRules.V2_PNG_MAX_SMALL_PAYLOAD);
            byte[] largeRgb = BuildV2RgbPacket(largeJson, false, VRVideoRules.V2_PNG_DIM_LARGE);
            Assert.True(VRVideoRules.TryDecodeV2PngPacket(largeRgb, largeRgb.Length, scratch, out isHb, out json));
            Assert.False(isHb);
            Assert.Equal(largeJson, json);
        }

        [Fact]
        public void TryDecodeV2PngPacketMatchesPythonV2StreamGoldenVectors()
        {
            // Exact bytes produced by ns8-vrvideo/backend/app/v2_stream.py encode_v2_data_png()
            // after Unity bottom-up row extraction.
            byte[] pyHbHeader = Convert.FromHexString("5652563200000101c59d1c81");
            bool isHb;
            string json;
            Assert.True(VRVideoRules.TryDecodeV2PngPacket(pyHbHeader, pyHbHeader.Length, null, out isHb, out json));
            Assert.True(isHb);
            Assert.Equal("", json);

            byte[] pyPayload = Convert.FromHexString(
                "565256324900000178ca160a" +
                "7b2276223a322c2272223a332c22726576223a372c2274223a313733353030303030302e32352c" +
                "226c626c223a2242c3bc686e6520e697a5e69cac20f09f94a5222c2271223a5b5d7d");
            char[] scratch = new char[256];
            Assert.True(VRVideoRules.TryDecodeV2PngPacket(pyPayload, pyPayload.Length, scratch, out isHb, out json));
            Assert.False(isHb);
            Assert.Equal("{\"v\":2,\"r\":3,\"rev\":7,\"t\":1735000000.25,\"lbl\":\"B\u00FChne \u65E5\u672C \U0001F525\",\"q\":[]}", json);
        }

        [Fact]
        public void TryDecodeV2PngPacketRejectsCorruptedHeaderLengthAndCrc()
        {
            string sample = "{\"v\":2,\"r\":0,\"rev\":1,\"q\":[]}";
            bool isHb;
            string json;

            // Too short / null
            Assert.False(VRVideoRules.TryDecodeV2PngPacket(null, 0, null, out isHb, out json));
            Assert.False(VRVideoRules.TryDecodeV2PngPacket(new byte[11], 11, null, out isHb, out json));

            // Bad magic
            byte[] badMagic = BuildV2RgbPacket(sample, false, VRVideoRules.V2_PNG_DIM_SMALL);
            badMagic[3] = (byte)'1';
            Assert.False(VRVideoRules.TryDecodeV2PngPacket(badMagic, badMagic.Length, null, out isHb, out json));

            // Bad header version
            byte[] badVer = BuildV2RgbPacket(sample, false, VRVideoRules.V2_PNG_DIM_SMALL);
            badVer[7] = 2;
            Assert.False(VRVideoRules.TryDecodeV2PngPacket(badVer, badVer.Length, null, out isHb, out json));

            // Payload length exceeds buffer
            byte[] badLen = BuildV2RgbPacket(sample, false, VRVideoRules.V2_PNG_DIM_HEARTBEAT);
            badLen[4] = 0xFF;
            badLen[5] = 0x7F;
            Assert.False(VRVideoRules.TryDecodeV2PngPacket(badLen, badLen.Length, null, out isHb, out json));

            // 1-bit flip in payload breaks FNV-1a-32 CRC
            byte[] badPayload = BuildV2RgbPacket(sample, false, VRVideoRules.V2_PNG_DIM_SMALL);
            badPayload[VRVideoRules.V2_PNG_HEADER_SIZE + 2] ^= 0x01;
            Assert.False(VRVideoRules.TryDecodeV2PngPacket(badPayload, badPayload.Length, null, out isHb, out json));

            // 1-bit flip in CRC on heartbeat packet
            byte[] badHbCrc = BuildV2RgbPacket("", true, VRVideoRules.V2_PNG_DIM_HEARTBEAT);
            badHbCrc[8] ^= 0x01;
            Assert.False(VRVideoRules.TryDecodeV2PngPacket(badHbCrc, badHbCrc.Length, null, out isHb, out json));

            // Non-heartbeat with 0-byte payload rejected
            byte[] emptyNonHb = BuildV2RgbPacket("", false, VRVideoRules.V2_PNG_DIM_SMALL);
            Assert.False(VRVideoRules.TryDecodeV2PngPacket(emptyNonHb, emptyNonHb.Length, null, out isHb, out json));
        }

        [Fact]
        public void ShouldAcceptV2RoomRevisionDeduplicatesStaleAndAllowsFirstLoadOrSwitch()
        {
            // First load (even with rev == 0)
            Assert.True(VRVideoRules.ShouldAcceptV2RoomRevision(-1, -1, 4, 0));
            Assert.True(VRVideoRules.ShouldAcceptV2RoomRevision(4, -1, 4, 0));

            // Room switch (even if new room has lower rev)
            Assert.True(VRVideoRules.ShouldAcceptV2RoomRevision(4, 25, 5, 0));
            Assert.True(VRVideoRules.ShouldAcceptV2RoomRevision(4, 25, 5, 3));

            // Same room: newer accepted, same or older rejected
            Assert.True(VRVideoRules.ShouldAcceptV2RoomRevision(4, 10, 4, 11));
            Assert.False(VRVideoRules.ShouldAcceptV2RoomRevision(4, 10, 4, 10));
            Assert.False(VRVideoRules.ShouldAcceptV2RoomRevision(4, 10, 4, 9));

            // Invalid incoming values rejected
            Assert.False(VRVideoRules.ShouldAcceptV2RoomRevision(4, 10, -1, 11));
            Assert.False(VRVideoRules.ShouldAcceptV2RoomRevision(4, 10, 4, -1));
        }

        [Fact]
        public void SelectV2BurstBuddyPlayerIdDeterministicallyElectsLowestNonOwner()
        {
            // Solo instance disables buddy
            Assert.Equal(-1, VRVideoRules.SelectV2BurstBuddyPlayerId(new int[] { 1 }, 1, 1));
            Assert.Equal(-1, VRVideoRules.SelectV2BurstBuddyPlayerId(null, 2, 1));
            Assert.Equal(-1, VRVideoRules.SelectV2BurstBuddyPlayerId(new int[] { 1, 2 }, 2, -1));

            // 2 players: picks the non-owner
            Assert.Equal(2, VRVideoRules.SelectV2BurstBuddyPlayerId(new int[] { 1, 2 }, 2, 1));
            Assert.Equal(1, VRVideoRules.SelectV2BurstBuddyPlayerId(new int[] { 1, 2 }, 2, 2));

            // Unsorted multi-player list: deterministically picks lowest PlayerId != owner
            Assert.Equal(3, VRVideoRules.SelectV2BurstBuddyPlayerId(new int[] { 12, 5, 3, 1, 9 }, 5, 1));
            Assert.Equal(1, VRVideoRules.SelectV2BurstBuddyPlayerId(new int[] { 12, 5, 3, 1, 9 }, 5, 3));
            Assert.Equal(5, VRVideoRules.SelectV2BurstBuddyPlayerId(new int[] { 12, 5, 9, 1 }, 4, 1));
        }

        [Fact]
        public void FailoverAndRelayGuardsEnforceThresholds()
        {
            // V2 -> V1 string fallback
            Assert.True(VRVideoRules.ShouldFallbackV2ToV1(false, 1, false));
            Assert.True(VRVideoRules.ShouldFallbackV2ToV1(true, 1, true));
            Assert.False(VRVideoRules.ShouldFallbackV2ToV1(true, 1, false));
            Assert.False(VRVideoRules.ShouldFallbackV2ToV1(true, 2, false));
            Assert.True(VRVideoRules.ShouldFallbackV2ToV1(true, 3, false));

            // Channel B image disable after 2x consecutive failures
            Assert.False(VRVideoRules.ShouldDisableV2ImageStream(0));
            Assert.False(VRVideoRules.ShouldDisableV2ImageStream(1));
            Assert.True(VRVideoRules.ShouldDisableV2ImageStream(2));
            Assert.True(VRVideoRules.ShouldDisableV2ImageStream(5));

            // Relay payload size & heartbeat guard
            Assert.False(VRVideoRules.ShouldRelayV2Payload(true, "{\"v\":2}"));
            Assert.False(VRVideoRules.ShouldRelayV2Payload(false, ""));
            Assert.True(VRVideoRules.ShouldRelayV2Payload(false, new string('a', VRVideoRules.V2_RELAY_MAX_JSON_CHARS)));
            Assert.False(VRVideoRules.ShouldRelayV2Payload(false, new string('a', VRVideoRules.V2_RELAY_MAX_JSON_CHARS + 1)));
        }

        [Fact]
        public void ApiV2UnityScriptsArePureAsciiUdonSafeAndMatchFrozenWireContract()
        {
            string root = FindRepoRoot();
            string pkg = Path.Combine(root, "packages", "com.vrvideo.player");

            string rulesPath = Path.Combine(pkg, "Runtime", "Core", "VRVideoRules.cs");
            string remotePath = Path.Combine(pkg, "Runtime", "Core", "VRVideoRemoteClient.cs");
            string corePath = Path.Combine(pkg, "Runtime", "Core", "VRVideoPlayerCore.cs");
            string relayPath = Path.Combine(pkg, "Runtime", "Core", "VRVideoV2BurstRelay.cs");
            string relayMetaPath = relayPath + ".meta";
            string setupPath = Path.Combine(pkg, "Editor", "VRVideoSetupWindow.cs");
            string builderPath = Path.Combine(root, "test-world", "Assets", "Editor", "VRVideoTestWorldBuilder.cs");
            string testPath = Path.Combine(root, "tests", "VRVideoCore.Tests", "VRVideoApiV2DecoderTests.cs");

            string[] asciiFiles =
            {
                rulesPath,
                remotePath,
                corePath,
                relayPath,
                setupPath,
                builderPath,
                testPath
            };

            foreach (string path in asciiFiles)
            {
                Assert.True(File.Exists(path), "Missing expected file: " + path);
                string text = File.ReadAllText(path);
                for (int i = 0; i < text.Length; i++)
                {
                    Assert.True(text[i] <= 127,
                        "Non-ASCII char (U+" + ((int)text[i]).ToString("X4") + ") in " + Path.GetFileName(path) + " at index " + i);
                }
            }

            // Verify VRVideoV2BurstRelay.cs.meta has valid 32-hex GUID
            Assert.True(File.Exists(relayMetaPath), "Missing VRVideoV2BurstRelay.cs.meta");
            string relayMeta = File.ReadAllText(relayMetaPath);
            Assert.Matches(new Regex(@"^guid:\s*[0-9a-f]{32}\s*$", RegexOptions.Multiline), relayMeta);

            // UdonSharp 1.x safety checks on runtime files
            string rulesSrc = File.ReadAllText(rulesPath);
            string remoteSrc = File.ReadAllText(remotePath);
            string coreSrc = File.ReadAllText(corePath);
            string relaySrc = File.ReadAllText(relayPath);
            string setupSrc = File.ReadAllText(setupPath);
            string builderSrc = File.ReadAllText(builderPath);

            foreach (string runtimeSrc in new[] { rulesSrc, remoteSrc, coreSrc, relaySrc })
            {
                Assert.DoesNotContain("using System.Linq", runtimeSrc);
                Assert.DoesNotContain("foreach (", runtimeSrc);
                string[] lines = runtimeSrc.Split('\n');
                for (int i = 0; i < lines.Length; i++)
                {
                    string trimmed = lines[i].TrimStart();
                    if (trimmed.StartsWith("//")) continue;
                    Assert.DoesNotContain("System.Text.Encoding", trimmed);
                    Assert.DoesNotContain("Encoding.UTF8", trimmed);
                }
            }

            // Strict Image Priority & Channel B GPU readback + failover in VRVideoRemoteClient
            Assert.Contains("private const int IMG_PRIO_QR = 0;", remoteSrc);
            Assert.Contains("private const int IMG_PRIO_BRANDING = 1;", remoteSrc);
            Assert.Contains("private const int IMG_PRIO_COVER = 2;", remoteSrc);
            Assert.Contains("private const int IMG_PRIO_V2_STREAM = 3;", remoteSrc);
            Assert.Contains("public VRCUrl[] roomV2StreamJsonUrls;", remoteSrc);
            Assert.Contains("public VRCUrl[] roomV2StreamPngUrls;", remoteSrc);
            Assert.Contains("IsSupportedProtocolV1OrV2", remoteSrc);
            Assert.Contains("VRCAsyncGPUReadback.Request(", remoteSrc);
            Assert.Contains("public override void OnAsyncGpuReadbackComplete(VRCAsyncGPUReadbackRequest request)", remoteSrc);
            Assert.Contains("request.TryGetData(buf)", remoteSrc);
            Assert.Contains("_v2ImageStreamDisabled = true;", remoteSrc);
            Assert.Contains("ParseV2CompactRoomStateJson(", remoteSrc);
            Assert.Contains("ApplyRelayedV2Payload(", remoteSrc);
            Assert.Contains("HasHigherPriorityImagePending()", remoteSrc);

            // Verify all compact v2 group keys present in ParseV2CompactRoomStateJson
            int v2Start = remoteSrc.IndexOf("public bool ParseV2CompactRoomStateJson(", StringComparison.Ordinal);
            Assert.True(v2Start > 0);
            string v2Parser = remoteSrc.Substring(v2Start);
            foreach (string key in new[]
            {
                "\"v\"", "\"hb\"", "\"r\"", "\"rev\"", "\"t\"",
                "\"mr\"", "\"mt\"", "\"br\"", "\"dp\"", "\"md\"",
                "\"rx\"", "\"sh\"", "\"tr\"", "\"q\"",
                "\"cfg\"", "\"cat\"", "\"sl\"", "\"mod\""
            })
            {
                Assert.Contains(key, v2Parser);
            }

            // VRVideoPlayerCore v2 timing cadence
            Assert.Contains("ROOM_V2_STRING_POLL_INTERVAL_SECONDS = 5.10f", coreSrc);
            Assert.Contains("ROOM_V2_IMAGE_POLL_OFFSET_SECONDS = 2.55f", coreSrc);
            Assert.Contains("ROOM_V2_IMAGE_POLL_INTERVAL_SECONDS = 5.25f", coreSrc);
            Assert.Contains("public void _PollRemoteRoomV2Image()", coreSrc);

            // VRVideoV2BurstRelay contracts: manual sync, NEVER touches core ownership, relays <= 4096 chars
            Assert.Contains("[UdonBehaviourSyncMode(BehaviourSyncMode.Manual)]", relaySrc);
            Assert.Contains("public VRVideoPlayerCore core;", relaySrc);
            Assert.Contains("public VRVideoRemoteClient remoteClient;", relaySrc);
            Assert.Contains("public VRCUrl[] roomV2BurstJsonUrls;", relaySrc);
            Assert.Contains("public VRCUrl[] roomV2BurstPngUrls;", relaySrc);
            Assert.Contains("[UdonSynced] private int _syncedRelayRoomId", relaySrc);
            Assert.Contains("[UdonSynced] private int _syncedRelayRev", relaySrc);
            Assert.Contains("[UdonSynced] private int _syncedRelaySeq", relaySrc);
            Assert.Contains("[UdonSynced] private string _syncedRelayJson", relaySrc);
            Assert.Contains("remoteClient.ApplyRelayedV2Payload(", relaySrc);
            Assert.Contains("VRCAsyncGPUReadback.Request(", relaySrc);
            Assert.Contains("OnAsyncGpuReadbackComplete(VRCAsyncGPUReadbackRequest request)", relaySrc);
            Assert.DoesNotContain("SetOwner(local, core.gameObject)", relaySrc);
            Assert.DoesNotContain("SetOwner(Networking.LocalPlayer, core.gameObject)", relaySrc);

            // Editor baking & TestWorld wiring
            Assert.Contains("/api/v2/rooms/", setupSrc);
            Assert.Contains("\"/a.json\"", setupSrc);
            Assert.Contains("\"/a.png\"", setupSrc);
            Assert.Contains("\"/b.json\"", setupSrc);
            Assert.Contains("\"/b.png\"", setupSrc);
            Assert.Contains("VRVideoV2BurstRelay.cs", setupSrc);
            Assert.Contains("EnsureV2BurstRelayOnRig(", setupSrc);
            Assert.Contains("EnsureV2BurstRelayOnRig(", builderSrc);
            Assert.Contains("VRVideoV2BurstRelay.cs", builderSrc);
        }
    }
}
