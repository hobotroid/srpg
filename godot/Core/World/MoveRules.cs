#nullable enable
namespace Saganrpg.Core.World
{
    public readonly record struct MoveResult(int X, int Y, bool Moved, (BlockerKind Kind, object? Tag)? Blocker);

    public static class MoveRules
    {
        // Deviation from master: probe one speed step ahead, not a full tile.
        public static MoveResult TryStep(CollisionWorld world, int x, int y, RectI feet,
            Direction dir, int speed, int? ignoreHandle = null)
        {
            int nx = x, ny = y;
            switch (dir)
            {
                case Direction.Up: ny -= speed; break;
                case Direction.Down: ny += speed; break;
                case Direction.Left: nx -= speed; break;
                case Direction.Right: nx += speed; break;
            }

            var probe = feet.Offset(nx, ny);
            (BlockerKind Kind, object? Tag)? blocker = null;
            foreach (var hit in world.Hits(probe))
            {
                if (ignoreHandle.HasValue && hit.Handle == ignoreHandle.Value) continue;
                if (hit.Kind == BlockerKind.Portal) { blocker = (hit.Kind, hit.Tag); break; }
                blocker ??= (hit.Kind, hit.Tag);
            }

            if (blocker.HasValue) return new MoveResult(x, y, false, blocker);
            return new MoveResult(nx, ny, true, null);
        }
    }
}
