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
            ("lumen", new Vector2I(7652, 4830)),
            ("trailhead", new Vector2I(7796, 3700)),
            ("falls", new Vector2I(9326, 2900)),
            ("summit", new Vector2I(7976, 700)),
            ("cosmopolis", new Vector2I(10656, 7330)),
            ("halcyon", new Vector2I(2400, 6080)),
            ("sabaa", new Vector2I(13776, 5310)),
            ("hoarfrost", new Vector2I(3936, 560)),
            ("mire", new Vector2I(8016, 9000)),
        };
        static readonly (string Name, Vector2 At, float Heading, float Altitude)[] Views =
        {
            ("lumen-north", new Vector2(7676, 5100), 0, 100),
            ("climb-north", new Vector2(7976, 3600), 0, 160),
            ("falls-northwest", new Vector2(9676, 3300), -35, 140),
            ("climb-east", new Vector2(6576, 2400), 75, 220),
            ("high-south", new Vector2(7776, 1200), 180, 400),
            ("cosmopolis-north", new Vector2(10680, 7900), 0, 220),
            ("sabaa-north", new Vector2(13800, 5900), 0, 220),
            ("halcyon-west", new Vector2(3100, 6072), -90, 220),
            ("volcano-east", new Vector2(13300, 8100), 90, 300),
            ("hoarfrost-north", new Vector2(3960, 1300), 0, 260),
            ("whole-north", new Vector2(8544, 9400), 0, 400),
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
                for (int i = 0; i < 50; i++)   // the batches hold what PlaceThings meant (only a real renderer keeps them)
                    if (flight.DrawnThingPosition(i) != flight.ThingPosition(i)) { Fail($"billboard {i} drawn at {flight.DrawnThingPosition(i)}"); break; }
                foreach (var (name, at, heading, alt) in Views)
                {
                    flight.TestPlace(at.X, at.Y);
                    flight.TestAim(Mathf.DegToRad(heading), alt);
                    for (int i = 0; i < 40; i++) flight.SimulateTick(false, false, false, false, false, false);   // the base settles
                    await Wait(0.4);
                    await Save($"fly-{name}-{(raised ? "raised" : "flat")}.png");
                }
            }
            // frame rate: walking in Lumen, flying over the whole world with raised land
            _game.RaisedLand = false;
            _game.NewGame();
            _game.ChangeMap("overworld");
            player.SimulateTick(null);
            await Wait(4);
            GD.Print($"fps walking: {Engine.GetFramesPerSecond()}");
            _game.ChangeMap("mode7");
            player.SimulateTick(null);
            await Wait(4);
            GD.Print($"fps walking on mode7, for comparison: {Engine.GetFramesPerSecond()}");
            _game.ChangeMap("overworld");
            player.SimulateTick(null);
            _game.RaisedLand = true;
            _game.EmitSignal(Game.SignalName.FlightRequested, _game.CurrentMap!.Actors!.GetNode<AirshipObject>("Airship"));
            if (_game.CurrentScreen is FlightScreen f)
            {
                f.TestPlace(8544, 9400);
                f.TestAim(0, 400);
                await Wait(2);
                GD.Print($"fps flying (raised, whole world in view): {Engine.GetFramesPerSecond()}");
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
