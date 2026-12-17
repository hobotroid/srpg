#nullable enable
using System.Collections.Generic;
using Godot;
using Saganrpg.Core.Ui;
using Saganrpg.Data;
using Saganrpg.World;

namespace Saganrpg.Ui
{
    /// <summary>Master's EquipmentScreen: pick a member, then one of their slots, then an inventory item to put in
    /// it. The item stays in the inventory (as on master). Fixed: the slots shown are the selected member's
    /// (master always showed the first member's), and equipping writes to the chosen slot.</summary>
    public partial class EquipmentScreen : Screen
    {
        public static readonly Rect2I CharactersRect = new(10, 10, 620, 40);
        public static readonly Rect2I EquipRect = new(10, 60, 620, 150);
        public static readonly Rect2I InventoryRect = new(10, 220, 620, 250);
        public static readonly Color ItemTextColor = new("#888888");
        public const string NothingText = "Nothing";

        PartyState _party = null!;
        MenuBox _equip = null!;
        /// <summary>The member whose slots the equip box shows.</summary>
        CharacterData? _member;
        /// <summary>The slot picked in the equip box, waiting for an inventory item.</summary>
        string? _slot;
        readonly Dictionary<string, (Label Slot, Label Item)> _slotLabels = new();

        public CharacterData? Member => _member;

        /// <summary>"&lt;slot&gt;: &lt;item&gt;" as shown in the equip box ("" for an unknown slot).</summary>
        public string SlotText(string slot) =>
            _slotLabels.TryGetValue(slot, out var l) ? l.Slot.Text + l.Item.Text : "";

        public static EquipmentScreen Create(PartyState party)
        {
            var s = new EquipmentScreen { Name = "EquipmentScreen", _party = party };
            var chars = s.AddBox("characters", CharactersRect, MenuLayout.Horizontal);
            s._equip = s.AddBox("equip", EquipRect, MenuLayout.Columns, 2);
            var inv = s.AddBox("inventory", InventoryRect, MenuLayout.Columns, 3);

            foreach (var member in party.Members)
            {
                var m = member;
                chars.AddMenuText(m.FullName, () => s.MemberSelected(m), s.Close);
            }
            chars.DefaultCancel = s.Close;

            foreach (var slot in PartyState.EquipmentSlots)
            {
                var name = slot;
                s._equip.AddMenuItem(s.SlotItem(name), () => s.SlotSelected(name), () => s.SwitchBox("characters"));
            }
            s._equip.DefaultCancel = () => s.SwitchBox("characters");

            foreach (var (id, count) in party.Inventory)
            {
                var item = ItemCatalog.ById(id);
                if (item == null) { GD.PushWarning($"EquipmentScreen: inventory has unknown item id {id}"); continue; }
                inv.AddMenuText(ItemLabels.Inventory(item.Name, count), () => s.ItemSelected(item), () => s.SwitchBox("equip"));
            }
            // An empty inventory: X does nothing, Z goes back.
            inv.DefaultCancel = () => s.SwitchBox("equip");

            s._member = party.Members.Count > 0 ? party.Members[0] : null;
            s.RefreshSlots();
            s.SwitchBox("characters");
            return s;
        }

        /// <summary>"&lt;slot&gt;: " in white, then the item name in grey.</summary>
        Control SlotItem(string slot)
        {
            var slotLabel = SizedLabel(slot + ": ");
            var itemLabel = SizedLabel(NothingText);
            itemLabel.Position = new Vector2(slotLabel.Size.X, 0);
            itemLabel.AddThemeColorOverride("font_color", ItemTextColor);
            var row = new Control
            {
                Size = new Vector2(slotLabel.Size.X + itemLabel.Size.X, slotLabel.Size.Y),
                MouseFilter = MouseFilterEnum.Ignore,
            };
            row.AddChild(slotLabel);
            row.AddChild(itemLabel);
            _slotLabels[slot] = (slotLabel, itemLabel);
            return row;
        }

        static Label SizedLabel(string text)
        {
            var font = UiGraphics.UiFont;
            return new Label
            {
                Text = text,
                Size = new Vector2(Mathf.Ceil(font.GetStringSize(text, HorizontalAlignment.Left, -1, UiGraphics.UiFontSize).X),
                    Mathf.Ceil(font.GetHeight(UiGraphics.UiFontSize))),
            };
        }

        void RefreshSlots()
        {
            foreach (var slot in PartyState.EquipmentSlots) SetSlotText(slot);
        }

        void SetSlotText(string slot)
        {
            if (!_slotLabels.TryGetValue(slot, out var labels)) return;
            string text = NothingText;
            if (_member != null && _party.EquippedItem(_member.Id, slot) is { } id)
            {
                var item = ItemCatalog.ById(id);
                if (item != null) text = item.Name;
                else GD.PushWarning($"EquipmentScreen: {_member.Id}'s {slot} holds unknown item id {id}");
            }
            labels.Item.Text = text;
        }

        void MemberSelected(CharacterData member)
        {
            _member = member;
            RefreshSlots();
            SwitchBox("equip");
        }

        void SlotSelected(string slot)
        {
            _slot = slot;
            SwitchBox("inventory");
        }

        void ItemSelected(ItemData item)
        {
            if (_member == null || _slot == null) return;
            _party.Equip(_member.Id, _slot, item.Id);
            SetSlotText(_slot);
            SwitchBox("equip");
        }

        void Close()
        {
            if (Game.Instance?.CurrentScreen == this) Game.Instance.CloseScreen();
        }
    }
}
