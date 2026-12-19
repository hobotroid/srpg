#nullable enable
using System;
using System.Linq;
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;
using Saganrpg.Ui;
using Saganrpg.World;
using Saganrpg.World.Objects;

namespace Saganrpg.Tools
{
    /// <summary>Headless check of the new overworld (a pre-rendered world area): the map, its walk grid and things, and the airship's
    /// view of it, flat and with raised land. Prints VERIFY OK and exits 0, else exits 1.</summary>
    public partial class WorldSmoke : Node
    {
        /// <summary>Where the first exported area (Lumen and the climb) sat in the world: its coordinates in these checks are relative to it.</summary>
        static readonly Vector2I Lumen = new(5376, 0);

        int _failures;
        Game _game = null!;
        PlayerController _player = null!;
        DebugKeys _keys = null!;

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
            _keys = main.GetNode<DebugKeys>("DebugKeys");
            _keys.SetPhysicsProcess(false);
            DebugKeys.ForceDebugBuild = true;
            try
            {
                Run(nameof(OverworldLoads), OverworldLoads);
                Run(nameof(CliffsStopTheParty), CliffsStopTheParty);
                Run(nameof(ThingsSortAndBlock), ThingsSortAndBlock);
                Run(nameof(FlatFlightStandsThingsUp), FlatFlightStandsThingsUp);
                Run(nameof(RaisedLandKeepsTheSpot), RaisedLandKeepsTheSpot);
                Run(nameof(RaisedLandingLandsOnTheMapPoint), RaisedLandingLandsOnTheMapPoint);
                Run(nameof(DebugMenuSwitchesRaisedLand), DebugMenuSwitchesRaisedLand);
                Run(nameof(DSwitchesRaisedLandInFlight), DSwitchesRaisedLandInFlight);
            }
            finally { DebugKeys.ForceDebugBuild = null; }
        }

        void Run(string name, Action check)
        {
            try { check(); }
            catch (Exception e) { Fail($"{name}: exception: {e}"); }
            finally
            {
                _game.RaisedLand = false;
                _game.RandomFights = true;
                _game.NewGame();
                _player.SimulateTick(null);
            }
        }

        GameMap Overworld()
        {
            _game.NewGame();
            _game.RandomFights = false;
            _game.ChangeMap("overworld");
            _player.SimulateTick(null);
            return _game.CurrentMap!;
        }

        void OverworldLoads()
        {
            var map = Overworld();
            var data = map.Area?.Data;
            Check(data != null, "overworld has no world area");
            if (data == null) return;
            Check(map.PixelSize == data.Size, $"map size {map.PixelSize}, ground {data.Size}");
            Check(data.Chunks.Count == data.ChunkCount.X * data.ChunkCount.Y && data.Chunks.Count > 1, $"{data.Chunks.Count} ground chunks");
            Check(data.ChunkSize.X * data.ChunkCount.X >= data.Size.X && data.ChunkSize.Y * data.ChunkCount.Y >= data.Size.Y, "the chunks don't cover the map");
            Check(data.Flight != null && data.Flight.GetWidth() * 2 == data.Size.X, "no half-size flight ground");
            Check(map.Collision.GridCell == data.Cell && map.Collision.GridWidth == data.WalkSize.X && map.Collision.GridHeight == data.WalkSize.Y,
                $"grid {map.Collision.GridWidth}x{map.Collision.GridHeight} of {map.Collision.GridCell}");
            int things = map.Area!.Buckets.Sum(b => b.GetChildCount());
            Check(data.ObjectCount > 10000 && things == data.ObjectCount, $"{things} things on the map, {data.ObjectCount} in the data");
            Check(data.Height.Length == data.HeightSize.X * data.HeightSize.Y && data.Height.Max() > 0, "no height map");
            var leader = _game.Leader!;
            Check(leader.PixelPos == Lumen + new Vector2I(2276, 4830), $"leader at {leader.PixelPos}, not Lumen's start");
            Check(!map.Collision.Hits(leader.FeetRect).Any(h => h.Tag is not MapCharacter), "the start is blocked");
        }

