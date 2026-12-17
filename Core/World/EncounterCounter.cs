#nullable enable
using Saganrpg.Core.Combat;

namespace Saganrpg.Core.World
{
    /// <summary>
    /// Random-encounter step counter (master checkRandomEncounter): one count per tick,
    /// a fight when the count reaches a threshold drawn from 100-199.
    /// </summary>
    public sealed class EncounterCounter
    {
        private readonly IRandom _random;

        public int Count { get; private set; }
        public int Threshold { get; private set; }

        public EncounterCounter(IRandom random)
        {
            _random = random;
            Threshold = Draw();
        }

        /// <summary>Counts one tick. Returns true (and starts a fresh count) when the threshold is reached.</summary>
        public bool Tick()
        {
            Count++;
            if (Count < Threshold) return false;
            Reset();
            return true;
        }

        /// <summary>Count back to 0 with a fresh threshold.</summary>
        public void Reset()
        {
            Count = 0;
            Threshold = Draw();
        }

        private int Draw() => 100 + _random.Index(100);
    }
}
