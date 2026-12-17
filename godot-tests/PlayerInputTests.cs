using Saganrpg.Core;
using Saganrpg.Core.World;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class PlayerInputTests
    {
        [Fact]
        public void TwoKeys_LastPressedWins()
        {
            var i = new DirectionalInput();
            Assert.Null(i.Current);
            i.Press(Direction.Up);
            i.Press(Direction.Right);
            Assert.Equal(Direction.Right, i.Current);
            i.Release(Direction.Right);
            Assert.Equal(Direction.Up, i.Current);
            i.Release(Direction.Up);
            Assert.Null(i.Current);
        }
    }
}
