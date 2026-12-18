#nullable enable
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.World;
using Saganrpg.World.Objects;

namespace Saganrpg.World
{
    /// <summary>Walks the party on the map at 30 ticks/s: arrows move the leader (last-pressed wins),
    /// followers trail it, the camera follows, portals change map, movables get pushed.</summary>
    public partial class PlayerController : Node
    {
        static readonly (string Action, Direction Dir)[] MoveActions =
        {
            ("move_up", Direction.Up), ("move_down", Direction.Down),
            ("move_left", Direction.Left), ("move_right", Direction.Right),
        };

        [Export] public NodePath CameraPath { get; set; } = "../Camera2D";

        readonly DirectionalInput _input = new();
        Camera2D? _camera;
        /// <summary>The NPC/box/airship the leader last walked into (master's collidingWith).</summary>
        MapObject? _lastBlocked;
        /// <summary>Whether the accept press that is now down began while input was free.</summary>
        bool _acceptArmed;
        /// <summary>Whether the menu press that is now down began while input was free.</summary>
        bool _menuArmed;

        /// <summary>Whether the debug-encounter press that is now down began while input was free.</summary>
        bool _debugArmed;

        /// <summary>The debug camera has been panned off the leader. Cleared when the leader moves or the party is placed (a map change, a landing).</summary>
        public bool CameraFree { get; private set; }

        Game Game => Game.Instance!;

        public override void _Ready()
        {
            _camera = GetNodeOrNull<Camera2D>(CameraPath);
            Game.MapChanged += OnMapChanged;
            Game.PartyPlaced += OnPartyPlaced;
            Game.ViewSizeChanged += OnViewSizeChanged;
        }

        public override void _ExitTree()
        {
            base._ExitTree();
            if (Game.Instance == null) return;
            Game.Instance.MapChanged -= OnMapChanged;
            Game.Instance.PartyPlaced -= OnPartyPlaced;
            Game.Instance.ViewSizeChanged -= OnViewSizeChanged;
        }

        public override void _PhysicsProcess(double delta)
        {
            foreach (var (action, dir) in MoveActions)
            {
                if (Input.IsActionJustPressed(action)) _input.Press(dir);
                if (!Input.IsActionPressed(action)) _input.Release(dir);
            }
            Tick(_input.Current);
            // Master's action keys fire on key-up.
            if (Input.IsActionJustPressed("accept")) AcceptPressed();
            if (Input.IsActionJustReleased("accept")) AcceptReleased();
            if (Input.IsActionJustPressed("menu")) MenuPressed();
            if (Input.IsActionJustReleased("menu")) MenuReleased();
            if (Input.IsActionJustPressed("debug_encounter")) DebugEncounterPressed();
            if (Input.IsActionJustReleased("debug_encounter")) DebugEncounterReleased();
            Game.EndTick();
        }

        /// <summary>Test hook: one tick with <paramref name="held"/> as the direction being held.</summary>
        public void SimulateTick(Direction? held)
        {
            Tick(held);
            Game.EndTick();
        }

        /// <summary>The accept key went down. A press that begins while input is locked (e.g. the one that
        /// dismisses a dialog) must not interact when it is released.</summary>
        public void AcceptPressed() => _acceptArmed = !Game.InputLocked;

        /// <summary>The accept key went up: interact with what the leader last walked into.</summary>
        public void AcceptReleased()
        {
            bool armed = _acceptArmed;
            _acceptArmed = false;
            if (!armed || Game.InputLocked || _lastBlocked == null || !IsInstanceValid(_lastBlocked)) return;
            DebugLog.Write($"Interact: {_lastBlocked.Name} ({_lastBlocked.Blocker}) on {Game.CurrentMap?.MapName}");
            Game.EmitSignal(Game.SignalName.InteractRequested, _lastBlocked);
        }

        /// <summary>The menu key went down. Armed like <see cref="AcceptPressed"/>: a press that begins while
        /// input is locked must not open the menu when it is released.</summary>
        public void MenuPressed() => _menuArmed = !Game.InputLocked;

        /// <summary>The menu key went up: ask for the character screen.</summary>
        public void MenuReleased()
        {
            bool armed = _menuArmed;
            _menuArmed = false;
            if (!armed || Game.InputLocked) return;
            Game.EmitSignal(Game.SignalName.MenuRequested);
        }

        /// <summary>The debug key (R) went down. Debug builds only; armed like <see cref="MenuPressed"/>.</summary>
        public void DebugEncounterPressed() => _debugArmed = DebugKeys.DebugBuild && !Game.InputLocked;

