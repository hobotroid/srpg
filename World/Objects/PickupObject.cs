#nullable enable
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;

namespace Saganrpg.World.Objects
{
    /// <summary>A one-off thing lying on the ground: the hidden ATOMIC ENERGY DISC on the moon. Shows
    /// <c>assets/objects/atomic_disc.png</c> (7 frames of 48x48: a still one, then the glint). Walk into it and press accept to take it;
    /// <c>UiDirector</c> then records <see cref="Game.PickupKey"/> in <see cref="Game.TakenPickups"/> and the map drops it.
    /// Position is the top-left of its 48x48 picture.</summary>
    public partial class PickupObject : MapObject
    {
        public const string TexturePath = "res://assets/objects/atomic_disc.png";
        public const int FrameSize = 48, FrameCount = 7;
        /// <summary>The picture rests on frame 0 for this many glint-frame lengths, then plays frames 1-6.</summary>
        const int RestFrames = 14;
        const float Fps = 8f;

        public override BlockerKind? Blocker => BlockerKind.Pickup;

        /// <summary>One frame of the disc sheet.</summary>
        public static AtlasTexture Frame(int i) => new()
        {
            Atlas = GD.Load<Texture2D>(TexturePath),
            Region = new Rect2(i * FrameSize, 0, FrameSize, FrameSize),
        };

        public override void _Ready()
        {
            var frames = new SpriteFrames();
            frames.RemoveAnimation("default");
            frames.AddAnimation("glint");
            frames.SetAnimationLoopMode("glint", SpriteFrames.LoopMode.Linear);
            frames.SetAnimationSpeed("glint", Fps);
            frames.AddFrame("glint", Frame(0), RestFrames);
            for (int i = 1; i < FrameCount; i++) frames.AddFrame("glint", Frame(i));
            var sprite = new AnimatedSprite2D { Name = "Sprite", SpriteFrames = frames, Centered = false };
            AddChild(sprite);
            sprite.Play("glint");
        }
    }
}
