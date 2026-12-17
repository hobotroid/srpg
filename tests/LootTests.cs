using Saganrpg.Core.Dialog;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class LootTests
    {
        private static Loot P(string s, int q = 1) => LootParser.Parse(s, q, (a, b) => 99);

        [Fact]
        public void MoneyRandom_UsesOneToEight()
        {
            int lo = 0, hi = 0;
            var l = LootParser.Parse("money random", 1, (a, b) => { lo = a; hi = b; return 6; });
            Assert.Equal((1, 8), (lo, hi));
            Assert.Equal(new Loot.Money(6), l);
        }

        [Fact]
        public void MoneyFixed() => Assert.Equal(new Loot.Money(5), P("money 5"));

        [Fact]
        public void Item_UsesQuantity() => Assert.Equal(new Loot.Item("chip", 5), P("item chip", 5));

        [Fact]
        public void Item_ZeroQuantityMeansOne() => Assert.Equal(new Loot.Item("chip", 1), P("item chip", 0));

        [Fact]
        public void Malformed_Empty() => Assert.IsType<Loot.Nothing>(P(""));

        [Fact]
        public void Malformed_UnknownKeyword() => Assert.IsType<Loot.Nothing>(P("gold 5"));

        [Fact]
        public void Malformed_BadAmount() => Assert.IsType<Loot.Nothing>(P("money lots"));

        [Fact]
        public void Malformed_MissingName() => Assert.IsType<Loot.Nothing>(P("item"));
    }
}
