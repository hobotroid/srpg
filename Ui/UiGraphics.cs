#nullable enable
using Godot;

namespace Saganrpg.Ui
{
    /// <summary>Tiles, colours and fonts shared by the UI kit (master's GameGraphics / Global.makeText).</summary>
    public static class UiGraphics
    {
        public const int Tile48Size = 48, Tile48PerRow = 17;
        public const int Tile24Size = 24, Tile24PerRow = 34;

        /// <summary>Master's Screen.DEFAULT_BOX_COLOR.</summary>
        public static readonly Color BoxColor = new("#5fa7cd");

        /// <summary>48-px pointer frames, one every <see cref="PointerFrameSeconds"/>.</summary>
        public static readonly int[] PointerFrames = { 323, 324, 325, 324 };
        public const double PointerFrameSeconds = 0.16;

        /// <summary>24-px tile holding the UI bar end caps.</summary>
        public const int BarCapTile = 7;

        public const string UiFontPath = "res://assets/fonts/pixChicago.ttf";
        public const int UiFontSize = 10;
        public const string SmallFontPath = "res://assets/fonts/chicago_normal.ttf";
        public const int SmallFontSize = 8;

        static Texture2D? _tiles48, _tiles24;
        static Font? _uiFont, _smallFont;

        public static Texture2D Tiles48 => _tiles48 ??= GD.Load<Texture2D>("res://assets/tileset.png");
        public static Texture2D Tiles24 => _tiles24 ??= GD.Load<Texture2D>("res://assets/tileset24.png");
        /// <summary>The menu/dialog font (the theme's default font). Use it with <see cref="UiFontSize"/> for layout.</summary>
        public static Font UiFont => _uiFont ??= GD.Load<Font>(UiFontPath);
        public static Font SmallFont => _smallFont ??= GD.Load<Font>(SmallFontPath);

        /// <summary>48-px tile <paramref name="index"/> of tileset.png, master's ((i % 17) * 48, (i / 17) * 48);
        /// <paramref name="size"/> (default one tile) is the region size from that corner.</summary>
        public static AtlasTexture Tile48(int index, Vector2I? size = null) =>
            Region(Tiles48, index, Tile48Size, Tile48PerRow, size ?? new Vector2I(Tile48Size, Tile48Size));

        /// <summary>24-px tile <paramref name="index"/> of tileset24.png.</summary>
        public static AtlasTexture Tile24(int index) =>
            Region(Tiles24, index, Tile24Size, Tile24PerRow, new Vector2I(Tile24Size, Tile24Size));

        static AtlasTexture Region(Texture2D atlas, int index, int tile, int perRow, Vector2I size) => new()
        {
            Atlas = atlas,
            Region = new Rect2((index % perRow) * tile, (index / perRow) * tile, size.X, size.Y),
            FilterClip = true, // no bleed from the next tile at fractional scales
        };
    }
}
