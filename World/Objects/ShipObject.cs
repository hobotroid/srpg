using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;

namespace Saganrpg.World.Objects
{
    /// <summary>The Ship of the Imagination standing outside, on the moon or the overworld. Position is the top-left of its
    /// 336x432 picture (<c>assets/objects/ship_outside.png</c>); the feet are on the bottom row and the door is at the base,
    /// front centre. <see cref="GameMap.Activate"/> removes it when the ship is somewhere else.</summary>
    public partial class ShipObject : MapObject
    {
        /// <summary>The place this object stands for.</summary>
        [Export] public ShipPlace Place { get; set; }

        /// <summary>The body: the hull down to the top of the door. The door (and the ramp below it) stays free.</summary>
        public static readonly Rect2I Body = new(112, 296, 112, 62);

        public override BlockerKind? Blocker => BlockerKind.Solid;
        public override RectI BlockerRect => Rect(Body);
    }
}
