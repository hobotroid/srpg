using Saganrpg.Core.World;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class ShipRulesTests
    {
        [Theory]
        [InlineData(0, 3)] [InlineData(1, 2)] [InlineData(2, 1)] [InlineData(3, 0)] [InlineData(4, 0)]
        public void MissingCountsDown(int held, int missing) => Assert.Equal(missing, ShipRules.Missing(held));

        [Theory]
        [InlineData(false, 2, false)] [InlineData(false, 3, true)] [InlineData(false, 4, true)] [InlineData(true, 3, false)]
        public void CanPowerUp(bool powered, int held, bool expected) => Assert.Equal(expected, ShipRules.CanPowerUp(powered, held));

        [Fact]
        public void DarkConsoleTexts()
        {
            Assert.Equal("The console is dark. It needs 3 ATOMIC ENERGY DISCS.", ShipRules.DarkConsoleText(0));
            Assert.Equal("The console is dark. It needs 2 more ATOMIC ENERGY DISCS.", ShipRules.DarkConsoleText(1));
            Assert.Equal("The console is dark. It needs 1 more ATOMIC ENERGY DISC.", ShipRules.DarkConsoleText(2));
        }

        [Fact]
        public void PlacesSwapAndNameThemselves()
        {
            Assert.Equal(ShipPlace.Overworld, ShipRules.Other(ShipPlace.Moon));
            Assert.Equal(ShipPlace.Moon, ShipRules.Other(ShipPlace.Overworld));
            Assert.Equal("moon", ShipRules.MapOf(ShipPlace.Moon));
            Assert.Equal("mode7", ShipRules.MapOf(ShipPlace.Overworld));
            Assert.Equal("The moon", ShipRules.LabelOf(ShipPlace.Moon));
            Assert.Equal("The overworld", ShipRules.LabelOf(ShipPlace.Overworld));
            Assert.Equal("The ship touches down on the moon.", ShipRules.LandedText(ShipPlace.Moon));
            Assert.Equal("The ship touches down in the overworld.", ShipRules.LandedText(ShipPlace.Overworld));
        }

        [Fact]
        public void FightsOnlyWhileUnpowered()
        {
            Assert.True(ShipRules.FightsAboard(false));
            Assert.False(ShipRules.FightsAboard(true));
        }

        [Fact]
        public void DropMessageNamesTheBoss()
        {
            Assert.Equal("Flitch dropped an ATOMIC ENERGY DISC!", ShipRules.DropMessage("Flitch"));
            Assert.Equal("Moon Pig dropped an ATOMIC ENERGY DISC!", ShipRules.DropMessage("Moon Pig"));
        }
    }
}
