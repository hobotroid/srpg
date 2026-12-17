#nullable enable
using System.Collections.Generic;

namespace Saganrpg.Core.World
{
    public sealed class DirectionalInput
    {
        private readonly List<Direction> _held = new();

        public void Press(Direction d)
        {
            _held.Remove(d);
            _held.Add(d);
        }

        public void Release(Direction d) => _held.Remove(d);

        public Direction? Current => _held.Count == 0 ? null : _held[_held.Count - 1];
    }
}
