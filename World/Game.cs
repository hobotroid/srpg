#nullable enable
using System;
using System.Collections.Generic;
using Godot;
using Saganrpg.Core;
using Saganrpg.Core.Combat;
using Saganrpg.Core.World;
using Saganrpg.Data;
using Saganrpg.Ui;
using Saganrpg.World.Objects;

namespace Saganrpg.World
{
    /// <summary>Autoload "Game": party state, the current map and map changes.</summary>
    public partial class Game : Node
    {
        public static Game? Instance { get; private set; }

        /// <summary>The art's base size. The view is always 480 art pixels tall and widens with the window.</summary>
        public static readonly Vector2I BaseView = new(640, 480);

        /// <summary>The visible rect of the root viewport, in art pixels (whole pixels: 853 wide at 16:9).</summary>
        public Vector2 ViewSize { get; private set; } = BaseView;

        /// <summary>Raised after <see cref="ViewSize"/> changes (a window resize, fullscreen).</summary>
        public event Action<Vector2>? ViewSizeChanged;

        /// <summary>Asks for an interaction with an NPC, box or airship (handled by later plans).</summary>
        [Signal] public delegate void InteractRequestedEventHandler(MapObject target);
        [Signal] public delegate void MapChangedEventHandler(string mapName);
        /// <summary>The party was put down somewhere (<see cref="PlaceParty"/>: a map change, a landing).</summary>
        [Signal] public delegate void PartyPlacedEventHandler();
        /// <summary>A screen opened (the screen) or closed (null).</summary>
        [Signal] public delegate void ScreenChangedEventHandler(Node? screen);
        /// <summary>A conversation ended in a fight with <paramref name="source"/>'s character (handled by Plan 3).
        /// The dialog's close has asked for an unlock that takes effect at the end of this tick. A handler must, inside
        /// this callback, either open a screen (<see cref="OpenScreen"/>) or call <see cref="LockInput"/> and later
        /// <see cref="UnlockInput"/>; with no handler the map simply gets its input back.</summary>
        [Signal] public delegate void EncounterRequestedEventHandler(NpcSpawn source);
        /// <summary>The menu key (P) was released on the map: open the character screen.</summary>
        [Signal] public delegate void MenuRequestedEventHandler();

        /// <summary>Looted boxes, as <see cref="BoxKey"/>s. Lives here so it survives map changes.</summary>
        public HashSet<string> OpenedBoxes { get; } = new();

        public static string BoxKey(string map, BoxObject box) => $"{map}:{box.Name}";

        /// <summary>Beaten NPCs, as <see cref="NpcKey"/>s: gone from the map for the rest of the game (not saved to disk).</summary>
        public HashSet<string> DefeatedNpcs { get; } = new();

        public static string NpcKey(string map, NpcSpawn s) => $"{map}:{s.Name}";

        /// <summary>Where the airship is parked, once it has been moved: the map and the node's top-left. Null = where the map puts it.</summary>
        public (string Map, Vector2I TopLeft)? AirshipSpot { get; set; }

        // The Ship of the Imagination's state; none of it is saved to disk.
        /// <summary>The ship has been powered up with three ATOMIC ENERGY DISCS; it is the party's now.</summary>
        public bool ShipPowered { get; set; }
        /// <summary>Where the ship stands: the moon or the overworld.</summary>
        public ShipPlace ShipAt { get; set; } = ShipPlace.Moon;
        /// <summary>The one-off pickups already taken.</summary>
        public HashSet<string> TakenPickups { get; } = new();

        public static string PickupKey(string map, PickupObject pickup) => $"{map}:{pickup.Name}";
        /// <summary>The party's ATOMIC ENERGY DISCS.</summary>
        public int DiscsHeld => Party.Inventory.GetValueOrDefault(ShipRules.DiscItemId);

        /// <summary>The player chose Fly at the airship (handled by the flight screen). The dialog's close has asked for an
        /// unlock that takes effect at the end of this tick: a handler opens a screen or locks input, as for
        /// <see cref="EncounterRequested"/>; with none, the map simply gets its input back.</summary>
        [Signal] public delegate void FlightRequestedEventHandler(AirshipObject airship);

        /// <summary>Source of every combat roll; tests replace it with a scripted one.</summary>
        public IRandom CombatRandom { get; set; } = new MasterRandom();

