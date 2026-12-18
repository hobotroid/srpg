#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Combat;
using Saganrpg.Core;
using Saganrpg.Core.Combat;
using Saganrpg.Core.World;
using Saganrpg.Core.Ui;
using Saganrpg.Ui;
using Saganrpg.Data;
using Side = Saganrpg.Core.Combat.Side;
using Saganrpg.World;
using Saganrpg.World.Objects;

namespace Saganrpg.Tools
{
    /// <summary>Headless check of the combat runtime. Prints VERIFY OK and exits 0, else exits 1.</summary>
    public partial class CombatSmoke : Node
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

            Run(nameof(SetupFromParty), SetupFromParty);
            Run(nameof(Layout), Layout);
            Run(nameof(WideFightLayout), WideFightLayout);
            Run(nameof(ResizeMidTurn), ResizeMidTurn);
            Run(nameof(MenuFlow), MenuFlow);
            Run(nameof(TargetMode), TargetMode);
            Run(nameof(FullTurn), FullTurn);
            Run(nameof(BombFromThings), BombFromThings);
            Run(nameof(KeysIgnoredWhileTurnPlays), KeysIgnoredWhileTurnPlays);
            Run(nameof(ConditionChangesFrame), ConditionChangesFrame);
            Run(nameof(DeadMemberDisabled), DeadMemberDisabled);
            Run(nameof(BarsFollowEvents), BarsFollowEvents);
            Run(nameof(ScienceNeedsAnAffordableSpell), ScienceNeedsAnAffordableSpell);
            Run(nameof(ThrowingEventStillEndsTurn), ThrowingEventStillEndsTurn);
            Run(nameof(DirectorRefusesNoEnemies), DirectorRefusesNoEnemies);
            Run(nameof(TownsmanWin), TownsmanWin);
            Run(nameof(WinKeyUsesTheMapTheFightStartedOn), WinKeyUsesTheMapTheFightStartedOn);
            Run(nameof(DebugKeyStartsGhostFight), DebugKeyStartsGhostFight);
            Run(nameof(DebugKeyIgnoredOnScreens), DebugKeyIgnoredOnScreens);
            Run(nameof(PartyWipeGameOver), PartyWipeGameOver);
            Run(nameof(DeadMemberRevivedAfterWin), DeadMemberRevivedAfterWin);
            Run(nameof(WalkingStartsAFight), WalkingStartsAFight);
            Run(nameof(Mode7PicksAGroup), Mode7PicksAGroup);
            Run(nameof(SingleGroupMapsUnchanged), SingleGroupMapsUnchanged);
            Run(nameof(PickLeavesStepRollsAlone), PickLeavesStepRollsAlone);
            Run(nameof(WallWalkingCounts), WallWalkingCounts);
            Run(nameof(NoCountOnQuietMaps), NoCountOnQuietMaps);
            Run(nameof(NoCountWhileLocked), NoCountWhileLocked);
            Run(nameof(CounterResetsAfterAFight), CounterResetsAfterAFight);
            Run(nameof(NewGameResetsTheCounter), NewGameResetsTheCounter);
            Run(nameof(DebugOpensWhileChoosing), DebugOpensWhileChoosing);
            Run(nameof(DebugIgnoredWhilePlaying), DebugIgnoredWhilePlaying);
            Run(nameof(DebugIgnoredInRelease), DebugIgnoredInRelease);
            Run(nameof(DebugWinRemovesNpc), DebugWinRemovesNpc);
            Run(nameof(DebugLoseIsGameOver), DebugLoseIsGameOver);
            Run(nameof(DebugHealRevives), DebugHealRevives);
            Run(nameof(DebugKillAndHurt), DebugKillAndHurt);
            Run(nameof(DebugCloseRefreshesPopups), DebugCloseRefreshesPopups);
            Run(nameof(TransitionsOffWhenHeadless), TransitionsOffWhenHeadless);
            Run(nameof(PixelateIntoFight), PixelateIntoFight);
            Run(nameof(AttackAnimationPlaysOnAttack), AttackAnimationPlaysOnAttack);
            Run(nameof(NoAttackAnimationStillSwings), NoAttackAnimationStillSwings);
            Run(nameof(IdleLoops), IdleLoops);
            Run(nameof(BigBossFits), BigBossFits);
            Run(nameof(Mode7NewGroupsFitAbovePanel), Mode7NewGroupsFitAbovePanel);
            Run(nameof(BossesStandOnTheirMaps), BossesStandOnTheirMaps);
            Run(nameof(BossTalkStartsFight), BossTalkStartsFight);
            Run(nameof(DefeatIsPerMap), DefeatIsPerMap);
            Run(nameof(FacingDoesNotThrow), FacingDoesNotThrow);
        }

        /// <summary>Runs a case with Pace instant (unless the case changes it), and always puts Pace back to normal.</summary>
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
            }
        }

        static CharacterData Townsman => DataCache.Character("townsman");
        static CharacterData GhostData => DataCache.Character("file ghost");

        /// <summary>A fresh game, then a fight of the party against <paramref name="enemies"/>, opened with Game.OpenScreen.
        /// <paramref name="tweak"/> runs on the combatants before the battle is built.</summary>
        (CombatScreen Screen, Battle Battle) Open(IRandom rng, CharacterData[] enemies, Action<List<Combatant>, List<Combatant>>? tweak = null)
        {
            _game.NewGame();
            var party = _game.Party;
            var members = party.Members.ToList();
            var partyC = members.Select((m, i) => CombatSetup.FromMember(m, party, i)).ToList();
            var enemyC = enemies.Select((e, i) => CombatSetup.FromEnemy(e, i)).ToList();
            tweak?.Invoke(partyC, enemyC);
            var battle = new Battle(partyC, enemyC, party.Inventory, CombatSetup.Items(), rng);
            _outcome = null;
            var screen = CombatScreen.Create(battle, members, enemies, o => _outcome = o);
            _game.OpenScreen(screen);
            return (screen, battle);
        }

        BattleOutcome? _outcome;

        static bool Near(Vector2 a, Vector2 b) => a.DistanceTo(b) < 0.01f;

        void Layout()
        {
            var (s, b) = Open(new LowRandom(), new[] { Townsman });
            Check(Near(s.ViewOf(b.Enemies[0]).Position, new Vector2(50, 216)), $"townsman at {s.ViewOf(b.Enemies[0]).Position}");
            Check(Near(s.ViewOf(b.Party[0]).Position, new Vector2(542, 192)), $"carl at {s.ViewOf(b.Party[0]).Position}");
            Check(Near(s.ViewOf(b.Party[1]).Position, new Vector2(542, 240)), $"phil at {s.ViewOf(b.Party[1]).Position}");
            Check(s.ViewOf(b.Party[0]).Sprite.Animation == "combat", $"carl animation {s.ViewOf(b.Party[0]).Sprite.Animation}");

            var partyBox = s.Box("party");
            Check(partyBox.Position == new Vector2(10, 345) && partyBox.Size == new Vector2(620, 128), $"party box {partyBox.Position} {partyBox.Size}");
            Check(partyBox.Layout == MenuLayout.Free && partyBox.Count == 2 && partyBox.FillColor == Colors.White, $"party box {partyBox.Layout} {partyBox.Count} {partyBox.FillColor}");
            var carlItem = partyBox.ItemControl(0);
            var head = carlItem.GetNode<TextureRect>("Head");
            Check(head.Size.X > 0 && head.Size.Y > 0 && head.Size.X <= 90 && head.Size.Y <= 90
                && (Mathf.IsEqualApprox(head.Size.X, 90) || Mathf.IsEqualApprox(head.Size.Y, 90)), $"head size {head.Size}");
            Check(Mathf.IsEqualApprox(carlItem.Position.X, 290 + 45 - head.Size.X / 2 + 5) && carlItem.Position.Y == 0, $"carl item at {carlItem.Position} (head {head.Size})");
            var philHead = partyBox.ItemControl(1).GetNode<TextureRect>("Head");
            Check(Mathf.IsEqualApprox(partyBox.ItemControl(1).Position.X, 290 + 105 + 45 - philHead.Size.X / 2 + 5), $"phil item at {partyBox.ItemControl(1).Position}");
            Check(s.HpBar(0).Position == new Vector2(9, 90) && s.SpBar(0).Position == new Vector2(0, 100), $"bars at {s.HpBar(0).Position} {s.SpBar(0).Position}");
            Check(s.HpBar(0).Max == 100 && s.HpBar(0).Value == 100 && s.SpBar(0).Max == 50 && s.SpBar(0).Value == 50, "carl bars");
            Check(s.HpBar(0).Label == "" && s.HpBar(0).FillColor == new Color("#ff0000") && s.SpBar(0).FillColor == new Color("#0000ff"), "bar look");
            Check(s.CurrentBox == partyBox && partyBox.SelectedIndex == 0, "party box current, Carl selected");
            Check(s.SelectorVisible && !s.PointerVisible, $"selector {s.SelectorVisible} pointer {s.PointerVisible}");
            _game.CloseScreen();

            var (g, gb) = Open(new LowRandom(), new[] { GhostData, GhostData, GhostData });
            for (int i = 0; i < 3; i++)
                Check(Near(g.ViewOf(gb.Enemies[i]).Position, new Vector2(50, 96 + 96 * i)), $"ghost {i} at {g.ViewOf(gb.Enemies[i]).Position}");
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

        /// <summary>At 16:9 the enemies stay at the left edge, the party moves to the right edge, the panel and boxes
        /// keep their place in the centred 640x480 frame and the background covers the whole view.</summary>
        void WideFightLayout()
        {
            AtWindowSize(Wide169, () =>
            {
                Check(_game.ViewSize == View169, $"view {_game.ViewSize}, expected {View169}");
                var (s, b) = Open(new LowRandom(), new[] { GhostData, GhostData, GhostData });
                Check(s.Position == Vector2.Zero && s.Size == View169, $"screen at {s.Position} size {s.Size}");
                for (int i = 0; i < 3; i++)
                    Check(s.ScreenPosOf(b.Enemies[i]).X == 50, $"ghost {i} on screen at {s.ScreenPosOf(b.Enemies[i])}");
                Check(s.ScreenPosOf(b.Party[0]).X == 853 - 640 + 542, $"carl on screen at {s.ScreenPosOf(b.Party[0])}");
                Check(s.ViewOf(b.Party[0]).Position == new Vector2(542, 192), $"carl's view keeps its local position, at {s.ViewOf(b.Party[0]).Position}");
                var partyBox = s.Box("party");
                Check(partyBox.Position == new Vector2(10 + 106, 345), $"party box at {partyBox.Position}");

                var bg = s.GetNode<TextureRect>("Background");
                Check(bg.Size.X >= View169.X && bg.Size.Y >= View169.Y, $"background size {bg.Size} doesn't cover {View169}");
                Check(Near(bg.Position, (View169 - bg.Size) / 2), $"background at {bg.Position}, size {bg.Size}: not centred");

                s.Press("accept");   // Carl
                s.Press("accept");   // Attack
                Check(s.CurrentBox == s.Box("targets") && s.Box("targets").SelectedIndex == 0, "targets open on ghost 0");
                Check(s.Box("targets").Position == new Vector2(122 + 106, 352), $"targets box at {s.Box("targets").Position}");
                Check(s.PointerVisible && Near(s.PointerPosition, s.ScreenPosOf(b.Enemies[0]) - new Vector2(0, 53)),
                    $"pointer {s.PointerVisible} at {s.PointerPosition}, ghost 0 at {s.ScreenPosOf(b.Enemies[0])}");
                s.Press("move_right");
                Check(Near(s.PointerPosition, s.ScreenPosOf(b.Party[0]) - new Vector2(0, 53)),
                    $"pointer at {s.PointerPosition}, carl at {s.ScreenPosOf(b.Party[0])}");
            });
        }

        /// <summary>The view goes 16:9 while a turn's animation is under way: the turn still ends normally, Carl ends at
        /// home, and the panel is in the 16:9 frame.</summary>
        void ResizeMidTurn()
        {
            Pace.Current = Pace.Mode.Manual;
            AtWindowSize(Game.BaseView, () =>
            {
                var (s, b) = Open(new LowRandom(), new[] { Townsman });
                s.Press("accept"); s.Press("accept"); s.Press("accept");               // Carl attacks the townsman
                s.Press("accept"); s.Box("actions").Select(3); s.Press("accept");     // Phil passes
                Check(s.Playing && !s.InputEnabled, $"turn started: playing {s.Playing} input {s.InputEnabled}");
                Check(b.Party.Concat(b.Enemies).Any(c => s.ViewOf(c).Position != s.ViewOf(c).Home), "someone has stepped out when the view changes");
                GetTree().Root.Size = Wide169;
                int flushes = 0;
                while (Pace.Flush()) if (++flushes > 1000) { Fail("Pace.Flush never ran dry"); break; }
                Check(flushes > 0, "playback waited on Pace");
                Check(!s.Playing && s.InputEnabled, $"after playback: playing {s.Playing} input {s.InputEnabled}");
                var carl = s.ViewOf(b.Party[0]);
                Check(carl.Position == carl.Home, $"carl at {carl.Position}, home {carl.Home}");
                Check(s.Box("party").Position == new Vector2(116, 345), $"party box at {s.Box("party").Position}");
                Check(s.ScreenPosOf(b.Party[0]).X == 853 - 640 + 542, $"carl on screen at {s.ScreenPosOf(b.Party[0])}");
            });
        }

        void MenuFlow()
        {
            var bombId = ItemCatalog.ByName("Bomb")!.Id;
            var (s, _) = Open(new LowRandom(), new[] { Townsman }, (_, _) => _game.Party.Inventory.Remove(bombId));
            s.Press("accept");
            var actions = s.Box("actions");
            Check(s.CurrentBox == actions && actions.Visible, "X on Carl opens actions");
            Check(actions.Position == new Vector2(20, 352) && actions.Size == new Vector2(92, 114), $"actions box {actions.Position} {actions.Size}");
            Check(actions.ItemLabels.SequenceEqual(new[] { "Attack", "Science", "Things", "Pass" }), $"actions {string.Join(",", actions.ItemLabels)}");
            Check(!actions.Select(2), "Things should be disabled without a Bomb");
            Check(actions.Select(1), "Science should be enabled for Carl");
            s.Press("accept");
            var science = s.Box("science");
            Check(s.CurrentBox == science && science.Visible, "Science opens the science box");
            Check(science.Position == new Vector2(122, 352) && science.Size == new Vector2(117, 115), $"science box {science.Position} {science.Size}");
            Check(science.Count == 2, $"science items {string.Join(",", science.ItemLabels)}");
            s.Press("cancel");
            Check(s.CurrentBox == actions && !science.Visible, "Z in science goes back to actions");
            s.Press("cancel");
            Check(s.CurrentBox == s.Box("party") && !actions.Visible, "Z in actions goes back to party");
        }

        void TargetMode()
        {
            var (s, b) = Open(new LowRandom(), new[] { Townsman });
            s.Press("accept");   // Carl
            s.Press("accept");   // Attack
            var targets = s.Box("targets");
            Check(s.CurrentBox == targets && targets.Visible, "Attack opens targets");
            Check(targets.Position == new Vector2(122, 352) && targets.Size == new Vector2(117, 115), $"targets box {targets.Position} {targets.Size}");
            Check(targets.ItemLabels.SequenceEqual(new[] { "Townsman" }), $"targets {string.Join(",", targets.ItemLabels)}");
            Check(s.PointerVisible && Near(s.PointerPosition, new Vector2(50, 216 - 53)), $"pointer {s.PointerVisible} at {s.PointerPosition}");
            Check(s.SelectorVisible, "selector visible while choosing a target");
            s.Press("move_right");
            Check(targets.ItemLabels.SequenceEqual(b.Party.Select(c => c.Name)) && targets.SelectedIndex == 0, $"party targets {string.Join(",", targets.ItemLabels)}");
            Check(Near(s.PointerPosition, new Vector2(542, 192 - 53)), $"pointer at Carl {s.PointerPosition}");
            s.Press("move_down");
            Check(Near(s.PointerPosition, new Vector2(542, 240 - 53)), $"pointer at Phil {s.PointerPosition}");
            s.Press("move_left");
            Check(targets.ItemLabels.SequenceEqual(new[] { "Townsman" }) && Near(s.PointerPosition, new Vector2(50, 163)), "back to the enemy side");
            s.Press("cancel");
            Check(s.CurrentBox == s.Box("actions") && !targets.Visible && !s.PointerVisible, "Z in targets goes back to actions");
            Check(b.PlannedFor(b.Party[0]) == null, "nothing planned");
        }

        /// <summary>Rolls: townsman targets Carl; shuffle → Carl, townsman, Phil; Carl hits (5 &lt; 10) for 20;
        /// the townsman misses (15); next turn the townsman targets Carl again.</summary>
        void FullTurn()
        {
            var rng = new ScriptedRandom(0, 1, 0, 0, 5, 20, 15, 0);
            var (s, b) = Open(rng, new[] { Townsman });
            s.Press("accept");   // Carl
            s.Press("accept");   // Attack
            s.Press("accept");   // Townsman
            Check(s.CurrentBox == s.Box("party") && s.Box("party").SelectedIndex == 1, "after Carl plans, Phil is selected");
            s.Press("accept");   // Phil
            s.Box("actions").Select(3);
            s.Press("accept");   // Pass
            Check(b.Enemies[0].Hp == 80, $"townsman Hp {b.Enemies[0].Hp}");
            Check(!s.Playing && s.InputEnabled, $"playing {s.Playing} input {s.InputEnabled}");
            Check(s.CurrentBox == s.Box("party") && s.Box("party").SelectedIndex == 0, "party current with Carl selected");
            Check(s.HpBar(0).Value == 100, $"carl hp bar {s.HpBar(0).Value}");
            Check(rng.Left == 0, $"{rng.Left} rolls left");
            Check(_outcome == null, "battle still on");
            Check(s.ViewOf(b.Party[0]).Position == new Vector2(542, 192), "Carl back in place");
        }

        /// <summary>Rolls: townsman targets Carl; shuffle → townsman, Carl, Phil; the townsman misses; next turn targets Carl.</summary>
        void BombFromThings()
        {
            var rng = new ScriptedRandom(0, 0, 0, 0, 15, 0);
            var (s, b) = Open(rng, new[] { Townsman });
            var bombId = ItemCatalog.ByName("Bomb")!.Id;
            Check(_game.Party.Inventory.GetValueOrDefault(bombId) == 1, "one Bomb");
            s.Press("accept");   // Carl
            Check(s.Box("actions").Select(2), "Things enabled with a Bomb");
            s.Press("accept");   // Things
            var things = s.Box("things");
            Check(s.CurrentBox == things && things.Position == new Vector2(60, 280) && things.Size == new Vector2(500, 100), $"things box {things.Position} {things.Size}");
            Check(things.ItemLabels.SequenceEqual(new[] { "Bomb" }), $"things {string.Join(",", things.ItemLabels)}");
            s.Press("accept");   // Bomb
            Check(s.CurrentBox == s.Box("targets") && s.Box("targets").ItemLabels.SequenceEqual(new[] { "Townsman" }), "a Bomb targets the enemies first");
            s.Press("accept");   // Townsman
            s.Press("accept");   // Phil
            s.Box("actions").Select(3);
            s.Press("accept");   // Pass
            Check(!s.Playing && s.InputEnabled, "turn completes");
            Check(b.Enemies[0].Hp == 50, $"townsman Hp {b.Enemies[0].Hp}");
            Check(!_game.Party.Inventory.ContainsKey(bombId), "Bomb used up");
            Check(rng.Left == 0, $"{rng.Left} rolls left");
        }

        void KeysIgnoredWhileTurnPlays()
        {
            Pace.Current = Pace.Mode.Manual;
            var (s, b) = Open(new LowRandom(), new[] { Townsman });
            s.Press("accept"); s.Box("actions").Select(3); s.Press("accept");   // Carl passes
            s.Press("accept"); s.Box("actions").Select(3); s.Press("accept");   // Phil passes
            Check(!s.InputEnabled && s.Playing, $"after the last plan: input {s.InputEnabled} playing {s.Playing}");
            var box = s.CurrentBox;
            var sel = box?.SelectedIndex;
            var actionsSel = s.Box("actions").SelectedIndex;
            foreach (var key in new[] { "accept", "move_down", "cancel", "move_right" })
            {
                s.Press(key);
                Check(s.CurrentBox == box && box?.SelectedIndex == sel && s.Box("actions").SelectedIndex == actionsSel && !s.Box("actions").Visible,
                    $"'{key}' changed something while the turn played");
            }
            int flushes = 0;
            while (Pace.Flush()) if (++flushes > 1000) { Fail("Pace.Flush never ran dry"); break; }
            Check(flushes > 0, "playback waited on Pace");
            Check(s.InputEnabled && !s.Playing, $"after playback: input {s.InputEnabled} playing {s.Playing}");
            Check(s.CurrentBox == s.Box("party") && s.SelectorVisible, "back to party");
            Check(b.Party[0].Hp < 100, "the townsman's attack played");
        }

        void ConditionChangesFrame()
        {
            var (s, b) = Open(new LowRandom(), new[] { GhostData }, (_, enemies) => enemies[0].Hp = 30);
            s.Press("accept"); s.Box("actions").Select(3); s.Press("accept");
            s.Press("accept"); s.Box("actions").Select(3); s.Press("accept");
            var ghost = b.Enemies[0];
            Check(ghost.Hp == 200, $"ghost Hp {ghost.Hp}");
            Check(s.ViewOf(ghost).Sprite.Animation == "invulnerable", $"ghost animation {s.ViewOf(ghost).Sprite.Animation}");
            Check(!s.Playing && s.InputEnabled, "turn completes");
        }

        /// <summary>Bars move with the event being played, not to the end-of-turn values: three ghosts hit Carl for 21
        /// each, then Carl casts Full Heal (10 MP) on himself.</summary>
        void BarsFollowEvents()
        {
            Pace.Current = Pace.Mode.Manual;
            var (s, b) = Open(new LowRandom(), new[] { GhostData, GhostData, GhostData });
            var carl = b.Party[0];
            var played = new List<(TurnEvent Event, int Hp, int Sp)>();
            s.EventPlayed += e => played.Add((e, s.HpBar(0).Value, s.SpBar(0).Value));
            s.Press("accept");                                   // Carl
            s.Box("actions").Select(1); s.Press("accept");       // Science
            Check(s.Box("science").ItemLabels.Count == 2 && s.Box("science").ItemLabels[1] == "Full Heal", "Carl's second spell is Full Heal");
            s.Box("science").Select(1); s.Press("accept");       // Full Heal → party side
            Check(s.Box("targets").SelectedIndex == 0, "Full Heal starts on Carl");
            s.Press("accept");                                   // on Carl
            s.Press("accept"); s.Box("actions").Select(3); s.Press("accept");   // Phil passes
            while (Pace.Flush()) { }
            Check(!s.Playing && played.Count > 0, $"turn played ({played.Count} events)");

            var hits = played.Where(p => p.Event is AttackResolved a && a.Target == carl).ToList();
            Check(hits.Select(h => h.Hp).SequenceEqual(new[] { 79, 58, 37 }), $"Carl's HP bar per hit: {string.Join(",", hits.Select(h => h.Hp))}");
            int heal = played.FindIndex(p => p.Event is EffectResolved e && e.Source == carl);
            Check(heal > 0, "Carl's Full Heal played");
            if (heal <= 0) return;
            Check(played.Take(heal).All(p => p.Sp == 50), $"Carl's SP bar dropped before his spell: {string.Join(",", played.Take(heal).Select(p => p.Sp))}");
            Check(played[heal].Sp == 40 && played[heal].Hp == 100, $"after Full Heal: hp {played[heal].Hp} sp {played[heal].Sp}");
            Check(carl.Hp == 100 && carl.Mp == 40, $"carl {carl.Hp}/{carl.Mp}");
        }

        void DeadMemberDisabled()
        {
            var (s, b) = Open(new LowRandom(), new[] { Townsman }, (party, _) => party[0].Hp = 0);
            var partyBox = s.Box("party");
            Check(!partyBox.Select(0), "Carl's item should be disabled");
            Check(partyBox.SelectedIndex == 1, $"Phil should be selected (got {partyBox.SelectedIndex})");
            Check(s.ViewOf(b.Party[0]).Sprite.Animation == "dead", $"dead Carl shows {s.ViewOf(b.Party[0]).Sprite.Animation}");
            s.Press("accept"); s.Box("actions").Select(3); s.Press("accept");   // Phil passes: the turn plays
            Check(!s.Playing && s.InputEnabled && partyBox.SelectedIndex == 1, "turn played with only Phil planning");
        }

        // ---------------------------------------------------------------- encounters (Main's real CombatDirector)

        const string PhilId = "phillip lasko";

        DialogBox? Dialog => _game.CurrentScreen as DialogBox;
        CombatScreen? Combat => _game.CurrentScreen as CombatScreen;

        /// <summary>Headless checks start fights at once: no transition unless a case turns it on.</summary>
        void TransitionsOffWhenHeadless() => Check(!_game.Transitions, "transitions on in a headless run");

        /// <summary>With transitions on, a fight starts with the 2012 pixelate: the map breaks into blocks (input locked,
        /// no fight yet), the fight opens at the cutoff, then comes back out of the blocks and the overlay goes.</summary>
        void PixelateIntoFight()
        {
            _game.Transitions = true;
            try
            {
                _game.NewGame();
                _director.Begin(new[] { GhostData }, null);
                var t = _director.Transition;
                Check(t != null && IsInstanceValid(t), "no transition");
                if (t == null) return;
                Check(Combat == null, "fight opened before the break-up");
                Check(_game.InputLocked, "input not locked during the break-up");
                Check(t.Phase == PixelTransition.Stage.Out && Mathf.IsEqualApprox(t.BlockSize, 1), $"start {t.Phase} {t.BlockSize}");
                _director.Begin(new[] { GhostData }, null); // a second fight can't start under the first
                Check(_director.Transition == t, "second transition started");

                t.Advance(PixelateCurve.OutSeconds / 2);
                Check(Combat == null && t.BlockSize > 1 && t.BlockSize < PixelateCurve.Cutoff, $"half-way out: {t.BlockSize}, fight {Combat != null}");

                t.Advance(PixelateCurve.OutSeconds / 2);
                Check(Combat != null, "fight not open at the cutoff");
                Check(t.Phase == PixelTransition.Stage.In && Mathf.IsEqualApprox(t.BlockSize, PixelateCurve.Cutoff), $"at cutoff {t.Phase} {t.BlockSize}");

                t.Advance(PixelateCurve.InSeconds + 0.01);
                Check(t.Phase == PixelTransition.Stage.Done && t.IsQueuedForDeletion(), $"after: {t.Phase}");
                Check(_director.Transition == null, "director still holds the transition");
                Check(Combat != null, "fight closed after the transition");
            }
            finally
            {
                _game.Transitions = false;
                ResetGame();
            }
        }

        /// <summary>Restores what the encounter cases change: the random source, and a fresh game on the plane.</summary>
        void ResetGame()
        {
            _game.CombatRandom = new MasterRandom();
            _game.EncounterRandom = new MasterRandom();
            _game.NewGame();
            _player.SimulateTick(null); // let a closed screen's unlock take effect
        }

        /// <summary>Talks to the townsman on mode7 and agrees to the fight.</summary>
        NpcSpawn StartTownsmanFight(bool walkIntoBox = false)
        {
            _game.NewGame();
            _game.ChangeMap("mode7");
            var townsman = _game.CurrentMap!.Actors!.GetNode<NpcSpawn>("Npc_townsman");
            if (walkIntoBox) WalkIntoBox();
            _game.EmitSignal(Game.SignalName.InteractRequested, townsman);
            Check(Dialog != null, "townsman dialog opens");
            Dialog?.Press("move_down"); Dialog?.Press("accept");   // Let's do this.
            Dialog?.Press("accept");                               // Agreed.
            return townsman;
        }

        /// <summary>Walks the leader up into the Box on mode7, so the map's last-blocked target is that live box.</summary>
        void WalkIntoBox()
        {
            var rect = _game.CurrentMap!.Actors!.GetNode<BoxObject>("Box").BlockerRect;
            var f = _game.Leader!.FeetLocal;
            _game.PlaceParty(new Vector2I(rect.X + rect.W / 2 - (f.X + f.W / 2), rect.Y + rect.H - f.Y + 4), Direction.Up);
            for (int t = 0; t < 10; t++) _player.SimulateTick(Direction.Up);
            _player.SimulateTick(null);
        }

        /// <summary>Opens Attack's target list to read the enemy names, then goes back to the party box.</summary>
        string[] EnemyNames(CombatScreen s)
        {
            s.Press("accept"); s.Press("accept");
            var names = s.Box("targets").ItemLabels.ToArray();
            s.Press("cancel"); s.Press("cancel");
            return names;
        }

        void Pass(CombatScreen s)
        {
            s.Press("accept"); s.Box("actions").Select(3); s.Press("accept");
        }

        /// <summary>Carl casts Millions and Millions on the first enemy; Phil passes if he's alive.</summary>
        void WinTheFight(CombatScreen s, bool philPasses)
        {
            s.Press("accept"); s.Box("actions").Select(1); s.Press("accept");   // Carl, Science
            s.Press("accept");                                                   // Millions and Millions!
            s.Press("accept");                                                   // the townsman
            if (philPasses) Pass(s);
        }

        /// <summary>Carl with too little Mp for any spell: Science is disabled, not an empty-looking box.</summary>
        void ScienceNeedsAnAffordableSpell()
        {
            var (s, _) = Open(new LowRandom(), new[] { Townsman }, (party, _) => party[0].Mp = 5);
            s.Press("accept");
            var actions = s.Box("actions");
            Check(!actions.Select(1), "Science should be disabled at Mp 5");
        }

        /// <summary>A callback that throws during playback (the EventPlayed hook stands in for one) must still end the
        /// turn and give input back, in Instant pace (thrown through PlayEvent) and in Manual pace (thrown through Pace.Flush).</summary>
        void ThrowingEventStillEndsTurn()
        {
            foreach (var mode in new[] { Pace.Mode.Instant, Pace.Mode.Manual })
            {
                Pace.Current = mode;
                var (s, b) = Open(new LowRandom(), new[] { Townsman });
                s.EventPlayed += _ => throw new InvalidOperationException("test: an event callback failed");
                s.Press("accept"); s.Press("accept"); s.Press("accept");   // Carl attacks the townsman
                Pass(s);                                                   // Phil passes: the turn plays
                while (Pace.Flush()) { }
                Check(!s.Playing && s.InputEnabled, $"{mode}: after a throwing callback playing {s.Playing}, input {s.InputEnabled}");
                Check(s.CurrentBox == s.Box("party"), $"{mode}: party box not current after the failure");
                Check(_outcome == null, $"{mode}: outcome {_outcome}");
                _game.CloseScreen();
                Pace.Reset();
            }
        }

        /// <summary>No enemies (or a null one): the director refuses, takes no input lock and opens nothing.</summary>
        void DirectorRefusesNoEnemies()
        {
            _game.NewGame();
            _player.SimulateTick(null);
            Check(!_game.InputLocked, "input locked before the test");
            _director.Begin(new CharacterData[0], null);
            Check(_game.CurrentScreen == null && !_game.InputLocked, $"empty list: screen {_game.CurrentScreen?.GetType().Name}, locked {_game.InputLocked}");
            _director.Begin(new CharacterData?[] { null }!, null);
            Check(_game.CurrentScreen == null && !_game.InputLocked, $"null enemy: screen {_game.CurrentScreen?.GetType().Name}, locked {_game.InputLocked}");
        }

        /// <summary>The beaten NPC is keyed by the map the fight began on, whatever map is current when it ends.</summary>
        void WinKeyUsesTheMapTheFightStartedOn()
        {
            try
            {
                _game.NewGame();
                _game.ChangeMap("mode7");
                var townsman = _game.CurrentMap!.Actors!.GetNode<NpcSpawn>("Npc_townsman");
                _director.Begin(new[] { Townsman }, townsman);
                var s = Combat;
                Check(s != null, "no fight");
                if (s == null) return;
                _game.ChangeMap("plane2");
                WinTheFight(s, true);
                Check(_game.DefeatedNpcs.Contains("mode7:Npc_townsman") && !_game.DefeatedNpcs.Contains("plane2:Npc_townsman"),
                    $"DefeatedNpcs [{string.Join(",", _game.DefeatedNpcs)}]");
            }
            finally { ResetGame(); }
        }

        void TownsmanWin()
        {
            Pace.Current = Pace.Mode.Instant;
            try
            {
                int interactions = 0;
                Game.InteractRequestedEventHandler counter = _ => interactions++;
                StartTownsmanFight(walkIntoBox: true);
                _game.InteractRequested += counter;
                try
                {
                    var s = Combat;
                    Check(s != null, $"screen after Agreed.: {_game.CurrentScreen?.GetType().Name}");
                    if (s == null) return;
                    Check(EnemyNames(s).SequenceEqual(new[] { "Townsman" }), "one enemy: the townsman");
                    WinTheFight(s, true);
                    Check(Dialog?.Text == "You've done it!", $"win line 1: {Dialog?.Text} (screen {_game.CurrentScreen?.GetType().Name})");
                    Check(_game.InputLocked, "input locked during the win dialog");
                    _player.AcceptPressed();                 // the key that will close the last line goes down while locked
                    Dialog?.Press("accept");
                    Check(Dialog?.Text == "You got stuff!", $"win line 2: {Dialog?.Text}");
                    Dialog?.Press("accept");
                    _player.AcceptReleased();
                    Check(_game.CurrentScreen == null, $"screen after the win: {_game.CurrentScreen?.GetType().Name}");
                    Check(_game.InputLocked, "input unlocks only at the end of the tick");
                    _player.SimulateTick(null);
                    Check(!_game.InputLocked, "input still locked after the win");
                    Check(_game.Party.Mp["carl"] == 40, $"Carl's Mp {_game.Party.Mp["carl"]}");
                    Check(_game.Party.Hp["carl"] > 0, "Carl alive");
                    Check(_game.DefeatedNpcs.Contains("mode7:Npc_townsman"), $"DefeatedNpcs [{string.Join(",", _game.DefeatedNpcs)}]");
                    Check(_game.CurrentMap!.Actors!.GetNodeOrNull("Npc_townsman") == null, "townsman still on the map");
                    // the leader last walked into the Box (still on the map), so a closing X that leaked through would open it
                    Check(interactions == 0, $"{interactions} interactions from the closing X");
                    _player.AcceptPressed();
                    _player.AcceptReleased();
                    Check(interactions == 1, $"a fresh X after the win gave {interactions} interactions (the Box should be the target)");
                    _game.CloseScreen();
                    _player.SimulateTick(null);
                    _game.ChangeMap("plane2");
                    _game.ChangeMap("mode7");
                    Check(_game.CurrentMap!.Actors!.GetNodeOrNull("Npc_townsman") == null, "townsman came back after a map change");
                }
                finally { _game.InteractRequested -= counter; }
            }
            finally { ResetGame(); }
        }

        void DebugKeyStartsGhostFight()
        {
            try
            {
                _game.NewGame();
                _player.DebugEncounterPressed();
                _player.DebugEncounterReleased();
                var s = Combat;
                Check(s != null, $"screen after R: {_game.CurrentScreen?.GetType().Name}");
                if (s == null) return;
                Check(EnemyNames(s).SequenceEqual(new[] { "File Ghost", "File Ghost", "File Ghost" }), "three File Ghosts");
            }
            finally { ResetGame(); }
        }

        void DebugKeyIgnoredOnScreens()
        {
            try
            {
                _game.NewGame();
                _game.ChangeMap("mode7");
                _game.EmitSignal(Game.SignalName.InteractRequested, _game.CurrentMap!.Actors!.GetNode<NpcSpawn>("Npc_townsman"));
                var dialog = Dialog;
                Check(dialog != null, "dialog open");
                _player.DebugEncounterPressed();
                _player.DebugEncounterReleased();
                Check(_game.CurrentScreen == dialog, $"R changed the screen to {_game.CurrentScreen?.GetType().Name}");
                // and the director itself ignores the signal while a screen is open
                _game.RequestDebugGhosts();
                Check(_game.CurrentScreen == dialog, $"the signal changed the screen to {_game.CurrentScreen?.GetType().Name}");
            }
            finally { ResetGame(); }
        }

        void PartyWipeGameOver()
        {
            Pace.Current = Pace.Mode.Instant;
            try
            {
                _game.NewGame();
                _game.Party.Hp["carl"] = 1;
                _game.Party.Hp[PhilId] = 1;
                _game.CombatRandom = new LowRandom();
                _player.DebugEncounterPressed();
                _player.DebugEncounterReleased();
                var s = Combat;
                Check(s != null, $"screen after R: {_game.CurrentScreen?.GetType().Name}");
                if (s == null) return;
                Pass(s);
                Pass(s);
                var over = _game.CurrentScreen as GameOverScreen;
                Check(over != null, $"screen after the wipe: {_game.CurrentScreen?.GetType().Name}");
                if (over == null) return;
                Check(over.Box("gameover").ItemLabels.SequenceEqual(new[] { "Try again" }), "game over has Try again");
                over.Press("cancel");
                Check(_game.CurrentScreen == over, "Z closed the game over screen");
                over.Press("accept");
                Check(_game.CurrentScreen == null, $"screen after Try again: {_game.CurrentScreen?.GetType().Name}");
                Check(_game.CurrentMap?.MapName == "plane2", $"map {_game.CurrentMap?.MapName}");
                Check(_game.Party.Hp["carl"] == 100 && _game.Party.Hp[PhilId] == _game.Party.Members[1].Hp, $"party Hp {_game.Party.Hp["carl"]}/{_game.Party.Hp[PhilId]}");
                var boot = PartyState.Boot().Inventory;
                Check(_game.Party.Inventory.Count == boot.Count && boot.All(kv => _game.Party.Inventory.GetValueOrDefault(kv.Key) == kv.Value), "boot inventory");
                Check(_game.DefeatedNpcs.Count == 0, "DefeatedNpcs not empty");
                _player.SimulateTick(null);
                Check(!_game.InputLocked, "input still locked after the new game");
            }
            finally { ResetGame(); }
        }

        void DeadMemberRevivedAfterWin()
        {
            Pace.Current = Pace.Mode.Instant;
            try
            {
                _game.NewGame();
                _game.Party.Hp[PhilId] = 0;
                _game.ChangeMap("mode7");
                var townsman = _game.CurrentMap!.Actors!.GetNode<NpcSpawn>("Npc_townsman");
                _game.EmitSignal(Game.SignalName.InteractRequested, townsman);
                Dialog?.Press("move_down"); Dialog?.Press("accept"); Dialog?.Press("accept");
                var s = Combat;
                Check(s != null, $"screen after Agreed.: {_game.CurrentScreen?.GetType().Name}");
                if (s == null) return;
                WinTheFight(s, false);
                Check(Dialog?.Text == "You've done it!", $"win line 1: {Dialog?.Text}");
                Dialog?.Press("accept"); Dialog?.Press("accept");
                Check(_game.Party.Hp[PhilId] == 1, $"Phil's Hp {_game.Party.Hp[PhilId]}");
            }
            finally { ResetGame(); }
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

            var ghostData = DataCache.Character("file ghost");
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

        /// <summary>A fresh game on <paramref name="map"/> whose encounter thresholds are 100 + each of <paramref name="rolls"/>.</summary>
        void StartWalking(string map, params int[] rolls)
        {
            _game.EncounterRandom = new ScriptedRandom(rolls);
            _game.NewGame();
            if (map != Main.BootMap) _game.ChangeMap(map);
        }

        /// <summary>One held-arrow tick; alternates up and down so a long walk stays near its start (no portals).</summary>
        void WalkTick(int i) => _player.SimulateTick(i % 2 == 0 ? Direction.Up : Direction.Down);

        void WalkingStartsAFight()
        {
            try
            {
                StartWalking("mode7", 0, 0);
                _game.CombatRandom = new PickThenLow(0); // the first of mode7's groups
                Check(_game.Encounters.Threshold == 100, $"threshold {_game.Encounters.Threshold}");
                for (int i = 0; i < 99; i++) WalkTick(i);
                Check(_game.CurrentScreen == null && _game.Encounters.Count == 99, $"after 99 ticks: {_game.CurrentScreen?.GetType().Name}, count {_game.Encounters.Count}");
                WalkTick(99);
                var s = Combat;
                Check(s != null, $"screen after tick 100: {_game.CurrentScreen?.GetType().Name}");
                if (s == null) return;
                Check(EnemyNames(s).SequenceEqual(new[] { "File Ghost", "File Ghost", "File Ghost" }), "three File Ghosts");
                Check(_game.Encounters.Count == 0, $"count after the fire {_game.Encounters.Count}");
            }
            finally { ResetGame(); }
        }

        /// <summary>Walks 100 ticks on <paramref name="map"/> (its first threshold is 100) and returns the fight that starts.</summary>
        CombatScreen? WalkIntoARandomFight(string map, IRandom stepRolls)
        {
            _game.EncounterRandom = stepRolls;
            _game.NewGame();
            if (map != Main.BootMap) _game.ChangeMap(map);
            for (int i = 0; i < 100; i++) WalkTick(i);
            return Combat;
        }

        void Mode7PicksAGroup()
        {
            try
            {
                _game.CombatRandom = new PickThenLow(1);
                var s = WalkIntoARandomFight("mode7", new ScriptedRandom(0, 0));
                Check(s != null, $"screen after 100 ticks: {_game.CurrentScreen?.GetType().Name}");
                if (s == null) return;
                Check(EnemyNames(s).SequenceEqual(new[] { "TVrtle", "TVrtle" }), "group 1 of mode7 is two TVrtles");
            }
            finally { ResetGame(); }
        }

        void SingleGroupMapsUnchanged()
        {
            try
            {
                _game.CombatRandom = new LowRandom();
                var s = WalkIntoARandomFight("dungeon", new ScriptedRandom(0, 0));
                Check(s != null, $"screen after 100 ticks: {_game.CurrentScreen?.GetType().Name}");
                if (s == null) return;
                Check(EnemyNames(s).SequenceEqual(new[] { "File Ghost", "File Ghost", "File Ghost" }), "dungeon still fights three File Ghosts");
            }
            finally { ResetGame(); }
        }

        /// <summary>The first Index roll is <c>pick</c> (the encounter's group); every roll after it is the lowest.</summary>
        sealed class PickThenLow : IRandom
        {
            readonly int _pick;
            bool _picked;
            public PickThenLow(int pick) { _pick = pick; }
            public int Range(int low, int high) => low;
            public int Index(int count)
            {
                if (_picked) return 0;
                _picked = true;
                return _pick;
            }
        }

        /// <summary>Counts the step counter's draws, answering 0 to each.</summary>
        sealed class CountingRandom : IRandom
        {
            public int Draws { get; private set; }
            public int Range(int low, int high) { Draws++; return low; }
            public int Index(int count) { Draws++; return 0; }
        }

        void PickLeavesStepRollsAlone()
        {
            try
            {
                var withGroups = new CountingRandom();
                _game.CombatRandom = new PickThenLow(3);
                Check(WalkIntoARandomFight("mode7", withGroups) != null, "mode7 fight started");
                _game.CloseScreen();
                _player.SimulateTick(null); // the closed screen's unlock
                var withOne = new CountingRandom();
                _game.CombatRandom = new LowRandom();
                Check(WalkIntoARandomFight("dungeon", withOne) != null, "dungeon fight started");
                Check(withGroups.Draws == withOne.Draws, $"step-counter draws: {withGroups.Draws} with groups, {withOne.Draws} with one group");
            }
            finally { ResetGame(); }
        }

        void WallWalkingCounts()
        {
            try
            {
                StartWalking("mode7", 0, 0);
                // against the map's top border: the leader can't move up, yet every held tick counts
                _game.PlaceParty(new Vector2I(1200, 0), Direction.Up);
                for (int i = 0; i < 98; i++) _player.SimulateTick(Direction.Up);
                var at98 = _game.Leader!.PixelPos;
                _player.SimulateTick(Direction.Up);
                var at99 = _game.Leader.PixelPos;
                // both ticks stepped (no fight yet, 99 counted) and the leader didn't move: it is pressed against the wall
                Check(_game.CurrentScreen == null && _game.Encounters.Count == 99, $"setup: screen {_game.CurrentScreen?.GetType().Name}, count {_game.Encounters.Count}");
                Check(at98 == at99, $"setup: the leader should be pressed against the wall, moved {at98} to {at99}");
                _player.SimulateTick(Direction.Up);
                Check(Combat != null, $"screen after 100 wall ticks: {_game.CurrentScreen?.GetType().Name}, count {_game.Encounters.Count}");
            }
            finally { ResetGame(); }
        }

        void NoCountOnQuietMaps()
        {
            try
            {
                StartWalking(Main.BootMap, 0, 0);
                Check(_game.CurrentMap!.EncounterParty.Count == 0, "plane2 should have no encounter party");
                for (int i = 0; i < 300; i++) WalkTick(i);
                Check(_game.CurrentScreen == null && _game.Encounters.Count == 0, $"after 300 ticks: {_game.CurrentScreen?.GetType().Name}, count {_game.Encounters.Count}");
            }
            finally { ResetGame(); }
        }

        void NoCountWhileLocked()
        {
            try
            {
                StartWalking("mode7", 0, 0);
                for (int i = 0; i < 10; i++) WalkTick(i);
                Check(_game.Encounters.Count == 10, $"count {_game.Encounters.Count}");
                _game.EmitSignal(Game.SignalName.InteractRequested, _game.CurrentMap!.Actors!.GetNode<NpcSpawn>("Npc_townsman"));
                Check(Dialog != null, "dialog open");
                for (int i = 0; i < 200; i++) WalkTick(i);
                Check(_game.Encounters.Count == 10 && Dialog != null, $"counted behind the dialog: {_game.Encounters.Count}");
                _game.CloseScreen();
                _player.SimulateTick(null);
                for (int i = 0; i < 5; i++) WalkTick(i);
                Check(_game.Encounters.Count == 15, $"after the dialog closed: count {_game.Encounters.Count}");
                _game.LockInput();                       // locked with no screen open (a script holding input)
                for (int i = 0; i < 200; i++) WalkTick(i);
                Check(_game.Encounters.Count == 15 && _game.CurrentScreen == null, $"counted while locked: {_game.Encounters.Count}");
            }
            finally { _game.UnlockInput(); ResetGame(); }
        }

        void CounterResetsAfterAFight()
        {
            try
            {
                StartWalking("mode7", 0, 5, 9);
                _game.CombatRandom = new LowRandom();
                for (int i = 0; i < 99; i++) WalkTick(i);
                var before = _game.Leader!.PixelPos;
                WalkTick(99);
                var s = Combat;
                Check(s != null, "first fight didn't start");
                if (s == null) return;
                Check(_game.Leader.PixelPos == before, $"the leader moved on the firing tick: {before} to {_game.Leader.PixelPos}");
                Check(_game.Encounters.Count == 0 && _game.Encounters.Threshold == 105, $"count {_game.Encounters.Count}, threshold {_game.Encounters.Threshold}");
                // three ghosts, one Millions and Millions each
                for (int turn = 0; turn < 6 && Combat != null; turn++) { WinTheFight(Combat, true); }
                Check(Dialog?.Text == "You've done it!", $"after the fight: {_game.CurrentScreen?.GetType().Name}");
                Dialog?.Press("accept");
                Dialog?.Press("accept");
                Check(_game.CurrentScreen == null, $"screen after the win: {_game.CurrentScreen?.GetType().Name}");
                // the arrow is still held across the unlock tick: nothing counts until input is free again
                _player.SimulateTick(Direction.Up);
                Check(_game.Encounters.Count == 0, $"counted on the tick the lock ended: {_game.Encounters.Count}");
                for (int i = 0; i < 104; i++) WalkTick(i);
                Check(_game.CurrentScreen == null && _game.Encounters.Count == 104, $"too early: {_game.CurrentScreen?.GetType().Name}, count {_game.Encounters.Count}");
                WalkTick(104);
                Check(Combat != null, $"second fight at the new threshold: {_game.CurrentScreen?.GetType().Name}");
            }
            finally { ResetGame(); }
        }

        void NewGameResetsTheCounter()
        {
            try
            {
                StartWalking("mode7", 0, 7);
                for (int i = 0; i < 50; i++) WalkTick(i);
                Check(_game.Encounters.Count == 50, $"count {_game.Encounters.Count}");
                _game.NewGame();
                Check(_game.Encounters.Count == 0 && _game.Encounters.Threshold == 107, $"after NewGame: count {_game.Encounters.Count}, threshold {_game.Encounters.Threshold}");
            }
            finally { ResetGame(); }
        }

        // ---------------------------------------------------------------- combat debug menu

        static readonly string[] DebugCommands = { "Win now", "Lose now", "Heal party", "Kill enemy", "Hurt enemy" };

        void PressDebug(CombatScreen s) => s.Press("debug_overlay");

        /// <summary>Picks a command in the open debug box by its label.</summary>
        void DebugCommand(CombatScreen s, string label)
        {
            var box = s.Box("debug");
            int i = box.ItemLabels.ToList().IndexOf(label);
            Check(i >= 0 && box.Select(i), $"debug command {label} in {string.Join(",", box.ItemLabels)}");
            s.Press("accept");
        }

        void DebugOpensWhileChoosing()
        {
            var (s, b) = Open(new LowRandom(), new[] { GhostData, GhostData });
            var party = s.Box("party");
            party.Select(1);
            PressDebug(s);
            var debug = s.Box("debug");
            Check(s.DebugOpen && s.CurrentBox == debug && debug.Visible && s.Box("debugstats").Visible, "D opens the debug box");
            Check(debug.ItemLabels.SequenceEqual(DebugCommands), $"debug commands {string.Join(",", debug.ItemLabels)}");
            var stats = s.Box("debugstats").BodyText.Split('\n');
            Check(stats.Length == 4 && stats[0].StartsWith("Carl  HP 100/100") && stats[2].StartsWith("File Ghost  HP"),
                $"stats lines: {s.Box("debugstats").BodyText}");
            s.Press("cancel");
            Check(!s.DebugOpen && !debug.Visible && !s.Box("debugstats").Visible, "Z closes the debug box");
            Check(s.CurrentBox == party && party.SelectedIndex == 1, $"back to the party box on Phil: {s.CurrentBox?.Name} {party.SelectedIndex}");

            s.Press("accept"); s.Press("accept");   // Phil, Attack: the targets box
            var targets = s.Box("targets");
            targets.Select(1);
            s.Press("debug_overlay"); // via OnPress, the same path as a key release
            Check(s.DebugOpen && !s.PointerVisible, "debug box over the targets box hides the pointer");
            s.Press("cancel");
            Check(s.CurrentBox == targets && targets.SelectedIndex == 1 && targets.Visible && s.PointerVisible,
                $"back to targets on the second ghost: {s.CurrentBox?.Name} {targets.SelectedIndex} pointer {s.PointerVisible}");
            Check(b.Outcome == BattleOutcome.Ongoing && b.PlannedFor(b.Party[1]) == null, "opening the debug box changed nothing");
        }

        void DebugIgnoredWhilePlaying()
        {
            Pace.Current = Pace.Mode.Manual;
            var (s, _) = Open(new LowRandom(), new[] { Townsman });
            Pass(s); Pass(s);
            Check(s.Playing, "the turn plays");
            PressDebug(s);
            Check(!s.DebugOpen, "D while a turn plays opened the debug box");
            int flushes = 0;
            while (Pace.Flush()) if (++flushes > 1000) break;
            Check(!s.Playing && !s.DebugOpen, "debug box closed after the turn");
        }

        static Sprite2D WeaponOf(CombatantView v) => v.GetNode<Sprite2D>("Body/Weapon");

        /// <summary>A TVrtle attacks: its sprite plays <c>attack</c> (the weapon never shows) until the timer ends, then
        /// <c>combat</c> again; a whole turn ends on <c>combat</c>.</summary>
        void AttackAnimationPlaysOnAttack()
        {
            Pace.Current = Pace.Mode.Manual;
            var (s, b) = Open(new LowRandom(), new[] { DataCache.Character("tvrtle") });
            var view = s.ViewOf(b.Enemies[0]);
            Check(view.HasAttackAnimation, "tvrtle has an attack animation");
            bool done = false;
            view.ShowAttack(() => done = true);
            Check(view.Sprite.Animation == "attack" && view.Sprite.IsPlaying() && !done, $"during the swing: {view.Sprite.Animation}, done {done}");
            Check(!WeaponOf(view).Visible, "weapon visible during the attack animation");
            Pace.Flush();
            Check(done && view.Sprite.Animation == "combat", $"after the swing: {view.Sprite.Animation}, done {done}");
            Check(!WeaponOf(view).Visible, "weapon visible after the attack animation");

            bool sawAttack = false, sawWeapon = false;
            Pass(s); Pass(s);
            int flushes = 0;
            while (Pace.Flush()) { sawAttack |= view.Sprite.Animation == "attack"; sawWeapon |= WeaponOf(view).Visible; if (++flushes > 1000) break; }
            Check(!s.Playing && view.Sprite.Animation == "combat" && !sawWeapon, $"after the turn: {view.Sprite.Animation}, weapon seen {sawWeapon}");
            Check(b.Party.Any(c => c.Hp < c.MaxHp), "the tvrtle's attack played");

            Pace.Current = Pace.Mode.Instant;
            done = false;
            view.ShowAttack(() => done = true);
            Check(done && view.Sprite.Animation == "combat", $"instant pace: done {done}, {view.Sprite.Animation}");
        }

        /// <summary>The File Ghost has no attack animation, so a weapon with frames still swings as before (the ghost's own
        /// Fists have none, so the view is built with Nunchucks).</summary>
        void NoAttackAnimationStillSwings()
        {
            Pace.Current = Pace.Mode.Manual;
            var (s, b) = Open(new LowRandom(), new[] { GhostData });
            var nunchucks = ItemCatalog.ByName("Nunchucks")!;
            Check(nunchucks.Frames.Count > 0, "Nunchucks have swing frames");
            var view = CombatantView.Create(GhostData, nunchucks, b.Enemies[0]);
            s.AddChild(view);
            Check(!view.HasAttackAnimation, "ghost has no attack animation");
            bool done = false;
            view.ShowAttack(() => done = true);
            Check(!done && view.Sprite.Animation != "attack", "the swing waits on Pace");
            Pace.Flush();
            var weapon = WeaponOf(view);
            Check(done && weapon.Texture != null, $"the weapon sprite showed a frame: done {done}");
            Check(view.Sprite.Visible && !weapon.Visible, "weapon swing leaves the ghost visible and the weapon hidden");
        }

        void IdleLoops()
        {
            var (s, b) = Open(new LowRandom(), new[] { DataCache.Character("chickitten") });
            var sprite = s.ViewOf(b.Enemies[0]).Sprite;
            Check(sprite.Animation == "combat" && sprite.IsPlaying(), $"chickitten idle: {sprite.Animation} playing {sprite.IsPlaying()}");
            Check(sprite.SpriteFrames!.GetFrameCount("combat") > 1, "chickitten combat has one frame");
            Check(sprite.SpriteFrames.GetAnimationLoopMode("combat") != SpriteFrames.LoopMode.None, "chickitten combat does not loop");
        }

        /// <summary>Each boss alone at 640x480: its view, at home and stepped forward, stays left of the party column and
        /// above the bottom panel.</summary>
        void BigBossFits()
        {
            foreach (var id in new[] { "maymum", "flitch", "moon_pig" })
            {
                var data = DataCache.Character(id);
                var (s, b) = Open(new LowRandom(), new[] { data });
                var v = s.ViewOf(b.Enemies[0]);
                for (int step = 0; step < 2; step++)
                {
                    var rect = new Rect2(v.Position, new Vector2(data.Width, data.Height));
                    Check(rect.Position.Y >= 0, $"{id} view top {rect.Position.Y} is off the stage (step {step})");
                    Check(rect.End.X < CombatScreen.PartyX, $"{id} view right edge {rect.End.X} reaches PartyX (step {step})");
                    Check(rect.End.Y <= CombatScreen.PartyRect.Position.Y, $"{id} view bottom {rect.End.Y} is below the panel top {CombatScreen.PartyRect.Position.Y} (step {step})");
                    v.Position = v.Home + new Vector2(CombatantView.ActionStep, 0);
                }
            }
        }

        /// <summary>Every mode7 group but the 2012 ghost trio (group 0, kept as it was) has every member's slot, in the
        /// centred column, end at or above the party panel's top.</summary>
        void Mode7NewGroupsFitAbovePanel()
        {
            var map = GD.Load<PackedScene>("res://maps/mode7.tscn").Instantiate<GameMap>();
            List<IReadOnlyList<CharacterData>> groups;
            try { groups = map.EncounterGroupsOrSingle().ToList(); }
            finally { map.Free(); }
            Check(groups.Count == 6, $"mode7 has {groups.Count} groups");
            for (int g = 1; g < groups.Count; g++)
            {
                var (s, b) = Open(new LowRandom(), groups[g].ToArray());
                for (int i = 0; i < groups[g].Count; i++)
                {
                    float end = s.ViewOf(b.Enemies[i]).Home.Y + groups[g][i].Height;
                    Check(end <= CombatScreen.PartyRect.Position.Y,
                        $"mode7 group {g} member {i} ({groups[g][i].Id}) ends at {end}, below the panel top {CombatScreen.PartyRect.Position.Y}");
                }
            }
        }

        static readonly (string Map, string[] Bosses)[] BossMaps =
        {
            ("dungeon2", new[] { "maymum" }),
            ("moon", new[] { "flitch", "moon_pig" }),
            ("test", new[] { "maymum", "flitch", "moon_pig" }),
        };

        /// <summary>Each boss stands on its maps, visible and looping its combat idle (the frames have no walk or still).</summary>
        void BossesStandOnTheirMaps()
        {
            try
            {
                _game.NewGame();
                foreach (var (map, bosses) in BossMaps)
                {
                    _game.ChangeMap(map);
                    foreach (var id in bosses)
                    {
                        var spawn = _game.CurrentMap!.Actors!.GetNodeOrNull<NpcSpawn>("Npc_" + id);
                        Check(spawn != null, $"{map} has no Npc_{id}");
                        var sprite = spawn?.Spawned?.Sprite;
                        Check(sprite != null && sprite.Visible && sprite.IsPlaying() && sprite.Animation == "combat",
                            $"{map}/{id}: visible {sprite?.Visible}, animation {sprite?.Animation}, playing {sprite?.IsPlaying()}");
                        Check(spawn != null && spawn.Size == new Vector2I(spawn.Character!.Width, spawn.Character.Height) && spawn.Movement == "",
                            $"{map}/{id}: size {spawn?.Size}, movement '{spawn?.Movement}'");
                    }
                }
            }
            finally { ResetGame(); }
        }

        /// <summary>Walk up to Flitch on the test map, accept, take the fight option: one enemy, Flitch.</summary>
        void BossTalkStartsFight()
        {
            try
            {
                _game.NewGame();
                _game.ChangeMap("test");
                var flitch = _game.CurrentMap!.Actors!.GetNode<NpcSpawn>("Npc_flitch");
                var rect = flitch.BlockerRect;
                var f = _game.Leader!.FeetLocal;
                _game.PlaceParty(new Vector2I(rect.X + rect.W / 2 - (f.X + f.W / 2), rect.Y + rect.H - f.Y + 24), Direction.Up);
                for (int t = 0; t < 20; t++) _player.SimulateTick(Direction.Up);
                _player.SimulateTick(null);
                _player.AcceptPressed();
                _player.AcceptReleased();
                Check(Dialog != null, $"Flitch's dialog did not open: {_game.CurrentScreen?.GetType().Name}");
                Dialog?.Press("move_down"); Dialog?.Press("accept");   // Bring it.
                Dialog?.Press("accept");                               // Bzzzt.
                var s = Combat;
                Check(s != null, $"no fight after the encounter option: {_game.CurrentScreen?.GetType().Name}");
                if (s != null) Check(EnemyNames(s).SequenceEqual(new[] { "Flitch" }), $"enemies [{string.Join(",", EnemyNames(s))}]");
            }
            finally { ResetGame(); }
        }

        /// <summary>Beating Flitch on the test map removes only that map's Flitch; the moon's stays.</summary>
        void DefeatIsPerMap()
        {
            try
            {
                _game.NewGame();
                _game.ChangeMap("test");
                var flitch = _game.CurrentMap!.Actors!.GetNode<NpcSpawn>("Npc_flitch");
                _director.Begin(new[] { flitch.Character! }, flitch);
                var s = Combat;
                Check(s != null, "no fight");
                if (s == null) return;
                PressDebug(s);
                DebugCommand(s, "Win now");
                Check(_game.DefeatedNpcs.Contains("test:Npc_flitch") && !_game.DefeatedNpcs.Contains("moon:Npc_flitch"),
                    $"DefeatedNpcs [{string.Join(",", _game.DefeatedNpcs)}]");
                Check(_game.CurrentMap!.Actors!.GetNodeOrNull("Npc_flitch") == null, "Flitch still on the test map");
                Check(_game.CurrentMap.Actors.GetNodeOrNull("Npc_maymum") != null, "Maymum left the test map");
                _game.CloseScreen();
                _game.ChangeMap("test");
                Check(_game.CurrentMap!.Actors!.GetNodeOrNull("Npc_flitch") == null, "Flitch came back after a map change");
                _game.ChangeMap("moon");
                Check(_game.CurrentMap!.Actors!.GetNodeOrNull("Npc_flitch") != null, "the moon lost its Flitch");
            }
            finally { ResetGame(); }
        }

        /// <summary>A boss turning to face the player (Play with a direction its frames lack) keeps its combat idle.</summary>
        void FacingDoesNotThrow()
        {
            foreach (var id in new[] { "maymum", "flitch", "moon_pig" })
            {
                var c = MapCharacter.Create(DataCache.Character(id));
                AddChild(c);
                try
                {
                    foreach (var dir in new[] { Direction.Left, Direction.Up, Direction.Right, Direction.Down })
                        foreach (var walking in new[] { true, false })
                        {
                            c.Play(dir, walking);
                            Check(c.Sprite.Animation == "combat" && c.Sprite.IsPlaying(), $"{id} {dir} walking={walking}: {c.Sprite.Animation} playing {c.Sprite.IsPlaying()}");
                        }
                }
                finally { c.QueueFree(); }
            }
        }

        void DebugIgnoredInRelease()
        {
            DebugKeys.ForceDebugBuild = false;
            var (s, _) = Open(new LowRandom(), new[] { Townsman });
            PressDebug(s);
            Check(!s.DebugOpen && s.CurrentBox == s.Box("party"), "D in a release build opened the debug box");
        }

        void DebugWinRemovesNpc()
        {
            try
            {
                var townsman = StartTownsmanFight();
                var s = Combat;
                Check(s != null, "fight open");
                if (s == null) return;
                PressDebug(s);
                DebugCommand(s, "Win now");
                Check(Dialog?.Text == "You've done it!", $"win dialog: {Dialog?.Text} (screen {_game.CurrentScreen?.GetType().Name})");
                Check(_game.DefeatedNpcs.Contains(Game.NpcKey("mode7", townsman)), "townsman recorded as beaten");
                Check(DebugLog.Lines.Count > 0 && DebugLog.Lines[^1] == "Combat debug: Win now",
                    $"last log line: {(DebugLog.Lines.Count > 0 ? DebugLog.Lines[^1] : "(none)")}");
            }
            finally { ResetGame(); }
        }

        void DebugLoseIsGameOver()
        {
            try
            {
                StartTownsmanFight();
                var s = Combat;
                if (s == null) { Fail("fight open"); return; }
                PressDebug(s);
                DebugCommand(s, "Lose now");
                Check(_game.CurrentScreen is GameOverScreen, $"screen after Lose now: {_game.CurrentScreen?.GetType().Name}");
            }
            finally { ResetGame(); }
        }

        void DebugHealRevives()
        {
            var (s, b) = Open(new LowRandom(), new[] { Townsman }, (party, _) => { party[0].Hp = 0; party[1].Hp = 10; party[1].Mp = 0; });
            PressDebug(s);
            DebugCommand(s, "Heal party");
            Check(s.DebugOpen && s.Box("debugstats").BodyText.Split('\n')[0].StartsWith("Carl  HP 100/100"), "stats refreshed after Heal");
            s.Press("cancel");
            var party = s.Box("party");
            Check(party.Select(0), "Carl enabled again after Heal party");
            Check(s.HpBar(0).Value == b.Party[0].MaxHp && s.HpBar(1).Value == b.Party[1].MaxHp && s.SpBar(1).Value == b.Party[1].MaxMp,
                $"bars after Heal: {s.HpBar(0).Value} {s.HpBar(1).Value} {s.SpBar(1).Value}");
            Check(s.ViewOf(b.Party[0]).Sprite.Animation == "combat", $"revived Carl shows {s.ViewOf(b.Party[0]).Sprite.Animation}");
            Check(b.Outcome == BattleOutcome.Ongoing && _outcome == null, "Heal didn't end the fight");
        }

        void DebugKillAndHurt()
        {
            var (s, b) = Open(new LowRandom(), new[] { GhostData, GhostData, GhostData });
            var debug = s.Box("debug");
            PressDebug(s);
            DebugCommand(s, "Kill enemy");
            Check(debug.ItemLabels.Count == 3 && debug.ItemLabels.All(l => l == "File Ghost"), $"kill list {string.Join(",", debug.ItemLabels)}");
            s.Press("cancel");
            Check(s.DebugOpen && debug.ItemLabels.SequenceEqual(DebugCommands), "Z in the kill list goes back to the commands");
            DebugCommand(s, "Kill enemy");
            debug.Select(0); s.Press("accept");
            Check(b.Enemies[0].Hp == 0, $"ghost 0 Hp {b.Enemies[0].Hp}");
            Check(s.DebugOpen && debug.ItemLabels.SequenceEqual(DebugCommands), "back to the commands after a kill");
            Check(DebugLog.Lines[^1] == "Combat debug: Kill File Ghost", $"log {DebugLog.Lines[^1]}");
            DebugCommand(s, "Kill enemy");
            Check(debug.ItemLabels.Count == 2, $"kill list after one kill: {debug.ItemLabels.Count}");
            s.Press("cancel");
            DebugCommand(s, "Hurt enemy");
            debug.Select(0); s.Press("accept");
            Check(b.Enemies[1].Hp == 1 && b.Enemies[2].Hp > 1, $"hurt: {b.Enemies[1].Hp} {b.Enemies[2].Hp}");
            Check(b.Outcome == BattleOutcome.Ongoing && _outcome == null, "the fight goes on");
            DebugCommand(s, "Kill enemy"); s.Press("accept");
            DebugCommand(s, "Kill enemy"); s.Press("accept");
            Check(b.Outcome == BattleOutcome.Won && _outcome == BattleOutcome.Won, $"killing the last ghost wins: {b.Outcome} {_outcome}");
            Check(!s.DebugOpen && !s.InputEnabled, "debug box closed and input off after the win");
        }

        /// <summary>Z out of the debug menu rebuilds the popup it returns to: a killed enemy is no longer a target, and
        /// spells the heal made affordable are enabled.</summary>
        void DebugCloseRefreshesPopups()
        {
            var (s, b) = Open(new LowRandom(), new[] { GhostData, GhostData }, (party, _) => party[0].Mp = 0);
            s.Press("accept");                       // Carl: actions
            var actions = s.Box("actions");
            Check(!actions.Select(1), "Science disabled with 0 MP");
            actions.Select(0); s.Press("accept");    // Attack: targets
            var targets = s.Box("targets");
            targets.Select(0);
            PressDebug(s);
            DebugCommand(s, "Kill enemy");
            s.Box("debug").Select(0); s.Press("accept");   // the first ghost
            DebugCommand(s, "Heal party");
            s.Press("cancel");
            Check(s.CurrentBox == targets && b.Enemies[0].IsDead, $"back in targets: {s.CurrentBox?.Name}");
            Check(!targets.Select(0) && targets.SelectedIndex == 1, $"the dead ghost is still a target (selected {targets.SelectedIndex})");
            Check(s.PointerVisible, "pointer over the living ghost");
            s.Press("cancel");                       // back to actions
            Check(s.CurrentBox == actions && actions.Select(1), "Science enabled after Heal party");
        }
    }
}
