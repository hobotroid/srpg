#nullable enable
using System;
using System.IO;
using System.Threading.Tasks;
using Godot;
using Saganrpg.Core.Ui;
using Saganrpg.Ui;
using Saganrpg.World;

namespace Saganrpg.Tools
{
    /// <summary>Screenshots of the UI for eyeballing. Not headless (it needs a renderer):
    /// <c>$GODOT --path godot res://tools/UiShots.tscn -- --out &lt;dir&gt;</c>. Writes PNGs to the out dir and quits.</summary>
    public partial class UiShots : Node
    {
        string _out = "";
        Game _game = null!;
        int _failures;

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
            if (DisplayServer.GetName() == "headless") throw new InvalidOperationException("UiShots needs a renderer: run it without --headless");

            _game = Game.Instance ?? throw new InvalidOperationException("Game autoload missing");
            var main = GD.Load<PackedScene>("res://World/Main.tscn").Instantiate<Main>();
            AddChild(main);
            main.GetNode<PlayerController>("PlayerController").SetPhysicsProcess(false);

            await Kit();
        }

        /// <summary>The kit: a vertical box (text plus 3 choices), a 3-column box and a UiBar animating to 60%.</summary>
        async Task Kit()
        {
            var s = new TestScreen();
            _game.OpenScreen(s);
            var grid = s.Add("grid", new Rect2I(20, 20, 400, 100), MenuLayout.Columns, 3);
            foreach (var name in new[] { "Bomb", "Chip x5", "Rare Shoes", "Standard Sword", "Potion", "Nothing" })
                grid.AddMenuText(name, enabled: name != "Nothing");
            var dialog = s.Add("dialog", new Rect2I(20, 280, 600, 125), MenuLayout.Vertical);
            dialog.AddText("I intend to murder you. This line is long enough that it has to wrap inside the box rather than run off its right edge.");
            dialog.AddMenuText("Don't.");
            dialog.AddMenuText("Let's do this.");
            dialog.AddMenuText("Maybe later.", enabled: false);
            var bar = UiBar.Create(new Color("#ff0000"), 100, "hp");
            bar.Position = new Vector2(460, 40);
            s.AddChild(bar);
            var sp = UiBar.Create(new Color("#0000ff"), 100, "sp");
            sp.Position = new Vector2(460, 58);
            s.AddChild(sp);
            s.Switch("dialog");
            bar.SetValue(60);
            await Wait(1.2);
            if (!Mathf.IsEqualApprox(bar.FillFraction, 0.6f)) { _failures++; GD.PrintErr($"FAIL: bar fraction {bar.FillFraction} after 1.2 s"); }
            await Save("kit.png");
            _game.CloseScreen();
        }

        async Task Wait(double seconds) => await ToSignal(GetTree().CreateTimer(seconds), SceneTreeTimer.SignalName.Timeout);

        async Task Save(string file)
        {
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            var path = Path.Combine(_out, file);
            var err = GetViewport().GetTexture().GetImage().SavePng(path);
            if (err != Error.Ok) { _failures++; GD.PrintErr($"FAIL: saving {path}: {err}"); }
            else GD.Print($"saved {path}");
        }
    }
}