        /// <summary>Walking north into a cliff: the leader's feet never enter a solid cell, and it stops below it.</summary>
        void CliffsStopTheParty()
        {
            var map = Overworld();
            var c = map.Collision;
            var leader = _game.Leader!;
            var feet = leader.FeetLocal;
            // a column under Lumen's first terrace: solid above, at least 6 free cells below across the feet's width
            for (int cy = 200; cy < c.GridHeight - 10; cy++)
                for (int cx = 672 + 100; cx < 672 + 590; cx += 7)
                {
                    bool wall = Enumerable.Range(0, 3).All(k => c.GridSolid(cx + k, cy));
                    bool open = Enumerable.Range(1, 6).All(r => Enumerable.Range(0, 3).All(k => !c.GridSolid(cx + k, cy + r)));
                    if (!wall || !open) continue;
                    int fx = cx * c.GridCell + 2, fy = (cy + 6) * c.GridCell;
                    var top = new Vector2I(fx - feet.X, fy - feet.Y);
                    if (c.Hits(feet.Offset(top.X, top.Y)).Any(h => h.Tag is not MapCharacter)) continue;
                    _game.PlaceParty(top, Direction.Up);
                    for (int t = 0; t < 40; t++) _player.SimulateTick(Direction.Up);
                    var now = leader.FeetRect;
                    Check(leader.PixelPos.Y < top.Y, $"the leader did not walk at all from {top}");
                    Check(now.Y >= (cy + 1) * c.GridCell, $"the leader's feet {now} went into the cliff at row {cy}");
                    return;
                }
            Fail("found no cliff to walk into");
        }

        /// <summary>A building's footprint is solid, its picture sorts by its foot, and a gate in a fence is open.</summary>
        void ThingsSortAndBlock()
        {
            var map = Overworld();
            var d = map.Area!.Data!;
            int building = -1;
            for (int i = 0; i < d.ObjectCount && building < 0; i++)
                if (WorldArea.Meta(d, WorldArea.Object(d, i).Sprite).Kind == WorldArea.KindBuilding) building = i;
            Check(building >= 0, "no building in the area");
            if (building < 0) return;
            var r = WorldArea.BlockerOf(d, building);
            Check(r != null && map.Collision.Hits(new RectI(r.Value.X + r.Value.W / 2, r.Value.Y + r.Value.H / 2, 1, 1)).Any(),
                "a building's footprint is not solid");
            var (_, x, y, _) = WorldArea.Object(d, building);
            var node = map.Area!.ThingNode(building);
            Check(node != null && node.Position == new Vector2(x, y - 48), $"building picture at {node?.Position}, anchor ({x}, {y})");
            // only the buckets near the view show: Lumen's, not the far corners'
            var shown = map.Area.Buckets.Where(b => b.Visible).ToList();
            Check(shown.Count > 0 && shown.Count < map.Area.Buckets.Count / 4, $"{shown.Count} of {map.Area.Buckets.Count} buckets shown");
            for (int i = 0; i < d.ObjectCount; i++)
            {
                int si = WorldArea.Object(d, i).Sprite;
                if (si < d.SpriteNames.Length && d.SpriteNames[si].Contains("gate"))
                {
                    Check(WorldArea.BlockerOf(d, i) == null, "a gate blocks");
                    return;
                }
            }
        }

        FlightScreen? TakeOff(bool raised)
        {
            var map = Overworld();
            _game.RaisedLand = raised;
            _game.EmitSignal(Game.SignalName.FlightRequested, map.Actors!.GetNode<AirshipObject>("Airship"));
            if (_game.CurrentScreen is FlightScreen flight) return flight;
            Fail("Fly opened no flight screen");
            return null;
        }

        void FlatFlightStandsThingsUp()
        {
            if (TakeOff(false) is not { } flight) return;
            var d = _game.CurrentMap!.Area!.Data!;
            Check(!flight.RaisedLand, "raised land is on by default");
            Check(flight.ThingCount == d.ObjectCount, $"{flight.ThingCount} billboards for {d.ObjectCount} things");
            var (_, x, y, _) = WorldArea.Object(d, 0);
            Check(flight.ThingPosition(0) == new Vector3(x, 0, y), $"flat billboard at {flight.ThingPosition(0)}, anchor ({x}, {y})");
            Check(flight.Ground.MaterialOverride is StandardMaterial3D { AlbedoTexture: var t } && t == d.Flight, "the ground isn't the area's flight picture");
            Check(flight.MapPoint == Lumen + new Vector2(2224, 4924), $"airship over {flight.MapPoint}, not its spot");
        }

