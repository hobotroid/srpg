#nullable enable
using Godot;
using Saganrpg.Core;

namespace Saganrpg.World
{
    /// <summary>A pre-rendered world area on a map (<see cref="WorldAreaData"/>): when the map activates it draws the ground,
    /// makes the walk grid the map's solid cells, and puts every standing thing on the map as a picture in Actors, sorted
    /// with the party by its foot, with a blocker at its foot. Map pixels are the area's ground pixels.</summary>
    public partial class WorldArea : Node2D
    {
        public const string NodeName = "WorldArea";

        [Export] public WorldAreaData? Data { get; set; }

        /// <summary>The standing things, in Actors (null until <see cref="Activate"/>).</summary>
        public Node2D? Things { get; private set; }

        /// <summary>Kind codes in <see cref="WorldAreaData.SpriteMeta"/>.</summary>
        public const int KindUpright = 0, KindBuilding = 1;
        /// <summary>Upright things shorter than this (px) don't block: grass tufts, stones.</summary>
        public const int MinBlockingHeight = 14;
        /// <summary>How deep an upright thing's blocker is, up from its anchor.</summary>
        public const int TrunkDepth = 12;

        public void Activate(GameMap map)
        {
            var d = Data;
            if (d == null) { GD.PushError($"{map.MapName}: WorldArea has no data"); return; }
            if (d.Ground != null)
                AddChild(new Sprite2D { Name = "Ground", Texture = d.Ground, Centered = false });

            var solid = new bool[d.WalkSize.X * d.WalkSize.Y];
            for (int i = 0; i < solid.Length && i < d.Walk.Length; i++) solid[i] = d.Walk[i] != 0;
            map.Collision.SetGrid(d.Cell, d.WalkSize.X, d.WalkSize.Y, solid);

            var actors = map.Actors;
            if (actors == null) { GD.PushError($"{map.MapName}: no Actors for the world's things"); return; }
            for (int i = 0; i < d.ObjectCount; i++)
            {
                var (si, x, y, _) = Object(d, i);
                if (si < 0 || si >= d.Sprites.Count) continue;
                var (ax, ay, _, _, _, _) = Meta(d, si);
                // Actors y-sorts by position and a character's position is its top-left (feet 48 px lower): sit the
                // picture 48 px above its anchor so it sorts against the party by where it touches the ground.
                actors.AddChild(new Sprite2D
                {
                    Name = $"Thing{i}",
                    Texture = d.Sprites[si],
                    Centered = false,
                    Position = new Vector2(x, y - 48),
                    Offset = new Vector2(-ax, 48 - ay),
                });
                if (BlockerOf(d, i) is { } r) map.Collision.SetGridRect(r);
            }
        }

        public static (int Sprite, int X, int Y, int Depth) Object(WorldAreaData d, int i)
        {
            int o = i * WorldAreaData.ObjectStride;
            return (d.Objects[o], d.Objects[o + 1], d.Objects[o + 2], d.Objects[o + 3]);
        }

        public static (int Ax, int Ay, int FootW, int FootD, int Height, int Kind) Meta(WorldAreaData d, int si)
        {
            int m = si * WorldAreaData.MetaStride;
            var a = d.SpriteMeta;
            return (a[m], a[m + 1], a[m + 2], a[m + 3], a[m + 4], a[m + 5]);
        }

        /// <summary>What thing <paramref name="i"/> blocks, in map px: a building its whole footprint (centred on the anchor,
        /// running north from it), an upright thing a strip at its foot; gates and low things nothing.</summary>
        public static RectI? BlockerOf(WorldAreaData d, int i)
        {
            var (si, x, y, _) = Object(d, i);
            var (_, _, fw, fd, height, kind) = Meta(d, si);
            string name = si < d.SpriteNames.Length ? d.SpriteNames[si] : "";
            if (name.Contains("gate")) return null;
            if (kind == KindBuilding)
                return new RectI(x - fw * 24, y - fd * 48, fw * 48, fd * 48);
            if (height < MinBlockingHeight) return null;
            // fences and walls stand in a row a tile apart: block the whole tile, so the row has no gaps
            int w = name.StartsWith("fence") || name.StartsWith("wall") ? fw * 48 : Mathf.Max(16, fw * 48 - 24);
            return new RectI(x - w / 2, y - TrunkDepth, w, TrunkDepth);
        }
    }
}
