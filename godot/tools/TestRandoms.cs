#nullable enable
using System;
using System.Collections.Generic;
using Saganrpg.Core.Combat;

namespace Saganrpg.Tools
{
    /// <summary>A tool-scene IRandom returning queued values (like godot-tests' ScriptedRandom). A value outside
    /// the asked bounds, or a roll with nothing queued, throws.</summary>
    public sealed class ScriptedRandom : IRandom
    {
        readonly Queue<int> _values;

        public ScriptedRandom(params int[] values) { _values = new Queue<int>(values); }

        public int Left => _values.Count;

        public int Range(int low, int high)
        {
            int v = Next();
            if (v < low || v > high) throw new InvalidOperationException($"ScriptedRandom: Range value {v} not in [{low}, {high}]");
            return v;
        }

        public int Index(int count)
        {
            int v = Next();
            if (v < 0 || v >= count) throw new InvalidOperationException($"ScriptedRandom: Index value {v} not below {count}");
            return v;
        }

        int Next()
        {
            if (_values.Count == 0) throw new InvalidOperationException("ScriptedRandom queue is empty");
            return _values.Dequeue();
        }
    }

    /// <summary>Always the lowest roll: Range gives low (so every attack hits for its least damage), Index gives 0.</summary>
    public sealed class LowRandom : IRandom
    {
        public int Range(int low, int high) => low;
        public int Index(int count) => 0;
    }
}
