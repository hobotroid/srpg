#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.Ui;

namespace Saganrpg.Ui
{
    /// <summary>One of master's Screen boxes: a rounded blue rect holding static text and a menu, a clipped
    /// scrolling content area inset by 10 px, and an animated pointer beside the selected item. Selection
    /// rules come from <see cref="MenuNav"/>; layout follows master's addMenuText/addMenuItem.</summary>
    public partial class MenuBox : Control
    {
        public const int Inset = 10;
        public const int ItemPadding = 10;
        /// <summary>Gap under each static text before the menu (master's "textHeight + 20").</summary>
        public const int TextGap = 20;
        /// <summary>Menu texts are indented this much when the box has static text.</summary>
        public const int MenuTextIndent = 20;
        /// <summary>Pointer offset from the selected item's top-left (master: −width/1.25, −height/8). Like master,
        /// it is applied in box coordinates, without the content inset: the hand's fingertip (the tile's right
        /// edge) then ends just left of the item and the hand is centred on a text line. Adding the inset would
        /// put the fingertip 10 px into the text.</summary>
        public static readonly Vector2I PointerOffset = new(-38, -6);

        sealed class Item
        {
            public required Control Node;
            public string? Text;
            public Action? OnAccept, OnCancel;
            public bool Enabled;
            public Rect2 Rect;
        }

        static AtlasTexture[]? _pointerFrames;
        static AtlasTexture[] PointerFrames => _pointerFrames ??= UiGraphics.PointerFrames.Select(i => UiGraphics.Tile48(i)).ToArray();

        MenuLayout _layout;
        int _columns;
        MenuNav _nav = new(MenuLayout.Vertical);
        readonly List<Item> _items = new();
        readonly List<Label> _texts = new();
        /// <summary>Layout height of each static text, from font metrics. (A Label's own Size can't be trusted:
        /// out of the tree it is clamped to a minimum measured with the fallback font.)</summary>
        readonly List<float> _textHeights = new();
        StyleBoxFlat _style = null!;
        Control _content = null!, _scroll = null!;
        TextureRect _pointer = null!;
        bool _current;
        int _frame;
        double _frameTime;

        /// <summary>Runs on accept when the box has no (enabled) item to accept.</summary>
        public Action? DefaultAccept { get; set; }
        /// <summary>Runs on cancel when the selected item has no cancel action of its own.</summary>
        public Action? DefaultCancel { get; set; }

        /// <summary>The box's fill (master's addBox "color" option; default <see cref="UiGraphics.BoxColor"/>).</summary>
        public Color FillColor
        {
            get => _style.BgColor;
            set { _style.BgColor = value; QueueRedraw(); }
        }

        public MenuLayout Layout => _layout;
        public int Count => _items.Count;
        /// <summary>Selected item index (0 when the box is empty).</summary>
        public int SelectedIndex => _nav.Selected;
        public Vector2 ScrollOffset { get; private set; }
        public bool PointerVisible => _pointer.Visible;
        /// <summary>The pointer's top-left in box coordinates.</summary>
        public Vector2 PointerPosition => _pointer.Position;
        /// <summary>Size of the clipped content area (the box inset by 10 on every side).</summary>
        public Vector2 ContentSize => _content.Size;

        /// <summary>Text of each menu item: the label of a menu text, or the first Label found depth-first
        /// inside a non-text item ("" if it has none).</summary>
        public IReadOnlyList<string> ItemLabels => _items.Select(i => i.Text ?? FirstLabel(i.Node)?.Text ?? "").ToList();

        /// <summary>The static texts, joined with newlines.</summary>
        public string BodyText => string.Join("\n", _texts.Select(t => t.Text));

        /// <summary>The selected item's rect relative to the visible content area (Rect2() when empty).</summary>
        public Rect2 SelectedItemRectInView =>
            _items.Count == 0 ? new Rect2() : new Rect2(_items[_nav.Selected].Rect.Position - ScrollOffset, _items[_nav.Selected].Rect.Size);

        /// <summary>Item <paramref name="index"/>'s rect in (unscrolled) content coordinates.</summary>
        public Rect2 ItemRect(int index) => _items[index].Rect;

        /// <summary>The item's control (a Label for menu texts).</summary>
        public Control ItemControl(int index) => _items[index].Node;

        public static MenuBox Create(Rect2I rect, MenuLayout layout, int columns = 0)
        {
            var box = new MenuBox();
            box.Build(rect, layout, columns);
            return box;
        }

