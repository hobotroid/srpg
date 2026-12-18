#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.Dialog;
using Saganrpg.Core.Ui;
using Saganrpg.Data;
using Saganrpg.Ui;
using Saganrpg.World;
using Saganrpg.World.Objects;

namespace Saganrpg.Tools
{
    /// <summary>Headless check of the UI kit and the screen flow. Drives screens through Screen.Press and
    /// PlayerController.SimulateTick instead of real input. Prints VERIFY OK and exits 0, else exits 1.</summary>
    public partial class UiSmoke : Node
    {
        int _failures;
        Game _game = null!;
        PlayerController _player = null!;
        DebugKeys _keys = null!;
        readonly List<Node?> _screenChanges = new();
        readonly List<NpcSpawn> _encounters = new();
        /// <summary>Whether the smoke's encounter handler takes the input lock, like a real handler must.</summary>
        bool _lockOnEncounter = true;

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
            main.GetNode("CombatDirector").Free(); // these cases test the dialog-to-signal contract alone
            _player = main.GetNode<PlayerController>("PlayerController");
            _player.SetPhysicsProcess(false); // only simulated ticks from here on
            _keys = main.GetNode<DebugKeys>("DebugKeys");
            _game.ScreenChanged += s => _screenChanges.Add(s);
            _game.EncounterRequested += spawn =>
            {
                _encounters.Add(spawn);
                if (_lockOnEncounter) _game.LockInput(); // what a real (deferred) combat handler must do
            };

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
            Run(nameof(StaticTextScrollsBack), StaticTextScrollsBack);
            Run(nameof(EmptyScriptClosesCleanly), EmptyScriptClosesCleanly);

            Run(nameof(TownsmanFight), TownsmanFight);
            Run(nameof(FightWithoutHandlerUnlocks), FightWithoutHandlerUnlocks);
            Run(nameof(TownsmanDecline), TownsmanDecline);
            Run(nameof(HeldKeyReleaseIgnored), HeldKeyReleaseIgnored);
            Run(nameof(BoxMoney), BoxMoney);
            Run(nameof(BoxDecline), BoxDecline);
            Run(nameof(BoxItemQuantity), BoxItemQuantity);
            Run(nameof(BoxStaysOpenAcrossMaps), BoxStaysOpenAcrossMaps); // after BoxMoney
            Run(nameof(BadBoxContents), BadBoxContents);
            Run(nameof(DialogTextWraps), DialogTextWraps);
            Run(nameof(CloseDoesNotRetrigger), CloseDoesNotRetrigger);

            Run(nameof(JoshuaShop), JoshuaShop);
            Run(nameof(CharacterScreenFlow), CharacterScreenFlow);
            Run(nameof(CharacterScreenPortraits), CharacterScreenPortraits);
            Run(nameof(EquipBombOnPhilsHead), EquipBombOnPhilsHead);
            Run(nameof(EmptyInventoryEquip), EmptyInventoryEquip);
            Run(nameof(MenuKeyDoesNotRetrigger), MenuKeyDoesNotRetrigger);

            Run(nameof(MenusCentredWhenWide), MenusCentredWhenWide);
            Run(nameof(ResizeRecentresOpenScreen), ResizeRecentresOpenScreen);
            Run(nameof(TallViewCentresVertically), TallViewCentresVertically);
            Run(nameof(GameOverFillsView), GameOverFillsView);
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
            bar.SetValue(0, animate: false);
            Check(bar.FillFraction == 0f && bar.RightCapX >= 0, $"empty bar: fraction {bar.FillFraction}, right cap at {bar.RightCapX}");
            Check(empty.RightCapX >= 0, $"max 0: right cap at {empty.RightCapX}");
            // changing Max redraws at the current value, without a tween
            var hp = UiBar.Create(new Color("#00ff00"), 100, "hp");
            s.AddChild(hp);
            hp.SetValue(50, animate: false);
            hp.Max = 200;
            Check(Mathf.IsEqualApprox(hp.FillFraction, 0.25f) && hp.Value == 50, $"after Max 200: fraction {hp.FillFraction}, value {hp.Value}");
            Check(hp.RightCapX == Mathf.Ceil(0.25f * 88 - 7), $"after Max 200: right cap at {hp.RightCapX}");
        }

