#nullable enable
using System;
using System.Collections.Generic;
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.Ui;
using Saganrpg.World;

namespace Saganrpg.Ui
{
    /// <summary>Master's Screen + GameInputScreen: a full-screen layer of named <see cref="MenuBox"/>es, one of
    /// them current. Keys fire on release: arrows move in the current box, accept/cancel run its actions.
    /// Open and close screens through <see cref="Game.OpenScreen"/> / <see cref="Game.CloseScreen"/>.</summary>
    public abstract partial class Screen : Control
    {
        static readonly (string Action, Direction Dir)[] MoveActions =
        {
            ("move_up", Direction.Up), ("move_down", Direction.Down),
            ("move_left", Direction.Left), ("move_right", Direction.Right),
        };

        readonly Dictionary<string, MenuBox> _boxes = new();

        public MenuBox? CurrentBox { get; private set; }

        protected Screen()
        {
            MouseFilter = MouseFilterEnum.Ignore;
            SetAnchorsPreset(LayoutPreset.FullRect);
        }

        public MenuBox Box(string name) =>
            _boxes.TryGetValue(name, out var box) ? box : throw new KeyNotFoundException($"{GetType().Name} has no box '{name}'");

        protected MenuBox AddBox(string name, Rect2I rect, MenuLayout layout, int columns = 0)
        {
            var box = MenuBox.Create(rect, layout, columns);
            box.Name = name;
            _boxes[name] = box;
            AddChild(box);
            return box;
        }

        /// <summary>Makes <paramref name="name"/> the current box, selects its first enabled item and shows the
        /// pointer there only (and only if it has items).</summary>
        protected void SwitchBox(string name)
        {
            var box = Box(name);
            foreach (var b in _boxes.Values)
                if (b != box) b.SetCurrent(false);
            CurrentBox = box;
            box.SetCurrent(true);
        }

        /// <summary>Called by Game.OpenScreen once the screen is in the ScreenHost.</summary>
        public virtual void OnOpened() { }

        /// <summary>False while the screen ignores keys (e.g. combat playing a turn): <see cref="Press"/> does nothing.</summary>
        public bool InputEnabled { get; set; } = true;

        /// <summary>Lets a screen take a key before its current box does. True = handled (the box doesn't see it).</summary>
        protected virtual bool OnPress(StringName action) => false;

        /// <summary>Acts on a released key: move_*, accept or cancel. Anything else, or no current box, does nothing;
        /// so does every key while <see cref="InputEnabled"/> is false.</summary>
        public void Press(StringName action)
        {
            if (!InputEnabled) return;
            if (OnPress(action)) return;
            var box = CurrentBox;
            if (box == null) return;
            if (action == "accept") { box.Accept(); return; }
            if (action == "cancel") { box.Cancel(); return; }
            foreach (var (a, d) in MoveActions)
                if (action == a) { box.Move(d); return; }
        }

        /// <summary>debug_overlay reaches screens through <see cref="OnPress"/> only (combat's debug menu); boxes ignore it.</summary>
        static readonly StringName[] KeyActions = { "accept", "cancel", "move_up", "move_down", "move_left", "move_right", "debug_overlay" };

        /// <summary>Keys pressed while this screen was current: only their releases act, so a key held down
        /// before the screen opened does nothing when it comes up.</summary>
        readonly HashSet<StringName> _pressed = new();

        public override void _UnhandledInput(InputEvent e)
        {
            if (Game.Instance?.CurrentScreen != this || e.IsEcho()) return;
            foreach (var action in KeyActions)
            {
                if (e.IsActionPressed(action))
                {
                    _pressed.Add(action);
                    GetViewport()?.SetInputAsHandled();
                    return;
                }
                if (!e.IsActionReleased(action)) continue;
                GetViewport()?.SetInputAsHandled();
                if (!_pressed.Remove(action)) return;
                try { Press(action); }
                catch (Exception ex) { GD.PushError($"{GetType().Name} ({Name}): '{action}' threw: {ex}"); }
                return;
            }
        }
    }
}
