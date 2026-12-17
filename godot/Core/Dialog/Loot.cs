#nullable enable
using System;
using System.Globalization;

namespace Saganrpg.Core.Dialog
{
    public abstract record Loot
    {
        private Loot() { }
        public sealed record Money(int Amount) : Loot;
        public sealed record Item(string Name, int Quantity) : Loot;
        public sealed record Nothing(string Reason) : Loot;
    }

    public static class LootParser
    {
        public static Loot Parse(string contents, int quantity, Func<int, int, int> randRangeInclusive)
        {
            var parts = (contents ?? "").Split(' ', StringSplitOptions.RemoveEmptyEntries);
            if (parts.Length == 0) return new Loot.Nothing("empty contents");
            switch (parts[0])
            {
                case "money":
                    if (parts.Length < 2) return new Loot.Nothing("money without amount");
                    if (parts[1] == "random") return new Loot.Money(randRangeInclusive(1, 8));
                    if (int.TryParse(parts[1], NumberStyles.Integer, CultureInfo.InvariantCulture, out int n))
                        return new Loot.Money(n);
                    return new Loot.Nothing("bad money amount '" + parts[1] + "'");
                case "item":
                    if (parts.Length < 2) return new Loot.Nothing("item without name");
                    return new Loot.Item(string.Join(" ", parts, 1, parts.Length - 1), Math.Max(quantity, 1));
                default:
                    return new Loot.Nothing("unknown contents '" + contents + "'");
            }
        }
    }
}
