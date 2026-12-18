using System;
using Saganrpg.Core.Combat;
using Saganrpg.Core.World;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class EncounterPickTests
    {
        sealed class ThrowingRandom : IRandom
        {
            public int Range(int low, int high) => throw new InvalidOperationException("drew a roll");
            public int Index(int count) => throw new InvalidOperationException("drew a roll");
        }

        [Fact]
        public void OneGroupDrawsNothing() => Assert.Equal(0, EncounterPick.Choose(1, new ThrowingRandom()));

        [Fact]
        public void PicksByIndex()
        {
            var random = new ScriptedRandom(2);
            Assert.Equal(2, EncounterPick.Choose(3, random));
            random.AssertDone();
        }
    }
}