        void Build(Rect2I rect, MenuLayout layout, int columns)
        {
            _layout = layout;
            _columns = columns;
            _nav = new MenuNav(layout, columns);
            MouseFilter = MouseFilterEnum.Ignore;
            Position = rect.Position;
            Size = rect.Size;
            _style = new StyleBoxFlat { BgColor = UiGraphics.BoxColor, AntiAliasing = false };
            _style.SetCornerRadiusAll(10);

            _content = new Control
            {
                Name = "Content",
                Position = new Vector2(Inset, Inset),
                Size = new Vector2(Math.Max(0, rect.Size.X - 2 * Inset), Math.Max(0, rect.Size.Y - 2 * Inset)),
                ClipContents = true,
                MouseFilter = MouseFilterEnum.Ignore,
            };
            AddChild(_content);
            _scroll = new Control { Name = "Scroll", MouseFilter = MouseFilterEnum.Ignore };
            _content.AddChild(_scroll);
            _pointer = new TextureRect
            {
                Name = "Pointer",
                Texture = PointerFrames[0],
                Size = new Vector2(UiGraphics.Tile48Size, UiGraphics.Tile48Size),
                MouseFilter = MouseFilterEnum.Ignore,
                Visible = false,
            };
            AddChild(_pointer);
        }

        public override void _Ready() => FitLabels();

        /// <summary>A Control's Size is clamped up to its minimum, and a Label out of the tree measures that
        /// minimum with the fallback font. Once in the tree (theme font), reapply the metric sizes.</summary>
        void FitLabels()
        {
            for (int i = 0; i < _texts.Count; i++) _texts[i].Size = new Vector2(_content.Size.X, _textHeights[i]);
            foreach (var item in _items)
                if (item.Text != null) item.Node.Size = item.Rect.Size;
        }

        public override void _Draw() => DrawStyleBox(_style, new Rect2(Vector2.Zero, Size));

        public override void _Process(double delta)
        {
            if (!_pointer.Visible) return;
            _frameTime += delta;
            if (_frameTime < UiGraphics.PointerFrameSeconds) return;
            _frameTime -= UiGraphics.PointerFrameSeconds;
            if (_frameTime > UiGraphics.PointerFrameSeconds) _frameTime = 0; // after a stall, don't spin
            _frame = (_frame + 1) % PointerFrames.Length;
            _pointer.Texture = PointerFrames[_frame];
        }

        /// <summary>Static text, autowrapped to the content width. Master didn't wrap.</summary>
        public void AddText(string text)
        {
            float y = TextBlockHeight();
            float w = _content.Size.X;
            var size = UiGraphics.UiFont.GetMultilineStringSize(text, HorizontalAlignment.Left, w, UiGraphics.UiFontSize,
                -1, TextServer.LineBreakFlag.Mandatory | TextServer.LineBreakFlag.WordBound | TextServer.LineBreakFlag.Adaptive);
            var label = new Label
            {
                Text = text,
                AutowrapMode = TextServer.AutowrapMode.WordSmart,
                Position = new Vector2(0, y),
                Size = new Vector2(w, Mathf.Ceil(size.Y)),
            };
            _texts.Add(label);
            _textHeights.Add(Mathf.Ceil(size.Y));
            _scroll.AddChild(label);
            label.Size = new Vector2(w, Mathf.Ceil(size.Y)); // now the theme font sets the minimum (see FitLabels)
        }

        public void AddMenuText(string label, Action? onAccept = null, Action? onCancel = null, bool enabled = true)
        {
            var font = UiGraphics.UiFont;
            var size = new Vector2(Mathf.Ceil(font.GetStringSize(label, HorizontalAlignment.Left, -1, UiGraphics.UiFontSize).X),
                Mathf.Ceil(font.GetHeight(UiGraphics.UiFontSize)));
            var node = new Label { Text = label, Size = size };
            if (!enabled) node.Modulate = new Color(1, 1, 1, 0.5f);
            AddItem(new Item { Node = node, Text = label, OnAccept = onAccept, OnCancel = onCancel, Enabled = enabled }, size);
        }

        /// <summary>A non-text menu item. Give it its size before adding it: layout reads
        /// max(Size, combined minimum size) now. In the free layout it keeps its own Position.</summary>
        public void AddMenuItem(Control item, Action? onAccept = null, Action? onCancel = null, bool enabled = true)
        {
            if (!enabled) item.Modulate = new Color(1, 1, 1, 0.5f);
            AddItem(new Item { Node = item, OnAccept = onAccept, OnCancel = onCancel, Enabled = enabled },
                item.Size.Max(item.GetCombinedMinimumSize()));
        }

        /// <summary>Renames text item <paramref name="index"/> (made by <see cref="AddMenuText"/>), keeping its place.</summary>
        public void SetItemText(int index, string text)
        {
            var item = _items[index];
            item.Text = text;
            if (item.Node is Label label) label.Text = text;
        }

        /// <summary>Enables or disables item <paramref name="index"/> (disabled: half alpha, skipped by moves). If the
        /// selected item becomes disabled, the first enabled one is selected.</summary>
        public void SetEnabled(int index, bool enabled)
        {
            var item = _items[index];
            item.Enabled = enabled;
            item.Node.Modulate = enabled ? Colors.White : new Color(1, 1, 1, 0.5f);
            ItemsChanged();
        }

