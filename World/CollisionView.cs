#nullable enable
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Core.World;

namespace Saganrpg.World
{
    /// <summary>Debug view (C): every blocker of the current map as a translucent rect, in map coordinates under
    /// MapHost so it scrolls with the map. Draws only while <see cref="Game.DebugShowCollision"/> is on.
    /// In any debug build it also marks every map exit (portal) faintly, with the map it leads to.</summary>
    public partial class CollisionView : Node2D
    {
        public static readonly Color Solid = new(1, 0, 0, 0.5f);
        public static readonly Color Portal = new(0, 0, 1, 0.5f);
        public static readonly Color Movable = new(1, 1, 0, 0.5f);
        public static readonly Color Npc = new(1, 0, 1, 0.5f);
        public static readonly Color Airship = new(0, 1, 1, 0.5f);
        public static readonly Color Box = new(0, 1, 0, 0.5f);
        public static readonly Color PortalMarkerFill = new(0.3f, 0.6f, 1, 0.18f);
        public static readonly Color PortalMarkerEdge = new(0.3f, 0.6f, 1, 0.55f);
        public const int PortalLabelSize = 10;

        /// <summary>How many rects a draw would draw now (0 while the view is off).</summary>
        public int DrawnRects => Rects().Count();

        bool _wasOn;

        public static Color ColorOf(BlockerKind kind) => kind switch
        {
            BlockerKind.Solid => Solid,
            BlockerKind.Portal => Portal,
            BlockerKind.Movable => Movable,
            BlockerKind.Npc => Npc,
            BlockerKind.Airship => Airship,
            _ => Box,
        };

        public override void _Process(double delta)
        {
            bool on = Game.Instance?.DebugShowCollision == true || DebugKeys.DebugBuild;
            if (on || _wasOn) QueueRedraw();
            _wasOn = on;
        }

        /// <summary>The exits of the current map to mark: none outside a debug build. Label = the destination map.</summary>
        public IEnumerable<(Rect2 Rect, string Label)> PortalMarkers
        {
            get
            {
                var map = Game.Instance?.CurrentMap;
                if (!DebugKeys.DebugBuild || map?.Actors == null) yield break;
                foreach (var p in map.Actors.GetChildren().OfType<Saganrpg.World.Objects.Portal>())
                    yield return (new Rect2(p.Position, p.Size), p.Destination);
            }
        }

        /// <summary>The blockers to draw: none while the view is off.</summary>
        IEnumerable<(Rect2 Rect, Color Color)> Rects()
        {
            var game = Game.Instance;
            if (game?.DebugShowCollision != true || game.CurrentMap == null) yield break;
            foreach (var b in game.CurrentMap.Collision.All())
                yield return (new Rect2(b.Rect.X, b.Rect.Y, b.Rect.W, b.Rect.H), ColorOf(b.Kind));
        }

        public override void _Draw()
        {
            foreach (var (rect, color) in Rects()) DrawRect(rect, color);
            var font = ThemeDB.FallbackFont;
            foreach (var (rect, label) in PortalMarkers)
            {
                DrawRect(rect, PortalMarkerFill);
                DrawRect(rect, PortalMarkerEdge, filled: false, width: 1);
                if (label.Length > 0)
                    DrawString(font, rect.Position + new Vector2(2, PortalLabelSize), "-> " + label,
                        HorizontalAlignment.Left, -1, PortalLabelSize, PortalMarkerEdge);
            }
        }
    }
}
