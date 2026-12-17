using System.Collections.Generic;

namespace Saganrpg.Tools
{
    /// <summary>Portals that the original maps lack, added at import so re-importing keeps them.
    /// X/Y = top-left in map pixels. Id empty = default ("to_" + Destination).</summary>
    public static class ExtraPortals
    {
        public static readonly IReadOnlyList<(string Map, string Destination, int X, int Y, int W, int H, string Id)> All =
            new List<(string, string, int, int, int, int, string)>();
    }
}
