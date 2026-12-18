#nullable enable
using System.Collections.Generic;
using Godot;
using Saganrpg.Data;

namespace Saganrpg.World
{
    /// <summary>The player's party: members (leader first), equipment, inventory and gift cards.</summary>
    public class PartyState
    {
        public const string LeftHand = "L. Hand";

        public Godot.Collections.Array<CharacterData> Members { get; } = new();
        /// <summary>Character id -> slot name -> item id.</summary>
        public Dictionary<string, Dictionary<string, int>> Equipment { get; } = new();
        /// <summary>Item id -> count.</summary>
        public Dictionary<int, int> Inventory { get; } = new();
        public int GiftCards { get; set; }
        /// <summary>Master's Character.slots order.</summary>
        public static readonly string[] EquipmentSlots = { "L. Hand", "R. Hand", "Arms", "Torso", "Legs", "Head", "Neck" };
        /// <summary>Character id -> current HP / MP.</summary>
        public Dictionary<string, int> Hp { get; } = new();
        public Dictionary<string, int> Mp { get; } = new();

        /// <summary>Master's boot state: Carl and Phil; Bomb and Nunchucks; Carl wields Nunchucks, Phil a Pistol.</summary>
        public static PartyState Boot()
        {
            var party = new PartyState();
            party.AddMember(LoadCharacter("carl"));
            party.AddMember(LoadCharacter("phillip lasko"));
            party.AddItem(ItemId("Bomb"));
            party.AddItem(ItemId("Nunchucks"));
            party.Equip("carl", LeftHand, ItemId("Nunchucks"));
            party.Equip("phillip lasko", LeftHand, ItemId("Pistol"));
            return party;
        }

        public void AddMember(CharacterData c)
        {
            Members.Add(c);
            Hp[c.Id] = c.Hp;
            Mp[c.Id] = c.Mp;
        }

        /// <summary>Full HP and MP for every member, the dead included (resting at the airship).</summary>
        public void RestoreAll()
        {
            foreach (var m in Members)
            {
                Hp[m.Id] = m.Hp;
                Mp[m.Id] = m.Mp;
            }
        }

        public int? EquippedItem(string characterId, string slot) =>
            Equipment.TryGetValue(characterId, out var slots) && slots.TryGetValue(slot, out var id) ? id : null;

        public void AddItem(int itemId, int count = 1) =>
            Inventory[itemId] = Inventory.GetValueOrDefault(itemId) + count;

        /// <summary>Takes up to <paramref name="count"/> of an item; false (and nothing taken) if fewer are held.
        /// A count that reaches 0 drops the key.</summary>
        public bool RemoveItem(int itemId, int count = 1)
        {
            int held = Inventory.GetValueOrDefault(itemId);
            if (count < 0 || held < count) return false;
            if (held == count) Inventory.Remove(itemId); else Inventory[itemId] = held - count;
            return true;
        }

        public void Equip(string characterId, string slot, int itemId)
        {
            if (!Equipment.TryGetValue(characterId, out var slots))
                Equipment[characterId] = slots = new Dictionary<string, int>();
            slots[slot] = itemId;
        }

        static CharacterData LoadCharacter(string id) => DataCache.Character(id);
        static int ItemId(string name) =>
            ItemCatalog.ByName(name)?.Id ?? throw new System.InvalidOperationException($"no item named '{name}'");
    }
}
