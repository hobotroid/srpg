#nullable enable
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;
using Saganrpg.World.Objects;

namespace Saganrpg.World
{
    /// <summary>Root of an imported map scene. Children: TileMapLayers in draw order, with an
    /// "Actors" Node2D (y-sorted) at the player-layer position; layers after Actors draw above characters.</summary>
    public partial class GameMap : Node2D
    {
        public const string ActorsNodeName = "Actors";
        /// <summary>Thickness of the solid border registered just outside the map.</summary>
        const int BorderThickness = 48;

        [Export] public string MapName { get; set; } = "";
        [Export] public Vector2I PixelSize { get; set; }
        /// <summary>res:// path of a backdrop image drawn behind the map; empty = none.</summary>
        [Export] public string BackgroundPath { get; set; } = "";
        /// <summary>Names of tile layers whose every non-empty cell blocks (a map-tile-sized rect).</summary>
        [Export] public Godot.Collections.Array<string> CollidableLayers { get; set; } = new();
        /// <summary>The enemies of a random encounter on this map, in order; empty = no random encounters here.</summary>
        [Export] public Godot.Collections.Array<Saganrpg.Data.CharacterData> EncounterParty { get; set; } = new();
        /// <summary>The groups a random encounter picks among; empty = fall back to <see cref="EncounterParty"/> as the only group.</summary>
        [Export] public Godot.Collections.Array<Saganrpg.Data.EncounterGroup> EncounterGroups { get; set; } = new();

        /// <summary>The map's random-encounter groups: <see cref="EncounterGroups"/>, else <see cref="EncounterParty"/> as one group, else none.</summary>
        public IReadOnlyList<IReadOnlyList<Saganrpg.Data.CharacterData>> EncounterGroupsOrSingle()
        {
            if (EncounterGroups.Count > 0)
                return EncounterGroups.Select(g => (IReadOnlyList<Saganrpg.Data.CharacterData>)(g?.Members.ToList() ?? new List<Saganrpg.Data.CharacterData>())).ToList();
            if (EncounterParty.Count > 0) return new[] { (IReadOnlyList<Saganrpg.Data.CharacterData>)EncounterParty.ToList() };
            return new List<IReadOnlyList<Saganrpg.Data.CharacterData>>();
        }

        /// <summary>The Ship of the Imagination's bridge: its tiles are lit or dim by <see cref="Game.ShipPowered"/>, a starfield
        /// drifts behind the window, and its random fights stop once the ship is powered.</summary>
        [Export] public bool IsShipBridge { get; set; }
        /// <summary>Ground the airship may never land on, whether or not the ship is there: rects that follow the ship's
        /// picture (head, stalk, base) where it stands on the map, and its doorstep. Empty = none.</summary>
        [Export] public Godot.Collections.Array<Rect2I> NoLandZones { get; set; } = new();

        /// <summary><see cref="NoLandZones"/> as rects.</summary>
        public IReadOnlyList<RectI> NoLanding => NoLandZones.Select(z => new RectI(z.Position.X, z.Position.Y, z.Size.X, z.Size.Y)).ToList();

        /// <summary>Random fights can start here now: the map has groups, and it isn't the powered ship (the ship is yours then).</summary>
        public bool RandomFightsActive() =>
            EncounterGroupsOrSingle().Count > 0 && !(IsShipBridge && Game.Instance?.ShipPowered == true);

        public Node2D? Actors => GetNodeOrNull<Node2D>(ActorsNodeName);

        /// <summary>The pre-rendered world area this map is made of, if it is one (the new overworld).</summary>
        public WorldArea? Area => GetNodeOrNull<WorldArea>(WorldArea.NodeName);

        /// <summary>Runtime collision; filled by <see cref="Activate"/>.</summary>
        public CollisionWorld Collision { get; } = new();

        /// <summary>The map's tile size (the grid of its tile layers): 24 or 48.</summary>
        public Vector2I TileSize =>
            GetChildren().OfType<TileMapLayer>().Select(l => l.TileSet?.TileSize).FirstOrDefault(s => s != null) ?? new Vector2I(24, 24);

        readonly List<Movable> _movables = new();
        bool _active;

        IEnumerable<MapObject> MapObjects => Actors?.GetChildren().OfType<MapObject>() ?? Enumerable.Empty<MapObject>();

