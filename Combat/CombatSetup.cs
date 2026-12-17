#nullable enable
using System.Collections.Generic;
using System.Linq;
using Saganrpg.Core.Combat;
using Saganrpg.Data;
using Saganrpg.World;

namespace Saganrpg.Combat
{
    /// <summary>Builds Core combat state from the game's data resources and writes the result back.
    /// Never changes a CharacterData or ItemData.</summary>
    public static class CombatSetup
    {
        const string FistsName = "Fists";

        public static Combatant FromMember(CharacterData c, PartyState party, int slot)
        {
            var weaponId = party.EquippedItem(c.Id, PartyState.LeftHand);
            var weapon = (weaponId is { } id ? ItemCatalog.ById(id) : null) ?? ItemCatalog.ByName(FistsName);
            return Build(c, Core.Combat.Side.Party, slot, weapon,
                party.Hp.GetValueOrDefault(c.Id, c.Hp), party.Mp.GetValueOrDefault(c.Id, c.Mp));
        }

        public static Combatant FromEnemy(CharacterData c, int slot) =>
            Build(c, Core.Combat.Side.Enemy, slot, ItemCatalog.ByName(FistsName), c.Hp, c.Mp);

        static Combatant Build(CharacterData c, Side side, int slot, ItemData? weapon, int hp, int mp) => new()
        {
            Id = c.Id,
            Name = string.IsNullOrEmpty(c.FullName) ? c.Id : c.FullName,
            Side = side,
            Slot = slot,
            MaxHp = c.Hp,
            MaxMp = c.Mp,
            Dex = c.Dex,
            Str = c.Str,
            Weapon = weapon == null ? null : Info(weapon),
            Spells = c.Spells.Select(s => new SpellInfo(s.Name, s.Effect, s.Amount, s.MpCost)).ToList(),
            Conditions = c.Conditions.Select(r => new ConditionInfo(r.Stat, r.Comparison, r.Value,
                r.Actions.Select(a => new ConditionActionInfo(a.Type, a.Value, a.Duration)).ToList())).ToList(),
            Hp = hp,
            Mp = mp,
        };

        public static ItemInfo Info(ItemData i) => new(i.Id, i.Name, i.Effect, i.Amount);

        public static IReadOnlyDictionary<int, ItemInfo> Items() => ItemCatalog.All.ToDictionary(i => i.Id, Info);

        /// <summary>The item resource of the combatant's weapon (for its swing frames); Fists if it has none.</summary>
        public static ItemData WeaponData(Combatant c) =>
            (c.Weapon != null ? ItemCatalog.ById(c.Weapon.Id) : null) ?? ItemCatalog.ByName(FistsName)!;

        /// <summary>Copies each party member's Hp and Mp back to the party state.</summary>
        public static void WriteBack(Battle b, PartyState party)
        {
            foreach (var m in b.Party)
            {
                party.Hp[m.Id] = m.Hp;
                party.Mp[m.Id] = m.Mp;
            }
        }
    }
}
