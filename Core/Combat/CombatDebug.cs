#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;

namespace Saganrpg.Core.Combat
{
    /// <summary>The combat debug menu's commands: direct HP changes, then <see cref="Battle.Settle"/> so a wiped-out
    /// side ends the battle the same way a played turn would.</summary>
    public static class CombatDebug
    {
        public static void Win(Battle b)
        {
            foreach (var e in b.Enemies) e.Hp = 0;
            b.Settle();
        }

        public static void Lose(Battle b)
        {
            foreach (var m in b.Party) m.Hp = 0;
            b.Settle();
        }

        /// <summary>Full HP and MP for every member; dead ones come back.</summary>
        public static void HealParty(Battle b)
        {
            foreach (var m in b.Party)
            {
                m.Hp = m.MaxHp;
                m.Mp = m.MaxMp;
            }
        }

        public static void Kill(Battle b, Combatant enemy)
        {
            enemy.Hp = 0;
            b.Settle();
        }

        /// <summary>Leaves <paramref name="enemy"/> one hit from death.</summary>
        public static void Hurt(Combatant enemy) => enemy.Hp = 1;

        /// <summary>One line per fighter, party first, then enemies.</summary>
        public static IReadOnlyList<string> StatsLines(Battle b) =>
            b.Party.Concat(b.Enemies).Select(Line).ToList();

        static string Line(Combatant c)
        {
            var s = $"{c.Name}  HP {Math.Max(0, c.Hp)}/{c.MaxHp}  MP {c.Mp}/{c.MaxMp}  STR {c.Str}  DEX {c.Dex}";
            if (c.Invulnerable) s += $"  INV {c.InvulnerableTurns}";
            if (c.IsDead) s += "  DEAD";
            return s;
        }
    }
}