        /// <summary>A box with static text above many choices: coming back to the first choice shows the text again.</summary>
        void StaticTextScrollsBack()
        {
            var s = Open();
            var box = s.Add("list", new Rect2I(20, 20, 200, 100), MenuLayout.Vertical);
            box.AddText("Pick one of these:");
            for (int i = 0; i < 20; i++) box.AddMenuText($"Item {i}");
            s.Switch("list");
            Check(box.Select(19) && box.ScrollOffset.Y > 0, $"no scroll after Select(19): {box.ScrollOffset}");
            Check(box.Select(0), "Select(0) returned false");
            Check(box.ScrollOffset.Y == 0, $"scroll after Select(0) with static text: {box.ScrollOffset}");
            for (int i = 0; i < 19; i++) s.Press("move_down");
            for (int i = 0; i < 19; i++) s.Press("move_up");
            Check(box.SelectedIndex == 0 && box.ScrollOffset.Y == 0, $"after stepping back: selected {box.SelectedIndex}, scroll {box.ScrollOffset}");
        }

        /// <summary>A dialog whose script ends before anything is shown closes inside OpenScreen without
        /// announcing a detached screen.</summary>
        void EmptyScriptClosesCleanly()
        {
            _screenChanges.Clear();
            var outcomes = new List<DialogOutcome>();
            var d = DialogBox.Create(new DialogScript(Array.Empty<DialogPrompt>(), Array.Empty<DialogChoice>()), o => outcomes.Add(o));
            _game.OpenScreen(d);
            Check(_game.CurrentScreen == null, $"screen after an empty script: {_game.CurrentScreen?.GetType().Name}");
            Check(_screenChanges.Count > 0 && _screenChanges[^1] == null, $"ScreenChanged [{string.Join(",", _screenChanges)}]");
            Check(!_screenChanges.Contains(d), "ScreenChanged announced the detached dialog");
            Check(outcomes.Count == 1 && outcomes[0] is DialogOutcome.End, $"outcomes [{string.Join(",", outcomes)}]");
            _player.SimulateTick(null);
            Check(!_game.InputLocked, "input locked a tick after an empty script");
        }

        // ---- dialogs and boxes (all on mode7) ----

        GameMap Map => _game.CurrentMap!;
        T Actor<T>(string name) where T : Node => Map.Actors!.GetNode<T>(name);
        DialogBox? Dialog => _game.CurrentScreen as DialogBox;

        void Interact(MapObject target) => _game.EmitSignal(Game.SignalName.InteractRequested, target);

        /// <summary>Presses <paramref name="action"/> on the open dialog (a failure if none is open).</summary>
        void Press(string action, string when)
        {
            var d = Dialog;
            if (d == null) { Fail($"{when}: no dialog open to press {action}"); return; }
            d.Press(action);
        }

        void ExpectDialog(string text, string[] choices, string when)
        {
            var d = Dialog;
            Check(d != null && d.Text == text && d.Choices.SequenceEqual(choices),
                $"{when}: dialog '{d?.Text}' [{string.Join("|", d?.Choices ?? Array.Empty<string>())}], expected '{text}' [{string.Join("|", choices)}]");
        }

        static Rect2 BoxRegion(BoxObject box) => (box.GetNode<Sprite2D>("Sprite").Texture as AtlasTexture)?.Region ?? new Rect2();
        static readonly Rect2 OpenRegion = new((57 % 17) * 48, (57 / 17) * 48, 48, 48);
        static readonly Rect2 ClosedRegion = new((56 % 17) * 48, (56 / 17) * 48, 48, 48);

        const string BoxmanText = "I may have something for you, but its retrieval would mean the end of my life.";
        static readonly string[] BoxmanChoices = { "Give it to me.", "That price is too high." };

        int ItemCount(string name) => _game.Party.Inventory.GetValueOrDefault(ItemCatalog.ByName(name)!.Id);

        void TownsmanFight()
        {
            _game.ChangeMap("mode7");
            _encounters.Clear();
            var townsman = Actor<NpcSpawn>("Npc_townsman");
            Interact(townsman);
            ExpectDialog("I intend to murder you.", new[] { "Don't.", "Let's do this." }, "townsman");
            Press("cancel", "townsman");        // Z does nothing
            ExpectDialog("I intend to murder you.", new[] { "Don't.", "Let's do this." }, "after cancel");
            Check(Dialog != null, "cancel closed the dialog");
            Press("move_down", "townsman");
            Press("accept", "townsman");
            ExpectDialog("Agreed.", Array.Empty<string>(), "after Let's do this.");
            Check(_encounters.Count == 0, "encounter before the last line");
            Press("accept", "Agreed.");
            Check(_game.CurrentScreen == null, $"screen after Agreed.: {_game.CurrentScreen?.GetType().Name}");
            Check(_encounters.Count == 1 && _encounters[0] == townsman, $"encounters [{string.Join(",", _encounters.Select(e => e.Name))}]");
            // the handler took the lock: nothing unlocks until it opens a screen or calls UnlockInput
            _player.SimulateTick(null);
            _player.SimulateTick(null);
            Check(_game.InputLocked, "input unlocked although the encounter handler took the lock");
            _game.UnlockInput();
            _player.SimulateTick(null);
            Check(!_game.InputLocked, "input locked after UnlockInput");
        }

