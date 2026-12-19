using Saganrpg.Core.World;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class FlightSightTests
    {
        private static bool Sight(float x, float y, float r, float h) =>
            FlightSight.InTheWay(500, 800, 500, 500, 100, new FlightObstacle(x, y, r, h));

        [Fact]
        public void TallThingBetweenIsInTheWay() => Assert.True(Sight(500, 650, 50, 288));

        [Fact]
        public void ThingToTheSideIsNot() => Assert.False(Sight(600, 650, 50, 288));

        [Fact]
        public void ThingBeyondTheAirshipIsNot() => Assert.False(Sight(500, 300, 50, 288));

        [Fact]
        public void LowThingIsNot() => Assert.False(Sight(500, 650, 50, 48));

        [Fact]
        public void CameraInsideAThingSeesItInTheWay() =>
            Assert.True(FlightSight.InTheWay(500, 800, 500, 500, 100, new FlightObstacle(500, 790, 50, 288)));
    }
}
