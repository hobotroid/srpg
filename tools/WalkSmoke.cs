#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;
using Saganrpg.Data;
using Saganrpg.World;
using Saganrpg.World.Objects;

namespace Saganrpg.Tools
{
    /// <summary>Headless check of the walkable world runtime. Drives PlayerController.SimulateTick instead
    /// of real input. Prints VERIFY OK and exits 0, else exits 1.</summary>
    public partial class WalkSmoke : Node
    {
        int _failures;
        Game _game = null!;
        PlayerController _player = null!;
        Camera2D _camera = null!;
        readonly List<string> _mapChanges = new();
        readonly List<MapObject> _interactions = new();

        public override void _Ready()
        {
            try { Run(); }
            catch (Exception e) { Fail("exception: " + e); }
            GD.Print(_failures == 0 ? "VERIFY OK" : $"VERIFY FAILED ({_failures})");
            GetTree().Quit(_failures == 0 ? 0 : 1);
        }

        void Fail(string msg) { _failures++; GD.PrintErr("FAIL: " + msg); }
        void Check(bool ok, string msg) { if (!ok) Fail(msg); }

        MapCharacter Leader => _game.PartyActors[0];
        MapCharacter Phil => _game.PartyActors[1];
        GameMap Map => _game.CurrentMap!;

        static IEnumerable<T> Objects<T>(GameMap m) where T : Node =>
            m.Actors?.GetChildren().OfType<T>() ?? Enumerable.Empty<T>();

        void Run()
        {
            _game = Game.Instance ?? throw new InvalidOperationException("Game autoload missing");
            _game.MapChanged += name => _mapChanges.Add(name);
            _game.InteractRequested += target => _interactions.Add(target);

            var main = GD.Load<PackedScene>("res://World/Main.tscn").Instantiate<Main>();
            AddChild(main);
            _player = main.GetNode<PlayerController>("PlayerController");
            _player.SetPhysicsProcess(false); // only simulated ticks from here on
            _camera = main.GetNode<Camera2D>("Camera2D");

            Boot();
            WalkDown();
            FollowerLag();
            Door();
            PortalSmoke();
            SmallMapCamera();
            Trolley();
            Interaction();
            InputLockAndAccept();
            Reachability();
            DefeatedNpcNotSpawned();
            RemoveNpcOnLiveMap();
            BossSortsByItsBase();
            NewGameResets();
            DebugKeyRequestsEncounter();
            DebugKeyNotWhileLocked();
            ViewIs43WhenHeadless();
            WideCameraShowsMore();
            CameraStopsAtWideEdges();
            CastleCentred();
            DungeonCentredSidewaysAtUltrawide();
            ResizeMovesCamera();
            PanClampsToWideView();
        }

        static readonly Vector2I Wide169 = new(1920, 1080);
        static readonly Vector2I Wide219 = new(2560, 1080);
        /// <summary>The view width Godot gives at those windows. The exact widths are 853.33 and 1137.78, but the root
        /// viewport keeps its 2D size override as whole pixels, so GetVisibleRect is 853 and 1137 (measured, Godot 4.8).</summary>
        const int View169 = 853, View219 = 1137;

        /// <summary>Runs <paramref name="body"/> with the window at <paramref name="size"/>, then puts it back to 640x480.</summary>
        void AtWindowSize(Vector2I size, Action body)
        {
            try
            {
                GetTree().Root.Size = size;
                body();
            }
            finally { GetTree().Root.Size = Game.BaseView; }
        }

        /// <summary>The camera offset CameraMath gives for the leader on the current map at the current view size.</summary>
        Vector2 ExpectedCamera()
        {
            var lp = Leader.PixelPos;
            var (sx, sy) = CameraMath.Scroll(lp.X + Leader.Data.Width / 2, lp.Y + Leader.Data.Height / 2,
                Map.PixelSize.X, Map.PixelSize.Y, Mathf.CeilToInt(_game.ViewSize.X), Mathf.CeilToInt(_game.ViewSize.Y));
            return new Vector2(sx, sy);
        }

