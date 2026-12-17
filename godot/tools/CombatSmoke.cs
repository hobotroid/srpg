#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Combat;
using Saganrpg.Core.Combat;
using Saganrpg.Data;
using Side = Saganrpg.Core.Combat.Side;
using Saganrpg.World;

namespace Saganrpg.Tools
{
    /// <summary>Headless check of the combat runtime. Prints VERIFY OK and exits 0, else exits 1.</summary>
    public partial class CombatSmoke : Node
    {
        int _failures;
        Game _game = null!;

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
            main.GetNode<PlayerController>("PlayerController").SetPhysicsProcess(false);

            Run(nameof(SetupFromParty), SetupFromParty);
        }

        void Run(string name, Action check)
        {
            try { check(); }
            catch (Exception e) { Fail($"{name}: exception: {e}"); }
        }

        void SetupFromParty()
        {
            _game.NewGame();
            var party = _game.Party;
            var carlData = party.Members[0];
            party.Hp["carl"] = 77;
            var carl = CombatSetup.FromMember(carlData, party, 0);
            Check(carl.Id == "carl" && carl.Name == carlData.FullName && carl.Side == Side.Party && carl.Slot == 0, $"carl identity {carl.Id}/{carl.Name}/{carl.Side}/{carl.Slot}");
            Check(carl.Hp == 77 && carl.MaxHp == carlData.Hp, $"carl Hp {carl.Hp}/{carl.MaxHp}");
            party.Hp["carl"] = 100;
            carl = CombatSetup.FromMember(carlData, party, 0);
            Check(carl.Hp == 100 && carl.Mp == 50 && carl.MaxMp == 50, $"carl Hp {carl.Hp} Mp {carl.Mp}");
            Check(carl.Weapon?.Name == "Nunchucks", $"carl weapon {carl.Weapon?.Name}");
            Check(carl.Spells.Count == 2, $"carl spells {carl.Spells.Count}");
            Check(carl.Dex == carlData.Dex && carl.Str == carlData.Str, "carl dex/str");

            var phil = CombatSetup.FromMember(party.Members[1], party, 1);
            Check(phil.Slot == 1 && phil.Weapon?.Name == "Pistol", $"phil weapon {phil.Weapon?.Name}");

            party.Equipment["carl"].Remove(PartyState.LeftHand);
            Check(CombatSetup.FromMember(carlData, party, 0).Weapon?.Name == "Fists", "unarmed member should wield Fists");

            var ghostData = GD.Load<CharacterData>(DataPaths.Character("file ghost"));
            var ghost = CombatSetup.FromEnemy(ghostData, 2);
            Check(ghost.Side == Side.Enemy && ghost.Slot == 2 && ghost.Hp == 200 && ghost.MaxHp == 200 && ghost.Name == "File Ghost", $"ghost {ghost.Side}/{ghost.Slot}/{ghost.Hp}/{ghost.Name}");
            Check(ghost.Mp == ghostData.Mp, "ghost Mp");
            Check(ghost.Weapon?.Name == "Fists", $"ghost weapon {ghost.Weapon?.Name}");
            Check(ghost.Conditions.Count == 1 && ghost.Conditions[0].Actions.Count == 3 && ghost.Conditions[0].Stat == "hp", "ghost conditions");
            Check(ghost.Spells.Count == 1 && ghost.Spells[0].Name == "Full Heal" && ghost.Spells[0].Effect == "full_heal", "ghost spells");

            var items = CombatSetup.Items();
            Check(items.TryGetValue(6, out var bomb) && bomb.Name == "Bomb" && bomb.Effect == "damage" && bomb.Amount == 50, "Items() bomb");
            Check(items.Count == ItemCatalog.All.Count, $"Items() count {items.Count}");
            Check(CombatSetup.Info(ItemCatalog.ByName("Nunchucks")!).Effect == "", "Nunchucks effect");
            Check(CombatSetup.WeaponData(carl).Name == "Nunchucks" && CombatSetup.WeaponData(ghost).Name == "Fists", "WeaponData");

            var battle = new Battle(new[] { carl }, new[] { ghost }, new Dictionary<int, int>(), items, new MasterRandom());
            carl.Hp = 12; carl.Mp = 3;
            CombatSetup.WriteBack(battle, party);
            Check(party.Hp["carl"] == 12 && party.Mp["carl"] == 3, $"WriteBack {party.Hp["carl"]}/{party.Mp["carl"]}");
            Check(!party.Hp.ContainsKey(ghost.Id) || ghost.Id == "file ghost" && party.Hp.Count == 2, "WriteBack must not add enemies");
            _game.NewGame();
        }
    }
}
