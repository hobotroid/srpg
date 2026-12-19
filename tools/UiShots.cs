#nullable enable
using System;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using Saganrpg.Combat;
using Saganrpg.Core.Combat;
using Saganrpg.Core.Ui;
using Saganrpg.Core.World;
using Saganrpg.Data;
using Saganrpg.Ui;
using Saganrpg.World;
using Saganrpg.World.Objects;

namespace Saganrpg.Tools
{
    /// <summary>Screenshots of the UI for eyeballing. Not headless (it needs a renderer):
    /// <c>$GODOT --path godot res://tools/UiShots.tscn -- --out &lt;dir&gt;</c>. Writes PNGs to the out dir and quits.</summary>
    public partial class UiShots : Node
    {
        string _out = "";
        Game _game = null!;
        Main _main = null!;
        int _failures;

        public override async void _Ready()
        {
            try { await Run(); }
            catch (Exception e) { _failures++; GD.PrintErr("FAIL: exception: " + e); }
            GD.Print(_failures == 0 ? "VERIFY OK" : $"VERIFY FAILED ({_failures})");
            GetTree().Quit(_failures == 0 ? 0 : 1);
        }

        async Task Run()
        {
            var dir = ToolPaths.UserArg("--out");
            if (string.IsNullOrEmpty(dir)) throw new ArgumentException("pass -- --out <dir>");
            _out = Path.GetFullPath(dir);
            Directory.CreateDirectory(_out);
            if (DisplayServer.GetName() == "headless") throw new InvalidOperationException("UiShots needs a renderer: run it without --headless");

            _game = Game.Instance ?? throw new InvalidOperationException("Game autoload missing");
            // the 4:3 shots are taken in a 640x480 window (the project opens at 1280x720)
            GetTree().Root.Size = Game.BaseView;
            _game.Transitions = false; // fights open at once, except in Transition()
            var main = GD.Load<PackedScene>("res://World/Main.tscn").Instantiate<Main>();
            AddChild(main);
            _main = main;
            main.GetNode<PlayerController>("PlayerController").SetPhysicsProcess(false);

            await Kit();
            await Dialogs();
            await Screens();
            await Combat();
            await Transition();
            await CombatWin();
            await Flight();
            await FlightLooks();
            await DebugOverlay();
            await Widescreen();
            await Bosses();
            await BossDepth();
            await Enemies();
            await Mode7Groups();
            await Ship();
        }

