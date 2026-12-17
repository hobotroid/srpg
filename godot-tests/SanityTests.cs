using System;
using Saganrpg.Core;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class SanityTests
    {
        [Fact]
        public void Direction_HasFourValues()
        {
            Assert.Equal(4, Enum.GetValues<Direction>().Length);
        }
    }
}
