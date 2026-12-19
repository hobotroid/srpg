#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;
using Saganrpg.Ui;
using Saganrpg.World.Objects;

namespace Saganrpg.World
{
    /// <summary>The Mode 7 flight (master's startMode7 / Awesome.as, plus the landing master never wrote): the current
    /// map as a textured ground plane in its own 3D world, the airship and its shadow as sprites, a perspective camera
    /// behind the airship. It opens with the airship on its spot, rising for a second before the keys work. Up/Down fly
    /// forward and back, Left/Right turn, PageUp/PageDown climb and descend. X sinks the airship onto the spot under it
    /// (a second, keys ignored) and then lands it there, if the airship and the leader's feet just below it are clear; otherwise the
    /// shadow is red and nothing happens. Landing is the only way out.
    /// On a pre-rendered world area (<see cref="WorldArea"/>) the ground is the area's picture and every standing thing is a
    /// billboard; with <see cref="Game.RaisedLand"/> (the debug menu, also open over the flight) the land itself rises by the
    /// area's height map, and the airship flies in world space (the map point under it is found through the height map).</summary>
    public partial class FlightScreen : Screen
    {
        public const string SkyPath = "res://assets/gfx/blue_sky_with_clouds.jpg";
        public const string TilesetPath = "res://assets/tileset.png";
        /// <summary>Master tile 136 (the airship) and tile 153 (its shadow) in the tileset.</summary>
        public static readonly Rect2 AirshipRegion = new(0, 384, 48, 48), ShadowRegion = new(0, 432, 48, 48);
        /// <summary>The camera looks along the heading, pitched <see cref="CameraPitch"/> degrees down, from
        /// (<see cref="CameraBehind"/> + altitude) px behind the airship and <see cref="CameraAbove"/> px above it, so the
        /// horizon, the airship and its shadow are all in view at every altitude.</summary>
        public const float CameraFov = 60, CameraPitch = 20, CameraBehind = 200, CameraAbove = 40, CameraNear = 1, CameraFar = 10000;
        public const float ShadowHeight = 0.5f;

        static readonly StringName MoveUp = "move_up", MoveDown = "move_down", MoveLeft = "move_left",
            MoveRight = "move_right", FlyUp = "fly_up", FlyDown = "fly_down";

        /// <summary>The shadow textures, made once from the tileset's real pixels (never the headless blanks).</summary>
        static (Texture2D Clear, Texture2D Blocked)? _shadowCache;
        /// <summary>Each map's rendered ground, by map name: the tiles never change at runtime. Only real renders
        /// are cached (never the headless placeholder).</summary>
        static readonly Dictionary<string, ImageTexture> GroundCache = new();

        /// <summary>Tests: whether a real ground render of <paramref name="mapName"/> is cached.</summary>
        public static bool GroundCached(string mapName) => GroundCache.ContainsKey(mapName);

        /// <summary>Tests: forget the cached grounds, so the next takeoff renders again.</summary>
        public static void ClearGroundCache() => GroundCache.Clear();

        AirshipObject _airship = null!;
        GameMap _map = null!;
        bool _landed;
        /// <summary>The map's world area and its data, if the map is one; null otherwise.</summary>
        WorldAreaData? _area;
        bool _raised;
        /// <summary>Raised land: the height the airship's altitude counts from (eases toward the ground under it).</summary>
        float _shipBase;
        /// <summary>Each world area's raised ground mesh, by its resource path (the heights never change).</summary>
        static readonly Dictionary<string, ArrayMesh> ReliefCache = new();
        /// <summary>The sky, the 3D view (rendered offscreen at the window's real pixels) and the picture of it on the
        /// screen; null until <see cref="OnOpened"/> builds them.</summary>
        TextureRect? _sky, _shown;
        SubViewport? _viewport;

        public FlightModel Model { get; private set; } = null!;
        /// <summary>True while X would not land here (the shadow is red).</summary>
        public bool LandingBlocked { get; private set; }
        public Sprite3D AirshipSprite { get; private set; } = null!;
        public Sprite3D Shadow { get; private set; } = null!;
        public Camera3D Camera { get; private set; } = null!;
        Texture2D _shadowClear = null!, _shadowBlocked = null!;
        /// <summary>True while the shadow shows its red (landing blocked) texture.</summary>
        public bool ShadowShowsBlocked => Shadow.Texture == _shadowBlocked;
        /// <summary>The ground texture; a 1×1 placeholder until the map has been rendered (or for good, headless).</summary>
        public MeshInstance3D Ground { get; private set; } = null!;
        /// <summary>The world area's standing things as billboards; null on other maps.</summary>
        public Node3D? Things { get; private set; }
        /// <summary>True while the land is raised (a world area with <see cref="Game.RaisedLand"/> on).</summary>
        public bool RaisedLand => _raised;
        /// <summary>The map point under the airship's centre (in raised land, found through the height map).</summary>
        public Vector2 MapPoint => _raised && _area != null ? new Vector2(Model.X, _area.MapYOf(Model.X, Model.Y)) : new Vector2(Model.X, Model.Y);
        /// <summary>The map's tall tiles standing up in the 3D world.</summary>
        public StandingThings Standing { get; private set; } = null!;

