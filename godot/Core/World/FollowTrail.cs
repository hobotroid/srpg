#nullable enable
using System.Collections.Generic;

namespace Saganrpg.Core.World
{
    public sealed class FollowTrail
    {
        private const int MaxHistory = 1024;

        private readonly int _spacing;
        private readonly List<(int X, int Y, Direction Facing, bool Moving)> _trail = new();
        private bool _leaderMoving;

        public FollowTrail(int spacingTicks = 8)
        {
            _spacing = spacingTicks;
            Reset(0, 0, Direction.Down);
        }

        /// <summary>Call every tick; only ticks with moving == true extend the trail.</summary>
        public void Record(int x, int y, Direction facing, bool moving)
        {
            _leaderMoving = moving;
            if (!moving) return;
            _trail.Add((x, y, facing, true));
            if (_trail.Count > MaxHistory) _trail.RemoveAt(0);
        }

        public (int X, int Y, Direction Facing, bool Moving) Follower(int index)
        {
            int i = _trail.Count - 1 - (index + 1) * _spacing;
            if (i < 0) i = 0;
            var s = _trail[i];
            return (s.X, s.Y, s.Facing, s.Moving && _leaderMoving);
        }

        public void Reset(int x, int y, Direction facing)
        {
            _trail.Clear();
            _trail.Add((x, y, facing, false));
            _leaderMoving = false;
        }
    }
}
