#nullable enable
using System;
using System.Linq;
using Godot;
using Saganrpg.Combat;
using Saganrpg.Core;
using Saganrpg.Core.Combat;
using Saganrpg.Core.World;
using Saganrpg.Ui;
using Saganrpg.World;
using Saganrpg.World.Objects;

namespace Saganrpg.Tools
{
    /// <summary>Headless check of the Ship of the Imagination's state and the bosses' discs. Prints VERIFY OK and exits 0, else exits 1.</summary>
    public partial class ShipSmoke : Node
    {
        int _failures;
        Game _game = null!;
        PlayerController _player = null!;
        CombatDirector _director = null!;

        public override void _Ready()
        {
            try { Run(); }
            catch (Exception e) { Fail("exception: " + e); }
            GD.Print(_failures == 0 ? "VERIFY OK" : $"VERIFY FAILED ({_failures})");
            GetTree().Quit(_failures == 0 ? 0 : 1);
        }

        void Fail(string msg) { _failures++; GD.PrintErr("FAIL: " + msg); }
        void Check(bool ok, string msg) { if (!ok) Fail(msg); }

        void Run()
        {
            _game = Game.Instance ?? throw new InvalidOperationException("Game autoload missing");
            var main = GD.Load<PackedScene>("res://World/Main.tscn").Instantiate<Main>();
            AddChild(main);
            _player = main.GetNode<PlayerController>("PlayerController");
            _player.SetPhysicsProcess(false);
            _director = main.GetNode<CombatDirector>("CombatDirector");

            Run(nameof(BossesDropOneDiscEach), BossesDropOneDiscEach);
            Run(nameof(DebugFightGivesNoDisc), DebugFightGivesNoDisc);
            Run(nameof(NewGameClearsShipState), NewGameClearsShipState);
            Run(nameof(ShipStandsWhereItIs), ShipStandsWhereItIs);
            Run(nameof(DoorsLeadBothWays), DoorsLeadBothWays);
            Run(nameof(ShipSortsByItsBase), ShipSortsByItsBase);
            Run(nameof(DoorArrivalsCanWalkAway), DoorArrivalsCanWalkAway);
            Run(nameof(StarfieldScrollsSeamlessly), StarfieldScrollsSeamlessly);
            Run(nameof(FightsAboardUntilPowered), FightsAboardUntilPowered);
            Run(nameof(BridgeLightingFollowsPower), BridgeLightingFollowsPower);
            Run(nameof(ScreenAndFloorFollowPower), ScreenAndFloorFollowPower);
            Run(nameof(LongHallWalk), LongHallWalk);
            Run(nameof(CameraAtTheDoor), CameraAtTheDoor);
            Run(nameof(PentagonIsWalkedOver), PentagonIsWalkedOver);
            Run(nameof(HiddenDiscTakenOnce), HiddenDiscTakenOnce);
            Run(nameof(ConsoleTextByDiscCount), ConsoleTextByDiscCount);
            Run(nameof(ConsoleSortsByItsBase), ConsoleSortsByItsBase);
            Run(nameof(ConsoleHasNoGapsAround), ConsoleHasNoGapsAround);
            Run(nameof(LayoutAgreesWithTheCode), LayoutAgreesWithTheCode);
            Run(nameof(PowerUpTakesExactlyThree), PowerUpTakesExactlyThree);
            Run(nameof(TravelMovesTheShip), TravelMovesTheShip);
            Run(nameof(RestRestores), RestRestores);
            Run(nameof(NoFightDuringConsoleOrStreak), NoFightDuringConsoleOrStreak);
            Run(nameof(NewGameResetsTheShip), NewGameResetsTheShip);
        }

        void Run(string name, Action check)
        {
            Pace.Current = Pace.Mode.Instant;
            DebugKeys.ForceDebugBuild = true;
            try { check(); }
            catch (Exception e) { Fail($"{name}: exception: {e}"); }
            finally
            {
                DebugKeys.ForceDebugBuild = null;
                _game.Transitions = false;
                Pace.Reset();
                _game.CloseScreen();
                _game.CombatRandom = new MasterRandom();
                _game.NewGame();
                _player.SimulateTick(null);
            }
        }

        DialogBox? Dialog => _game.CurrentScreen as DialogBox;
        CombatScreen? Combat => _game.CurrentScreen as CombatScreen;

        /// <summary>Opens a fight and wins it through the debug box. Returns false if no fight opened.</summary>
        bool WinFight(Action begin)
        {
            begin();
            var s = Combat;
            Check(s != null, $"no fight: {_game.CurrentScreen?.GetType().Name}");
            if (s == null) return false;
            s.Press("debug_overlay");
            var box = s.Box("debug");
            int i = box.ItemLabels.ToList().IndexOf("Win now");
            Check(i >= 0 && box.Select(i), "Win now in the debug box");
            s.Press("accept");
            return true;
        }

        void BossesDropOneDiscEach()
        {
            _game.NewGame();
            _game.ChangeMap("moon");
            Check(_game.DiscsHeld == 0, $"discs at start {_game.DiscsHeld}");
            foreach (var (node, name, expected) in new[] { ("Npc_flitch", "Flitch", 1), ("Npc_moon_pig", "Moon Pig", 2) })
            {
                var npc = _game.CurrentMap!.Actors!.GetNode<NpcSpawn>(node);
                Check(npc.DropsDisc, $"{node} DropsDisc");
                if (!WinFight(() => _director.Begin(new[] { npc.Character! }, npc))) return;
                Check(_game.DiscsHeld == expected, $"{name}: discs {_game.DiscsHeld}, expected {expected}");
                Check(Dialog?.Text == "You've done it!", $"{name}: win dialog first, got '{Dialog?.Text}'");
                Dialog?.Press("accept"); // You've done it!
                Dialog?.Press("accept"); // You got stuff!
                Check(Dialog?.Text == ShipRules.DropMessage(name), $"{name}: drop message '{Dialog?.Text}'");
                Dialog?.Press("accept");
                Check(_game.CurrentScreen == null, $"{name}: screen left open: {_game.CurrentScreen?.GetType().Name}");
            }
        }

