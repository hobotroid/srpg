#nullable enable
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Godot;
using Saganrpg.Core.Tmx;
using Saganrpg.Data;
using Saganrpg.World;
using Saganrpg.World.Objects;

namespace Saganrpg.Tools
{
    // ARCHIVAL, ONE-TIME TOOL: the scenes under res://maps are the source of truth once generated.
    // Re-running refuses to overwrite existing files unless the user arg --force is given
    // (godot ... res://tools/ImportMaps.tscn -- --force).
    /// <summary>One-time conversion of the original Tiled maps (../maps/*.tmx) into res://maps/*.tscn.
    /// After this, the scenes are the source of truth.</summary>
    public partial class ImportMaps : Node
    {
        public static readonly string[] MapNames = { "plane2", "mode7", "moon", "airplane", "castle", "dungeon", "dungeon2", "test" };

        /// <summary>Atlas source ids in the generated TileSets.</summary>
        public const int Source24 = 0, Source48 = 1;
        const int Columns24 = 34, Columns48 = 17;

        /// <summary>Doors carry no destination in Tiled; these are the decided ones.</summary>
        static readonly Dictionary<string, string> DoorDestinations = new() { ["plane2"] = "mode7" };

        /// <summary>The overworld airship has no gid; master drew 48px sheet index 136 for it.</summary>
        const int AirshipIndex48 = 136;
        /// <summary>Master's closed-box sprite, used when a box object has no gid.</summary>
        const int BoxIndex48 = 56;

        Texture2D _tex24 = null!, _tex48 = null!;
        readonly Dictionary<int, TileSet> _tileSets = new();
        int _warnings;

        public static string TileSetPath(int gridSize) => $"res://maps/tileset_{gridSize}grid.tres";

        public override void _Ready()
        {
            int code = 0;
            try { Run(); }
            catch (Exception e) { GD.PrintErr("IMPORT FAILED: " + e); code = 1; }
            if (code == 0) GD.Print($"IMPORT OK ({_warnings} warnings)");
            GetTree().Quit(code);
        }

        void Warn(string msg) { _warnings++; GD.Print("WARNING: " + msg); }

        void Run()
        {
            ToolPaths.EnsureDir("res://maps");
            _tex24 = GD.Load<Texture2D>("res://assets/tileset24.png") ?? throw new FileNotFoundException("res://assets/tileset24.png");
            _tex48 = GD.Load<Texture2D>("res://assets/tileset.png") ?? throw new FileNotFoundException("res://assets/tileset.png");

            foreach (var grid in new[] { 24, 48 })
            {
                var ts = BuildTileSet(grid);
                var path = TileSetPath(grid);
                if (!ToolPaths.ShouldWrite(path))
                {
                    _tileSets[grid] = GD.Load<TileSet>(path);
                    continue;
                }
                var err = ResourceSaver.Save(ts, path);
                if (err != Error.Ok) throw new IOException($"save {path}: {err}");
                ts.TakeOverPath(path);
                _tileSets[grid] = ts;
            }

            foreach (var name in MapNames)
            {
                if (!ToolPaths.ShouldWrite($"res://maps/{name}.tscn")) continue;
                var xml = File.ReadAllText(Path.Combine(ToolPaths.RepoRoot, "maps", name + ".tmx"));
                var root = BuildMap(name, TmxParser.Parse(xml));
                SetOwners(root, root);
                var scene = new PackedScene();
                var perr = scene.Pack(root);
                if (perr != Error.Ok) throw new InvalidOperationException($"pack {name}: {perr}");
                var path = $"res://maps/{name}.tscn";
                var err = ResourceSaver.Save(scene, path);
                if (err != Error.Ok) throw new IOException($"save {path}: {err}");
                GD.Print($"imported {name} -> {path}");
                root.Free();
            }
        }

        // ---------------------------------------------------------------- tileset

        /// <summary>Both sheets, every grid cell a tile. Tiles bigger or smaller than the grid get a
        /// TextureOrigin so they draw top-left aligned to their cell, as master's copyPixels did.
        /// TileMapLayer draws a tile centered on its cell, shifted by -TextureOrigin.</summary>
        TileSet BuildTileSet(int grid)
        {
            var ts = new TileSet { TileSize = new Vector2I(grid, grid) };
            AddAtlas(ts, Source24, _tex24, 24, grid);
            AddAtlas(ts, Source48, _tex48, 48, grid);
            return ts;
        }

        static void AddAtlas(TileSet ts, int id, Texture2D tex, int size, int grid)
        {
            var atlas = new TileSetAtlasSource { Texture = tex, TextureRegionSize = new Vector2I(size, size) };
            ts.AddSource(atlas, id);
            int cols = tex.GetWidth() / size, rows = tex.GetHeight() / size;
            int o = -(size - grid) / 2;
            for (int y = 0; y < rows; y++)
                for (int x = 0; x < cols; x++)
                {
                    var c = new Vector2I(x, y);
                    atlas.CreateTile(c);
                    if (o != 0) atlas.GetTileData(c, 0).TextureOrigin = new Vector2I(o, o);
                }
        }

