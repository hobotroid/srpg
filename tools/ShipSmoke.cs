#nullable enable
using System;
using System.Linq;
using Godot;
using Saganrpg.Combat;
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
