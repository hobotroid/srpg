#nullable enable
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Core.World;
using Saganrpg.World.Objects;

namespace Saganrpg.World
{
    /// <summary>One thing standing up in the Mode 7 world: its pivots of sprites, its shadow, where it stands.</summary>
    public sealed class StandingThing
    {
        public required string Label { get; init; }
        /// <summary>The map actor this stands for; null for a group of tall tiles.</summary>
        public Node2D? Source { get; init; }
        /// <summary>Bottom centre of its picture, in map pixels.</summary>
        public Vector2 Base { get; internal set; }
        public float Width { get; internal set; }
        public float Height { get; internal set; }
        public List<Node3D> Pivots { get; } = new();
        public Sprite3D? Shadow { get; set; }
        public bool SeeThrough { get; internal set; }
        /// <summary>Look C: three pivots that never turn, instead of one that faces the camera.</summary>
        public bool Crossed { get; internal set; }
        /// <summary>The alpha mode its sprites are built with, and go back to after being see-through.</summary>
        public SpriteBase3D.AlphaCutMode SolidCut { get; internal set; } = SpriteBase3D.AlphaCutMode.Discard;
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
        public const float SeeThroughAlpha = 0.35f;

        static ImageTexture? _shadowTexture;

        /// <summary>Look C turns each crossed thing into this many cut-outs, this far apart in rotation.y.</summary>
        public const int CrossedPivots = 3;

        FlightLook _look;
        GameMap _map = null!;
        readonly List<StandingThing> _things = new();

        public IReadOnlyList<StandingThing> Things => _things;

        public static StandingThings Create(GameMap map, FlightLook look)
        {
            var node = new StandingThings { Name = "Standing", _look = look, _map = map };
            node.AddTallTiles(map);
            node.AddActors(map);
            return node;
        }

        public FlightLook Look => _look;

        /// <summary>Changes the look. The things are built again from the map as it is now, so the pivot and shadow counts
        /// are those of a fresh build of that look; the old ones are freed at once.</summary>
        public void SetLook(FlightLook look)
        {
            if (look == _look) return;
            _look = look;
            foreach (var child in GetChildren())
            {
                RemoveChild(child);
                child.Free();
            }
            _things.Clear();
            AddTallTiles(_map);
            AddActors(_map);
        }

        bool Crosses(Node2D? source) => _look == FlightLook.Crossed && (source == null || source is MapObject { Crosses: true });

        /// <summary>The pivots a thing needs in the current look: one that faces the camera, or three crossed cut-outs.</summary>
        int PivotCount(Node2D? source) => Crosses(source) ? CrossedPivots : 1;