        /// <summary>The Ship of the Imagination: <c>ship-on-moon</c>, <c>ship-on-overworld</c>, <c>bridge-door-dark</c>, <c>bridge-dark</c>, <c>bridge-door-lit</c>, <c>bridge-lit</c>, <c>bridge-console-lit</c>,
        /// <c>console-menu</c>, <c>console-where-to</c>, <c>disc-on-moon</c>, <c>disc-found</c>, <c>boss-drop</c> and <c>star-streak</c>
        /// (a mid-transition frame). Each one is set up from a fresh game, which is put back after.</summary>
        async Task Ship()
        {
            var player = _main.GetNode<PlayerController>("PlayerController");
            var oldForce = DebugKeys.ForceDebugBuild;
            try
            {
                // the ship standing outside (the view centred on the party, so it stands beside the ship to show all of it)
                foreach (var (map, at, spot, file) in new[] {
                    ("moon", Saganrpg.Core.World.ShipPlace.Moon, new Vector2I(1250, 960), "ship-on-moon.png"),
                    ("mode7", Saganrpg.Core.World.ShipPlace.Overworld, new Vector2I(1280, 670), "ship-on-overworld.png") })
                {
                    _game.NewGame();
                    _game.ShipAt = at;
                    _game.ChangeMap(map);
                    _game.PlaceParty(spot, Saganrpg.Core.Direction.Up);
                    player.SimulateTick(null);
                    await Wait(0.3);
                    await Save(file);
                }

                // the bridge, dark and lit: from the door looking up the hall, then at the console
                _game.NewGame();
                _game.ChangeMap("ship");
                _game.PlaceParty(new Vector2I(336, 960), Saganrpg.Core.Direction.Up);
                player.SimulateTick(null);
                await Wait(0.3);
                await Save("bridge-door-dark.png");
                _game.PlaceParty(new Vector2I(336, 400), Saganrpg.Core.Direction.Up);
                player.SimulateTick(null);
                await Wait(0.3);
                await Save("bridge-dark.png");
                await FloorIsDrawn("dark bridge");
                _game.PlaceParty(new Vector2I(336, 960), Saganrpg.Core.Direction.Up);
                player.SimulateTick(null);
                _game.ShipPowered = true;
                _game.CurrentMap!.ApplyShipLighting();
                await Wait(0.6);
                await Save("bridge-door-lit.png");
                _game.PlaceParty(new Vector2I(336, 400), Saganrpg.Core.Direction.Up);
                player.SimulateTick(null);
                await Wait(0.6);
                await Save("bridge-lit.png");
                await FloorIsDrawn("bridge lit by power-up");
                // where Carl stops against the console's chair (feet at its foot): the camera is high enough to show the whole screen glass (x 242-476, y 118-238)
                _game.PlaceParty(new Vector2I(336, 330), Saganrpg.Core.Direction.Up);
                player.SimulateTick(null);
                await Wait(0.4);
                await Save("bridge-console-lit.png");
                // level with the desk's top, just outside its blocker: Carl must show whole beside the wing, not hide behind it
                _game.PlaceParty(new Vector2I(258, 295), Saganrpg.Core.Direction.Up);
                player.SimulateTick(null);
                await Wait(0.4);
                await Save("bridge-beside-desk.png");
                // a bridge that loads already powered (a saved ship, or after travel) must draw its floor too
                _game.ChangeMap("ship");
                _game.PlaceParty(new Vector2I(336, 400), Saganrpg.Core.Direction.Up);
                player.SimulateTick(null);
                await Wait(0.4);
                await FloorIsDrawn("bridge loaded powered");

                // the powered console's menu and its Where to? submenu
                var console = _game.CurrentMap!.Actors!.GetChildren().OfType<ConsoleObject>().First();
                _game.EmitSignal(Game.SignalName.InteractRequested, console);
                if (_game.CurrentScreen is not ConsoleMenu menu) { Fail("the powered console opened no menu"); return; }
                await Wait(0.3);
                await Save("console-menu.png");
                menu.Press("accept"); // Where to?
                if (menu.Prompt != "Where to?") Fail($"console-where-to: prompt '{menu.Prompt}'");
                await Wait(0.3);
                await Save("console-where-to.png");
                _game.CloseScreen();

                // the star streak, frozen mid-way (0.9 s into the streak)
                var streak = new StarStreakTransition();
                _main.AddChild(streak);
                streak.SetProcess(false);
                streak.Advance(StarStreakTransition.FadeInSeconds + 0.9);
                if (streak.Phase != StarStreakTransition.Stage.Streak) Fail($"star-streak: phase {streak.Phase}");
                await Wait(0.2);
                await Save("star-streak.png");
                streak.Free();

                // the hidden disc on the moon, then found
                _game.NewGame();
                _game.ChangeMap("moon");
                var disc = _game.CurrentMap!.Actors!.GetNode<PickupObject>("Disc_hidden");
                _game.PlaceParty(new Vector2I((int)disc.Position.X - 140, (int)disc.Position.Y - 20), Saganrpg.Core.Direction.Right);
                player.SimulateTick(null);
                await Wait(0.3);
                await Save("disc-on-moon.png");
                _game.PlaceParty(new Vector2I((int)disc.Position.X - 35, (int)disc.Position.Y), Saganrpg.Core.Direction.Right);
                _game.EmitSignal(Game.SignalName.InteractRequested, disc);
                if (_game.CurrentScreen is not DialogBox found || found.Text != "You found an ATOMIC ENERGY DISC!") { Fail("disc-found: no found dialog"); return; }
                await Wait(0.3);
                await Save("disc-found.png");
                _game.CloseScreen();

                // Flitch beaten: the dialogs, then the drop message
                DebugKeys.ForceDebugBuild = true;
                _game.NewGame();
                _game.ChangeMap("moon");
                var flitch = _game.CurrentMap!.Actors!.GetNode<NpcSpawn>("Npc_flitch");
                _main.GetNode<CombatDirector>("CombatDirector").Begin(new[] { flitch.Character! }, flitch);
                if (_game.CurrentScreen is not CombatScreen fight) { Fail("boss-drop: no fight"); return; }
                fight.Press("debug_overlay");
                var dbg = fight.Box("debug");
                dbg.Select(dbg.ItemLabels.ToList().IndexOf("Win now"));
                fight.Press("accept");
                for (int i = 0; i < 6 && _game.CurrentScreen is DialogBox d && d.Text != "Flitch dropped an ATOMIC ENERGY DISC!"; i++) d.Press("accept");
                if (_game.CurrentScreen is not DialogBox drop || drop.Text != "Flitch dropped an ATOMIC ENERGY DISC!") { Fail($"boss-drop: screen {_game.CurrentScreen?.GetType().Name}"); return; }
                await Wait(0.3);
                await Save("boss-drop.png");
                drop.Press("accept");
            }
            finally
            {
                DebugKeys.ForceDebugBuild = oldForce;
                if (_game.CurrentScreen != null) _game.CloseScreen();
                _game.NewGame();
                player.SimulateTick(null);
            }
        }

