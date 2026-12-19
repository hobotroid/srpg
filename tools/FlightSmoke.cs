#nullable enable
using System;
using System.Collections.Generic;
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
    /// <summary>Headless check of the airship on the ground and of the Mode 7 flight screen.
    /// Prints VERIFY OK and exits 0, else exits 1.</summary>
    public partial class FlightSmoke : Node
    {
        const string CarlId = "carl";
        const string PhilId = "phillip lasko";

        int _failures;
        Game _game = null!;
        PlayerController _player = null!;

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

            Run(nameof(AirshipOffersThreeChoices), AirshipOffersThreeChoices);
            Run(nameof(RestHealsEveryone), RestHealsEveryone);
            Run(nameof(LeaveDoesNothing), LeaveDoesNothing);
            Run(nameof(FlyAsksForFlight), FlyAsksForFlight);
            Run(nameof(AirshipSpotIsUsedOnLoad), AirshipSpotIsUsedOnLoad);
            Run(nameof(NewGameForgetsTheSpot), NewGameForgetsTheSpot);
            Run(nameof(FlyOpensTheFlightScreen), FlyOpensTheFlightScreen);
            Run(nameof(SteeringMovesTheModel), SteeringMovesTheModel);
            Run(nameof(ShadowIsInView), ShadowIsInView);
            Run(nameof(LandingOnClearGround), LandingOnClearGround);
            Run(nameof(BlockedLandingKeepsFlying), BlockedLandingKeepsFlying);
            Run(nameof(AirshipStaysWhereItLanded), AirshipStaysWhereItLanded);
            Run(nameof(NoEncountersWhileFlying), NoEncountersWhileFlying);
            Run(nameof(KeyHeldFromTheDialogDoesNotLand), KeyHeldFromTheDialogDoesNotLand);
            Run(nameof(PlayerStartArrivalStepsOffTheAirship), PlayerStartArrivalStepsOffTheAirship);
            Run(nameof(FlightFillsWideView), FlightFillsWideView);
            Run(nameof(ResizeWhileFlying), ResizeWhileFlying);
            Run(nameof(AirshipCannotLandOnShipSpot), AirshipCannotLandOnShipSpot);
            Run(nameof(TallTilesAreMarked), TallTilesAreMarked);
            Run(nameof(TrunkTileIsPlaced), TrunkTileIsPlaced);
            Run(nameof(TallTilesStandUp), TallTilesStandUp);
            Run(nameof(GroundHasNoTallTiles), GroundHasNoTallTiles);
            Run(nameof(ThingsFaceTheCamera), ThingsFaceTheCamera);
            Run(nameof(ShipStandsWhenParkedHere), ShipStandsWhenParkedHere);
            Run(nameof(PeopleAndChestsStand), PeopleAndChestsStand);
            Run(nameof(MarkersAndPartyDontStand), MarkersAndPartyDontStand);
            Run(nameof(OpenedChestShowsOpen), OpenedChestShowsOpen);
            Run(nameof(MovedThingFollows), MovedThingFollows);
            Run(nameof(HiddenThingHides), HiddenThingHides);
            Run(nameof(FlatObjectsStayFlat), FlatObjectsStayFlat);
            Run(nameof(ShipBlocksTheAirship), ShipBlocksTheAirship);
            Run(nameof(BigTreeBlocksLowNotHigh), BigTreeBlocksLowNotHigh);
            Run(nameof(TakeoffInsideCanLeave), TakeoffInsideCanLeave);
            Run(nameof(ThingInTheWayTurnsSeeThrough), ThingInTheWayTurnsSeeThrough);
            Run(nameof(ShipPictureBlendsItsShadow), ShipPictureBlendsItsShadow);
            Run(nameof(CutOutsStandInFlight), CutOutsStandInFlight);
            Run(nameof(CrossedLookCrossesTreesAndShip), CrossedLookCrossesTreesAndShip);
            Run(nameof(ToggleLookFlipsAndRebuilds), ToggleLookFlipsAndRebuilds);
            Run(nameof(ReleaseBuildAlwaysFacesYou), ReleaseBuildAlwaysFacesYou);
            Run(nameof(DebugMenuOpensOverFlight), DebugMenuOpensOverFlight);
            Run(nameof(DebugWarpEndsTheFlight), DebugWarpEndsTheFlight);
            Run(nameof(ReleaseBuildHasNoDebugMenuInFlight), ReleaseBuildHasNoDebugMenuInFlight);
            Run(nameof(ShadowTurnsWithTheCamera), ShadowTurnsWithTheCamera);
            Run(nameof(TakeOffRisesFromTheGround), TakeOffRisesFromTheGround);
            Run(nameof(LandingSinksBeforeTheMapComesBack), LandingSinksBeforeTheMapComesBack);
        }

        static readonly Vector2I Wide169 = new(1920, 1080);
        static readonly Vector2 View169 = new(853, 480);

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

        /// <summary>The ship's overworld spot is never landable for the airship, with the ship there or away: inside any of
        /// its no-landing rects (head, stalk, base, doorstep) is blocked, but ground right beside the ship is not.</summary>
        void AirshipCannotLandOnShipSpot()
        {
            foreach (var at in new[] { ShipPlace.Overworld, ShipPlace.Moon })
            {
                var flight = TakeOff(at);
                if (flight == null) return;
                var map = _game.CurrentMap!;
                Check((map.Actors!.GetChildren().OfType<ShipObject>().Any() == (at == ShipPlace.Overworld)),
                    $"ship presence wrong with ShipAt={at}");
                var zones = map.NoLanding;
                Check(zones.Count == 7, $"mode7 has {zones.Count} no-landing rects");
                var leader = _game.Leader!;
                foreach (var z in zones)
                    foreach (var spot in new[] { new Vector2(z.X + z.W / 2f, z.Y + z.H / 2f), new Vector2(z.X + 1, z.Y + 1), new Vector2(z.X + z.W - 1, z.Y + z.H - 1) })
                    {
                        flight.TestPlace(spot.X, spot.Y);
                        Check(!flight.Model.CanLand(map.Collision, leader.FeetLocal, leader.Data.Width, zones), $"ShipAt={at}: CanLand true at {spot}");
                        Check(flight.LandingBlocked, $"ShipAt={at}: LandingBlocked false at {spot}");
                    }
                // Right beside the ship: the zones alone don't block (the map's own blockers aside).
                foreach (var spot in new[] { new Vector2(999, 840), new Vector2(1257, 840), new Vector2(1040, 744), new Vector2(1290, 600) })
                {
                    flight.TestPlace(spot.X, spot.Y);
                    Check(flight.Model.CanLand(new CollisionWorld(), leader.FeetLocal, leader.Data.Width, zones), $"ShipAt={at}: the zones block {spot}, beside the ship");
                }
                flight.TestPlace(ClearSpot.X, ClearSpot.Y);
                Check(!flight.LandingBlocked, $"ShipAt={at}: clear grass is blocked");
                _game.CloseScreen();
                _game.NewGame();
                _player.SimulateTick(null);
            }
        }

        /// <summary>Runs a case with Pace instant, then puts the shared state back.</summary>
        void Run(string name, Action check)
        {
            Pace.Current = Pace.Mode.Instant;
            try { check(); }
            catch (Exception e) { Fail($"{name}: exception: {e}"); }
            finally
            {
                Pace.Reset();
                _game.CombatRandom = new MasterRandom();
                _game.EncounterRandom = new MasterRandom();
                _game.NewGame();
                _player.SimulateTick(null);   // let a closed screen's unlock take effect
            }
        }

        DialogBox? Dialog => _game.CurrentScreen as DialogBox;
        AirshipObject Airship => _game.CurrentMap!.Actors!.GetNode<AirshipObject>("Airship");

        /// <summary>A fresh game on mode7, with the leader walked up into the airship and X pressed: its dialog is open.</summary>
        AirshipObject TalkToAirship(ShipPlace shipAt = ShipPlace.Moon)
        {
            _game.NewGame();
            _game.ShipAt = shipAt;
            _game.ChangeMap("mode7");
            return WalkIntoAirship();
        }

        /// <summary>Puts the party just under the airship, walks the leader up into it and presses X.</summary>
        AirshipObject WalkIntoAirship()
        {
            var airship = Airship;
            var rect = airship.BlockerRect;
            var f = _game.Leader!.FeetLocal;
            _game.PlaceParty(new Vector2I(rect.X + rect.W / 2 - (f.X + f.W / 2), rect.Y + rect.H - f.Y + 4), Direction.Up);
            for (int t = 0; t < 10; t++) _player.SimulateTick(Direction.Up);
            _player.SimulateTick(null);
            _player.AcceptPressed();
            _player.AcceptReleased();
            return airship;
        }

        void AirshipOffersThreeChoices()
        {
            TalkToAirship();
            var d = Dialog;
            Check(d != null, $"airship dialog opens (screen {_game.CurrentScreen?.GetType().Name})");
            if (d == null) return;
            Check(d.Text == "The airship hums, ready to go.", $"text '{d.Text}'");
            Check(d.Choices.SequenceEqual(new[] { "Fly", "Rest", "Leave" }), $"choices {string.Join(",", d.Choices)}");
        }

        void RestHealsEveryone()
        {
            TalkToAirship();
            _game.Party.Hp[CarlId] = 3; _game.Party.Mp[CarlId] = 0;
            _game.Party.Hp[PhilId] = 0;
            var d = Dialog;
            Check(d != null, "dialog open");
            if (d == null) return;
            d.Press("move_down"); d.Press("accept");   // Rest
            Check(Dialog?.Text == "You rest aboard the airship. Everyone feels better.", $"rest text '{Dialog?.Text}'");
            Dialog?.Press("accept");
            Check(_game.CurrentScreen == null, "dialog closed");
            var members = _game.Party.Members;
            Check(members.All(m => _game.Party.Hp[m.Id] == m.Hp && _game.Party.Mp[m.Id] == m.Mp),
                $"carl {_game.Party.Hp[CarlId]}/{_game.Party.Mp[CarlId]}, phil {_game.Party.Hp[PhilId]}/{_game.Party.Mp[PhilId]}");
            Check(_game.Party.Hp[PhilId] > 0, "Phil still dead");
        }

        void LeaveDoesNothing()
        {
            TalkToAirship();
            _game.Party.Hp[CarlId] = 3;
            int flights = 0;
            Game.FlightRequestedEventHandler counter = _ => flights++;
            _game.FlightRequested += counter;
            try
            {
                var d = Dialog;
                Check(d != null, "dialog open");
                if (d == null) return;
                d.Press("move_down"); d.Press("move_down"); d.Press("accept");   // Leave
                Check(Dialog?.Text == "Maybe later.", $"leave text '{Dialog?.Text}'");
                Dialog?.Press("accept");
                Check(_game.CurrentScreen == null, "dialog closed");
                Check(_game.Party.Hp[CarlId] == 3, $"Carl's Hp {_game.Party.Hp[CarlId]}");
                Check(flights == 0, $"{flights} flights");
            }
            finally { _game.FlightRequested -= counter; }
        }

        void FlyAsksForFlight()
        {
            var airship = TalkToAirship();
            int flights = 0;
            AirshipObject? got = null;
            Game.FlightRequestedEventHandler handler = a => { flights++; got = a; };
            _game.FlightRequested += handler;
            try
            {
                var d = Dialog;
                Check(d != null, "dialog open");
                if (d == null) return;
                d.Press("accept");   // Fly
                Check(Dialog?.Text == "Hold on tight!", $"fly text '{Dialog?.Text}'");
                Check(flights == 0, "flight asked for before the line was read");
                Dialog?.Press("accept");
                Check(flights == 1 && got == airship, $"{flights} flights, airship {got?.Name}");
            }
            finally { _game.FlightRequested -= handler; }
        }

        void AirshipSpotIsUsedOnLoad()
        {
            _game.NewGame();
            _game.ChangeMap("mode7");
            var home = Airship.Position;
            Check(home == new Vector2(480, 239), $"home {home}");
            _game.AirshipSpot = ("mode7", new Vector2I(960, 960));
            _game.ChangeMap("plane2");
            _game.ChangeMap("mode7");
            var airship = Airship;
            Check(airship.Position == new Vector2(960, 960), $"airship at {airship.Position}");
            var blocker = airship.BlockerRect;
            Check(blocker.X == (int)airship.Position.X && blocker.Y == (int)airship.Position.Y, $"blocker rect {blocker.X},{blocker.Y}");
            Check(!_game.CurrentMap!.Collision.Hits(new RectI(480, 239, 48, 48)).Any(), "a blocker is still at the old spot");
            // a spot on another map leaves this one alone
            _game.AirshipSpot = ("dungeon", new Vector2I(48, 48));
            _game.ChangeMap("plane2");
            _game.ChangeMap("mode7");
            Check(Airship.Position == new Vector2(480, 239), $"other map's spot moved it to {Airship.Position}");
        }

        void NewGameForgetsTheSpot()
        {
            _game.NewGame();
            _game.ChangeMap("mode7");
            _game.AirshipSpot = ("mode7", new Vector2I(960, 960));
            _game.NewGame();
            Check(_game.AirshipSpot == null, "spot survived NewGame");
            _game.ChangeMap("mode7");
            Check(Airship.Position == new Vector2(480, 239), $"airship at {Airship.Position}");
        }

        // ---------------------------------------------------------------- flight (Main's real FlightDirector)

        FlightScreen? Flight => _game.CurrentScreen as FlightScreen;

        /// <summary>A fresh game on mode7, Fly chosen and "Hold on tight!" read: the flight screen should be open. With
        /// <paramref name="rise"/>, ticked (no keys) until the airship is up and flying.</summary>
        FlightScreen? TakeOff(ShipPlace shipAt = ShipPlace.Moon, bool rise = true)
        {
            TalkToAirship(shipAt);
            Dialog?.Press("accept");   // Fly
            Dialog?.Press("accept");   // Hold on tight!
            var f = Flight;
            Check(f != null, $"flight screen opens (screen {_game.CurrentScreen?.GetType().Name})");
            if (f != null && rise)
            {
                for (int t = 0; t < FlightModel.TakeOffTicks; t++) f.SimulateTick(false, false, false, false, false, false);
                Check(f.Model.Phase == FlightPhase.Flying, $"still {f.Model.Phase} after {FlightModel.TakeOffTicks} ticks");
            }
            return f;
        }

        /// <summary>X, then ticks (no keys) while the airship sinks, until the flight screen closes (at most LandTicks).</summary>
        void PressLand(FlightScreen flight)
        {
            flight.Press("accept");
            for (int t = 0; t < FlightModel.LandTicks && _game.CurrentScreen == flight; t++)
                flight.SimulateTick(false, false, false, false, false, false);
        }

        static bool HasBlocker(GameMap map, object tag) => map.Collision.All().Any(b => b.Tag == tag);

        /// <summary>A cell of mode7's collidable layer by the castle door: the centre of the castle rock.</summary>
        public static Vector2 CastleRock(GameMap map)
        {
            var layer = map.GetNode<TileMapLayer>("collidable layer");
            var ts = layer.TileSet.TileSize;
            var door = map.Actors!.GetNode<Portal>("Portal_to_castle").Position + new Vector2(24, 24);
            var cell = layer.GetUsedCells()
                .Select(c => new Vector2(c.X * ts.X + ts.X / 2f, c.Y * ts.Y + ts.Y / 2f))
                .Where(p => p.X >= 48 && p.Y >= 48)
                .OrderBy(p => p.DistanceTo(door))
                .First();
            return cell;
        }

        static Vector2 Centre(RectI r) => new(r.X + r.W / 2f, r.Y + r.H / 2f);

        /// <summary>Open grass north of the airship's home: 10 forward ticks from takeoff.</summary>
        static readonly Vector2 ClearSpot = new(504, 163);

        void FlyOpensTheFlightScreen()
        {
            var flight = TakeOff();
            if (flight == null) return;
            var map = _game.CurrentMap!;
            var airship = Airship;
            Check(_game.MapHost is Node2D { Visible: false }, "MapHost still visible");
            Check(!airship.Visible, "airship node still visible");
            Check(airship.CollisionHandle == 0 && !HasBlocker(map, airship), "the airship's blocker is still in the collision world");
            Check(!HasBlocker(map, _game.Leader!), "the leader's blocker is still in the collision world");
            Check(_game.InputLocked, "input not locked");
            _player.SimulateTick(null);
            Check(_game.InputLocked, "input unlocked at the end of the tick under the flight screen");
            Check(Flight == flight, "flight screen gone after a tick");
            Check(flight.Model.X == 504 && flight.Model.Y == 263 && flight.Model.Altitude == FlightModel.MinAltitude,
                $"model starts at {flight.Model.X},{flight.Model.Y} alt {flight.Model.Altitude}");
            Check(!flight.LandingBlocked, "landing blocked on the airship's own spot");
        }

        void SteeringMovesTheModel()
        {
            var flight = TakeOff();
            if (flight == null) return;
            float x0 = flight.Model.X, y0 = flight.Model.Y;
            for (int t = 0; t < 30; t++) flight.SimulateTick(false, false, false, true, false, false);
            for (int t = 0; t < 10; t++) flight.SimulateTick(true, false, false, false, false, false);
            float dx = flight.Model.X - x0, dy = flight.Model.Y - y0;
            Check(Mathf.Abs(dx - 100) < 0.01f && Mathf.Abs(dy) < 0.01f, $"moved {dx},{dy}");
            var sprite = flight.AirshipSprite.Position;
            Check(sprite.IsEqualApprox(new Vector3(flight.Model.X, flight.Model.Altitude, flight.Model.Y)), $"airship sprite at {sprite}");
            for (int t = 0; t < 5; t++) flight.SimulateTick(false, false, false, false, true, false);
            Check(flight.Model.Altitude == 150, $"altitude {flight.Model.Altitude} after climbing 5 ticks");
        }

        /// <summary>The airship and its shadow project inside the 640x480 view at the lowest and the highest altitude.</summary>
        void ShadowIsInView()
        {
            var flight = TakeOff();
            if (flight == null) return;
            CheckInView(flight, "min altitude");
            for (int t = 0; t < 30; t++) flight.SimulateTick(false, false, false, false, true, false);
            Check(flight.Model.Altitude == FlightModel.MaxAltitude, $"altitude {flight.Model.Altitude}");
            CheckInView(flight, "max altitude");
        }

        void CheckInView(FlightScreen flight, string when)
        {
            var cam = flight.Camera;
            var size = (Vector2)flight.GetNode<SubViewport>("Viewport").Size;
            foreach (var (name, sprite) in new[] { ("shadow", flight.Shadow), ("airship", flight.AirshipSprite) })
            {
                var p = sprite.GlobalPosition;
                var s = cam.UnprojectPosition(p);
                bool inside = !cam.IsPositionBehind(p) && s.X >= 0 && s.X <= size.X && s.Y >= 0 && s.Y <= size.Y;
                Check(inside, $"{when}: {name} at {p} projects to {s}, outside the view");
                GD.Print($"ShadowIsInView {when}: {name} at {s.Y / size.Y:P0} down");
            }
        }

        void LandingOnClearGround()
        {
            var flight = TakeOff();
            if (flight == null) return;
            var map = _game.CurrentMap!;
            var airship = Airship;
            for (int t = 0; t < 10; t++) flight.SimulateTick(true, false, false, false, false, false);
            Check(new Vector2(Mathf.Round(flight.Model.X), Mathf.Round(flight.Model.Y)) == ClearSpot, $"at {flight.Model.X},{flight.Model.Y}");
            Check(!flight.LandingBlocked, "landing blocked on open grass");
            var rect = flight.Model.AirshipRect;
            PressLand(flight);
            Check(_game.CurrentScreen == null, $"screen {_game.CurrentScreen?.GetType().Name} still open after landing");
            Check(airship.Visible && airship.Position == new Vector2(rect.X, rect.Y), $"airship node at {airship.Position}, visible {airship.Visible}");
            Check(airship.BlockerRect == rect, $"airship blocker rect {airship.BlockerRect}");
            Check(airship.CollisionHandle != 0 && map.Collision.All().Any(b => b.Handle == airship.CollisionHandle && b.Tag == airship && b.Rect == rect
                && b.Kind == BlockerKind.Airship), "airship blocker not at the new rect");
            Check(_game.AirshipSpot == ("mode7", new Vector2I(rect.X, rect.Y)), $"spot {_game.AirshipSpot}");

            var leader = _game.Leader!;
            var feet = leader.FeetRect;
            Check(feet.Y == rect.Y + rect.H, $"leader feet {feet} not just under airship {rect}");
            var (lx, ly) = FlightModel.LeaderTopLeft(rect, leader.FeetLocal, leader.Data.Width);
            Check(leader.PixelPos == new Vector2I(lx, ly) && lx + leader.Data.Width / 2 == rect.X + rect.W / 2,
                $"leader at {leader.PixelPos}, not centred under {rect}");
            Check(leader.Facing == Direction.Down, $"leader faces {leader.Facing}");
            Check(_game.PartyActors.All(a => a.PixelPos == leader.PixelPos && a.Visible), "followers not on the leader, or someone hidden");
            Check(leader.CollisionHandle != 0 && map.Collision.All().Any(b => b.Handle == leader.CollisionHandle && b.Rect == feet),
                "leader blocker not at its feet");
            Check(_game.MapHost is Node2D { Visible: true }, "MapHost hidden after landing");
            _player.SimulateTick(null);
            Check(!_game.InputLocked, "input still locked after landing");
        }

        void BlockedLandingKeepsFlying()
        {
            var flight = TakeOff();
            if (flight == null) return;
            var map = _game.CurrentMap!;
            var actors = map.Actors!;
            var box = actors.GetNode<BoxObject>("Box");
            var spots = new (string Name, Vector2 Centre)[]
            {
                ("solid tile", CastleRock(map)),
                ("Joshua", Centre(actors.GetNode<NpcSpawn>("Npc_joshua").BlockerRect)),
                ("the townsman", Centre(actors.GetNode<NpcSpawn>("Npc_townsman").BlockerRect)),
                ("a box", Centre(box.BlockerRect)),
                ("the moon portal", Centre(actors.GetNode<Portal>("Portal_to_moon").BlockerRect)),
                ("the map's bottom edge", new Vector2(1200, map.PixelSize.Y - FlightModel.Half)),
                // the airship itself is clear, but the leader's feet would land on the box
                ("feet on a box", new Vector2(Centre(box.BlockerRect).X, box.BlockerRect.Y - FlightModel.Half)),
            };
            foreach (var (name, centre) in spots)
            {
                flight.TestPlace(centre.X, centre.Y);
                flight.SimulateTick(false, false, false, false, false, false);
                Check(flight.LandingBlocked, $"{name}: landing not blocked at {centre}");
                if (name == "feet on a box")
                    Check(!map.Collision.Hits(flight.Model.AirshipRect).Any(), $"{name}: the airship itself hits something");
                Check(flight.ShadowShowsBlocked, $"{name}: shadow not red");
                flight.Press("accept");
                Check(Flight == flight, $"{name}: X closed the flight screen");
                Check(_game.AirshipSpot == null, $"{name}: spot set to {_game.AirshipSpot}");

                flight.TestPlace(ClearSpot.X, ClearSpot.Y);
                flight.SimulateTick(false, false, false, false, false, false);
                Check(!flight.LandingBlocked, $"{name}: still blocked back on clear ground");
                Check(!flight.ShadowShowsBlocked, $"{name}: shadow still red on clear ground");
            }
            // the airship sprite follows a test placement too
            Check(flight.AirshipSprite.Position.X == ClearSpot.X && flight.AirshipSprite.Position.Z == ClearSpot.Y, $"sprite at {flight.AirshipSprite.Position}");
        }

        void AirshipStaysWhereItLanded()
        {
            var flight = TakeOff();
            if (flight == null) return;
            flight.TestPlace(ClearSpot.X, ClearSpot.Y);
            var rect = flight.Model.AirshipRect;
            PressLand(flight);
            Check(_game.CurrentScreen == null, "didn't land");
            _player.SimulateTick(null);
            _game.ChangeMap("moon", "to_mode7");
            _game.ChangeMap("mode7", "to_moon");
            var airship = Airship;
            Check(airship.Position == new Vector2(rect.X, rect.Y), $"airship back at {airship.Position}, landed at {rect}");
            Check(airship.BlockerRect == rect && HasBlocker(_game.CurrentMap!, airship), $"blocker {airship.BlockerRect}");
            WalkIntoAirship();
            var d = Dialog;
            Check(d != null && d.Choices.SequenceEqual(new[] { "Fly", "Rest", "Leave" }),
                $"talking at the new spot: {_game.CurrentScreen?.GetType().Name} {string.Join(",", d?.Choices ?? Array.Empty<string>())}");
        }

        void NoEncountersWhileFlying()
        {
            _game.EncounterRandom = new LowRandom();   // threshold 100
            int fights = 0;
            Game.RandomEncounterRequestedEventHandler counter = () => fights++;
            _game.RandomEncounterRequested += counter;
            try
            {
                var flight = TakeOff();
                if (flight == null) return;
                Check(_game.Encounters.Threshold == 100, $"threshold {_game.Encounters.Threshold}");
                _game.Encounters.Reset();   // the walk up to the airship counted
                for (int t = 0; t < 200; t++)
                {
                    flight.SimulateTick(true, false, false, false, false, false);
                    _player.SimulateTick(Direction.Up);
                }
                Check(_game.Encounters.Count == 0, $"count {_game.Encounters.Count}");
                Check(fights == 0 && Flight == flight, $"{fights} fights, screen {_game.CurrentScreen?.GetType().Name}");
            }
            finally { _game.RandomEncounterRequested -= counter; }
        }

        /// <summary>The airship parked on mode7's PlayerStart: a later arrival there (a warp with no arrival id, or an
        /// unmatched one) puts the party beside it, not inside its blocker.</summary>
        void PlayerStartArrivalStepsOffTheAirship()
        {
            var flight = TakeOff();
            if (flight == null) return;
            var start = _game.CurrentMap!.Actors!.GetNode<PlayerStart>("PlayerStart");
            var sp = new Vector2I(Mathf.RoundToInt(start.Position.X), Mathf.RoundToInt(start.Position.Y));
            flight.TestPlace(sp.X + FlightModel.Half, sp.Y + FlightModel.Half);
            Check(flight.Model.AirshipRect.X == sp.X && flight.Model.AirshipRect.Y == sp.Y, $"airship rect {flight.Model.AirshipRect}, start {sp}");
            Check(!flight.LandingBlocked, "landing on the PlayerStart is blocked");
            PressLand(flight);
            Check(_game.CurrentScreen == null, "didn't land");
            _player.SimulateTick(null);
            var feetAtStart = _game.Leader!.FeetLocal.Offset(sp.X, sp.Y);
            Check(_game.CurrentMap!.Collision.Hits(feetAtStart).Any(h => h.Tag == Airship), "the airship does not cover the start");

            foreach (var arrival in new string?[] { null, "no_such_portal" })
            {
                _game.ChangeMap("mode7", arrival);
                var map = _game.CurrentMap!;
                var leader = _game.Leader!;
                var hits = map.Collision.Hits(leader.FeetRect).Where(h => h.Handle != leader.CollisionHandle).ToList();
                Check(hits.Count == 0, $"arrival '{arrival ?? "none"}': leader at {leader.PixelPos} hits {string.Join(",", hits.Select(h => h.Kind))}");
                Check(leader.PixelPos != sp, $"arrival '{arrival ?? "none"}': leader on the start");
            }
        }

        void KeyHeldFromTheDialogDoesNotLand()
        {
            TalkToAirship();
            Dialog?.Press("accept");   // Fly
            var d = Dialog;
            Check(d?.Text == "Hold on tight!", $"text '{d?.Text}'");
            if (d == null) return;
            // X goes down on the dialog and its line closes (as a release would), opening the flight screen ...
            d._UnhandledInput(new InputEventAction { Action = "accept", Pressed = true });
            d.Press("accept");
            var flight = Flight;
            Check(flight != null, "flight screen didn't open");
            if (flight == null) return;
            Check(!flight.LandingBlocked, "the airship's own spot is blocked");
            // ... and that X's release reaches the flight screen: it began elsewhere, so it doesn't land
            flight._UnhandledInput(new InputEventAction { Action = "accept", Pressed = false });
            Check(Flight == flight && flight.Model.Phase == FlightPhase.TakingOff, $"the dialog's X landed the airship ({flight.Model.Phase})");
            for (int t = 0; t < FlightModel.TakeOffTicks; t++) flight.SimulateTick(false, false, false, false, false, false);
            // a fresh X, pressed and released while flying, does land
            flight._UnhandledInput(new InputEventAction { Action = "accept", Pressed = true });
            flight._UnhandledInput(new InputEventAction { Action = "accept", Pressed = false });
            Check(flight.Model.Phase == FlightPhase.Landing, $"a fresh X gave {flight.Model.Phase}");
            for (int t = 0; t < FlightModel.LandTicks; t++) flight.SimulateTick(false, false, false, false, false, false);
            Check(_game.CurrentScreen == null, "a fresh X didn't land");
        }

        // ---------------------------------------------------------------- widescreen

        /// <summary>The sky and the 3D view's picture fill the view; the 3D view renders at the window's real pixels.</summary>
        void CheckFlightSizes(FlightScreen flight, Vector2 view, Vector2I window, string when)
        {
            Check(flight.Position == Vector2.Zero && flight.Size == view, $"{when}: screen at {flight.Position} size {flight.Size}, expected {view}");
            var sky = flight.GetNode<TextureRect>("Sky");
            Check(sky.Position == Vector2.Zero && sky.Size == view, $"{when}: sky at {sky.Position} size {sky.Size}, expected {view}");
            Check(sky.StretchMode == TextureRect.StretchModeEnum.KeepAspectCovered, $"{when}: sky stretch {sky.StretchMode}");
            var shown = flight.GetNode<TextureRect>("View");
            Check(shown.Position == Vector2.Zero && shown.Size == view, $"{when}: view at {shown.Position} size {shown.Size}, expected {view}");
            var viewport = flight.GetNode<SubViewport>("Viewport");
            Check(viewport.Size == window, $"{when}: viewport size {viewport.Size}, expected {window}");
            Check(shown.Texture == viewport.GetTexture(), $"{when}: the view doesn't show the viewport");
            Check(viewport.RenderTargetUpdateMode == SubViewport.UpdateMode.Always, $"{when}: viewport update mode {viewport.RenderTargetUpdateMode}");
        }

        void FlightFillsWideView()
        {
            AtWindowSize(Wide169, () =>
            {
                Check(_game.ViewSize == View169, $"view {_game.ViewSize}, expected {View169}");
                var flight = TakeOff();
                if (flight == null) return;
                CheckFlightSizes(flight, View169, Wide169, "16:9");
                CheckInView(flight, "16:9");
            });
        }

        void ResizeWhileFlying()
        {
            var flight = TakeOff();
            if (flight == null) return;
            CheckFlightSizes(flight, new Vector2(640, 480), Game.BaseView, "4:3");
            AtWindowSize(Wide169, () =>
            {
                CheckFlightSizes(flight, View169, Wide169, "after resizing to 16:9");
                // a smaller 16:9 window: the view stays 853x480, but the 3D view follows the window's real pixels
                var smaller = new Vector2I(1706, 960);
                GetTree().Root.Size = smaller;
                CheckFlightSizes(flight, View169, smaller, "after resizing to 1706x960");
                flight.TestPlace(ClearSpot.X, ClearSpot.Y);
                Check(!flight.LandingBlocked, "landing blocked on open grass at 16:9");
                var rect = flight.Model.AirshipRect;
                PressLand(flight);
                Check(_game.CurrentScreen == null, $"screen {_game.CurrentScreen?.GetType().Name} still open after landing at 16:9");
                Check(Airship.Visible && Airship.Position == new Vector2(rect.X, rect.Y), $"airship at {Airship.Position}, landed at {rect}");
                Check(_game.MapHost is Node2D { Visible: true }, "MapHost hidden after landing at 16:9");
            });
        }

        // ---------------------------------------------------------------- tall tiles standing up

        static GameMap FreshMode7() => GD.Load<PackedScene>("res://maps/mode7.tscn").Instantiate<GameMap>();

        /// <summary>The tileset's <c>tall</c> mark is on exactly the tiles it should be on.</summary>
        void TallTilesAreMarked()
        {
            var map = FreshMode7();
            try
            {
                var source = (TileSetAtlasSource)map.GetNode<TileMapLayer>("Floor").TileSet.GetSource(1);
                var marked = new System.Collections.Generic.List<Vector2I> { new(2, 0), new(16, 0), new(16, 1) };
                for (int x = 6; x <= 10; x++)
                    for (int y = 23; y <= 28; y++) marked.Add(new Vector2I(x, y));
                foreach (var atlas in marked)
                    Check(source.GetTileData(atlas, 0).GetCustomData("tall").AsBool(), $"tile {atlas} not marked tall");
                foreach (var atlas in new[] { new Vector2I(1, 0), new Vector2I(14, 0) })
                    Check(!source.GetTileData(atlas, 0).GetCustomData("tall").AsBool(), $"tile {atlas} marked tall");
            }
            finally { map.Free(); }
        }

        /// <summary>The big tree's trunk is on mode7's "above ground" layer.</summary>
        void TrunkTileIsPlaced()
        {
            var map = FreshMode7();
            try
            {
                var layer = map.GetNode<TileMapLayer>("above ground");
                Check(layer.GetCellAtlasCoords(new Vector2I(20, 6)) == new Vector2I(8, 28),
                    $"trunk cell is {layer.GetCellAtlasCoords(new Vector2I(20, 6))}");
            }
            finally { map.Free(); }
        }

        void TallTilesStandUp()
        {
            var flight = TakeOff();
            if (flight == null) return;
            var tiles = flight.Standing.Things.Where(t => t.Source == null).ToList();
            Check(tiles.Count == 16, $"{tiles.Count} tile things, want 16");
            StandingThing? Find(Vector2 at) => tiles.FirstOrDefault(t => t.Base == at);
            var bigTree = Find(new Vector2(984, 336));
            Check(bigTree != null && bigTree.Width == 240 && bigTree.Height == 288, "big tree thing wrong or missing");
            var castle = Find(new Vector2(456, 192));
            Check(castle != null && castle.Height == 96, "castle thing wrong or missing");
            var small = Find(new Vector2(264, 96));
            Check(small != null && small.Height == 48, "single-tile thing wrong or missing");
            foreach (var t in tiles)
            {
                Check(t.Pivots.Count == 1, $"{t.Label}: {t.Pivots.Count} pivots");
                Check(t.Shadow != null, $"{t.Label}: no shadow");
            }
        }

        void GroundHasNoTallTiles()
        {
            var map = FreshMode7();
            try
            {
                Check(TallTileScan.Entries(map).Count > 0, "no tall tiles to lift");
                TallTileScan.LiftFromGround(map);
                Check(TallTileScan.Entries(map).Count == 0, "tall tiles left on the ground");
                var floor = map.GetNode<TileMapLayer>("Floor");
                foreach (var cell in new[] { new Vector2I(9, 2), new Vector2I(9, 3), new Vector2I(5, 1), new Vector2I(20, 3) })
                    Check(floor.GetCellAtlasCoords(cell) == new Vector2I(1, 0) && floor.GetCellSourceId(cell) == 1,
                        $"floor at {cell} is {floor.GetCellAtlasCoords(cell)}, want grass");
                var water = new Vector2I(3, 3);
                Check(map.GetNode<TileMapLayer>("collidable layer").GetCellAtlasCoords(water) == new Vector2I(14, 0), "water at (3,3) lost");
                Check(floor.GetCellSourceId(water) < 0, "floor filled under water at (3,3)");
            }
            finally { map.Free(); }
        }

        void ThingsFaceTheCamera()
        {
            var flight = TakeOff();
            if (flight == null) return;
            flight.SimulateTick(false, false, true, false, false, false);
            var cam = flight.Camera.Position;
            foreach (var t in flight.Standing.Things.Where(t => t.Source == null))
            {
                float want = Mathf.Atan2(cam.X - t.Base.X, cam.Z - t.Base.Y);
                foreach (var p in t.Pivots)
                    Check(Mathf.Abs(Mathf.AngleDifference(p.Rotation.Y, want)) < 1e-3f, $"{t.Label} faces {p.Rotation.Y}, want {want}");
            }
        }

        // ---------------------------------------------------------------- map objects standing up

        static StandingThing? ThingAt(FlightScreen flight, Vector2 at) =>
            flight.Standing.Things.FirstOrDefault(t => t.Source != null && t.Base == at);

        void ShipStandsWhenParkedHere()
        {
            var flight = TakeOff(ShipPlace.Overworld);
            if (flight == null) return;
            var ship = flight.Standing.Things.Where(t => t.Source is ShipObject).ToList();
            Check(ship.Count == 1, $"{ship.Count} ship things on the overworld");
            if (ship.Count == 1)
            {
                var t = ship[0];
                Check(t.Base == new Vector2(1128, 912) && t.Width == 336 && t.Height == 432, $"ship base {t.Base}, {t.Width}x{t.Height}");
                Check(t.Shadow == null, "the ship has a shadow of its own");
            }
            flight = TakeOff(ShipPlace.Moon);
            if (flight == null) return;
            Check(!flight.Standing.Things.Any(t => t.Source is ShipObject), "a ship stands with ShipAt = Moon");
        }

        void PeopleAndChestsStand()
        {
            var flight = TakeOff();
            if (flight == null) return;
            foreach (var (name, at, height) in new[]
            {
                ("Joshua", new Vector2(648, 96), 48f), ("townsman", new Vector2(747, 515), 48f),
                ("box", new Vector2(360, 192), 48f), ("box", new Vector2(360, 288), 48f), ("box", new Vector2(216, 288), 48f),
            })
            {
                var t = ThingAt(flight, at);
                Check(t != null, $"{name}: nothing stands at {at}");
                if (t == null) continue;
                Check(t.Height == height, $"{name}: height {t.Height}");
                Check(t.Shadow != null, $"{name}: no shadow");
                Check(t.Pivots.Count == 1, $"{name}: {t.Pivots.Count} pivots");
            }
        }

        void MarkersAndPartyDontStand()
        {
            var flight = TakeOff();
            if (flight == null) return;
            foreach (var t in flight.Standing.Things.Where(t => t.Source != null))
            {
                Check(t.Source is not (Portal or PlayerStart or NpcSpawn or AirshipObject), $"{t.Label}: a marker stands");
                Check(t.Source is not MapCharacter c || !_game.PartyActors.Contains(c), $"{t.Label}: a party member stands");
            }
        }

        void OpenedChestShowsOpen()
        {
            var flight = TakeOff();
            if (flight == null) return;
            var box = _game.CurrentMap!.Actors!.GetNode<BoxObject>("Box");
            var thing = flight.Standing.Things.FirstOrDefault(t => t.Source == box);
            Check(thing != null, "box not standing");
            if (thing == null) return;
            box.SetOpened();
            flight.SimulateTick(false, false, false, false, false, false);
            var sprite = (Sprite3D)thing.Pivots[0].GetChild(0);
            var want = UiGraphics.Tile48(BoxObject.OpenTile).Region;
            Check(sprite.RegionEnabled && sprite.RegionRect == want, $"box region {sprite.RegionRect}, want {want}");
        }

        void MovedThingFollows()
        {
            var flight = TakeOff();
            if (flight == null) return;
            var thing = ThingAt(flight, new Vector2(747, 515));
            Check(thing != null, "townsman not standing");
            if (thing == null) return;
            float before = thing.Pivots[0].Position.X;
            thing.Source!.Position += new Vector2(96, 0);
            flight.SimulateTick(false, false, false, false, false, false);
            Check(Mathf.Abs(thing.Pivots[0].Position.X - (before + 96)) < 1e-3f, $"pivot x {thing.Pivots[0].Position.X}, was {before}");
            Check(Mathf.Abs(thing.Shadow!.Position.X - (before + 96)) < 1e-3f, $"shadow x {thing.Shadow.Position.X}");
        }

        void HiddenThingHides()
        {
            var flight = TakeOff();
            if (flight == null) return;
            var thing = ThingAt(flight, new Vector2(648, 96));
            Check(thing != null, "Joshua not standing");
            if (thing == null) return;
            thing.Source!.Visible = false;
            flight.SimulateTick(false, false, false, false, false, false);
            Check(thing.Pivots.All(p => !p.Visible) && thing.Shadow is { Visible: false }, "Joshua still shows");
            thing.Source.Visible = true;
            flight.SimulateTick(false, false, false, false, false, false);
            Check(thing.Pivots.All(p => p.Visible) && thing.Shadow is { Visible: true }, "Joshua doesn't come back");
        }

        void FlatObjectsStayFlat()
        {
            _game.NewGame();
            _game.ChangeMap("ship");
            var standing = StandingThings.Create(_game.CurrentMap!, FlightLook.FaceYou);
            try
            {
                Check(!standing.Things.Any(t => t.Source is FloorDisplay), "the floor display stands up");
                Check(standing.Things.Any(t => t.Source is ConsoleObject), "the console doesn't stand");
            }
            finally { standing.Free(); }
        }

        static void Forward(FlightScreen flight, int ticks)
        {
            for (int i = 0; i < ticks; i++) flight.SimulateTick(true, false, false, false, false, false);
        }

        /// <summary>Flies forward and returns the closest the airship came to <paramref name="at"/>, and the lowest Y it reached.</summary>
        static (float Closest, float MinY) FlyAt(FlightScreen flight, Vector2 at, int ticks)
        {
            float closest = float.MaxValue, minY = flight.Model.Y;
            for (int i = 0; i < ticks; i++)
            {
                flight.SimulateTick(true, false, false, false, false, false);
                closest = Mathf.Min(closest, new Vector2(flight.Model.X, flight.Model.Y).DistanceTo(at));
                minY = Mathf.Min(minY, flight.Model.Y);
            }
            return (closest, minY);
        }

        void ShipBlocksTheAirship()
        {
            var flight = TakeOff(ShipPlace.Overworld);
            if (flight == null) return;
            flight.TestPlace(1128, 1200);
            var (closest, minY) = FlyAt(flight, new Vector2(1128, 912), 60);
            Check(flight.Model.Y < 1200, $"the airship never moved: {flight.Model.X},{flight.Model.Y}");
            Check(closest >= 182, $"the airship got {closest} from the ship");
            Check(minY >= 912, $"the airship got past the ship, to Y {minY}");
        }

        void BigTreeBlocksLowNotHigh()
        {
            var flight = TakeOff(ShipPlace.Overworld);
            if (flight == null) return;
            flight.TestPlace(984, 700);
            var (closest, minY) = FlyAt(flight, new Vector2(984, 336), 60);
            Check(closest >= 134, $"low, the airship got {closest} from the big tree");
            Check(minY >= 336, $"low, the airship got past the big tree, to Y {minY}");
            flight.TestPlace(984, 700, 0, 400);
            Forward(flight, 60);
            Check(flight.Model.Y < 336, $"high, the airship stopped at {flight.Model.Y}");
        }

        void TakeoffInsideCanLeave()
        {
            var flight = TakeOff(ShipPlace.Overworld);
            if (flight == null) return;
            flight.TestPlace(1128, 950);
            flight.SimulateTick(false, true, false, false, false, false);
            float y = flight.Model.Y;
            Check(y > 950, $"backing out didn't move: {y}");
            flight.SimulateTick(true, false, false, false, false, false);
            Check(flight.Model.Y == y, $"going deeper moved to {flight.Model.Y}");
        }

        void ThingInTheWayTurnsSeeThrough()
        {
            var flight = TakeOff(ShipPlace.Overworld);
            if (flight == null) return;
            var tree = flight.Standing.Things.FirstOrDefault(t => t.Source == null && t.Base == new Vector2(984, 336));
            Check(tree != null, "no big tree");
            if (tree == null) return;
            static IEnumerable<Sprite3D> Sprites(StandingThing t) => t.Pivots.SelectMany(p => p.GetChildren().OfType<Sprite3D>());
            flight.TestPlace(984, 150);
            Check(tree.SeeThrough, "the big tree isn't see-through with the airship behind it");
            Check(Sprites(tree).All(s => Mathf.IsEqualApprox(s.Modulate.A, StandingThings.SeeThroughAlpha)
                && s.AlphaCut == SpriteBase3D.AlphaCutMode.Disabled), "the big tree's sprites aren't blended at 0.35");
            flight.TestPlace(1800, 1800);
            Check(!tree.SeeThrough, "the big tree is still see-through far away");
            Check(Sprites(tree).All(s => s.Modulate.A == 1 && s.AlphaCut == SpriteBase3D.AlphaCutMode.Discard),
                "the big tree's sprites didn't go back to solid");
        }

        void ShipPictureBlendsItsShadow()
        {
            var flight = TakeOff(ShipPlace.Overworld);
            if (flight == null) return;
            static IEnumerable<Sprite3D> Pics(StandingThing t) => t.Pivots.SelectMany(p => p.GetChildren().OfType<Sprite3D>());
            var ship = flight.Standing.Things.FirstOrDefault(t => t.Source is ShipObject);
            Check(ship != null, "no ship thing");
            if (ship == null) return;
            var want = SpriteBase3D.AlphaCutMode.OpaquePrepass;
            Check(ship.SolidCut == want && Pics(ship).All(s => s.AlphaCut == want), "the ship's picture isn't built with OpaquePrepass");
            StandingThings.SetSeeThrough(ship, true);
            Check(Pics(ship).All(s => s.AlphaCut == SpriteBase3D.AlphaCutMode.Disabled), "see-through didn't disable the cut");
            StandingThings.SetSeeThrough(ship, false);
            Check(Pics(ship).All(s => s.AlphaCut == want), "after see-through the ship isn't back to OpaquePrepass");
        }

        /// <summary>Tiles painted on grass stand up as their cut-out pictures; other tall tiles keep the tileset region; the
        /// live map is untouched.</summary>
        void CutOutsStandInFlight()
        {
            var flight = TakeOff();
            if (flight == null) return;
            static List<Sprite3D> Sprites(StandingThing? t) =>
                t == null ? new() : t.Pivots.SelectMany(p => p.GetChildren().OfType<Sprite3D>()).ToList();
            StandingThing? At(float x, float y) => flight.Standing.Things.FirstOrDefault(t => t.Source == null && t.Base == new Vector2(x, y));
            string Path(Sprite3D s) => s.Texture?.ResourcePath ?? "";

            var small = Sprites(At(264, 96));
            Check(small.Count > 0 && small.All(s => Path(s) == "res://assets/standing/tile_2_0.png" && !s.RegionEnabled),
                "the small tree doesn't use its cut-out");
            var castle = Sprites(At(456, 192));
            Check(castle.Count == 2 && castle.Select(Path).OrderBy(p => p).SequenceEqual(
                new[] { "res://assets/standing/tile_16_0.png", "res://assets/standing/tile_16_1.png" }) && castle.All(s => !s.RegionEnabled),
                "the castle doesn't use its cut-outs");
            var big = Sprites(At(984, 336));
            Check(big.Count > 0 && big.All(s => s.RegionEnabled && Path(s) == "res://assets/tileset.png"),
                "the big tree doesn't keep the tileset region");

            var live = _game.CurrentMap!;
            Check(live.GetChildren().OfType<TileMapLayer>().Any(l => l.GetCellAtlasCoords(new Vector2I(5, 1)) == new Vector2I(2, 0)),
                "the live map lost its small tree at (5,1)");
        }

        // ---------------------------------------------------------------- look C

        static int Sprites3D(Node node) => node.GetChildren().Sum(c => (c is Sprite3D ? 1 : 0) + Sprites3D(c));

        static StandingThing? BigTree(FlightScreen flight) =>
            flight.Standing.Things.FirstOrDefault(t => t.Source == null && t.Base == new Vector2(984, 336));

        /// <summary>Runs <paramref name="body"/> with the debug build forced as given and the look set, and puts both back.</summary>
        /// <summary>D in flight (debug build) opens the debug menu over the flight, which stays in the tree and doesn't
        /// move while the menu is up; closing the menu gives the flight back, and a look switched there is taken up.</summary>
        void DebugMenuOpensOverFlight() => WithLook(true, FlightLook.FaceYou, () =>
        {
            var flight = TakeOff(ShipPlace.Overworld);
            if (flight == null) return;
            flight.Press("debug_overlay");
            var menu = _game.CurrentScreen as DebugScreen;
            Check(menu != null, $"D gave {_game.CurrentScreen?.GetType().Name}, not the debug menu");
            Check(_game.ScreenUnder == flight && IsInstanceValid(flight) && flight.IsInsideTree(), "the flight isn't kept under the menu");
            float x = flight.Model.X, y = flight.Model.Y;
            flight.SimulateTick(true, false, false, false, false, false);
            Check(flight.Model.X == x && flight.Model.Y == y, "the airship moved under the debug menu");
            menu?.Box("maps").Select(1);
            menu?.Press("accept");   // Flight look: crossed
            Check(_game.FlightLook == FlightLook.Crossed, $"look {_game.FlightLook} after the menu's switch");
            menu?.Press("cancel");
            Check(_game.CurrentScreen == flight && _game.ScreenUnder == null, $"after closing the menu the screen is {_game.CurrentScreen?.GetType().Name}");
            Check(_game.InputLocked, "map input unlocked under the flight");
            flight.SimulateTick(true, false, false, false, false, false);
            Check(flight.Model.X != x || flight.Model.Y != y, "the airship doesn't fly after the menu closed");
            Check(flight.Standing.Look == FlightLook.Crossed, $"the flight still stands things {flight.Standing.Look}");
        });

        /// <summary>A warp from the debug menu over the flight ends the flight (the airship back on its spot) and changes map.</summary>
        void DebugWarpEndsTheFlight() => WithLook(true, FlightLook.FaceYou, () =>
        {
            var flight = TakeOff(ShipPlace.Overworld);
            if (flight == null) return;
            var airship = Airship;
            var spot = airship.Position;
            flight.Press("debug_overlay");
            var menu = _game.CurrentScreen as DebugScreen;
            if (menu == null) { Fail("no debug menu"); return; }
            var maps = menu.Box("maps");
            int castle = maps.ItemLabels.ToList().IndexOf("castle");
            Check(castle >= 0, "no castle item");
            if (castle < 0) return;
            maps.Select(castle);
            menu.Press("accept");
            Check(_game.CurrentScreen == null && _game.ScreenUnder == null, $"screen {_game.CurrentScreen?.GetType().Name} after the warp");
            Check(_game.CurrentMap?.MapName == "castle", $"map {_game.CurrentMap?.MapName}");
            Check(_game.MapHost is Node2D { Visible: true }, "MapHost hidden after the warp");
            Check(_game.AirshipSpot == null || _game.AirshipSpot.Value.TopLeft == new Vector2I((int)spot.X, (int)spot.Y), $"spot {_game.AirshipSpot}");
        });

        /// <summary>Release builds: D in flight does nothing.</summary>
        void ReleaseBuildHasNoDebugMenuInFlight() => WithLook(false, FlightLook.FaceYou, () =>
        {
            var flight = TakeOff(ShipPlace.Overworld);
            if (flight == null) return;
            flight.Press("debug_overlay");
            Check(_game.CurrentScreen == flight, $"D in a release build gave {_game.CurrentScreen?.GetType().Name}");
        });

        /// <summary>The shadow lies on the ground turned with the heading, so on screen it never turns.</summary>
        void ShadowTurnsWithTheCamera()
        {
            var flight = TakeOff();
            if (flight == null) return;
            for (int t = 0; t < 20; t++) flight.SimulateTick(false, false, true, false, false, false);
            var h = flight.Model.Heading;
            Check(Mathf.Abs(h) > 0.5f, $"heading {h} after turning");
            Check(Mathf.IsEqualApprox(flight.Shadow.Rotation.Y, -h), $"shadow turned {flight.Shadow.Rotation.Y}, heading {h}");
            var camYaw = flight.Camera.GlobalBasis.GetEuler().Y;
            Check(Mathf.Abs(Mathf.AngleDifference(camYaw, flight.Shadow.Rotation.Y)) < 0.001f, $"shadow {flight.Shadow.Rotation.Y}, camera yaw {camYaw}");
        }

        /// <summary>The flight opens with the airship on its spot, its picture's bottom on the ground; it rises for
        /// TakeOffTicks with the keys (X too) doing nothing, then flies at MinAltitude.</summary>
        void TakeOffRisesFromTheGround()
        {
            var flight = TakeOff(rise: false);
            if (flight == null) return;
            Check(flight.Model.Phase == FlightPhase.TakingOff && flight.Model.Altitude == 0, $"opens {flight.Model.Phase} at {flight.Model.Altitude}");
            Check(Mathf.IsEqualApprox(flight.AirshipSprite.Position.Y, FlightModel.Half), $"on the ground the sprite is at {flight.AirshipSprite.Position.Y}");
            float x = flight.Model.X, y = flight.Model.Y, last = 0;
            flight.Press("accept");
            Check(flight.Model.Phase == FlightPhase.TakingOff, $"X while taking off gave {flight.Model.Phase}");
            for (int t = 0; t < FlightModel.TakeOffTicks; t++)
            {
                flight.SimulateTick(true, false, true, false, false, true);
                Check(flight.AirshipSprite.Position.Y > last, $"tick {t}: sprite at {flight.AirshipSprite.Position.Y}, was {last}");
                last = flight.AirshipSprite.Position.Y;
            }
            Check(flight.Model.Phase == FlightPhase.Flying && flight.Model.Altitude == FlightModel.MinAltitude, $"{flight.Model.Phase} at {flight.Model.Altitude}");
            Check(flight.Model.X == x && flight.Model.Y == y && flight.Model.Heading == 0, "the keys moved the airship while it rose");
            Check(Mathf.IsEqualApprox(flight.AirshipSprite.Position.Y, FlightModel.MinAltitude), $"flying sprite at {flight.AirshipSprite.Position.Y}");
        }

        /// <summary>X on clear ground sinks the airship for LandTicks (the flight still open, keys ignored), then the map is back.</summary>
        void LandingSinksBeforeTheMapComesBack()
        {
            var flight = TakeOff();
            if (flight == null) return;
            flight.TestPlace(ClearSpot.X, ClearSpot.Y, 0, FlightModel.MaxAltitude);
            Check(!flight.LandingBlocked, "landing blocked on open grass");
            var rect = flight.Model.AirshipRect;
            flight.Press("accept");
            Check(Flight == flight && flight.Model.Phase == FlightPhase.Landing, $"X gave {flight.Model.Phase}, screen {_game.CurrentScreen?.GetType().Name}");
            float last = flight.Model.Altitude;
            for (int t = 0; t < FlightModel.LandTicks - 1; t++)
            {
                flight.SimulateTick(true, false, true, false, true, false);
                Check(Flight == flight, $"tick {t}: the map came back before the airship was down");
                Check(flight.Model.Altitude < last, $"tick {t}: altitude {flight.Model.Altitude}, was {last}");
                last = flight.Model.Altitude;
            }
            Check(flight.Model.AirshipRect == rect, $"the keys moved the airship while it sank: {flight.Model.AirshipRect}");
            flight.SimulateTick(false, false, false, false, false, false);
            Check(_game.CurrentScreen == null, $"screen {_game.CurrentScreen?.GetType().Name} still open after landing");
            Check(Airship.Visible && Airship.Position == new Vector2(rect.X, rect.Y), $"airship at {Airship.Position}, landed at {rect}");
            Check(_game.MapHost is Node2D { Visible: true }, "MapHost hidden after landing");
        }

        void WithLook(bool debugBuild, FlightLook look, Action body)
        {
            DebugKeys.ForceDebugBuild = debugBuild;
            _game.FlightLook = look;
            try { body(); }
            finally
            {
                DebugKeys.ForceDebugBuild = null;
                _game.FlightLook = FlightLook.FaceYou;
            }
        }

        void CrossedLookCrossesTreesAndShip() => WithLook(true, FlightLook.Crossed, () =>
        {
            var flight = TakeOff(ShipPlace.Overworld);
            if (flight == null) return;
            var crossed = flight.Standing.Things.Where(t => t.Source == null || t.Source is ShipObject).ToList();
            Check(BigTree(flight) != null && crossed.Any(t => t.Source is ShipObject), "no big tree or ship");
            for (int turn = 0; turn < 10; turn++) flight.SimulateTick(false, false, true, false, false, false);
            foreach (var t in crossed)
            {
                Check(t.Pivots.Count == 3, $"{t.Label}: {t.Pivots.Count} pivots");
                for (int i = 0; i < t.Pivots.Count; i++)
                    Check(Mathf.Abs(Mathf.AngleDifference(t.Pivots[i].Rotation.Y, i * Mathf.Pi / 3)) < 1e-4f, $"{t.Label} pivot {i} turned to {t.Pivots[i].Rotation.Y}");
            }
            var cam = flight.Camera.Position;
            foreach (var at in new[] { new Vector2(648, 96), new Vector2(360, 192), new Vector2(360, 288), new Vector2(216, 288) })
            {
                var t = ThingAt(flight, at);
                Check(t != null, $"nothing stands at {at}");
                if (t == null) continue;
                float want = Mathf.Atan2(cam.X - t.Base.X, cam.Z - t.Base.Y);
                Check(t.Pivots.Count == 1 && Mathf.Abs(Mathf.AngleDifference(t.Pivots[0].Rotation.Y, want)) < 1e-3f, $"{t.Label}: {t.Pivots.Count} pivots, faces {t.Pivots[0].Rotation.Y}");
            }
            Check(flight.Standing.GetChildren().OfType<Sprite3D>().Count() <= flight.Standing.Things.Count, "more than one shadow for a thing");
            Check(flight.Standing.Things.All(t => t.Shadow == null || t.Shadow.GetParent() == flight.Standing), "a shadow is not under Standing");
        });

        void ToggleLookFlipsAndRebuilds() => WithLook(true, FlightLook.FaceYou, () =>
        {
            var flight = TakeOff(ShipPlace.Overworld);
            if (flight == null) return;
            int before = Sprites3D(flight.Standing), things = flight.Standing.Things.Count;
            int shadows = flight.Standing.Things.Count(t => t.Shadow != null);
            flight.ToggleLook();
            Check(_game.FlightLook == FlightLook.Crossed, $"first toggle gave {_game.FlightLook}");
            foreach (var t in flight.Standing.Things)
                Check(t.Pivots.Count == (t.Source == null || t.Source is ShipObject ? 3 : 1), $"{t.Label}: {t.Pivots.Count} pivots when crossed");
            var fresh = StandingThings.Create(_game.CurrentMap!, FlightLook.Crossed);
            try
            {
                Check(fresh.Things.Select(t => t.Pivots.Count).SequenceEqual(flight.Standing.Things.Select(t => t.Pivots.Count)), "toggled pivots differ from a fresh crossed build");
                Check(Sprites3D(fresh) == Sprites3D(flight.Standing), $"sprites {Sprites3D(flight.Standing)} toggled, {Sprites3D(fresh)} fresh");
            }
            finally { fresh.Free(); }
            flight.ToggleLook();
            Check(_game.FlightLook == FlightLook.FaceYou, $"second toggle gave {_game.FlightLook}");
            Check(flight.Standing.Things.All(t => t.Pivots.Count == 1), "a thing has several pivots in face-you");
            Check(Sprites3D(flight.Standing) == before && flight.Standing.Things.Count == things
                && flight.Standing.Things.Count(t => t.Shadow != null) == shadows && flight.Standing.GetChildCount() == flight.Standing.Things.Sum(t => t.Pivots.Count + (t.Shadow != null ? 1 : 0)),
                $"sprites {Sprites3D(flight.Standing)} after two toggles, {before} before");
        });

        void ReleaseBuildAlwaysFacesYou() => WithLook(false, FlightLook.Crossed, () =>
        {
            var flight = TakeOff(ShipPlace.Overworld);
            if (flight == null) return;
            var tree = BigTree(flight);
            Check(tree != null && tree.Pivots.Count == 1, $"the big tree has {tree?.Pivots.Count} pivots in a release build");
            Check(flight.Standing.Things.All(t => t.Pivots.Count == 1), "a thing is crossed in a release build");
            flight.ToggleLook();
            Check(_game.FlightLook == FlightLook.Crossed && flight.Standing.Look == FlightLook.FaceYou && flight.Standing.Things.All(t => t.Pivots.Count == 1),
                "ToggleLook changed something in a release build");
        });
    }
}
