using Saganrpg.Core;
using Saganrpg.Core.World;
using System.Linq;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class CollisionWorldTests
    {
        [Fact]
        public void All_ListsEveryBlocker()
        {
            var w = new CollisionWorld();
            var tag = new object();
            int a = w.Add(new RectI(0, 0, 10, 10), BlockerKind.Solid, null);
            int b = w.Add(new RectI(1000, 1000, 5, 5), BlockerKind.Npc, tag);
            var all = w.All().ToList();
            Assert.Equal(2, all.Count);
            Assert.Contains(all, x => x.Handle == a && x.Kind == BlockerKind.Solid);
            Assert.Contains(all, x => x.Handle == b && x.Kind == BlockerKind.Npc && ReferenceEquals(x.Tag, tag));
            w.Remove(a);
            Assert.Single(w.All());
        }

        [Fact]
        public void AddHitsMoveRemove_RoundTrip()
        {
            var w = new CollisionWorld();
            var tag = new object();
            int h = w.Add(new RectI(0, 0, 10, 10), BlockerKind.Solid, tag);
            var hits = w.Hits(new RectI(5, 5, 10, 10)).ToList();
            Assert.Single(hits);
            Assert.Equal(h, hits[0].Handle);
            Assert.Equal(BlockerKind.Solid, hits[0].Kind);
            Assert.Same(tag, hits[0].Tag);

            w.Move(h, new RectI(100, 100, 10, 10));
            Assert.Empty(w.Hits(new RectI(5, 5, 10, 10)));
            Assert.Single(w.Hits(new RectI(105, 105, 1, 1)));

            w.Remove(h);
            Assert.Empty(w.Hits(new RectI(105, 105, 1, 1)));
        }

        [Fact]
        public void EdgeTouch_IsNotAHit()
        {
            var w = new CollisionWorld();
            w.Add(new RectI(0, 0, 10, 10), BlockerKind.Solid, null);
            Assert.Empty(w.Hits(new RectI(10, 0, 10, 10)));
            Assert.Empty(w.Hits(new RectI(0, 10, 10, 10)));
        }
    }
}