        static readonly string[] EnemyIds = { "tvrtle", "chickitten", "chickitten_purple", "dogs", "maymum", "flitch", "moon_pig" };

        /// <summary>Each new enemy fighting alone, at 16:9 (an 853x480 view): <c>enemy-&lt;id&gt;-idle.png</c>; the two with an
        /// own attack animation (tvrtle, flitch) also halfway through it: <c>enemy-&lt;id&gt;-attack.png</c>.</summary>
        async Task Enemies()
        {
            var player = _main.GetNode<PlayerController>("PlayerController");
            try
            {
                await AtWindowSize(new Vector2I(1706, 960));
                foreach (var id in EnemyIds)
                {
                    _game.NewGame();
                    var data = DataCache.Character(id);
                    var (screen, battle) = OpenFight(new[] { data });
                    await Wait(0.3);
                    await Save($"enemy-{id}-idle.png");
                    var view = screen.ViewOf(battle.Enemies[0]);
                    if (view.HasAttackAnimation != (id == "tvrtle" || id == "flitch")) Fail($"{id}: attack animation is {view.HasAttackAnimation}");
                    if (view.HasAttackAnimation)
                    {
                        var frames = view.Sprite.SpriteFrames!;
                        double seconds = 0;
                        for (int i = 0, n = frames.GetFrameCount("attack"); i < n; i++) seconds += frames.GetFrameDuration("attack", i);
                        seconds /= frames.GetAnimationSpeed("attack");
                        view.ShowAttack(() => { });
                        await Wait(seconds / 2);
                        if (view.Sprite.Animation != "attack") Fail($"{id}: not mid-attack ({view.Sprite.Animation})");
                        await Save($"enemy-{id}-attack.png");
                        await Wait(seconds);
                    }
                    _game.CloseScreen();
                }
            }
            finally
            {
                if (_game.CurrentScreen != null) _game.CloseScreen();
                _game.NewGame();
                await AtWindowSize(Game.BaseView);
                player.SimulateTick(null);
            }
        }

        /// <summary>The party just above Flitch's base (partly behind his art) and just below it (in front), 16:9:
        /// <c>boss-depth-behind.png</c>, <c>boss-depth-front.png</c>.</summary>
        async Task BossDepth()
        {
            var player = _main.GetNode<PlayerController>("PlayerController");
            try
            {
                await AtWindowSize(new Vector2I(1706, 960));
                _game.NewGame();
                _game.ChangeMap("test");
                var spawn = _game.CurrentMap!.Actors!.GetNode<NpcSpawn>("Npc_flitch");
                var rect = spawn.BlockerRect;
                var f = _game.Leader!.FeetLocal;
                int x = rect.X + rect.W / 2 - (f.X + f.W / 2);
                _game.PlaceParty(new Vector2I(x, rect.Y - (f.Y + f.H) - 2), Saganrpg.Core.Direction.Down);
                player.SimulateTick(null);
                await Wait(0.3);
                await Save("boss-depth-behind.png");
                _game.PlaceParty(new Vector2I(x, rect.Y + rect.H - f.Y + 2), Saganrpg.Core.Direction.Up);
                player.SimulateTick(null);
                await Wait(0.3);
                await Save("boss-depth-front.png");
            }
            finally
            {
                _game.NewGame();
                await AtWindowSize(Game.BaseView);
                player.SimulateTick(null);
            }
        }