        /// <summary>Source of the random-encounter thresholds; tests replace it, then call <see cref="NewGame"/> or Encounters.Reset().</summary>
        public IRandom EncounterRandom { get; set; } = new MasterRandom();

        /// <summary>Counts walking ticks toward the next random fight.</summary>
        public EncounterCounter Encounters { get; private set; } = null!;

        /// <summary>The leader walked long enough on a map with an encounter party: start a random fight (handled by the combat director).</summary>
        [Signal] public delegate void RandomEncounterRequestedEventHandler();

        /// <summary>A debug fight was asked for (the debug key, or the debug screen's Fight… list): the combat
        /// director opens a fight of the party against these enemies.</summary>
        public event Action<IReadOnlyList<CharacterData>>? DebugFightRequested;

        /// <summary>Asks for a debug fight against <paramref name="enemies"/>.</summary>
        public void RequestDebugFight(IReadOnlyList<CharacterData> enemies) => DebugFightRequested?.Invoke(enemies);

        /// <summary>The debug key's fight: three File Ghosts.</summary>
        public void RequestDebugGhosts()
        {
            var ghost = DataCache.Character("file ghost");
            RequestDebugFight(new[] { ghost, ghost, ghost });
        }

        /// <summary>Debug build: draw every blocker of the current map (C). Cleared by <see cref="NewGame"/>.</summary>
        public bool DebugShowCollision { get; set; }

        public PartyState Party { get; private set; } = null!;
        public GameMap? CurrentMap { get; private set; }
        /// <summary>When true the player can't move or interact (dialog, combat).</summary>
        public bool InputLocked { get; set; }
        bool _unlockPending;

        /// <summary>Release the input lock, but only after the current physics tick has finished, so an
        /// accept key-up that closed a dialog can't also be seen as a fresh interaction in the same tick.</summary>
        public void UnlockInput() => _unlockPending = true;

        /// <summary>Lock input now and cancel any pending unlock (e.g. one asked for by a screen that just closed).</summary>
        public void LockInput()
        {
            InputLocked = true;
            _unlockPending = false;
        }

        /// <summary>Called by the PlayerController at the end of every physics tick.</summary>
        public void EndTick()
        {
            if (!_unlockPending) return;
            _unlockPending = false;
            InputLocked = false;
        }

        /// <summary>Node new maps are added under (Main's MapHost).</summary>
        public Node? MapHost { get; set; }

        /// <summary>Control screens are added under (Main's UiLayer/ScreenHost, which carries the UI theme).</summary>
        public Control? ScreenHost { get; set; }
        /// <summary>The open screen, if any. Only one is open at a time.</summary>
        public Screen? CurrentScreen { get; private set; }

        /// <summary>Frees any open screen, shows <paramref name="s"/> and locks map input.</summary>
        public void OpenScreen(Screen s)
        {
            if (ScreenHost == null) { GD.PushError("Game.OpenScreen: no ScreenHost"); s.QueueFree(); return; }
            if (s == CurrentScreen) return;
            if (CurrentScreen != null) Discard(CurrentScreen);
            if (_under != null) { Discard(_under); _under = null; }
            CurrentScreen = s;
            ScreenHost.AddChild(s);
            InputLocked = true;
            _unlockPending = false; // a screen closed earlier this tick must not unlock under this one
            s.OnOpened();
            // OnOpened may already have closed it (an empty dialog script): then only the close is announced
            if (CurrentScreen == s) EmitSignal(SignalName.ScreenChanged, s);
        }

        /// <summary>The screen under one opened with <see cref="OpenOnTop"/> (the flight under the debug menu): it stays
        /// in the tree but gets no keys until the top screen closes.</summary>
        Screen? _under;

        /// <summary>The screen under the current one, if it was opened with <see cref="OpenOnTop"/>.</summary>
        public Screen? ScreenUnder => _under;

        /// <summary>Shows <paramref name="s"/> over the open screen, which stays as it is and comes back when
        /// <paramref name="s"/> closes. With no screen open, the same as <see cref="OpenScreen"/>.</summary>
        public void OpenOnTop(Screen s)
        {
            if (CurrentScreen == null || _under != null || ScreenHost == null) { OpenScreen(s); return; }
            _under = CurrentScreen;
            CurrentScreen = s;
            ScreenHost.AddChild(s);
            InputLocked = true;
            _unlockPending = false;
            s.OnOpened();
            if (CurrentScreen == s) EmitSignal(SignalName.ScreenChanged, s);
        }

