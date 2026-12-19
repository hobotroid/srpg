#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Combat;
using Saganrpg.Core;
using Saganrpg.Core.Combat;
using Saganrpg.Core.Dialog;
using Saganrpg.Core.World;
using Saganrpg.Data;
using Saganrpg.Ui;
using Saganrpg.World;
using Saganrpg.World.Objects;

namespace Saganrpg.Tools
{
    /// <summary>Headless check of the debug tools: overlay, warp, collision view, layer toggles, free camera,
    /// and that none of it acts while busy or in a release build. Prints VERIFY OK and exits 0, else exits 1.</summary>
    public partial class DebugSmoke : Node
    {
        int _failures;
        Game _game = null!;
        Main _main = null!;
        PlayerController _player = null!;
        DebugKeys _keys = null!;
        Camera2D _camera = null!;
        CollisionView _view = null!;

        public override void _Ready()
        {
            try { Run(); }
            catch (Exception e) { Fail("exception: " + e); }
            GD.Print(_failures == 0 ? "VERIFY OK" : $"VERIFY FAILED ({_failures})");
            GetTree().Quit(_failures == 0 ? 0 : 1);
        }

        void Fail(string msg) { _failures++; GD.PrintErr("FAIL: " + msg); }
        void Check(bool ok, string msg) { if (!ok) Fail(msg); }

        void Run()
        {
            _game = Game.Instance ?? throw new InvalidOperationException("Game autoload missing");
            _main = GD.Load<PackedScene>("res://World/Main.tscn").Instantiate<Main>();
            AddChild(_main);
            _player = _main.GetNode<PlayerController>("PlayerController");
            _keys = _main.GetNode<DebugKeys>("DebugKeys");
            _camera = _main.GetNode<Camera2D>("Camera2D");
            _view = _main.GetNode<CollisionView>("MapHost/CollisionView");
            _player.SetPhysicsProcess(false);
            _keys.SetPhysicsProcess(false);

            Run(nameof(DOpensTheOverlay), DOpensTheOverlay);
            Run(nameof(OverlayShowsLogAndStatus), OverlayShowsLogAndStatus);
            Run(nameof(WarpListsEveryMap), WarpListsEveryMap);
            Run(nameof(FightListHasEveryEnemyAndGroup), FightListHasEveryEnemyAndGroup);
            Run(nameof(FightLabelsAreDistinct), FightLabelsAreDistinct);
            Run(nameof(FightChoiceStartsThatFight), FightChoiceStartsThatFight);
            Run(nameof(EveryFightChoiceStartsAndWins), EveryFightChoiceStartsAndWins);
            Run(nameof(FightCancelRestoresTheMaps), FightCancelRestoresTheMaps);
            Run(nameof(MenuFightRemovesNoNpc), MenuFightRemovesNoNpc);
            Run(nameof(SecondRequestWhileTransitionIgnored), SecondRequestWhileTransitionIgnored);
            Run(nameof(CTogglesCollisionView), CTogglesCollisionView);
            Run(nameof(NumberKeysToggleLayers), NumberKeysToggleLayers);
            Run(nameof(NumpadPansTheCamera), NumpadPansTheCamera);
            Run(nameof(DebugKeysIgnoredWhileBusy), DebugKeysIgnoredWhileBusy);
            Run(nameof(KeyHeldFromABusyStateDoesNothing), KeyHeldFromABusyStateDoesNothing);
            Run(nameof(NotInReleaseBuilds), NotInReleaseBuilds);
            Run(nameof(NewGameClearsDebugState), NewGameClearsDebugState);
            Run(nameof(DataSurvivesCollection), DataSurvivesCollection);
            Run(nameof(CameraFollowsAfterLanding), CameraFollowsAfterLanding);
            Run(nameof(MTogglesMusic), MTogglesMusic);
            Run(nameof(PortalMarkersInDebugBuilds), PortalMarkersInDebugBuilds);
            Run(nameof(FlightLookLine), FlightLookLine);
            Run(nameof(NoPortalMarkersInRelease), NoPortalMarkersInRelease);
            Run(nameof(MenuTurnsRandomFightsOff), MenuTurnsRandomFightsOff);
            Run(nameof(PowerTheShipChoice), PowerTheShipChoice);
        }