        public static FlightScreen Create(AirshipObject airship) =>
            new() { Name = "FlightScreen", _airship = airship };

        Game Game => Game.Instance!;
        MapCharacter Leader => Game.Leader!;

        public override void OnOpened()
        {
            _map = Game.CurrentMap!;
            if (Game.MapHost is CanvasItem host) host.Visible = false;
            foreach (var a in Game.PartyActors) a.Visible = false;

            var leader = Leader;
            if (_airship.CollisionHandle != 0) _map.Collision.Remove(_airship.CollisionHandle);
            _airship.CollisionHandle = 0;
            if (leader.CollisionHandle != 0) _map.Collision.Remove(leader.CollisionHandle);
            leader.CollisionHandle = 0;
            _airship.Visible = false;

            _area = _map.Area?.Data;
            _raised = _area != null && _area.Height.Length > 0 && Game.RaisedLand;
            var rect = _airship.BlockerRect;
            Model = ModelAt(rect.X + FlightModel.Half, rect.Y + FlightModel.Half, 0, 0, onTheGround: true);
            BuildView();
            _shipBase = GroundUnderShip();
            Refresh();
            if (_area?.Flight != null) SetGround(_area.Flight);
            else if (GroundCache.TryGetValue(_map.MapName, out var ground)) SetGround(ground);
            else _ = RenderGround();
        }

        /// <summary>A flight model over map point (<paramref name="x"/>, <paramref name="y"/>): in raised land its y is the world y
        /// the map shows there, and it ranges over the height map's world.</summary>
        FlightModel ModelAt(float x, float y, float heading, float altitude, bool onTheGround = false)
        {
            int w = _map.PixelSize.X, h = _map.PixelSize.Y;
            if (_raised && _area != null)
            {
                (w, h) = (_area.WorldSize.X, _area.WorldSize.Y);
                y = _area.WorldYOf(x, y);
            }
            return onTheGround ? FlightModel.OnTheGround(x, y, w, h, heading) : new FlightModel(x, y, w, h, heading, altitude);
        }

        /// <summary>Raised land: the highest ground under the airship's footprint; otherwise 0.</summary>
        float GroundUnderShip()
        {
            if (!_raised || _area == null) return 0;
            float x = Model.X, y = Model.Y, h = FlightModel.Half, m = 0;
            foreach (var (dx, dy) in new[] { (0f, 0f), (-h, -h), (h, -h), (-h, h), (h, h) })
                m = Mathf.Max(m, _area.HeightAt(x + dx, y + dy));
            return m;
        }

        /// <summary>Raises the land or lays it flat, in flight: the airship stays over the same map point, heading and altitude.</summary>
        public void SetRaisedLand(bool on)
        {
            Game.RaisedLand = on;
            if (_area == null || _area.Height.Length == 0) return;
            var p = MapPoint;
            _raised = on;
            Model = ModelAt(p.X, p.Y, Model.Heading, Model.Altitude);
            BuildGroundMesh();
            PlaceThings();
            _shipBase = GroundUnderShip();
            Refresh();
            DebugLog.Write($"Raised land {(on ? "on" : "off")}");
        }

        void SetGround(Texture2D texture)
        {
            if (Ground.MaterialOverride is StandardMaterial3D material) material.AlbedoTexture = texture;
        }

        protected override bool FullView => true;

        /// <summary>The sky covers the view; the 3D view renders at the window's real pixels (so it is as sharp as the
        /// window allows) and its picture is scaled onto the whole view.</summary>
        protected override void LayOut(Vector2 view)
        {
            if (_sky == null || _shown == null) return; // not built yet: OnOpened builds the view after the screen enters the tree
            _sky.Position = Vector2.Zero;
            _sky.Size = view;
            _shown.Position = Vector2.Zero;
            _shown.Size = view;
            FitViewportToWindow();
        }

        /// <summary>The view size can stay the same while the window changes (1280x720 to 1920x1080 are both 853x480):
        /// the 3D view follows the window itself.</summary>
        void FitViewportToWindow()
        {
            if (_viewport != null && IsInsideTree()) _viewport.Size = GetTree().Root.Size;
        }