        /// <summary>The debug key went up: ask for a debug fight.</summary>
        public void DebugEncounterReleased()
        {
            bool armed = _debugArmed;
            _debugArmed = false;
            if (!armed || Game.InputLocked) return;
            Game.RequestDebugGhosts();
        }

        void Tick(Direction? held)
        {
            var map = Game.CurrentMap;
            var leader = Game.Leader;
            if (map == null || leader == null) return;

            bool moved = false;
            if (held != null && !Game.InputLocked && Game.CurrentScreen == null && map.RandomFightsActive() && Game.RandomFights
                && Game.Encounters.Tick())
            {
                leader.Stop();
                Game.EmitSignal(Game.SignalName.RandomEncounterRequested);
                return;
            }
            if (held is { } dir && !Game.InputLocked)
            {
                var result = leader.Step(dir);
                moved = result.Moved;
                _lastBlocked = null;
                if (result.Blocker is { } hit)
                {
                    switch (hit.Kind)
                    {
                        case BlockerKind.Portal when hit.Tag is Portal portal:
                            var (toMap, arrival) = portal.Target();
                            Game.ChangeMap(toMap, arrival);
                            return;
                        case BlockerKind.Movable when hit.Tag is Movable movable:
                            map.TryPush(movable, dir);
                            break;
                        case BlockerKind.Npc or BlockerKind.Box or BlockerKind.Airship or BlockerKind.Console or BlockerKind.Pickup:
                            _lastBlocked = hit.Tag as MapObject;
                            break;
                    }
                }
            }
            else
            {
                leader.Stop();
            }

            if (moved) CameraFree = false;
            var p = leader.PixelPos;
            Game.Trail.Record(p.X, p.Y, leader.Facing, moved);
            PlaceFollowers();
            map.Tick();
            UpdateCamera();
        }

        void PlaceFollowers()
        {
            var actors = Game.PartyActors;
            for (int i = 1; i < actors.Count; i++)
            {
                var (x, y, facing, moving) = Game.Trail.Follower(i - 1);
                var f = actors[i];
                f.Position = new Vector2(x, y);
                f.Facing = facing;
                f.Play(facing, moving);
            }
        }

        /// <summary>The visible view in whole pixels, rounded up so the camera never shows past the map's edge.</summary>
        Vector2I View => new(Mathf.CeilToInt(Game.ViewSize.X), Mathf.CeilToInt(Game.ViewSize.Y));

        void UpdateCamera()
        {
            var map = Game.CurrentMap;
            var leader = Game.Leader;
            if (_camera == null || map == null || leader == null || CameraFree) return;
            var p = leader.PixelPos;
            var view = View;
            var (sx, sy) = CameraMath.Scroll(p.X + leader.Data.Width / 2, p.Y + leader.Data.Height / 2,
                map.PixelSize.X, map.PixelSize.Y, viewW: view.X, viewH: view.Y);
            _camera.Offset = new Vector2(sx, sy);
        }

        /// <summary>Debug: moves the camera by (<paramref name="dx"/>, <paramref name="dy"/>) px off the leader, kept
        /// inside the map. An axis on which the map is centred (no bigger than the view) does not pan. The camera
        /// stays there until the leader moves or the party is placed.</summary>
        public void PanCamera(int dx, int dy)
        {
            var map = Game.CurrentMap;
            if (_camera == null || map == null) return;
            CameraFree = true;
            var view = View;
            // Where the map fits the view, Scroll's offset is the centred one whatever the focus.
            var (cx, cy) = CameraMath.Scroll(0, 0, map.PixelSize.X, map.PixelSize.Y, viewW: view.X, viewH: view.Y);
            var o = _camera.Offset;
            _camera.Offset = new Vector2(
                PanAxis(o.X + dx, map.PixelSize.X, view.X, cx),
                PanAxis(o.Y + dy, map.PixelSize.Y, view.Y, cy));
        }

        static float PanAxis(float wanted, int map, int view, int centred) =>
            map <= view ? centred : Mathf.Clamp(wanted, 0, map - view);

        /// <summary>The window changed size: follow the leader in the new view, or keep a debug pan inside it.</summary>
        void OnViewSizeChanged(Vector2 size)
        {
            if (CameraFree) PanCamera(0, 0);
            else UpdateCamera();
        }

        /// <summary>The party was put down (a map change or a landing): follow the leader again.</summary>
        void OnPartyPlaced()
        {
            CameraFree = false;
            UpdateCamera();
        }

        void OnMapChanged(string mapName)
        {
            CameraFree = false;
            _lastBlocked = null;
            UpdateCamera();
        }
    }
}
