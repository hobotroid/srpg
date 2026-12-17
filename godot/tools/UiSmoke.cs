#nullable enable
using System;
using System.Collections.Generic;
using Godot;
using Saganrpg.Core.Ui;
using Saganrpg.Ui;
using Saganrpg.World;

namespace Saganrpg.Tools
{
    /// <summary>A bare screen for kit checks and demo shots: boxes are added from outside.</summary>
    public partial class TestScreen : Screen
    {
        public MenuBox Add(string name, Rect2I rect, MenuLayout layout, int columns = 0) => AddBox(name, rect, layout, columns);
        public void Switch(string name) => SwitchBox(name);
        public int OpenedCount { get; private set; }
        public override void OnOpened() => OpenedCount++;
    }

    /// <summary>Headless check of the UI kit and the screen flow. Drives screens through Screen.Press and
    /// PlayerController.SimulateTick instead of real input. Prints VERIFY OK and exits 0, else exits 1.</summary>
    public partial class UiSmoke : Node
    {
        int _failures;
        Game _game = null!;
        PlayerController _player = null!;
        readonly List<Node?> _screenChanges = new();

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
            _player.SetPhysicsProcess(false); // only simulated ticks from here on
            _game.ScreenChanged += s => _screenChanges.Add(s);

            Check(_game.ScreenHost != null && _game.ScreenHost.Theme != null, "ScreenHost missing or has no theme");

            Run(nameof(MenuScrollsToSelection), MenuScrollsToSelection);
            Run(nameof(EmptyBoxIsSafe), EmptyBoxIsSafe);
            Run(nameof(OpenCloseLocksInput), OpenCloseLocksInput);
            Run(nameof(VerticalLayout), VerticalLayout);
            Run(nameof(BuiltBeforeOpen), BuiltBeforeOpen);
            Run(nameof(NavigationAndActions), NavigationAndActions);
            Run(nameof(ReleaseEventPresses), ReleaseEventPresses);
            Run(nameof(ReplaceScreenStaysLocked), ReplaceScreenStaysLocked);
            Run(nameof(UiBarValue), UiBarValue);
        }

        /// <summary>Runs one case; any screen it left open is closed and the lock released before the next.</summary>
        void Run(string name, Action check)
        {
            try { check(); }
            catch (Exception e) { Fail($"{name}: exception: {e}"); }
            if (_game.CurrentScreen != null) _game.CloseScreen();
            _player.SimulateTick(null);
            Check(!_game.InputLocked, $"{name}: input still locked afterwards");
        }

        TestScreen Open()
        {
            var s = new TestScreen();
            _game.OpenScreen(s);
            return s;
        }

        void MenuScrollsToSelection()
        {
            var s = Open();
            var box = s.Add("list", new Rect2I(20, 20, 200, 100), MenuLayout.Vertical);
            for (int i = 0; i < 30; i++) box.AddMenuText($"Item {i}");
            s.Switch("list");
            var content = new Rect2(Vector2.Zero, new Vector2(200 - 20, 100 - 20));
            Check(box.Select(29), "Select(29) returned false");
            var r = box.SelectedItemRectInView;
            Check(content.Encloses(r) && r.Size.Y > 0, $"item 29 at {r} not inside content {content} (scroll {box.ScrollOffset})");
            Check(box.ScrollOffset.Y > 0, $"no scroll after Select(29): {box.ScrollOffset}");
            Check(box.Select(0), "Select(0) returned false");
            Check(box.ScrollOffset.Y == 0, $"scroll after Select(0): {box.ScrollOffset}");
            // stepping down one at a time also keeps the selection visible
            for (int i = 0; i < 29; i++)
            {
                s.Press("move_down");
                var ri = box.SelectedItemRectInView;
                Check(content.Encloses(ri), $"after {i + 1} downs item {box.SelectedIndex} at {ri} not visible");
            }
            Check(box.SelectedIndex == 29, $"selected {box.SelectedIndex} after 29 downs");
        }

