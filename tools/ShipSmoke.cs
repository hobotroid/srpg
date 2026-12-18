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
            Run(nameof(FightsAboardUntilPowered), FightsAboardUntilPowered);
            Run(nameof(BridgeLightingFollowsPower), BridgeLightingFollowsPower);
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

        /// <summary>True when the leader can walk 3 tiles from where it stands in at least one direction.</summary>
        bool CanWalkAway()
        {
            var leader = _game.Leader!;
            var start = leader.PixelPos;
            var map = _game.CurrentMap;
            foreach (var dir in new[] { Direction.Down, Direction.Up, Direction.Left, Direction.Right })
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

        void DoorArrivalsCanWalkAway()
        {
            foreach (var at in new[] { ShipPlace.Moon, ShipPlace.Overworld })
            {
                _game.NewGame();
                _game.ShipAt = at;
                var outside = ShipRules.MapOf(at);
                _game.ChangeMap(outside);
                _game.ChangeMap("ship", "door");
                Check(CanWalkAway(), $"boxed in on the bridge after coming from {outside}");
                var (map, arrival) = FindDoor(_game.CurrentMap!)!.Target();
                _game.ChangeMap(map, arrival);
                Check(_game.CurrentMap!.MapName == outside, $"arrived on {_game.CurrentMap.MapName}");
                Check(CanWalkAway(), $"boxed in on {outside} after leaving the ship");
            }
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

        void BridgeLightingFollowsPower()
        {
            foreach (var powered in new[] { false, true })
            {
                _game.NewGame();
                _game.ShipPowered = powered;
                _game.ChangeMap("ship");
                int dim = 0, lit = 0;
                foreach (var layer in _game.CurrentMap!.GetChildren().OfType<TileMapLayer>())
                    foreach (var c in layer.GetUsedCells())
                    {
                        if (layer.GetCellSourceId(c) != 1) continue;
                        int row = layer.GetCellAtlasCoords(c).Y;
                        if (row is 49 or 50) dim++;
                        if (row is 51 or 52) lit++;
                    }
                Check(dim + lit > 40, $"too few bridge tiles ({dim + lit})");
                Check(powered ? dim == 0 && lit > 0 : lit == 0 && dim > 0, $"powered={powered}: dim {dim}, lit {lit}");
            }
            // powering up while aboard lights the room
            _game.NewGame();
            _game.ChangeMap("ship");
            _game.ShipPowered = true;
            _game.CurrentMap!.ApplyShipLighting();
            var l = _game.CurrentMap.GetChildren().OfType<TileMapLayer>().SelectMany(x => x.GetUsedCells().Select(c => x.GetCellAtlasCoords(c).Y));
            Check(l.All(r => r < 49 || r >= 51), "dim tiles left after ApplyShipLighting");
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
