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
        public void Grid_SolidCellsHitAndListAsRowRuns()
        {
            var w = new CollisionWorld();
            // 4 x 2 cells of 8 px: row 0 = ##.#, row 1 = ....
            w.SetGrid(8, 4, 2, new[] { true, true, false, true, false, false, false, false });
            Assert.Empty(w.Hits(new RectI(16, 0, 8, 8)));          // the free cell
            Assert.Empty(w.Hits(new RectI(0, 8, 32, 8)));          // the free row
            var hits = w.Hits(new RectI(4, 2, 20, 3)).ToList();    // over cells 0..2 of row 0
            Assert.Equal(2, hits.Count);
            Assert.All(hits, h => Assert.Equal(CollisionWorld.GridHandle, h.Handle));
            Assert.Contains(hits, h => h.Rect == new RectI(8, 0, 8, 8));
            Assert.Empty(w.Hits(new RectI(-50, -50, 10, 10)));     // outside the grid
            var all = w.All().ToList();
            Assert.Equal(new[] { new RectI(0, 0, 16, 8), new RectI(24, 0, 8, 8) }, all.Select(a => a.Rect).ToArray());
            w.SetGridRect(new RectI(17, 9, 2, 2));                 // solid: cell (2, 1)
            Assert.True(w.GridSolid(2, 1));
            w.SetGridRect(new RectI(0, 0, 9, 1), solid: false);    // free: cells (0, 0) and (1, 0)
            Assert.False(w.GridSolid(0, 0) || w.GridSolid(1, 0));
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
