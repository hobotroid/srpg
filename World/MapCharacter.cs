#nullable enable
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;
using Saganrpg.Data;

namespace Saganrpg.World
{
    /// <summary>A character on the map. Position is its top-left corner in map pixels (master's x/y).</summary>
    public partial class MapCharacter : Node2D
    {
        public const string ScenePath = "res://World/MapCharacter.tscn";

        public CharacterData Data { get; set; } = null!;
        public Direction Facing { get; set; } = Direction.Down;
        public bool Moving { get; private set; }
        /// <summary>This character's own blocker in <see cref="World"/>; 0 = none (followers, NPCs whose
        /// NpcSpawn already blocks).</summary>
        public int CollisionHandle { get; set; }
        /// <summary>The collision world of the map the character is on.</summary>
        public CollisionWorld? World { get; set; }

        public AnimatedSprite2D Sprite => GetNode<AnimatedSprite2D>("Sprite");

        const int BaseBand = 48;

        public static MapCharacter Create(CharacterData data)
        {
            var c = GD.Load<PackedScene>(ScenePath).Instantiate<MapCharacter>();
            c.Data = data;
            c.Name = DataPaths.Slug(data.Id);
            c.Sprite.SpriteFrames = data.Frames;
            c.Sprite.Visible = data.Frames != null;
            // Characters are drawn by their base: the top of their bottom 48 px (where a boss's blocker starts), so the
            // party passes in front of or behind a tall boss by its feet, not its head. The art itself stays put.
            int lift = Mathf.Max(0, data.Height - BaseBand);
            c.YSortEnabled = true;
            c.Sprite.Position = new Vector2(0, lift);
            c.Sprite.Offset = new Vector2(0, -lift);
            c.Stop();
            return c;
        }

        public Vector2I PixelPos => new(Mathf.RoundToInt(Position.X), Mathf.RoundToInt(Position.Y));

        /// <summary>Collision box relative to the top-left (the whole sprite if the data has none).</summary>
        public RectI FeetLocal => Data.HasCollision
            ? new RectI(Data.Collision.Position.X, Data.Collision.Position.Y, Data.Collision.Size.X, Data.Collision.Size.Y)
            : new RectI(0, 0, Data.Width, Data.Height);

        public RectI FeetRect => FeetLocal.Offset(PixelPos.X, PixelPos.Y);

        /// <summary>One tick of walking in <paramref name="dir"/>.</summary>
        public MoveResult Step(Direction dir)
        {
            Facing = dir;
            var p = PixelPos;
            var result = World == null
                ? new MoveResult(p.X, p.Y, false, null)
                : MoveRules.TryStep(World, p.X, p.Y, FeetLocal, dir, Data.Speed,
                    CollisionHandle != 0 ? CollisionHandle : null);
            Moving = result.Moved;
            if (result.Moved) Place(new Vector2I(result.X, result.Y));
            Play(dir, walking: true);
            return result;
        }

        /// <summary>Stand still facing the current direction.</summary>
        public void Stop()
        {
            Moving = false;
            Play(Facing, walking: false);
        }

        /// <summary>Move to <paramref name="pos"/> (and the blocker with it) without collision checks.</summary>
        public void Place(Vector2I pos)
        {
            Position = pos;
            if (CollisionHandle != 0 && World != null) World.Move(CollisionHandle, FeetRect);
        }

        /// <summary>Show the walk or still animation for <paramref name="dir"/>, as the data names them. Frames without
        /// it (the bosses) loop their <c>combat</c> idle instead.</summary>
        public void Play(Direction dir, bool walking)
        {
            var sprite = Sprite;
            if (sprite.SpriteFrames == null) return;
            var anim = AnimationName(dir, walking);
            if (!sprite.SpriteFrames.HasAnimation(anim))
            {
                if (!sprite.SpriteFrames.HasAnimation(Fallback)) return;
                anim = Fallback;
            }
            if (sprite.Animation != anim || !sprite.IsPlaying()) sprite.Play(anim);
        }

        const string Fallback = "combat";

        public static string AnimationName(Direction dir, bool walking) =>
            dir.ToString().ToLowerInvariant() + (walking ? "walk" : "still");
    }
}
