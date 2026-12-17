using Saganrpg.Core;
using Saganrpg.Core.World;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class CameraMathTests
    {
        [Fact] public void Centres() => Assert.Equal((680, 760), CameraMath.Scroll(1000, 1000, 1920, 2400));
        [Fact] public void ClampsLow() => Assert.Equal((0, 0), CameraMath.Scroll(10, 10, 1920, 2400));
        [Fact] public void ClampsHigh() => Assert.Equal((1280, 1920), CameraMath.Scroll(1910, 2390, 1920, 2400));
        [Fact] public void NarrowOnOneAxis() => Assert.Equal((320, -40), CameraMath.Scroll(900, 300, 960, 400));
        [Fact] public void CastleCentred() => Assert.Equal((-80, 0), CameraMath.Scroll(240, 240, 480, 480));
        [Fact] public void WideView() => Assert.Equal((574, 760), CameraMath.Scroll(1000, 1000, 1920, 2400, 853, 480));
        [Fact] public void DungeonAtUltrawide() => Assert.Equal((-88, 120), CameraMath.Scroll(480, 360, 960, 720, 1137, 480));
    }
}
