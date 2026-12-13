using System;
using System.IO;
using VRVideo;
using Xunit;

namespace VRVideoCore.Tests
{
    public class VRVideoVisualizerTests
    {
        [Fact]
        public void ProcessSpectrumMapsBassImpulseIntoLowBarsAndBassBand()
        {
            float[] raw = new float[VRVideoSpectrumMath.FFT_SIZE];
            float[] bars = new float[VRVideoSpectrumMath.BAR_COUNT];
            float[] bands = new float[4];

            // Inject energy into lowest FFT bins (bass)
            raw[0] = 0.2f;
            raw[1] = 0.25f;
            raw[2] = 0.15f;

            VRVideoSpectrumMath.ProcessSpectrum(raw, bars, bands, 0.033f, 6.0f, 28.0f, 8.0f);

            Assert.True(bands[0] > 0.2f, "Expected bass band energy > 0.2");
            Assert.True(bands[0] > bands[3], "Expected bass band > treble band");
            Assert.All(bars, b => Assert.InRange(b, 0f, 1f));
            Assert.All(bands, b => Assert.InRange(b, 0f, 1f));
        }

        [Fact]
        public void ProcessSpectrumDecaysSmoothlyOnSilence()
        {
            float[] raw = new float[VRVideoSpectrumMath.FFT_SIZE];
            float[] bars = new float[VRVideoSpectrumMath.BAR_COUNT];
            float[] bands = new float[4];

            for (int i = 0; i < bars.Length; i++) bars[i] = 1.0f;

            VRVideoSpectrumMath.ProcessSpectrum(raw, bars, bands, 0.033f, 6.0f, 28.0f, 8.0f);

            // After 1 frame of silence, bars should decay smoothly (not jump straight to 0)
            Assert.All(bars, b => Assert.InRange(b, 0.5f, 0.95f));
        }

        [Fact]
        public void ScreenVisualizerAndProxyShadersPassStereoAndCrossPlatformChecks()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string shadersDir = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Shaders");
            string visPath = Path.Combine(shadersDir, "VRVideoScreenVisualizer.shader");
            string proxyPath = Path.Combine(shadersDir, "VRVideoAVProProxy.shader");

            Assert.True(File.Exists(visPath));
            Assert.True(File.Exists(proxyPath));

            foreach (string path in new[] { visPath, proxyPath })
            {
                string src = File.ReadAllText(path);
                Assert.Contains("#pragma target 3.0", src);
                Assert.Contains("UNITY_INITIALIZE_OUTPUT(v2f, o);", src);
                Assert.Contains("UNITY_VERTEX_INPUT_INSTANCE_ID", src);
                Assert.Contains("UNITY_VERTEX_OUTPUT_STEREO", src);
                Assert.Contains("UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO", src);
                Assert.Contains("UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX", src);
            }

            string visSrc = File.ReadAllText(visPath);
            Assert.Contains("_AudioTexture", visSrc);
            Assert.Contains("_UdonVRVSpectrum", visSrc);
            Assert.Contains("_UdonVRVBands", visSrc);
            Assert.Contains("_UdonVRVHasLocalAudio", visSrc);
            Assert.Contains("#if UNITY_UV_STARTS_AT_TOP", visSrc);
            Assert.Contains("r > 1e-5 ? atan2(p.y, p.x) : 0.0", visSrc);
            Assert.Contains("floor(x * 239.0)", visSrc);
            Assert.DoesNotContain("Packages/com.llealloo.audiolink", visSrc);
        }

        [Fact]
        public void ScreenVisualizerShaderPreventsAvProD3D11DoubleVerticalFlip()
        {
            string repoRoot = VRVideoRulesTests.FindRepoRoot();
            string visPath = Path.Combine(repoRoot, "packages", "com.vrvideo.player", "Runtime", "Shaders", "VRVideoScreenVisualizer.shader");
            string visSrc = File.ReadAllText(visPath);

            int negativeCheckIdx = visSrc.IndexOf("if (_AVProTexST.y < -0.001)", StringComparison.Ordinal);
            Assert.True(negativeCheckIdx >= 0, "Expected _AVProTexST.y < -0.001 guard to prevent D3D11 double vertical flip");

            int manualFlipIdx = visSrc.IndexOf("vidUv.y = 1.0 - vidUv.y;", StringComparison.Ordinal);
            Assert.True(manualFlipIdx > negativeCheckIdx, "Manual UNITY_UV_STARTS_AT_TOP flip must only execute in the else branch when _AVProTexST.y is non-negative");

            int elseIdx = visSrc.IndexOf("else", negativeCheckIdx, StringComparison.Ordinal);
            Assert.True(elseIdx > negativeCheckIdx && elseIdx < manualFlipIdx, "Expected else branch separating negative-Y _AVProTexST transform from manual vertical flip");

            // Ensure old unconditional pre-flip + post-ST double-flip pattern is absent
            Assert.DoesNotContain("if (_IsAVPro > 0.5 && (abs(_AVProTexST.x) > 0.001 || abs(_AVProTexST.y) > 0.001))", visSrc);
            Assert.Contains("if (abs(_AVProTexST.x) > 0.001 && abs(_AVProTexST.y) > 0.001)", visSrc);
        }
    }
}
