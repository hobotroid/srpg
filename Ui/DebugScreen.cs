#nullable enable
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Core.Ui;
using Saganrpg.World;

namespace Saganrpg.Ui
{
    /// <summary>Debug overlay (D): the last log lines, a status line and a list of every map to warp to.
    /// Z closes it; X on a map closes it and changes to that map at its default arrival.</summary>
    public partial class DebugScreen : Screen
    {
        public static readonly Rect2I MapsRect = new(10, 10, 180, 460);
        public static readonly Rect2I StatusRect = new(200, 10, 430, 70);
        public static readonly Rect2I LogRect = new(200, 90, 430, 380);
        public const int LogLines = 12;

        public static DebugScreen Create()
        {
            var s = new DebugScreen { Name = "DebugScreen" };
            var maps = s.AddBox("maps", MapsRect, MenuLayout.Vertical);
            s.AddBox("status", StatusRect, MenuLayout.Vertical);
            s.AddBox("log", LogRect, MenuLayout.Vertical);

            maps.AddMenuText(RandomFightsLabel(Game.Instance?.RandomFights ?? true), s.ToggleRandomFights, s.Close);
            foreach (var name in MapNames())
            {
                var n = name;
                maps.AddMenuText(n, () => s.Warp(n), s.Close);
            }
            maps.DefaultCancel = s.Close;
            s.SwitchBox("maps");
            return s;
        }

        public override void OnOpened() => Refresh();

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
                + $"  fights {(game.RandomFights ? "on" : "off")}  locked {game.InputLocked}";
        }

        /// <summary>The first item of the maps box: the random-fights switch.</summary>
        public static string RandomFightsLabel(bool on) => on ? "Random fights: on" : "Random fights: off";

        void ToggleRandomFights()
        {
            var game = Game.Instance!;
            game.RandomFights = !game.RandomFights;
            DebugLog.Write($"Random fights {(game.RandomFights ? "on" : "off")}");
            var maps = Box("maps");
            maps.SetItemText(0, RandomFightsLabel(game.RandomFights));
            Refresh();
        }

        void Close() => Game.Instance!.CloseScreen();

        void Warp(string map)
        {
            var game = Game.Instance!;
            game.CloseScreen();
            game.ChangeMap(map);
        }
    }
}