        /// <summary>Make the map playable: lay out its world area (if any), register blockers (collidable layer cells, the
        /// map border, every map object), spawn NPC characters and add the background.</summary>
        public void Activate()
        {
            if (_active) return;
            _active = true;

            Area?.Activate(this);

            foreach (var name in CollidableLayers)
            {
                var layer = GetNodeOrNull<TileMapLayer>(name);
                if (layer == null) { GD.PushWarning($"{MapName}: collidable layer '{name}' not found"); continue; }
                var ts = layer.TileSet?.TileSize ?? TileSize;
                foreach (var c in layer.GetUsedCells())
                    Collision.Add(new RectI(c.X * ts.X, c.Y * ts.Y, ts.X, ts.Y), BlockerKind.Solid, null);
            }

            int w = PixelSize.X, h = PixelSize.Y, t = BorderThickness;
            Collision.Add(new RectI(-t, -t, w + 2 * t, t), BlockerKind.Solid, null);
            Collision.Add(new RectI(-t, h, w + 2 * t, t), BlockerKind.Solid, null);
            Collision.Add(new RectI(-t, 0, t, h), BlockerKind.Solid, null);
            Collision.Add(new RectI(w, 0, t, h), BlockerKind.Solid, null);

            foreach (var obj in MapObjects.ToList())
            {
                if (IsAwayShipPart(obj))
                {
                    Detach(obj);
                    continue;
                }
                if (obj is PickupObject taken && Game.Instance?.TakenPickups.Contains(Game.PickupKey(MapName, taken)) == true)
                {
                    Detach(taken);
                    continue;
                }
                if (obj is NpcSpawn gone && Game.Instance?.DefeatedNpcs.Contains(Game.NpcKey(MapName, gone)) == true)
                {
                    Detach(gone);
                    continue;
                }
                if (obj is AirshipObject && Game.Instance?.AirshipSpot is { } spot && spot.Map == MapName)
                    obj.Position = spot.TopLeft;
                if (obj.Blocker is { } kind)
                    obj.CollisionHandle = Collision.Add(obj.BlockerRect, kind, obj);
                // the console's chair is a second Console blocker: bumping it uses the console too
                if (obj is ConsoleObject console)
                    Collision.Add(console.ChairRect, BlockerKind.Console, console);
                if (obj is Movable m) _movables.Add(m);
                if (obj is BoxObject box && Game.Instance?.OpenedBoxes.Contains(Game.BoxKey(MapName, box)) == true)
                    box.SetOpened();
                if (obj is NpcSpawn spawn && spawn.Character != null)
                {
                    // NPCs stand still (master never implemented "wander"); the spawn's blocker is theirs.
                    var npc = MapCharacter.Create(spawn.Character);
                    npc.Position = spawn.Position;
                    npc.World = Collision;
                    Actors!.AddChild(npc);
                    spawn.Spawned = npc;
                }
            }

            if (IsShipBridge)
            {
                var stars = new Sprite2D
                {
                    Name = "Stars",
                    Texture = GD.Load<Texture2D>(StarsPath),
                    Centered = false,
                    ZIndex = -100,
                    // Created dimmed, then lit by ApplyShipLighting. Once, in windowed captures of a bridge that loaded already powered,
                    // a default-white starfield showed over the floor tiles (hiding it, or changing its modulate, brought the floor back).
                    // The cause was never found: it has not come back since, not with the default white (14 windowed runs, loaded powered,
                    // with and without a dark load before, sampled by frame and by timer), so this is kept as a harmless guard. Stacking is
                    // right by construction (z -100 / -99 against the tiles' 0). UiShots samples a floor pixel to catch a recurrence.
                    Modulate = new Color(DimStars, DimStars, DimStars),
                    TextureRepeat = CanvasItem.TextureRepeatEnum.Enabled,
                    RegionEnabled = true,
                    RegionRect = new Rect2(0, 0, PixelSize.X, PixelSize.Y),
                };
                AddChild(stars);
                MoveChild(stars, 0);
                _stars = stars;
                // The window shows the galaxy once powered; the tiles are clear only inside the glass, so a picture a little bigger
                // than the glass sits behind them, in front of the stars. The ScreenPicture marker is its top-left.
                var galaxy = new Sprite2D
                {
                    Name = "Galaxy",
                    Texture = GD.Load<Texture2D>(GalaxyPath),
                    Centered = false,
                    ZIndex = -99,
                    Position = GetNodeOrNull<Node2D>("ScreenPicture")?.Position ?? Vector2.Zero,
                };
                AddChild(galaxy);
                MoveChild(galaxy, 1);
                _galaxy = galaxy;
                ApplyShipLighting();
            }

            if (!string.IsNullOrEmpty(BackgroundPath))
            {
                var bg = new Sprite2D
                {
                    Name = "Background",
                    Texture = GD.Load<Texture2D>(BackgroundPath),
                    Centered = false,
                    ZIndex = -100,
                };
                AddChild(bg);
                MoveChild(bg, 0);
            }
        }