        /// <summary>With no handler that takes the lock (real play until combat exists), the fight request must not
        /// freeze the map.</summary>
        void FightWithoutHandlerUnlocks()
        {
            _game.ChangeMap("mode7");
            _encounters.Clear();
            _lockOnEncounter = false;
            try
            {
                Interact(Actor<NpcSpawn>("Npc_townsman"));
                Press("move_down", "townsman");
                Press("accept", "townsman");
                Press("accept", "Agreed.");
                Check(_encounters.Count == 1, $"encounters {_encounters.Count}");
                _player.SimulateTick(null);
                Check(_game.CurrentScreen == null && !_game.InputLocked, "map still locked after a fight request nobody handles");
            }
            finally { _lockOnEncounter = true; }
        }

        /// <summary>A key held down before the dialog opened is ignored when it's released.</summary>
        void HeldKeyReleaseIgnored()
        {
            _game.ChangeMap("mode7");
            Interact(Actor<NpcSpawn>("Npc_townsman"));
            var d = Dialog;
            if (d == null) { Fail("townsman dialog not open"); return; }
            var box = d.Box("dialog");
            Check(box.SelectedIndex == 0, $"starts on {box.SelectedIndex}");
            d._UnhandledInput(new InputEventAction { Action = "move_up", Pressed = false });
            Check(box.SelectedIndex == 0, $"a release with no press moved the selection to {box.SelectedIndex}");
            d._UnhandledInput(new InputEventAction { Action = "move_down", Pressed = true });
            Check(box.SelectedIndex == 0, $"key-down moved the selection to {box.SelectedIndex}");
            d._UnhandledInput(new InputEventAction { Action = "move_down", Pressed = false });
            Check(box.SelectedIndex == 1, $"press+release of move_down: selected {box.SelectedIndex}");
            d._UnhandledInput(new InputEventAction { Action = "move_down", Pressed = false });
            Check(box.SelectedIndex == 1, $"a second release without a press moved to {box.SelectedIndex}");
            ExpectDialog("I intend to murder you.", new[] { "Don't.", "Let's do this." }, "after held keys");
        }

        void TownsmanDecline()
        {
            _game.ChangeMap("mode7");
            _encounters.Clear();
            Interact(Actor<NpcSpawn>("Npc_townsman"));
            Press("accept", "Don't.");
            ExpectDialog("Alright.", Array.Empty<string>(), "after Don't.");
            Press("accept", "Alright.");
            Check(_game.CurrentScreen == null && _encounters.Count == 0, $"screen {_game.CurrentScreen?.GetType().Name}, encounters {_encounters.Count}");
            _player.SimulateTick(null);
            Check(!_game.InputLocked, "input locked after declining");
        }

        void BoxMoney()
        {
            _game.ChangeMap("mode7");
            var box = Actor<BoxObject>("Box");
            Check(!box.Opened && BoxRegion(box) == ClosedRegion, $"Box starts opened {box.Opened}, region {BoxRegion(box)}");
            int before = _game.Party.GiftCards;
            Interact(box);
            ExpectDialog(BoxmanText, BoxmanChoices, "box");
            Press("accept", "Give it to me.");
            ExpectDialog("Cruel. Very cruel of you.", Array.Empty<string>(), "after Give it to me.");
            Press("accept", "Cruel.");
            var m = Regex.Match(Dialog?.Text ?? "", @"^You found (\d+) gift cards!$");
            int n = m.Success ? int.Parse(m.Groups[1].Value) : -1;
            Check(m.Success && n >= 1 && n <= 8, $"money message '{Dialog?.Text}'");
            Check(_game.Party.GiftCards == before + n, $"gift cards {before} -> {_game.Party.GiftCards}, found {n}");
            Check(box.Opened && _game.OpenedBoxes.Contains(Game.BoxKey("mode7", box)), $"box opened {box.Opened}, keys [{string.Join(",", _game.OpenedBoxes)}]");
            Check(BoxRegion(box) == OpenRegion, $"open box region {BoxRegion(box)}");
            Check(BoxRegion(Actor<BoxObject>("Box_2")) == ClosedRegion, $"Box_2 region changed with Box: {BoxRegion(Actor<BoxObject>("Box_2"))}");
            Press("accept", "money message");
            Check(_game.CurrentScreen == null, $"screen after the money message: {_game.CurrentScreen?.GetType().Name}");
        }