        public override void _EnterTree()
        {
            base._EnterTree();
            GetTree().Root.SizeChanged += FitViewportToWindow;
        }

        void BuildView()
        {
            int w = _map.PixelSize.X, h = _map.PixelSize.Y;
            _sky = new TextureRect
            {
                Name = "Sky",
                Texture = GD.Load<Texture2D>(SkyPath),
                ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
                StretchMode = TextureRect.StretchModeEnum.KeepAspectCovered,
                MouseFilter = MouseFilterEnum.Ignore,
            };
            AddChild(_sky);
            var view = new SubViewport
            {
                Name = "Viewport",
                OwnWorld3D = true,
                TransparentBg = true,
                RenderTargetUpdateMode = SubViewport.UpdateMode.Always,
            };
            _viewport = view;
            AddChild(view);
            _shown = new TextureRect
            {
                Name = "View",
                Texture = view.GetTexture(),
                ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
                StretchMode = TextureRect.StretchModeEnum.Scale,
                MouseFilter = MouseFilterEnum.Ignore,
            };
            AddChild(_shown);
            LayOut(Size);

            Ground = new MeshInstance3D { Name = "Ground" };
            view.AddChild(Ground);
            BuildGroundMesh();
            view.AddChild(new MeshInstance3D
            {
                Name = "Beyond",
                Mesh = new PlaneMesh { Size = new Vector2(3 * w, 3 * h) },
                Position = new Vector3(w / 2f, -1, h / 2f),
                MaterialOverride = new StandardMaterial3D
                {
                    ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                    AlbedoColor = _area != null ? BeyondWorld : Colors.Black,
                },
            });

            Standing = StandingThings.Create(_map, DebugKeys.DebugBuild ? Game.FlightLook : FlightLook.FaceYou);
            view.AddChild(Standing);

            var tileset = GD.Load<Texture2D>(TilesetPath);
            AirshipSprite = new Sprite3D
            {
                Name = "Airship",
                Texture = tileset,
                RegionEnabled = true,
                RegionRect = AirshipRegion,
                Billboard = BaseMaterial3D.BillboardModeEnum.Enabled,
                PixelSize = 1,
                TextureFilter = BaseMaterial3D.TextureFilterEnum.Nearest,
            };
            view.AddChild(AirshipSprite);
            (_shadowClear, _shadowBlocked) = ShadowTextures(tileset);
            Shadow = new Sprite3D
            {
                Name = "Shadow",
                Texture = _shadowClear,
                Axis = Vector3.Axis.Y,
                Billboard = BaseMaterial3D.BillboardModeEnum.Disabled,
                PixelSize = 1,
                TextureFilter = BaseMaterial3D.TextureFilterEnum.Nearest,
            };
            view.AddChild(Shadow);
            if (_area != null)
            {
                Things = new Node3D { Name = "Things" };
                view.AddChild(Things);
                PlaceThings();
            }

            Camera = new Camera3D
            {
                Name = "Camera",
                Projection = Camera3D.ProjectionType.Perspective,
                Fov = CameraFov,
                Near = CameraNear,
                Far = CameraFar,
                Current = true,
            };
            view.AddChild(Camera);
        }

        /// <summary>The ground: a flat plane with the map's picture, or in raised land the area's height-mapped mesh, its picture
        /// drawn by <see cref="ReliefShader"/>.</summary>
        void BuildGroundMesh()
        {
            int w = _map.PixelSize.X, h = _map.PixelSize.Y;
            var picture = (Ground.MaterialOverride as StandardMaterial3D)?.AlbedoTexture
                ?? (Ground.MaterialOverride as ShaderMaterial)?.GetShaderParameter("ground").As<Texture2D>()
                ?? _area?.Flight ?? Placeholder();
            if (_raised && _area != null)
            {
                Ground.Mesh = ReliefMesh(_area);
                Ground.Position = Vector3.Zero;
                var material = new ShaderMaterial { Shader = ReliefShaderCache ??= new Shader { Code = ReliefShader } };
                material.SetShaderParameter("ground", picture);
                Ground.MaterialOverride = material;
                return;
            }
            Ground.Mesh = new PlaneMesh { Size = new Vector2(w, h) };
            Ground.Position = new Vector3(w / 2f, 0, h / 2f);
            Ground.MaterialOverride = new StandardMaterial3D
            {
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                TextureFilter = BaseMaterial3D.TextureFilterEnum.NearestWithMipmaps,
                AlbedoTexture = picture,
            };
        }

        static Shader? ReliefShaderCache;