        void DebugFightGivesNoDisc()
        {
            _game.NewGame();
            _game.ChangeMap("moon");
            var flitch = _game.CurrentMap!.Actors!.GetNode<NpcSpawn>("Npc_flitch");
            if (!WinFight(() => _game.RequestDebugFight(new[] { flitch.Character! }))) return;
            Check(_game.DiscsHeld == 0, $"debug fight gave {_game.DiscsHeld} discs");
            Check(Dialog?.Text == "You've done it!", $"win dialog '{Dialog?.Text}'");
            Dialog?.Press("accept"); Dialog?.Press("accept");
            Check(_game.CurrentScreen == null, $"a drop message opened: {(_game.CurrentScreen as DialogBox)?.Text}");
        }

        ShipObject? FindShip(GameMap map) => map.Actors?.GetChildren().OfType<ShipObject>().FirstOrDefault();
        Portal? FindDoor(GameMap map) => map.Actors?.GetChildren().OfType<Portal>().FirstOrDefault(p => p.ShipDoor);

        void ShipStandsWhereItIs()
        {
            foreach (var (at, here, away) in new[] { (ShipPlace.Moon, "moon", "mode7"), (ShipPlace.Overworld, "mode7", "moon") })
            {
                _game.NewGame();
                _game.ShipAt = at;
                _game.ChangeMap(here);
                var map = _game.CurrentMap!;
                var ship = FindShip(map);
                Check(ship != null && ship.Place == at, $"{here}: ship missing while ShipAt={at}");
                Check(ship?.CollisionHandle > 0 && map.Collision.All().Any(b => b.Tag == ship && b.Kind == BlockerKind.Solid), $"{here}: ship has no Solid blocker");
                var door = FindDoor(map);
                Check(door != null && door.Id == "ship_door" && door.Destination == "ship" && door.ArrivalId == "door", $"{here}: ship door missing or wrong");
                Check(door == null || ship == null || !ship.BlockerRect.Intersects(door.BlockerRect), $"{here}: ship body covers its door");
                _game.ChangeMap(away);
                var map2 = _game.CurrentMap!;
                Check(FindShip(map2) == null, $"{away}: ship present while ShipAt={at}");
                Check(FindDoor(map2) == null, $"{away}: ship door present while ShipAt={at}");
                Check(!map2.Collision.All().Any(b => b.Tag is ShipObject), $"{away}: ship blocker present");
            }
            _game.NewGame();
            _game.ChangeMap("ship");
            Check(FindShip(_game.CurrentMap!) == null, "ship on the bridge");
        }

        /// <summary>The ship y-sorts by its base (the bottom of its body), so Carl behind the stalk is drawn under it and Carl by the door over it.</summary>
        void ShipSortsByItsBase()
        {
            foreach (var at in new[] { ShipPlace.Moon, ShipPlace.Overworld })
            {
                _game.NewGame();
                _game.ShipAt = at;
                _game.ChangeMap(ShipRules.MapOf(at));
                var ship = FindShip(_game.CurrentMap!);
                if (ship == null) { Fail($"no ship for {at}"); continue; }
                var sprite = ship.GetNode<Sprite2D>("Sprite");
                var body = ship.BlockerRect;
                Check(Mathf.RoundToInt(ship.Position.Y) == body.Y + body.H, $"{at}: sort y {ship.Position.Y} is not the body's base {body.Y + body.H}");
                var top = ship.Position + sprite.Position;
                Check(Mathf.RoundToInt(top.Y) == ship.TopLeft.Y && Mathf.RoundToInt(top.X) == ship.TopLeft.X, $"{at}: picture at {top}, expected {ship.TopLeft}");
                Check(sprite.Texture.GetHeight() == 432 && Mathf.RoundToInt(top.Y) + 432 > body.Y + body.H, $"{at}: picture does not reach below the base");
                var door = FindDoor(_game.CurrentMap!)!;
                Check(door.BlockerRect.Y >= body.Y + body.H - 8, $"{at}: door is not at the base");
            }
        }

        void DoorsLeadBothWays()
        {
            foreach (var at in new[] { ShipPlace.Moon, ShipPlace.Overworld })
            {
                _game.NewGame();
                _game.RandomFights = false; // NewGame turns them back on; the walks must not be cut short by one
                _game.ShipAt = at;
                var outside = ShipRules.MapOf(at);
                _game.ChangeMap(outside);
                var outDoor = FindDoor(_game.CurrentMap!);
                Check(outDoor?.Target() == ("ship", "door"), $"{outside} door leads to {outDoor?.Target()}");
                _game.ChangeMap("ship");
                var bridgeDoor = FindDoor(_game.CurrentMap!);
                Check(bridgeDoor != null && bridgeDoor.Id == "door", "bridge door missing");
                Check(bridgeDoor?.Target() == (outside, "ship_door"), $"bridge door with ship at {at} leads to {bridgeDoor?.Target()}");
            }
        }

        /// <summary>True when the leader can walk 3 tiles from where it stands in at least one direction (<paramref name="dirs"/>: all four, Down first).</summary>
        bool CanWalkAway(params Direction[] dirs)
        {
            var leader = _game.Leader!;
            var start = leader.PixelPos;
            var map = _game.CurrentMap;
            if (dirs.Length == 0) dirs = new[] { Direction.Down, Direction.Up, Direction.Left, Direction.Right };
            foreach (var dir in dirs)
            {
                _game.PlaceParty(start, dir);
                for (int t = 0; t < 400 && _game.CurrentMap == map; t++)
                {
                    _player.SimulateTick(dir);
                    var d = leader.PixelPos - start;
                    if (Math.Abs(d.X) + Math.Abs(d.Y) >= 144) { _game.PlaceParty(start, dir); return true; }
                }
                _game.PlaceParty(start, dir);
                if (_game.CurrentMap != map) return false;
            }
            return false;
        }