        void BoxDecline()
        {
            _game.ChangeMap("mode7");
            var box = Actor<BoxObject>("Box_2");
            var inventory = new Dictionary<int, int>(_game.Party.Inventory);
            int cards = _game.Party.GiftCards;
            Interact(box);
            ExpectDialog(BoxmanText, BoxmanChoices, "Box_2");
            Press("move_down", "Box_2");
            Press("accept", "That price is too high.");
            ExpectDialog("Thank you.", Array.Empty<string>(), "after That price is too high.");
            Press("accept", "Thank you.");
            Check(_game.CurrentScreen == null, $"screen after Thank you.: {_game.CurrentScreen?.GetType().Name}");
            Check(!box.Opened && !_game.OpenedBoxes.Contains(Game.BoxKey("mode7", box)) && BoxRegion(box) == ClosedRegion, "declined box opened");
            Check(_game.Party.Inventory.Count == inventory.Count && inventory.All(kv => _game.Party.Inventory.GetValueOrDefault(kv.Key) == kv.Value)
                && _game.Party.GiftCards == cards, "declining changed the inventory or gift cards");
        }

        void BoxItemQuantity()
        {
            _game.ChangeMap("mode7");
            var box = Actor<BoxObject>("Box_3");
            int chips = ItemCount("Chip");
            Interact(box);
            Press("accept", "Give it to me.");
            Press("accept", "Cruel.");
            ExpectDialog("You found Chip x5!", Array.Empty<string>(), "Box_3 loot");
            Check(ItemCount("Chip") == chips + 5, $"chips {chips} -> {ItemCount("Chip")}");
            Check(box.Opened && BoxRegion(box) == OpenRegion, "Box_3 not opened");
            Press("accept", "item message");
            Check(_game.CurrentScreen == null, "screen after the item message");
        }

        void BoxStaysOpenAcrossMaps()
        {
            _game.ChangeMap("moon");
            _game.ChangeMap("mode7");
            var box = Actor<BoxObject>("Box");
            Check(box.Opened && BoxRegion(box) == OpenRegion, $"Box after coming back: opened {box.Opened}, region {BoxRegion(box)}");
            int cards = _game.Party.GiftCards, changes = _screenChanges.Count;
            Interact(box);
            Check(_game.CurrentScreen == null && _screenChanges.Count == changes, $"interacting with an opened box opened {_game.CurrentScreen?.GetType().Name}");
            Check(_game.Party.GiftCards == cards, $"gift cards {cards} -> {_game.Party.GiftCards}");
            Check(!_game.InputLocked, "opened box locked input");
        }

        void BadBoxContents()
        {
            _game.ChangeMap("mode7");
            var bad = new BoxObject { Name = "BadBox", Contents = "item nonexistent", Size = new Vector2I(48, 48) };
            Map.Actors!.AddChild(bad);
            var inventory = new Dictionary<int, int>(_game.Party.Inventory);
            Interact(bad);
            ExpectDialog(BoxmanText, BoxmanChoices, "BadBox");
            Press("accept", "Give it to me.");
            Press("accept", "Cruel.");          // loot: a warning, no message
            Check(_game.CurrentScreen == null, $"a screen after looting a bad box: '{Dialog?.Text}'");
            Check(bad.Opened && _game.OpenedBoxes.Contains(Game.BoxKey("mode7", bad)), "bad box not opened");
            Check(_game.Party.Inventory.Count == inventory.Count, "bad box changed the inventory");
            _player.SimulateTick(null);
            Check(!_game.InputLocked, "input locked after a bad box");
        }

        void DialogTextWraps()
        {
            _game.ChangeMap("mode7");
            var joshua = DataCache.Character("joshua");
            var d = DialogBox.Create(DialogBox.ScriptFrom(joshua.Dialog!), _ => { }, _ => 2);
            _game.OpenScreen(d);
            var longest = joshua.Dialog!.Prompts.First(p => p.Type == "initial").RandomTexts[2];
            Check(d.Text == longest, $"random pick 2 gave '{d.Text}'");
            var box = d.Box("dialog");
            Check(box.Position == new Vector2(20, 280) && box.Size == new Vector2(600, 125), $"dialog box at {box.Position} size {box.Size}");
            var body = box.GetNode<Control>("Content/Scroll").GetChild<Label>(0);
            float line = UiGraphics.UiFont.GetHeight(UiGraphics.UiFontSize);
            Check(body.Text == longest, $"body label '{body.Text}'");
            Check(body.Size.Y > line && body.GetLineCount() > 1, $"body height {body.Size.Y} (line {line}), lines {body.GetLineCount()}");
            Check(body.Size.X <= box.ContentSize.X, $"body width {body.Size.X} > content {box.ContentSize.X}");
            Check(body.Size.Y + MenuBox.TextGap == box.ItemRect(0).Position.Y,
                $"body height {body.Size.Y} + {MenuBox.TextGap} != first choice y {box.ItemRect(0).Position.Y}");
            Check(body.Size.Y >= body.GetLineCount() * line, $"body height {body.Size.Y} < {body.GetLineCount()} lines of {line}");
        }