        /// <summary>The raised ground's shader: the mesh's UV says which map pixel draws each point (see <see cref="ReliefMesh"/>);
        /// faces turned east, west or north are shaded for the light from the upper left (west faces catch it).</summary>
        public const string ReliefShader = @"
shader_type spatial;
render_mode unshaded, cull_disabled;
uniform sampler2D ground : source_color, filter_nearest_mipmap, repeat_disable;
varying vec3 wpos;
void vertex() { wpos = VERTEX; }
void fragment() {
    vec3 n = normalize(cross(dFdx(wpos), dFdy(wpos)));
    if (n.y < 0.0) n = -n;
    float steep = smoothstep(0.35, 0.6, 1.0 - n.y);
    float south = smoothstep(0.1, 0.5, n.z / max(length(n.xz), 1e-4));
    float shade = n.x < 0.0 ? 0.97 : 0.82;
    if (n.z < -0.3 * abs(n.x)) shade = 0.76;
    ALBEDO = texture(ground, UV).rgb * mix(1.0, shade, steep * (1.0 - south));
}";

        /// <summary>A quad whose corners differ by less than this (px) is ground, not a wall.</summary>
        const float WallRise = 20;

        /// <summary>The area's height map as a mesh in world space (x, height, world y), one vertex per sample; each vertex's UV is the
        /// map pixel that draws it, (x, y - height), so ground and south faces show what the 3/4 map painted. Faces turned east, west
        /// or north were never painted: their quads get their own corners, mapped onto the south face of the same rise at the same
        /// depth below its rim (found by walking south from the quad's top corner). Quads the map's picture doesn't reach are left
        /// out. Built once per area.</summary>
        static ArrayMesh ReliefMesh(WorldAreaData d)
        {
            string key = d.ResourcePath;
            if (key.Length > 0 && ReliefCache.TryGetValue(key, out var cached)) return cached;
            int nx = d.HeightSize.X, ny = d.HeightSize.Y, step = d.HStep;
            float pw = d.Size.X, ph = d.Size.Y;
            var verts = new List<Vector3>(nx * ny + 4096);
            var uvs = new List<Vector2>(nx * ny + 4096);
            for (int j = 0; j < ny; j++)
                for (int i = 0; i < nx; i++)
                {
                    float z = d.Sample(i, j), x = i * step, y = j * step;
                    verts.Add(new Vector3(x, z, y));
                    uvs.Add(new Vector2(x / pw, (y - z) / ph));
                }
            var indices = new List<int>(nx * ny * 6);
            Span<(int I, int J)> corner = stackalloc (int, int)[4];
            for (int j = 0; j < ny - 1; j++)
                for (int i = 0; i < nx - 1; i++)
                {
                    int a = j * nx + i, b = a + 1, c = a + nx, e = c + 1;
                    if (uvs[a].Y < 0 || uvs[b].Y < 0 || uvs[c].Y < 0 || uvs[e].Y < 0
                        || uvs[a].Y > 1 || uvs[b].Y > 1 || uvs[c].Y > 1 || uvs[e].Y > 1) continue;
                    float za = verts[a].Y, zb = verts[b].Y, zc = verts[c].Y, ze = verts[e].Y;
                    float hi = Mathf.Max(Mathf.Max(za, zb), Mathf.Max(zc, ze)), lo = Mathf.Min(Mathf.Min(za, zb), Mathf.Min(zc, ze));
                    float gx = (zb + ze - za - zc) / 2, gy = (zc + ze - za - zb) / 2;
                    bool painted = hi - lo < WallRise || gy < -0.5f * Mathf.Abs(gx);   // ground, or a south face
                    // split along the diagonal whose ends are nearer in height, so a stepped contour is cut on the diagonal
                    // instead of standing up as a row of spikes
                    bool alongAE = Mathf.Abs(za - ze) < Mathf.Abs(zb - zc);
                    if (painted || SideUvs(d, i, j, hi, Mathf.Abs(gx) > Mathf.Abs(gy)) is not { } side)
                    {
                        indices.AddRange(alongAE ? new[] { a, b, e, a, e, c } : new[] { a, b, c, b, e, c });
                        continue;
                    }
                    int first = verts.Count;
                    corner[0] = (i, j); corner[1] = (i + 1, j); corner[2] = (i, j + 1); corner[3] = (i + 1, j + 1);
                    for (int k = 0; k < 4; k++)
                    {
                        var (ci, cj) = corner[k];
                        var v = verts[cj * nx + ci];
                        verts.Add(v);
                        uvs.Add(side(ci, cj, v.Y));
                    }
                    indices.AddRange(alongAE
                        ? new[] { first, first + 1, first + 3, first, first + 3, first + 2 }
                        : new[] { first, first + 1, first + 2, first + 1, first + 3, first + 2 });
                }
            var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = verts.ToArray();
            arrays[(int)Mesh.ArrayType.TexUV] = uvs.ToArray();
            arrays[(int)Mesh.ArrayType.Index] = indices.ToArray();
            var mesh = new ArrayMesh();
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
            if (key.Length > 0) ReliefCache[key] = mesh;
            return mesh;
        }

