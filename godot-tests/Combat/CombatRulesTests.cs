using System;
using System.Collections.Generic;
using Saganrpg.Core.Combat;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class CombatRulesTests
    {
        private static Combatant Make(int hp = 100, int maxHp = 100, int dex = 10, int str = 8, int mp = 0,
            IReadOnlyList<ConditionInfo> conditions = null)
        {
            return new Combatant
            {
                Id = "c",
                Name = "C",
                Side = Side.Party,
                Slot = 0,
                MaxHp = maxHp,
                MaxMp = mp,
                Hp = hp,
                Mp = mp,
                Dex = dex,
                Str = str,
                Weapon = null,
                Spells = new List<SpellInfo>(),
                Conditions = conditions ?? new List<ConditionInfo>(),
            };
        }

        private static ConditionInfo Cond(string stat, string cmp, string value) =>
            new ConditionInfo(stat, cmp, value, new List<ConditionActionInfo>());

        [Fact]
        public void MasterRandom_RoundsLikeFlash()
        {
            var values = new Queue<double>(new[] { 0.0, 0.026, 0.027, 0.999 });
            var rng = new MasterRandom(() => values.Dequeue());
            Assert.Equal(1, rng.Range(1, 20));
            Assert.Equal(1, rng.Range(1, 20));
            Assert.Equal(2, rng.Range(1, 20));
            Assert.Equal(20, rng.Range(1, 20));
            Assert.Equal(2, new MasterRandom(() => 0.999).Index(3));
        }

        [Fact]
        public void Attack_HitsBelowHitCalc()
        {
            var a = Make(); var t = Make();
            var r = CombatRules.Attack(a, t, new ScriptedRandom(9, 25));
            Assert.Equal(new AttackResult(true, 25, false), r);
            Assert.Equal(75, t.Hp);
        }

        [Fact]
        public void Attack_MissesAtHitCalc()
        {
            var a = Make(); var t = Make();
            var rng = new ScriptedRandom(10);
            Assert.Equal(new AttackResult(false, 0, false), CombatRules.Attack(a, t, rng));
            rng.AssertDone();
            Assert.Equal(100, t.Hp);
        }

        [Fact]
        public void Attack_DexAgainstDex40Misses()
        {
            var a = Make(dex: 10); var t = Make(dex: 40);
            Assert.False(CombatRules.Attack(a, t, new ScriptedRandom(1)).Hit);
        }

        [Fact]
        public void Attack_DamageRangeUsesStrPlusBonus()
        {
            var rng = new ScriptedRandom(1, 20);
            CombatRules.Attack(Make(str: 8), Make(), rng);
            Assert.Equal(18, rng.LastLow);
            Assert.Equal(36, rng.LastHigh);
        }

        [Fact]
        public void Attack_InvulnerableBlocks()
        {
            var t = Make();
            t.InvulnerableTurns = 2;
            var r = CombatRules.Attack(Make(), t, new ScriptedRandom(1, 30));
            Assert.Equal(new AttackResult(true, 0, true), r);
            Assert.Equal(100, t.Hp);
        }

        [Fact]
        public void Attack_ClampsAtZero()
        {
            var t = Make(hp: 5);
            CombatRules.Attack(Make(), t, new ScriptedRandom(1, 30));
            Assert.Equal(0, t.Hp);
            Assert.True(t.IsDead);
        }

        [Fact]
        public void Effect_Damage500()
        {
            var t = Make(hp: 100);
            var (change, blocked) = CombatRules.ApplyEffect("damage", 500, t);
            Assert.Equal(0, t.Hp);
            Assert.Equal(-100, change);
            Assert.False(blocked);
        }

        [Fact]
        public void Effect_FullHeal()
        {
            var t = Make(hp: 40, maxHp: 200);
            var (change, blocked) = CombatRules.ApplyEffect("full_heal", 0, t);
            Assert.Equal(200, t.Hp);
            Assert.Equal(160, change);
            Assert.False(blocked);
        }

        [Fact]
        public void Effect_DamageBlockedWhileInvulnerable()
        {
            var t = Make(hp: 100);
            t.InvulnerableTurns = 1;
            var (change, blocked) = CombatRules.ApplyEffect("damage", 50, t);
            Assert.Equal(100, t.Hp);
            Assert.Equal(0, change);
            Assert.True(blocked);
        }

        [Fact]
        public void Effect_Unknown_NoChange()
        {
            var t = Make(hp: 100);
            var (change, blocked) = CombatRules.ApplyEffect("explode", 50, t);
            Assert.Equal(100, t.Hp);
            Assert.Equal(0, change);
            Assert.False(blocked);
        }

        [Fact]
        public void Condition_HpLte20Percent()
        {
            var rule = Cond("hp", "lte", "20%");
            Assert.True(CombatRules.ConditionHolds(rule, Make(hp: 40, maxHp: 200)));
            Assert.False(CombatRules.ConditionHolds(rule, Make(hp: 41, maxHp: 200)));
        }

        [Fact]
        public void Condition_Comparisons()
        {
            var c = Make(hp: 50);
            Assert.True(CombatRules.ConditionHolds(Cond("hp", "lte", "50"), c));
            Assert.True(CombatRules.ConditionHolds(Cond("hp", "gte", "50"), c));
            Assert.False(CombatRules.ConditionHolds(Cond("hp", "lt", "50"), c));
            Assert.False(CombatRules.ConditionHolds(Cond("hp", "gt", "50"), c));
            Assert.True(CombatRules.ConditionHolds(Cond("hp", "eq", "50"), c));
            Assert.False(CombatRules.ConditionHolds(Cond("hp", "neq", "50"), c));
            Assert.True(CombatRules.ConditionHolds(Cond("hp", "lt", "51"), c));
            Assert.True(CombatRules.ConditionHolds(Cond("hp", "gt", "49"), c));
            Assert.True(CombatRules.ConditionHolds(Cond("hp", "neq", "49"), c));
        }

        [Fact]
        public void Condition_UnknownStatOrComparison_False()
        {
            var c = Make(hp: 50);
            Assert.False(CombatRules.ConditionHolds(Cond("mp", "lte", "50"), c));
            Assert.False(CombatRules.ConditionHolds(Cond("hp", "near", "50"), c));
        }

        [Fact]
        public void Condition_PercentUsesIntegerMath()
        {
            var rule = Cond("hp", "lte", "20%");
            Assert.True(CombatRules.ConditionHolds(rule, Make(hp: 19, maxHp: 99)));
            Assert.False(CombatRules.ConditionHolds(rule, Make(hp: 20, maxHp: 99)));
        }

        [Fact]
        public void CanCast_NeedsMp()
        {
            var s = new SpellInfo("Zap", "damage", 10, 10);
            Assert.True(CombatRules.CanCast(Make(mp: 10), s));
            var c = Make(mp: 10);
            c.Mp = 9;
            Assert.False(CombatRules.CanCast(c, s));
        }

        [Theory]
        [InlineData("0", 0)]
        [InlineData("7", 7)]
        [InlineData("-3", -3)]
        [InlineData("map.tileWidth/4", 12)]
        [InlineData("map.tileHeight/2", 24)]
        [InlineData("map.tileWidth", 48)]
        public void ParseOffset_Valid(string expr, int expected)
        {
            Assert.Equal(expected, CombatRules.ParseOffset(expr, 48));
        }

        [Theory]
        [InlineData("x/0")]
        [InlineData("nonsense")]
        public void ParseOffset_Invalid(string expr)
        {
            Assert.Null(CombatRules.ParseOffset(expr, 48));
        }
    }
}
