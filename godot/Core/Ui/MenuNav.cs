#nullable enable
using System;
using System.Collections.Generic;

namespace Saganrpg.Core.Ui
{
    public enum MenuLayout { Vertical, Horizontal, Columns, Free }

    public sealed class MenuNav
    {
        private readonly MenuLayout _layout;
        private readonly int _columns;
        private bool[] _enabled = Array.Empty<bool>();

        public MenuNav(MenuLayout layout, int columns = 0)
        {
            _layout = layout;
            _columns = columns;
        }

        public int Count => _enabled.Length;
        public int Selected { get; private set; }

        public void SetItems(IReadOnlyList<bool> enabled)
        {
            _enabled = new bool[enabled.Count];
            for (int i = 0; i < enabled.Count; i++) _enabled[i] = enabled[i];
            if (Selected >= _enabled.Length) Selected = Math.Max(0, _enabled.Length - 1);
        }

        private bool AnyEnabled()
        {
            foreach (var e in _enabled) if (e) return true;
            return false;
        }

        public bool SelectFirstEnabled()
        {
            for (int i = 0; i < _enabled.Length; i++)
            {
                if (_enabled[i]) { Selected = i; return true; }
            }
            return false;
        }

        public bool Move(Direction d)
        {
            int offset;
            switch (_layout)
            {
                case MenuLayout.Vertical:
                    if (d == Direction.Up) offset = -1;
                    else if (d == Direction.Down) offset = 1;
                    else return false;
                    break;
                case MenuLayout.Horizontal:
                    if (d == Direction.Left) offset = -1;
                    else if (d == Direction.Right) offset = 1;
                    else return false;
                    break;
                case MenuLayout.Columns:
                    int c = Math.Max(1, _columns);
                    offset = d switch
                    {
                        Direction.Up => -c,
                        Direction.Down => c,
                        Direction.Left => -1,
                        _ => 1,
                    };
                    break;
                default: // Free
                    offset = (d == Direction.Left || d == Direction.Up) ? -1 : 1;
                    break;
            }
            return Step(offset);
        }

        public bool Step(int offset)
        {
            if (_enabled.Length == 0 || !AnyEnabled()) return false;
            int count = _enabled.Length;
            int n = Selected + offset;
            if (n > count - 1) n = offset - 1;
            else if (n < 0) n = count + offset;
            n = Math.Clamp(n, 0, count - 1);
            int dir = offset < 0 ? -1 : 1;
            while (!_enabled[n])
            {
                n += dir;
                if (n >= count) n = 0;
                else if (n < 0) n = count - 1;
            }
            Selected = n;
            return true;
        }
    }
}
