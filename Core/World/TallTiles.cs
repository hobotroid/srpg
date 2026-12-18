#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;

namespace Saganrpg.Core.World
{
    /// <summary>One tall tile: a map cell, the layer it is on and its tileset atlas coordinates.</summary>
    public readonly record struct TileEntry(int CellX, int CellY, int Layer, int AtlasX, int AtlasY);

    /// <summary>Neighbouring tall tiles that make up one standing thing (a tree, the castle).</summary>
    public sealed class TallGroup
    {
        public IReadOnlyList<TileEntry> Tiles { get; }
        public int MinCellX { get; }
        public int MinCellY { get; }
        public int MaxCellX { get; }
        public int MaxCellY { get; }

        public TallGroup(IEnumerable<TileEntry> tiles)
        {
            Tiles = tiles.OrderBy(t => t.Layer).ThenBy(t => t.CellY).ThenBy(t => t.CellX).ToList();
            MinCellX = Tiles.Min(t => t.CellX);
            MinCellY = Tiles.Min(t => t.CellY);
            MaxCellX = Tiles.Max(t => t.CellX);
            MaxCellY = Tiles.Max(t => t.CellY);
        }

        /// <summary>Map x of the bottom centre of the picture.</summary>
        public float BaseCentreX(int tile) => (MinCellX + MaxCellX + 1) * (tile / 2f);
        /// <summary>Map y of the bottom edge of the picture.</summary>
        public int BaseY(int tile) => (MaxCellY + 1) * tile;
        public int Width(int tile) => (MaxCellX - MinCellX + 1) * tile;
        public int Height(int tile) => (MaxCellY - MinCellY + 1) * tile;
    }

    /// <summary>Grouping of tall tiles into standing things.</summary>
    public static class TallTiles
    {
        /// <summary>Tiles in the same cell are one group; so are a tile and its right or down neighbour when the cell
        /// offset equals the atlas offset. Ordered by BaseY, then MinCellX.</summary>
        public static IReadOnlyList<TallGroup> Group(IEnumerable<TileEntry> tall)
        {
            var list = tall.ToList();
            var parent = Enumerable.Range(0, list.Count).ToArray();
            int Find(int i)
            {
                while (parent[i] != i) { parent[i] = parent[parent[i]]; i = parent[i]; }
                return i;
            }
            void Union(int a, int b) => parent[Find(a)] = Find(b);

            for (int a = 0; a < list.Count; a++)
                for (int b = a + 1; b < list.Count; b++)
                {
                    var p = list[a];
                    var q = list[b];
                    int dx = q.CellX - p.CellX, dy = q.CellY - p.CellY;
                    bool same = dx == 0 && dy == 0;
                    bool neighbours = Math.Abs(dx) + Math.Abs(dy) == 1
                        && q.AtlasX - p.AtlasX == dx && q.AtlasY - p.AtlasY == dy;
                    if (same || neighbours) Union(a, b);
                }

            return list.Select((t, i) => (t, root: Find(i)))
                .GroupBy(x => x.root)
                .Select(g => new TallGroup(g.Select(x => x.t)))
                .OrderBy(g => g.MaxCellY)
                .ThenBy(g => g.MinCellX)
                .ToList();
        }

        /// <summary>The most frequent tile; ties go to the first seen; empty gives null.</summary>
        public static (int AtlasX, int AtlasY)? MostCommon(IEnumerable<(int AtlasX, int AtlasY)> tiles)
        {
            var counts = new Dictionary<(int, int), int>();
            var order = new List<(int, int)>();
            foreach (var t in tiles)
            {
                if (counts.TryGetValue(t, out int n)) counts[t] = n + 1;
                else { counts[t] = 1; order.Add(t); }
            }
            if (order.Count == 0) return null;
            var best = order[0];
            foreach (var t in order) if (counts[t] > counts[best]) best = t;
            return best;
        }
    }
}
