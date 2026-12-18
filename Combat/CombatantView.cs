#nullable enable
using System;
using System.Linq;
using Godot;
using Saganrpg.Core.Combat;
using Saganrpg.Data;
using Saganrpg.Ui;
using Side = Saganrpg.Core.Combat.Side;

namespace Saganrpg.Combat
{
    /// <summary>One fighter on the combat screen (master's EncounterEntity): its sprite showing the <c>combat</c>
    /// animation, and the action, weapon-swing, hit and death animations. Every delay and tween goes through
    /// <see cref="Pace"/>; each Show/Move method calls its callback once the animation is done.</summary>
    public partial class CombatantView : Node2D
    {
        /// <summary>map.tileWidth / map.tileHeight in weapon frame offsets.</summary>
        public const int TileSize = 48;
        public const float ActionStep = 50;
        public const double MoveSeconds = 0.5;
        public const double WeaponFrameSeconds = 0.1;
        public const int HitTile = 340;
        public const double HitSeconds = 0.3;
        public const float ShakeMax = 4;
        public static readonly int[] GhostTiles = { 330, 331, 332 };
        public const double GhostFrameSeconds = 0.1;
        public const double DeathSlideSeconds = 8, DeathFadeSeconds = 1, GhostRiseSeconds = 4, GhostFadeDelay = 0.5, GhostFadeSeconds = 1;
        /// <summary>When an enemy's death counts as done (master: the ghost's fade completes).</summary>
        public const double DeathDoneSeconds = 1.5;

        static SpriteFrames? _ghostFrames;

        CharacterData _data = null!;
        ItemData _weapon = null!;
        Node2D _body = null!;
        Sprite2D _weaponSprite = null!, _hit = null!;

        public Combatant Combatant { get; private set; } = null!;
        public AnimatedSprite2D Sprite { get; private set; } = null!;
        /// <summary>Where the view stands between actions (set by <see cref="Place"/>).</summary>
        public Vector2 Home { get; private set; }

        public static CombatantView Create(CharacterData data, ItemData weapon, Combatant c)
        {
            var v = new CombatantView { Name = "View_" + c.Side + c.Slot, _data = data, _weapon = weapon, Combatant = c };
            v._body = new Node2D { Name = "Body" };
            v.AddChild(v._body);
            v._weaponSprite = new Sprite2D { Name = "Weapon", Centered = false, Visible = false };
            v._body.AddChild(v._weaponSprite); // first: drawn behind the character, as master's addChildAt(…, 0)
            v.Sprite = new AnimatedSprite2D { Name = "Sprite", Centered = false, SpriteFrames = data.Frames };
            v._body.AddChild(v.Sprite);
            v._hit = new Sprite2D
            {
                Name = "Hit",
                Centered = false,
                Texture = UiGraphics.Tile48(HitTile),
                Position = new Vector2(data.Width / 2f - TileSize / 2f, data.Height / 2f - TileSize / 2f),
                Visible = false,
            };
            v._body.AddChild(v._hit);

            v.PlayFrame(c.Frame);
            if (c.IsDead)
            {
                if (c.Side == Side.Party) v.ShowDead();
                else v.Visible = false;
            }
            return v;
        }

        public void Place(Vector2 home)
        {
            Home = home;
            Position = home;
        }

        /// <summary>Steps 50 px towards the other side (enemies right, party left) over 0.5 s.</summary>
        public void MoveToAction(Action then)
        {
            float dx = Combatant.Side == Side.Enemy ? ActionStep : -ActionStep;
            MoveX(Home.X + dx, then);
        }

        public void ReturnToPosition(Action then) => MoveX(Home.X, then);

        void MoveX(float x, Action then)
        {
            Pace.Tween(this, this, "position:x", x, MoveSeconds, Tween.TransitionType.Expo, Tween.EaseType.InOut);
            Pace.After(this, MoveSeconds, then);
        }

        /// <summary>The weapon's frames, 100 ms each, behind the character (master's timer: one tick per frame plus
        /// a last one that clears it). A frame marked Hide hides the character while it shows.</summary>
        public void ShowAttack(Action then)
        {
            if (HasAttackAnimation)
            {
                PlayAttackAnimation(then);
                return;
            }
            var frames = _weapon.Frames;
            void Step(int k)
            {
                if (k >= frames.Count)
                {
                    _weaponSprite.Visible = false;
                    Sprite.Visible = true;
                    then();
                    return;
                }
                var f = frames[k];
                _weaponSprite.Texture = UiGraphics.Tile48(f.Index, f.Size);
                _weaponSprite.Position = -(Vector2)f.Origin + new Vector2(
                    CombatRules.ParseOffset(f.OffsetX, TileSize) ?? 0, CombatRules.ParseOffset(f.OffsetY, TileSize) ?? 0);
                _weaponSprite.Visible = true;
                if (f.Hide) Sprite.Visible = false;
                Pace.After(this, WeaponFrameSeconds, () => Step(k + 1));
            }
            Pace.After(this, WeaponFrameSeconds, () => Step(0));
        }

        /// <summary>True when the character's frames have an <c>attack</c> animation, which then replaces the weapon swing.</summary>
        public bool HasAttackAnimation => Sprite.SpriteFrames?.HasAnimation("attack") == true;

