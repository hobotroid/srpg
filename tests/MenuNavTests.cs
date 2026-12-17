using Saganrpg.Core;
using Saganrpg.Core.Ui;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class MenuNavTests
    {
        private static MenuNav Make(MenuLayout l, int cols, params bool[] enabled)
        {
            var n = new MenuNav(l, cols);
            n.SetItems(enabled);
            return n;
        }

        private static bool[] All(int count)
        {
            var a = new bool[count];
            for (int i = 0; i < count; i++) a[i] = true;
            return a;
        }

        [Fact]
        public void Vertical_DownFromLast_WrapsToFirst()
        {
            var n = Make(MenuLayout.Vertical, 0, All(4));
            n.Step(3);
            Assert.Equal(3, n.Selected);
            Assert.True(n.Move(Direction.Down));
            Assert.Equal(0, n.Selected);
        }

        [Fact]
        public void Vertical_UpFromFirst_WrapsToLast()
        {
            var n = Make(MenuLayout.Vertical, 0, All(4));
            n.Move(Direction.Up);
            Assert.Equal(3, n.Selected);
        }

        [Fact]
        public void Columns3_DownPastEnd_UsesMasterWrap()
        {
            var n = Make(MenuLayout.Columns, 3, All(7));
            n.Step(5);
            Assert.Equal(5, n.Selected);
            n.Move(Direction.Down);
            Assert.Equal(2, n.Selected);
        }

        [Fact]
        public void Columns3_UpPastStart_UsesMasterWrap()
        {
            var n = Make(MenuLayout.Columns, 3, All(7));
            n.Step(1);
            n.Move(Direction.Up);
            Assert.Equal(4, n.Selected);
        }

        [Fact]
        public void Disabled_IsSkipped()
        {
            var n = Make(MenuLayout.Vertical, 0, true, false, true);
            n.Move(Direction.Down);
            Assert.Equal(2, n.Selected);
        }

        [Fact]
        public void Vertical_LeftRight_DoNothing()
        {
            var n = Make(MenuLayout.Vertical, 0, All(4));
            n.Step(1);
            Assert.False(n.Move(Direction.Left));
            Assert.False(n.Move(Direction.Right));
            Assert.Equal(1, n.Selected);
        }

        [Fact]
        public void Empty_MoveReturnsFalse()
        {
            var n = Make(MenuLayout.Vertical, 0);
            Assert.False(n.Move(Direction.Down));
            Assert.False(n.Step(1));
            Assert.Equal(0, n.Selected);
        }

        [Fact]
        public void AllDisabled_SelectFirstEnabledReturnsFalse()
        {
            var n = Make(MenuLayout.Vertical, 0, false, false);
            Assert.False(n.SelectFirstEnabled());
            Assert.False(n.Move(Direction.Down));
            Assert.Equal(0, n.Selected);
        }

        [Fact]
        public void SelectFirstEnabled_PicksLowest()
        {
            var n = Make(MenuLayout.Vertical, 0, false, true, true);
            Assert.True(n.SelectFirstEnabled());
            Assert.Equal(1, n.Selected);
        }
    }
}
