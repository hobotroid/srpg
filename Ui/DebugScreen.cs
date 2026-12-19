#nullable enable
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Core.Ui;
using Saganrpg.Core.World;
using Saganrpg.Data;
using Saganrpg.World;

namespace Saganrpg.Ui
{
    /// <summary>Debug overlay (D): the last log lines, a status line and a list of every map to warp to.
    /// Z closes it; X on a map closes it and changes to that map at its default arrival. Opened in flight it sits over
    /// the flight, which carries on when it closes; a warp or a fight ends the flight first.</summary>
    public partial class DebugScreen : Screen
    {
        public static readonly Rect2I MapsRect = new(10, 10, 180, 460);
        public static readonly Rect2I StatusRect = new(200, 10, 430, 70);
        public static readonly Rect2I LogRect = new(200, 90, 430, 380);
        public const int LogLines = 12;
        /// <summary>The fight list's own box: wide enough for the longest group label, over the status and log while it shows.</summary>
        public static readonly Rect2I FightsRect = new(10, 10, 620, 460);

        public static DebugScreen Create()
        {
            var s = new DebugScreen { Name = "DebugScreen" };
            var maps = s.AddBox("maps", MapsRect, MenuLayout.Vertical);
            s.AddBox("status", StatusRect, MenuLayout.Vertical);
            s.AddBox("log", LogRect, MenuLayout.Vertical);

            s.ShowMaps();
            s.AddBox("fights", FightsRect, MenuLayout.Vertical).Visible = false;
            maps.DefaultCancel = s.Close;
            s.SwitchBox("maps");
            return s;
        }

        public override void OnOpened() => Refresh();

        public const string FightLabel = "Fight…";

        /// <summary>Every enemy fought alone (characters of Type random, boss or townsman, sorted by label), then every
        /// random-encounter group of every map (labelled with the map).</summary>
        public static List<(string Label, CharacterData[] Enemies)> FightChoices()
        {
            var singles = new List<(string Label, CharacterData[] Enemies)>();
            var all = new List<CharacterData>();
            foreach (var file in DirAccess.GetFilesAt("res://data/characters"))
            {
                var f = file.EndsWith(".remap") ? file[..^".remap".Length] : file;
                if (!f.EndsWith(".tres")) continue;
                var c = GD.Load<CharacterData>("res://data/characters/" + f);
                if (c != null) all.Add(c);
            }
            // A name shared by two characters (the two Chickittens) also shows the id wherever it is used.
            var shared = all.GroupBy(c => c.FullName).Where(g => g.Count() > 1).Select(g => g.Key).ToHashSet();
            string Member(CharacterData c) => shared.Contains(c.FullName) ? $"{c.FullName} ({c.Id})" : c.FullName;
            foreach (var c in all)
                if (c.Type is "random" or "boss" or "townsman")
                    singles.Add(($"{c.FullName} ({c.Id})", new[] { c }));
            singles.Sort((a, b) => string.CompareOrdinal(a.Label, b.Label));

            var choices = singles;
            foreach (var map in MapNames())
            {
                var scene = GD.Load<PackedScene>($"res://maps/{map}.tscn");
                if (scene == null) continue;
                var node = scene.Instantiate();
                try
                {
                    if (node is GameMap gm)
                        foreach (var group in gm.EncounterGroupsOrSingle())
                            choices.Add(($"{map}: {string.Join(", ", group.Select(Member))}", group.ToArray()));
                }
                finally { node.Free(); }
            }
            return choices;
        }

        /// <summary>Fills the maps box: the random-fights switch, the flight look, Fight..., every map to warp to, then the ship's
        /// power and the raised-land switch.</summary>
        void ShowMaps()
        {
            var maps = Box("maps");
            maps.Clear();
            maps.AddMenuText(RandomFightsLabel(Game.Instance?.RandomFights ?? true), ToggleRandomFights, Close);
            maps.AddMenuText(FlightLookLabel(Game.Instance?.FlightLook ?? FlightLook.FaceYou), ToggleFlightLook, Close);
            maps.AddMenuText(FightLabel, ShowFights, Close);
            foreach (var name in MapNames())
            {
                var n = name;
                maps.AddMenuText(n, () => Warp(n), Close);
            }
            maps.AddMenuText(PowerShipLabel(Game.Instance?.ShipPowered ?? false), PowerTheShip, Close);
            maps.AddMenuText(RaisedLandLabel(Game.Instance?.RaisedLand ?? false), ToggleRaisedLand, Close);
        }

        /// <summary>Replaces the maps box's items with the fight choices; cancel brings the maps back.</summary>
        void ShowFights()
        {
            var fights = Box("fights");
            fights.Clear();
            foreach (var (label, enemies) in FightChoices())
            {
                var e = enemies;
                fights.AddMenuText(label, () => Fight(e), BackToMaps);
            }
            fights.DefaultCancel = BackToMaps;
            ShowOnly("fights");
        }