        void EmptyBoxIsSafe()
        {
            var s = Open();
            var box = s.Add("empty", new Rect2I(20, 20, 200, 100), MenuLayout.Vertical);
            box.AddText("Nothing to choose here.");
            int accepts = 0, cancels = 0;
            box.DefaultAccept = () => accepts++;
            box.DefaultCancel = () => cancels++;
            s.Switch("empty");
            Check(s.CurrentBox == box, "empty box not current");
            s.Press("accept");
            s.Press("cancel");
            s.Press("move_down");
            s.Press("move_left");
            Check(accepts == 1 && cancels == 1, $"default actions ran accept {accepts}, cancel {cancels}");
            Check(!box.PointerVisible, "pointer visible on an empty box");
            Check(box.BodyText == "Nothing to choose here.", $"BodyText '{box.BodyText}'");

            // no defaults at all, and an all-disabled box: nothing happens, nothing throws
            var bare = s.Add("bare", new Rect2I(20, 140, 200, 100), MenuLayout.Columns, 2);
            s.Switch("bare");
            foreach (var a in new[] { "accept", "cancel", "move_up", "move_right" }) s.Press(a);
            var off = s.Add("off", new Rect2I(20, 260, 200, 100), MenuLayout.Horizontal);
            int ran = 0;
            off.AddMenuText("A", () => ran++, () => ran++, enabled: false);
            off.AddMenuText("B", () => ran++, () => ran++, enabled: false);
            s.Switch("off");
            foreach (var a in new[] { "move_right", "move_left", "accept", "cancel" }) s.Press(a);
            Check(ran == 0, $"disabled item actions ran {ran} times");
            Check(!box.PointerVisible && !bare.PointerVisible, "pointer left on a box that is not current");
            // a screen with no current box ignores presses
            var none = Open();
            none.Press("accept");
            Check(none.CurrentBox == null, "fresh screen has a current box");
        }

        void OpenCloseLocksInput()
        {
            _screenChanges.Clear();
            var s = new TestScreen();
            _game.OpenScreen(s);
            Check(_game.InputLocked, "OpenScreen did not lock input");
            Check(_game.CurrentScreen == s && s.GetParent() == _game.ScreenHost, "screen not current or not under ScreenHost");
            Check(s.OpenedCount == 1, $"OnOpened ran {s.OpenedCount} times");
            _game.CloseScreen();
            Check(_game.CurrentScreen == null, "CurrentScreen after CloseScreen");
            Check(s.GetParent() == null && s.IsQueuedForDeletion(), "closed screen not detached and freed");
            _player.SimulateTick(null);
            Check(!_game.InputLocked, "input still locked a tick after CloseScreen");
            Check(_screenChanges.Count == 2 && _screenChanges[0] == s && _screenChanges[1] == null,
                $"ScreenChanged [{string.Join(",", _screenChanges)}]");
            // closing with nothing open leaves the lock alone
            _game.InputLocked = true;
            _game.CloseScreen();
            _player.SimulateTick(null);
            Check(_game.InputLocked, "CloseScreen with no screen unlocked input");
            _game.UnlockInput();
            _player.SimulateTick(null);
        }

