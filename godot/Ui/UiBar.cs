#nullable enable
using System;
using Godot;

namespace Saganrpg.Ui
{
    /// <summary>Master's UIBar: an 88×8 flat bar with end caps from 24-px tile 7 and a small black label.
    /// Value changes tween the fill and right cap over 1 s, cubic ease-out.</summary>
    public partial class UiBar : Control
    {
        public const int BarWidth = 88, BarHeight = 8, CapWidth = 7;
        public const string ScenePath = "res://Ui/UiBar.tscn";

        Color _fillColor = new(1, 0, 0);
        string _label = "";
        Tween? _tween;

        [Export]
        public Color FillColor
        {
            get => _fillColor;
            set { _fillColor = value; if (Fill is { } f) f.Color = value; }
        }

        [Export]
        public string Label
        {
            get => _label;
            set { _label = value; if (Text is { } t) t.Text = value; }
        }

        int _max = 1;

        /// <summary>Setting it redraws the current value at once (no tween).</summary>
        public int Max
        {
            get => _max;
            set { _max = value; SetValue(Value, animate: false); }
        }
        public int Value { get; private set; } = 1;

        /// <summary>Current fill width as a fraction of 88; settles at floor(v/max*100)/100.</summary>
        public float FillFraction { get; private set; } = 1f;
        /// <summary>Current x of the right cap; settles at ceil(v/max*88 − 7), never left of 0.</summary>
        public float RightCapX { get; private set; } = BarWidth - CapWidth;

        ColorRect? Fill => GetNodeOrNull<ColorRect>("Fill");
        TextureRect? RightCap => GetNodeOrNull<TextureRect>("RightCap");
        Godot.Label? Text => GetNodeOrNull<Godot.Label>("Text");

        /// <summary>A bar from UiBar.tscn showing <paramref name="max"/>/<paramref name="max"/> (full).</summary>
        public static UiBar Create(Color fillColor, int max, string label)
        {
            var bar = GD.Load<PackedScene>(ScenePath).Instantiate<UiBar>();
            bar.FillColor = fillColor;
            bar.Label = label;
            bar.Max = max;
            bar.SetValue(max, animate: false);
            return bar;
        }

        public override void _Ready()
        {
            FillColor = _fillColor;
            Label = _label;
            Apply();
        }

        public void SetValue(int v, bool animate = true)
        {
            Value = v;
            float raw = Max > 0 ? Math.Clamp((float)v / Max, 0f, 1f) : 0f;
            float fill = Mathf.Floor(raw * 100) / 100;
            float cap = Mathf.Max(0f, Mathf.Ceil(raw * BarWidth - CapWidth));
            _tween?.Kill();
            _tween = null;
            if (!animate || !IsInsideTree())
            {
                FillFraction = fill;
                RightCapX = cap;
                Apply();
                return;
            }
            float fromFill = FillFraction, fromCap = RightCapX;
            _tween = CreateTween();
            _tween.TweenMethod(Callable.From<float>(t =>
                {
                    FillFraction = Mathf.Lerp(fromFill, fill, t);
                    RightCapX = Mathf.Lerp(fromCap, cap, t);
                    Apply();
                }), 0f, 1f, 1.0)
                .SetTrans(Tween.TransitionType.Cubic).SetEase(Tween.EaseType.Out);
        }

        void Apply()
        {
            if (Fill is { } f) f.Size = new Vector2(FillFraction * BarWidth, BarHeight);
            if (RightCap is { } c) c.Position = new Vector2(Mathf.Round(RightCapX), 0);
        }
    }
}
