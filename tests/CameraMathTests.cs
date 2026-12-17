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
        [Fact] public void SmallMap_NeverScrolls() => Assert.Equal((0, 0), CameraMath.Scroll(900, 300, 960, 400));
    }
}