        const string StarsPath = "res://assets/backgrounds/ship_stars.png";
        const string GalaxyPath = "res://assets/backgrounds/ship_galaxy.png";
        /// <summary>How bright the starfield is behind the window while the ship is unpowered.</summary>
        public const float DimStars = 0.55f;
        /// <summary>The window's starfield drifts this many pixels a second.</summary>
        public const float StarDrift = 6f;
        const int StarsSize = 480;
        Sprite2D? _stars;
        Sprite2D? _galaxy;
        float _starX, _starY;

        public override void _Process(double delta)
        {
            if (_stars == null) return;
            // Each axis wraps by the texture's own size (it repeats), so nothing pops when one wraps.
            _starX = (_starX + StarDrift * (float)delta) % StarsSize;
            _starY = (_starY + StarDrift / 2 * (float)delta) % StarsSize;
            _stars.RegionRect = new Rect2(_starX, _starY, PixelSize.X, PixelSize.Y);
        }

        /// <summary>The ship's outside, or its door, when the ship stands somewhere else.</summary>
        bool IsAwayShipPart(MapObject obj)
        {
            var at = Game.Instance?.ShipAt ?? ShipPlace.Moon;
            return obj switch
            {
                ShipObject ship => ship.Place != at,
                Portal { ShipDoor: true } door when door.Destination != "" => ShipRules.MapOf(at) != MapName,
                _ => false,
            };
        }

        /// <summary>First atlas row of the bridge's dim tiles (assets/tileset.png), how many rows the set has, and how far the lit twins are:
        /// 12 rows (204 tiles) down. The dim set is rows 49-60, the lit set rows 61-72.</summary>
        public const int DimRow = 49, DimRows = 12, LitRowOffset = 12;

        /// <summary>Lights or darkens the whole bridge to match <see cref="Game.ShipPowered"/>: every tile is swapped to its dim or lit twin
        /// (the light is baked into the tiles: lit index = dim index + 204), every <see cref="IShipLit"/> object is refreshed (console, floor
        /// display), the galaxy shows in the window only when powered and the starfield behind it is dimmed when not. Call it when the ship
        /// powers up while you are aboard.</summary>
        public void ApplyShipLighting()
        {
            if (!IsShipBridge) return;
            bool powered = Game.Instance?.ShipPowered == true;
            foreach (var layer in GetChildren().OfType<TileMapLayer>())
                foreach (var c in layer.GetUsedCells())
                {
                    if (layer.GetCellSourceId(c) != 1) continue;
                    var a = layer.GetCellAtlasCoords(c);
                    int from = powered ? DimRow : DimRow + LitRowOffset;
                    if (a.Y < from || a.Y >= from + DimRows) continue;
                    layer.SetCell(c, 1, new Vector2I(a.X, a.Y + (powered ? LitRowOffset : -LitRowOffset)));
                }
            if (Actors != null)
                foreach (var lit in Actors.GetChildren().OfType<IShipLit>()) lit.Refresh();
            if (_galaxy != null) _galaxy.Visible = powered;
            if (_stars != null) _stars.Modulate = powered ? Colors.White : new Color(DimStars, DimStars, DimStars);
        }

        /// <summary>Removes a beaten NPC from the live map: its blocker, its character and the spawn itself.</summary>
        public void RemoveNpc(NpcSpawn s)
        {
            if (s.CollisionHandle != 0) Collision.Remove(s.CollisionHandle);
            s.CollisionHandle = 0;
            if (s.Spawned != null) Detach(s.Spawned);
            s.Spawned = null;
            Detach(s);
        }

