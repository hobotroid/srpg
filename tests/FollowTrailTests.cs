using Saganrpg.Core;
using Saganrpg.Core.World;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class FollowTrailTests
    {
        [Fact]
        public void Lags()
        {
            var t = new FollowTrail(2);
            for (int x = 1; x <= 5; x++) t.Record(x, 0, Direction.Right, true);
            Assert.Equal(3, t.Follower(0).X);
            Assert.Equal(1, t.Follower(1).X);
        }

        [Fact]
        public void StopsWithLeader()
        {
            var t = new FollowTrail(2);
            for (int x = 1; x <= 5; x++) t.Record(x, 0, Direction.Right, true);
            for (int i = 0; i < 10; i++) t.Record(5, 0, Direction.Right, false);
            var f = t.Follower(0);
            Assert.Equal(3, f.X);
            Assert.False(f.Moving);
        }

        [Fact]
        public void Reset_PlacesFollowersOnLeader()
        {
            var t = new FollowTrail(8);
            for (int x = 1; x <= 20; x++) t.Record(x, 0, Direction.Right, true);
            t.Reset(100, 200, Direction.Down);
            Assert.Equal((100, 200, Direction.Down, false), t.Follower(0));
            Assert.Equal((100, 200, Direction.Down, false), t.Follower(1));
        }
    }
}
