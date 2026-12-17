using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;

namespace Saganrpg.World.Objects
{
    /// <summary>A treasure box. Contents as in Tiled: "money random", "money 5", "item chip", ...</summary>
    public partial class BoxObject : MapObject
    {
        [Export] public string Contents { get; set; } = "";
        [Export] public int Quantity { get; set; } = 1;
        /// <summary>Collision box relative to the top-left (from the "boxman" character data).</summary>
        [Export] public Rect2I Collision { get; set; }

        public override BlockerKind? Blocker => BlockerKind.Box;
        public override RectI BlockerRect => Rect(Collision);
    }
}
