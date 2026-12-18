#nullable enable
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Core.World;

namespace Saganrpg.World
{
    /// <summary>One thing standing up in the Mode 7 world: its pivots of sprites, its shadow, where it stands.</summary>
    public sealed class StandingThing
    {
        public required string Label { get; init; }
        /// <summary>The map actor this stands for; null for a group of tall tiles.</summary>
        public Node2D? Source { get; init; }
        /// <summary>Bottom centre of its picture, in map pixels.</summary>
        public Vector2 Base { get; init; }
        public float Width { get; init; }
        public float Height { get; init; }
        public List<Node3D> Pivots { get; } = new();
        public Sprite3D? Shadow { get; set; }
        public bool SeeThrough { get; internal set; }
    }

    /// <summary>The things that stand up in the flight screen's 3D world: the map's tall tiles (trees, the castle), as
    /// sprites that face the camera, each with a soft shadow on the ground. One map pixel is one 3D unit; map x is
    /// 3D X, map y is 3D Z.</summary>
    public partial class StandingThings : Node3D
    {
        public const int Tile = 48;
        /// <summary>Later layers sit this far in front of earlier ones within a thing.</summary>
        public const float LayerStep = 0.05f;
        public const float ShadowHeight = 0.3f;

        static ImageTexture? _shadowTexture;

        FlightLook _look;
        readonly List<StandingThing> _things = new();

        public IReadOnlyList<StandingThing> Things => _things;

        public static StandingThings Create(GameMap map, FlightLook look)
        {
            var node = new StandingThings { Name = "Standing", _look = look };
            node.AddTallTiles(map);
            return node;
        }

        void AddTallTiles(GameMap map)
        {
            var first = map.GetChildren().OfType<TileMapLayer>().FirstOrDefault();
            var atlas = first?.TileSet?.GetSource(TallTileScan.Source) as TileSetAtlasSource;
            var texture = atlas?.Texture;
            if (texture == null) return;
            foreach (var group in TallTiles.Group(TallTileScan.Entries(map)))
            {
                var thing = new StandingThing
                {
                    Label = $"tiles {group.MinCellX},{group.MinCellY}",
                    Base = new Vector2(group.BaseCentreX(Tile), group.BaseY(Tile)),
                    Width = group.Width(Tile),
                    Height = group.Height(Tile),
                };
                var pivot = new Node3D { Name = thing.Label, Position = new Vector3(thing.Base.X, 0, thing.Base.Y) };
                foreach (var t in group.Tiles)
                    pivot.AddChild(new Sprite3D
                    {
                        Texture = texture,
                        RegionEnabled = true,
                        RegionRect = new Rect2(t.AtlasX * Tile, t.AtlasY * Tile, Tile, Tile),
                        PixelSize = 1,
                        TextureFilter = BaseMaterial3D.TextureFilterEnum.Nearest,
                        AlphaCut = SpriteBase3D.AlphaCutMode.Discard,
                        Billboard = BaseMaterial3D.BillboardModeEnum.Disabled,
                        Position = new Vector3(t.CellX * Tile + Tile / 2f - thing.Base.X,
                            (group.MaxCellY - t.CellY) * Tile + Tile / 2f, t.Layer * LayerStep),
                    });
                AddChild(pivot);
                thing.Pivots.Add(pivot);
                thing.Shadow = AddShadow(thing);
                _things.Add(thing);
            }
        }

        Sprite3D AddShadow(StandingThing thing)
        {
            var tex = ShadowTexture();
            float w = 0.9f * thing.Width, d = w * 0.5f;
            var shadow = new Sprite3D
            {
                Name = thing.Label + " shadow",
                Texture = tex,
                Axis = Vector3.Axis.Y,
                PixelSize = 1,
                Billboard = BaseMaterial3D.BillboardModeEnum.Disabled,
                Position = new Vector3(thing.Base.X, ShadowHeight, thing.Base.Y),
                Scale = new Vector3(w / tex.GetWidth(), 1, d / tex.GetHeight()),
            };
            AddChild(shadow);
            return shadow;
        }

        /// <summary>A soft dark oval, made once in code.</summary>
        static ImageTexture ShadowTexture()
        {
            if (_shadowTexture != null) return _shadowTexture;
            const int w = 64, h = 32;
            var img = Image.CreateEmpty(w, h, false, Image.Format.Rgba8);
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    float dx = (x + 0.5f - w / 2f) / (w / 2f), dy = (y + 0.5f - h / 2f) / (h / 2f);
                    float r = Mathf.Sqrt(dx * dx + dy * dy);
                    img.SetPixel(x, y, new Color(0, 0, 0, 0.5f * Mathf.Clamp((1 - r) / 0.5f, 0, 1)));
                }
            return _shadowTexture = ImageTexture.CreateFromImage(img);
        }

        /// <summary>Turns every pivot to face the camera (look A: things never tilt).</summary>
        public void Sync(Vector3 camera, float shipX, float shipY, float altitude)
        {
            foreach (var thing in _things)
                foreach (var pivot in thing.Pivots)
                    pivot.Rotation = new Vector3(0, Mathf.Atan2(camera.X - thing.Base.X, camera.Z - thing.Base.Y), 0);
        }
    }
}