        /// <summary>The starfield texture is 480 px and repeats, so each step may move its region by the drift only (modulo 480).</summary>
        void StarfieldScrollsSeamlessly()
        {
            _game.NewGame();
            _game.ChangeMap("ship");
            var bridge = _game.CurrentMap!;
            var stars = bridge.GetNodeOrNull<Sprite2D>("Stars");
            Check(stars != null, "bridge has no Stars sprite");
            if (stars == null) return;
            float Wrap(float d) { d %= 480f; if (d < 0) d += 480f; return d; }
            var prev = stars.RegionRect.Position;
            for (int i = 0; i < 400; i++)
            {
                bridge._Process(1.0);
                var now = stars.RegionRect.Position;
                float dx = Wrap(now.X - prev.X), dy = Wrap(now.Y - prev.Y);
                if (Math.Abs(dx - GameMap.StarDrift) > 0.01f || Math.Abs(dy - GameMap.StarDrift / 2) > 0.01f)
                {
                    Fail($"starfield jumped at step {i}: moved ({dx}, {dy}) mod 480, expected ({GameMap.StarDrift}, {GameMap.StarDrift / 2})");
                    return;
                }
                prev = now;
            }
        }

        void DoorArrivalsCanWalkAway()
        {
            try
            {
            foreach (var at in new[] { ShipPlace.Moon, ShipPlace.Overworld })
            {
                _game.NewGame();
                _game.ShipAt = at;
                var outside = ShipRules.MapOf(at);
                _game.ChangeMap(outside);
                _game.ChangeMap("ship", "door");
                // the door is in the south wall: the party arrives north of it, and walking Down would only go back out
                var door = FindDoor(_game.CurrentMap!)!;
                Check(_game.Leader!.PixelPos.Y < door.BlockerRect.Y, $"arrived at {_game.Leader.PixelPos}, not north of the door {door.BlockerRect}");
                Check(CanWalkAway(Direction.Up, Direction.Left, Direction.Right), $"boxed in on the bridge after coming from {outside}");
                var (map, arrival) = FindDoor(_game.CurrentMap!)!.Target();
                _game.ChangeMap(map, arrival);
                Check(_game.CurrentMap!.MapName == outside, $"arrived on {_game.CurrentMap.MapName}");
                Check(CanWalkAway(), $"boxed in on {outside} after leaving the ship");
            }
            }
            finally { _game.RandomFights = true; }
        }

        void FightsAboardUntilPowered()
        {
            _game.NewGame();
            _game.ChangeMap("ship");
            var bridge = _game.CurrentMap!;
            Check(bridge.IsShipBridge, "ship map is not IsShipBridge");
            Check(bridge.EncounterGroupsOrSingle().Count > 0, "bridge has no encounter groups");
            Check(bridge.RandomFightsActive(), "no fights aboard while unpowered");
            _game.ShipPowered = true;
            Check(!bridge.RandomFightsActive(), "fights aboard while powered");
            Check(bridge.EncounterGroupsOrSingle().Count > 0, "powered ship lost its groups (debug Fight... needs them)");
            _game.ChangeMap("moon");
            Check(!_game.CurrentMap!.RandomFightsActive(), "moon has random fights");
            _game.ChangeMap("mode7");
            Check(_game.CurrentMap!.RandomFightsActive(), "mode7 lost its random fights");
        }

        /// <summary>How many of the bridge's tiles (source 1, in the bridge's atlas rows) are dim and how many are lit.</summary>
        static (int Dim, int Lit) BridgeTiles(GameMap map)
        {
            int dim = 0, lit = 0;
            foreach (var layer in map.GetChildren().OfType<TileMapLayer>())
                foreach (var c in layer.GetUsedCells())
                {
                    if (layer.GetCellSourceId(c) != 1) continue;
                    int row = layer.GetCellAtlasCoords(c).Y;
                    if (row >= GameMap.DimRow && row < GameMap.DimRow + GameMap.DimRows) dim++;
                    else if (row >= GameMap.DimRow + GameMap.LitRowOffset && row < GameMap.DimRow + GameMap.LitRowOffset + GameMap.DimRows) lit++;
                }
            return (dim, lit);
        }

        void BridgeLightingFollowsPower()
        {
            foreach (var powered in new[] { false, true })
            {
                _game.NewGame();
                _game.ShipPowered = powered;
                _game.ChangeMap("ship");
                var (dim, lit) = BridgeTiles(_game.CurrentMap!);
                Check(dim + lit >= 300, $"too few bridge tiles ({dim + lit})");
                Check(powered ? dim == 0 && lit > 0 : lit == 0 && dim > 0, $"powered={powered}: dim {dim}, lit {lit}");
            }
            // powering up while aboard lights the room
            _game.NewGame();
            _game.ChangeMap("ship");
            _game.ShipPowered = true;
            _game.CurrentMap!.ApplyShipLighting();
            var (d2, l2) = BridgeTiles(_game.CurrentMap);
            Check(d2 == 0 && l2 >= 300, $"after ApplyShipLighting: dim {d2}, lit {l2}");
        }

        AnimatedSprite2D? FloorDisplayOf(GameMap map) => map.Actors?.GetChildren().OfType<FloorDisplay>().FirstOrDefault()?.GetNodeOrNull<AnimatedSprite2D>("Sprite");

