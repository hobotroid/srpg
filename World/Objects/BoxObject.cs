using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;
using Saganrpg.Ui;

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

        /// <summary>48-px tileset.png tiles of the box sprite.</summary>
        public const int ClosedTile = 56, OpenTile = 57;

        /// <summary>Looted (master's DEAD_BOX). Persisted in Game.OpenedBoxes; restored by GameMap.Activate.</summary>
        public bool Opened { get; private set; }

        /// <summary>Marks the box looted and shows the open sprite. It still blocks.</summary>
        public void SetOpened()
        {
            Opened = true;
            var sprite = GetNodeOrNull<Sprite2D>("Sprite");
            // A new texture: the imported boxes share one AtlasTexture sub-resource, so editing its region would open them all.
            if (sprite != null) sprite.Texture = UiGraphics.Tile48(OpenTile);
        }
    }
}