        /// <summary>Removes a taken pickup from the live map: its blocker and the picture.</summary>
        public void RemovePickup(PickupObject p)
        {
            if (p.CollisionHandle != 0) Collision.Remove(p.CollisionHandle);
            p.CollisionHandle = 0;
            Detach(p);
        }

        static void Detach(Node n)
        {
            n.GetParent()?.RemoveChild(n);
            n.QueueFree();
        }

        /// <summary>Where the party arrives: the PlayerStart if <paramref name="arrivalId"/> is null, else the Portal
        /// with that Id (falling back to the PlayerStart), pushed out one character size to a free side so the
        /// party doesn't walk straight back in. A PlayerStart whose spot is blocked (e.g. the airship landed on it)
        /// is pushed out the same way; party characters' own blockers don't count. <paramref name="feet"/> is the arriving character's collision box
        /// relative to its top-left (default: a 48x48 character's whole box).</summary>
        public Vector2I ArrivalPoint(string? arrivalId, RectI? feet = null, Vector2I? characterSize = null)
        {
            var f = feet ?? new RectI(0, 0, 48, 48);
            var size = characterSize ?? new Vector2I(48, 48);
            var start = MapObjects.OfType<PlayerStart>().FirstOrDefault();

            Portal? portal = null;
            if (arrivalId != null)
                portal = MapObjects.OfType<Portal>().FirstOrDefault(p => p.Id == arrivalId);
            if (portal == null && start != null)
            {
                var sp = ToPixel(start.Position);
                if (IsFree(f.Offset(sp.X, sp.Y))) return sp;
                // Something stands on the start (the airship can land there): step off it like a portal arrival.
                return PushedOut(sp, start.Size, f, size, $"PlayerStart '{start.Id}'");
            }
            // No PlayerStart either (e.g. "test"): arrive by the map's first portal.
            portal ??= MapObjects.OfType<Portal>().FirstOrDefault();
            if (portal == null) return Vector2I.Zero;
            return PushedOut(ToPixel(portal.Position), portal.Size, f, size, $"arrival '{arrivalId ?? portal.Id}' (portal '{portal.Id}')");
        }

        /// <summary>The first free spot one character size below, above, right or left of the object at
        /// <paramref name="pos"/> (size <paramref name="objSize"/>), centred on it; all blocked: the one below.</summary>
        Vector2I PushedOut(Vector2I pos, Vector2I objSize, RectI f, Vector2I size, string what)
        {
            int cx = pos.X + objSize.X / 2 - (f.X + f.W / 2);
            int cy = pos.Y + objSize.Y / 2 - (f.Y + f.H / 2);
            var candidates = new[]
            {
                new Vector2I(cx, pos.Y + size.Y),  // below
                new Vector2I(cx, pos.Y - size.Y),  // above
                new Vector2I(pos.X + size.X, cy),  // right
                new Vector2I(pos.X - size.X, cy),  // left
            };
            foreach (var c in candidates)
                if (IsFree(f.Offset(c.X, c.Y))) return c;
            GD.PushWarning($"{MapName}: every side of the {what} is blocked; using the first");
            return candidates[0];
        }

        /// <summary>No blocker in <paramref name="r"/> but the party's own (a character already standing here).</summary>
        bool IsFree(RectI r) => !Collision.Hits(r).Any(h => h.Tag is not MapCharacter);

        /// <summary>Master's startMove: push <paramref name="movable"/> one map tile in <paramref name="dir"/> if the
        /// spot is free. Returns whether it started moving.</summary>
        public bool TryPush(Movable movable, Direction dir)
        {
            if (movable.IsMoving) return false;
            var ts = TileSize;
            var delta = dir switch
            {
                Direction.Up => new Vector2I(0, -ts.Y),
                Direction.Down => new Vector2I(0, ts.Y),
                Direction.Left => new Vector2I(-ts.X, 0),
                _ => new Vector2I(ts.X, 0),
            };
            var dest = movable.BlockerRect.Offset(delta.X, delta.Y);
            if (Collision.Hits(dest).Any(h => h.Handle != movable.CollisionHandle)) return false;
            movable.StartMove(delta);
            return true;
        }

        /// <summary>One world tick for the map itself (sliding movables).</summary>
        public void Tick()
        {
            foreach (var m in _movables) m.TickMove(Collision);
        }

        static Vector2I ToPixel(Vector2 p) => new(Mathf.RoundToInt(p.X), Mathf.RoundToInt(p.Y));
    }
}
