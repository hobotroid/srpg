#nullable enable
using System;
using System.Globalization;

namespace Saganrpg.Core.Combat
{
    public sealed record AttackResult(bool Hit, int Damage, bool Blocked);

    /// <summary>Master's combat formulas (CharacterCombat.as, Spell.as, Utils.as).</summary>
    public static class CombatRules
    {
        public const int WeaponBonus = 10;

        /// <summary>
        /// Hit: Range(1,20) &lt; (dex+10) - (target.dex+10) + 10. Damage Range(str+10, 2*(str+10)) is rolled only on a hit.
        /// Damage in the result is the rolled value, even when HP clamps or the hit is blocked (then 0).
        /// </summary>
        public static AttackResult Attack(Combatant attacker, Combatant target, IRandom rng)
        {
            int hitCalc = (attacker.Dex + WeaponBonus) - (target.Dex + WeaponBonus) + 10;
            if (rng.Range(1, 20) >= hitCalc) return new AttackResult(false, 0, false);

            int power = attacker.Str + WeaponBonus;
            int damage = rng.Range(power, 2 * power);
            if (target.Invulnerable) return new AttackResult(true, 0, true);

            target.Hp = Math.Max(0, target.Hp - damage);
            return new AttackResult(true, damage, false);
        }

        /// <summary>Applies a spell or item effect. Change is the actual signed HP change.</summary>
        public static (int Change, bool Blocked) ApplyEffect(string effect, int amount, Combatant target)
        {
            int before = target.Hp;
            switch (effect)
            {
                case "damage":
                    if (target.Invulnerable) return (0, true);
                    target.Hp = Math.Max(0, target.Hp - amount);
                    break;
                case "full_heal":
                    target.Hp = target.MaxHp;
                    break;
                default:
                    return (0, false);
            }
            return (target.Hp - before, false);
        }

        public static bool CanCast(Combatant c, SpellInfo s) => c.Mp >= s.MpCost;

        /// <summary>Only the "hp" stat exists. A value ending in % is MaxHp * N / 100 (integer division).</summary>
        public static bool ConditionHolds(ConditionInfo rule, Combatant self)
        {
            if (rule.Stat != "hp") return false;

            int threshold;
            string v = rule.Value;
            if (v.EndsWith("%", StringComparison.Ordinal))
            {
                if (!int.TryParse(v.Substring(0, v.Length - 1), NumberStyles.Integer, CultureInfo.InvariantCulture, out int pct)) return false;
                threshold = self.MaxHp * pct / 100;
            }
            else if (!int.TryParse(v, NumberStyles.Integer, CultureInfo.InvariantCulture, out threshold))
            {
                return false;
            }

            return rule.Comparison switch
            {
                "lte" => self.Hp <= threshold,
                "gte" => self.Hp >= threshold,
                "lt" => self.Hp < threshold,
                "gt" => self.Hp > threshold,
                "eq" => self.Hp == threshold,
                "neq" => self.Hp != threshold,
                _ => false,
            };
        }

        /// <summary>An integer, or map.tileWidth / map.tileHeight, optionally followed by /N. Null when unparseable or N is 0.</summary>
        public static int? ParseOffset(string expr, int tileSize)
        {
            string[] parts = expr.Split('/');
            if (parts.Length > 2) return null;

            int value;
            string head = parts[0].Trim();
            if (head == "map.tileWidth" || head == "map.tileHeight") value = tileSize;
            else if (!int.TryParse(head, NumberStyles.Integer, CultureInfo.InvariantCulture, out value)) return null;

            if (parts.Length == 1) return value;
            if (!int.TryParse(parts[1].Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out int divisor) || divisor == 0) return null;
            return value / divisor;
        }
    }
}
