#nullable enable
using System;
using Godot;
using Saganrpg.Core.World;

namespace Saganrpg.Combat
{
    /// <summary>
    /// The 2012 pixelate into a fight (master had it commented out in Game.startEncounter): the screen breaks into
    /// ever bigger blocks, <see cref="Midpoint"/> runs at the 200 px cutoff (the fight opens under the blocks), then
    /// the blocks shrink back to sharp and the overlay frees itself. Drawn as a full-view shader over every layer;
    /// keys are swallowed while it runs. <see cref="Advance"/> steps it (the game calls it from _Process).
    /// </summary>
    public partial class PixelTransition : CanvasLayer
    {
        public enum Stage { Out, In, Done }

        const string ShaderCode = @"
shader_type canvas_item;
uniform sampler2D screen_tex : hint_screen_texture, filter_nearest;
uniform float block = 1.0; // in base pixels (the view is 480 tall)
void fragment() {
    vec2 size = 1.0 / SCREEN_PIXEL_SIZE;
    float b = max(1.0, block * size.y / 480.0);
    vec2 cell = (floor(SCREEN_UV * size / b) + 0.5) * b / size;
    COLOR = texture(screen_tex, clamp(cell, vec2(0.0), vec2(1.0)));
}";

        static Shader? _shader;

        public Stage Phase { get; private set; } = Stage.Out;
        /// <summary>Current block size in base pixels: 1 is sharp, <see cref="PixelateCurve.Cutoff"/> the biggest.</summary>
        public double BlockSize { get; private set; } = 1;
        /// <summary>Runs once, at the cutoff (open the new screen here).</summary>
        public Action? Midpoint { get; set; }
        /// <summary>Runs once, when the blocks are gone.</summary>
        public Action? Finished { get; set; }

        double _elapsed;
        ShaderMaterial _material = null!;

        public PixelTransition()
        {
            Name = "PixelTransition";
            Layer = 50; // over the map and the UI layer (10)
            _shader ??= new Shader { Code = ShaderCode };
            _material = new ShaderMaterial { Shader = _shader };
            var rect = new ColorRect { Name = "Blocks", Material = _material, MouseFilter = Control.MouseFilterEnum.Stop };
            rect.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            AddChild(rect);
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
            if (Phase == Stage.Out)
            {
                if (_elapsed < PixelateCurve.OutSeconds) { BlockSize = PixelateCurve.OutSize(_elapsed); Apply(); return; }
                _elapsed -= PixelateCurve.OutSeconds;
                Phase = Stage.In;
                BlockSize = PixelateCurve.Cutoff;
                Apply();
                Midpoint?.Invoke();
                if (_elapsed <= 0) return;
            }
            if (_elapsed < PixelateCurve.InSeconds) { BlockSize = PixelateCurve.InSize(_elapsed); Apply(); return; }
            Phase = Stage.Done;
            BlockSize = 1;
            Apply();
            QueueFree();
            Finished?.Invoke();
        }

        void Apply() => _material.SetShaderParameter("block", (float)BlockSize);
    }
}
