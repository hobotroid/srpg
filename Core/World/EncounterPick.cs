#nullable enable
using Saganrpg.Core.Combat;

namespace Saganrpg.Core.World
{
    /// <summary>Which of a map's random-encounter groups fights.</summary>
    public static class EncounterPick
    {
        /// <summary>The index of the chosen group; 0 for zero or one group, without drawing a roll.</summary>
        public static int Choose(int groupCount, IRandom random) => groupCount <= 1 ? 0 : random.Index(groupCount);
    }
}