        void CloseDoesNotRetrigger()
        {
            _game.ChangeMap("mode7");
            var townsman = Actor<NpcSpawn>("Npc_townsman");
            var rect = townsman.BlockerRect;
            var leader = _game.Leader!;
            var f = leader.FeetLocal;
            _game.PlaceParty(new Vector2I(rect.X + rect.W / 2 - (f.X + f.W / 2), rect.Y + rect.H - f.Y + 4), Direction.Up);
            for (int t = 0; t < 10; t++) _player.SimulateTick(Direction.Up);
            _player.SimulateTick(null);
            _player.AcceptPressed();
            _player.AcceptReleased();
            ExpectDialog("I intend to murder you.", new[] { "Don't.", "Let's do this." }, "walked-into townsman");
            Press("accept", "Don't.");
            ExpectDialog("Alright.", Array.Empty<string>(), "after Don't.");
            int changes = _screenChanges.Count;
            Press("accept", "Alright.");        // closes the dialog on key-up ...
            _player.AcceptPressed();            // ... and the map sees the same key in the same tick
            _player.AcceptReleased();
            _player.SimulateTick(null);
            Check(_game.CurrentScreen == null, $"a screen reopened: {_game.CurrentScreen?.GetType().Name} '{Dialog?.Text}'");
            Check(_screenChanges.Count == changes + 1, $"screen changes after closing: {_screenChanges.Count - changes}");
            Check(!_game.InputLocked, "input locked after closing");
            // a fresh press+release does talk again
            _player.AcceptPressed();
            _player.AcceptReleased();
            Check(Dialog != null && Dialog.Text == "I intend to murder you.", "a fresh accept did not reopen the dialog");
        }

        // ---- shop, character and equipment screens ----

        static string Labels(MenuBox box) => string.Join("|", box.ItemLabels);

        /// <summary>Presses <paramref name="action"/> on the open screen (a failure if none is open).</summary>
        void Key(string action, string when)
        {
            var s = _game.CurrentScreen;
            if (s == null) { Fail($"{when}: no screen open to press {action}"); return; }
            s.Press(action);
        }

        T? Expect<T>(string when) where T : Screen
        {
            var s = _game.CurrentScreen as T;
            if (s == null) Fail($"{when}: expected {typeof(T).Name}, screen is {_game.CurrentScreen?.GetType().Name ?? "none"}");
            return s;
        }

        void JoshuaShop()
        {
            _game.ChangeMap("mode7");
            Interact(Actor<NpcSpawn>("Npc_joshua"));
            var shop = Expect<ShopScreen>("Joshua");
            if (shop == null) return;
            var type = shop.Box("type");
            var items = shop.Box("items");
            Check(shop.CurrentBox == type && type.ItemLabels.SequenceEqual(new[] { "BUY", "SELL", "EXIT" }),
                $"shop current {shop.CurrentBox?.Name}, type [{Labels(type)}]");
            Check(items.ItemLabels.Contains("RARE SHOES") && items.ItemLabels.Contains("STANDARD SWORD"), $"shop items [{Labels(items)}]");
            Check(type.Position == new Vector2(390, 30) && type.Size == new Vector2(100, 100)
                && items.Position == new Vector2(10, 10) && items.Size == new Vector2(410, 440), "shop box rects");
            if (items.Count > 0)
            {
                var row = items.ItemControl(0);
                var label = row.GetChildren().OfType<Label>().FirstOrDefault();
                Check(row.Size.Y == 48 && label != null && label.Position.X == 48, $"shop row {row.Size}, label at {label?.Position}");
            }
            Key("accept", "BUY");
            Check(shop.CurrentBox == items, $"after BUY current {shop.CurrentBox?.Name}");
            Key("accept", "item");              // master crashed: now nothing
            Check(_game.CurrentScreen == shop && shop.CurrentBox == items, $"X on an item: current {shop.CurrentBox?.Name}");
            Key("cancel", "items");
            Check(shop.CurrentBox == type, $"after cancel current {shop.CurrentBox?.Name}");
            Key("move_down", "type");
            Key("accept", "SELL");              // nothing
            Check(_game.CurrentScreen == shop && shop.CurrentBox == type, "SELL changed something");
            Key("move_down", "type");
            Key("accept", "EXIT");
            Check(_game.CurrentScreen == null, $"shop still open after EXIT: {_game.CurrentScreen?.GetType().Name}");
            _player.SimulateTick(null);
            Check(!_game.InputLocked, "input locked after leaving the shop");
        }

