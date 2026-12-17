using Saganrpg.Core;
using Saganrpg.Core.World;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class MoveRulesTests
    {
        private static readonly RectI Feet = new RectI(15, 45, 16, 3);

        [Fact]
        public void BlockedBySolid()
        {
            var w = new CollisionWorld();
            w.Add(new RectI(0, 50, 48, 10), BlockerKind.Solid, null);
            var r = MoveRules.TryStep(w, 0, 0, Feet, Direction.Down, 3);
            Assert.False(r.Moved);
            Assert.Equal((0, 0), (r.X, r.Y));
            Assert.Equal(BlockerKind.Solid, r.Blocker!.Value.Kind);
        }

        [Fact]
        public void InteractableBeatsSolid_PortalBeatsAll()
        {
            var w = new CollisionWorld();
            var npc = new object();
            var portal = new object();
            w.Add(new RectI(0, 50, 48, 10), BlockerKind.Solid, null);
            w.Add(new RectI(0, 50, 48, 10), BlockerKind.Npc, npc);
            var r = MoveRules.TryStep(w, 0, 0, Feet, Direction.Down, 3);
            Assert.Equal(BlockerKind.Npc, r.Blocker!.Value.Kind);
            Assert.Same(npc, r.Blocker!.Value.Tag);

            w.Add(new RectI(0, 50, 48, 10), BlockerKind.Portal, portal);
            r = MoveRules.TryStep(w, 0, 0, Feet, Direction.Down, 3);
            Assert.Equal(BlockerKind.Portal, r.Blocker!.Value.Kind);
        }

        [Fact]
        public void FreeStep()
        {
            var r = MoveRules.TryStep(new CollisionWorld(), 0, 0, Feet, Direction.Down, 3);
            Assert.True(r.Moved);
            Assert.Equal((0, 3), (r.X, r.Y));
            Assert.Null(r.Blocker);
        }

        [Fact]
        public void PortalWins()
        {
            var w = new CollisionWorld();
            var tag = new object();
            w.Add(new RectI(0, 50, 48, 10), BlockerKind.Solid, null);
            w.Add(new RectI(0, 50, 48, 10), BlockerKind.Portal, tag);
            var r = MoveRules.TryStep(w, 0, 0, Feet, Direction.Down, 3);
            Assert.False(r.Moved);
            Assert.Equal(BlockerKind.Portal, r.Blocker!.Value.Kind);
            Assert.Same(tag, r.Blocker!.Value.Tag);
        }

        [Fact]
        public void IgnoreSelf()
        {
            var w = new CollisionWorld();
            int self = w.Add(new RectI(15, 48, 16, 3), BlockerKind.Npc, null);
            Assert.False(MoveRules.TryStep(w, 0, 0, Feet, Direction.Down, 3).Moved);
            Assert.True(MoveRules.TryStep(w, 0, 0, Feet, Direction.Down, 3, self).Moved);
        }
    }
}
