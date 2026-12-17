using System;
using System.Collections.Generic;
using Saganrpg.Core.Combat;
using Xunit;

namespace Saganrpg.Core.Tests
{
    /// <summary>Test IRandom returning queued values, checking each is within the asked bounds.</summary>
    public sealed class ScriptedRandom : IRandom
    {
        private readonly Queue<int> _values;

        public int LastLow { get; private set; }
        public int LastHigh { get; private set; }

        public ScriptedRandom(params int[] values) { _values = new Queue<int>(values); }

        public int Range(int low, int high)
        {
            LastLow = low;
            LastHigh = high;
            int v = Next();
            Assert.InRange(v, low, high);
            return v;
        }

        public int Index(int count)
        {
            int v = Next();
            Assert.True(v >= 0 && v < count, $"Index value {v} not below count {count}");
            return v;
        }

        public void AssertDone() => Assert.True(_values.Count == 0, $"{_values.Count} scripted value(s) left");

        private int Next()
        {
            if (_values.Count == 0) throw new InvalidOperationException("ScriptedRandom queue is empty");
            return _values.Dequeue();
        }
    }
}
