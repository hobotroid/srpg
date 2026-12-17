#nullable enable
using System;

namespace Saganrpg.Core.Combat
{
    public interface IRandom
    {
        int Range(int low, int high);
        int Index(int count);
    }

    /// <summary>Master's rolls: Range is Math.round(low + r * (high - low)), Index is floor(r * count).</summary>
    public sealed class MasterRandom : IRandom
    {
        private readonly Func<double> _next;

        public MasterRandom(Func<double> next) { _next = next; }

        public MasterRandom() : this(System.Random.Shared.NextDouble) { }

        public int Range(int low, int high) => (int)Math.Floor(low + _next() * (high - low) + 0.5);

        public int Index(int count) => (int)Math.Floor(_next() * count);
    }
}
