#nullable enable
using System.Collections.Generic;

namespace Saganrpg.Core.Combat
{
    public enum Side { Party, Enemy }

    public sealed record SpellInfo(string Name, string Effect, int Amount, int MpCost);

    /// <summary>A weapon is an ItemInfo too. Effect == "" means none.</summary>
    public sealed record ItemInfo(int Id, string Name, string Effect, int Amount);

    public sealed record ConditionActionInfo(string Type, string Value, int Duration);

    public sealed record ConditionInfo(string Stat, string Comparison, string Value, IReadOnlyList<ConditionActionInfo> Actions);

    /// <summary>One fighter's combat state. Never aliases CharacterData; Hp and Mp are copied in and written back.</summary>
    public sealed class Combatant
    {
        public string Id { get; init; } = "";
        public string Name { get; init; } = "";
        public Side Side { get; init; }
        public int Slot { get; init; }
        public int MaxHp { get; init; }
        public int MaxMp { get; init; }
        public int Dex { get; init; }
        public int Str { get; init; }
        public ItemInfo? Weapon { get; init; }
        public IReadOnlyList<SpellInfo> Spells { get; init; } = new List<SpellInfo>();
        public IReadOnlyList<ConditionInfo> Conditions { get; init; } = new List<ConditionInfo>();

        public int Hp { get; set; }
        public int Mp { get; set; }
        public int InvulnerableTurns { get; set; }
        public string Frame { get; set; } = "combat";
        public int FrameTurns { get; set; }
        /// <summary>Indices into Conditions that have already fired.</summary>
        public HashSet<int> FiredConditions { get; } = new HashSet<int>();

        public bool IsDead => Hp <= 0;
        public bool Invulnerable => InvulnerableTurns > 0;
    }
}