        /// <summary>The galaxy on the screen, the floor display and the starfield's brightness follow the power, up and down.</summary>
        void ScreenAndFloorFollowPower()
        {
            void CheckState(GameMap map, bool powered, string when)
            {
                var galaxy = map.GetNodeOrNull<Sprite2D>("Galaxy");
                Check(galaxy != null && galaxy.Visible == powered, $"{when}: galaxy visible {galaxy?.Visible}, expected {powered}");
                var fd = FloorDisplayOf(map);
                Check(fd != null, $"{when}: no floor display");
                if (fd != null) Check(fd.Animation == (powered ? "lit" : "dark") && fd.SpriteFrames.GetFrameCount(fd.Animation) == (powered ? 4 : 1), $"{when}: floor display plays '{fd.Animation}'");
                var stars = map.GetNodeOrNull<Sprite2D>("Stars");
                Check(stars != null && (powered ? stars.Modulate.R >= 0.99f : stars.Modulate.R < 0.7f), $"{when}: starfield modulate {stars?.Modulate}");
                var con = FindConsole(map);
                Check(con != null && con.Lit == powered, $"{when}: console lit {con?.Lit}");
                var pic = map.GetNodeOrNull<Node2D>("ScreenPicture");
                if (pic != null && galaxy != null) Check(galaxy.Position == pic.Position, $"{when}: galaxy at {galaxy.Position}, screen picture at {pic.Position}");
                else Fail($"{when}: no ScreenPicture marker or Galaxy");
            }
            foreach (var powered in new[] { false, true })
            {
                _game.NewGame();
                _game.ShipPowered = powered;
                _game.ChangeMap("ship");
                CheckState(_game.CurrentMap!, powered, $"loaded powered={powered}");
            }
            _game.NewGame();
            _game.ChangeMap("ship");
            CheckState(_game.CurrentMap!, false, "before power-up");
            _game.ShipPowered = true;
            _game.CurrentMap!.ApplyShipLighting();
            CheckState(_game.CurrentMap, true, "after ApplyShipLighting");
            _game.NewGame();
            _game.ChangeMap("ship");
            CheckState(_game.CurrentMap!, false, "after NewGame from powered");
        }

        /// <summary>Carl walks from the door straight up the hall, bumps the console's chair (using it is the console's dark message),
        /// then walks straight back down and out of the door.</summary>
        void LongHallWalk()
        {
            _game.NewGame();
            _game.RandomFights = false;
            try
            {
                _game.ChangeMap("ship", "door");
                var map = _game.CurrentMap!;
                var console = FindConsole(map)!;
                var leader = _game.Leader!;
                int startY = leader.PixelPos.Y, still = 0, ticks = 0;
                for (int t = 0; t < 400 && still < 3; t++, ticks++)
                {
                    int y = leader.PixelPos.Y;
                    _player.SimulateTick(Direction.Up);
                    still = leader.PixelPos.Y == y ? still + 1 : 0;
                }
                Check(still >= 3 && ticks < 400, $"holding Up from the door never stopped within 400 ticks (at {leader.PixelPos})");
                Check(startY - leader.PixelPos.Y > 480, $"the console is not a screen or more from the door ({startY - leader.PixelPos.Y} px)");
                var feet = leader.FeetRect;
                int chairFoot = console.ChairRect.Y + console.ChairRect.H;
                Check(feet.Y >= chairFoot && feet.Y - chairFoot <= 4, $"Carl stopped at feet y {feet.Y}, not at the chair's foot {chairFoot}");
                _player.AcceptPressed();
                _player.AcceptReleased();
                Check(Dialog?.Text == ShipRules.DarkConsoleText(0), $"bumping the chair did not use the console: '{Dialog?.Text}'");
                CloseDialogs();
                for (int t = 0; t < 600 && _game.CurrentMap == map; t++) _player.SimulateTick(Direction.Down);
                Check(_game.CurrentMap != map && _game.CurrentMap!.MapName == "moon", $"holding Down did not take Carl out of the door ({_game.CurrentMap?.MapName})");
            }
            finally { _game.RandomFights = true; }
        }

        /// <summary>The camera (CameraMath) at the door cannot see the console; at the console it sees the whole screen picture; at a 640 width it stays in the map.</summary>
        void CameraAtTheDoor()
        {
            _game.NewGame();
            _game.ChangeMap("ship", "door");
            var map = _game.CurrentMap!;
            var leader = _game.Leader!;
            var console = FindConsole(map)!;
            var pic = map.GetNode<Node2D>("ScreenPicture");
            var consoleRect = new Rect2(console.Position.X, console.Position.Y - ConsoleObject.Lift, ConsoleObject.FrameWidth, ConsoleObject.FrameHeight);
            Rect2 View(Vector2I at, int w = 640, int h = 480)
            {
                var (sx, sy) = CameraMath.Scroll(at.X + leader.Data.Width / 2, at.Y + leader.Data.Height / 2, map.PixelSize.X, map.PixelSize.Y, w, h);
                return new Rect2(sx, sy, w, h);
            }
            Check(!View(leader.PixelPos).Intersects(consoleRect), $"the console {consoleRect} is in view at the door {View(leader.PixelPos)}");
            // beside the desk: the whole screen picture is in view
            var picRect = new Rect2(pic.Position, new Vector2(260, 140));
            var atConsole = new Vector2I((int)console.Position.X - 24, (int)console.Position.Y - 16);
            Check(View(atConsole).Encloses(picRect), $"the screen picture {picRect} is not in view at the console {View(atConsole)}");
            // a 640-wide window on a 720-wide map scrolls sideways and never leaves the map
            var mapRect = new Rect2(0, 0, map.PixelSize.X, map.PixelSize.Y);
            foreach (var x in new[] { 144, 336, 528 })
                foreach (var y in new[] { 300, 700, 960 })
                    Check(mapRect.Encloses(View(new Vector2I(x, y))), $"the view at ({x},{y}) leaves the map: {View(new Vector2I(x, y))}");
            Check(View(new Vector2I(144, 700)).Position.X < View(new Vector2I(528, 700)).Position.X, "the view does not scroll sideways");
        }

        /// <summary>Carl stands on the floor display's centre: it is free, and he is sorted over it.</summary>
        void PentagonIsWalkedOver()
        {
            _game.NewGame();
            _game.ChangeMap("ship");
            var map = _game.CurrentMap!;
            var fd = map.Actors!.GetChildren().OfType<FloorDisplay>().FirstOrDefault();
            Check(fd != null, "no FloorDisplay on the bridge");
            if (fd == null) return;
            Check(fd.Blocker == null && !map.Collision.All().Any(b => b.Tag == fd), "the floor display blocks");
            var picTop = fd.Position + fd.GetNode<AnimatedSprite2D>("Sprite").Position;
            var centre = new Vector2I((int)picTop.X + FloorDisplay.FrameWidth / 2, (int)picTop.Y + FloorDisplay.FrameHeight / 2);
            var leader = _game.Leader!;
            var at = new Vector2I(centre.X - leader.FeetLocal.X - leader.FeetLocal.W / 2, centre.Y - leader.FeetLocal.Y - leader.FeetLocal.H / 2);
            _game.PlaceParty(at, Direction.Up);
            Check(map.Collision.Hits(leader.FeetRect.Offset(0, 0)).All(h => h.Tag is MapCharacter), "something blocks Carl on the floor display");
            for (int i = 0; i < 20; i++) _player.SimulateTick(Direction.Up);
            for (int i = 0; i < 20; i++) _player.SimulateTick(Direction.Down);
            Check(leader.PixelPos.Y > fd.Position.Y, $"Carl's sort y {leader.PixelPos.Y} is not over the display's {fd.Position.Y}");
            Check(leader.PixelPos == at, $"Carl could not walk across the floor display ({leader.PixelPos}, expected {at})");
        }