        /// <summary>Pinned data must load again after the managed wrapper's local is dropped and the GC runs
        /// (an unpinned one can crash the next GD.Load).</summary>
        void DataSurvivesCollection()
        {
            int ItemIdOf() { var b = ItemCatalog.ByName("Bomb"); return b?.Id ?? -1; }
            int id = ItemIdOf();
            Check(id >= 0, "Bomb not in the catalog");
            Check(DataCache.Character("file ghost") != null, "no ghost");
            for (int i = 0; i < 3; i++) { GC.Collect(); }
            var again = GD.Load<ItemData>(DataPaths.Item("Bomb"));
            Check(again != null && again.Id == id, $"Bomb after GC: {again?.Id}, wanted {id}");

            // Data that reaches the game only through map scenes (NPCs, encounter parties) is pinned at startup ...
            foreach (var slug in new[] { "townsman", "joshua", "file_ghost" })
                Check(DataCache.IsPinned($"res://data/characters/{slug}.tres"), $"{slug} not pinned");
            Check(DataCache.IsPinned("res://data/dialogs/airship.tres"), "airship dialog not pinned");
            Check(DataCache.IsPinned(DataPaths.Spell("Full Heal")), "Full Heal not pinned");
            // ... so it survives a map being dropped, collected and loaded again.
            _game.ChangeMap("mode7");
            _game.ChangeMap("plane2");
            for (int i = 0; i < 3; i++) { GC.Collect(); }
            _game.ChangeMap("mode7");
            var map = _game.CurrentMap!;
            var townsman = map.Actors!.GetNodeOrNull<NpcSpawn>("Npc_townsman");
            Check(townsman?.Character?.Id == "townsman", $"townsman after GC: {townsman?.Character?.Id ?? "null"}");
            var joshua = map.Actors!.GetNodeOrNull<NpcSpawn>("Npc_joshua");
            Check(joshua?.Character?.Id == "joshua", $"joshua after GC: {joshua?.Character?.Id ?? "null"}");
            Check(map.EncounterParty.Count == 3 && map.EncounterParty.All(c => c?.Id == "file ghost"),
                $"encounter party after GC: {string.Join(",", map.EncounterParty.Select(c => c?.Id ?? "null"))}");
        }

        /// <summary>A camera panned off the leader before a flight follows the leader again after landing.</summary>
        void CameraFollowsAfterLanding()
        {
            _keys.TickPan(false, true, false, false);
            Check(_player.CameraFree, "camera not free after a pan");
            _game.EmitSignal(Game.SignalName.FlightRequested, _game.CurrentMap!.Actors!.GetNode<AirshipObject>("Airship"));
            if (_game.CurrentScreen is not FlightScreen flight) { Fail("flight didn't open"); return; }
            for (int t = 0; t < FlightModel.TakeOffTicks; t++) flight.SimulateTick(false, false, false, false, false, false);
            for (int t = 0; t < 10; t++) flight.SimulateTick(true, false, false, false, false, false);
            Check(!flight.LandingBlocked, "landing blocked");
            flight.Press("accept");
            for (int t = 0; t < FlightModel.LandTicks && _game.CurrentScreen == flight; t++) flight.SimulateTick(false, false, false, false, false, false);
            Check(_game.CurrentScreen == null, "didn't land");
            _player.SimulateTick(null);
            Check(!_player.CameraFree, "camera still free after landing");
            var leader = _game.Leader!;
            var map = _game.CurrentMap!;
            var (sx, sy) = CameraMath.Scroll(leader.PixelPos.X + leader.Data.Width / 2, leader.PixelPos.Y + leader.Data.Height / 2, map.PixelSize.X, map.PixelSize.Y);
            Check(_camera.Offset == new Vector2(sx, sy), $"camera at {_camera.Offset}, leader's view {sx},{sy}");
        }

        void Run(string name, Action check)
        {
            Pace.Current = Pace.Mode.Instant;
            try { _game.NewGame(); _game.ChangeMap("mode7"); _player.SimulateTick(null); check(); }
            catch (Exception e) { Fail($"{name}: exception: {e}"); }
            finally
            {
                DebugKeys.ForceDebugBuild = null;
                Pace.Reset();
                _game.CombatRandom = new MasterRandom();
                _game.EncounterRandom = new MasterRandom();
                _game.NewGame();
                _player.SimulateTick(null);
            }
        }

        void Tap(string action) { _keys.Pressed(action); _keys.Released(action); }

        static TileMapLayer[] Layers(GameMap map) => map.GetChildren().OfType<TileMapLayer>().ToArray();

        void DOpensTheOverlay()
        {
            Tap("debug_overlay");
            var screen = _game.CurrentScreen as DebugScreen;
            Check(screen != null, $"screen {_game.CurrentScreen?.GetType().Name}");
            if (screen == null) return;
            Check(_game.InputLocked, "input not locked under the overlay");
            screen.Press("cancel");
            Check(_game.CurrentScreen == null, "overlay still open after Z");
            _player.SimulateTick(null);
            Check(!_game.InputLocked, "input still locked after the overlay closed");
        }

