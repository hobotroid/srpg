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
            for (int j = 0; j < d.ChunkCount.Y; j++)
                for (int i = 0; i < d.ChunkCount.X; i++)
                {
                    int k = j * d.ChunkCount.X + i;
                    if (k >= d.Chunks.Count) break;
                    AddChild(new Sprite2D
                    {
                        Name = $"Ground_{i}_{j}",
                        Texture = d.Chunks[k],
                        Centered = false,
                        Position = new Vector2(i * d.ChunkSize.X, j * d.ChunkSize.Y),
                    });
                }

            var solid = new bool[d.WalkSize.X * d.WalkSize.Y];
            for (int i = 0; i < solid.Length && i < d.Walk.Length; i++) solid[i] = d.Walk[i] != 0;
            map.Collision.SetGrid(d.Cell, d.WalkSize.X, d.WalkSize.Y, solid);

            var actors = map.Actors;
            if (actors == null) { GD.PushError($"{map.MapName}: no Actors for the world's things"); return; }
            // the things go in buckets (y-sorted with the party, as if they were Actors' own children); only the buckets
            // near the view are shown, so a whole world of things costs no more than a screenful
            _bucketsX = Mathf.Max(1, Mathf.CeilToInt(d.Size.X / (float)BucketSize));
            _bucketsY = Mathf.Max(1, Mathf.CeilToInt(d.Size.Y / (float)BucketSize));
            _buckets = new Node2D[_bucketsX * _bucketsY];
            for (int k = 0; k < _buckets.Length; k++)
            {
                _buckets[k] = new Node2D { Name = $"Things_{k % _bucketsX}_{k / _bucketsX}", YSortEnabled = true };
                actors.AddChild(_buckets[k]);
            }
            for (int i = 0; i < d.ObjectCount; i++)
            {
                var (si, x, y, _) = Object(d, i);
                if (si < 0 || si >= d.Sprites.Count) continue;
                var (ax, ay, _, _, _, _) = Meta(d, si);
                int bx = Mathf.Clamp(x / BucketSize, 0, _bucketsX - 1), by = Mathf.Clamp(y / BucketSize, 0, _bucketsY - 1);
                // Actors y-sorts by position and a character's position is its top-left (feet 48 px lower): sit the
                // picture 48 px above its anchor so it sorts against the party by where it touches the ground.
                _buckets[by * _bucketsX + bx].AddChild(new Sprite2D
                {
                    Name = $"Thing{i}",
                    Texture = d.Sprites[si],
                    Centered = false,
                    Position = new Vector2(x, y - 48),
                    Offset = new Vector2(-ax, 48 - ay),
                });
                if (BlockerOf(d, i) is { } r) map.Collision.SetGridRect(r);
            }
            ShowNearView();
        }

        /// <summary>Things are bucketed in squares of this many px; a bucket shows while it is within one bucket of the view
        /// (pictures reach up to a bucket beyond their anchor's square).</summary>
        public const int BucketSize = 960;
        Node2D[] _buckets = System.Array.Empty<Node2D>();
        int _bucketsX, _bucketsY;

        /// <summary>The thing buckets, row by row.</summary>
        public System.Collections.Generic.IReadOnlyList<Node2D> Buckets => _buckets;

        /// <summary>Thing <paramref name="i"/>'s picture on the map, or null.</summary>
        public Sprite2D? ThingNode(int i)
        {
            if (Data == null || i < 0 || i >= Data.ObjectCount) return null;
            var (_, x, y, _) = Object(Data, i);
            int bx = Mathf.Clamp(x / BucketSize, 0, _bucketsX - 1), by = Mathf.Clamp(y / BucketSize, 0, _bucketsY - 1);
            return _buckets.Length == 0 ? null : _buckets[by * _bucketsX + bx].GetNodeOrNull<Sprite2D>($"Thing{i}");
        }

        public override void _Process(double delta) => ShowNearView();

        /// <summary>Shows the buckets within one bucket of what the view shows of the map, hides the rest.</summary>
        public void ShowNearView()
        {
            if (_buckets.Length == 0 || !IsInsideTree()) return;
            var view = GetGlobalTransformWithCanvas().AffineInverse() * GetViewportRect();
            int x0 = Mathf.FloorToInt(view.Position.X / BucketSize) - 1, x1 = Mathf.FloorToInt(view.End.X / BucketSize) + 1;
            int y0 = Mathf.FloorToInt(view.Position.Y / BucketSize) - 1, y1 = Mathf.FloorToInt(view.End.Y / BucketSize) + 1;
            for (int k = 0; k < _buckets.Length; k++)
            {
                int bx = k % _bucketsX, by = k / _bucketsX;
                bool on = bx >= x0 && bx <= x1 && by >= y0 && by <= y1;
                if (_buckets[k].Visible != on) _buckets[k].Visible = on;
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