        void RaisedLandKeepsTheSpot()
        {
            if (TakeOff(true) is not { } flight) return;
            var d = _game.CurrentMap!.Area!.Data!;
            Check(flight.RaisedLand, "raised land is off");
            Check(flight.Ground.Mesh is ArrayMesh, "the raised ground is not a height mesh");
            Check(flight.Ground.MaterialOverride is ShaderMaterial, "the raised ground has no relief shader");
            Check(flight.MapPoint.DistanceTo(Lumen + new Vector2(2224, 4924)) <= 2, $"raised: over {flight.MapPoint}");
            // over the climb: up on a terrace, the map point stays put through a switch each way
            flight.TestPlace(Lumen.X + 2600, 1500);
            var at = flight.MapPoint;
            Check(Mathf.Abs(at.Y - 1500) <= 4 && flight.Model.Y > 1500 + 200, $"over the climb: map {at}, world y {flight.Model.Y}");
            Check(flight.AirshipSprite.Position.Y > d.HeightAt(flight.Model.X, flight.Model.Y), "the airship is under the ground");
            flight.SetRaisedLand(false);
            Check(!flight.RaisedLand && flight.MapPoint.DistanceTo(at) <= 4 && flight.Ground.Mesh is PlaneMesh, $"flat again: {flight.MapPoint}");
            flight.SetRaisedLand(true);
            Check(flight.RaisedLand && flight.MapPoint.DistanceTo(at) <= 4, $"raised again: {flight.MapPoint}");
            var (_, x, y, depth) = WorldArea.Object(d, 0);
            Check(flight.ThingPosition(0) == new Vector3(x, depth - y, depth), $"raised billboard at {flight.ThingPosition(0)}");
        }

        void RaisedLandingLandsOnTheMapPoint()
        {
            if (TakeOff(true) is not { } flight) return;
            flight.TestPlace(Lumen.X + 2500, 4950);                       // Lumen's south road
            var at = flight.MapPoint;
            Check(!flight.LandingBlocked, $"can't land on the road at {at}");
            flight.Press("accept");                             // sinks, then lands
            for (int t = 0; t <= FlightModel.LandTicks + 5 && _game.CurrentScreen == flight; t++)
                flight.SimulateTick(false, false, false, false, false, false);
            Check(_game.CurrentScreen == null, "still flying after X and the landing");
            var spot = _game.AirshipSpot;
            Check(spot is { Map: "overworld" } s && Mathf.Abs(s.TopLeft.X + 24 - at.X) <= 1 && Mathf.Abs(s.TopLeft.Y + 24 - at.Y) <= 1,
                $"airship parked at {spot?.TopLeft}, flew over {at}");
        }

        void DebugMenuSwitchesRaisedLand()
        {
            Overworld();
            Tap("debug_overlay");
            if (_game.CurrentScreen is not DebugScreen screen) { Fail("no overlay"); return; }
            var maps = screen.Box("maps");
            int i = maps.ItemLabels.ToList().IndexOf(DebugScreen.RaisedLandLabel(false));
            Check(i == maps.ItemLabels.Count - 1, $"no raised-land switch last in {string.Join(",", maps.ItemLabels)}");
            Check(maps.Select(i), "can't select the switch");
            screen.Press("accept");
            Check(_game.RaisedLand && maps.ItemLabels[i] == DebugScreen.RaisedLandLabel(true), $"after: {_game.RaisedLand}, {maps.ItemLabels[i]}");
            Check(_game.CurrentScreen == screen, "the switch closed the overlay");
            screen.Press("accept");
            Check(!_game.RaisedLand && maps.ItemLabels[i] == DebugScreen.RaisedLandLabel(false), "a second accept didn't switch it back");
        }

        /// <summary>D over the flight opens the debug menu; its raised-land switch raises the land under the airship once the
        /// menu closes, keeping the spot.</summary>
        void DSwitchesRaisedLandInFlight()
        {
            if (TakeOff(false) is not { } flight) return;
            for (int t = 0; t <= FlightModel.TakeOffTicks + 2; t++) flight.SimulateTick(false, false, false, false, false, false);
            var at = flight.MapPoint;
            flight.Press("debug_overlay");
            if (_game.CurrentScreen is not DebugScreen screen) { Fail("D in flight opened no debug menu"); return; }
            var maps = screen.Box("maps");
            int i = maps.ItemLabels.ToList().IndexOf(DebugScreen.RaisedLandLabel(false));
            Check(i >= 0 && maps.Select(i), "no raised-land switch over the flight");
            screen.Press("accept");
            screen.Press("cancel");
            Check(_game.CurrentScreen == flight, $"after the menu: {_game.CurrentScreen?.GetType().Name}");
            _player.SimulateTick(null);
            flight.SimulateTick(false, false, false, false, false, false);
            Check(flight.RaisedLand, "the flight didn't raise the land after the switch");
            Check(flight.MapPoint.DistanceTo(at) <= 4, $"the spot moved: {at} -> {flight.MapPoint}");
        }

        void Tap(string action) { _keys.Pressed(action); _keys.Released(action); }
    }
}