        void OverlayShowsLogAndStatus()
        {
            DebugLog.Clear();
            for (int i = 0; i < 15; i++) DebugLog.Write($"line {i}");
            Tap("debug_overlay");
            var screen = _game.CurrentScreen as DebugScreen;
            if (screen == null) { Fail("no overlay"); return; }
            string expected = string.Join("\n", Enumerable.Range(3, 12).Select(i => $"line {i}"));
            Check(screen.Box("log").BodyText == expected, $"log '{screen.Box("log").BodyText}'");
            var p = _game.Leader!.PixelPos;
            string status = $"map mode7  pos {p.X},{p.Y}  encounter {_game.Encounters.Count}/{_game.Encounters.Threshold}  fights on  raised land off  locked True";
            Check(screen.Box("status").BodyText == status, $"status '{screen.Box("status").BodyText}', expected '{status}'");
            Check(_game.Encounters.Threshold is >= 100 and <= 199, $"threshold {_game.Encounters.Threshold}");
            DebugLog.Clear();
            _game.CloseScreen();
            _player.SimulateTick(null);
            Tap("debug_overlay");
            Check(((DebugScreen)_game.CurrentScreen!).Box("log").BodyText == "", "empty log has text");
        }

        /// <summary>Item 1 of the maps box switches the flight look; a new game leaves it as it was.</summary>
        void FlightLookLine()
        {
            DebugKeys.ForceDebugBuild = true;
            Tap("debug_overlay");
            var screen = (DebugScreen)_game.CurrentScreen!;
            var maps = screen.Box("maps");
            try
            {
                Check(maps.ItemLabels[1] == "Flight look: face you", $"item 1 reads {maps.ItemLabels[1]}");
                Check(maps.Select(1), "can't select the flight look");
                screen.Press("accept");
                Check(_game.FlightLook == FlightLook.Crossed, $"look {_game.FlightLook}");
                Check(_game.CurrentScreen == screen && maps.ItemLabels[1] == "Flight look: crossed", $"after: {maps.ItemLabels[1]}");
                _game.NewGame();
                Check(_game.FlightLook == FlightLook.Crossed, "NewGame reset the flight look");
            }
            finally { _game.FlightLook = FlightLook.FaceYou; }
        }

        void WarpListsEveryMap()
        {
            Tap("debug_overlay");
            var screen = _game.CurrentScreen as DebugScreen;
            if (screen == null) { Fail("no overlay"); return; }
            var maps = screen.Box("maps");
            var expected = MapList.Names.OrderBy(n => n, StringComparer.Ordinal).ToList();
            expected.Insert(0, DebugScreen.FightLabel);              // then the Fight... entry
            expected.Insert(0, DebugScreen.FlightLookLabel(FlightLook.FaceYou)); // after the flight look
            expected.Insert(0, DebugScreen.RandomFightsLabel(true)); // the switch comes first, then every map
            expected.Add("Power the ship");                          // then the ship's switch
            expected.Add(DebugScreen.RaisedLandLabel(false));        // and the raised-land switch last
            Check(expected.Contains("ship"), "ship is not in the map list");
            Check(maps.ItemLabels.SequenceEqual(expected), $"maps {string.Join(",", maps.ItemLabels)}");
            Check(screen.CurrentBox == maps, "maps box is not current");
            int castle = expected.IndexOf("castle");
            Check(maps.Select(castle), "can't select castle");
            screen.Press("accept");
            Check(_game.CurrentScreen == null, "overlay open after a warp");
            var map = _game.CurrentMap!;
            Check(map.MapName == "castle", $"map {map.MapName}");
            var leader = _game.Leader!;
            var arrival = map.ArrivalPoint(null, leader.FeetLocal, new Vector2I(leader.Data.Width, leader.Data.Height));
            Check(leader.PixelPos == arrival, $"leader at {leader.PixelPos}, default arrival {arrival}");
            _player.SimulateTick(null);
            Check(!_game.InputLocked, "input locked after warp");
        }

        void OpenFightList(out DebugScreen screen)
        {
            Tap("debug_overlay");
            screen = (DebugScreen)_game.CurrentScreen!;
            Check(screen.Box("maps").Select(2), "can't select Fight...");
            screen.Press("accept");
        }

        /// <summary>Picks the entry labelled <paramref name="label"/> in the open maps box and accepts it.</summary>
        void PickFight(DebugScreen screen, string label)
        {
            var fights = screen.Box("fights");
            int i = fights.ItemLabels.ToList().IndexOf(label);
            Check(i >= 0 && fights.Select(i), $"fight '{label}' in the list");
            screen.Press("accept");
        }

        string[] TargetNames(CombatScreen s)
        {
            s.Press("accept"); s.Press("accept");
            var names = s.Box("targets").ItemLabels.ToArray();
            s.Press("cancel"); s.Press("cancel");
            return names;
        }