        // ---- the hidden disc and the console ----

        ConsoleObject? FindConsole(GameMap map) => map.Actors?.GetChildren().OfType<ConsoleObject>().FirstOrDefault();
        ConsoleMenu? Menu => _game.CurrentScreen as ConsoleMenu;
        UiDirector Ui => _director.GetParent().GetNode<UiDirector>("UiDirector");

        void Use(MapObject o) => _game.EmitSignal(Game.SignalName.InteractRequested, o);

        /// <summary>Accepts open dialogs until none is left.</summary>
        void CloseDialogs()
        {
            for (int i = 0; i < 10 && Dialog != null; i++) Dialog.Press("accept");
        }

        bool Choose(string label)
        {
            var box = _game.CurrentScreen is Screen s ? s.CurrentBox : null;
            int i = box?.ItemLabels.ToList().IndexOf(label) ?? -1;
            Check(i >= 0, $"no choice '{label}' in [{string.Join(" | ", box?.ItemLabels ?? new string[0])}]");
            if (i < 0 || !box!.Select(i)) return false;
            ((Screen)_game.CurrentScreen!).Press("accept");
            return true;
        }

        /// <summary>The leader stands to the left of <paramref name="o"/>'s blocker, walks right into it and presses accept.</summary>
        void WalkInto(MapObject o)
        {
            var r = o.BlockerRect;
            _game.PlaceParty(new Vector2I(r.X - 35, r.Y + r.H - 48), Direction.Right);
            for (int i = 0; i < 6; i++) _player.SimulateTick(Direction.Right);
            _player.AcceptPressed();
            _player.AcceptReleased();
        }

        ConsoleObject PoweredBridge(bool powered)
        {
            _game.NewGame();
            _game.ChangeMap("ship");
            if (powered)
            {
                _game.ShipPowered = true;
                _game.CurrentMap!.ApplyShipLighting();
            }
            return FindConsole(_game.CurrentMap!) ?? throw new InvalidOperationException("no console on the bridge");
        }

        void HiddenDiscTakenOnce()
        {
            _game.NewGame();
            _game.ChangeMap("moon");
            var map = _game.CurrentMap!;
            var disc = map.Actors!.GetNodeOrNull<PickupObject>("Disc_hidden");
            Check(disc != null, "no Disc_hidden on the moon");
            if (disc == null) return;
            var rect = disc.BlockerRect;
            Check(disc.Blocker == BlockerKind.Pickup && map.Collision.All().Any(b => b.Tag == disc && b.Kind == BlockerKind.Pickup), "disc has no Pickup blocker");
            var ring = new RectI(rect.X - 48, rect.Y - 48, rect.W + 96, rect.H + 96);
            Check(!map.Collision.Hits(ring).Any(h => h.Tag != disc && h.Tag is not MapCharacter), "something blocks the ground round the disc");
            foreach (var (name, x, y) in new[] { ("Flitch", 288, 528), ("Moon Pig", 768, 528), ("ship", 1080, 984) })
                Check(Math.Abs(rect.X - x) + Math.Abs(rect.Y - y) > 1000, $"disc is too near {name}");
            var key = Game.PickupKey("moon", disc);

            WalkInto(disc);
            Check(Dialog?.Text == ShipRules.PickupText, $"pickup text '{Dialog?.Text}'");
            Check(_game.DiscsHeld == 1, $"discs {_game.DiscsHeld}");
            Check(_game.TakenPickups.Contains(key), "pickup key not recorded");
            CloseDialogs();
            Check(_game.CurrentScreen == null, "screen left open");
            Check(map.Actors.GetNodeOrNull("Disc_hidden") == null, "disc still on the map");
            Check(!map.Collision.All().Any(b => b.Kind == BlockerKind.Pickup), "pickup blocker left");
            // taking it again does nothing, here or after a map change
            _player.AcceptPressed(); _player.AcceptReleased();
            Check(_game.DiscsHeld == 1 && _game.CurrentScreen == null, "a second use gave another disc");
            _game.ChangeMap("mode7");
            _game.ChangeMap("moon");
            Check(_game.CurrentMap!.Actors!.GetNodeOrNull("Disc_hidden") == null, "disc came back after a map change");
            Check(_game.DiscsHeld == 1, $"discs after map change {_game.DiscsHeld}");
        }

        void ConsoleTextByDiscCount()
        {
            var expected = new[]
            {
                "The console is dark. It needs 3 ATOMIC ENERGY DISCS.",
                "The console is dark. It needs 2 more ATOMIC ENERGY DISCS.",
                "The console is dark. It needs 1 more ATOMIC ENERGY DISC.",
            };
            for (int n = 0; n < 3; n++)
            {
                var console = PoweredBridge(false);
                if (n > 0) _game.Party.AddItem(ShipRules.DiscItemId, n);
                Check(!console.Lit, "console lit while unpowered");
                WalkInto(console);
                Check(Dialog?.Text == expected[n], $"{n} discs: '{Dialog?.Text}'");
                CloseDialogs();
                Check(_game.DiscsHeld == n && !_game.ShipPowered, $"{n} discs: state changed (discs {_game.DiscsHeld}, powered {_game.ShipPowered})");
            }
        }

