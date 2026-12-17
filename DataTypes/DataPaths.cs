using System.Text;

namespace Saganrpg.Data
{
    public static class DataPaths
    {
        public static string Character(string id) => $"res://data/characters/{Slug(id)}.tres";
        public static string Frames(string id) => $"res://data/frames/{Slug(id)}.tres";
        public static string Item(string name) => $"res://data/items/{Slug(name)}.tres";
        public static string Spell(string name) => $"res://data/spells/{Slug(name)}.tres";

        /// <summary>Lowercase; every character that is not a letter or digit becomes '_'.</summary>
        public static string Slug(string s)
        {
            var sb = new StringBuilder(s.Length);
            foreach (var ch in s.ToLowerInvariant())
                sb.Append(char.IsAsciiLetterOrDigit(ch) ? ch : '_');
            return sb.ToString();
        }
    }
}
