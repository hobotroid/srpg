#nullable enable
using Godot;

namespace Saganrpg.World
{
    /// <summary>One area of the pre-rendered world (tools/art/world_export.py writes it from the world prototype in
    /// docs/art/world): the ground picture in map (screen) pixels, a grid of solid cells, a world-space height map for the
    /// raised-land flight view, and every standing thing (sprite, anchor, footprint, height).</summary>
    [GlobalClass]
    public partial class WorldAreaData : Resource
    {
        /// <summary>The ground (everything lying flat, with every shadow; standing things are separate objects) in
        /// <see cref="ChunkCount"/> pieces of <see cref="ChunkSize"/> px, row by row (the last row and column may be smaller).</summary>
        [Export] public Godot.Collections.Array<Texture2D> Chunks { get; set; } = new();
        [Export] public Vector2I ChunkCount { get; set; }
        [Export] public Vector2I ChunkSize { get; set; }
        /// <summary>The whole ground at a smaller size in one texture, for the airship's view.</summary>
        [Export] public Texture2D? Flight { get; set; }
        /// <summary>The ground picture's size in map pixels.</summary>
        [Export] public Vector2I Size { get; set; }

        /// <summary>Walk grid: <see cref="WalkSize"/> cells of <see cref="Cell"/> px, row by row, non-zero = solid.</summary>
        [Export] public int Cell { get; set; } = 8;
        [Export] public Vector2I WalkSize { get; set; }
        [Export] public byte[] Walk { get; set; } = System.Array.Empty<byte>();

        /// <summary>Height map in world space (x across, world y down: a point at world (x, y) and height z is drawn on the
        /// map at (x, y - z)): <see cref="HeightSize"/> samples <see cref="HStep"/> px apart, each the level times
        /// <see cref="HeightScale"/>; one level is <see cref="LevelPx"/> px high.</summary>
        [Export] public int HStep { get; set; } = 8;
        [Export] public Vector2I HeightSize { get; set; }
        [Export] public byte[] Height { get; set; } = System.Array.Empty<byte>();
        [Export] public int HeightScale { get; set; } = 10;
        [Export] public int LevelPx { get; set; } = 48;

        /// <summary>The standing things' pictures, and per picture <see cref="MetaStride"/> ints: anchor x, anchor y (the ground
        /// point under its front centre), footprint width and depth in 48 px tiles, height in px, kind (0 upright, 1 building).</summary>
        [Export] public Godot.Collections.Array<Texture2D> Sprites { get; set; } = new();
        [Export] public int[] SpriteMeta { get; set; } = System.Array.Empty<int>();
        [Export] public string[] SpriteNames { get; set; } = System.Array.Empty<string>();
        public const int MetaStride = 6;

        /// <summary>Per placed thing <see cref="ObjectStride"/> ints: picture index, anchor x and y on the map, and its depth (the
        /// world y of its anchor: the anchor stands depth - y px above the ground plane).</summary>
        [Export] public int[] Objects { get; set; } = System.Array.Empty<int>();
        public const int ObjectStride = 4;

        public int ObjectCount => Objects.Length / ObjectStride;

        /// <summary>The world-space extent the height map covers, in px.</summary>
        public Vector2I WorldSize => new(HeightSize.X * HStep, HeightSize.Y * HStep);

        /// <summary>Ground height in px at world (<paramref name="x"/>, <paramref name="y"/>): bilinear between samples; 0 outside.</summary>
        public float HeightAt(float x, float y)
        {
            if (Height.Length == 0) return 0;
            float fx = x / HStep, fy = y / HStep;
            int x0 = Mathf.FloorToInt(fx), y0 = Mathf.FloorToInt(fy);
            float tx = fx - x0, ty = fy - y0;
            float a = Sample(x0, y0), b = Sample(x0 + 1, y0), c = Sample(x0, y0 + 1), d = Sample(x0 + 1, y0 + 1);
            return Mathf.Lerp(Mathf.Lerp(a, b, tx), Mathf.Lerp(c, d, tx), ty);
        }

        /// <summary>Height in px of sample (<paramref name="i"/>, <paramref name="j"/>); 0 outside the map.</summary>
        public float Sample(int i, int j)
        {
            if (i < 0 || j < 0 || i >= HeightSize.X || j >= HeightSize.Y) return 0;
            return Height[j * HeightSize.X + i] * (float)LevelPx / HeightScale;
        }

        /// <summary>The map (screen) y where world (<paramref name="x"/>, <paramref name="y"/>) is drawn.</summary>
        public float MapYOf(float x, float y) => y - HeightAt(x, y);

        /// <summary>The world y that the map shows at (<paramref name="x"/>, <paramref name="mapY"/>): the most southern world row
        /// drawn there (the 3/4 view hides what lies behind a rise).</summary>
        public float WorldYOf(float x, float mapY)
        {
            if (Height.Length == 0) return mapY;
            float top = mapY + MaxHeight();
            for (float y = top; y > mapY; y -= 2)
                if (MapYOf(x, y) <= mapY) return y;
            return mapY;
        }

        float _maxHeight = -1;
        float MaxHeight()
        {
            if (_maxHeight < 0)
            {
                int m = 0;
                foreach (var b in Height) m = System.Math.Max(m, b);
                _maxHeight = m * (float)LevelPx / HeightScale;
            }
            return _maxHeight;
        }

        /// <summary>Whether walk cell (<paramref name="cx"/>, <paramref name="cy"/>) is solid in the exported grid.</summary>
        public bool WalkSolid(int cx, int cy) =>
            cx >= 0 && cy >= 0 && cx < WalkSize.X && cy < WalkSize.Y && Walk[cy * WalkSize.X + cx] != 0;
    }
}
