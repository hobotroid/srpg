#nullable enable
using System;
using System.Collections.Generic;
using Godot;
using Saganrpg.Core.Ui;
using Saganrpg.Data;
using Saganrpg.World;

namespace Saganrpg.Ui
{
    /// <summary>Master's CharacterScreen (P on the map): each member's portrait with HP/SP bars, and a menu of
    /// EQUIPMENT / SCIENCE / ITEM / EXIT that overlaps the characters box (as in 2012). Only EQUIPMENT leads
    /// anywhere: picking a character there opens the <see cref="EquipmentScreen"/>.</summary>
    public partial class CharacterScreen : Screen
    {
        public static readonly Rect2I CharactersRect = new(10, 10, 410, 440);
        public static readonly Rect2I MenuRect = new(390, 30, 200, 215);
        /// <summary>Drawn instead of a portrait when the character has none (master's red square).</summary>
        public const int NoPortraitSize = 125;
        public const int BarGap = 10, BarSpacing = 2;
        const int EquipmentIndex = 0;

        PartyState _party = null!;
        readonly List<UiBar> _hpBars = new(), _spBars = new();
        Color _hpColor = new("#ff0000"), _spColor = new("#0000ff");

        /// <summary>HP bar colour (master 0xff0000).</summary>
        [Export]
        public Color HpColor
        {
            get => _hpColor;
            set { _hpColor = value; foreach (var b in _hpBars) b.FillColor = value; }
        }

        /// <summary>SP bar colour. Master's 0x0000fff was a typo for blue.</summary>
        [Export]
        public Color SpColor
        {
            get => _spColor;
            set { _spColor = value; foreach (var b in _spBars) b.FillColor = value; }
        }

        public IReadOnlyList<UiBar> HpBars => _hpBars;
        public IReadOnlyList<UiBar> SpBars => _spBars;

        public static CharacterScreen Create(PartyState party)
        {
            var s = new CharacterScreen { Name = "CharacterScreen", _party = party };
            var chars = s.AddBox("characters", CharactersRect, MenuLayout.Vertical);
            var menu = s.AddBox("menu", MenuRect, MenuLayout.Vertical);

            foreach (var member in party.Members)
                chars.AddMenuItem(s.MemberItem(member), s.CharacterSelected, () => s.SwitchBox("menu"));
            chars.DefaultCancel = () => s.SwitchBox("menu");

            foreach (var label in new[] { "EQUIPMENT", "SCIENCE", "ITEM" })
                menu.AddMenuText(label, () => s.SwitchBox("characters"), s.Close);
            menu.AddMenuText("EXIT", s.Close, s.Close);
            menu.DefaultCancel = s.Close;

            s.SwitchBox("menu");
            return s;
        }

        /// <summary>The portrait (or a red square) with the HP bar to its right and the SP bar under it.</summary>
        Control MemberItem(CharacterData c)
        {
            var item = new Control { MouseFilter = MouseFilterEnum.Ignore };
            Vector2 portrait;
            if (c.PortraitIndex >= 0 && c.PortraitSize.X > 0 && c.PortraitSize.Y > 0)
            {
                portrait = c.PortraitSize;
                item.AddChild(new TextureRect
                {
                    Name = "Portrait",
                    Texture = UiGraphics.Tile48(c.PortraitIndex, c.PortraitSize),
                    Size = portrait,
                    MouseFilter = MouseFilterEnum.Ignore,
                });
            }
            else
            {
                portrait = new Vector2(NoPortraitSize, NoPortraitSize);
                item.AddChild(new ColorRect { Name = "Portrait", Color = new Color("#ff0000"), Size = portrait, MouseFilter = MouseFilterEnum.Ignore });
            }

            var hp = UiBar.Create(_hpColor, c.Hp, "hp");
            hp.SetValue(_party.Hp.GetValueOrDefault(c.Id, c.Hp), animate: false);
            hp.Position = new Vector2(portrait.X + BarGap, 0);
            var sp = UiBar.Create(_spColor, c.Mp, "sp");
            sp.SetValue(_party.Mp.GetValueOrDefault(c.Id, c.Mp), animate: false);
            sp.Position = new Vector2(portrait.X + BarGap, hp.Position.Y + FullHeight(hp) + BarSpacing);
            item.AddChild(hp);
            item.AddChild(sp);
            _hpBars.Add(hp);
            _spBars.Add(sp);

            item.Size = new Vector2(portrait.X + BarGap + UiBar.BarWidth, Math.Max(portrait.Y, sp.Position.Y + UiBar.BarHeight));
            return item;
        }

        /// <summary>Master's hpBar.height: the bar plus its label, which sits above the bar's top edge.</summary>
        static float FullHeight(UiBar bar)
        {
            var text = bar.GetNodeOrNull<Label>("Text");
            if (text == null) return UiBar.BarHeight;
            float top = Math.Min(0, text.Position.Y);
            float bottom = Math.Max(UiBar.BarHeight, text.Position.Y + UiGraphics.SmallFont.GetHeight(UiGraphics.SmallFontSize));
            return Mathf.Ceil(bottom - top);
        }

        /// <summary>X on a character: the equipment screen when the menu is on EQUIPMENT, otherwise nothing (master).</summary>
        void CharacterSelected()
        {
            if (Box("menu").SelectedIndex != EquipmentIndex) return;
            Game.Instance?.OpenScreen(EquipmentScreen.Create(_party)); // replaces this screen, input stays locked
        }

        void Close()
        {
            if (Game.Instance?.CurrentScreen == this) Game.Instance.CloseScreen();
        }
    }
}
