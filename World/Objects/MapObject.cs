using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;

namespace Saganrpg.World.Objects
{
    /// <summary>A Tiled map object. Position is its top-left corner in map pixels (as master used @x/@y).</summary>
    public abstract partial class MapObject : Node2D
    {
        [Export] public Vector2I Size { get; set; }

        /// <summary>What kind of blocker this registers in the collision world; null = none.</summary>
        public virtual BlockerKind? Blocker => null;

        /// <summary>Drawn on the ground, so it doesn't stand up in the Mode 7 flight view.</summary>
        public virtual bool LiesFlat => false;

        /// <summary>Its picture already has a shadow, so the Mode 7 flight view draws none.</summary>
        public virtual bool HasOwnShadow => false;

        /// <summary>Stands as crossed cutouts in the crossed flight look, not as one that faces you.</summary>
        public virtual bool Crosses => false;

        /// <summary>Handle of this object's blocker in the active map's CollisionWorld; 0 = not registered.</summary>
        public int CollisionHandle { get; set; }

        /// <summary>The blocking rect in map pixels.</summary>
        public virtual RectI BlockerRect => Rect(Vector2I.Zero, Size);

        /// <summary>A rect at <paramref name="offset"/> from this object's top-left, in map pixels.</summary>
        protected RectI Rect(Vector2I offset, Vector2I size)
        {
            var p = new Vector2I(Mathf.RoundToInt(Position.X), Mathf.RoundToInt(Position.Y));
            return new RectI(p.X + offset.X, p.Y + offset.Y, size.X, size.Y);
        }

        protected RectI Rect(Rect2I local) => Rect(local.Position, local.Size);
    }
}
