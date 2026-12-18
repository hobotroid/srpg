#nullable enable
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Core.Combat;
using Saganrpg.Core.Dialog;
using Saganrpg.Core.World;
using Saganrpg.Data;
using Saganrpg.Ui;
using Saganrpg.World;
using Saganrpg.World.Objects;

namespace Saganrpg.Combat
{
    /// <summary>Starts fights (the townsman's encounter, the debug key) and handles how they end: a win writes the
    /// party back, revives the fallen with 1 HP, removes the beaten NPC and shows master's two lines; a loss opens
    /// the game-over screen.</summary>
    public partial class CombatDirector : Node
    {
        Game? _game;

        public override void _Ready()
        {
            _game = Game.Instance;
            if (_game == null) { GD.PushError("CombatDirector: no Game"); return; }
            _game.EncounterRequested += OnEncounter;
            _game.DebugFightRequested += OnDebugFight;
            _game.RandomEncounterRequested += OnRandomEncounter;
        }

        public override void _ExitTree()
        {
            if (_game == null || !IsInstanceValid(_game)) return;
            _game.EncounterRequested -= OnEncounter;
            _game.DebugFightRequested -= OnDebugFight;
            _game.RandomEncounterRequested -= OnRandomEncounter;
        }

        void OnEncounter(NpcSpawn spawn)
        {
            if (spawn.Character == null) { GD.PushWarning($"CombatDirector: {spawn.Name} has no character"); return; }
            Begin(new[] { spawn.Character }, spawn);
        }

        void OnRandomEncounter()
        {
            var groups = _game?.CurrentMap?.EncounterGroupsOrSingle();
            if (_game == null || _game.CurrentScreen != null || groups == null || groups.Count == 0) return;
            DebugLog.Write($"Random encounter on {_game.CurrentMap!.MapName}");
            Begin(groups[EncounterPick.Choose(groups.Count, _game.CombatRandom)].ToList(), null);
        }

        void OnDebugFight(IReadOnlyList<CharacterData> enemies)
        {
            if (_game == null || _game.CurrentScreen != null) return;
            Begin(enemies, null);
        }

        /// <summary>Opens a fight of the party against <paramref name="enemies"/> (synchronously, so the input lock
        /// is taken inside an EncounterRequested callback). <paramref name="source"/> is the NPC removed on a win.</summary>
        public void Begin(IReadOnlyList<CharacterData> enemies, NpcSpawn? source)
        {
            if (enemies.Count == 0 || enemies.Any(e => e == null))
            {
                GD.PushError("CombatDirector.Begin: a fight needs at least one enemy, none of them null");
                return;
            }
            if (Transition != null) return; // a fight is already on its way in
            var game = _game!;
            string? mapName = game.CurrentMap?.MapName;
            var party = game.Party;
            var members = party.Members.ToList();
            var partyC = members.Select((m, i) => CombatSetup.FromMember(m, party, i)).ToList();
            var enemyC = enemies.Select((e, i) => CombatSetup.FromEnemy(e, i)).ToList();
            var battle = new Battle(partyC, enemyC, party.Inventory, CombatSetup.Items(), game.CombatRandom);
            void Open() => game.OpenScreen(CombatScreen.Create(battle, members, enemies, outcome => Finished(battle, outcome, source, mapName)));
            if (!game.Transitions) { Open(); return; }

            // The 2012 pixelate: the fight opens under the blocks at the cutoff.
            game.LockInput();
            Transition = new PixelTransition { Midpoint = Open };
            Transition.Finished = () => Transition = null;
            AddChild(Transition);
        }

        /// <summary>The pixelate into a fight, while one is running.</summary>
        public PixelTransition? Transition { get; private set; }

        void Finished(Battle battle, BattleOutcome outcome, NpcSpawn? source, string? mapName)
        {
            var game = _game!;
            switch (outcome)
            {
                case BattleOutcome.Won:
                    CombatSetup.WriteBack(battle, game.Party);
                    foreach (var m in game.Party.Members)
                        if (game.Party.Hp.GetValueOrDefault(m.Id) <= 0) game.Party.Hp[m.Id] = 1;
                    if (source != null && mapName != null && game.CurrentMap != null)
                    {
                        game.DefeatedNpcs.Add(Game.NpcKey(mapName, source));
                        game.CurrentMap.RemoveNpc(source);
                    }
                    string? drop = null;
                    if (source is { DropsDisc: true })
                    {
                        game.Party.AddItem(ShipRules.DiscItemId);
                        drop = ShipRules.DropMessage(source.Character?.FullName ?? "");
                    }
                    game.OpenScreen(DialogBox.Create(WinScript, _ =>
                    {
                        if (drop != null) game.OpenScreen(DialogBox.Create(DialogScript.Message(drop), _ => { }));
                    }));
                    break;
                case BattleOutcome.Lost:
                    game.OpenScreen(GameOverScreen.Create());
                    break;
            }
        }

        static DialogScript WinScript => new(
            new[]
            {
                new DialogPrompt(1, "initial", "You've done it!", new string[0], new int[0], "prompt", 2),
                new DialogPrompt(2, "normal", "You got stuff!", new string[0], new int[0], "end", -1),
            },
            new DialogChoice[0]);
    }
}
