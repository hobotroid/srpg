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
    /// <summary>Headless check of the airship on the ground (and, from Task 4, the flight screen).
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
        AirshipObject TalkToAirship()
        {
            _game.NewGame();
            _game.ChangeMap("mode7");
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
    }
}