        /// <summary>Puts the leader's centre at (<paramref name="cx"/>, <paramref name="cy"/>).</summary>
        void PlaceLeaderCentre(int cx, int cy) =>
            _game.PlaceParty(new Vector2I(cx - Leader.Data.Width / 2, cy - Leader.Data.Height / 2), Direction.Down);

        void ViewIs43WhenHeadless()
        {
            Check(_game.ViewSize == new Vector2(640, 480), $"ViewIs43WhenHeadless: view {_game.ViewSize}");
        }

        void WideCameraShowsMore()
        {
            _game.ChangeMap("mode7");
            Check(Map.PixelSize == new Vector2I(2400, 2400), $"WideCameraShowsMore: mode7 is {Map.PixelSize}");
            PlaceLeaderCentre(Map.PixelSize.X / 2, Map.PixelSize.Y / 2);
            AtWindowSize(Wide169, () =>
            {
                _player.SimulateTick(null);
                Check(_game.ViewSize == new Vector2(View169, 480),
                    $"WideCameraShowsMore: view {_game.ViewSize}");
                var lp = Leader.PixelPos;
                var (sx, sy) = CameraMath.Scroll(lp.X + Leader.Data.Width / 2, lp.Y + Leader.Data.Height / 2, 2400, 2400, View169, 480);
                Check(_camera.Offset == new Vector2(sx, sy), $"WideCameraShowsMore: offset {_camera.Offset}, expected ({sx},{sy})");
            });
        }

        void CameraStopsAtWideEdges()
        {
            _game.ChangeMap("mode7");
            PlaceLeaderCentre(Map.PixelSize.X - Leader.Data.Width / 2 - 1, Map.PixelSize.Y / 2);
            AtWindowSize(Wide169, () =>
            {
                _player.SimulateTick(null);
                Check(_camera.Offset.X == 2400 - View169, $"CameraStopsAtWideEdges: offset {_camera.Offset}, expected X {2400 - View169}");
            });
        }

        void CastleCentred()
        {
            _game.ChangeMap("castle");
            Check(_camera.Offset == new Vector2(-80, 0), $"CastleCentred: 4:3 offset {_camera.Offset}");
            AtWindowSize(Wide169, () =>
            {
                _player.SimulateTick(null);
                Check(_camera.Offset.X == -((View169 - 480) / 2), $"CastleCentred: 16:9 offset {_camera.Offset}, expected X {-((View169 - 480) / 2)}");
            });
        }

        void DungeonCentredSidewaysAtUltrawide()
        {
            _game.ChangeMap("dungeon");
            AtWindowSize(Wide219, () =>
            {
                int view = Mathf.CeilToInt(_game.ViewSize.X);
                Check(view == View219, $"DungeonCentredSidewaysAtUltrawide: view {_game.ViewSize}");
                // Start near the top so there is room to scroll down.
                var top = Leader.PixelPos;
                PlaceLeaderCentre(top.X + Leader.Data.Width / 2, 200);
                _player.SimulateTick(null);
                var before = _camera.Offset;
                Check(before.X < 0 && before.X == -((view - Map.PixelSize.X) / 2),
                    $"DungeonCentredSidewaysAtUltrawide: offset {before}, view {view}, map {Map.PixelSize}");
                for (int t = 0; t < 20; t++) _player.SimulateTick(Direction.Down);
                Check(_camera.Offset.Y > before.Y && _camera.Offset.X == before.X,
                    $"DungeonCentredSidewaysAtUltrawide: after walking down {_camera.Offset}, before {before}");
            });
        }

        void ResizeMovesCamera()
        {
            _game.ChangeMap("mode7");
            PlaceLeaderCentre(Map.PixelSize.X / 2, Map.PixelSize.Y / 2);
            var at43 = _camera.Offset;
            AtWindowSize(Wide169, () =>
            {
                var expected = ExpectedCamera();
                Check(_camera.Offset == expected && expected != at43, $"ResizeMovesCamera: offset {_camera.Offset}, expected {expected} (4:3 was {at43})");
            });
            Check(_camera.Offset == at43, $"ResizeMovesCamera: back at 4:3 offset {_camera.Offset}, expected {at43}");
        }

