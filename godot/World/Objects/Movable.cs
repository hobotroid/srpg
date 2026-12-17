using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;

namespace Saganrpg.World.Objects
{
    /// <summary>A pushable object (the plane's drinks trolley).</summary>
    public partial class Movable : MapObject
    {
        /// <summary>Collision box relative to the top-left (from the character data of the same id).</summary>
        [Export] public Rect2I Collision { get; set; }

        public override BlockerKind? Blocker => BlockerKind.Movable;
        public override RectI BlockerRect => Rect(Collision);
    }
}
