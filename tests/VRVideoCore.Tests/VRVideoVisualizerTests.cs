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
        public void ScreenVisualizerShaderIncludesStereoMacrosTarget30AndUdonGlobals()
        {
            string repoRoot = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", ".."));
            string shaderPath = Path.Combine(
                repoRoot,
                "packages",
                "com.vrvideo.player",
                "Runtime",
                "Shaders",
                "VRVideoScreenVisualizer.shader");

            Assert.True(File.Exists(shaderPath));
            string src = File.ReadAllText(shaderPath);

            Assert.Contains("#pragma target 3.0", src);
            Assert.Contains("UNITY_VERTEX_INPUT_INSTANCE_ID", src);
            Assert.Contains("UNITY_VERTEX_OUTPUT_STEREO", src);
            Assert.Contains("UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO", src);
            Assert.Contains("UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX", src);
            Assert.Contains("_AudioTexture", src);
            Assert.Contains("_UdonVRVSpectrum", src);
            Assert.Contains("_UdonVRVBands", src);
            Assert.Contains("_UdonVRVHasLocalAudio", src);
            Assert.DoesNotContain("Packages/com.llealloo.audiolink", src);
        }
    }
}
