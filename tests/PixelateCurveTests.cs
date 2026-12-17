using Saganrpg.Core.World;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class PixelateCurveTests
    {
        // The 2012 Pixelator at PIXELATION_MEDIUM (0.15) with cutoff 200, at 30 frames a second.
        [Fact] public void OutStartsSharp() => Assert.Equal(1, PixelateCurve.OutSize(0), 6);
        [Fact] public void OutGrows15PercentAFrame() => Assert.Equal(1.15, PixelateCurve.OutSize(1.0 / 30), 6);
        [Fact] public void OutEndsAtCutoff() => Assert.Equal(200, PixelateCurve.OutSize(PixelateCurve.OutSeconds), 6);
        [Fact] public void OutNeverPassesCutoff() => Assert.Equal(200, PixelateCurve.OutSize(10), 6);
        [Fact] public void InStartsAtCutoff() => Assert.Equal(200, PixelateCurve.InSize(0), 6);
        [Fact] public void InShrinks15PercentAFrame() => Assert.Equal(170, PixelateCurve.InSize(1.0 / 30), 6);
        [Fact] public void InEndsSharp() => Assert.Equal(1, PixelateCurve.InSize(PixelateCurve.InSeconds), 6);
        [Fact] public void InNeverGoesBelowOne() => Assert.Equal(1, PixelateCurve.InSize(10), 6);
        [Fact] public void OutTakesAbout38Frames() => Assert.InRange(PixelateCurve.OutSeconds, 37.0 / 30, 38.0 / 30);
        [Fact] public void InTakesAbout32Frames() => Assert.InRange(PixelateCurve.InSeconds, 31.0 / 30, 33.0 / 30);
    }
}
