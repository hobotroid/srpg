#nullable enable
using System.Collections.Generic;
using Godot;

namespace Saganrpg.World
{
    /// <summary>The game's log: prints to the console and keeps the last 200 lines for the debug overlay.</summary>
    public static class DebugLog
    {
        public const int Capacity = 200;

        static readonly List<string> _lines = new();

        public static IReadOnlyList<string> Lines => _lines;

        public static void Write(string message)
        {
            GD.Print(message);
            _lines.Add(message);
            if (_lines.Count > Capacity) _lines.RemoveRange(0, _lines.Count - Capacity);
        }

        public static void Clear() => _lines.Clear();
    }
}
