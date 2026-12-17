using Saganrpg.Core.Ui;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class ItemLabelsTests
    {
        [Fact]
        public void Inventory_Labels()
        {
            Assert.Equal("Bomb", ItemLabels.Inventory("Bomb", 1));
            Assert.Equal("Chip x5", ItemLabels.Inventory("Chip", 5));
            Assert.Equal("Chip", ItemLabels.Inventory("Chip", 0));
        }
    }
}