        /// <summary>Closes the open screen and any screen under it.</summary>
        public void CloseAllScreens()
        {
            CloseScreen();
            CloseScreen();
        }

        /// <summary>Frees the open screen. If it was opened on top of another, that one is current again (input stays
        /// locked); otherwise the input lock is released at the end of the tick. No-op if none is open.</summary>
        public void CloseScreen()
        {
            if (CurrentScreen == null) return;
            Discard(CurrentScreen);
            if (_under != null)
            {
                var under = _under;
                _under = null;
                CurrentScreen = IsInstanceValid(under) && !under.IsQueuedForDeletion() ? under : null;
                if (CurrentScreen != null) { EmitSignal(SignalName.ScreenChanged, CurrentScreen); return; }
            }
            CurrentScreen = null;
            UnlockInput();
            EmitSignal(SignalName.ScreenChanged, default(Variant)); // null screen
        }

        /// <summary>Detach now, free later: the screen may be the one whose key handler is running.</summary>
        static void Discard(Screen s)
        {
            s.GetParent()?.RemoveChild(s);
            s.QueueFree();
        }

        /// <summary>The party's characters on the map, leader first (same order as Party.Members).</summary>
        public List<MapCharacter> PartyActors { get; } = new();
        public MapCharacter? Leader => PartyActors.Count > 0 ? PartyActors[0] : null;
        /// <summary>The leader's recent positions; followers walk along it.</summary>
        public FollowTrail Trail { get; } = new();

        public override void _EnterTree() => Instance = this;

        public override void _ExitTree()
        {
            base._ExitTree();
            GetViewport().SizeChanged -= OnViewportSizeChanged;
            if (Instance == this) Instance = null;
            foreach (var a in PartyActors)
                if (a.GetParent() == null) a.Free();
        }

        public override void _Notification(int what)
        {
            if (what == NotificationPredelete) DrainFinalizers();
        }

        /// <summary>Runs every pending .NET finalizer now. Godot frees this autoload while quitting, shortly before it
        /// tears down the .NET runtime. A Godot object wrapper that was collected but not yet finalized would otherwise
        /// be finalized on .NET's finalizer thread during that teardown, which aborts the process (exit 132, "FATAL:
        /// Condition csharp_lang && !csharp_lang->script_bindings.is_empty()" in _instance_binding_free_callback, or a
        /// segfault). tools/ShutdownSmoke reproduces it.</summary>
        public static void DrainFinalizers()
        {
            for (int i = 0; i < 2; i++)
            {
                GC.Collect();
                GC.WaitForPendingFinalizers();
            }
        }

        public override void _Ready()
        {
            // A headless window starts at 64x64, which the expand aspect would turn into a 640x640 view.
            // Every headless check runs at 4:3.
            if (DisplayServer.GetName() == "headless") GetTree().Root.Size = BaseView;
            GetViewport().SizeChanged += OnViewportSizeChanged;
            ViewSize = GetViewport().GetVisibleRect().Size;

            // Pin every script-backed data resource before any map scene loads (see DataCache).
            DataCache.PreloadAll();
            _ = ItemCatalog.All;
            Party = PartyState.Boot();
            Encounters = new EncounterCounter(EncounterRandom);
            StartMusic();
        }

        /// <summary>Whether fights start with the pixelate transition. Off in headless runs, so checks get their fight
        /// at once; a check that wants it turns it on.</summary>
        public bool Transitions { get; set; } = DisplayServer.GetName() != "headless";

        public const string MusicPath = "res://assets/audio/gypsy.mp3";

        /// <summary>The background music: gypsy.mp3, looping for the whole game. Master (Nov 2012) had loadMusic()
        /// commented out; the 2009 game played it, once, from beside the swf. Here it loops.</summary>
        public AudioStreamPlayer? Music { get; private set; }

        /// <summary>The M switch: false pauses the music where it is. Off when the game starts; a new game leaves it as it was.</summary>
        public bool MusicOn { get; private set; }

        public void ToggleMusic()
        {
            MusicOn = !MusicOn;
            if (Music != null) Music.StreamPaused = !MusicOn;
        }