        /// <summary>(source, atlas coords) for a gid, or null if no tileset covers it.</summary>
        static (int Source, Vector2I Coords)? TileFor(IReadOnlyList<TmxTileset> tilesets, int gid)
        {
            var t = TmxTileset.ForGid(tilesets, gid);
            if (t == null) return null;
            int local = gid - t.FirstGid;
            int source = t.TileWidth == 24 ? Source24 : Source48;
            int cols = source == Source24 ? Columns24 : Columns48;
            return (source, new Vector2I(local % cols, local / cols));
        }

        static int SourceSize(int source) => source == Source24 ? 24 : 48;

        // ---------------------------------------------------------------- map

        sealed class MapCtx
        {
            public required string Name;
            public required IReadOnlyList<TmxTileset> Tilesets;
            public required Node2D Actors;
            public readonly HashSet<string> PortalIds = new();
            public readonly HashSet<string> NodeNames = new();
            public readonly Dictionary<int, AtlasTexture> Sprites = new();
        }

        GameMap BuildMap(string name, TmxMap tmx)
        {
            if (tmx.TileWidth != tmx.TileHeight || !_tileSets.TryGetValue(tmx.TileWidth, out var tileSet))
                throw new NotSupportedException($"{name}: tile size {tmx.TileWidth}x{tmx.TileHeight}");

            // test.tmx has no tileset: its gids are the 48px sheet.
            IReadOnlyList<TmxTileset> tilesets = tmx.Tilesets.Count > 0 ? tmx.Tilesets
                : new[] { new TmxTileset("tileset48", 1, 48, 48, "tileset.png", 816, 2352) };

            int wTiles = tmx.Layers.Select(l => l.Width).DefaultIfEmpty(tmx.Width).Max();
            int hTiles = tmx.Layers.Select(l => l.Height).DefaultIfEmpty(tmx.Height).Max();
            var map = new GameMap
            {
                Name = name,
                MapName = name,
                PixelSize = new Vector2I(wTiles * tmx.TileWidth, hTiles * tmx.TileHeight),
                BackgroundPath = tmx.Properties.TryGetValue("background", out var bg) && bg.Length > 0 ? "res://assets/" + bg : "",
            };

            var actors = new Node2D { Name = GameMap.ActorsNodeName, YSortEnabled = true };
            var children = new List<(double Order, Node Node)> { (ActorsOrder(tmx), actors) };

            var ctx = new MapCtx { Name = name, Tilesets = tilesets, Actors = actors };
            ctx.NodeNames.Add(GameMap.ActorsNodeName);

            foreach (var layer in tmx.Layers)
            {
                var tml = new TileMapLayer { Name = UniqueName(ctx, layer.Name), TileSet = tileSet };
                for (int i = 0; i < layer.Gids.Length; i++)
                {
                    int gid = layer.Gids[i];
                    if (gid == 0) continue;
                    var tile = TileFor(tilesets, gid);
                    if (tile == null) { Warn($"{name}/{layer.Name}: gid {gid} has no tileset"); continue; }
                    tml.SetCell(new Vector2I(i % layer.Width, i / layer.Width), tile.Value.Source, tile.Value.Coords);
                }
                if (layer.Properties.TryGetValue("collidable", out var c) && c == "1")
                    map.CollidableLayers.Add(tml.Name);
                children.Add((layer.Order, tml));
            }

            foreach (var (order, node) in children.OrderBy(c => c.Order)) map.AddChild(node);

            var seen = new HashSet<string>();
            foreach (var group in tmx.ObjectGroups.OrderBy(g => g.Order))
                foreach (var o in group.Objects)
                {
                    var key = string.Join("|", o.Type, o.Name, o.Gid, o.X, o.Y, o.Width, o.Height,
                        string.Join(",", o.Properties.OrderBy(p => p.Key).Select(p => p.Key + "=" + p.Value)));
                    if (!seen.Add(key)) { Warn($"{name}: dropped exact duplicate object {Describe(o)}"); continue; }
                    AddObject(ctx, o);
                }

            foreach (var (mapName, dest, x, y, w, h, id) in ExtraPortals.All)
                if (mapName == name)
                    AddPortal(ctx, dest, id, x, y, new Vector2I(w, h), null);

            return map;
        }

