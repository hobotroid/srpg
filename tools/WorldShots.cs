#nullable enable
using System;
using System.IO;
using System.Threading.Tasks;
using Godot;
using Saganrpg.Core;
using Saganrpg.World;
using Saganrpg.World.Objects;

namespace Saganrpg.Tools
{
    /// <summary>Screenshots of the new overworld (the pre-rendered world area) for eyeballing, in a 1280x720 window (the game's
    /// 853x480 view at 1.5x). Not headless: <c>$GODOT --path . res://tools/WorldShots.tscn -- --out &lt;dir&gt;</c>.
    /// Walking: <c>walk-*.png</c>. Flying, each view twice: <c>fly-*-flat.png</c> and <c>fly-*-raised.png</c>.</summary>
    public partial class WorldShots : Node
    {
        string _out = "";
        Game _game = null!;
        Main _main = null!;
        int _failures;

        /// <summary>Map points to stand on, and airship views: map point, heading (degrees, 0 = north), altitude.</summary>
        static readonly (string Name, Vector2I At)[] Walks =
        {
            ("lumen", new Vector2I(2276, 4830)),
            ("trailhead", new Vector2I(2420, 3700)),
            ("falls", new Vector2I(3950, 2900)),
            ("summit", new Vector2I(2600, 700)),
        };
        static readonly (string Name, Vector2 At, float Heading, float Altitude)[] Views =
        {
            ("lumen-north", new Vector2(2300, 5100), 0, 100),
            ("climb-north", new Vector2(2600, 3600), 0, 160),
            ("falls-northwest", new Vector2(4300, 3300), -35, 140),
            ("climb-east", new Vector2(1200, 2400), 75, 220),
            ("high-south", new Vector2(2400, 1200), 180, 400),
        };

        public override async void _Ready()
        {
            try { await Run(); }
            catch (Exception e) { _failures++; GD.PrintErr("FAIL: exception: " + e); }
            GD.Print(_failures == 0 ? "VERIFY OK" : $"VERIFY FAILED ({_failures})");
            GetTree().Quit(_failures == 0 ? 0 : 1);
        }

        async Task Run()
        {
            var dir = ToolPaths.UserArg("--out");
            if (string.IsNullOrEmpty(dir)) throw new ArgumentException("pass -- --out <dir>");
            _out = Path.GetFullPath(dir);
            Directory.CreateDirectory(_out);
            if (DisplayServer.GetName() == "headless") throw new InvalidOperationException("WorldShots needs a renderer: run it without --headless");
            _game = Game.Instance ?? throw new InvalidOperationException("Game autoload missing");
            GetTree().Root.Size = new Vector2I(1280, 720);
            _game.Transitions = false;
            _main = GD.Load<PackedScene>("res://World/Main.tscn").Instantiate<Main>();
            AddChild(_main);
            var player = _main.GetNode<PlayerController>("PlayerController");
            player.SetPhysicsProcess(false);
            _game.RandomFights = false;
            await Wait(0.3);

            _game.NewGame();
            _game.ChangeMap("overworld");
            foreach (var (name, at) in Walks)
            {
                _game.PlaceParty(at, Direction.Down);
                player.SimulateTick(null);
                await Wait(0.3);
                await Save($"walk-{name}.png");
            }

            foreach (bool raised in new[] { false, true })
            {
                _game.RaisedLand = raised;
                _game.NewGame();
                _game.ChangeMap("overworld");
                _game.EmitSignal(Game.SignalName.FlightRequested, _game.CurrentMap!.Actors!.GetNode<AirshipObject>("Airship"));
                if (_game.CurrentScreen is not FlightScreen flight) { Fail("Fly opened no flight screen"); return; }
                if (flight.RaisedLand != raised) Fail($"raised land is {flight.RaisedLand}, asked {raised}");
                foreach (var (name, at, heading, alt) in Views)
                {
                    flight.TestPlace(at.X, at.Y);
                    flight.TestAim(Mathf.DegToRad(heading), alt);
                    for (int i = 0; i < 40; i++) flight.SimulateTick(false, false, false, false, false, false);   // the base settles
                    await Wait(0.4);
                    await Save($"fly-{name}-{(raised ? "raised" : "flat")}.png");
                }
            }
            _game.RaisedLand = false;
            _game.NewGame();
        }

        void Fail(string msg) { _failures++; GD.PrintErr("FAIL: " + msg); }

        async Task Wait(double seconds) => await ToSignal(GetTree().CreateTimer(seconds), SceneTreeTimer.SignalName.Timeout);

        async Task Save(string file)
        {
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            var path = Path.Combine(_out, file);
            var err = GetViewport().GetTexture().GetImage().SavePng(path);
            if (err != Error.Ok) Fail($"saving {path}: {err}");
            else GD.Print($"saved {path}");
        }
    }
}
