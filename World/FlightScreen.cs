#nullable enable
using System;
using System.Collections.Generic;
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
    /// shadow is red and nothing happens. Landing is the only way out.</summary>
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

            var rect = _airship.BlockerRect;
            Model = FlightModel.OnTheGround(rect.X + FlightModel.Half, rect.Y + FlightModel.Half, _map.PixelSize.X, _map.PixelSize.Y);
            BuildView();
            Refresh();
            if (GroundCache.TryGetValue(_map.MapName, out var ground)) SetGround(ground);
            else _ = RenderGround();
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

            Ground = new MeshInstance3D
            {
                Name = "Ground",
                Mesh = new PlaneMesh { Size = new Vector2(w, h) },
                Position = new Vector3(w / 2f, 0, h / 2f),
                MaterialOverride = new StandardMaterial3D
                {
                    ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                    TextureFilter = BaseMaterial3D.TextureFilterEnum.NearestWithMipmaps,
                    AlbedoTexture = Placeholder(),
                },
            };
            view.AddChild(Ground);
            view.AddChild(new MeshInstance3D
            {
                Name = "Beyond",
                Mesh = new PlaneMesh { Size = new Vector2(3 * w, 3 * h) },
                Position = new Vector3(w / 2f, -1, h / 2f),
                MaterialOverride = new StandardMaterial3D
                {
                    ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                    AlbedoColor = Colors.Black,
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
            Model = new FlightModel(x, y, _map.PixelSize.X, _map.PixelSize.Y, heading, altitude);
            Model.Tick(false, false, false, false, false, false);
            Refresh();
        }

        void Step(bool forward, bool back, bool left, bool right, bool up, bool down)
        {
            if (Game.Instance?.CurrentScreen != this || !InputEnabled || Model == null) return;
            var look = DebugKeys.DebugBuild ? Game.FlightLook : FlightLook.FaceYou;
            if (Standing.Look != look) Standing.SetLook(look);   // switched in the debug menu over the flight
            Model.Tick(forward, back, left, right, up, down, Standing.Obstacles());
            Refresh();
            if (Model.Phase == FlightPhase.Landed) Land();
        }

        /// <summary>Moves the sprites and the camera to the model and re-checks the spot under the airship.</summary>
        void Refresh()
        {
            float x = Model.X, y = Model.Y, h = Model.Heading;
            // On the ground the sprite's bottom sits on the ground; by MinAltitude it is centred on the altitude, as in flight.
            float lift = FlightModel.Half * Mathf.Clamp(1 - Model.Altitude / FlightModel.MinAltitude, 0, 1);
            var ship = new Vector3(x, Model.Altitude + lift, y);
            AirshipSprite.Position = ship;
            Shadow.Position = new Vector3(x, ShadowHeight, y);
            Shadow.Rotation = new Vector3(0, -h, 0);   // turns with the camera, so it looks the same on screen as the airship
            float back = CameraBehind + Model.Altitude, pitch = Mathf.DegToRad(CameraPitch);
            Camera.Position = new Vector3(x - back * Mathf.Sin(h), Model.Altitude + CameraAbove, y + back * Mathf.Cos(h));
            var look = new Vector3(Mathf.Sin(h) * Mathf.Cos(pitch), -Mathf.Sin(pitch), -Mathf.Cos(h) * Mathf.Cos(pitch));
            Camera.LookAt(Camera.Position + look, Vector3.Up);
            Standing.Sync(Camera.Position, x, y, Model.Altitude);

            var leader = Leader;
            LandingBlocked = !Model.CanLand(_map.Collision, leader.FeetLocal, leader.Data.Width, _map.NoLanding);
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
            var rect = Model.AirshipRect;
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
