#nullable enable
using System.Collections.Generic;

namespace Saganrpg.Core.Tmx
{
    public sealed record TmxTileset(string Name, int FirstGid, int TileWidth, int TileHeight,
        string ImageSource, int ImageWidth, int ImageHeight)
    {
        public int Columns => ImageWidth / TileWidth;

        /// <summary>The tileset with the greatest FirstGid &lt;= gid, or null.</summary>
        public static TmxTileset? ForGid(IEnumerable<TmxTileset> tilesets, int gid)
        {
            TmxTileset? best = null;
            foreach (var t in tilesets)
                if (t.FirstGid <= gid && (best == null || t.FirstGid > best.FirstGid)) best = t;
            return best;
        }
    }

    /// <summary>Gids is row-major; 0 = empty.</summary>
    public sealed record TmxLayer(string Name, int Width, int Height, int[] Gids,
        IReadOnlyDictionary<string, string> Properties, int Order);

    public sealed record TmxObject(string? Name, string? Type, int Gid, int X, int Y, int Width, int Height,
        IReadOnlyDictionary<string, string> Properties);

    public sealed record TmxObjectGroup(string Name, IReadOnlyList<TmxObject> Objects, int Order);

    public sealed record TmxMap(int Width, int Height, int TileWidth, int TileHeight,
        IReadOnlyList<TmxTileset> Tilesets, IReadOnlyList<TmxLayer> Layers,
        IReadOnlyList<TmxObjectGroup> ObjectGroups, IReadOnlyDictionary<string, string> Properties)
    {
        /// <summary>The tileset with the greatest FirstGid &lt;= gid, or null.</summary>
        public TmxTileset? TilesetForGid(int gid) => TmxTileset.ForGid(Tilesets, gid);
    }
}
