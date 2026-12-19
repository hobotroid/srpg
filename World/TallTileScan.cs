#nullable enable
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Core.World;

namespace Saganrpg.World
{
    /// <summary>Reads the tileset's <c>tall</c> mark from a map's tile layers, and lifts the marked tiles off the
    /// copy of the map that becomes the Mode 7 ground picture (they stand up as sprites instead).</summary>
    public static class TallTileScan
    {
        /// <summary>The tileset source the tall marks are on (assets/tileset.png, 48 px).</summary>
        public const int Source = 1;
        public const string MarkName = "tall";

        static List<TileMapLayer> Layers(GameMap map) => map.GetChildren().OfType<TileMapLayer>().ToList();

        static bool IsTall(TileMapLayer layer, Vector2I cell)
        {
            if (layer.GetCellSourceId(cell) != Source) return false;
            var tileSet = layer.TileSet;
            if (tileSet == null || tileSet.GetCustomDataLayerByName(MarkName) < 0) return false;
            var data = layer.GetCellTileData(cell);
            return data != null && data.GetCustomData(MarkName).AsBool();
        }

        /// <summary>The tall cells of source 1, with Layer = the index among the map's TileMapLayer children.</summary>
        public static List<TileEntry> Entries(GameMap map)
        {
            var result = new List<TileEntry>();
            var layers = Layers(map);
            for (int i = 0; i < layers.Count; i++)
                foreach (var cell in layers[i].GetUsedCells())
                    if (IsTall(layers[i], cell))
                    {
                        var atlas = layers[i].GetCellAtlasCoords(cell);
                        result.Add(new TileEntry(cell.X, cell.Y, i, atlas.X, atlas.Y));
                    }
            return result;
        }

        /// <summary>Erases every tall cell from every layer. A cell that had one and is now empty in all layers gets the
        /// most common tile of the first layer; cells that never had a tall tile are left alone.</summary>
        public static void LiftFromGround(GameMap map)
        {
            var layers = Layers(map);
            if (layers.Count == 0) return;
            var lifted = new HashSet<Vector2I>();
            foreach (var layer in layers)
                foreach (var cell in layer.GetUsedCells())
                    if (IsTall(layer, cell))
                    {
                        layer.EraseCell(cell);
                        lifted.Add(cell);
                    }
            var floor = layers[0];
            var common = TallTiles.MostCommon(floor.GetUsedCells()
                .Where(c => floor.GetCellSourceId(c) == Source)
                .Select(c => { var a = floor.GetCellAtlasCoords(c); return (a.X, a.Y); }));
            if (common is not { } fill) return;
            foreach (var cell in lifted)
                if (layers.All(l => l.GetCellSourceId(cell) < 0))
                    floor.SetCell(cell, Source, new Vector2I(fill.AtlasX, fill.AtlasY));
        }
    }
}
