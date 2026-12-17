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

        /// <summary>Master's boot state: Carl and Phil; Bomb and Nunchucks; Carl wields Nunchucks, Phil a Pistol.</summary>
        public static PartyState Boot()
        {
            var party = new PartyState();
            party.Members.Add(LoadCharacter("carl"));
            party.Members.Add(LoadCharacter("phillip lasko"));
            party.AddItem(ItemId("Bomb"));
            party.AddItem(ItemId("Nunchucks"));
            party.Equip("carl", LeftHand, ItemId("Nunchucks"));
            party.Equip("phillip lasko", LeftHand, ItemId("Pistol"));
            return party;
        }

        public void AddItem(int itemId, int count = 1) =>
            Inventory[itemId] = Inventory.GetValueOrDefault(itemId) + count;

        public void Equip(string characterId, string slot, int itemId)
        {
            if (!Equipment.TryGetValue(characterId, out var slots))
                Equipment[characterId] = slots = new Dictionary<string, int>();
            slots[slot] = itemId;
        }

        static CharacterData LoadCharacter(string id) => GD.Load<CharacterData>(DataPaths.Character(id));
        static int ItemId(string name) => GD.Load<ItemData>(DataPaths.Item(name)).Id;
    }
}