        /// <summary>Where Actors goes among the TMX elements (by Order): at the first object group named
        /// "player layer"; else right after the last layer whose name contains "player" or "floor"; else last.</summary>
        static double ActorsOrder(TmxMap tmx)
        {
            var group = tmx.ObjectGroups.Where(g => g.Name.Equals("player layer", StringComparison.OrdinalIgnoreCase))
                .OrderBy(g => g.Order).FirstOrDefault();
            if (group != null) return group.Order;
            var layer = tmx.Layers.Where(l => l.Name.Contains("player", StringComparison.OrdinalIgnoreCase)
                                              || l.Name.Contains("floor", StringComparison.OrdinalIgnoreCase))
                .OrderBy(l => l.Order).LastOrDefault();
            if (layer != null) return layer.Order + 0.5;
            return double.MaxValue;
        }

        // ---------------------------------------------------------------- objects

        void AddObject(MapCtx ctx, TmxObject o)
        {
            var type = o.Type ?? "";
            string Prop(string key) => o.Properties.TryGetValue(key, out var v) ? v : "";

            switch (type)
            {
                case "portal":
                    if (Prop("destination") == "") { Warn($"{ctx.Name}: portal without destination skipped {Describe(o)}"); return; }
                    AddPortal(ctx, Prop("destination"), "", o.X, o.Y, ObjSize(ctx, o), null);
                    return;
                case "door":
                {
                    var dest = Prop("destination");
                    if (dest == "") DoorDestinations.TryGetValue(ctx.Name, out dest);
                    if (string.IsNullOrEmpty(dest)) { Warn($"{ctx.Name}: door without destination skipped {Describe(o)}"); return; }
                    AddPortal(ctx, dest, "", o.X, o.Y, ObjSize(ctx, o), o.Gid);
                    return;
                }
                case "npc":
                case "enemy":
                    AddNpc(ctx, o, Prop("party"), Prop("movement"), Prop("chase_range"), Prop("items"));
                    return;
                case "path":
                case "grave":
                    Warn($"{ctx.Name}: '{type}' objects were commented out on master; skipped {Describe(o)}");
                    return;
                case "wall":
                    Add(ctx, new Solid { Size = new Vector2I(o.Width, o.Height) }, o, "Wall", null);
                    return;
                case "airship":
                    Add(ctx, new AirshipObject { Size = ObjSize(ctx, o) }, o, "Airship", o.Gid != 0 ? o.Gid : null, AirshipIndex48);
                    return;
                case "box":
                {
                    int qty = int.TryParse(Prop("quantity"), out var q) ? q : 1;
                    var boxman = LoadCharacter("boxman") ?? throw new InvalidOperationException("boxman CharacterData missing");
                    Add(ctx, new BoxObject { Size = ObjSize(ctx, o), Contents = Prop("contents"), Quantity = qty, Collision = boxman.Collision },
                        o, "Box", o.Gid != 0 ? o.Gid : null, BoxIndex48);
                    return;
                }
                case "plane_trolly":
                {
                    var trolly = LoadCharacter("plane_trolly") ?? throw new InvalidOperationException("plane_trolly CharacterData missing");
                    Add(ctx, new Movable { Size = ObjSize(ctx, o), Collision = trolly.Collision }, o, "Trolly", o.Gid);
                    return;
                }
            }

            if (type == "start" || (type == "" && o.Name == "start"))
            {
                Add(ctx, new PlayerStart { Size = ObjSize(ctx, o) }, o, "PlayerStart", null);
                return;
            }

            var ch = type != "" ? LoadCharacter(type) : null;
            if (ch != null || o.Gid != 0)
            {
                if (o.Gid == 0) { Warn($"{ctx.Name}: object of type '{type}' has no gid; skipped {Describe(o)}"); return; }
                // master's generic-object branch only fired when the TMX gave both width and height
                if (ch == null && !o.HasExplicitSize)
                {
                    Warn($"{ctx.Name}: gid object without width/height was never created on master; skipped {Describe(o)}");
                    return;
                }
                var size = ObjSize(ctx, o);
                bool flag = Prop("collidable") == "1";
                var prop = new Prop
                {
                    Size = size,
                    Collidable = (ch?.HasCollision ?? false) || flag,
                    // master: character collision box; else a 1px line along the object's bottom edge
                    Collision = ch is { HasCollision: true } ? ch.Collision : new Rect2I(0, size.Y - 1, size.X, 1),
                };
                if (ch == null && type != "") Warn($"{ctx.Name}: unknown type '{type}' imported as a Prop {Describe(o)}");
                Add(ctx, prop, o, type != "" ? type : "Prop", o.Gid);
                return;
            }

            Warn($"{ctx.Name}: unhandled object skipped {Describe(o)}");
        }