        void FightListHasEveryEnemyAndGroup()
        {
            var labels = DebugScreen.FightChoices().Select(c => c.Label).ToList();
            foreach (var want in new[] { "Flitch (flitch)", "Moon Pig (moon_pig)", "File Ghost (file ghost)", "Townsman (townsman)", "mode7: TVrtle, TVrtle" })
                Check(labels.Contains(want), $"fight list lacks '{want}': {string.Join(" | ", labels)}");
            Check(labels.Count(l => l.StartsWith("Chickitten (")) == 2, $"Chickitten entries: {string.Join(" | ", labels)}");
            Check(!labels.Any(l => l.StartsWith("Carl") || l.StartsWith("Joshua")), "a party member or Joshua is on the list");
            var singles = labels.TakeWhile(l => !l.Contains(": ")).ToList();
            Check(singles.SequenceEqual(singles.OrderBy(l => l, StringComparer.Ordinal)), "single enemies not sorted by label");
            // the screen shows the same list after accepting Fight...
            OpenFightList(out var screen);
            Check(screen.CurrentBox == screen.Box("fights") && screen.Box("fights").Visible && !screen.Box("maps").Visible, "the fight list is not the box showing");
            Check(screen.Box("fights").ItemLabels.SequenceEqual(labels), $"box shows {string.Join(" | ", screen.Box("fights").ItemLabels)}");
        }

        /// <summary>Two entries can share a name (the two Chickittens), so no two labels may read the same, and a group
        /// of both says both ids.</summary>
        void FightLabelsAreDistinct()
        {
            var labels = DebugScreen.FightChoices().Select(c => c.Label).ToList();
            foreach (var dup in labels.GroupBy(l => l).Where(g => g.Count() > 1))
                Fail($"fight label '{dup.Key}' appears {dup.Count()} times");
            var both = labels.FirstOrDefault(l => l.StartsWith("mode7: ") && l.Contains("(chickitten)") && l.Contains("(chickitten_purple)"));
            Check(both != null, $"no mode7 label names both Chickitten ids: {string.Join(" | ", labels.Where(l => l.StartsWith("mode7")))}");
            Check(labels.Contains("mode7: TVrtle, TVrtle"), "a name that is not shared gained an id");
        }

        /// <summary>Every entry of the fight list (every enemy alone, every map group) starts a fight of exactly its
        /// enemies, in order, and "Win now" wins it: the win dialog, then the map with input free and no NPC removed.</summary>
        void EveryFightChoiceStartsAndWins()
        {
            DebugKeys.ForceDebugBuild = true;
            var choices = DebugScreen.FightChoices();
            Check(choices.Count >= 8, $"{choices.Count} fight choices");
            foreach (var (label, enemies) in choices)
            {
                OpenFightList(out var list);
                PickFight(list, label);
                var s = _game.CurrentScreen as CombatScreen;
                Check(s != null, $"'{label}': screen {_game.CurrentScreen?.GetType().Name}");
                if (s == null) return;
                var ids = Views(s)
                    .Where(v => v.Combatant.Side == Saganrpg.Core.Combat.Side.Enemy).OrderBy(v => v.Combatant.Slot)
                    .Select(v => v.Combatant.Id).ToArray();
                Check(ids.SequenceEqual(enemies.Select(e => e.Id)), $"'{label}': fight is [{string.Join(",", ids)}], expected [{string.Join(",", enemies.Select(e => e.Id))}]");
                s.Press("debug_overlay");
                var box = s.Box("debug");
                Check(box.Select(box.ItemLabels.ToList().IndexOf("Win now")), $"'{label}': no Win now");
                s.Press("accept");
                var dialog = _game.CurrentScreen as DialogBox;
                Check(dialog != null && dialog.Text == "You've done it!", $"'{label}': after Win now: {_game.CurrentScreen?.GetType().Name} {dialog?.Text}");
                dialog?.Press("accept");
                (_game.CurrentScreen as DialogBox)?.Press("accept");
                Check(_game.CurrentScreen == null, $"'{label}': screen after the win: {_game.CurrentScreen?.GetType().Name}");
                _player.SimulateTick(null);
                Check(!_game.InputLocked, $"'{label}': input still locked after the win");
                Check(_game.DefeatedNpcs.Count == 0, $"'{label}': DefeatedNpcs [{string.Join(",", _game.DefeatedNpcs)}]");
            }
        }

        static IEnumerable<CombatantView> Views(Node n) =>
            n.GetChildren().SelectMany(c => c is CombatantView v ? new[] { v } : Views(c));

        void FightChoiceStartsThatFight()
        {
            OpenFightList(out var screen);
            PickFight(screen, "Moon Pig (moon_pig)");
            var s = _game.CurrentScreen as CombatScreen;
            Check(s != null, $"screen {_game.CurrentScreen?.GetType().Name}");
            if (s == null) return;
            Check(TargetNames(s).SequenceEqual(new[] { "Moon Pig" }), "the fight is not Moon Pig alone");
        }