        void PanClampsToWideView()
        {
            _game.ChangeMap("mode7");
            PlaceLeaderCentre(Map.PixelSize.X / 2, Map.PixelSize.Y / 2);
            AtWindowSize(Wide169, () =>
            {
                _player.PanCamera(5000, 0);
                Check(_player.CameraFree && _camera.Offset.X == 2400 - View169, $"PanClampsToWideView: offset {_camera.Offset}, expected X {2400 - View169}");
            });
            // at 4:3 the pan can go further; widening the window pulls it back inside the map
            _player.PanCamera(5000, 0);
            Check(_camera.Offset.X == 2400 - 640, $"PanClampsToWideView: 4:3 offset {_camera.Offset}, expected X {2400 - 640}");
            AtWindowSize(Wide169, () =>
                Check(_player.CameraFree && _camera.Offset.X == 2400 - View169, $"PanClampsToWideView: re-clamp on resize {_camera.Offset}"));

            _game.ChangeMap("castle");
            AtWindowSize(Wide169, () =>
            {
                _player.PanCamera(100, 100);
                Check(_camera.Offset == new Vector2(-((View169 - 480) / 2), 0), $"PanClampsToWideView: castle pan offset {_camera.Offset}");
                _player.PanCamera(-300, -300);
                Check(_camera.Offset == new Vector2(-((View169 - 480) / 2), 0), $"PanClampsToWideView: castle pan back offset {_camera.Offset}");
            });
        }

        static bool Freed(Node? n) => n == null || !GodotObject.IsInstanceValid(n) || n.IsQueuedForDeletion();

        static NpcSpawn Townsman(GameMap m) => Objects<NpcSpawn>(m).First(n => n.Character?.Id == "townsman");

        bool NpcBlockerAt(RectI rect) => Map.Collision.Hits(rect).Any(h => h.Kind == BlockerKind.Npc);

        void DefeatedNpcNotSpawned()
        {
            _game.NewGame();
            _game.ChangeMap("mode7");
            var spawn = Townsman(Map);
            var rect = spawn.BlockerRect;
            Check(NpcBlockerAt(rect), "DefeatedNpcNotSpawned: townsman should block before defeat");
            _game.DefeatedNpcs.Add(Game.NpcKey("mode7", spawn));
            Check(Game.NpcKey("mode7", spawn) == "mode7:Npc_townsman", $"NpcKey {Game.NpcKey("mode7", spawn)}");
            _game.ChangeMap("mode7");
            Check(!Objects<NpcSpawn>(Map).Any(n => n.Character?.Id == "townsman"), "defeated townsman spawn still present");
            Check(!Objects<MapCharacter>(Map).Any(c => c.Data.Id == "townsman"), "defeated townsman character still present");
            Check(!NpcBlockerAt(rect), "defeated townsman still blocks");
            Check(Objects<NpcSpawn>(Map).Any(n => n.Character?.Id == "joshua"), "joshua missing");
            _game.DefeatedNpcs.Clear();
        }

        void RemoveNpcOnLiveMap()
        {
            _game.ChangeMap("mode7");
            var spawn = Townsman(Map);
            var rect = spawn.BlockerRect;
            var spawned = spawn.Spawned;
            Check(spawned != null && NpcBlockerAt(rect), "RemoveNpc: townsman not live before removal");
            Map.RemoveNpc(spawn);
            Check(!NpcBlockerAt(rect), "RemoveNpc: blocker remains");
            Check(Freed(spawned), "RemoveNpc: character not freed");
            Check(Freed(spawn), "RemoveNpc: spawn not freed");
        }