        void VerticalLayout()
        {
            var s = Open();
            var box = s.Add("dialog", new Rect2I(20, 280, 600, 125), MenuLayout.Vertical);
            box.AddText("What do you want?");
            box.AddMenuText("Fight");
            box.AddMenuText("Run", enabled: false);
            var custom = new Control { Size = new Vector2(100, 30) };
            var inner = new HBoxContainer();
            inner.AddChild(new TextureRect());
            inner.AddChild(new Label { Text = "RARE SHOES" });
            custom.AddChild(inner);
            box.AddMenuItem(custom);
            box.AddMenuItem(new Control { Size = new Vector2(50, 20) });
            s.Switch("dialog");

            var labels = box.ItemLabels;
            Check(labels.Count == 4 && labels[0] == "Fight" && labels[1] == "Run" && labels[2] == "RARE SHOES" && labels[3] == "",
                $"ItemLabels [{string.Join("|", labels)}]");
            var rects = new List<Rect2>();
            for (int i = 0; i < 4; i++) rects.Add(box.ItemRect(i));
            float textH = UiGraphics.UiFont.GetHeight(UiGraphics.UiFontSize);
            var bodyLabel = box.GetNode<Control>("Content/Scroll").GetChild<Label>(0);
            Check(bodyLabel.Size == new Vector2(580, textH) && box.ItemControl(0).Size == box.ItemRect(0).Size, $"label sizes: body {bodyLabel.Size}, choice {box.ItemControl(0).Size}");
            Check(rects[0].Position == new Vector2(20, textH + 20), $"first choice at {rects[0].Position}, text height {textH}");
            Check(rects[1].Position == new Vector2(20, rects[0].End.Y), $"second choice at {rects[1].Position}");
            Check(rects[2].Position == new Vector2(0, rects[1].End.Y + 10), $"item at {rects[2].Position}");
            Check(rects[3].Position == new Vector2(0, rects[2].End.Y + 10), $"item at {rects[3].Position}");
            Check(box.PointerVisible && box.SelectedIndex == 0, $"pointer {box.PointerVisible}, selected {box.SelectedIndex}");
            var expected = new Vector2(rects[0].Position.X - 38, rects[0].Position.Y - 6); // master: no content inset
            Check(box.PointerPosition == expected, $"pointer at {box.PointerPosition}, expected {expected}");
            s.Press("move_down");
            Check(box.SelectedIndex == 2, $"down skipped the disabled item to {box.SelectedIndex}");
        }

        /// <summary>A screen built before it is opened (out of the tree) lays out the same.</summary>
        void BuiltBeforeOpen()
        {
            var s = new TestScreen();
            var box = s.Add("dialog", new Rect2I(20, 280, 600, 125), MenuLayout.Vertical);
            box.AddText("What do you want?");
            box.AddMenuText("Fight");
            s.Switch("dialog");
            _game.OpenScreen(s);
            float textH = UiGraphics.UiFont.GetHeight(UiGraphics.UiFontSize);
            var bodyLabel = box.GetNode<Control>("Content/Scroll").GetChild<Label>(0);
            Check(box.ItemRect(0).Position == new Vector2(20, textH + 20), $"first choice at {box.ItemRect(0).Position}");
            Check(bodyLabel.Size.Y == textH && box.ItemControl(0).Size == box.ItemRect(0).Size,
                $"label sizes after open: body {bodyLabel.Size}, choice {box.ItemControl(0).Size} vs {box.ItemRect(0).Size}");
            Check(box.PointerVisible, "pointer hidden on a box switched to before opening");
        }

