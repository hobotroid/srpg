#nullable enable
using System;
using System.Collections.Generic;

namespace Saganrpg.Core.World
{
    public enum BlockerKind { Solid, Portal, Movable, Npc, Airship, Box, Console, Pickup }

    public sealed class CollisionWorld
    {
        private readonly Dictionary<int, (RectI Rect, BlockerKind Kind, object? Tag)> _items = new();
        private int _nextHandle = 1;

        /// <summary>A grid of solid cells (the big pre-rendered world maps): <see cref="GridCell"/> px square, row by row,
        /// true = solid. Null = none.</summary>
        private bool[]? _grid;
        public int GridCell { get; private set; }
        public int GridWidth { get; private set; }
        public int GridHeight { get; private set; }

        /// <summary>Handle of the blockers the grid yields from <see cref="Hits"/> and <see cref="All"/>: never a real one.</summary>
        public const int GridHandle = 0;

        public int Add(RectI rect, BlockerKind kind, object? tag)
        {
            int handle = _nextHandle++;
            _items[handle] = (rect, kind, tag);
            return handle;
        }

        public void Move(int handle, RectI rect)
        {
            var item = _items[handle];
            _items[handle] = (rect, item.Kind, item.Tag);
        }

        public void Remove(int handle) => _items.Remove(handle);

        /// <summary>Sets the grid of solid cells (<paramref name="width"/> x <paramref name="height"/> cells of
        /// <paramref name="cell"/> px, from the map's top-left); each solid cell blocks like a Solid rect.</summary>
        public void SetGrid(int cell, int width, int height, bool[] solid)
        {
            if (cell <= 0 || width < 0 || height < 0 || solid.Length != width * height)
                throw new ArgumentException($"grid {width}x{height} of {cell} px with {solid.Length} cells");
            GridCell = cell;
            GridWidth = width;
            GridHeight = height;
            _grid = solid;
        }

        /// <summary>Whether grid cell (<paramref name="cx"/>, <paramref name="cy"/>) is solid; outside the grid or no grid: false.</summary>
        public bool GridSolid(int cx, int cy) =>
            _grid != null && cx >= 0 && cy >= 0 && cx < GridWidth && cy < GridHeight && _grid[cy * GridWidth + cx];

        /// <summary>Marks every grid cell <paramref name="rect"/> overlaps solid (or free).</summary>
        public void SetGridRect(RectI rect, bool solid = true)
        {
            if (_grid == null) return;
            int c = GridCell;
            int x0 = Math.Max(0, FloorDiv(rect.X, c)), x1 = Math.Min(GridWidth - 1, FloorDiv(rect.X + rect.W - 1, c));
            int y0 = Math.Max(0, FloorDiv(rect.Y, c)), y1 = Math.Min(GridHeight - 1, FloorDiv(rect.Y + rect.H - 1, c));
            for (int y = y0; y <= y1; y++)
                for (int x = x0; x <= x1; x++)
                    _grid[y * GridWidth + x] = solid;
        }

        /// <summary>Every registered blocker, then the grid's solid cells merged into runs along each row.</summary>
        public IEnumerable<(int Handle, RectI Rect, BlockerKind Kind, object? Tag)> All()
        {
            foreach (var kv in _items)
                yield return (kv.Key, kv.Value.Rect, kv.Value.Kind, kv.Value.Tag);
            if (_grid == null) yield break;
            int c = GridCell;
            for (int y = 0; y < GridHeight; y++)
            {
                int x = 0;
                while (x < GridWidth)
                {
                    if (!_grid[y * GridWidth + x]) { x++; continue; }
                    int x0 = x;
                    while (x < GridWidth && _grid[y * GridWidth + x]) x++;
                    yield return (GridHandle, new RectI(x0 * c, y * c, (x - x0) * c, c), BlockerKind.Solid, null);
                }
            }
        }

        public IEnumerable<(int Handle, RectI Rect, BlockerKind Kind, object? Tag)> Hits(RectI probe)
        {
            foreach (var kv in _items)
            {
                if (kv.Value.Rect.Intersects(probe))
                    yield return (kv.Key, kv.Value.Rect, kv.Value.Kind, kv.Value.Tag);
            }
            if (_grid == null || probe.W <= 0 || probe.H <= 0) yield break;
            int c = GridCell;
            int x0 = Math.Max(0, FloorDiv(probe.X, c)), x1 = Math.Min(GridWidth - 1, FloorDiv(probe.X + probe.W - 1, c));
            int y0 = Math.Max(0, FloorDiv(probe.Y, c)), y1 = Math.Min(GridHeight - 1, FloorDiv(probe.Y + probe.H - 1, c));
            for (int y = y0; y <= y1; y++)
                for (int x = x0; x <= x1; x++)
                    if (_grid[y * GridWidth + x])
                        yield return (GridHandle, new RectI(x * c, y * c, c, c), BlockerKind.Solid, null);
        }

        private static int FloorDiv(int a, int b) => a >= 0 ? a / b : -((-a + b - 1) / b);
    }
}
