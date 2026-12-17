#nullable enable
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Core.World;

namespace Saganrpg.World
{
    /// <summary>Debug view (C): every blocker of the current map as a translucent rect, in map coordinates under
    /// MapHost so it scrolls with the map. Draws only while <see cref="Game.DebugShowCollision"/> is on.</summary>
    public partial class CollisionView : Node2D
    {
        public static readonly Color Solid = new(1, 0, 0, 0.5f);
        public static readonly Color Portal = new(0, 0, 1, 0.5f);
        public static readonly Color Movable = new(1, 1, 0, 0.5f);
        public static readonly Color Npc = new(1, 0, 1, 0.5f);
        public static readonly Color Airship = new(0, 1, 1, 0.5f);
        public static readonly Color Box = new(0, 1, 0, 0.5f);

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
            bool on = Game.Instance?.DebugShowCollision == true;
            if (on || _wasOn) QueueRedraw();
            _wasOn = on;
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
        }
    }
}