        /// <summary>For a wall quad at (<paramref name="i"/>, <paramref name="j"/>) turned east, west or north, rising to
        /// <paramref name="top"/>: a map for its corners onto the south face of the same rise (the column inside the rise that holds
        /// the quad's top, walked south to the rim), the same depth below the rim, kept above that face's foot. East and west faces
        /// slide along the face a little with their world y, so they show its rock rather than one stretched column. Null when the
        /// walk finds no rim.</summary>
        static Func<int, int, float, Vector2>? SideUvs(WorldAreaData d, int i, int j, float top, bool eastWest)
        {
            int ti = i, tj = j;
            foreach (var (ci, cj) in new[] { (i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1) })
                if (d.Sample(ci, cj) >= top - 0.5f) { ti = ci; tj = cj; break; }
            const int MaxWalk = 160;
            int rim = -1;
            for (int k = tj + 1; k < Math.Min(d.HeightSize.Y, tj + MaxWalk); k++)
                if (d.Sample(ti, k) < top - WallRise) { rim = k - 1; break; }
            if (rim < 0) return null;
            int step = d.HStep;
            float pw = d.Size.X, ph = d.Size.Y;
            float rimY = rim * step, footMap = (rim + 1) * step - d.Sample(ti, rim + 1);
            return (ci, cj, z) =>
            {
                float u = eastWest ? ti * step + (cj % 4) * 6 : ci * step;
                float v = Mathf.Min(rimY - z, footMap - 1);
                return new Vector2(u / pw, v / ph);
            };
        }

        /// <summary>Each picture's billboard: a quad with its anchor at the origin, and its material (faded in front of the camera).</summary>
        (QuadMesh Mesh, StandardMaterial3D Material)[]? _billboards;
        float _fadeFor = -1;

        /// <summary>Per thing: its picture's batch and its instance there.</summary>
        (int Batch, int Instance)[]? _thingSlots;
        MultiMesh[]? _batches;

        /// <summary>Stands every thing of the world area up as a billboard at its anchor: on the flat map at its map point, in
        /// raised land at its world point and height. Things that share a picture are drawn as one batch (a MultiMesh).</summary>
        void PlaceThings()
        {
            if (Things == null || _area == null) return;
            var d = _area;
            if (_billboards == null)
            {
                int n = d.Sprites.Count;
                _billboards = new (QuadMesh, StandardMaterial3D)[n];
                var counts = new int[n];
                _thingSlots = new (int, int)[d.ObjectCount];
                for (int i = 0; i < d.ObjectCount; i++)
                {
                    int si = WorldArea.Object(d, i).Sprite;
                    _thingSlots[i] = si >= 0 && si < n ? (si, counts[si]++) : (-1, -1);
                }
                _batches = new MultiMesh[n];
                for (int si = 0; si < n; si++)
                {
                    var tex = d.Sprites[si];
                    var (ax, ay, _, _, _, _) = WorldArea.Meta(d, si);
                    float w = tex.GetWidth(), h = tex.GetHeight();
                    var material = new StandardMaterial3D
                    {
                        ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                        AlbedoTexture = tex,
                        Transparency = BaseMaterial3D.TransparencyEnum.AlphaScissor,
                        AlphaScissorThreshold = 0.5f,
                        BillboardMode = BaseMaterial3D.BillboardModeEnum.FixedY,
                        TextureFilter = BaseMaterial3D.TextureFilterEnum.NearestWithMipmaps,
                        CullMode = BaseMaterial3D.CullModeEnum.Disabled,
                        DistanceFadeMode = BaseMaterial3D.DistanceFadeModeEnum.PixelDither,
                    };
                    var quad = new QuadMesh { Size = new Vector2(w, h), CenterOffset = new Vector3(w / 2 - ax, ay - h / 2, 0), Material = material };
                    _billboards[si] = (quad, material);
                    if (counts[si] == 0) continue;
                    var batch = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = quad, InstanceCount = counts[si] };
                    _batches[si] = batch;
                    Things.AddChild(new MultiMeshInstance3D { Name = $"Things{si}", Multimesh = batch });
                }
            }
            for (int i = 0; i < d.ObjectCount; i++)
            {
                var (batch, instance) = _thingSlots![i];
                if (batch < 0) continue;
                _batches![batch].SetInstanceTransform(instance, new Transform3D(Basis.Identity, ThingPosition(i)));
            }
        }