        void AddPortal(MapCtx ctx, string destination, string id, int x, int y, Vector2I size, int? gid)
        {
            if (id == "") id = "to_" + destination;
            var unique = id;
            for (int n = 2; !ctx.PortalIds.Add(unique); n++) unique = $"{id}_{n}";
            var portal = new Portal { Id = unique, Destination = destination, ArrivalId = "to_" + ctx.Name, Size = size, Position = new Vector2(x, y) };
            portal.Name = UniqueName(ctx, "Portal_" + unique);
            if (gid is int g && g != 0) AddSprite(ctx, portal, g, null);
            ctx.Actors.AddChild(portal);
        }

        void AddNpc(MapCtx ctx, TmxObject o, string party, string movement, string chaseRange, string items)
        {
            if (party == "") { Warn($"{ctx.Name}: {o.Type} without a party skipped {Describe(o)}"); return; }
            var ids = party.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries);
            if (ids.Length > 1) Warn($"{ctx.Name}: party '{party}' has several members; spawning the leader '{ids[0]}' only");
            var ch = LoadCharacter(ids[0]);
            if (ch == null) { Warn($"{ctx.Name}: no CharacterData for '{ids[0]}'; skipped {Describe(o)}"); return; }
            var spawn = new NpcSpawn
            {
                Size = ObjSize(ctx, o),
                Character = ch,
                Movement = movement,
                ChaseRange = int.TryParse(chaseRange, out var r) ? r : 0,
            };
            foreach (var s in items.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
                if (int.TryParse(s, out var id)) spawn.ShopItemIds.Add(id);
                else Warn($"{ctx.Name}: bad shop item id '{s}'");
            Add(ctx, spawn, o, "Npc_" + (o.Name ?? ids[0]), null);
        }

        /// <summary>Position the object at its TMX x/y (top-left, as master did), optionally add its sprite, attach to Actors.</summary>
        void Add(MapCtx ctx, MapObject obj, TmxObject o, string nodeName, int? gid, int? fallbackIndex48 = null)
        {
            obj.Name = UniqueName(ctx, nodeName);
            obj.Position = new Vector2(o.X, o.Y);
            if (gid is int g && g != 0) AddSprite(ctx, obj, g, null);
            else if (fallbackIndex48 is int idx) AddSprite(ctx, obj, 0, idx);
            ctx.Actors.AddChild(obj);
        }

        /// <summary>A Sprite2D (top-left at the object's origin) cut from the right sheet for a gid,
        /// or from the 48px sheet by index when gid is 0.</summary>
        void AddSprite(MapCtx ctx, Node2D parent, int gid, int? index48)
        {
            int key = gid != 0 ? gid : -1 - index48!.Value;
            if (!ctx.Sprites.TryGetValue(key, out var tex))
            {
                int source; Vector2I coords;
                if (gid != 0)
                {
                    var t = TileFor(ctx.Tilesets, gid);
                    if (t == null) { Warn($"{ctx.Name}: sprite gid {gid} has no tileset"); return; }
                    (source, coords) = t.Value;
                }
                else { source = Source48; coords = new Vector2I(index48!.Value % Columns48, index48.Value / Columns48); }
                int s = SourceSize(source);
                tex = new AtlasTexture { Atlas = source == Source24 ? _tex24 : _tex48, Region = new Rect2(coords * s, new Vector2(s, s)) };
                ctx.Sprites[key] = tex;
            }
            parent.AddChild(new Sprite2D { Name = "Sprite", Centered = false, Texture = tex });
        }

        /// <summary>A gid object's size is its tile's size (TMX width/height on gid objects are unreliable,
        /// e.g. a 2304x2304 box on mode7); other objects use their TMX width/height.</summary>
        static Vector2I ObjSize(MapCtx ctx, TmxObject o)
        {
            if (o.Gid != 0 && TileFor(ctx.Tilesets, o.Gid) is { } t)
                return new Vector2I(SourceSize(t.Source), SourceSize(t.Source));
            return new Vector2I(o.Width, o.Height);
        }

        static CharacterData? LoadCharacter(string id)
        {
            if (id == "") return null;
            var path = DataPaths.Character(id);
            return ResourceLoader.Exists(path) ? ResourceLoader.Load<CharacterData>(path) : null;
        }

        static string UniqueName(MapCtx ctx, string baseName)
        {
            var clean = new string(baseName.Select(ch => ".:@/\"%".Contains(ch) ? '_' : ch).ToArray()).Trim();
            if (clean == "") clean = "Node";
            var name = clean;
            for (int n = 2; !ctx.NodeNames.Add(name); n++) name = $"{clean}_{n}";
            return name;
        }

        static string Describe(TmxObject o) => $"(name '{o.Name}', type '{o.Type}', gid {o.Gid}, at {o.X},{o.Y})";

        static void SetOwners(Node node, Node owner)
        {
            foreach (var child in node.GetChildren())
            {
                child.Owner = owner;
                SetOwners(child, owner);
            }
        }
    }
}