        /// <summary>The flight-only picture of a tall tile that was painted to lie on grass. A tile with a file here stands up
        /// as that whole picture instead of its region of the tileset.</summary>
        public static string StandingPicturePath(int atlasX, int atlasY) => $"res://assets/standing/tile_{atlasX}_{atlasY}.png";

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
                thing.Crossed = Crosses(null);
                for (int i = 0; i < PivotCount(null); i++)
                {
                    var pivot = new Node3D { Name = i == 0 ? thing.Label : $"{thing.Label} #{i + 1}", Position = new Vector3(thing.Base.X, 0, thing.Base.Y) };
                    foreach (var t in group.Tiles)
                    {
                        var cutOut = StandingPicturePath(t.AtlasX, t.AtlasY);
                        var sprite = new Sprite3D
                        {
                            PixelSize = 1,
                            TextureFilter = BaseMaterial3D.TextureFilterEnum.Nearest,
                            AlphaCut = SpriteBase3D.AlphaCutMode.Discard,
                            Billboard = BaseMaterial3D.BillboardModeEnum.Disabled,
                            Position = new Vector3(t.CellX * Tile + Tile / 2f - thing.Base.X,
                                (group.MaxCellY - t.CellY) * Tile + Tile / 2f, t.Layer * LayerStep),
                        };
                        if (ResourceLoader.Exists(cutOut)) sprite.Texture = GD.Load<Texture2D>(cutOut);
                        else
                        {
                            sprite.Texture = texture;
                            sprite.RegionEnabled = true;
                            sprite.RegionRect = new Rect2(t.AtlasX * Tile, t.AtlasY * Tile, Tile, Tile);
                        }
                        pivot.AddChild(sprite);
                    }
                    AddChild(pivot);
                    thing.Pivots.Add(pivot);
                }
                thing.Shadow = AddShadow(thing);
                _things.Add(thing);
            }
        }

        /// <summary>One thing per visible actor with a visible picture, except markers, the party and flat objects.</summary>
        void AddActors(GameMap map)
        {
            var party = Game.Instance?.PartyActors;
            foreach (var actor in map.Actors?.GetChildren().OfType<Node2D>() ?? Enumerable.Empty<Node2D>())
            {
                if (!actor.Visible || actor is AirshipObject or MapObject { LiesFlat: true }) continue;
                if (actor is MapCharacter c && party != null && party.Contains(c)) continue;
                var pic = Picture(actor);
                if (pic == null) continue;
                var thing = new StandingThing { Label = actor.Name, Source = actor, Base = pic.Value.Base, Width = pic.Value.Size.X, Height = pic.Value.Size.Y };
                thing.Crossed = Crosses(actor);
                // Painted semi-transparent pixels (the ship's shadow) blend as on the map; opaque ones stay crisp and write depth.
                thing.SolidCut = SpriteBase3D.AlphaCutMode.OpaquePrepass;
                for (int i = 0; i < PivotCount(actor); i++)
                {
                    var pivot = new Node3D { Name = i == 0 ? thing.Label : $"{thing.Label} #{i + 1}" };
                    pivot.AddChild(new Sprite3D
                    {
                        Name = "Picture",
                        PixelSize = 1,
                        TextureFilter = BaseMaterial3D.TextureFilterEnum.Nearest,
                        AlphaCut = thing.SolidCut,
                        Billboard = BaseMaterial3D.BillboardModeEnum.Disabled,
                    });
                    AddChild(pivot);
                    thing.Pivots.Add(pivot);
                }
                if (actor is not MapObject { HasOwnShadow: true }) thing.Shadow = AddShadow(thing);
                Show(thing, pic.Value);
                _things.Add(thing);
            }
        }

        /// <summary>What an actor's picture is on the map right now.</summary>
        readonly record struct Pic(Texture2D Texture, Rect2 Region, bool FlipH, Vector2 Size, Vector2 Base);

        /// <summary>The actor's picture: its child "Sprite", else its first visible Sprite2D or AnimatedSprite2D; null when
        /// there is none to show.</summary>
        static Pic? Picture(Node2D actor)
        {
            Node2D? sprite = actor.GetNodeOrNull<Node2D>("Sprite");
            if (sprite is not (Sprite2D or AnimatedSprite2D))
                sprite = actor.GetChildren().OfType<Node2D>().FirstOrDefault(n => n is Sprite2D or AnimatedSprite2D && n.Visible);
            if (sprite == null || !sprite.Visible) return null;

            Texture2D? texture;
            Rect2 region;
            bool flip, centered;
            Vector2 offset;
            if (sprite is AnimatedSprite2D a)
            {
                if (a.SpriteFrames == null || !a.SpriteFrames.HasAnimation(a.Animation)
                    || a.Frame >= a.SpriteFrames.GetFrameCount(a.Animation)) return null;
                texture = a.SpriteFrames.GetFrameTexture(a.Animation, a.Frame);
                region = default;
                (flip, centered, offset) = (a.FlipH, a.Centered, a.Offset);
            }
            else
            {
                var s = (Sprite2D)sprite;
                texture = s.Texture;
                region = s.RegionEnabled ? s.RegionRect : default;
                if (texture != null && (s.Hframes > 1 || s.Vframes > 1))
                {
                    var whole = region.Size == Vector2.Zero ? texture.GetSize() : region.Size;
                    var cell = new Vector2(whole.X / s.Hframes, whole.Y / s.Vframes);
                    region = new Rect2(region.Position + new Vector2(s.Frame % s.Hframes * cell.X, s.Frame / s.Hframes * cell.Y), cell);
                }
                (flip, centered, offset) = (s.FlipH, s.Centered, s.Offset);
            }
            if (texture == null) return null;
            if (texture is AtlasTexture at && at.Atlas != null)
            {
                region = region.Size == Vector2.Zero ? at.Region : new Rect2(at.Region.Position + region.Position, region.Size);
                texture = at.Atlas;
            }
            if (region.Size == Vector2.Zero) region = new Rect2(Vector2.Zero, texture.GetSize());
            var size = region.Size;
            var topLeft = actor.Position + sprite.Position + (centered ? -size / 2 : Vector2.Zero) + offset;
            return new Pic(texture, region, flip, size, new Vector2(topLeft.X + size.X / 2, topLeft.Y + size.Y));
        }

        /// <summary>Puts a thing's pivot, picture and shadow where and as its picture now is.</summary>
        static void Show(StandingThing thing, Pic pic)
        {
            thing.Base = pic.Base;
            thing.Width = pic.Size.X;
            thing.Height = pic.Size.Y;
            foreach (var pivot in thing.Pivots)
            {
                pivot.Position = new Vector3(pic.Base.X, 0, pic.Base.Y);
                var sprite = (Sprite3D)pivot.GetChild(0);
                sprite.Texture = pic.Texture;
                sprite.RegionEnabled = true;
                sprite.RegionRect = pic.Region;
                sprite.FlipH = pic.FlipH;
                sprite.Position = new Vector3(0, pic.Size.Y / 2, 0);
            }
            if (thing.Shadow is { } shadow)
            {
                float w = 0.9f * pic.Size.X, d = w * 0.5f;
                var tex = shadow.Texture;
                shadow.Position = new Vector3(pic.Base.X, ShadowHeight, pic.Base.Y);
                shadow.Scale = new Vector3(w / tex.GetWidth(), 1, d / tex.GetHeight());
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

        /// <summary>Whether a thing is on show: a tile group always is; an actor's thing is while the actor lives and shows.</summary>
        static bool IsShown(StandingThing thing) =>
            thing.Source == null || (GodotObject.IsInstanceValid(thing.Source) && thing.Source.Visible && thing.Pivots[0].Visible);

        /// <summary>The visible things as obstacles for the flight model.</summary>
        public List<FlightObstacle> Obstacles()
        {
            var list = new List<FlightObstacle>(_things.Count);
            foreach (var thing in _things)
                if (IsShown(thing)) list.Add(new FlightObstacle(thing.Base.X, thing.Base.Y, thing.Width / 2, thing.Height));
            return list;
        }

        /// <summary>Blends a thing's sprites at <see cref="SeeThroughAlpha"/>, or makes them solid again. Alpha below 1 only
        /// shows with AlphaCut disabled (Discard ignores blending), so solid things go back to the mode they were built with (thing.SolidCut).</summary>
        internal static void SetSeeThrough(StandingThing thing, bool seeThrough)
        {
            if (thing.SeeThrough == seeThrough) return;
            thing.SeeThrough = seeThrough;
            var modulate = new Color(1, 1, 1, seeThrough ? SeeThroughAlpha : 1);
            var cut = seeThrough ? SpriteBase3D.AlphaCutMode.Disabled : thing.SolidCut;
            foreach (var pivot in thing.Pivots)
                foreach (var child in pivot.GetChildren())
                    if (child is Sprite3D sprite) { sprite.Modulate = modulate; sprite.AlphaCut = cut; }
        }

        /// <summary>Turns every pivot to face the camera (look A: things never tilt; look C keeps its crossed ones still), and makes things between the camera and
        /// the airship see-through.</summary>
        public void Sync(Vector3 camera, float shipX, float shipY, float altitude)
        {
            foreach (var thing in _things)
            {
                if (thing.Source != null)
                {
                    var pic = GodotObject.IsInstanceValid(thing.Source) && thing.Source.Visible ? Picture(thing.Source) : null;
                    foreach (var pivot in thing.Pivots) pivot.Visible = pic != null;
                    if (thing.Shadow != null) thing.Shadow.Visible = pic != null;
                    if (pic == null) { SetSeeThrough(thing, false); continue; }
                    Show(thing, pic.Value);
                }
                if (thing.Crossed)
                    for (int i = 0; i < thing.Pivots.Count; i++)
                        thing.Pivots[i].Rotation = new Vector3(0, i * Mathf.Pi / CrossedPivots, 0);
                else
                    foreach (var pivot in thing.Pivots)
                        pivot.Rotation = new Vector3(0, Mathf.Atan2(camera.X - thing.Base.X, camera.Z - thing.Base.Y), 0);
                SetSeeThrough(thing, FlightSight.InTheWay(camera.X, camera.Z, shipX, shipY, altitude,
                    new FlightObstacle(thing.Base.X, thing.Base.Y, thing.Width / 2, thing.Height)));
            }
        }
    }
}