        void FightCancelRestoresTheMaps()
        {
            OpenFightList(out var screen);
            var maps = screen.Box("maps");
            screen.Press("cancel");
            Check(_game.CurrentScreen == screen && screen.CurrentBox == maps && maps.Visible && !screen.Box("fights").Visible, "cancel closed the screen instead of going back");
            Check(maps.ItemLabels.Count == 5 + MapList.Names.Length && maps.ItemLabels[2] == DebugScreen.FightLabel && maps.SelectedIndex == 2, $"maps after cancel: {string.Join(",", maps.ItemLabels)}");
            screen.Press("cancel");
            Check(_game.CurrentScreen == null, "second cancel did not close");
        }

        void MenuFightRemovesNoNpc()
        {
            DebugKeys.ForceDebugBuild = true;
            _game.ChangeMap("test");
            _player.SimulateTick(null);
            OpenFightList(out var screen);
            PickFight(screen, "Flitch (flitch)");
            var s = _game.CurrentScreen as CombatScreen;
            Check(s != null, $"screen {_game.CurrentScreen?.GetType().Name}");
            if (s == null) return;
            s.Press("debug_overlay");
            var box = s.Box("debug");
            Check(box.Select(box.ItemLabels.ToList().IndexOf("Win now")), "no Win now");
            s.Press("accept");
            Check(_game.CurrentMap!.Actors!.GetNodeOrNull("Npc_flitch") != null, "Npc_flitch left the test map");
            Check(_game.DefeatedNpcs.Count == 0, $"DefeatedNpcs [{string.Join(",", _game.DefeatedNpcs)}]");
        }

        void SecondRequestWhileTransitionIgnored()
        {
            _game.Transitions = true;
            try
            {
                var director = _main.GetNode<CombatDirector>("CombatDirector");
                var pig = DataCache.Character("moon_pig");
                _game.RequestDebugFight(new[] { pig });
                var t = director.Transition;
                Check(t != null, "no transition for the first request");
                _game.RequestDebugFight(new[] { pig });
                Check(director.Transition == t && director.GetChildren().OfType<PixelTransition>().Count() == 1, "a second transition stacked");
                t!.Advance(PixelateCurve.OutSeconds + 0.01);
                Check(_game.CurrentScreen is CombatScreen, "no fight at the cutoff");
                t.Advance(PixelateCurve.InSeconds + 0.01);
                _game.CloseScreen();
                Check(_game.CurrentScreen == null, "a second fight was queued behind the first");
            }
            finally { _game.Transitions = false; }
        }

        static InputEventKey KeyUp(Key k) => new() { Keycode = k, Pressed = false };

        /// <summary>The music starts off (loaded and paused); M (on key-up, like F) resumes and pauses it, in any build
        /// and over any screen.</summary>
        void MTogglesMusic()
        {
            var music = _game.Music;
            Check(music != null && music.StreamPaused && !_game.MusicOn, $"music not off at the start: paused {music?.StreamPaused} on {_game.MusicOn}");
            if (music == null) return;
            _main._UnhandledInput(KeyUp(Key.M));
            Check(_game.MusicOn && !music.StreamPaused && music.Playing, $"after M: on {_game.MusicOn} paused {music.StreamPaused} playing {music.Playing}");
            Tap("debug_overlay");
            Check(_game.CurrentScreen is DebugScreen, "no overlay");
            _main._UnhandledInput(KeyUp(Key.M));
            Check(!_game.MusicOn && music.StreamPaused, "M over a screen did not turn it off");
            _game.NewGame();
            Check(!_game.MusicOn && music.StreamPaused, "a new game changed the music switch");
            _main._UnhandledInput(KeyUp(Key.M));
            _game.NewGame();
            Check(_game.MusicOn && !music.StreamPaused, "a new game turned the music off");
            _main._UnhandledInput(KeyUp(Key.M));
        }

        /// <summary>Debug builds mark every map exit faintly, with where it goes, without the collision view.</summary>
        void PortalMarkersInDebugBuilds()
        {
            DebugKeys.ForceDebugBuild = true;
            foreach (var mapName in new[] { "mode7", "plane2", "dungeon" })
            {
                _game.ChangeMap(mapName);
                var portals = _game.CurrentMap!.Actors!.GetChildren().OfType<Portal>().ToList();
                var markers = _view.PortalMarkers.ToList();
                Check(portals.Count > 0, $"{mapName}: no portals to mark");
                Check(markers.Count == portals.Count, $"{mapName}: {markers.Count} markers for {portals.Count} portals");
                foreach (var p in portals)
                    Check(markers.Any(m => m.Rect == new Rect2(p.Position, p.Size) && m.Label == p.Destination),
                        $"{mapName}: no marker for {p.Name} to {p.Destination}");
            }
            Check(!_game.DebugShowCollision && _view.DrawnRects == 0, "markers turned the collision view on");
            Check(CollisionView.PortalMarkerFill.A <= 0.25f, $"marker fill not faint: {CollisionView.PortalMarkerFill.A}");
        }

