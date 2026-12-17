#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Data;

namespace Saganrpg.World
{
    /// <summary>Every item resource under res://data/items/, loaded once.</summary>
    public static class ItemCatalog
    {
        const string Dir = "res://data/items/";
        static List<ItemData>? _all;

        public static IReadOnlyList<ItemData> All => _all ??= Load();

        public static ItemData? ById(int id) => All.FirstOrDefault(i => i.Id == id);

        public static ItemData? ByName(string name) =>
            All.FirstOrDefault(i => string.Equals(i.Name, name, StringComparison.OrdinalIgnoreCase));

        static List<ItemData> Load()
        {
            var items = new List<ItemData>();
            foreach (var file in ResourceLoader.ListDirectory(Dir))
            {
                var name = file.EndsWith(".remap") ? file[..^6] : file;
                if (!name.EndsWith(".tres")) continue;
                var item = ResourceLoader.Load<ItemData>(Dir + name);
                if (item != null) items.Add(item);
                else GD.PushWarning("ItemCatalog: cannot load " + Dir + name);
            }
            return items;
        }
    }
}