        /// <summary>The console sorts by the foot of the desk: Carl north of it is drawn under, Carl south of the chair (or beside it) over.</summary>
        void ConsoleSortsByItsBase()
        {
            var console = PoweredBridge(false);
            var desk = console.BlockerRect;
            var chair = console.ChairRect;
            var sprite = console.GetNode<AnimatedSprite2D>("Sprite");
            var top = console.Position + sprite.Position;
            Check(Mathf.RoundToInt(top.X) == 288 && Mathf.RoundToInt(top.Y) == 288, $"console picture at {top}, expected (288,288)");
            Check(desk == new RectI(290, 333, 140, 17) && chair == new RectI(348, 349, 24, 25), $"blockers desk {desk}, chair {chair}");
            Check(Mathf.RoundToInt(console.Position.Y) < desk.Y + desk.H, $"sort y {console.Position.Y} is not above the desk's foot {desk.Y + desk.H}");
            Check(chair.Y + chair.H <= 288 + ConsoleObject.FrameHeight, "chair blocker is below the picture");
            var leader = _game.Leader!;
            int feetTop = leader.FeetLocal.Y, feetBottom = leader.FeetLocal.Y + leader.FeetLocal.H;
            // a leader's sort y is its Position.Y; its feet start FeetLocal.Y below that
            Check(chair.Y + chair.H - feetTop > console.Position.Y, "a leader standing south of the chair would be drawn under the console");
            Check(desk.Y + desk.H - feetTop > console.Position.Y, "a leader standing in front of the desk would be drawn under the console");
            Check(desk.Y - feetBottom < console.Position.Y, "a leader standing north of the desk would be drawn over the console");
            // bumping either part is using the console
            foreach (var (what, r) in new[] { ("desk", desk), ("chair", chair) })
            {
                Check(_game.CurrentMap!.Collision.Hits(r).Any(h => h.Tag == console && h.Kind == BlockerKind.Console), $"the {what} is not a Console blocker of the console");
            }
        }

        /// <summary>Carl cannot slip between the desk and the chair, nor stand under the desk's overhanging wings (where he would be drawn
        /// behind the desk top): from below the desk he walks Up until stopped then sideways across the chair, and he walks Up beside both sides.</summary>
        void ConsoleHasNoGapsAround()
        {
            var console = PoweredBridge(false);
            _game.RandomFights = false; // an encounter would lock the walk
            try { NoGaps(console); }
            finally { _game.RandomFights = true; }
        }

        void NoGaps(ConsoleObject console)
        {
            var map = _game.CurrentMap!;
            var leader = _game.Leader!;
            var desk = new RectI(290, 333, 140, 17); // the desk top's footprint
            var chair = new RectI(348, 349, 24, 25);
            int inZone = 0;
            void Sample() { if (leader.FeetRect.Intersects(desk) || leader.FeetRect.Intersects(chair)) inZone++; }
            foreach (var (name, startX, side) in new[] { ("left of the chair", 315, Direction.Right), ("right of the chair", 365, Direction.Left) })
            {
                _game.PlaceParty(new Vector2I(startX, 420), Direction.Up);
                int still = 0;
                for (int t = 0; t < 200 && still < 3; t++)
                {
                    int y = leader.PixelPos.Y;
                    _player.SimulateTick(Direction.Up);
                    Sample();
                    still = leader.PixelPos.Y == y ? still + 1 : 0;
                }
                Check(leader.FeetRect.Y >= 350, $"{name}: Carl walked Up to feet y {leader.FeetRect.Y}, into the console");
                for (int t = 0; t < 150; t++) { _player.SimulateTick(side); Sample(); }
                var feet = leader.FeetRect;
                Check(map.Collision.Hits(feet.Offset(side == Direction.Right ? 3 : -3, 0)).Any(h => h.Tag == console && h.Kind == BlockerKind.Console),
                    $"{name}: walking sideways at feet {feet} was not stopped by the console");
            }
            foreach (var (name, startX) in new[] { ("beside the desk on the left", 255), ("beside the desk on the right", 419) })
            {
                _game.PlaceParty(new Vector2I(startX, 420), Direction.Up);
                for (int t = 0; t < 200; t++) { _player.SimulateTick(Direction.Up); Sample(); }
            }
            Check(inZone == 0, $"Carl's feet were inside the desk and chair's footprint {desk} / chair {chair} on {inZone} ticks");
        }

        /// <summary>The tile code's dim-row constants match the layout the art tool wrote, and the scene's objects stand where the layout puts them.</summary>
        void LayoutAgreesWithTheCode()
        {
            using var f = Godot.FileAccess.Open("res://tools/art/bridge_layout.json", Godot.FileAccess.ModeFlags.Read);
            var lay = Json.ParseString(f.GetAsText()).AsGodotDictionary();
            Check((int)lay["rows_per_set"] == GameMap.DimRows && GameMap.DimRows == GameMap.LitRowOffset, $"rows_per_set {lay["rows_per_set"]} vs DimRows {GameMap.DimRows} / LitRowOffset {GameMap.LitRowOffset}");
            Check((int)lay["dim_row"] == GameMap.DimRow, $"dim_row {lay["dim_row"]} vs DimRow {GameMap.DimRow}");
            var console = PoweredBridge(false);
            var con = lay["console"].AsGodotDictionary();
            var pos = con["pos"].AsGodotArray();
            var rel = con["blockers"].AsGodotArray();
            Vector2I Rel(int i, int a, int b) => new((int)rel[i].AsGodotArray()[a], (int)rel[i].AsGodotArray()[b] - (b == 1 ? ConsoleObject.Lift : 0));
            Check(console.Position + new Vector2(0, -ConsoleObject.Lift) == new Vector2((int)pos[0], (int)pos[1]), $"console picture at {console.Position}, layout {pos[0]},{pos[1]}");
            Check(ConsoleObject.Body == new Rect2I(Rel(0, 0, 1), Rel(0, 2, 3)) && ConsoleObject.Chair == new Rect2I(Rel(1, 0, 1), Rel(1, 2, 3)) , "ConsoleObject's Body/Chair differ from the layout's blockers");
            var fd = _game.CurrentMap!.Actors!.GetChildren().OfType<FloorDisplay>().First();
            var fdl = lay["floor_display"].AsGodotDictionary()["pos"].AsGodotArray();
            Check(fd.Position == new Vector2((int)fdl[0], (int)fdl[1] - FloorDisplay.SortLift), $"floor display at {fd.Position}, layout {fdl[0]},{fdl[1]}");
            var sp = lay["player_start"].AsGodotArray();
            var start = _game.CurrentMap.Actors.GetChildren().OfType<PlayerStart>().First();
            Check(start.Position == new Vector2((int)sp[0], (int)sp[1]), $"PlayerStart at {start.Position}, layout {sp[0]},{sp[1]}");
        }