        /// <summary>A boss is drawn by its base (the top of its bottom 48 px, where its blocker starts), not its top: the
        /// leader just above Flitch's blocker is behind his art, just below it is in front.</summary>
        void BossSortsByItsBase()
        {
            _game.ChangeMap("test");
            var spawn = Objects<NpcSpawn>(Map).First(n => n.Character?.Id == "flitch");
            var flitch = spawn.Spawned!;
            var rect = spawn.BlockerRect;
            var f = Leader.FeetLocal;
            int x = rect.X + rect.W / 2 - (f.X + f.W / 2);
            _game.PlaceParty(new Vector2I(x, rect.Y - (f.Y + f.H) - 2), Direction.Down);
            float boss = flitch.Sprite.GlobalPosition.Y, above = Leader.Sprite.GlobalPosition.Y;
            Check(boss > above, $"BossSort: leader above Flitch's base sorts at {above}, Flitch at {boss}: he should draw in front");
            Check(Mathf.IsEqualApprox(boss, rect.Y), $"BossSort: Flitch sorts at {boss}, expected his blocker's top {rect.Y}");
            _game.PlaceParty(new Vector2I(x, rect.Y + rect.H - f.Y + 2), Direction.Up);
            float below = Leader.Sprite.GlobalPosition.Y;
            Check(boss < below, $"BossSort: leader below Flitch's base sorts at {below}, Flitch at {boss}: the leader should draw in front");
            Check(flitch.Sprite.Position.Y + flitch.Sprite.Offset.Y == 0, "BossSort: Flitch's art moved");
            Check(flitch.GlobalPosition.Y == spawn.Position.Y, "BossSort: Flitch moved");
        }

        void NewGameResets()
        {
            _game.Party.Hp["carl"] = 1;
            _game.Party.Inventory.Clear();
            _game.OpenedBoxes.Add("mode7:Box_x");
            _game.DefeatedNpcs.Add("mode7:Npc_townsman");
            _game.ChangeMap("mode7");
            _game.NewGame();
            Check(Map.MapName == "plane2", $"NewGame map {Map.MapName}");
            var start = Objects<PlayerStart>(Map).First();
            Check(Leader.PixelPos == (Vector2I)start.Position, $"NewGame leader {Leader.PixelPos} not at start {start.Position}");
            Check(_game.Party.Hp["carl"] == _game.Party.Members[0].Hp, "NewGame Hp not reset");
            Check(_game.Party.Inventory.GetValueOrDefault(6) == 1 && _game.Party.Inventory.GetValueOrDefault(3) == 1, "NewGame inventory not boot");
            Check(_game.OpenedBoxes.Count == 0 && _game.DefeatedNpcs.Count == 0, "NewGame sets not empty");
            Check(_game.PartyActors.Count == 2 && _game.PartyActors[0].Data == _game.Party.Members[0] && _game.PartyActors[1].Data == _game.Party.Members[1],
                "NewGame party actors do not match the new party");
            Check(_game.PartyActors.All(a => a.GetParent() == Map.Actors), "NewGame party actors not on the map");
            LeaderDrawsLast("NewGame");
            _player.SimulateTick(null);
        }

        void DebugKeyRequestsEncounter()
        {
            int n = 0;
            void Handler(IReadOnlyList<CharacterData> _) => n++;
            _game.DebugFightRequested += Handler;
            Check(!_game.InputLocked, "DebugKey: input locked at start");
            _player.DebugEncounterPressed();
            _player.DebugEncounterReleased();
            Check(n == 1, $"DebugKey: requests {n}, expected 1");
            _player.DebugEncounterReleased(); // release without a press does nothing
            Check(n == 1, $"DebugKey: bare release requested ({n})");
            _game.DebugFightRequested -= Handler;
        }

        void DebugKeyNotWhileLocked()
        {
            int n = 0;
            void Handler(IReadOnlyList<CharacterData> _) => n++;
            _game.DebugFightRequested += Handler;
            _game.InputLocked = true;
            _player.DebugEncounterPressed();
            _player.DebugEncounterReleased();
            Check(n == 0, $"DebugKeyNotWhileLocked: locked press requested ({n})");
            _player.DebugEncounterPressed();        // pressed while locked, unlocked before the release
            _game.InputLocked = false;
            _player.DebugEncounterReleased();
            Check(n == 0, $"DebugKeyNotWhileLocked: press begun while locked requested ({n})");
            _game.DebugFightRequested -= Handler;
        }