        void NoPortalMarkersInRelease()
        {
            DebugKeys.ForceDebugBuild = false;
            Check(!_view.PortalMarkers.Any(), "markers in a release build");
        }

        /// <summary>The overlay's first item switches random fights off and on; off, walking never starts one.</summary>
        void MenuTurnsRandomFightsOff()
        {
            DebugKeys.ForceDebugBuild = true;
            try
            {
                Check(_game.RandomFights, "random fights off at the start");
                Tap("debug_overlay");
                var screen = (DebugScreen)_game.CurrentScreen!;
                var maps = screen.Box("maps");
                Check(maps.SelectedIndex == 0 && maps.ItemLabels[0] == DebugScreen.RandomFightsLabel(true), $"first item {maps.ItemLabels[0]}");
                screen.Press("accept");
                Check(!_game.RandomFights, "accept did not turn random fights off");
                Check(_game.CurrentScreen == screen && maps.ItemLabels[0] == DebugScreen.RandomFightsLabel(false), $"after: {maps.ItemLabels[0]}");
                Check(screen.Box("status").BodyText.Contains("fights off"), $"status: {screen.Box("status").BodyText}");
                screen.Press("cancel");
                _player.SimulateTick(null);

                int fights = 0;
                Game.RandomEncounterRequestedEventHandler counter = () => fights++;
                _game.RandomEncounterRequested += counter;
                try
                {
                    _game.EncounterRandom = new MasterRandom(() => 0); // the lowest threshold
                    _game.NewGame();
                    _game.ChangeMap("mode7");
                    _player.SimulateTick(null);
                    Check(!_game.RandomFights, "a new game turned random fights back on");
                    for (int t = 0; t < 400; t++) _player.SimulateTick(t / 40 % 2 == 0 ? Direction.Left : Direction.Right);
                    Check(fights == 0, $"{fights} fights with random fights off");
                    _game.RandomFights = true;
                    for (int t = 0; t < 400 && fights == 0; t++) _player.SimulateTick(t / 40 % 2 == 0 ? Direction.Left : Direction.Right);
                    Check(fights == 1, $"{fights} fights after turning them back on");
                }
                finally { _game.RandomEncounterRequested -= counter; }
            }
            finally { _game.RandomFights = true; }
        }

        /// <summary>The maps list has the ship's map and a last choice that powers the ship (lighting the bridge if the party is aboard).</summary>
        void PowerTheShipChoice()
        {
            _game.ChangeMap("ship");
            _player.SimulateTick(null);
            Check(!_game.ShipPowered, "ship powered at the start");
            DebugLog.Clear();
            Tap("debug_overlay");
            var screen = (DebugScreen)_game.CurrentScreen!;
            var maps = screen.Box("maps");
            Check(maps.ItemLabels.Contains("ship"), "ship not in the map list");
            int i = maps.ItemLabels.ToList().IndexOf("Power the ship");
            Check(i >= 0 && maps.Select(i), $"no 'Power the ship' in {string.Join(",", maps.ItemLabels)}");
            screen.Press("accept");
            Check(_game.ShipPowered, "the choice did not power the ship");
            Check(_game.CurrentScreen == screen, "the overlay closed");
            Check(maps.ItemLabels[i] == "Ship powered", $"label after: {maps.ItemLabels[i]}");
            Check(DebugLog.Lines.Any(l => l.Contains("Ship powered")), "nothing logged");
            var rows = _game.CurrentMap!.GetChildren().OfType<TileMapLayer>().SelectMany(x => x.GetUsedCells().Select(c => x.GetCellAtlasCoords(c).Y)).ToList();
            Check(rows.All(r => r < GameMap.DimRow || r >= GameMap.DimRow + GameMap.LitRowOffset) && rows.Any(r => r >= GameMap.DimRow + GameMap.LitRowOffset), "bridge not lit");
            Check(_game.CurrentMap!.Actors!.GetChildren().OfType<Saganrpg.World.Objects.IShipLit>().All(o => o is Saganrpg.World.Objects.ConsoleObject { Lit: true } or Saganrpg.World.Objects.FloorDisplay { Lit: true }), "the bridge objects are not lit");
            screen.Press("accept");
            Check(_game.ShipPowered && maps.ItemLabels[i] == "Ship powered", "a second accept changed it");
            screen.Press("cancel");
            // a fresh overlay reads Ship powered from the start
            _player.SimulateTick(null);
            Tap("debug_overlay");
            Check(((DebugScreen)_game.CurrentScreen!).Box("maps").ItemLabels[i] == "Ship powered", "label not Ship powered on reopen");
            _game.CloseScreen();
            DebugLog.Clear();
        }