        CharacterScreen? OpenCharacterScreen(string when)
        {
            _player.MenuPressed();
            _player.MenuReleased();
            return Expect<CharacterScreen>(when);
        }

        void CharacterScreenFlow()
        {
            _game.ChangeMap("mode7");
            _player.SimulateTick(null);
            var cs = OpenCharacterScreen("P");
            if (cs == null) return;
            var chars = cs.Box("characters");
            var menu = cs.Box("menu");
            Check(chars.Count == 2 && menu.ItemLabels.SequenceEqual(new[] { "EQUIPMENT", "SCIENCE", "ITEM", "EXIT" }),
                $"characters {chars.Count}, menu [{Labels(menu)}]");
            Check(cs.CurrentBox == menu, $"starts in {cs.CurrentBox?.Name}");
            Key("accept", "EQUIPMENT");
            Check(cs.CurrentBox == chars, $"after EQUIPMENT current {cs.CurrentBox?.Name}");
            Key("cancel", "characters");
            Check(cs.CurrentBox == menu, $"after cancel current {cs.CurrentBox?.Name}");
            Key("accept", "EQUIPMENT");
            Key("move_down", "characters");
            Check(chars.SelectedIndex == 1, $"down: selected {chars.SelectedIndex}");
            Key("accept", "Phil");
            Check(Expect<EquipmentScreen>("Phil on EQUIPMENT") != null && _game.InputLocked, "equipment screen not open or input unlocked");
        }

        /// <summary>A member with a portrait shows it as a 150x150 TextureRect; one without gets master's red square.</summary>
        void CharacterScreenPortraits()
        {
            var party = PartyState.Boot();
            party.AddMember(ResourceLoader.Load<CharacterData>("res://data/characters/townsman.tres"));
            var cs = CharacterScreen.Create(party);
            var chars = cs.Box("characters");
            for (int i = 0; i < 2; i++)
            {
                var portrait = chars.ItemControl(i).GetNode<Control>("Portrait");
                Check(portrait is TextureRect && portrait.Size == new Vector2(150, 150),
                    $"member {i} portrait is {portrait.GetType().Name} {portrait.Size}, not a 150x150 TextureRect");
            }
            var none = chars.ItemControl(2).GetNode<Control>("Portrait");
            int n = CharacterScreen.NoPortraitSize;
            Check(none is ColorRect cr && cr.Color == new Color("#ff0000") && none.Size == new Vector2(n, n),
                $"townsman portrait is {none.GetType().Name} {none.Size}, not a red {n}x{n} ColorRect");
            cs.Free();
        }