        /// <summary>Where thing <paramref name="i"/> of the world area stands in the view now (its anchor).</summary>
        public Vector3 ThingPosition(int i)
        {
            var (_, x, y, depth) = WorldArea.Object(_area!, i);
            return _raised ? new Vector3(x, depth - y, depth) : new Vector3(x, 0, y);
        }

        /// <summary>Tests: the anchor thing <paramref name="i"/>'s billboard is drawn at, read back from its batch.</summary>
        public Vector3? DrawnThingPosition(int i) =>
            _thingSlots is { } slots && slots[i].Batch >= 0 ? _batches![slots[i].Batch].GetInstanceTransform(slots[i].Instance).Origin : null;

        /// <summary>How many billboards the view draws.</summary>
        public int ThingCount => _batches?.Where(b => b != null).Sum(b => b.InstanceCount) ?? 0;

        /// <summary>Things between the camera and the airship fade out (dithered), so a forest under the camera doesn't fill the
        /// view: hidden nearer than <see cref="FadeNear"/> of the camera's distance to the airship, whole beyond <see cref="FadeFar"/>.</summary>
        public const float FadeNear = 0.6f, FadeFar = 0.85f;

        void FadeThings(float shipDistance)
        {
            if (_billboards == null || Mathf.Abs(shipDistance - _fadeFor) < 1) return;
            _fadeFor = shipDistance;
            foreach (var (_, material) in _billboards)
            {
                material.DistanceFadeMinDistance = shipDistance * FadeNear;
                material.DistanceFadeMaxDistance = shipDistance * FadeFar;
            }
        }

        /// <summary>The shadow tile as it is, and a copy with every pixel's colour set to red (alpha kept): the black
        /// tile can't be reddened by modulate. Made once and cached. Without the tileset's pixels (headless), two
        /// blank 48x48 stand-ins, made afresh each time (not cached).</summary>
        static (Texture2D Clear, Texture2D Blocked) ShadowTextures(Texture2D tileset)
        {
            if (_shadowCache is { } cached) return cached;
            var size = new Vector2I((int)ShadowRegion.Size.X, (int)ShadowRegion.Size.Y);
            var sheet = tileset.GetImage();
            Image clear;
            bool real = sheet != null && !sheet.IsEmpty();
            if (!real)
            {
                DebugLog.Write("FlightScreen: no tileset pixels (headless renderer?); blank shadow textures");
                clear = Image.CreateEmpty(size.X, size.Y, false, Image.Format.Rgba8);
            }
            else
            {
                if (sheet!.IsCompressed()) sheet.Decompress();
                clear = sheet.GetRegion(new Rect2I((Vector2I)ShadowRegion.Position, size));
                clear.Convert(Image.Format.Rgba8);
            }
            var red = (Image)clear.Duplicate();
            for (int y = 0; y < size.Y; y++)
                for (int x = 0; x < size.X; x++)
                    red.SetPixel(x, y, new Color(1, 0, 0, clear.GetPixel(x, y).A));
            (Texture2D, Texture2D) textures = (ImageTexture.CreateFromImage(clear), ImageTexture.CreateFromImage(red));
            if (real) _shadowCache = textures;
            return textures;
        }

        static ImageTexture Placeholder()
        {
            var img = Image.CreateEmpty(1, 1, false, Image.Format.Rgba8);
            img.Fill(Colors.DarkGreen);
            return ImageTexture.CreateFromImage(img);
        }

        /// <summary>Draws the map's tile layers (no actors) once in an offscreen viewport, puts the picture on the
        /// ground and caches it for the next takeoff from this map. The screen may close (and be freed) before the
        /// frame is drawn: then nothing happens. Its task is discarded, so every error is reported here.</summary>
        async Task RenderGround()
        {
            try { await RenderGroundUnsafe(); }
            catch (Exception e) { GD.PushError($"FlightScreen: ground render failed: {e}"); }
        }