        /// <summary>Each of mode7's random groups as a fight at 16:9: <c>mode7-group-&lt;n&gt;.png</c>.</summary>
        async Task Mode7Groups()
        {
            var player = _main.GetNode<PlayerController>("PlayerController");
            var map = GD.Load<PackedScene>("res://maps/mode7.tscn").Instantiate<GameMap>();
            System.Collections.Generic.List<System.Collections.Generic.IReadOnlyList<CharacterData>> groups;
            try { groups = map.EncounterGroupsOrSingle().ToList(); }
            finally { map.Free(); }
            try
            {
                await AtWindowSize(new Vector2I(1706, 960));
                for (int g = 0; g < groups.Count; g++)
                {
                    _game.NewGame();
                    OpenFight(groups[g].ToArray());
                    await Wait(0.3);
                    await Save($"mode7-group-{g}.png");
                    _game.CloseScreen();
                }
            }
            finally
            {
                if (_game.CurrentScreen != null) _game.CloseScreen();
                _game.NewGame();
                await AtWindowSize(Game.BaseView);
                player.SimulateTick(null);
            }
        }

        /// <summary>The test map's three bosses in a row, in a 21:9 window (a 1120x480 view) so all of them fit.</summary>
        async Task Bosses()
        {
            var player = _main.GetNode<PlayerController>("PlayerController");
            try
            {
                await AtWindowSize(new Vector2I(2240, 960));
                _game.NewGame();
                _game.ChangeMap("test");
                _game.PlaceParty(new Vector2I(200, 480), Saganrpg.Core.Direction.Right);
                player.SimulateTick(null);
                await Wait(0.3);
                await Save("bosses-test-map.png");
            }
            finally
            {
                _game.NewGame();
                await AtWindowSize(Game.BaseView);
                player.SimulateTick(null);
            }
        }

        /// <summary>16:9 at 2x (1706x960, an 853x480 view): mode7, the townsman's dialog, the ghost fight and flight;
        /// 21:9 (2240x960, a 1120x480 view): the dungeon, centred sideways. The window is put back to 640x480 after.</summary>
        async Task Widescreen()
        {
            var player = _main.GetNode<PlayerController>("PlayerController");
            try
            {
                await AtWindowSize(new Vector2I(1706, 960));
                _game.NewGame();
                _game.ChangeMap("mode7");
                player.SimulateTick(null);
                await Wait(0.3);
                await Save("wide-map.png");

                _game.EmitSignal(Game.SignalName.InteractRequested, _game.CurrentMap!.Actors!.GetNode<NpcSpawn>("Npc_townsman"));
                if (_game.CurrentScreen is not DialogBox) Fail("16:9: the townsman opened no dialog");
                await Wait(0.3);
                await Save("wide-dialog.png");
                _game.CloseScreen();

                var (screen, _) = OpenGhostFight();
                if (screen.CurrentBox != screen.Box("actions")) Fail("16:9: Carl's actions box didn't open");
                await Wait(0.3);
                await Save("wide-combat.png");
                _game.CloseScreen();

                var flight = TakeOffFromMode7();
                if (flight == null) return;
                for (int t = 0; t < 20; t++) flight.SimulateTick(true, false, false, false, false, false);
                await Wait(0.5);
                await Save("wide-flight.png");

                await AtWindowSize(new Vector2I(2240, 960));
                _game.NewGame();
                _game.ChangeMap("dungeon");
                player.SimulateTick(null);
                await Wait(0.3);
                await Save("ultrawide-dungeon.png");
            }
            finally
            {
                if (_game.CurrentScreen != null) _game.CloseScreen();
                _game.NewGame();
                await AtWindowSize(Game.BaseView);
                player.SimulateTick(null);
            }
        }

        /// <summary>Sets the window to <paramref name="size"/> and gives the window and the view a moment to follow.</summary>
        async Task AtWindowSize(Vector2I size)
        {
            GetTree().Root.Size = size;
            await Wait(0.3);
            if (GetTree().Root.Size != size) Fail($"window is {GetTree().Root.Size}, asked for {size}");
        }

        /// <summary>A fresh game on mode7 with the airship's Fly taken: the flight screen, or null (a failure).</summary>
        FlightScreen? TakeOffFromMode7(ShipPlace shipAt = ShipPlace.Moon)
        {
            _game.NewGame();
            _game.ShipAt = shipAt;
            _game.ChangeMap("mode7");
            _game.EmitSignal(Game.SignalName.FlightRequested, _game.CurrentMap!.Actors!.GetNode<AirshipObject>("Airship"));
            if (_game.CurrentScreen is FlightScreen flight)
            {
                for (int t = 0; t < FlightModel.TakeOffTicks; t++) flight.SimulateTick(false, false, false, false, false, false);
                return flight;
            }
            Fail("Fly opened no flight screen");
            return null;
        }