        void PowerUpTakesExactlyThree()
        {
            var console = PoweredBridge(false);
            _game.Party.AddItem(ShipRules.DiscItemId, 4);
            WalkInto(console);
            Check(Dialog?.Text == ShipRules.PowerUpText, $"power-up text '{Dialog?.Text}'");
            Check(_game.ShipPowered, "not powered");
            Check(_game.DiscsHeld == 1, $"discs {_game.DiscsHeld}, expected 1");
            Check(console.Lit, "console not lit");
            CloseDialogs();
            Check(_game.CurrentScreen == null, "screen left open");
            var (dimNow, litNow) = BridgeTiles(_game.CurrentMap!);
            Check(dimNow == 0 && litNow >= 300, $"bridge not lit (dim {dimNow}, lit {litNow})");
            WalkInto(console);
            Check(Menu != null, $"no menu: {_game.CurrentScreen?.GetType().Name}");
            Check(Menu?.Prompt == ShipRules.ConsolePrompt, $"menu prompt '{Menu?.Prompt}'");
            Check(Menu != null && Menu.Choices.SequenceEqual(new[] { "Where to?", "Rest", "Leave" }), $"menu choices [{string.Join("|", Menu?.Choices ?? new string[0])}]");
            Check(_game.DiscsHeld == 1, "the powered console took a disc");
            // exactly three discs also power it (and leave none)
            var console2 = PoweredBridge(false);
            _game.Party.AddItem(ShipRules.DiscItemId, 3);
            WalkInto(console2);
            CloseDialogs();
            Check(_game.ShipPowered && _game.DiscsHeld == 0, $"3 discs: powered {_game.ShipPowered}, discs {_game.DiscsHeld}");
        }

        void TravelMovesTheShip()
        {
            var console = PoweredBridge(true);
            var door = FindDoor(_game.CurrentMap!)!;
            Check(_game.ShipAt == ShipPlace.Moon, "ship does not start on the moon");
            foreach (var (expectLabel, to, doorMap) in new[]
                     { ("The overworld", ShipPlace.Overworld, "mode7"), ("The moon", ShipPlace.Moon, "moon") })
            {
                WalkInto(console);
                Check(Menu != null, "no menu");
                if (Menu == null) return;
                // Back returns to the first menu and moves nothing
                Check(Choose("Where to?"), "Where to?");
                Check(Menu?.Prompt == "Where to?" && Menu.Choices.SequenceEqual(new[] { expectLabel, "Back" }), $"submenu '{Menu?.Prompt}' [{string.Join("|", Menu?.Choices ?? new string[0])}]");
                Check(Choose("Back"), "Back");
                Check(Menu?.Prompt == ShipRules.ConsolePrompt, $"after Back '{Menu?.Prompt}'");
                Check(_game.ShipAt != to, "Back moved the ship");
                Check(Choose("Where to?") && Choose(expectLabel), "choose the place");
                Check(_game.ShipAt == to, $"ship at {_game.ShipAt}, expected {to}");
                Check(Dialog?.Text == ShipRules.LandedText(to), $"landed text '{Dialog?.Text}'");
                CloseDialogs();
                Check(_game.CurrentMap!.MapName == "ship", $"party left the bridge for {_game.CurrentMap.MapName}");
                Check(door.Target() == (doorMap, "ship_door"), $"door leads to {door.Target()}");
            }
            // Leave just closes
            WalkInto(console);
            Check(Choose("Leave"), "Leave");
            Check(_game.CurrentScreen == null, "Leave left a screen open");
        }

        void RestRestores()
        {
            var console = PoweredBridge(true);
            foreach (var m in _game.Party.Members) { _game.Party.Hp[m.Id] = 1; _game.Party.Mp[m.Id] = 0; }
            WalkInto(console);
            Check(Choose("Rest"), "Rest");
            Check(Dialog?.Text == ShipRules.RestText, $"rest text '{Dialog?.Text}'");
            Check(_game.Party.Members.All(m => _game.Party.Hp[m.Id] == m.Hp && _game.Party.Mp[m.Id] == m.Mp), "party not restored");
            CloseDialogs();
            Check(_game.CurrentScreen == null, "screen left open");
        }

