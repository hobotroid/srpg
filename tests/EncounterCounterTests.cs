using Saganrpg.Core.Combat;
using Saganrpg.Core.World;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class EncounterCounterTests
    {
        [Fact]
        public void ThresholdIs100PlusIndex()
        {
            Assert.Equal(100, new EncounterCounter(new ScriptedRandom(0)).Threshold);
            Assert.Equal(199, new EncounterCounter(new ScriptedRandom(99)).Threshold);
            Assert.Equal(199, new EncounterCounter(new MasterRandom(() => 0.999)).Threshold);
        }

        [Fact]
        public void FiresOnTheThresholdTick()
        {
            var rng = new ScriptedRandom(0, 50);
            var counter = new EncounterCounter(rng);
            for (int i = 1; i <= 99; i++) Assert.False(counter.Tick());
            Assert.Equal(99, counter.Count);
            Assert.True(counter.Tick());
            Assert.Equal(0, counter.Count);
            Assert.Equal(150, counter.Threshold);
            rng.AssertDone();
        }

        [Fact]
        public void ResetDrawsAgain()
        {
            var counter = new EncounterCounter(new ScriptedRandom(0, 7));
            for (int i = 0; i < 10; i++) counter.Tick();
            counter.Reset();
            Assert.Equal(0, counter.Count);
            Assert.Equal(107, counter.Threshold);
        }
    }
}