        /// <summary>The debug overlay open on mode7 with the collision view on behind it.</summary>
        async Task DebugOverlay()
        {
            var player = _main.GetNode<PlayerController>("PlayerController");
            try
            {
                _game.NewGame();
                _game.ChangeMap("mode7");
                player.SimulateTick(null);
                DebugLog.Clear();
                foreach (var line in new[] { "Interact: Airship (Airship) on mode7", "Flight from mode7", "Random encounter on mode7" })
                    DebugLog.Write(line);
                _game.DebugShowCollision = true;
                _game.OpenScreen(DebugScreen.Create());
                if (_game.CurrentScreen is not DebugScreen) { Fail("the overlay didn't open"); return; }
                await Wait(0.5);
                await Save("debug.png");
                var screen = (DebugScreen)_game.CurrentScreen!;
                screen.Box("maps").Select(2);
                screen.Press("accept");
                var labels = screen.Box("fights").ItemLabels;
                int longest = 0;
                for (int i = 1; i < labels.Count; i++) if (labels[i].Length > labels[longest].Length) longest = i;
                screen.Box("fights").Select(longest);
                await Wait(0.5);
                await Save("debug-fights.png");
            }
            finally
            {
                DebugLog.Clear();
                _game.NewGame();
                player.SimulateTick(null);
            }
        }

        /// <summary>Mode 7 from the airship's home on mode7: just after takeoff (20 forward ticks), then hovering over the
        /// castle rock with landing blocked (red shadow). The map is put back afterwards.</summary>
        async Task Flight()
        {
            var player = _main.GetNode<PlayerController>("PlayerController");
            try
            {
                if (TakeOffFromMode7() is not { } flight) return;
                for (int t = 0; t < 20; t++) flight.SimulateTick(true, false, false, false, false, false);
                await Wait(0.5);
                if ((flight.Ground.MaterialOverride as StandardMaterial3D)?.AlbedoTexture is not { } ground || ground.GetWidth() <= 1)
                    Fail("the ground is still the 1x1 placeholder");
                await Save("flight.png");

                var rock = FlightSmoke.CastleRock(_game.CurrentMap!);
                flight.TestPlace(rock.X, rock.Y);
                if (!flight.LandingBlocked || !flight.ShadowShowsBlocked) Fail("landing not blocked over the castle rock");
                await Wait(0.3);
                await Save("flight-blocked.png");
                if (!FlightScreen.GroundCached("mode7")) Fail("mode7's rendered ground was not cached");

                // the next takeoff from mode7 gets the cached ground at once, with no render
                _game.NewGame();
                _game.ChangeMap("mode7");
                _game.EmitSignal(Game.SignalName.FlightRequested, _game.CurrentMap!.Actors!.GetNode<AirshipObject>("Airship"));
                if (_game.CurrentScreen is not FlightScreen again) { Fail("cached flight didn't open"); return; }
                if ((again.Ground.MaterialOverride as StandardMaterial3D)?.AlbedoTexture is not { } cached || cached.GetWidth() <= 1)
                    Fail("second takeoff did not use the cached ground");
                again.SetPhysicsProcess(false);   // hold the hop where the test puts it while the shots are taken
                await Wait(0.3);
                await Save("flight-takeoff-0.png");   // on the ground, about to rise
                for (int t = 0; t < FlightModel.TakeOffTicks / 2; t++) again.SimulateTick(false, false, false, false, false, false);
                await Wait(0.3);
                await Save("flight-takeoff-1.png");   // halfway up
                again.SetPhysicsProcess(true);
                if (again.GetNodeOrNull("GroundCapture") != null) Fail("second takeoff rendered the ground again");

                // closed (by a new game) before its ground is drawn: the pending render must just give up
                FlightScreen.ClearGroundCache();
                _game.NewGame();
                _game.ChangeMap("mode7");
                _game.EmitSignal(Game.SignalName.FlightRequested, _game.CurrentMap!.Actors!.GetNode<AirshipObject>("Airship"));
                if (_game.CurrentScreen is not FlightScreen) { Fail("second flight didn't open"); return; }
                _game.NewGame();
                await Wait(0.3);
                if (_game.MapHost is not Node2D { Visible: true }) Fail("MapHost hidden after a flight closed without landing");
            }
            finally
            {
                _game.NewGame();
                player.SimulateTick(null);
            }
        }

