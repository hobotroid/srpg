#nullable enable
using Godot;
using Saganrpg.Core;

namespace Saganrpg.World.Objects
{
    /// <summary>The galaxy pentagon in the bridge's floor. Its picture is <c>assets/objects/ship_floor_display.png</c> (5 frames of
    /// 144x144: frame 0 dark, frames 1-4 the lit loop, the galaxy twinkling). It is walkable (no blocker) and drawn under the party:
    /// the node sits <see cref="SortLift"/> px above the picture's top, so everyone standing on it sorts after it. The scene puts the
    /// node at the picture's top-left minus <see cref="SortLift"/>.</summary>
    public partial class FloorDisplay : MapObject, IShipLit
    {
        public const string TexturePath = "res://assets/objects/ship_floor_display.png";
        public const int FrameWidth = 144, FrameHeight = 144, FrameCount = 5;
        /// <summary>How far above the picture the node (and so its sort line) sits: a character's own height.</summary>
        public const int SortLift = 48;

        /// <summary>Showing the lit loop (the ship is powered) rather than the dark frame.</summary>
        public bool Lit { get; private set; }

        public override bool LiesFlat => true;

        AnimatedSprite2D? _sprite;

        static AtlasTexture Frame(int i) => new()
        {
            Atlas = GD.Load<Texture2D>(TexturePath),
            Region = new Rect2(i * FrameWidth, 0, FrameWidth, FrameHeight),
        };

        public override void _Ready()
        {
            var frames = new SpriteFrames();
            frames.RemoveAnimation("default");
            frames.AddAnimation("dark");
            frames.SetAnimationLoopMode("dark", SpriteFrames.LoopMode.None);
            frames.AddFrame("dark", Frame(0));
            frames.AddAnimation("lit");
            frames.SetAnimationLoopMode("lit", SpriteFrames.LoopMode.Linear);
            frames.SetAnimationSpeed("lit", 5f);
            for (int i = 1; i < FrameCount; i++) frames.AddFrame("lit", Frame(i));
            _sprite = new AnimatedSprite2D { Name = "Sprite", SpriteFrames = frames, Centered = false, Position = new Vector2(0, SortLift) };
            AddChild(_sprite);
            Refresh();
        }

        public void Refresh()
        {
            Lit = Game.Instance?.ShipPowered == true;
            _sprite?.Play(Lit ? "lit" : "dark");
        }
    }
}
