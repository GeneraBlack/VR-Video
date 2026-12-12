using System;

namespace VRVideo
{
    /// <summary>
    /// Pure, UdonSharp-compatible FFT spectrum binning and envelope smoothing
    /// for the standalone (no-AudioLink) audio-only screen visualizer fallback.
    /// </summary>
    public static class VRVideoSpectrumMath
    {
        public const int FFT_SIZE = 64;
        public const int BAR_COUNT = 32;

        /// <summary>
        /// Maps raw FFT magnitude bins (length >= 64) into 32 perceptually scaled
        /// normalized bars [0..1] with fast attack and smooth exponential decay.
        /// Also fills a 4-element band array: [0]=Bass, [1]=LowMid, [2]=HighMid, [3]=Treble.
        /// </summary>
        public static void ProcessSpectrum(
            float[] rawFft,
            float[] smoothedBars,
            float[] outBands4,
            float deltaTime,
            float gain,
            float attackSpeed,
            float decaySpeed)
        {
            if (rawFft == null || smoothedBars == null || outBands4 == null)
            {
                return;
            }

            if (rawFft.Length < FFT_SIZE || smoothedBars.Length < BAR_COUNT || outBands4.Length < 4)
            {
                return;
            }

            float dt = deltaTime < 0.001f ? 0.001f : (deltaTime > 0.25f ? 0.25f : deltaTime);
            float g = gain <= 0f ? 1f : gain;
            float atk = Clamp01(dt * (attackSpeed <= 0f ? 28f : attackSpeed));
            float dec = Clamp01(dt * (decaySpeed <= 0f ? 8f : decaySpeed));

            float bassSum = 0f;
            float lowMidSum = 0f;
            float highMidSum = 0f;
            float trebleSum = 0f;

            for (int i = 0; i < BAR_COUNT; i++)
            {
                // Logarithmic-ish bin distribution across 64 FFT bins
                float t0 = (float)i / (float)BAR_COUNT;
                float t1 = (float)(i + 1) / (float)BAR_COUNT;
                int binStart = (int)(t0 * t0 * (FFT_SIZE - 1));
                int binEnd = (int)(t1 * t1 * (FFT_SIZE - 1));
                if (binEnd <= binStart) binEnd = binStart + 1;
                if (binEnd > FFT_SIZE) binEnd = FFT_SIZE;

                float peak = 0f;
                for (int b = binStart; b < binEnd; b++)
                {
                    float v = rawFft[b];
                    if (v > peak) peak = v;
                }

                // Compensate natural 1/f music spectrum tilt so mids & highs remain lively
                float tiltBoost = 1.0f + ((float)i / (float)BAR_COUNT) * 3.5f;
                float scaled = (float)Math.Sqrt((double)(peak < 0f ? 0f : peak) * (double)g * (double)tiltBoost);
                float target = Clamp01(scaled);

                float prev = smoothedBars[i];
                float next = target > prev
                    ? prev + (target - prev) * atk
                    : prev + (target - prev) * dec;
                smoothedBars[i] = Clamp01(next);

                if (i < 6) bassSum += smoothedBars[i];
                else if (i < 14) lowMidSum += smoothedBars[i];
                else if (i < 23) highMidSum += smoothedBars[i];
                else trebleSum += smoothedBars[i];
            }

            outBands4[0] = Clamp01(bassSum / 6f);
            outBands4[1] = Clamp01(lowMidSum / 8f);
            outBands4[2] = Clamp01(highMidSum / 9f);
            outBands4[3] = Clamp01(trebleSum / 9f);
        }

        private static float Clamp01(float v)
        {
            if (v < 0f) return 0f;
            if (v > 1f) return 1f;
            return v;
        }
    }
}
