using System.Collections.Generic;
using System.Linq;
using Saganrpg.Core.World;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class TallTilesTests
    {
        [Fact]
        public void BigTreeBlockIsOneGroup()
        {
            var tiles = new List<TileEntry>();
            for (int dy = 0; dy < 6; dy++)
                for (int dx = 0; dx < 5; dx++)
                {
                    int cx = 18 + dx, cy = 1 + dy;
                    if (cx == 20 && cy == 6) continue;
                    tiles.Add(new TileEntry(cx, cy, cy == 6 ? 1 : 3, 6 + dx, 23 + dy));
                }
            Assert.Equal(29, tiles.Count);

            var groups = TallTiles.Group(tiles);
            var g = Assert.Single(groups);
            Assert.Equal(18, g.MinCellX);
            Assert.Equal(1, g.MinCellY);
            Assert.Equal(22, g.MaxCellX);
            Assert.Equal(6, g.MaxCellY);
            Assert.Equal(336, g.BaseY(48));
            Assert.Equal(240, g.Width(48));
            Assert.Equal(288, g.Height(48));
            Assert.Equal(984f, g.BaseCentreX(48));
        }

        [Fact]
        public void RowOfSameTileIsSeparateTrees()
        {
            var tiles = Enumerable.Range(5, 7).Select(x => new TileEntry(x, 1, 3, 2, 0)).ToList();
            var groups = TallTiles.Group(tiles);
            Assert.Equal(7, groups.Count);
            Assert.All(groups, g =>
            {
                Assert.Equal(48, g.Width(48));
                Assert.Equal(48, g.Height(48));
                Assert.Equal(96, g.BaseY(48));
            });
            Assert.Equal(264f, groups[0].BaseCentreX(48));
        }

        [Fact]
        public void CastleAcrossLayersIsOneGroup()
        {
            var groups = TallTiles.Group(new[]
            {
                new TileEntry(9, 2, 3, 16, 0),
                new TileEntry(9, 3, 2, 16, 1),
            });
            var g = Assert.Single(groups);
            Assert.Equal(96, g.Height(48));
            Assert.Equal(192, g.BaseY(48));
            Assert.Equal(456f, g.BaseCentreX(48));
        }

        [Fact]
        public void SameCellTwoLayersIsOneGroup()
        {
            var groups = TallTiles.Group(new[]
            {
                new TileEntry(4, 4, 1, 0, 0),
                new TileEntry(4, 4, 2, 9, 9),
            });
            Assert.Single(groups);
        }

        [Fact]
        public void OutOfArrangementNeighboursSplit()
        {
            var groups = TallTiles.Group(new[]
            {
                new TileEntry(0, 0, 1, 6, 23),
                new TileEntry(1, 0, 1, 3, 3),
            });
            Assert.Equal(2, groups.Count);
        }

        [Fact]
        public void MostCommonTakesTheMajority()
        {
            var tiles = Enumerable.Repeat((1, 0), 5).Concat(Enumerable.Repeat((2, 0), 2));
            Assert.Equal((1, 0), TallTiles.MostCommon(tiles));
            Assert.Null(TallTiles.MostCommon(new List<(int, int)>()));
        }
    }
}