        /// <summary>Every map can be reached on foot from the boot map: a BFS over (map, arrival) states, where each
        /// state's portals count only if a flood fill of the leader's walking from the arrival point touches them.
        /// Also checks that every portal of every reached map is touchable on foot from some arrival.</summary>
        void Reachability()
        {
            var queue = new Queue<(string Map, string? Arrival)>();
            var seen = new HashSet<(string, string?)>();
            var touched = new Dictionary<string, HashSet<string>>();
            queue.Enqueue(("plane2", null));
            seen.Add(("plane2", null));
            while (queue.Count > 0)
            {
                var (mapName, arrival) = queue.Dequeue();
                _game.ChangeMap(mapName, arrival);
                var reach = FloodFill(Map.Collision, Leader.FeetLocal, Leader.PixelPos, Leader.Data.Speed, Leader.CollisionHandle);
                if (!touched.TryGetValue(mapName, out var set)) touched[mapName] = set = new HashSet<string>();
                foreach (var portal in reach.Portals.OfType<Portal>())
                {
                    set.Add(portal.Id);
                    var next = portal.Target();
                    if (seen.Add(next)) queue.Enqueue(next);
                }
                GD.Print($"reach {mapName} (arrival {arrival ?? "start"} at {Leader.PixelPos}): {reach.Visited.Count} spots, portals [{string.Join(",", reach.Portals.OfType<Portal>().Select(p => p.Id))}]");
            }
            var missing = MapList.Names.Where(m => !touched.ContainsKey(m) && !MapList.DebugOnly.Contains(m)).ToList();
            Check(missing.Count == 0, $"maps not reachable on foot from plane2: [{string.Join(",", missing)}]");
            foreach (var (mapName, ids) in touched)
            {
                _game.ChangeMap(mapName);
                foreach (var p in Objects<Portal>(Map))
                    Check(ids.Contains(p.Id), $"{mapName}/{p.Id}: not touchable on foot from any arrival");
            }
        }

        /// <summary>Every top-left the walker reaches from <paramref name="start"/> stepping <paramref name="speed"/> px
        /// at a time (exactly MoveRules' lattice), and the portal tags it walks into. Blockers other than the walker's
        /// own (<paramref name="selfHandle"/>) stop it; portals are entered, not walked through.</summary>
        public static (HashSet<Vector2I> Visited, HashSet<object> Portals) FloodFill(CollisionWorld world, RectI feet, Vector2I start, int speed, int selfHandle)
        {
            // Bucket blockers by 96px cells: CollisionWorld.Hits is linear and maps have thousands of tile blockers.
            const int cell = 96;
            var buckets = new Dictionary<(int, int), List<(RectI Rect, BlockerKind Kind, object? Tag)>>();
            foreach (var h in world.All())
            {
                if (h.Handle == selfHandle) continue;
                for (int cx = FloorDiv(h.Rect.X, cell); cx <= FloorDiv(h.Rect.X + h.Rect.W - 1, cell); cx++)
                    for (int cy = FloorDiv(h.Rect.Y, cell); cy <= FloorDiv(h.Rect.Y + h.Rect.H - 1, cell); cy++)
                    {
                        if (!buckets.TryGetValue((cx, cy), out var list)) buckets[(cx, cy)] = list = new();
                        list.Add((h.Rect, h.Kind, h.Tag));
                    }
            }

            var visited = new HashSet<Vector2I> { start };
            var portals = new HashSet<object>();
            var queue = new Queue<Vector2I>();
            queue.Enqueue(start);
            var steps = new[] { new Vector2I(0, -speed), new Vector2I(0, speed), new Vector2I(-speed, 0), new Vector2I(speed, 0) };
            while (queue.Count > 0)
            {
                var p = queue.Dequeue();
                foreach (var s in steps)
                {
                    var n = p + s;
                    if (visited.Contains(n)) continue;
                    var probe = feet.Offset(n.X, n.Y);
                    bool blocked = false;
                    for (int cx = FloorDiv(probe.X, cell); cx <= FloorDiv(probe.X + probe.W - 1, cell); cx++)
                        for (int cy = FloorDiv(probe.Y, cell); cy <= FloorDiv(probe.Y + probe.H - 1, cell); cy++)
                            if (buckets.TryGetValue((cx, cy), out var list))
                                foreach (var b in list)
                                    if (b.Rect.Intersects(probe))
                                    {
                                        blocked = true;
                                        if (b.Kind == BlockerKind.Portal && b.Tag != null) portals.Add(b.Tag);
                                    }
                    if (blocked) continue;
                    visited.Add(n);
                    queue.Enqueue(n);
                }
            }
            return (visited, portals);
        }

