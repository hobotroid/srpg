using System.Collections.Generic;

namespace Saganrpg.Tools
{
    // ARCHIVAL: only consumed by the one-time ImportMaps tool; the map scenes are the source of truth.
    /// <summary>Portals that the original maps lack, added at import so re-importing keeps them.
    /// X/Y = top-left in map pixels. Id empty = default ("to_" + Destination); each pairs with the
    /// destination's portal back here through the default ArrivalId ("to_" + source map).</summary>
    public static class ExtraPortals
    {
        public static readonly IReadOnlyList<(string Map, string Destination, int X, int Y, int W, int H, string Id)> All =
            new List<(string, string, int, int, int, int, string)>
            {
                // mode7: the castle-on-a-rock tile (a solid cell of "collidable layer"); walked into from below,
                // the portal wins over the solid cell, as MoveRules checks portals first.
                ("mode7", "castle", 432, 144, 48, 48, ""),
                // mode7: the black hole left of the castle (the same tile as the moon hole at 726,172; this one is
                // under master's commented-out "movable grave"), sized exactly like the moon portal.
                ("mode7", "dungeon", 246, 172, 34, 19, ""),
                // mode7: open grass just right of the airship.
                ("mode7", "airplane", 528, 240, 48, 48, ""),
                // airplane: the white door in the cabin's front wall (its pixels: 414..449 x 203..227), reached by
                // walking up the aisle from the PlayerStart.
                ("airplane", "mode7", 414, 203, 36, 24, ""),
                // castle: the island has no collision; the middle of the four-tree grove is its interior.
                ("castle", "test", 216, 216, 48, 48, ""),
                // dungeon: the ladder in the top wall (a solid cell, entered from below), the room's only feature
                // besides the exit; the bottom-right planks already lead to mode7.
                ("dungeon", "dungeon2", 432, 144, 48, 48, ""),
                // dungeon2: the same ladder, back up to dungeon.
                ("dungeon2", "dungeon", 432, 144, 48, 48, ""),
            };
    }
}