        void AddItem(Item item, Vector2 size)
        {
            var node = item.Node;
            int k = _items.Count;
            Item? prev = k > 0 ? _items[k - 1] : null;
            Vector2 pos;
            switch (_layout)
            {
                case MenuLayout.Vertical:
                    if (item.Text != null)
                        pos = new Vector2(_texts.Count > 0 ? MenuTextIndent : 0, prev == null ? TextBlockHeight() : prev.Rect.End.Y);
                    else
                        pos = new Vector2(0, prev == null ? TextBlockHeight() : prev.Rect.End.Y + ItemPadding);
                    break;
                case MenuLayout.Horizontal:
                    pos = new Vector2(prev == null ? 0 : prev.Rect.End.X + ItemPadding, 0);
                    break;
                case MenuLayout.Columns:
                    int n = Math.Max(1, _columns);
                    pos = new Vector2(Mathf.Floor((k % n) * _content.Size.X / n), (k / n) * size.Y);
                    break;
                default: // Free
                    pos = node.Position;
                    break;
            }
            node.Position = pos;
            item.Rect = new Rect2(pos, size);
            _items.Add(item);
            _scroll.AddChild(node);
            if (item.Text != null) node.Size = size; // see FitLabels
            ItemsChanged();
        }

        float TextBlockHeight()
        {
            float y = 0;
            foreach (var h in _textHeights) y += h + TextGap;
            return y;
        }

        /// <summary>Removes every item and text; selection and scroll go back to the top.</summary>
        public void Clear()
        {
            foreach (var i in _items) Discard(i.Node);
            foreach (var t in _texts) Discard(t);
            _items.Clear();
            _texts.Clear();
            _textHeights.Clear();
            ScrollOffset = Vector2.Zero;
            ItemsChanged();
        }

        static void Discard(Node n)
        {
            n.GetParent()?.RemoveChild(n);
            n.QueueFree();
        }

        void ItemsChanged()
        {
            _nav.SetItems(_items.Select(i => i.Enabled).ToList());
            if (_items.Count > 0 && !_items[_nav.Selected].Enabled) _nav.SelectFirstEnabled();
            UpdateView();
        }

        /// <summary>Selects item <paramref name="index"/>. False (and no change) if it is out of range or disabled.</summary>
        public bool Select(int index)
        {
            if (index < 0 || index >= _items.Count || !_items[index].Enabled) return false;
            _nav.Step(index - _nav.Selected);
            UpdateView();
            return true;
        }

        /// <summary>Moves the selection by the box's layout (see MenuNav.Move). False if nothing moved.</summary>
        public bool Move(Direction d)
        {
            if (!_nav.Move(d)) return false;
            UpdateView();
            return true;
        }

        /// <summary>Runs the selected item's accept action; the default accept if there's no enabled item.</summary>
        public void Accept()
        {
            var item = SelectedEnabled();
            if (item != null) item.OnAccept?.Invoke();
            else DefaultAccept?.Invoke();
        }

        /// <summary>Runs the selected item's cancel action, or the default cancel if it has none.</summary>
        public void Cancel()
        {
            var item = SelectedEnabled();
            if (item?.OnCancel != null) item.OnCancel();
            else DefaultCancel?.Invoke();
        }

        Item? SelectedEnabled() =>
            _items.Count > 0 && _items[_nav.Selected].Enabled ? _items[_nav.Selected] : null;

        /// <summary>Called by Screen.SwitchBox: the current box selects its first enabled item and shows the pointer.</summary>
        internal void SetCurrent(bool current)
        {
            _current = current;
            if (current)
            {
                _nav.SelectFirstEnabled();
                _frame = 0;
                _frameTime = 0;
                _pointer.Texture = PointerFrames[0];
            }
            UpdateView();
        }

        void UpdateView()
        {
            if (_items.Count > 0 && _layout != MenuLayout.Free)
            {
                // the least scroll that shows the whole selected item (master's up-scroll could leave it hidden)
                var r = _items[_nav.Selected].Rect;
                float view = _content.Size.Y, y = ScrollOffset.Y;
                if (r.End.Y > y + view) y = r.End.Y - view;
                if (r.Position.Y < y) y = r.Position.Y;
                if (_nav.Selected == 0) y = 0; // back on the first item: show the box's static text above it too
                ScrollOffset = new Vector2(0, Math.Max(0, y));
            }
            _scroll.Position = -ScrollOffset;

            _pointer.Visible = _current && _items.Count > 0;
            if (_items.Count > 0)
            {
                var r = _items[_nav.Selected].Rect;
                _pointer.Position = new Vector2(r.Position.X + PointerOffset.X, r.Position.Y - ScrollOffset.Y + PointerOffset.Y);
            }
        }

        /// <summary>The first Label at or under <paramref name="n"/>, depth-first.</summary>
        static Label? FirstLabel(Node n)
        {
            if (n is Label l) return l;
            foreach (var c in n.GetChildren())
                if (FirstLabel(c) is { } found) return found;
            return null;
        }
    }
}
