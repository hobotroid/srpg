#nullable enable
using System;
using Godot;

namespace Saganrpg.World
{
    /// <summary>The ship's flight between the moon and the overworld: the view fades to a dark night, the stars of
    /// <c>assets/objects/star_streak.png</c> (8 frames of 640x480, transparent between the stars) streak outward from the centre,
    /// then it fades back. <see cref="Midpoint"/> runs once the view is covered (the ship changes place there); <see cref="Finished"/>
    /// runs when the overlay is gone and frees it. Keys are swallowed while it runs. <see cref="Advance"/> steps it (the game calls it
    /// from _Process; a check can call it by hand).</summary>
    public partial class StarStreakTransition : CanvasLayer
    {
        public enum Stage { In, Streak, Out, Done }

        public const string TexturePath = "res://assets/objects/star_streak.png";
        public const int FrameWidth = 640, FrameHeight = 480, FrameCount = 8;
        public const double FadeInSeconds = 0.4, StreakSeconds = 1.8, FadeOutSeconds = 0.5;
        public const double FramesPerSecond = 12;
        public static readonly Color Night = new(0.04f, 0.05f, 0.14f);

        public Stage Phase { get; private set; } = Stage.In;
        /// <summary>How dark the view is, 0 (clear) to 1 (covered).</summary>
        public double Cover { get; private set; }
        /// <summary>The streak frame showing now.</summary>
        public int Frame { get; private set; }
        /// <summary>Runs once, when the view first is covered.</summary>
        public Action? Midpoint { get; set; }
        /// <summary>Runs once, when the overlay is gone.</summary>
        public Action? Finished { get; set; }

        double _elapsed;
        ColorRect _backdrop = null!;
        TextureRect _stars = null!;
        AtlasTexture _atlas = null!;

        public StarStreakTransition()
        {
            Name = "StarStreakTransition";
            Layer = 50; // over the map and the UI layer (10)
            _backdrop = new ColorRect { Name = "Night", Color = Night, MouseFilter = Control.MouseFilterEnum.Stop };
            _backdrop.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            AddChild(_backdrop);
            _atlas = new AtlasTexture { Atlas = GD.Load<Texture2D>(TexturePath), Region = new Rect2(0, 0, FrameWidth, FrameHeight) };
            _stars = new TextureRect
            {
                Name = "Stars",
                Texture = _atlas,
                ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
                StretchMode = TextureRect.StretchModeEnum.KeepAspectCovered,
                MouseFilter = Control.MouseFilterEnum.Ignore,
            };
            _stars.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            AddChild(_stars);
            Apply();
        }

        public override void _Process(double delta) => Advance(delta);

        public override void _Input(InputEvent e)
        {
            if (Phase != Stage.Done && e is InputEventKey) GetViewport()?.SetInputAsHandled();
        }

        /// <summary>Moves the transition on by <paramref name="seconds"/>, running Midpoint and Finished as it passes them.</summary>
        public void Advance(double seconds)
        {
            if (Phase == Stage.Done) return;
            _elapsed += seconds;
            if (Phase == Stage.In)
            {
                if (_elapsed < FadeInSeconds) { Cover = _elapsed / FadeInSeconds; Apply(); return; }
                _elapsed -= FadeInSeconds;
                Phase = Stage.Streak;
                Cover = 1;
                Apply();
                Midpoint?.Invoke();
            }
            if (Phase == Stage.Streak)
            {
                if (_elapsed < StreakSeconds) { Apply(); return; }
                _elapsed -= StreakSeconds;
                Phase = Stage.Out;
            }
            if (Phase == Stage.Out)
            {
                if (_elapsed < FadeOutSeconds) { Cover = 1 - _elapsed / FadeOutSeconds; Apply(); return; }
                Phase = Stage.Done;
                Cover = 0;
                Apply();
                QueueFree();
                Finished?.Invoke();
            }
        }

        void Apply()
        {
            double t = Phase switch { Stage.Streak => _elapsed, Stage.Out => StreakSeconds + _elapsed, Stage.Done => StreakSeconds, _ => 0 };
            Frame = (int)(t * FramesPerSecond) % FrameCount;
            _atlas.Region = new Rect2(Frame * FrameWidth, 0, FrameWidth, FrameHeight);
            _backdrop.Modulate = new Color(1, 1, 1, (float)Cover);
            // the stars fade with the night, so they never show over a clear view
            _stars.Modulate = new Color(1, 1, 1, (float)Cover);
        }
    }
}