        /// <summary>Mode 7 with the ship on the overworld, from three spots (trees and the castle, the big tree and the ship, the
        /// small trees), as look A (things face you) and then look C (crossed cut-outs). The look is put back to face-you.</summary>
        async Task FlightLooks()
        {
            var player = _main.GetNode<PlayerController>("PlayerController");
            DebugKeys.ForceDebugBuild = true;
            try
            {
                if (TakeOffFromMode7(ShipPlace.Overworld) is not { } flight) return;
                var spots = new[]
                {
                    (new Vector2(1130, 1250), -0.12f, 200f), (new Vector2(1750, 640), -Mathf.Pi / 2, 150f), (new Vector2(640, 760), -0.22f, 100f),
                };
                foreach (var (look, prefix) in new[] { (FlightLook.FaceYou, "flight-a-"), (FlightLook.Crossed, "flight-c-") })
                {
                    if (_game.FlightLook != look) flight.ToggleLook();
                    for (int i = 0; i < spots.Length; i++)
                    {
                        flight.TestPlace(spots[i].Item1.X, spots[i].Item1.Y, spots[i].Item2, spots[i].Item3);
                        await Wait(0.6);
                        await Save($"{prefix}{i + 1}.png");
                    }
                }
            }
            finally
            {
                _game.FlightLook = FlightLook.FaceYou;
                DebugKeys.ForceDebugBuild = null;
                _game.NewGame();
                player.SimulateTick(null);
            }
        }

        /// <summary>Opens a fight against 3 File Ghosts and picks Carl: his actions box should be open.</summary>
        (CombatScreen Screen, Battle Battle) OpenGhostFight()
        {
            var ghost = DataCache.Character("file ghost");
            var (screen, battle) = OpenFight(new[] { ghost, ghost, ghost });
            screen.Press("accept");   // Carl
            return (screen, battle);
        }

        /// <summary>Opens a fight of the party against <paramref name="enemies"/> (the screen is on the first party member's turn).</summary>
        (CombatScreen Screen, Battle Battle) OpenFight(CharacterData[] enemies)
        {
            var party = _game.Party;
            var members = party.Members.ToList();
            var battle = new Battle(members.Select((m, i) => CombatSetup.FromMember(m, party, i)).ToList(),
                enemies.Select((e, i) => CombatSetup.FromEnemy(e, i)).ToList(), party.Inventory, CombatSetup.Items(), new LowRandom());
            var screen = CombatScreen.Create(battle, members, enemies, _ => { });
            _game.OpenScreen(screen);
            return (screen, battle);
        }

        /// <summary>The pixelate into a fight on mode7, frozen twice: the map breaking up (0.8 s in, ~28 px blocks) and
        /// the fight coming back (0.5 s into the return, ~17 px blocks).</summary>
        async Task Transition()
        {
            var director = _main.GetNode<CombatDirector>("CombatDirector");
            _game.Transitions = true;
            try
            {
                _game.NewGame();
                _game.ChangeMap("mode7");
                _main.GetNode<PlayerController>("PlayerController").SimulateTick(null);
                await Wait(0.3);
                director.Begin(new[] { DataCache.Character("file ghost") }, null);
                var t = director.Transition;
                if (t == null) { Fail("no transition"); return; }
                t.SetProcess(false);
                t.Advance(0.8);
                await Wait(0.2);
                await Save("transition-out.png");
                t.Advance(Saganrpg.Core.World.PixelateCurve.OutSeconds - 0.8 + 0.5);
                await Wait(0.2);
                await Save("transition-in.png");
                t.Advance(10);
                if (_game.CurrentScreen is not CombatScreen) Fail("transition: no fight after it");
            }
            finally
            {
                _game.Transitions = false;
                _game.CloseScreen();
            }
        }

