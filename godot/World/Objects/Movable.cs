using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;

namespace Saganrpg.World.Objects
{
    /// <summary>A pushable object (the plane's drinks trolley).</summary>
    public partial class Movable : MapObject
    {
        /// <summary>Ticks a push takes to slide the object one map tile.</summary>
        public const int SlideTicks = 8;

        /// <summary>Collision box relative to the top-left (from the character data of the same id).</summary>
        [Export] public Rect2I Collision { get; set; }

        public override BlockerKind? Blocker => BlockerKind.Movable;
        public override RectI BlockerRect => Rect(Collision);

        Vector2 _from, _to;
        int _tick;

        /// <summary>True while sliding after a push.</summary>
        public bool IsMoving => _tick > 0;

        /// <summary>Start sliding by <paramref name="delta"/> over <see cref="SlideTicks"/> ticks; ignored while
        /// already moving (master's startMove only acted on a "static" object).</summary>
        public void StartMove(Vector2I delta)
        {
            if (IsMoving) return;
            _from = Position;
            _to = Position + delta;
            _tick = 1;
        }

        /// <summary>Advance the slide one tick and move the blocker along with it.</summary>
        public void TickMove(CollisionWorld world)
        {
            if (!IsMoving) return;
            Position = _from + (_to - _from) * _tick / SlideTicks;
            _tick = _tick == SlideTicks ? 0 : _tick + 1;
            if (CollisionHandle != 0) world.Move(CollisionHandle, BlockerRect);
        }
    }
}