        async Task RenderGroundUnsafe()
        {
            var name = _map.MapName;
            var path = $"res://maps/{name}.tscn";
            if (!ResourceLoader.Exists(path)) { DebugLog.Write($"FlightScreen: no map scene {path}; flat ground"); return; }
            var capture = new SubViewport
            {
                Name = "GroundCapture",
                Size = _map.PixelSize,
                RenderTargetUpdateMode = SubViewport.UpdateMode.Once,
                Disable3D = true,
            };
            var copy = GD.Load<PackedScene>(path).Instantiate<GameMap>();
            if (copy.Actors is { } actors) actors.Visible = false;
            TallTileScan.LiftFromGround(copy);   // tall tiles stand up as sprites instead
            capture.AddChild(copy);
            AddChild(capture);

            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            if (!IsInstanceValid(this) || IsQueuedForDeletion() || !IsInstanceValid(capture)) return;

            var image = capture.GetTexture()?.GetImage();
            capture.QueueFree();
            if (image == null || image.IsEmpty())
            {
                DebugLog.Write($"FlightScreen: no image of {name} (headless renderer?); using a 1x1 placeholder ground");
                return;
            }
            image.GenerateMipmaps();
            var texture = ImageTexture.CreateFromImage(image);
            GroundCache[name] = texture;
            SetGround(texture);
        }

        public override void _PhysicsProcess(double delta)
        {
            if (Input.IsActionJustPressed("flight_look") && Game.CurrentScreen == this) ToggleLook();
            Step(Input.IsActionPressed(MoveUp), Input.IsActionPressed(MoveDown),
                Input.IsActionPressed(MoveLeft), Input.IsActionPressed(MoveRight),
                Input.IsActionPressed(FlyUp), Input.IsActionPressed(FlyDown));
        }

        /// <summary>Debug builds: flips Game.FlightLook and rebuilds the standing things in the new look.</summary>
        public void ToggleLook()
        {
            if (!DebugKeys.DebugBuild) return;
            Game.FlightLook = Game.FlightLook == FlightLook.FaceYou ? FlightLook.Crossed : FlightLook.FaceYou;
            Standing.SetLook(Game.FlightLook);
            Refresh();
        }

        /// <summary>Test hook: one physics tick with these keys held.</summary>
        public void SimulateTick(bool forward, bool back, bool left, bool right, bool up, bool down) =>
            Step(forward, back, left, right, up, down);

        /// <summary>Test hook: put the airship's centre at (<paramref name="x"/>, <paramref name="y"/>) (clamped like a
        /// tick), heading north at the lowest altitude, and update the view.</summary>
        internal void TestPlace(float x, float y) => TestPlace(x, y, 0, FlightModel.MinAltitude);

        /// <summary>Test hook: as above, at this heading (radians) and altitude.</summary>
        internal void TestPlace(float x, float y, float heading, float altitude)
        {
            Model = ModelAt(x, y, heading, altitude);
            Model.Tick(false, false, false, false, false, false);
            _shipBase = GroundUnderShip();
            Refresh();
        }

        /// <summary>Test hook: turn the airship to <paramref name="heading"/> radians (0 = north) at <paramref name="altitude"/>.</summary>
        internal void TestAim(float heading, float altitude)
        {
            var p = MapPoint;
            Model = ModelAt(p.X, p.Y, heading, altitude);
            Refresh();
        }

        void Step(bool forward, bool back, bool left, bool right, bool up, bool down)
        {
            if (Game.Instance?.CurrentScreen != this || !InputEnabled || Model == null) return;
            var look = DebugKeys.DebugBuild ? Game.FlightLook : FlightLook.FaceYou;
            if (Standing.Look != look) Standing.SetLook(look);   // switched in the debug menu over the flight
            if (_area != null && Game.RaisedLand != _raised && Model.Phase == FlightPhase.Flying)
                SetRaisedLand(Game.RaisedLand);                  // switched in the debug menu over the flight
            Model.Tick(forward, back, left, right, up, down, Standing.Obstacles());
            Refresh();
            if (Model.Phase == FlightPhase.Landed) Land();
        }

        /// <summary>The flight model on the map (the map point under the airship): the model itself unless the land is raised.</summary>
        FlightModel OnMap
        {
            get
            {
                if (!_raised) return Model;
                var p = MapPoint;
                return new FlightModel(p.X, p.Y, _map.PixelSize.X, _map.PixelSize.Y, Model.Heading, Model.Altitude);
            }
        }

        /// <summary>Raised land: how much of the way the airship's base height eases toward the ground under it each tick, and how
        /// far below that ground it may lag.</summary>
        const float BaseEase = 0.15f, BaseLag = 60;
        /// <summary>Raised land: the least height of the camera above the ground under it.</summary>
        const float CameraClearance = 60;
        /// <summary>A world area's surroundings beyond its picture: a hazy sea blue rather than the black of the old maps.</summary>
        public static readonly Color BeyondWorld = new(0.55f, 0.7f, 0.86f);

