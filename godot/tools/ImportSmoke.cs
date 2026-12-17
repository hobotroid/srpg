#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.World;
using Saganrpg.World.Objects;

namespace Saganrpg.Tools
{
    /// <summary>Headless check of the imported map scenes. Prints VERIFY OK and exits 0, else exits 1.</summary>
    public partial class ImportSmoke : Node
    {
        int _failures;

        public override void _Ready()
        {
            try { Run(); }
            catch (Exception e) { Fail("exception: " + e); }
            GD.Print(_failures == 0 ? "VERIFY OK" : $"VERIFY FAILED ({_failures})");
            GetTree().Quit(_failures == 0 ? 0 : 1);
        }

        void Fail(string msg) { _failures++; GD.PrintErr("FAIL: " + msg); }
        void Check(bool ok, string msg) { if (!ok) Fail(msg); }

        GameMap? LoadMap(string name)
        {
            var path = $"res://maps/{name}.tscn";
            if (!ResourceLoader.Exists(path)) { Fail("missing " + path); return null; }
            var scene = ResourceLoader.Load<PackedScene>(path);
            if (scene == null) { Fail("cannot load " + path); return null; }
            var node = scene.Instantiate();
            if (node is GameMap map) { AddChild(map); return map; }
            Fail($"{path} root is {node.GetType().Name}, not GameMap");
            node.Free();
            return null;
        }

        static IEnumerable<T> Objects<T>(GameMap m) where T : MapObject =>
            m.Actors?.GetChildren().OfType<T>() ?? Enumerable.Empty<T>();

        void Run()
        {
            var maps = new Dictionary<string, GameMap>();
            foreach (var n in ImportMaps.MapNames)
            {
                var m = LoadMap(n);
                if (m == null) continue;
                maps[n] = m;
                Check(m.MapName == n, $"{n}: MapName '{m.MapName}'");
                Check(m.Actors != null && m.Actors.YSortEnabled, $"{n}: needs a y-sorted Actors node");
            }

            if (maps.TryGetValue("plane2", out var plane))
            {
                Check(plane.PixelSize == new Vector2I(1920, 2400), $"plane2 PixelSize {plane.PixelSize}");
                Check(Objects<Portal>(plane).Any(p => p.Destination == "mode7"), "plane2 needs a Portal to mode7");
                Check(Objects<PlayerStart>(plane).Count() == 1, $"plane2 PlayerStart count {Objects<PlayerStart>(plane).Count()}");
                var order = plane.GetChildren().Select(c => c.Name.ToString()).ToList();
                int floor = order.IndexOf("Floor"), actors = order.IndexOf(GameMap.ActorsNodeName), over = order.IndexOf("Over Player");
                Check(floor >= 0 && actors > floor && over > actors, $"plane2 child order {string.Join(",", order)}");
                LargeTileAlignment(plane);
            }

            if (maps.TryGetValue("mode7", out var mode7))
            {
                Check(Objects<Portal>(mode7).Any(p => p.Destination == "moon"), "mode7 needs a Portal to moon");
                var joshua = Objects<NpcSpawn>(mode7).FirstOrDefault(s => s.Character?.Id == "joshua");
                Check(joshua != null && joshua.ShopItemIds.SequenceEqual(new[] { 1, 2 }), "mode7 needs NpcSpawn joshua with ShopItemIds [1,2]");
                Check(!Objects<NpcSpawn>(mode7).Any(s => s.Character == null || s.Character.Id == "rasputin"), "mode7 must not spawn rasputin");
                var floor7 = mode7.GetNode<TileMapLayer>("Floor");
                var c7 = floor7.GetUsedCells().First(c => floor7.GetCellSourceId(c) == 1);
                var r7 = TileRect(floor7, c7);
                Check(r7 == new Rect2I(c7.X * 48, c7.Y * 48, 48, 48), $"mode7 48px tile at {c7} drawn at {r7}");
            }

            foreach (var n in new[] { "moon", "castle", "dungeon", "dungeon2" })
                if (maps.TryGetValue(n, out var m))
                    Check(Objects<Portal>(m).Any(), $"{n} needs at least one Portal");

            foreach (var n in new[] { "castle", "dungeon", "dungeon2" })
                if (maps.TryGetValue(n, out var m))
                    Check(Objects<Portal>(m).Any(p => p.Destination == "mode7"), $"{n} needs a Portal to mode7");

            if (maps.TryGetValue("airplane", out var air))
            {
                Check(air.BackgroundPath.EndsWith("blue_sky_with_clouds.jpg"), $"airplane BackgroundPath '{air.BackgroundPath}'");
                Check(Objects<PlayerStart>(air).Count() == 1, $"airplane PlayerStart count {Objects<PlayerStart>(air).Count()}");
                // master never created gid objects without width/height (only character-typed ones)
                Check(!Objects<Prop>(air).Any(p => !p.Collidable && p.Name.ToString().StartsWith("Prop")), "airplane has untyped width-less props");
            }
            if (maps.TryGetValue("plane2", out var p2))
                Check(!Objects<Prop>(p2).Any(p => p.Position == new Vector2(564, 237)), "plane2 must not have the width-less prop at 564,237");
        }

        /// <summary>The rect a cell's tile is drawn at, the way TileMapLayer draws it:
        /// centered on MapToLocal(cell), shifted by -TextureOrigin.</summary>
        static Rect2I TileRect(TileMapLayer layer, Vector2I cell)
        {
            int source = layer.GetCellSourceId(cell);
            if (source < 0) return new Rect2I();
            var atlas = (TileSetAtlasSource)layer.TileSet.GetSource(source);
            var coords = layer.GetCellAtlasCoords(cell);
            var size = atlas.GetTileTextureRegion(coords).Size;
            var origin = atlas.GetTileData(coords, 0).TextureOrigin;
            var topLeft = layer.MapToLocal(cell) - (Vector2)size / 2 - origin;
            return new Rect2I((Vector2I)topLeft.Round(), size);
        }

        /// <summary>A 48px tile on a 24px map must cover [x*24, x*24+48) x [y*24, y*24+48), as master's copyPixels did.
        /// plane2's tile layers hold no 48px tiles (its 48px art is all objects), so paint one on the loaded copy.</summary>
        void LargeTileAlignment(GameMap plane)
        {
            var layer = plane.GetNode<TileMapLayer>("Floor");
            var cell = layer.GetUsedCells().FirstOrDefault(c => layer.GetCellSourceId(c) == 1);
            if (layer.GetCellSourceId(cell) != 1)
            {
                cell = new Vector2I(5, 7);
                layer.SetCell(cell, 1, new Vector2I(4, 3));
            }
            var r = TileRect(layer, cell);
            Check(r == new Rect2I(cell.X * 24, cell.Y * 24, 48, 48), $"LargeTileAlignment: 48px tile at {cell} drawn at {r}");

            var small = layer.GetUsedCells().First(c => layer.GetCellSourceId(c) == 0);
            var rs = TileRect(layer, small);
            Check(rs == new Rect2I(small.X * 24, small.Y * 24, 24, 24), $"24px tile at {small} drawn at {rs}");
        }
    }
}
