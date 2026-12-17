#nullable enable
using System.Collections.Generic;
using Godot;
using Saganrpg.Core.Ui;
using Saganrpg.Data;
using Saganrpg.World;

namespace Saganrpg.Ui
{
    /// <summary>Master's ShopScreen: the stock (icon + upper-case name) on the left, BUY / SELL / EXIT on the right.
    /// Buying and selling aren't implemented (as on master): BUY only lets you browse the stock.</summary>
    public partial class ShopScreen : Screen
    {
        public static readonly Rect2I ItemsRect = new(10, 10, 410, 440);
        public static readonly Rect2I TypeRect = new(390, 30, 100, 100);
        const int IconSize = UiGraphics.Tile48Size;

        public static ShopScreen Create(IReadOnlyList<ItemData> stock)
        {
            var s = new ShopScreen { Name = "ShopScreen" };
            var items = s.AddBox("items", ItemsRect, MenuLayout.Vertical);
            var type = s.AddBox("type", TypeRect, MenuLayout.Vertical);

            type.AddMenuText("BUY", () => s.SwitchBox("items"), s.Close);
            type.AddMenuText("SELL", null, s.Close);
            type.AddMenuText("EXIT", s.Close, s.Close);
            type.DefaultCancel = s.Close;

            // Master crashed on X and Z here: X does nothing, Z goes back to the type box.
            foreach (var item in stock)
                items.AddMenuItem(Row(item), null, () => s.SwitchBox("type"));
            items.DefaultCancel = () => s.SwitchBox("type");

            s.SwitchBox("type");
            return s;
        }

        /// <summary>A 48×48 icon (or an empty 48 px space) with the name centred vertically beside it.</summary>
        static Control Row(ItemData item)
        {
            var font = UiGraphics.UiFont;
            var text = item.Name.ToUpperInvariant();
            var textSize = new Vector2(Mathf.Ceil(font.GetStringSize(text, HorizontalAlignment.Left, -1, UiGraphics.UiFontSize).X),
                Mathf.Ceil(font.GetHeight(UiGraphics.UiFontSize)));
            var row = new Control { Size = new Vector2(IconSize + textSize.X, IconSize), MouseFilter = MouseFilterEnum.Ignore };
            if (item.IconSmall >= 0)
                row.AddChild(new TextureRect
                {
                    Texture = UiGraphics.Tile48(item.IconSmall),
                    Size = new Vector2(IconSize, IconSize),
                    MouseFilter = MouseFilterEnum.Ignore,
                });
            row.AddChild(new Label
            {
                Text = text,
                Position = new Vector2(IconSize, Mathf.Floor(IconSize / 2f - textSize.Y / 2)),
                Size = textSize,
            });
            return row;
        }

        void Close()
        {
            if (Game.Instance?.CurrentScreen == this) Game.Instance.CloseScreen();
        }
    }
}
