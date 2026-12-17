#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Ui;

namespace Saganrpg.World
{
    /// <summary>Debug-build keys that work only while map input is free: D overlay, C collision view,
    /// 1-9 / 0 map layers, numpad 4/6/8/5 free camera. Like the map's action keys they fire on release, and only
    /// if the press began while input was free (so a key held from a dialog does nothing).</summary>
    public partial class DebugKeys : Node
    {
        /// <summary>Tests only: overrides <see cref="OS.IsDebugBuild"/> (null = the real build type).</summary>
        public static bool? ForceDebugBuild { get; set; }

        public const int PanStep = 5;

        static readonly StringName Overlay = "debug_overlay", Collision = "debug_collision";
        static readonly StringName AllLayers = "debug_layer_0";
        static readonly StringName PanLeft = "debug_pan_left", PanRight = "debug_pan_right",
            PanUp = "debug_pan_up", PanDown = "debug_pan_down";

        static readonly StringName[] ReleaseActions =
            new[] { Overlay, Collision }.Concat(Enumerable.Range(0, 10).Select(n => new StringName($"debug_layer_{n}"))).ToArray();

        readonly HashSet<StringName> _armed = new();

        Game Game => Game.Instance!;

        public static bool DebugBuild => ForceDebugBuild ?? OS.IsDebugBuild();

        bool MapInputFree => DebugBuild && !Game.InputLocked && Game.CurrentScreen == null;

        public override void _PhysicsProcess(double delta)
        {
            foreach (var action in ReleaseActions)
            {
                if (Input.IsActionJustPressed(action)) Pressed(action);
                if (Input.IsActionJustReleased(action)) Released(action);
            }
            TickPan(Input.IsActionPressed(PanLeft), Input.IsActionPressed(PanRight),
                Input.IsActionPressed(PanUp), Input.IsActionPressed(PanDown));
        }

        /// <summary>A debug key went down.</summary>
        public void Pressed(StringName action)
        {
            if (MapInputFree) _armed.Add(action); else _armed.Remove(action);
        }

        /// <summary>A debug key went up: act if its press began while input was free and it still is.</summary>
        public void Released(StringName action)
        {
            if (!_armed.Remove(action) || !MapInputFree) return;
            if (action == Overlay) Game.OpenScreen(DebugScreen.Create());
            else if (action == Collision) Game.DebugShowCollision = !Game.DebugShowCollision;
            else if (action == AllLayers) ShowAllLayers();
            else
            {
                string name = action.ToString();
                if (name.StartsWith("debug_layer_") && int.TryParse(name.AsSpan("debug_layer_".Length), out int n)) ToggleLayer(n);
            }
        }

        /// <summary>One tick of the pan keys (held now): moves the free camera 5 px per direction held.</summary>
        public void TickPan(bool left, bool right, bool up, bool down)
        {
            int dx = (right ? PanStep : 0) - (left ? PanStep : 0);
            int dy = (down ? PanStep : 0) - (up ? PanStep : 0);
            if ((dx == 0 && dy == 0) || !MapInputFree) return;
            GetNodeOrNull<PlayerController>("../PlayerController")?.PanCamera(dx, dy);
        }

        IEnumerable<TileMapLayer> Layers() => Game.CurrentMap?.GetChildren().OfType<TileMapLayer>() ?? Enumerable.Empty<TileMapLayer>();

        /// <summary>Toggles the n-th (1-based) tile layer; no such layer: nothing.</summary>
        void ToggleLayer(int n)
        {
            var layer = Layers().ElementAtOrDefault(n - 1);
            if (layer != null) layer.Visible = !layer.Visible;
        }

        void ShowAllLayers()
        {
            foreach (var layer in Layers()) layer.Visible = true;
        }
    }
}