        /// <summary>Plays <c>attack</c> once at its own speed, then <c>combat</c> again and <paramref name="then"/>. The wait
        /// is a <see cref="Pace"/> timer as long as the animation (not its AnimationFinished signal, which would never
        /// come while tests step Pace by hand), so Instant pace goes straight back to <c>combat</c>.</summary>
        void PlayAttackAnimation(Action then)
        {
            var frames = Sprite.SpriteFrames!;
            double seconds = 0;
            for (int i = 0, n = frames.GetFrameCount("attack"); i < n; i++) seconds += frames.GetFrameDuration("attack", i);
            double speed = frames.GetAnimationSpeed("attack") * Math.Abs(Sprite.SpeedScale);
            Sprite.Play("attack");
            Pace.After(this, speed > 0 ? seconds / speed : 0, () =>
            {
                PlayFrame("combat");
                then();
            });
        }

        /// <summary>The "pow" tile centred on the character for 300 ms while it shakes by up to 4 px.</summary>
        public void ShowHit(Action then)
        {
            _hit.Visible = true;
            Pace.After(this, HitSeconds / 3, Shake);
            Pace.After(this, 2 * HitSeconds / 3, Shake);
            Pace.After(this, HitSeconds, () =>
            {
                _hit.Visible = false;
                _body.Position = Vector2.Zero;
                then();
            });
        }

        void Shake() => _body.Position = new Vector2(1 + GD.Randf() * (ShakeMax - 1), 1 + GD.Randf() * (ShakeMax - 1));

        /// <summary>Master's enemy death: the sprite's odd and even pixel rows slide apart (8 s) and fade (1 s), while a
        /// ghost rises from it and fades. Done after 1.5 s.</summary>
        public void ShowDeath(Action then)
        {
            var image = Sprite.SpriteFrames?.GetFrameTexture(Sprite.Animation, Sprite.Frame)?.GetImage();
            Sprite.Visible = false;
            if (image != null && !image.IsEmpty())
            {
                if (image.IsCompressed()) image.Decompress();
                image.Convert(Image.Format.Rgba8);
                var clip = new Control
                {
                    Name = "DeathRows",
                    Size = image.GetSize(),
                    ClipContents = true,
                    MouseFilter = Control.MouseFilterEnum.Ignore,
                };
                _body.AddChild(clip);
                var odd = RowsTexture(image, 1);
                var even = RowsTexture(image, 0);
                var oddRect = new TextureRect { Texture = odd, Size = image.GetSize(), MouseFilter = Control.MouseFilterEnum.Ignore };
                var evenRect = new TextureRect { Texture = even, Size = image.GetSize(), MouseFilter = Control.MouseFilterEnum.Ignore };
                clip.AddChild(oddRect);
                clip.AddChild(evenRect);
                Pace.Tween(this, oddRect, "position:x", -image.GetWidth(), DeathSlideSeconds);
                Pace.Tween(this, evenRect, "position:x", image.GetWidth(), DeathSlideSeconds);
                Pace.Tween(this, clip, "modulate:a", 0f, DeathFadeSeconds);
            }

            var ghost = new AnimatedSprite2D
            {
                Name = "Ghost",
                Centered = false,
                SpriteFrames = GhostFrames,
                Position = new Vector2(_data.Width / 2f - TileSize / 2f, _data.Height / 2f - TileSize),
            };
            AddChild(ghost);
            ghost.Play("default");
            // master: up to y = −height on the screen, over 4 s
            Pace.Tween(this, ghost, "position:y", -2 * TileSize - Position.Y, GhostRiseSeconds);
            Pace.Tween(this, ghost, "modulate:a", 0f, GhostFadeSeconds, delay: GhostFadeDelay);
            Pace.After(this, DeathDoneSeconds, then);
        }

        /// <summary>Only the rows of <paramref name="image"/> whose index has the given parity.</summary>
        static ImageTexture RowsTexture(Image image, int parity)
        {
            var rows = Image.CreateEmpty(image.GetWidth(), image.GetHeight(), false, Image.Format.Rgba8);
            for (int y = parity; y < image.GetHeight(); y += 2)
                rows.BlitRect(image, new Rect2I(0, y, image.GetWidth(), 1), new Vector2I(0, y));
            return ImageTexture.CreateFromImage(rows);
        }

        static SpriteFrames GhostFrames
        {
            get
            {
                if (_ghostFrames != null) return _ghostFrames;
                var f = new SpriteFrames();
                f.SetAnimationSpeed("default", 1 / GhostFrameSeconds);
                foreach (var t in GhostTiles) f.AddFrame("default", UiGraphics.Tile48(t, new Vector2I(TileSize, 2 * TileSize)));
                return _ghostFrames = f;
            }
        }

        /// <summary>A party member's death: the <c>dead</c> animation.</summary>
        public void ShowDead() => PlayFrame("dead");

        /// <summary>Plays animation <paramref name="label"/> if the character has it.</summary>
        public void PlayFrame(string label)
        {
            if (Sprite.SpriteFrames?.HasAnimation(label) == true) Sprite.Play(label);
        }
    }
}
