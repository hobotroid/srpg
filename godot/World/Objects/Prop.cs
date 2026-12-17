using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;

namespace Saganrpg.World.Objects
{
    /// <summary>A decorative tile object (seats, galley, clouds, ...), optionally solid.</summary>
    public partial class Prop : MapObject
    {
        [Export] public bool Collidable { get; set; }
        /// <summary>Collision box relative to the top-left.</summary>
        [Export] public Rect2I Collision { get; set; }

        public override BlockerKind? Blocker => Collidable ? BlockerKind.Solid : null;
        public override RectI BlockerRect => Rect(Collision);
    }
}