        /// <summary>The battle screen against 3 File Ghosts, with Carl's actions box open.</summary>
        async Task Combat()
        {
            var (screen, battle) = OpenGhostFight();
            if (screen.CurrentBox != screen.Box("actions")) { Fail("Carl's actions box didn't open"); return; }
            await Wait(0.3);
            await Save("combat.png");

            // one turn at normal pace: Carl attacks the first ghost, Phil passes; it must play out on real timers
            screen.Press("accept");   // Attack
            screen.Press("accept");   // first ghost
            screen.Press("accept");   // Phil
            screen.Box("actions").Select(3);
            screen.Press("accept");   // Pass
            if (!screen.Playing) Fail("the turn didn't start playing");
            for (int i = 0; i < 300 && screen.Playing; i++) await Wait(0.05);
            if (screen.Playing || !screen.InputEnabled) Fail("the turn didn't finish playing within 15 s");
            if (battle.Enemies[0].Hp >= battle.Enemies[0].MaxHp) Fail("Carl's attack didn't land");
            await Save("combat-after-turn.png");

            // the debug menu over the fight, after one ghost is hurt to 1 HP
            var oldForce = DebugKeys.ForceDebugBuild;
            DebugKeys.ForceDebugBuild = true;
            try
            {
                screen.Press("debug_overlay");
                if (!screen.DebugOpen) { Fail("the combat debug menu didn't open"); return; }
                screen.Box("debug").Select(4); screen.Press("accept");   // Hurt enemy
                screen.Press("accept");                                  // the first living ghost
                await Wait(0.3);
                await Save("combat-debug.png");
            }
            finally { DebugKeys.ForceDebugBuild = oldForce; }
            _game.CloseScreen();
        }

        /// <summary>Normal pace, real timers, the real director: Carl's Millions and Millions beats the townsman, so the win
        /// dialog must open from a timer callback (the view that owned it is gone by then), then two X's close it and
        /// give the map its input back. Game state and the random source are restored afterwards.</summary>
        async Task CombatWin()
        {
            var player = _main.GetNode<PlayerController>("PlayerController");
            var director = _main.GetNode<CombatDirector>("CombatDirector");
            var oldRandom = _game.CombatRandom;
            try
            {
                _game.NewGame();
                _game.CombatRandom = new LowRandom();
                _game.ChangeMap("mode7");
                var townsman = _game.CurrentMap!.Actors!.GetNode<NpcSpawn>("Npc_townsman");
                director.Begin(new[] { townsman.Character! }, townsman);
                if (_game.CurrentScreen is not CombatScreen screen) { Fail("the townsman fight didn't open"); return; }
                screen.Press("accept"); screen.Box("actions").Select(1); screen.Press("accept");   // Carl, Science
                screen.Press("accept");                                                             // Millions and Millions!
                screen.Press("accept");                                                             // the townsman
                screen.Press("accept"); screen.Box("actions").Select(3); screen.Press("accept");   // Phil passes
                if (!screen.Playing) { Fail("the winning turn didn't start playing"); return; }
                for (int i = 0; i < 600 && _game.CurrentScreen == screen; i++) await Wait(0.05);
                if (_game.CurrentScreen is not DialogBox win || win.Text != "You've done it!")
                {
                    Fail($"after the winning turn: {_game.CurrentScreen?.GetType().Name} '{(_game.CurrentScreen as DialogBox)?.Text}', not the win dialog");
                    return;
                }
                await Wait(0.3);
                await Save("combat-win.png");
                win.Press("accept");
                win.Press("accept");
                if (_game.CurrentScreen != null) Fail($"screen after closing the win dialog: {_game.CurrentScreen.GetType().Name}");
                player.SimulateTick(null);
                if (_game.InputLocked) Fail("input still locked after the win dialog closed");
            }
            finally
            {
                _game.CombatRandom = oldRandom;
                if (_game.CurrentScreen != null) _game.CloseScreen();
                _game.NewGame();
                player.SimulateTick(null);
            }
        }

        void Fail(string msg) { _failures++; GD.PrintErr("FAIL: " + msg); }

        /// <summary>Joshua's shop (pointer on BUY), the character screen (full bars) and the equipment screen
        /// (Phil selected: his slots, the inventory below).</summary>
        async Task Screens()
        {
            _game.ChangeMap("mode7");
            _game.EmitSignal(Game.SignalName.InteractRequested, _game.CurrentMap!.Actors!.GetNode<NpcSpawn>("Npc_joshua"));
            if (_game.CurrentScreen is not ShopScreen) { Fail("Joshua opened no shop"); return; }
            await Wait(0.3);
            await Save("shop.png");
            _game.CloseScreen();

            _game.EmitSignal(Game.SignalName.MenuRequested);
            if (_game.CurrentScreen is not CharacterScreen cs) { Fail("no character screen"); return; }
            await Wait(0.3);
            foreach (var bar in cs.HpBars) if (bar.FillFraction != 1f) Fail($"hp bar at {bar.FillFraction}");
            foreach (var bar in cs.SpBars) if (bar.FillFraction != 1f) Fail($"sp bar at {bar.FillFraction}");
            await Save("character.png");

            cs.Press("accept");     // EQUIPMENT
            cs.Press("move_down");  // Phil
            cs.Press("accept");
            if (_game.CurrentScreen is not EquipmentScreen es) { Fail("no equipment screen"); return; }
            es.Press("move_right");
            es.Press("accept");     // Phil's slots
            await Wait(0.3);
            await Save("equipment.png");
            _game.CloseScreen();
        }