        /// <summary>Moves the sprites and the camera to the model and re-checks the spot under the airship.</summary>
        void Refresh()
        {
            float x = Model.X, y = Model.Y, h = Model.Heading;
            float under = GroundUnderShip();
            _shipBase = Mathf.Max(Mathf.Lerp(_shipBase, under, BaseEase), under - BaseLag);
            float floor = _raised && _area != null ? _area.HeightAt(x, y) : 0;
            // On the ground the sprite's bottom sits on the ground; by MinAltitude it is centred on the altitude, as in flight.
            float lift = FlightModel.Half * Mathf.Clamp(1 - Model.Altitude / FlightModel.MinAltitude, 0, 1);
            var ship = new Vector3(x, _shipBase + Model.Altitude + lift, y);
            AirshipSprite.Position = ship;
            Shadow.Position = new Vector3(x, floor + ShadowHeight, y);
            Shadow.Rotation = new Vector3(0, -h, 0);   // turns with the camera, so it looks the same on screen as the airship
            float back = CameraBehind + Model.Altitude, pitch = Mathf.DegToRad(CameraPitch);
            var eye = new Vector3(x - back * Mathf.Sin(h), _shipBase + Model.Altitude + CameraAbove, y + back * Mathf.Cos(h));
            var look = new Vector3(Mathf.Sin(h) * Mathf.Cos(pitch), -Mathf.Sin(pitch), -Mathf.Cos(h) * Mathf.Cos(pitch));
            var aim = eye + look * back;
            // raised land: never inside a rise behind the airship; lifted clear, the camera still looks where it would have
            if (_raised && _area != null)
                eye.Y = Mathf.Max(eye.Y, _area.HeightAt(eye.X, eye.Z) + CameraClearance);
            Camera.Position = eye;
            Camera.LookAt(aim, Vector3.Up);
            FadeThings(eye.DistanceTo(ship));
            Standing.Sync(Camera.Position, x, y, Model.Altitude);

            var leader = Leader;
            LandingBlocked = !OnMap.CanLand(_map.Collision, leader.FeetLocal, leader.Data.Width, _map.NoLanding);
            Shadow.Texture = LandingBlocked ? _shadowBlocked : _shadowClear;
        }

        protected override bool OnPress(StringName action)
        {
            if (action == "accept" && !LandingBlocked) Model.StartLanding();   // sinks, then Step lands
            else if (action == "debug_overlay" && DebugKeys.DebugBuild) Game.OpenOnTop(DebugScreen.Create());
            return true;   // no boxes; cancel and the arrows do nothing here
        }

        /// <summary>Parks the airship on the spot under it and puts the party just below it, facing down.</summary>
        void Land()
        {
            var game = Game;
            var rect = OnMap.AirshipRect;
            var topLeft = new Vector2I(rect.X, rect.Y);
            game.AirshipSpot = (_map.MapName, topLeft);
            _airship.Position = topLeft;

            var leader = Leader;
            var (lx, ly) = FlightModel.LeaderTopLeft(rect, leader.FeetLocal, leader.Data.Width);
            leader.Position = new Vector2(lx, ly);
            _landed = true;
            ShowMap();
            game.PlaceParty(new Vector2I(lx, ly), Direction.Down);
            game.CloseScreen();
        }

        /// <summary>Puts back what <see cref="OnOpened"/> hid or removed: the airship's and the leader's blockers (where
        /// they now stand), the airship, the party and the map.</summary>
        void ShowMap()
        {
            if (!IsInstanceValid(_map) || _map.IsQueuedForDeletion()) return;
            if (IsInstanceValid(_airship) && _airship.CollisionHandle == 0)
            {
                _airship.CollisionHandle = _map.Collision.Add(_airship.BlockerRect, BlockerKind.Airship, _airship);
                _airship.Visible = true;
            }
            var game = Game.Instance;
            if (game == null) return;
            var leader = game.Leader;
            if (leader != null && IsInstanceValid(leader) && leader.CollisionHandle == 0 && leader.World == _map.Collision)
                leader.CollisionHandle = _map.Collision.Add(leader.FeetRect, BlockerKind.Solid, leader);
            foreach (var a in game.PartyActors)
                if (IsInstanceValid(a)) a.Visible = true;
            if (game.MapHost is CanvasItem host && IsInstanceValid(host)) host.Visible = true;
        }

        /// <summary>Closed without landing (NewGame, or another screen forced open): put the map back as it was.</summary>
        public override void _ExitTree()
        {
            base._ExitTree();
            GetTree().Root.SizeChanged -= FitViewportToWindow;
            if (!_landed && _map != null) ShowMap();
        }
    }
}