        void CTogglesCollisionView()
        {
            Check(_view.DrawnRects == 0 && !_game.DebugShowCollision, "view on at the start");
            Tap("debug_collision");
            int expected = _game.CurrentMap!.Collision.All().Count();
            Check(_game.DebugShowCollision && _view.DrawnRects == expected && expected > 0, $"on: {_view.DrawnRects} of {expected} rects");
            Check(_view.ZIndex == 100 && _view.GetParent() == _game.MapHost, "view is not under MapHost at z 100");
            _game.ChangeMap("dungeon");
            Check(_view.IsInsideTree() && _view.DrawnRects == _game.CurrentMap!.Collision.All().Count(), "view lost over a map change");
            Tap("debug_collision");
            Check(!_game.DebugShowCollision && _view.DrawnRects == 0, $"off: {_view.DrawnRects} rects");
            var kinds = Enum.GetValues<BlockerKind>().Select(CollisionView.ColorOf).ToList();
            Check(kinds.Distinct().Count() == 6 && kinds.All(c => c.A == 0.5f), "colours not six distinct 50% ones");
            Check(CollisionView.ColorOf(BlockerKind.Solid) == new Color(1, 0, 0, 0.5f)
                && CollisionView.ColorOf(BlockerKind.Portal) == new Color(0, 0, 1, 0.5f)
                && CollisionView.ColorOf(BlockerKind.Movable) == new Color(1, 1, 0, 0.5f)
                && CollisionView.ColorOf(BlockerKind.Npc) == new Color(1, 0, 1, 0.5f)
                && CollisionView.ColorOf(BlockerKind.Airship) == new Color(0, 1, 1, 0.5f)
                && CollisionView.ColorOf(BlockerKind.Box) == new Color(0, 1, 0, 0.5f), "colour table");
        }

        void NumberKeysToggleLayers()
        {
            var layers = Layers(_game.CurrentMap!);
            Check(layers.Length >= 2, $"{layers.Length} layers on mode7");
            Tap("debug_layer_2");
            Check(layers[0].Visible && !layers[1].Visible, "2 did not hide layer 2 only");
            Tap("debug_layer_2");
            Check(layers.All(l => l.Visible), "2 again did not show it");
            Tap("debug_layer_1"); Tap("debug_layer_3");
            Check(!layers[0].Visible && !layers[2].Visible && layers[1].Visible, "1 and 3");
            Tap("debug_layer_0");
            Check(layers.All(l => l.Visible), "0 did not show all");
            Tap("debug_layer_9");
            Check(layers.All(l => l.Visible), $"9 changed something ({layers.Length} layers)");
        }

        void NumpadPansTheCamera()
        {
            var map = _game.CurrentMap!;
            var start = _camera.Offset;
            for (int t = 0; t < 10; t++) _keys.TickPan(false, true, false, false);
            Check(_player.CameraFree, "camera not free");
            Check(_camera.Offset == start + new Vector2(50, 0), $"offset {_camera.Offset} from {start}");
            _keys.TickPan(false, false, false, true);
            Check(_camera.Offset == start + new Vector2(50, 5), $"offset after down {_camera.Offset}");
            _keys.TickPan(false, false, true, false);
            _player.SimulateTick(null);   // a standing tick leaves it alone
            Check(_camera.Offset == start + new Vector2(50, 0), $"offset after up {_camera.Offset}");
            for (int t = 0; t < 2000; t++) _keys.TickPan(false, true, true, false);
            Check(_camera.Offset == new Vector2(map.PixelSize.X - 640, 0), $"clamped at {_camera.Offset}");
            for (int t = 0; t < 2000; t++) _keys.TickPan(true, false, false, true);
            Check(_camera.Offset == new Vector2(0, map.PixelSize.Y - 480), $"clamped at {_camera.Offset}");
            // an arrow step re-centres on the leader (try each direction until the leader moves)
            var before = _game.Leader!.PixelPos;
            foreach (var d in new[] { Direction.Right, Direction.Left, Direction.Down, Direction.Up })
            {
                _player.SimulateTick(d);
                if (_game.Leader.PixelPos != before) break;
            }
            Check(_game.Leader.PixelPos != before, "the leader could not move");
            var p = _game.Leader.PixelPos;
            var (sx, sy) = CameraMath.Scroll(p.X + _game.Leader.Data.Width / 2, p.Y + _game.Leader.Data.Height / 2, map.PixelSize.X, map.PixelSize.Y);
            Check(!_player.CameraFree && _camera.Offset == new Vector2(sx, sy), $"free {_player.CameraFree}, offset {_camera.Offset}, wanted {sx},{sy}");
            // a map change frees it too
            _keys.TickPan(false, true, false, false);
            Check(_player.CameraFree, "pan again");
            _game.ChangeMap("plane2");
            Check(!_player.CameraFree, "camera still free after a map change");
        }

        /// <summary>Every debug key, once: D, C, 1 and a held numpad 6.</summary>
        void PressEverything()
        {
            Tap("debug_overlay"); Tap("debug_collision"); Tap("debug_layer_1");
            _keys.TickPan(false, true, false, false);
        }