        /// <summary>On mode7: the townsman's opening prompt with its choices, and a box's gift-card message.</summary>
        async Task Dialogs()
        {
            _game.ChangeMap("mode7");
            var actors = _game.CurrentMap!.Actors!;
            _game.EmitSignal(Game.SignalName.InteractRequested, actors.GetNode<NpcSpawn>("Npc_townsman"));
            if (_game.CurrentScreen is not DialogBox) { _failures++; GD.PrintErr("FAIL: townsman opened no dialog"); return; }
            await Wait(0.3);
            await Save("dialog-townsman.png");
            _game.CloseScreen();

            _game.EmitSignal(Game.SignalName.InteractRequested, actors.GetNode<BoxObject>("Box"));
            _game.CurrentScreen?.Press("accept");   // "Give it to me."
            _game.CurrentScreen?.Press("accept");   // "Cruel. Very cruel of you." -> loot
            if (_game.CurrentScreen is not DialogBox d || !d.Text.StartsWith("You found "))
            {
                _failures++;
                GD.PrintErr($"FAIL: no gift-card message ({(_game.CurrentScreen as DialogBox)?.Text})");
                return;
            }
            await Wait(0.3);
            await Save("box-message.png");
            _game.CloseScreen();
        }

        /// <summary>The kit: a vertical box (text plus 3 choices), a 3-column box and a UiBar animating to 60%.</summary>
        async Task Kit()
        {
            var s = new TestScreen();
            _game.OpenScreen(s);
            var grid = s.Add("grid", new Rect2I(20, 20, 400, 100), MenuLayout.Columns, 3);
            foreach (var name in new[] { "Bomb", "Chip x5", "Rare Shoes", "Standard Sword", "Potion", "Nothing" })
                grid.AddMenuText(name, enabled: name != "Nothing");
            var dialog = s.Add("dialog", new Rect2I(20, 280, 600, 125), MenuLayout.Vertical);
            dialog.AddText("I intend to murder you. This line is long enough that it has to wrap inside the box rather than run off its right edge.");
            dialog.AddMenuText("Don't.");
            dialog.AddMenuText("Let's do this.");
            dialog.AddMenuText("Maybe later.", enabled: false);
            var bar = UiBar.Create(new Color("#ff0000"), 100, "hp");
            bar.Position = new Vector2(460, 40);
            s.AddChild(bar);
            var sp = UiBar.Create(new Color("#0000ff"), 100, "sp");
            sp.Position = new Vector2(460, 58);
            s.AddChild(sp);
            s.Switch("dialog");
            bar.SetValue(60);
            await Wait(1.2);
            if (!Mathf.IsEqualApprox(bar.FillFraction, 0.6f)) { _failures++; GD.PrintErr($"FAIL: bar fraction {bar.FillFraction} after 1.2 s"); }
            await Save("kit.png");
            _game.CloseScreen();
        }

        async Task Wait(double seconds) => await ToSignal(GetTree().CreateTimer(seconds), SceneTreeTimer.SignalName.Timeout);

        /// <summary>The bridge's floor is on screen, not the starfield behind it: with the leader at (336, 400) the pixel at (150, 300) is floor,
        /// which is mid-tone or light in both the dim and the lit set (the starfield there would be nearly black).</summary>
        async Task FloorIsDrawn(string when)
        {
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            var c = GetViewport().GetTexture().GetImage().GetPixel(150, 300);
            if (c.G < 0.25f) Fail($"{when}: the floor is not drawn at (150, 300): pixel {c}");
        }

        async Task Save(string file)
        {
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            var path = Path.Combine(_out, file);
            var err = GetViewport().GetTexture().GetImage().SavePng(path);
            if (err != Error.Ok) { _failures++; GD.PrintErr($"FAIL: saving {path}: {err}"); }
            else GD.Print($"saved {path}");
        }
    }
}
