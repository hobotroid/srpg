#nullable enable
using System.Collections.Generic;

namespace Saganrpg.Core.World
{
    public enum BlockerKind { Solid, Portal, Movable, Npc, Airship, Box, Console, Pickup }

    public sealed class CollisionWorld
    {
        private readonly Dictionary<int, (RectI Rect, BlockerKind Kind, object? Tag)> _items = new();
        private int _nextHandle = 1;

        public int Add(RectI rect, BlockerKind kind, object? tag)
        {
            int handle = _nextHandle++;
            _items[handle] = (rect, kind, tag);
            return handle;
        }

        public void Move(int handle, RectI rect)
        {
            var item = _items[handle];
            _items[handle] = (rect, item.Kind, item.Tag);
        }

        public void Remove(int handle) => _items.Remove(handle);

        /// <summary>Every registered blocker.</summary>
        public IEnumerable<(int Handle, RectI Rect, BlockerKind Kind, object? Tag)> All()
        {
            foreach (var kv in _items)
                yield return (kv.Key, kv.Value.Rect, kv.Value.Kind, kv.Value.Tag);
        }

        public IEnumerable<(int Handle, RectI Rect, BlockerKind Kind, object? Tag)> Hits(RectI probe)
        {
            foreach (var kv in _items)
            {
                if (kv.Value.Rect.Intersects(probe))
                    yield return (kv.Key, kv.Value.Rect, kv.Value.Kind, kv.Value.Tag);
            }
        }
    }
}