        void AssertNothingChanged(string state, Screen? screen, Vector2 offset)
        {
            Check(_game.CurrentScreen == screen, $"{state}: screen is now {_game.CurrentScreen?.GetType().Name}");
            Check(!_game.DebugShowCollision, $"{state}: collision view on");
            Check(Layers(_game.CurrentMap!)[0].Visible, $"{state}: layer 1 hidden");
            Check(_camera.Offset == offset && !_player.CameraFree, $"{state}: camera moved to {_camera.Offset}");
        }

        void DebugKeysIgnoredWhileBusy()
        {
            var offset = _camera.Offset;
            var ghost = DataCache.Character("file ghost");

            _game.OpenScreen(DialogBox.Create(DialogScript.Message("x"), _ => { }));
            var dialog = _game.CurrentScreen;
            Check(dialog is DialogBox, "dialog didn't open");
            PressEverything();
            AssertNothingChanged("dialog", dialog, offset);
            _game.CloseScreen(); _player.SimulateTick(null);

            _main.GetNode<CombatDirector>("CombatDirector").Begin(new[] { ghost }, null);
            var combat = _game.CurrentScreen;
            Check(combat is CombatScreen, "combat didn't open");
            PressEverything();
            AssertNothingChanged("combat", combat, offset);
            _game.CloseScreen(); _player.SimulateTick(null);

            _game.EmitSignal(Game.SignalName.FlightRequested, _game.CurrentMap!.Actors!.GetNode<AirshipObject>("Airship"));
            var flight = _game.CurrentScreen;
            Check(flight is FlightScreen, "flight didn't open");
            PressEverything();
            Check(_game.CurrentScreen == flight && !_game.DebugShowCollision && !_player.CameraFree, "flight: a debug key acted");
            _game.CloseScreen(); _player.SimulateTick(null);
            Check(_game.CurrentMap!.GetChildren().OfType<TileMapLayer>().First().Visible, "flight: layer 1 hidden");

            _game.LockInput();
            PressEverything();
            AssertNothingChanged("locked", null, offset);
            _game.UnlockInput(); _player.SimulateTick(null);
            Check(!_game.InputLocked, "input still locked");
        }

        /// <summary>A key pressed while a dialog was open must do nothing when it comes up after the dialog closed.</summary>
        void KeyHeldFromABusyStateDoesNothing()
        {
            _game.OpenScreen(DialogBox.Create(DialogScript.Message("x"), _ => { }));
            _keys.Pressed("debug_collision"); _keys.Pressed("debug_overlay");
            _game.CloseScreen(); _player.SimulateTick(null);
            _keys.Released("debug_collision"); _keys.Released("debug_overlay");
            Check(!_game.DebugShowCollision && _game.CurrentScreen == null, "a press from a dialog acted after it closed");
            // and one pressed while free does nothing if a screen opened before its release
            _keys.Pressed("debug_collision");
            _game.OpenScreen(DialogBox.Create(DialogScript.Message("x"), _ => { }));
            _keys.Released("debug_collision");
            Check(!_game.DebugShowCollision, "a release under a dialog acted");
        }

        void NotInReleaseBuilds()
        {
            DebugKeys.ForceDebugBuild = false;
            var offset = _camera.Offset;
            int debugFights = 0;
            Action<IReadOnlyList<CharacterData>> counter = _ => debugFights++;
            _game.DebugFightRequested += counter;
            try
            {
                PressEverything();
                _player.DebugEncounterPressed();
                _player.DebugEncounterReleased();
            }
            finally { _game.DebugFightRequested -= counter; }
            AssertNothingChanged("release build", null, offset);
            Check(debugFights == 0, "R started a fight in a release build");
            DebugKeys.ForceDebugBuild = true;
            Tap("debug_collision");
            Check(_game.DebugShowCollision, "ForceDebugBuild = true didn't enable the keys");
        }

        void NewGameClearsDebugState()
        {
            Tap("debug_collision");
            _keys.TickPan(false, true, false, false);
            Check(_game.DebugShowCollision && _player.CameraFree, "setup");
            _game.NewGame();
            Check(!_game.DebugShowCollision, "collision view survived NewGame");
            Check(!_player.CameraFree, "free camera survived NewGame");
            Check(_view.DrawnRects == 0, "view still draws");
            var leader = _game.Leader!;
            var map = _game.CurrentMap!;
            var (sx, sy) = CameraMath.Scroll(leader.PixelPos.X + leader.Data.Width / 2, leader.PixelPos.Y + leader.Data.Height / 2, map.PixelSize.X, map.PixelSize.Y);
            Check(_camera.Offset == new Vector2(sx, sy), $"camera at {_camera.Offset}, wanted {sx},{sy}");
        }
    }
}
