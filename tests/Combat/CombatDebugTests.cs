#nullable enable
using System.Collections.Generic;
using Saganrpg.Core.Combat;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class CombatDebugTests
    {
        private static Combatant Member(string name, int slot, int hp = 100, int mp = 10) => new()
        {
            Id = name, Name = name, Side = Side.Party, Slot = slot, MaxHp = 100, Hp = hp, MaxMp = 10, Mp = mp, Dex = 10, Str = 8,
        };

        private static Combatant Ghost(int slot = 0, int hp = 200) => new()
        {
            Id = "ghost", Name = "File Ghost", Side = Side.Enemy, Slot = slot, MaxHp = 200, Hp = hp, Dex = 10, Str = 8,
        };

        private static Battle MakeBattle(Combatant[] party, Combatant[] enemies)
            => new(party, enemies, new Dictionary<int, int>(), new Dictionary<int, ItemInfo>(), new ScriptedRandom());

        [Fact]
        public void WinEndsWon()
        {
            var b = MakeBattle(new[] { Member("Carl", 0) }, new[] { Ghost(0), Ghost(1) });
            CombatDebug.Win(b);
            Assert.All(b.Enemies, e => Assert.Equal(0, e.Hp));
            Assert.Equal(BattleOutcome.Won, b.Outcome);
        }

        [Fact]
        public void LoseEndsLost()
        {
            var b = MakeBattle(new[] { Member("Carl", 0), Member("Phil", 1) }, new[] { Ghost() });
            CombatDebug.Lose(b);
            Assert.All(b.Party, m => Assert.Equal(0, m.Hp));
            Assert.Equal(BattleOutcome.Lost, b.Outcome);
        }

        [Fact]
        public void KillLastEnemyWins()
        {
            var g0 = Ghost(0); var g1 = Ghost(1);
            var b = MakeBattle(new[] { Member("Carl", 0) }, new[] { g0, g1 });
            CombatDebug.Kill(b, g0);
            Assert.Equal(0, g0.Hp);
            Assert.Equal(BattleOutcome.Ongoing, b.Outcome);
            CombatDebug.Kill(b, g1);
            Assert.Equal(BattleOutcome.Won, b.Outcome);
        }

        [Fact]
        public void HealRevivesAndRefills()
        {
            var carl = Member("Carl", 0, hp: 0, mp: 0); var phil = Member("Phil", 1, hp: 40, mp: 3);
            var b = MakeBattle(new[] { carl, phil }, new[] { Ghost() });
            CombatDebug.HealParty(b);
            Assert.Equal(100, carl.Hp); Assert.Equal(10, carl.Mp); Assert.False(carl.IsDead);
            Assert.Equal(100, phil.Hp); Assert.Equal(10, phil.Mp);
            Assert.Contains(carl, b.Choosers);
            Assert.Equal(BattleOutcome.Ongoing, b.Outcome);
        }

        [Fact]
        public void HurtLeavesOne()
        {
            var g = Ghost();
            var b = MakeBattle(new[] { Member("Carl", 0) }, new[] { g });
            CombatDebug.Hurt(g);
            Assert.Equal(1, g.Hp);
            Assert.Equal(BattleOutcome.Ongoing, b.Outcome);
        }

        [Fact]
        public void StatsLinesFormat()
        {
            var inv = Ghost(0); inv.InvulnerableTurns = 2;
            var dead = Ghost(1, hp: -5);
            var b = MakeBattle(new[] { Member("Carl", 0, hp: 80) }, new[] { inv, dead });
            Assert.Equal(new[]
            {
                "Carl  HP 80/100  MP 10/10  STR 8  DEX 10",
                "File Ghost  HP 200/200  MP 0/0  STR 8  DEX 10  INV 2",
                "File Ghost  HP 0/200  MP 0/0  STR 8  DEX 10  DEAD",
            }, CombatDebug.StatsLines(b));
        }
    }
}