        void EquipBombOnPhilsHead()
        {
            _game.ChangeMap("mode7");
            _player.SimulateTick(null);
            var cs = OpenCharacterScreen("P");
            if (cs == null) return;
            Key("accept", "EQUIPMENT");
            Key("accept", "Carl");
            var es = Expect<EquipmentScreen>("EquipmentScreen");
            if (es == null) return;
            var members = es.Box("characters");
            var equip = es.Box("equip");
            var inv = es.Box("inventory");
            Check(es.CurrentBox == members && members.ItemLabels.SequenceEqual(new[] { "Carl", "Phillip Lasko" }),
                $"starts in {es.CurrentBox?.Name}, members [{Labels(members)}]");
            Check(equip.Count == PartyState.EquipmentSlots.Length && es.SlotText("L. Hand") == "L. Hand: Nunchucks",
                $"leader slots: {equip.Count}, L. Hand '{es.SlotText("L. Hand")}'");
            Key("move_right", "characters");
            Key("accept", "Phil");
            Check(es.CurrentBox == equip && es.SlotText("L. Hand") == "L. Hand: Pistol" && es.SlotText("Head") == "Head: Nothing",
                $"Phil's slots: current {es.CurrentBox?.Name}, L. Hand '{es.SlotText("L. Hand")}', Head '{es.SlotText("Head")}'");
            Key("move_down", "equip");
            Key("move_down", "equip");
            Key("move_right", "equip");
            Check(equip.SelectedIndex == 5, $"slot index {equip.SelectedIndex}");
            Key("accept", "Head");
            Check(es.CurrentBox == inv, $"after the slot current {es.CurrentBox?.Name}");
            int bomb = inv.ItemLabels.ToList().IndexOf("Bomb");
            Check(bomb >= 0 && inv.Select(bomb), $"no Bomb in [{Labels(inv)}]");
            Key("accept", "Bomb");
            var bombId = ItemCatalog.ByName("Bomb")!.Id;
            Check(_game.Party.EquippedItem("phillip lasko", "Head") == bombId, $"Phil's head {_game.Party.EquippedItem("phillip lasko", "Head")}");
            Check(_game.Party.EquippedItem("carl", "Head") == null, "Carl's head got the bomb");
            Check(_game.Party.Inventory.GetValueOrDefault(bombId) >= 1, "the bomb left the inventory");
            Check(es.SlotText("Head") == "Head: Bomb" && es.CurrentBox == equip, $"Head '{es.SlotText("Head")}', current {es.CurrentBox?.Name}");
            Key("cancel", "equip");
            Check(es.CurrentBox == members, $"after cancel current {es.CurrentBox?.Name}");
            Key("cancel", "characters");
            Check(_game.CurrentScreen == null, $"still open: {_game.CurrentScreen?.GetType().Name}");
            _player.SimulateTick(null);
            Check(!_game.InputLocked, "input locked after the equipment screen");
            _game.Party.Equipment["phillip lasko"].Remove("Head");
        }

        void EmptyInventoryEquip()
        {
            var saved = new Dictionary<int, int>(_game.Party.Inventory);
            var equipment = _game.Party.Equipment.ToDictionary(kv => kv.Key, kv => new Dictionary<string, int>(kv.Value));
            _game.Party.Inventory.Clear();
            try
            {
                _game.OpenScreen(EquipmentScreen.Create(_game.Party));
                var es = Expect<EquipmentScreen>("open");
                if (es == null) return;
                Key("accept", "Carl");
                Key("accept", "L. Hand");
                Check(es.CurrentBox == es.Box("inventory") && es.Box("inventory").Count == 0, $"current {es.CurrentBox?.Name}");
                Key("accept", "empty inventory");
                Key("move_down", "empty inventory");
                Check(_game.Party.Equipment.Count == equipment.Count
                    && equipment.All(kv => kv.Value.Count == _game.Party.Equipment[kv.Key].Count
                        && kv.Value.All(s => _game.Party.EquippedItem(kv.Key, s.Key) == s.Value)), "something was equipped");
                Check(es.CurrentBox == es.Box("inventory"), $"accept in an empty inventory moved to {es.CurrentBox?.Name}");
                Key("cancel", "empty inventory");
                Check(es.CurrentBox == es.Box("equip"), $"after cancel current {es.CurrentBox?.Name}");
            }
            finally
            {
                foreach (var kv in saved) _game.Party.Inventory[kv.Key] = kv.Value;
            }
        }

        void MenuKeyDoesNotRetrigger()
        {
            _game.ChangeMap("mode7");
            _player.SimulateTick(null);
            var cs = OpenCharacterScreen("P");
            if (cs == null) return;
            for (int i = 0; i < 3; i++) Key("move_down", "menu");
            Check(cs.Box("menu").SelectedIndex == 3, $"menu selection {cs.Box("menu").SelectedIndex}");
            int changes = _screenChanges.Count;
            Key("accept", "EXIT");              // closes on key-up ...
            _player.MenuPressed();              // ... and P goes down and up in the same tick
            _player.MenuReleased();
            _player.SimulateTick(null);
            Check(_game.CurrentScreen == null, $"a screen reopened: {_game.CurrentScreen?.GetType().Name}");
            Check(_screenChanges.Count == changes + 1, $"screen changes after closing: {_screenChanges.Count - changes}");
            Check(!_game.InputLocked, "input locked after closing");
            // a fresh press+release opens it again
            Check(OpenCharacterScreen("fresh P") != null, "a fresh P did not reopen the character screen");
        }

        // ---- widescreen layout ----

        static readonly Vector2I Wide169 = new(1920, 1080);
        static readonly Vector2 View169 = new(853, 480);
        /// <summary>floor((853 - 640) / 2): where the 640x480 frame sits in a 16:9 view.</summary>
        static readonly Vector2 Frame169 = new(106, 0);

