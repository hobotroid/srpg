using System;

namespace Saganrpg.Core.World
{
    /// <summary>
    /// The block size of the 2012 Pixelator, the transition into a fight (Game.startEncounter, which master had
    /// commented out). It ran per frame at 30 fps: the old scene's blocks grew 15% a frame from 1 px to the 200 px
    /// cutoff, then the new scene's shrank 15% a frame until they were 1.1 px or less. Here it is a function of
    /// time, in base pixels (480 tall).
    /// </summary>
    public static class PixelateCurve
    {
        public const double FrameRate = 30, Tempo = 0.15, Cutoff = 200, SharpEnough = 1.1;

        /// <summary>How long the old scene takes to break up into blocks.</summary>
        public static readonly double OutSeconds = Math.Log(Cutoff) / Math.Log(1 + Tempo) / FrameRate;

        /// <summary>How long the new scene takes to come back out of the blocks.</summary>
        public static readonly double InSeconds = Math.Log(Cutoff / SharpEnough) / Math.Log(1 / (1 - Tempo)) / FrameRate;

        /// <summary>Block size <paramref name="t"/> seconds into the break-up.</summary>
        public static double OutSize(double t) =>
            t >= OutSeconds ? Cutoff : Math.Pow(1 + Tempo, Math.Max(0, t) * FrameRate);

        /// <summary>Block size <paramref name="t"/> seconds into the return; exactly 1 (sharp) once it is done.</summary>
        public static double InSize(double t) =>
            t >= InSeconds ? 1 : Math.Max(1, Cutoff * Math.Pow(1 - Tempo, Math.Max(0, t) * FrameRate));
    }
}