        static int FloorDiv(int a, int b) => a >= 0 ? a / b : -((-a + b - 1) / b);

        void Boot()
        {
            Check(_game.CurrentMap?.MapName == "plane2", $"boot map {_game.CurrentMap?.MapName}");
            var start = Objects<PlayerStart>(Map).FirstOrDefault();
            Check(start != null && Leader.PixelPos == (Vector2I)start.Position, $"leader {Leader.PixelPos} not at PlayerStart {start?.Position}");
            int party = Objects<MapCharacter>(Map).Count(c => _game.PartyActors.Contains(c));
            Check(party == 2, $"party characters in Actors: {party}");
            LeaderDrawsLast("boot");
            Check(_mapChanges.SequenceEqual(new[] { "plane2" }), $"boot MapChanged [{string.Join(",", _mapChanges)}]");
            _mapChanges.Clear();
            Check(Leader.Data.Id == "carl" && Phil.Data.Id == "phillip lasko", $"party {Leader.Data.Id},{Phil.Data.Id}");
            Check(_game.Party.Equipment["carl"]["L. Hand"] == 3 && _game.Party.Equipment["phillip lasko"]["L. Hand"] == 4, "boot equipment");
            Check(_game.Party.Inventory.GetValueOrDefault(6) == 1 && _game.Party.Inventory.GetValueOrDefault(3) == 1, "boot inventory");
        }

        /// <summary>The leader must be the last party child of Actors (it draws over followers on the same pixel).</summary>
        void LeaderDrawsLast(string when)
        {
            int li = Leader.GetIndex();
            foreach (var f in _game.PartyActors.Skip(1))
                Check(li > f.GetIndex(), $"{when}: leader index {li} not after follower {f.Data.Id} index {f.GetIndex()}");
        }

        void WalkDown()
        {
            int startY = Leader.PixelPos.Y, lastY = startY, lastChange = -1;
            for (int t = 0; t < 200 && _mapChanges.Count == 0; t++)
            {
                _player.SimulateTick(Direction.Down);
                var p = Leader.PixelPos;
                Check(p.X >= 0 && p.Y >= 0 && p.X < Map.PixelSize.X && p.Y < Map.PixelSize.Y, $"leader left the map: {p}");
                if (p.Y != lastY) { lastChange = t; lastY = p.Y; }
            }
            GD.Print($"walk down: y {startY} -> {lastY}, last change at tick {lastChange}");
            Check(_mapChanges.Count == 0, $"walking down changed map to {string.Join(",", _mapChanges)}");
            Check(lastY > startY, $"leader y did not increase ({startY} -> {lastY})");
            Check(lastChange >= 0 && lastChange < 190, $"leader never stopped (last y change at tick {lastChange})");
        }

        void FollowerLag()
        {
            _game.ChangeMap("plane2");
            var start = Objects<PlayerStart>(Map).First();
            _game.PlaceParty((Vector2I)start.Position + new Vector2I(0, -24), Direction.Up);
            // Walk up a bit, then left/right along the aisle, recording every moving tick.
            var history = new List<Vector2I>();
            var dirs = new[] { Direction.Up, Direction.Up, Direction.Down, Direction.Down };
            int moving = 0;
            for (int t = 0; t < 40; t++)
            {
                var d = dirs[(t / 10) % dirs.Length];
                var before = Leader.PixelPos;
                _player.SimulateTick(d);
                if (Leader.PixelPos != before) { history.Add(Leader.PixelPos); moving++; }
            }
            Check(moving >= 20, $"only {moving} moving ticks in the follower test");
            if (history.Count > 8)
            {
                var expected = history[history.Count - 1 - 8];
                Check(Phil.PixelPos == expected, $"Phil at {Phil.PixelPos}, expected leader's position 8 moving ticks ago {expected}");
            }
        }