        void NoFightDuringConsoleOrStreak()
        {
            int fights = 0;
            Game.RandomEncounterRequestedEventHandler count = () => fights++;
            _game.RandomEncounterRequested += count;
            try
            {
                int Walk(int ticks)
                {
                    int before = fights;
                    for (int i = 0; i < ticks; i++) _player.SimulateTick(i % 2 == 0 ? Direction.Left : Direction.Right);
                    return fights - before;
                }
                var console = PoweredBridge(false);
                _game.Party.AddItem(ShipRules.DiscItemId, 3);
                _game.PlaceParty(new Vector2I(288, 336), Direction.Down);
                // control: free walking on the unpowered bridge does start a fight
                Check(Walk(250) >= 1, "no fight on the unpowered bridge: this check proves nothing");
                _game.CloseScreen(); // the fight it opened
                _game.Encounters.Reset();

                // the dark-console message, on the unpowered bridge where fights are active
                _game.PlaceParty(new Vector2I(288, 336), Direction.Down);
                _game.Party.Inventory[ShipRules.DiscItemId] = 2;
                _game.PlaceParty(new Vector2I(288, 336), Direction.Down);
                WalkInto(console);
                Check(Dialog?.Text == ShipRules.DarkConsoleText(2) && _game.CurrentMap!.RandomFightsActive(), $"dark message not up on an active-fights bridge: '{Dialog?.Text}'");
                Check(Walk(250) == 0, "a fight started under the dark-console message");
                CloseDialogs();
                _game.Party.Inventory[ShipRules.DiscItemId] = 3;
                _game.Encounters.Reset();

                // the power-up scene (paced by hand)
                Pace.Current = Pace.Mode.Manual;
                _game.PlaceParty(new Vector2I(288, 336), Direction.Down);
                WalkInto(console);
                Check(_game.InputLocked && !_game.ShipPowered, $"scene not running (locked {_game.InputLocked}, powered {_game.ShipPowered})");
                Check(Walk(250) == 0, "a fight started during the power-up scene");
                Check(Pace.Flush(), "the power-up scene queued nothing");
                Check(_game.ShipPowered && Dialog?.Text == ShipRules.PowerUpText, $"scene did not finish: '{Dialog?.Text}'");
                Pace.Current = Pace.Mode.Instant;
                // the ship is powered now, which alone would stop fights: unpower it so only the screen guard can
                _game.ShipPowered = false;
                Check(_game.CurrentMap!.RandomFightsActive(), "fights not active under the power-up message");
                Check(Walk(250) == 0, "a fight started under the power-up message");
                CloseDialogs();
                _game.ShipPowered = true;

                // the menu
                _game.PlaceParty(new Vector2I(288, 336), Direction.Down);
                WalkInto(console);
                Check(Menu != null, "no menu");
                _game.ShipPowered = false; // fights are active again: only the screen guard can stop them
                Check(_game.CurrentMap!.RandomFightsActive(), "fights not active under the console menu");
                Check(Walk(250) == 0, "a fight started under the console menu");
                _game.ShipPowered = true;

                // the streak
                _game.Transitions = true;
                Check(Choose("Where to?") && Choose("The overworld"), "choose the overworld");
                var streak = Ui.Streak;
                Check(streak != null && _game.InputLocked && _game.CurrentScreen == null, $"no streak (locked {_game.InputLocked})");
                _game.ShipPowered = false; // fights are active again: only the input lock can stop them
                Check(_game.CurrentMap!.RandomFightsActive(), "fights not active during the star streak");
                Check(Walk(250) == 0, "a fight started during the star streak");
                _game.ShipPowered = true;
                Check(streak!.Phase == StarStreakTransition.Stage.In && _game.ShipAt == ShipPlace.Moon, $"ship moved before the screen was covered (phase {streak.Phase}, at {_game.ShipAt})");
                streak?.Advance(100);
                Check(Ui.Streak == null && _game.ShipAt == ShipPlace.Overworld, $"streak not finished (ship {_game.ShipAt})");
                Check(Dialog?.Text == ShipRules.LandedText(ShipPlace.Overworld), $"landed text '{Dialog?.Text}'");
                _game.ShipPowered = false;
                Check(Walk(250) == 0, "a fight started under the landing message");
            }
            finally { _game.RandomEncounterRequested -= count; }
        }

        void NewGameResetsTheShip()
        {
            _game.NewGame();
            _game.ChangeMap("moon");
            foreach (var (node, name) in new[] { ("Npc_flitch", "Flitch"), ("Npc_moon_pig", "Moon Pig") })
            {
                var npc = _game.CurrentMap!.Actors!.GetNode<NpcSpawn>(node);
                if (!WinFight(() => _director.Begin(new[] { npc.Character! }, npc))) return;
                CloseDialogs();
                Check(_game.CurrentMap.Actors.GetNodeOrNull(node) == null, $"{name} still on the map");
            }
            WalkInto(_game.CurrentMap!.Actors!.GetNode<PickupObject>("Disc_hidden"));
            CloseDialogs();
            Check(_game.DiscsHeld == 3, $"discs before power-up {_game.DiscsHeld}");
            _game.ChangeMap("ship");
            var console = FindConsole(_game.CurrentMap!)!;
            WalkInto(console);
            CloseDialogs();
            Check(_game.ShipPowered && _game.DiscsHeld == 0, "not powered");
            WalkInto(console);
            Check(Choose("Where to?") && Choose("The overworld"), "travel");
            CloseDialogs();
            Check(_game.ShipAt == ShipPlace.Overworld, "ship did not travel");

            _game.NewGame();
            Check(!_game.ShipPowered && _game.ShipAt == ShipPlace.Moon && _game.DiscsHeld == 0 && _game.TakenPickups.Count == 0, "NewGame left ship state");
            Check(_game.DefeatedNpcs.Count == 0, "defeated NPCs kept");
            _game.ChangeMap("moon");
            var moon = _game.CurrentMap!;
            Check(moon.Actors!.GetNodeOrNull("Disc_hidden") != null, "hidden disc did not come back");
            Check(moon.Actors.GetNodeOrNull("Npc_flitch") != null && moon.Actors.GetNodeOrNull("Npc_moon_pig") != null, "a boss did not come back");
            Check(FindShip(moon) != null, "ship is not on the moon");
            _game.ChangeMap("ship");
            Check(_game.CurrentMap!.RandomFightsActive(), "bridge fights are off after NewGame");
            Check(FindConsole(_game.CurrentMap)?.Lit == false, "console still lit after NewGame");
            var (dimNew, litNew) = BridgeTiles(_game.CurrentMap);
            Check(litNew == 0 && dimNew >= 300, $"bridge not dim after NewGame (dim {dimNew}, lit {litNew})");
        }

        void NewGameClearsShipState()
        {
            _game.ShipPowered = true;
            _game.ShipAt = ShipPlace.Overworld;
            _game.TakenPickups.Add("moon:Disc_hidden");
            _game.Party.AddItem(ShipRules.DiscItemId, 2);
            Check(_game.DiscsHeld == 2, "setup discs");
            _game.NewGame();
            Check(!_game.ShipPowered, "still powered");
            Check(_game.ShipAt == ShipPlace.Moon, $"ship at {_game.ShipAt}");
            Check(_game.TakenPickups.Count == 0, "pickups kept");
            Check(_game.DiscsHeld == 0, $"discs {_game.DiscsHeld}");
        }
    }
}
