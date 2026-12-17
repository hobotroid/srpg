#nullable enable
using System.Collections.Generic;
using System.Linq;
using Saganrpg.Core.Combat;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class BattleTests
    {
        private static readonly SpellInfo FullHeal = new("Full Heal", "full_heal", 0, 0);
        private static readonly ItemInfo Bomb = new(1, "Bomb", "damage", 50);
        private static readonly ItemInfo Nunchucks = new(2, "Nunchucks", "", 0);
        private static readonly IReadOnlyDictionary<int, ItemInfo> Items =
            new Dictionary<int, ItemInfo> { [1] = Bomb, [2] = Nunchucks };

        private static Combatant Member(string name, int slot, int hp = 100, int mp = 10, params SpellInfo[] spells) => new()
        {
            Id = name, Name = name, Side = Side.Party, Slot = slot, MaxHp = 100, Hp = hp, MaxMp = 10, Mp = mp, Dex = 10, Str = 8,
            Spells = spells,
        };

        private static Combatant Ghost(int slot = 0, int hp = 200) => new()
        {
            Id = "ghost", Name = "File Ghost", Side = Side.Enemy, Slot = slot, MaxHp = 200, Hp = hp, Dex = 10, Str = 8,
            Spells = new[] { FullHeal },
            Conditions = new[]
            {
                new ConditionInfo("hp", "lte", "20%", new[]
                {
                    new ConditionActionInfo("change_state", "invulnerable", 2),
                    new ConditionActionInfo("change_frame", "invulnerable", 2),
                    new ConditionActionInfo("cast_spell", "full heal", 0),
                }),
            },
        };

        private static Battle MakeBattle(Combatant[] party, Combatant[] enemies, IRandom rng, IDictionary<int, int>? inv = null)
            => new(party, enemies, inv ?? new Dictionary<int, int>(), Items, rng);

        private static List<T> Of<T>(IEnumerable<TurnEvent> events) where T : TurnEvent => events.OfType<T>().ToList();

        // Rolls: hit (1 < 10) then damage 20.
        private const int Hit = 1, Miss = 20, Dmg = 20;

        [Fact]
        public void EnemiesTargetRandomLivingMember()
        {
            var carl = Member("Carl", 0, hp: 0); var phil = Member("Phil", 1); var ghost = Ghost();
            var rng = new ScriptedRandom(0);
            var b = MakeBattle(new[] { carl, phil }, new[] { ghost }, rng);
            b.BeginTurn();
            Assert.Equal(phil, ((AttackAction)b.PlannedFor(ghost)!).Target);
            rng.AssertDone();

            var carl2 = Member("Carl", 0); var phil2 = Member("Phil", 1);
            var rng2 = new ScriptedRandom(1);
            var b2 = MakeBattle(new[] { carl2, phil2 }, new[] { Ghost() }, rng2);
            b2.BeginTurn();
            Assert.Equal(phil2, ((AttackAction)b2.PlannedFor(b2.Enemies[0])!).Target);
            rng2.AssertDone();
        }

        [Fact]
        public void AllPlanned_CountsLivingOnly()
        {
            var carl = Member("Carl", 0, hp: 0); var phil = Member("Phil", 1); var ghost = Ghost();
            var rng = new ScriptedRandom(0);
            var b = MakeBattle(new[] { carl, phil }, new[] { ghost }, rng);
            b.BeginTurn();
            Assert.False(b.AllPlanned);
            Assert.Equal(new[] { phil }, b.Choosers);
            b.Plan(new PassAction(phil));
            Assert.True(b.AllPlanned);
            rng.AssertDone();
        }

        [Fact]
        public void Plan_ReplacesEarlierPlan()
        {
            var carl = Member("Carl", 0); var ghost = Ghost();
            var rng = new ScriptedRandom(0);
            var b = MakeBattle(new[] { carl }, new[] { ghost }, rng);
            b.BeginTurn();
            b.Plan(new PassAction(carl));
            var attack = new AttackAction(carl, ghost);
            b.Plan(attack);
            Assert.Same(attack, b.PlannedFor(carl));
            rng.AssertDone();
        }

        [Fact]
        public void ShuffleOrder_IsMastersRandomizeArray()
        {
            var carl = Member("Carl", 0); var phil = Member("Phil", 1); var ghost = Ghost();
            var rng = new ScriptedRandom(0, 2, 0, 0, Hit, Dmg, Hit, Dmg, Hit, Dmg);
            var b = MakeBattle(new[] { carl, phil }, new[] { ghost }, rng);
            b.BeginTurn();
            b.Plan(new AttackAction(carl, ghost));
            b.Plan(new AttackAction(phil, ghost));
            var ev = b.ExecuteTurn();
            Assert.Equal(new[] { phil, ghost, carl }, Of<ActionStarted>(ev).Select(e => e.Source));
            rng.AssertDone();
        }

        [Fact]
        public void AttackEvents_InOrder()
        {
            var carl = Member("Carl", 0); var ghost = Ghost();
            var rng = new ScriptedRandom(0, 1, 0, Hit, Dmg, Hit, Dmg);
            var b = MakeBattle(new[] { carl }, new[] { ghost }, rng);
            b.BeginTurn();
            b.Plan(new AttackAction(carl, ghost));
            var ev = b.ExecuteTurn();
            Assert.IsType<ActionStarted>(ev[0]);
            var res = Assert.IsType<AttackResolved>(ev[1]);
            Assert.Equal(new AttackResult(true, Dmg, false), res.Result);
            Assert.IsType<ActionFinished>(ev[2]);
            Assert.Equal(180, ghost.Hp);
            rng.AssertDone();
        }

        [Fact]
        public void AttackWithKill_DiedBeforeActionFinished()
        {
            var carl = Member("Carl", 0); var ghost = Ghost(hp: 10);
            var rng = new ScriptedRandom(0, 1, 0, Hit, Dmg);
            var b = MakeBattle(new[] { carl }, new[] { ghost }, rng);
            b.BeginTurn();
            b.Plan(new AttackAction(carl, ghost));
            var ev = b.ExecuteTurn();
            Assert.Collection(ev,
                e => Assert.IsType<ActionStarted>(e),
                e => Assert.IsType<AttackResolved>(e),
                e => Assert.Equal(new Died(ghost), e),
                e => Assert.IsType<ActionFinished>(e));
            Assert.Equal(BattleOutcome.Won, b.Outcome);
            rng.AssertDone();
        }

        [Fact]
        public void DeadSource_Skips()
        {
            var carl = Member("Carl", 0, hp: 5); var phil = Member("Phil", 1); var ghost = Ghost();
            var rng = new ScriptedRandom(0, 0, 0, 0, Hit, Dmg);
            var b = MakeBattle(new[] { carl, phil }, new[] { ghost }, rng);
            b.BeginTurn();
            b.Plan(new AttackAction(carl, ghost));
            b.Plan(new PassAction(phil));
            var ev = b.ExecuteTurn();
            Assert.Equal(4, ev.Count);
            Assert.Equal(new Died(carl), ev[2]);
            Assert.Equal(200, ghost.Hp);
            rng.AssertDone();
        }

        [Fact]
        public void DeadTarget_RetargetsFirstLivingOnSameSide()
        {
            var carl = Member("Carl", 0); var phil = Member("Phil", 1);
            var ga = Ghost(0, hp: 10); var gb = Ghost(1);
            var rng = new ScriptedRandom(0, 0, 2, 2, 0, 0, Hit, Dmg, Hit, Dmg, Hit, Dmg);
            var b = MakeBattle(new[] { carl, phil }, new[] { ga, gb }, rng);
            b.BeginTurn();
            b.Plan(new AttackAction(carl, ga));
            b.Plan(new AttackAction(phil, ga));
            var ev = b.ExecuteTurn();
            var resolved = Of<AttackResolved>(ev);
            Assert.Equal(new[] { ga, gb, carl }, resolved.Select(r => r.Target));
            Assert.Equal(180, gb.Hp);
            rng.AssertDone();
        }

        [Fact]
        public void NoLivingTarget_Skips()
        {
            var carl = Member("Carl", 0, hp: 5); var phil = Member("Phil", 1, hp: 0);
            var ga = Ghost(0); var gb = Ghost(1);
            var rng = new ScriptedRandom(0, 0, 0, 0, 0, Hit, Dmg);
            var b = MakeBattle(new[] { carl, phil }, new[] { ga, gb }, rng);
            b.BeginTurn();
            b.Plan(new PassAction(carl));
            var ev = b.ExecuteTurn();
            Assert.Equal(4, ev.Count);
            Assert.Single(Of<ActionStarted>(ev));
            rng.AssertDone();
        }

        [Fact]
        public void Pass_EmitsNothing()
        {
            var carl = Member("Carl", 0); var phil = Member("Phil", 1); var ghost = Ghost();
            var rng = new ScriptedRandom(0, 0, 0, 0, Miss);
            var b = MakeBattle(new[] { carl, phil }, new[] { ghost }, rng);
            b.BeginTurn();
            b.Plan(new PassAction(carl));
            b.Plan(new PassAction(phil));
            var ev = b.ExecuteTurn();
            Assert.All(Of<ActionStarted>(ev), e => Assert.Same(ghost, e.Source));
            Assert.Equal(3, ev.Count);
            rng.AssertDone();
        }

        [Fact]
        public void TwoKills_TwoDiedEvents()
        {
            var carl = Member("Carl", 0); var phil = Member("Phil", 1);
            var ga = Ghost(0, hp: 10); var gb = Ghost(1, hp: 10);
            var rng = new ScriptedRandom(0, 0, 2, 2, 0, 0, Hit, Dmg, Hit, Dmg);
            var b = MakeBattle(new[] { carl, phil }, new[] { ga, gb }, rng);
            b.BeginTurn();
            b.Plan(new AttackAction(carl, ga));
            b.Plan(new AttackAction(phil, gb));
            var ev = b.ExecuteTurn();
            Assert.Equal(new[] { ga, gb }, Of<Died>(ev).Select(d => d.Who));
            Assert.Equal(BattleOutcome.Won, b.Outcome);
            rng.AssertDone();
        }

        [Fact]
        public void EnemiesAllDie_PartyActionsAfterSkip()
        {
            var millions = new SpellInfo("Millions", "damage", 9999, 0);
            var carl = Member("Carl", 0, 100, 10, millions); var phil = Member("Phil", 1); var ghost = Ghost();
            var rng = new ScriptedRandom(0, 1, 1, 0);
            var b = MakeBattle(new[] { carl, phil }, new[] { ghost }, rng);
            b.BeginTurn();
            b.Plan(new SpellAction(carl, millions, ghost));
            b.Plan(new AttackAction(phil, ghost));
            var ev = b.ExecuteTurn();
            Assert.Collection(ev,
                e => Assert.IsType<ActionStarted>(e),
                e => Assert.IsType<EffectResolved>(e),
                e => Assert.Equal(new Died(ghost), e),
                e => Assert.IsType<ActionFinished>(e));
            Assert.Equal(BattleOutcome.Won, b.Outcome);
            rng.AssertDone();
        }

        [Fact]
        public void Lost_WhenAllPartyDead()
        {
            var carl = Member("Carl", 0, hp: 5); var ghost = Ghost();
            var rng = new ScriptedRandom(0, 0, 0, Hit, Dmg);
            var b = MakeBattle(new[] { carl }, new[] { ghost }, rng);
            b.BeginTurn();
            b.Plan(new PassAction(carl));
            b.ExecuteTurn();
            Assert.Equal(BattleOutcome.Lost, b.Outcome);
            rng.AssertDone();
        }

        [Fact]
        public void Execute_ThrowsWhenNotAllPlanned()
        {
            var carl = Member("Carl", 0); var ghost = Ghost();
            var rng = new ScriptedRandom(0);
            var b = MakeBattle(new[] { carl }, new[] { ghost }, rng);
            b.BeginTurn();
            Assert.Throws<System.InvalidOperationException>(() => b.ExecuteTurn());
            rng.AssertDone();
        }

        [Fact]
        public void Execute_ThrowsAfterOutcome()
        {
            var carl = Member("Carl", 0, hp: 5); var ghost = Ghost();
            var rng = new ScriptedRandom(0, 0, 0, Hit, Dmg);
            var b = MakeBattle(new[] { carl }, new[] { ghost }, rng);
            b.BeginTurn();
            b.Plan(new PassAction(carl));
            b.ExecuteTurn();
            Assert.Throws<System.InvalidOperationException>(() => b.ExecuteTurn());
            rng.AssertDone();
        }

        [Fact]
        public void Events_CarryHpAfterEachHit()
        {
            var carl = Member("Carl", 0); var g0 = Ghost(0); var g1 = Ghost(1); var g2 = Ghost(2);
            // each ghost targets Carl; shuffle keeps g0, g1, g2, Carl; three hits for 20, 25, 30
            var rng = new ScriptedRandom(0, 0, 0, 0, 0, 0, 0, Hit, 20, Hit, 25, Hit, 30);
            var b = MakeBattle(new[] { carl }, new[] { g0, g1, g2 }, rng);
            b.BeginTurn();
            b.Plan(new PassAction(carl));
            var hits = Of<AttackResolved>(b.ExecuteTurn());
            Assert.Equal(new[] { 80, 55, 25 }, hits.Select(h => h.TargetHp));
            Assert.Equal(25, carl.Hp);
            rng.AssertDone();
        }

        [Fact]
        public void Spell_PaysMp()
        {
            var zap = new SpellInfo("Zap", "damage", 5, 4);
            var carl = Member("Carl", 0, 100, 10, zap); var ghost = Ghost();
            var rng = new ScriptedRandom(0, 1, 0, Miss);
            var b = MakeBattle(new[] { carl }, new[] { ghost }, rng);
            b.BeginTurn();
            b.Plan(new SpellAction(carl, zap, ghost));
            var ev = b.ExecuteTurn();
            Assert.Equal(6, carl.Mp);
            Assert.Equal(new EffectResolved(carl, ghost, "Zap", -5, false, TargetHp: 195, SourceMp: 6), Of<EffectResolved>(ev).Single());
            Assert.Equal(195, ghost.Hp);
            rng.AssertDone();
        }

        [Fact]
        public void Spell_SkippedWhenUnaffordableAtExecution()
        {
            var zap = new SpellInfo("Zap", "damage", 5, 4);
            var carl = Member("Carl", 0, 100, 10, zap); var ghost = Ghost();
            var rng = new ScriptedRandom(0, 1, 0, Miss);
            var b = MakeBattle(new[] { carl }, new[] { ghost }, rng);
            b.BeginTurn();
            b.Plan(new SpellAction(carl, zap, ghost));
            carl.Mp = 1;
            var ev = b.ExecuteTurn();
            Assert.DoesNotContain(Of<ActionStarted>(ev), e => e.Source == carl);
            Assert.Equal(1, carl.Mp);
            Assert.Equal(200, ghost.Hp);
            rng.AssertDone();
        }

        [Fact]
        public void UsableItems_ExcludeNoEffectAndPlanned()
        {
            var carl = Member("Carl", 0); var ghost = Ghost();
            var rng = new ScriptedRandom();
            var inv = new Dictionary<int, int> { [1] = 1, [2] = 1 };
            var b = MakeBattle(new[] { carl }, new[] { ghost }, rng, inv);
            Assert.Equal(new[] { (Bomb, 1) }, b.UsableItems());
            b.Plan(new ItemAction(carl, Bomb, ghost));
            Assert.Empty(b.UsableItems());
            rng.AssertDone();
        }

        [Fact]
        public void UsableItems_ReplanningIgnoresOwnPlan()
        {
            var carl = Member("Carl", 0); var phil = Member("Phil", 1); var ghost = Ghost();
            var inv = new Dictionary<int, int> { [1] = 1 };
            var b = MakeBattle(new[] { carl, phil }, new[] { ghost }, new ScriptedRandom(), inv);
            b.Plan(new ItemAction(carl, Bomb, ghost));
            Assert.Equal(new[] { (Bomb, 1) }, b.UsableItems(replanning: carl));
            Assert.Empty(b.UsableItems(replanning: phil));
            Assert.Empty(b.UsableItems());
        }

        [Fact]
        public void Item_ConsumedOnUse()
        {
            var carl = Member("Carl", 0); var ghost = Ghost();
            var rng = new ScriptedRandom(0, 1, 0, Miss);
            var inv = new Dictionary<int, int> { [1] = 1 };
            var b = MakeBattle(new[] { carl }, new[] { ghost }, rng, inv);
            b.BeginTurn();
            b.Plan(new ItemAction(carl, Bomb, ghost));
            var ev = b.ExecuteTurn();
            Assert.Empty(inv);
            Assert.Equal(new EffectResolved(carl, ghost, "Bomb", -50, false, TargetHp: 150, SourceMp: 10), Of<EffectResolved>(ev).Single());
            Assert.Equal(150, ghost.Hp);
            rng.AssertDone();
        }

        [Fact]
        public void Item_NotConsumedWhenSourceDiesFirst()
        {
            var carl = Member("Carl", 0, hp: 5); var ghost = Ghost();
            var rng = new ScriptedRandom(0, 0, 0, Hit, Dmg);
            var inv = new Dictionary<int, int> { [1] = 1 };
            var b = MakeBattle(new[] { carl }, new[] { ghost }, rng, inv);
            b.BeginTurn();
            b.Plan(new ItemAction(carl, Bomb, ghost));
            b.ExecuteTurn();
            Assert.Equal(1, inv[1]);
            Assert.Equal(200, ghost.Hp);
            rng.AssertDone();
        }

        [Fact]
        public void Condition_FiresOnceAtEndOfTurn()
        {
            var carl = Member("Carl", 0); var ghost = Ghost(hp: 40);
            var rng = new ScriptedRandom(0, 0, 0, Miss);
            var b = MakeBattle(new[] { carl }, new[] { ghost }, rng);
            b.BeginTurn();
            b.Plan(new PassAction(carl));
            var ev = b.ExecuteTurn();
            var tail = ev.Skip(ev.Count - 3).ToList();
            Assert.Equal(new ConditionFired(ghost, ghost.Conditions[0]), tail[0]);
            Assert.Equal(new FrameChanged(ghost, "invulnerable"), tail[1]);
            Assert.Equal(new EffectResolved(ghost, ghost, "Full Heal", 160, false, TargetHp: 200, SourceMp: 0), tail[2]);
            Assert.Equal(200, ghost.Hp);
            Assert.Equal(2, ghost.InvulnerableTurns);
            rng.AssertDone();
        }

        [Fact]
        public void Invulnerable_LastsTwoTurns()
        {
            var carl = Member("Carl", 0); var ghost = Ghost(hp: 40);
            var rng = new ScriptedRandom(
                0, 0, 0, Miss,                  // turn 1: carl passes, ghost misses, rule fires
                0, 1, 0, Hit, Dmg, Miss,        // turn 2: carl's hit is blocked
                0, 1, 0, Hit, Dmg, Miss,        // turn 3: blocked, then invulnerability ends
                0, 1, 0, Hit, Dmg, Miss,        // turn 4: hit lands
                0, 0, 0, Miss);                 // turn 5: rule must not fire again
            var b = MakeBattle(new[] { carl }, new[] { ghost }, rng);

            b.BeginTurn(); b.Plan(new PassAction(carl)); b.ExecuteTurn();

            var turn2 = PlayAttack(b, carl, ghost);
            Assert.True(Of<AttackResolved>(turn2).Single(r => r.Source == carl).Result.Blocked);
            Assert.Empty(Of<FrameChanged>(turn2));

            var turn3 = PlayAttack(b, carl, ghost);
            Assert.True(Of<AttackResolved>(turn3).Single(r => r.Source == carl).Result.Blocked);
            Assert.Equal(new FrameChanged(ghost, "combat"), Of<FrameChanged>(turn3).Single());
            Assert.Equal("combat", ghost.Frame);

            var turn4 = PlayAttack(b, carl, ghost);
            Assert.False(Of<AttackResolved>(turn4).Single(r => r.Source == carl).Result.Blocked);
            Assert.Equal(180, ghost.Hp);

            ghost.Hp = 30;
            b.BeginTurn(); b.Plan(new PassAction(carl));
            var turn5 = b.ExecuteTurn();
            Assert.Empty(Of<ConditionFired>(turn5));
            Assert.Equal(0, ghost.InvulnerableTurns);
            rng.AssertDone();
        }

        private static IReadOnlyList<TurnEvent> PlayAttack(Battle b, Combatant carl, Combatant ghost)
        {
            b.BeginTurn();
            b.Plan(new AttackAction(carl, ghost));
            return b.ExecuteTurn();
        }
    }
}