        void Door()
        {
            _game.ChangeMap("plane2");
            _mapChanges.Clear();
            var door = Objects<Portal>(Map).First(p => p.Destination == "mode7");
            var feet = Leader.FeetLocal;
            var dp = (Vector2I)door.Position;
            var above = new Vector2I(dp.X + door.Size.X / 2 - (feet.X + feet.W / 2), dp.Y - (feet.Y + feet.H) - 12);
            _game.PlaceParty(above, Direction.Down);
            for (int t = 0; t < 60 && _mapChanges.Count == 0; t++) _player.SimulateTick(Direction.Down);
            Check(_mapChanges.Count == 1 && Map.MapName == "mode7", $"door: map changes [{string.Join(",", _mapChanges)}], now {Map.MapName}");
            Check((Phil.Position - Leader.Position).Length() <= 1f, $"door: Phil {Phil.Position} vs leader {Leader.Position}");
            LeaderDrawsLast("after map change");
        }

        void PortalSmoke()
        {
            foreach (var mapName in MapList.Names)
            {
                _game.ChangeMap(mapName);
                var portals = Objects<Portal>(Map).Select(p => (p.Name.ToString(), (Vector2I)p.Position, p.Size, p.Target().Map)).ToList();
                foreach (var (name, pos, size, dest) in portals)
                {
                    int tried = 0;
                    foreach (var dir in new[] { Direction.Down, Direction.Up, Direction.Right, Direction.Left })
                    {
                        _game.ChangeMap(mapName);
                        var at = Adjacent(pos, size, dir);
                        if (!Free(at)) continue;
                        tried++;
                        _game.PlaceParty(at, dir);
                        _mapChanges.Clear();
                        for (int t = 0; t < 10 && _mapChanges.Count == 0; t++) _player.SimulateTick(dir);
                        string where = $"{mapName}/{name} walking {dir}";
                        Check(_mapChanges.Count == 1 && Map.MapName == dest, $"{where}: changes [{string.Join(",", _mapChanges)}], now {Map.MapName}, expected {dest}");
                        var feet = Leader.FeetRect;
                        Check(!Objects<Portal>(Map).Any(p => p.BlockerRect.Intersects(feet)), $"{where}: arrived on a portal at {Leader.PixelPos}");
                        Check((Phil.Position - Leader.Position).Length() <= 1f, $"{where}: Phil {Phil.Position} vs leader {Leader.Position}");
                        _mapChanges.Clear();
                        for (int t = 0; t < 30; t++) _player.SimulateTick(null);
                        Check(_mapChanges.Count == 0 && Map.MapName == dest, $"{where}: bounced to {Map.MapName}");
                    }
                    Check(tried > 0, $"{mapName}/{name}: no free side to walk in from");
                    GD.Print($"portal {mapName}/{name} -> {dest}: entered from {tried} side(s)");
                }
            }
        }

        /// <summary>Leader top-left so its feet touch the portal's <paramref name="dir"/>-facing approach side.</summary>
        Vector2I Adjacent(Vector2I pos, Vector2I size, Direction dir)
        {
            var f = Leader.FeetLocal;
            int cx = pos.X + size.X / 2 - (f.X + f.W / 2);
            int cy = pos.Y + size.Y / 2 - (f.Y + f.H / 2);
            return dir switch
            {
                Direction.Down => new Vector2I(cx, pos.Y - (f.Y + f.H)),
                Direction.Up => new Vector2I(cx, pos.Y + size.Y - f.Y),
                Direction.Right => new Vector2I(pos.X - (f.X + f.W), cy),
                _ => new Vector2I(pos.X + size.X - f.X, cy),
            };
        }

        bool Free(Vector2I at) =>
            !Map.Collision.Hits(Leader.FeetLocal.Offset(at.X, at.Y)).Any(h => h.Handle != Leader.CollisionHandle);