        void NavigationAndActions()
        {
            var s = Open();
            var log = new List<string>();
            var grid = s.Add("grid", new Rect2I(10, 10, 300, 100), MenuLayout.Columns, 3);
            for (int i = 0; i < 7; i++)
            {
                int n = i;
                grid.AddMenuText($"G{i}", () => log.Add($"accept {n}"), n == 4 ? () => log.Add("cancel 4") : null);
            }
            int defaultCancels = 0;
            grid.DefaultCancel = () => defaultCancels++;
            var other = s.Add("other", new Rect2I(10, 120, 300, 40), MenuLayout.Horizontal);
            other.AddMenuText("Yes");
            other.AddMenuText("No");
            s.Switch("other");
            s.Switch("grid");
            Check(grid.PointerVisible && !other.PointerVisible, "pointer should be only on the current box");
            float colW = Mathf.Floor((300 - 20) / 3f);
            Check(grid.ItemRect(4).Position == new Vector2(colW, grid.ItemRect(0).Size.Y), $"grid item 4 at {grid.ItemRect(4).Position}");
            Check(other.ItemRect(1).Position.X == other.ItemRect(0).End.X + 10 && other.ItemRect(1).Position.Y == 0, $"horizontal item at {other.ItemRect(1).Position}");

            s.Press("move_down");   // 0 -> 3
            s.Press("move_right");  // 3 -> 4
            Check(grid.SelectedIndex == 4, $"selected {grid.SelectedIndex}, expected 4");
            s.Press("accept");
            s.Press("cancel");      // item 4's own cancel
            s.Press("move_left");   // 4 -> 3
            s.Press("cancel");      // no item cancel: the default
            Check(string.Join(",", log) == "accept 4,cancel 4" && defaultCancels == 1, $"log [{string.Join(",", log)}], default cancels {defaultCancels}");
            s.Press("move_up");     // 3 -> 0
            Check(grid.SelectedIndex == 0, $"up: selected {grid.SelectedIndex}");
            Check(!grid.Select(7) && !grid.Select(-1) && grid.SelectedIndex == 0, "Select out of range accepted");

            grid.Clear();
            Check(grid.ItemLabels.Count == 0 && !grid.PointerVisible && grid.ScrollOffset == Vector2.Zero, "Clear left items, pointer or scroll");
            grid.AddMenuText("again");
            Check(grid.PointerVisible && grid.SelectedIndex == 0, "pointer not back after re-adding to the current box");
        }

        void ReleaseEventPresses()
        {
            var s = Open();
            var box = s.Add("b", new Rect2I(10, 10, 200, 60), MenuLayout.Vertical);
            int accepts = 0;
            box.DefaultAccept = () => accepts++;
            s.Switch("b");
            s._UnhandledInput(new InputEventAction { Action = "accept", Pressed = true });
            Check(accepts == 0, "accept ran on key-down");
            s._UnhandledInput(new InputEventAction { Action = "accept", Pressed = false });
            Check(accepts == 1, $"accept on key-up ran {accepts} times");
            var other = new TestScreen();
            _game.OpenScreen(other);           // s is no longer current
            Check(!IsInstanceValid(s) || s.GetParent() == null, "replaced screen still attached");
        }

        void ReplaceScreenStaysLocked()
        {
            var a = Open();
            _game.CloseScreen();               // asks for an unlock at the end of the tick ...
            var b = Open();                    // ... but a new screen opens in the same tick
            _player.SimulateTick(null);
            Check(_game.InputLocked && _game.CurrentScreen == b, "input unlocked under a newly opened screen");
            Check(a.GetParent() == null, "first screen still attached");
        }

        void UiBarValue()
        {
            var s = Open();
            var bar = UiBar.Create(new Color("#ff0000"), 100, "hp");
            s.AddChild(bar);
            Check(bar.Size == new Vector2(88, 8), $"bar size {bar.Size}");
            Check(Mathf.IsEqualApprox(bar.FillFraction, 1f), $"initial fraction {bar.FillFraction}");
            bar.SetValue(60, animate: false);
            Check(Mathf.IsEqualApprox(bar.FillFraction, 0.6f) && bar.Value == 60, $"fraction {bar.FillFraction}, value {bar.Value}");
            Check(bar.RightCapX == Mathf.CeilToInt(0.6f * 88 - 7), $"right cap at {bar.RightCapX}");
            bar.SetValue(33, animate: false);
            Check(Mathf.IsEqualApprox(bar.FillFraction, 0.33f), $"fraction {bar.FillFraction} for 33/100");
            bar.SetValue(1, animate: true);   // starts a tween: the fraction hasn't jumped
            Check(bar.FillFraction > 0.3f && bar.Value == 1, $"animated fraction jumped to {bar.FillFraction}");
            var empty = UiBar.Create(new Color("#0000ff"), 0, "sp");
            s.AddChild(empty);
            empty.SetValue(0, animate: false);
            Check(empty.FillFraction == 0f, $"max 0 fraction {empty.FillFraction}");
        }
    }
}