        /// <summary>Debug menu switch: false stops walking from starting random fights. A new game leaves it as it was.</summary>
        public bool RandomFights { get; set; } = true;
        /// <summary>Debug: the airship's view of a pre-rendered world area raises the land by its height map (cliffs, mesas, the
        /// climb stand up), instead of laying the map flat. Standing things are billboards either way. Off by default; kept
        /// across NewGame.</summary>
        public bool RaisedLand { get; set; }

        /// <summary>How standing things look in Mode 7 flight (debug builds only; releases always face you). A new game leaves it as it was.</summary>
        public FlightLook FlightLook { get; set; } = FlightLook.FaceYou;

        void StartMusic()
        {
            var stream = GD.Load<AudioStreamMP3>(MusicPath);
            if (stream == null) { GD.PushError($"Game: no music at {MusicPath}"); return; }
            stream.Loop = true;
            Music = new AudioStreamPlayer { Name = "Music", Stream = stream, Autoplay = false };
            AddChild(Music);
            Music.Play();
            Music.StreamPaused = !MusicOn;
        }

        void OnViewportSizeChanged()
        {
            var size = GetViewport().GetVisibleRect().Size;
            if (size == ViewSize) return;
            ViewSize = size;
            ViewSizeChanged?.Invoke(size);
        }

        /// <summary>Starts over: closes any screen, boots a fresh party, forgets opened boxes and defeated NPCs,
        /// and arrives on the plane at its start.</summary>
        public void NewGame()
        {
            CloseScreen();
            foreach (var a in PartyActors)
            {
                a.GetParent()?.RemoveChild(a);
                a.QueueFree();
            }
            PartyActors.Clear();
            Party = PartyState.Boot();
            OpenedBoxes.Clear();
            DefeatedNpcs.Clear();
            AirshipSpot = null;
            ShipPowered = false;
            ShipAt = ShipPlace.Moon;
            TakenPickups.Clear();
            DebugShowCollision = false;
            Encounters = new EncounterCounter(EncounterRandom);
            ChangeMap(Main.BootMap);
        }

        public void ChangeMap(string mapName, string? arrivalId = null)
        {
            var path = $"res://maps/{mapName}.tscn";
            if (MapHost == null) { GD.PushError("Game.ChangeMap: no MapHost"); return; }
            if (!ResourceLoader.Exists(path)) { GD.PushError($"Game.ChangeMap: no map {path}"); return; }

            EnsurePartyActors();
            foreach (var a in PartyActors) a.GetParent()?.RemoveChild(a);
            if (CurrentMap != null)
            {
                CurrentMap.GetParent()?.RemoveChild(CurrentMap);
                CurrentMap.QueueFree();
            }

            var map = GD.Load<PackedScene>(path).Instantiate<GameMap>();
            MapHost.AddChild(map);
            map.Activate();
            CurrentMap = map;

            var leader = PartyActors[0];
            var arrival = map.ArrivalPoint(arrivalId, leader.FeetLocal, new Vector2I(leader.Data.Width, leader.Data.Height));
            foreach (var a in PartyActors)
            {
                a.World = map.Collision;
                a.CollisionHandle = 0;
                map.Actors!.AddChild(a);
            }
            // Everyone starts on the same pixel and Actors y-sorts (ties go to tree order): keep the leader last
            // so it draws over its followers.
            map.Actors!.MoveChild(leader, -1);
            leader.Position = arrival;
            leader.CollisionHandle = map.Collision.Add(leader.FeetRect, BlockerKind.Solid, leader);
            PlaceParty(arrival, leader.Facing);

            EmitSignal(SignalName.MapChanged, mapName);
        }

        /// <summary>Put the leader at <paramref name="pos"/> facing <paramref name="facing"/>, with every
        /// follower on top of it (FollowTrail.Reset). Announces <see cref="PartyPlaced"/> (the camera goes back
        /// to the leader).</summary>
        public void PlaceParty(Vector2I pos, Direction facing)
        {
            foreach (var a in PartyActors)
            {
                a.Place(pos);
                a.Facing = facing;
                a.Stop();
            }
            Trail.Reset(pos.X, pos.Y, facing);
            EmitSignal(SignalName.PartyPlaced);
        }

        void EnsurePartyActors()
        {
            if (PartyActors.Count > 0) return;
            foreach (var member in Party.Members)
                PartyActors.Add(MapCharacter.Create(member));
        }
    }
}