        void SmallMapCamera()
        {
            _game.ChangeMap("castle");
            foreach (var d in new[] { Direction.Up, Direction.Right, Direction.Left, Direction.Down })
                for (int t = 0; t < 30; t++) _player.SimulateTick(d);
            Check(_camera.Offset == new Vector2(-80, 0), $"castle camera offset {_camera.Offset}");
            Check(_camera.AnchorMode == Camera2D.AnchorModeEnum.FixedTopLeft, "camera anchor mode");

            // and a big map does scroll
            _game.ChangeMap("plane2");
            _player.SimulateTick(null);
            var lp = Leader.PixelPos;
            var (sx, sy) = CameraMath.Scroll(lp.X + Leader.Data.Width / 2, lp.Y + Leader.Data.Height / 2, Map.PixelSize.X, Map.PixelSize.Y);
            Check(_camera.Offset == new Vector2(sx, sy) && _camera.Offset != Vector2.Zero, $"plane2 camera offset {_camera.Offset}, expected ({sx},{sy})");
        }

        void Trolley()
        {
            _game.ChangeMap("plane2");
            var trolley = Objects<Movable>(Map).OrderBy(m => m.Position.Y).First();
            var start = trolley.Position;
            var rect = trolley.BlockerRect;
            var f = Leader.FeetLocal;
            // feet centered over the trolley's blocker, 6px above it
            _game.PlaceParty(new Vector2I(rect.X + rect.W / 2 - (f.X + f.W / 2), rect.Y - (f.Y + f.H) - 6), Direction.Down);
            int t = 0;
            while (!trolley.IsMoving && t++ < 20) _player.SimulateTick(Direction.Down);
            Check(trolley.IsMoving, "trolley did not start moving");
            // the push tick was the first of the 8 slide ticks
            for (int i = 0; i < 6; i++) _player.SimulateTick(null);
            Check(trolley.IsMoving && trolley.Position == start + new Vector2(0, 21), $"trolley after 7 ticks at {trolley.Position}, expected {start + new Vector2(0, 21)}");
            _player.SimulateTick(null);
            Check(!trolley.IsMoving && trolley.Position == start + new Vector2(0, 24), $"trolley at {trolley.Position}, expected {start + new Vector2(0, 24)}");
            Check(Map.Collision.Hits(trolley.BlockerRect).Any(h => h.Tag == trolley && h.Rect == trolley.BlockerRect), "trolley blocker did not follow it");
        }

        void Interaction()
        {
            _game.ChangeMap("mode7");
            var joshua = Objects<NpcSpawn>(Map).First(n => n.Character?.Id == "joshua");
            Check(Objects<MapCharacter>(Map).Any(c => c.Data == joshua.Character && c.PixelPos == (Vector2I)joshua.Position), "joshua MapCharacter not spawned");
            var rect = joshua.BlockerRect;
            var f = Leader.FeetLocal;
            _game.PlaceParty(new Vector2I(rect.X + rect.W / 2 - (f.X + f.W / 2), rect.Y + rect.H - f.Y + 4), Direction.Up);
            _interactions.Clear();
            for (int t = 0; t < 10; t++) _player.SimulateTick(Direction.Up);
            _player.SimulateTick(null);
            _player.AcceptPressed();
            _player.AcceptReleased();
            Check(_interactions.Count == 1 && _interactions[0] == joshua, $"interactions: {_interactions.Count}");
            CloseAnyScreen();
        }

        /// <summary>Closes a screen the interaction opened (UiDirector reacts to it) and lets the unlock land.</summary>
        void CloseAnyScreen()
        {
            _game.CloseScreen();
            _player.SimulateTick(null);
        }

        /// <summary>Builds on Interaction (leader still against joshua). A dialog that closes on accept key-up
        /// must not retrigger the interaction in the same tick; a fresh press+release afterwards must.</summary>
        void InputLockAndAccept()
        {
            _interactions.Clear();
            _game.InputLocked = true;               // dialog open
            _player.AcceptPressed();                // the press that will close it began while locked
            _game.UnlockInput();                    // dialog closes on key-up ...
            _player.AcceptReleased();               // ... in the same tick as that release
            Check(_game.InputLocked, "unlock took effect before the tick ended");
            Check(_interactions.Count == 0, $"dialog-closing release re-interacted ({_interactions.Count})");
            _player.SimulateTick(null);
            Check(!_game.InputLocked, "unlock did not take effect after the tick");
            _player.AcceptPressed();
            _player.AcceptReleased();
            Check(_interactions.Count == 1, $"fresh press+release interactions: {_interactions.Count}");
            CloseAnyScreen();
        }
    }
}