        /// <summary>Runs <paramref name="body"/> with the root window at <paramref name="size"/>, then restores 640x480.</summary>
        void AtWindowSize(Vector2I size, Action body)
        {
            try
            {
                GetTree().Root.Size = size;
                body();
            }
            finally { GetTree().Root.Size = Game.BaseView; }
        }

        /// <summary>The open screen sits in the centred 640x480 frame at <paramref name="offset"/>, and its first box
        /// keeps <paramref name="firstBox"/>'s position inside it.</summary>
        void CheckFrame(string when, Vector2 offset, Rect2I firstBox)
        {
            var s = _game.CurrentScreen;
            if (s == null) { Fail($"{when}: no screen open"); return; }
            Check(s.Position == offset && s.Size == (Vector2)Game.BaseView, $"{when}: screen at {s.Position} size {s.Size}, expected {offset} (640, 480)");
            Check(s.FrameOffset == offset, $"{when}: FrameOffset {s.FrameOffset}, expected {offset}");
            var box = s.GetChildren().OfType<MenuBox>().FirstOrDefault();
            Check(box != null && box.Position == (Vector2)firstBox.Position, $"{when}: first box at {box?.Position}, expected {firstBox.Position}");
        }

        /// <summary>Closes the open screen and lets the map take input again.</summary>
        void CloseAndTick()
        {
            _game.CloseScreen();
            _player.SimulateTick(null);
        }

        void MenusCentredWhenWide()
        {
            _game.ChangeMap("mode7");
            _player.SimulateTick(null);
            AtWindowSize(Wide169, () =>
            {
                Check(_game.ViewSize == View169, $"view {_game.ViewSize}, expected {View169}");
                Interact(Actor<NpcSpawn>("Npc_townsman"));
                CheckFrame("dialog", Frame169, DialogBox.BoxRect);
                CloseAndTick();

                var cs = OpenCharacterScreen("P");
                CheckFrame("P menu", Frame169, CharacterScreen.CharactersRect);
                if (cs == null) return;
                Key("accept", "EQUIPMENT");
                Key("accept", "Carl");
                Expect<EquipmentScreen>("equipment");
                CheckFrame("equipment", Frame169, EquipmentScreen.CharactersRect);
                CloseAndTick();

                Interact(Actor<NpcSpawn>("Npc_joshua"));
                Expect<ShopScreen>("Joshua");
                CheckFrame("shop", Frame169, ShopScreen.ItemsRect);
                CloseAndTick();

                DebugKeys.ForceDebugBuild = true;
                try
                {
                    _keys.Pressed("debug_overlay");
                    _keys.Released("debug_overlay");
                    Expect<DebugScreen>("debug overlay");
                    CheckFrame("debug overlay", Frame169, DebugScreen.MapsRect);
                    CloseAndTick();
                }
                finally { DebugKeys.ForceDebugBuild = null; }
            });
        }

        void ResizeRecentresOpenScreen()
        {
            _game.ChangeMap("mode7");
            _player.SimulateTick(null);
            Interact(Actor<NpcSpawn>("Npc_townsman"));
            CheckFrame("dialog at 4:3", Vector2.Zero, DialogBox.BoxRect);
            AtWindowSize(Wide169, () => CheckFrame("dialog at 16:9", Frame169, DialogBox.BoxRect));
            CheckFrame("dialog back at 4:3", Vector2.Zero, DialogBox.BoxRect);
        }

        void TallViewCentresVertically()
        {
            _game.ChangeMap("mode7");
            _player.SimulateTick(null);
            AtWindowSize(new Vector2I(640, 640), () =>
            {
                Check(_game.ViewSize == new Vector2(640, 640), $"view at 640x640 is {_game.ViewSize}");
                Interact(Actor<NpcSpawn>("Npc_townsman"));
                CheckFrame("dialog at 640x640", new Vector2(0, 80), DialogBox.BoxRect);
            });
        }

        void GameOverFillsView()
        {
            AtWindowSize(Wide169, () =>
            {
                _game.OpenScreen(Combat.GameOverScreen.Create());
                var s = Expect<Combat.GameOverScreen>("game over");
                if (s == null) return;
                var bg = s.GetNode<ColorRect>("Background");
                Check(s.Position == Vector2.Zero && s.Size == View169, $"game over at {s.Position} size {s.Size}, expected (0, 0) {View169}");
                Check(bg.Position == Vector2.Zero && bg.Size == View169, $"background at {bg.Position} size {bg.Size}, expected (0, 0) {View169}");
                var box = s.Box("gameover");
                var expected = (Vector2)Combat.GameOverScreen.BoxRect.Position + Frame169;
                Check(box.Position == expected, $"game over box at {box.Position}, expected {expected}");
            });
        }
    }
}