        /// <summary>Shows the fight list (hiding the other boxes) or the maps, status and log.</summary>
        void ShowOnly(string box)
        {
            bool fights = box == "fights";
            Box("fights").Visible = fights;
            foreach (var n in new[] { "maps", "status", "log" }) Box(n).Visible = !fights;
            SwitchBox(box);
        }

        void BackToMaps()
        {
            ShowOnly("maps");
            Box("maps").Select(2);
        }

        void Fight(CharacterData[] enemies)
        {
            var game = Game.Instance!;
            game.CloseAllScreens();   // over a flight: the flight ends too, the airship back where it took off
            game.RequestDebugFight(enemies);
        }

        /// <summary>The map scenes under res://maps, sorted by name.</summary>
        public static List<string> MapNames()
        {
            var names = new List<string>();
            foreach (var file in DirAccess.GetFilesAt("res://maps"))
            {
                var f = file.EndsWith(".remap") ? file[..^".remap".Length] : file;   // exported scenes are remapped
                if (f.EndsWith(".tscn")) names.Add(f[..^".tscn".Length]);
            }
            names.Sort(System.StringComparer.Ordinal);
            return names;
        }

        /// <summary>Redraws the log (last 12 lines, oldest first) and the status line from the current state.</summary>
        void Refresh()
        {
            var game = Game.Instance!;
            var log = Box("log");
            log.Clear();
            var lines = DebugLog.Lines;
            if (lines.Count > 0) log.AddText(string.Join("\n", lines.Skip(Mathf.Max(0, lines.Count - LogLines))));
            var status = Box("status");
            status.Clear();
            status.AddText(StatusLine(game));
        }

        public static string StatusLine(Game game)
        {
            var pos = game.Leader?.PixelPos ?? default;
            return $"map {game.CurrentMap?.MapName}  pos {pos.X},{pos.Y}  encounter {game.Encounters.Count}/{game.Encounters.Threshold}"
                + $"  fights {(game.RandomFights ? "on" : "off")}  raised land {(game.RaisedLand ? "on" : "off")}  locked {game.InputLocked}";
        }

        /// <summary>The first item of the maps box: the random-fights switch.</summary>
        public static string RandomFightsLabel(bool on) => on ? "Random fights: on" : "Random fights: off";

        /// <summary>The second item of the maps box: how things stand in Mode 7 flight.</summary>
        public static string FlightLookLabel(FlightLook look) => look == FlightLook.Crossed ? "Flight look: crossed" : "Flight look: face you";

        void ToggleFlightLook()
        {
            var game = Game.Instance!;
            game.FlightLook = game.FlightLook == FlightLook.FaceYou ? FlightLook.Crossed : FlightLook.FaceYou;
            DebugLog.Write($"Flight look {game.FlightLook}");
            Box("maps").SetItemText(1, FlightLookLabel(game.FlightLook));
            Refresh();
        }

        void ToggleRandomFights()
        {
            var game = Game.Instance!;
            game.RandomFights = !game.RandomFights;
            DebugLog.Write($"Random fights {(game.RandomFights ? "on" : "off")}");
            var maps = Box("maps");
            maps.SetItemText(0, RandomFightsLabel(game.RandomFights));
            Refresh();
        }

        /// <summary>The last item of the maps box: it powers the Ship of the Imagination, then reads "Ship powered".</summary>
        public static string PowerShipLabel(bool powered) => powered ? "Ship powered" : "Power the ship";

        void PowerTheShip()
        {
            var game = Game.Instance!;
            if (game.ShipPowered) return;
            game.ShipPowered = true;
            game.CurrentMap?.ApplyShipLighting();
            DebugLog.Write("Ship powered");
            var maps = Box("maps");
            maps.SetItemText(maps.ItemLabels.Count - 2, PowerShipLabel(true));
            Refresh();
        }

        /// <summary>The last item of the maps box: whether the airship's view raises the new world's land (cliffs, mesas, the
        /// climb stand up) or lays it flat. Standing things are billboards either way.</summary>
        public static string RaisedLandLabel(bool on) => on ? "Raised land: on" : "Raised land: off";

        void ToggleRaisedLand()
        {
            var game = Game.Instance!;
            game.RaisedLand = !game.RaisedLand;
            DebugLog.Write($"Raised land {(game.RaisedLand ? "on" : "off")} (the airship's view of the new world)");
            var maps = Box("maps");
            maps.SetItemText(maps.ItemLabels.Count - 1, RaisedLandLabel(game.RaisedLand));
            Refresh();
        }

        void Close() => Game.Instance!.CloseScreen();

        void Warp(string map)
        {
            var game = Game.Instance!;
            game.CloseAllScreens();
            game.ChangeMap(map);
        }
    }
}
