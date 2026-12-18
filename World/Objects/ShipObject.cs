using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;

namespace Saganrpg.World.Objects
{
    /// <summary>The Ship of the Imagination standing outside, on the moon or the overworld. Its picture is
    /// <c>assets/objects/ship_outside.png</c> (336x432; the feet are on the bottom row, the door at the base, front centre).
    /// The node's Position is the picture's x and the y of the BASE of the body (<see cref="BaseY"/> down the picture), so the
    /// ship y-sorts by its base: the party passes behind its stalk and in front of its door. The sprite is lifted to match.
    /// <see cref="GameMap.Activate"/> removes it when the ship is somewhere else.</summary>
    public partial class ShipObject : MapObject
    {
        /// <summary>The place this object stands for.</summary>
        [Export] public ShipPlace Place { get; set; }

        /// <summary>How far down the picture the body ends (the top of the door): the node's origin and sort line.</summary>
        public const int BaseY = 358;

        /// <summary>The body: the hull down to <see cref="BaseY"/>, relative to the node. The door (and the ramp below it) stays free.</summary>
        public static readonly Rect2I Body = new(112, 296 - BaseY, 112, BaseY - 296);

        /// <summary>The picture's top-left in map pixels.</summary>
        public Vector2I TopLeft => new(Mathf.RoundToInt(Position.X), Mathf.RoundToInt(Position.Y) - BaseY);

        public override bool HasOwnShadow => true;
        public override bool Crosses => true;

        public override BlockerKind? Blocker => BlockerKind.Solid;
        public override RectI BlockerRect => Rect(Body);
    }
}
