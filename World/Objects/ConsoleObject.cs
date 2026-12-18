#nullable enable
using System;
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;
using Saganrpg.Combat;

namespace Saganrpg.World.Objects
{
    /// <summary>The ship's console on the bridge: the desk and its chair. Its picture is <c>assets/objects/ship_console.png</c> (5 frames of
    /// 144x96: frame 0 dark, frames 1-4 the lit loop). It sorts by the foot of the desk, so the party is drawn under it when north of
    /// the desk and over it when beside or south of the chair: the node's Position is the picture's x and the y that far
    /// (<see cref="Lift"/>) below the picture's top, and the sprite is lifted by it. Both the desk's foot (<see cref="Body"/>) and the chair's
    /// (<see cref="Chair"/>) are Console blockers, so bumping either uses the console; <see cref="GameMap"/> registers the chair's.
    /// <c>UiDirector</c> handles using it.</summary>
    public partial class ConsoleObject : MapObject, IShipLit
    {
        public const string TexturePath = "res://assets/objects/ship_console.png";
        public const int FrameWidth = 144, FrameHeight = 96, FrameCount = 5;
        /// <summary>How far the picture reaches above the node (its sort line): 16, so the line is 1 px above where a standing
        /// character's feet meet the desk's foot (the characters sort by their top, 45 px above their feet).</summary>
        public const int Lift = 16;
        /// <summary>The desk's blocker, relative to the node (x 290-430, y 333-350 in the hall): as wide as the overhanging top, so nobody
        /// stands under a wing and is drawn behind it.</summary>
        public static readonly Rect2I Body = new(2, 45 - Lift, 140, 17);
        /// <summary>The chair's blocker, relative to the node (x 348-372, y 349-374 in the hall): it reaches up to the desk's foot, so there is no gap
        /// between them.</summary>
        public static readonly Rect2I Chair = new(60, 61 - Lift, 24, 25);

        public override BlockerKind? Blocker => BlockerKind.Console;
        public override RectI BlockerRect => Rect(Body);
        /// <summary>The chair's blocker in map pixels.</summary>
        public RectI ChairRect => Rect(Chair);

        /// <summary>Showing the lit loop (the ship is powered) rather than the dark frame.</summary>
        public bool Lit { get; private set; }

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
            _sprite = new AnimatedSprite2D { Name = "Sprite", SpriteFrames = frames, Centered = false, Position = new Vector2(0, -Lift) };
            AddChild(_sprite);
            Refresh();
        }

        /// <summary>Shows the dark frame or the lit loop to match <see cref="Game.ShipPowered"/>. <see cref="GameMap.ApplyShipLighting"/> calls it.</summary>
        public void Refresh()
        {
            Lit = Game.Instance?.ShipPowered == true;
            _sprite?.Play(Lit ? "lit" : "dark");
        }

        /// <summary>How long the power-up scene takes, in seconds (in Normal pace).</summary>
        public const double PowerUpSeconds = 2.3;

        /// <summary>The power-up scene (about <see cref="PowerUpSeconds"/> s): three discs fly up to the console and slot in one after
        /// another, then a flash. <paramref name="atLight"/> runs at the flash (the caller powers the ship and lights the bridge, which
        /// refreshes the console); <paramref name="done"/> runs when the scene ends. Paced through <see cref="Pace"/>.</summary>
        public void PlayPowerUp(Action atLight, Action done)
        {
            const double Gap = 0.5, Flight = 0.4, Fade = 0.15;
            void Slot(int i)
            {
                if (i == ShipRules.DiscsNeeded) { Light(); return; }
                int slotX = 36 + 36 * i; // three slots across the desk top, centred at picture x 36, 72 and 108 and y 18 (the disc is 48 px)
                var disc = new Sprite2D { Name = $"Disc{i}", Texture = PickupObject.Frame(0), Centered = false, Position = new Vector2(slotX - 24 + (i - 1) * 20, 90), ZIndex = 1 };
                AddChild(disc);
                Pace.Tween(this, disc, "position", new Vector2(slotX - 24, -22), Flight, Tween.TransitionType.Quad, Tween.EaseType.Out);
                Pace.After(this, Flight, () =>
                {
                    Pace.Tween(this, disc, "modulate:a", 0f, Fade);
                    Pace.After(this, Fade, () => disc.QueueFree());
                });
                Pace.After(this, Gap, () => Slot(i + 1));
            }

            void Light()
            {
                atLight();
                var layer = new CanvasLayer { Name = "PowerFlash", Layer = 45 };
                var flash = new ColorRect { Color = new Color(0.9f, 0.95f, 1f, 0.85f), MouseFilter = Control.MouseFilterEnum.Ignore };
                flash.SetAnchorsPreset(Control.LayoutPreset.FullRect);
                layer.AddChild(flash);
                AddChild(layer);
                Pace.Tween(this, flash, "color:a", 0f, 0.7);
                Pace.After(this, 0.7, () => layer.QueueFree());
                Pace.After(this, 0.8, done);
            }

            Slot(0);
        }
    }
}
