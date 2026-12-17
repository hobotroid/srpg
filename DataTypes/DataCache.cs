#nullable enable
using System.Collections.Generic;
using Godot;

namespace Saganrpg.Data
{
    /// <summary>Pins data resources for the life of the process. A script-backed Resource (CharacterData, ItemData,
    /// DialogData, SpellData) whose only managed reference is dropped can have its C# wrapper collected while the
    /// engine's resource cache still holds it; the next load of it (GD.Load, or a scene's ext_resource) then returns
    /// null or dies with "gchandle.is_released". <see cref="PreloadAll"/> (called once at startup) loads and holds
    /// every script-backed resource under res://data/, so data that reaches the game only through map scenes
    /// (NpcSpawn.Character, GameMap.EncounterParty, their dialogs and spells) stays pinned too. Load game data
    /// through here (or ItemCatalog) so the wrapper is never dropped.</summary>
    public static class DataCache
    {
        /// <summary>The folders of script-backed resources. data/frames holds SpriteFrames (native, not pinned);
        /// data/items is pinned by ItemCatalog.</summary>
        public static readonly string[] PinnedDirs =
            { "res://data/characters/", "res://data/dialogs/", "res://data/spells/" };

        /// <summary>Every pinned resource, by path.</summary>
        static readonly Dictionary<string, Resource> Pinned = new();

        /// <summary>How many resources are pinned (tests).</summary>
        public static int PinnedCount => Pinned.Count;

        /// <summary>Whether the resource at <paramref name="path"/> is pinned (tests).</summary>
        public static bool IsPinned(string path) => Pinned.ContainsKey(path);

        /// <summary>Loads and pins every .tres in <see cref="PinnedDirs"/> (a ".remap" in an export counts as its
        /// .tres). Safe to call more than once.</summary>
        public static void PreloadAll()
        {
            foreach (var dir in PinnedDirs)
            {
                foreach (var file in ResourceLoader.ListDirectory(dir))
                {
                    var name = file.EndsWith(".remap") ? file[..^6] : file;
                    if (!name.EndsWith(".tres")) continue;
                    var path = dir + name;
                    if (Pinned.ContainsKey(path)) continue;
                    var res = ResourceLoader.Load<Resource>(path);
                    if (res != null) Pinned[path] = res;
                    else GD.PushError("DataCache: cannot load " + path);
                }
            }
        }

        public static CharacterData Character(string id)
        {
            var path = DataPaths.Character(id);
            if (Pinned.TryGetValue(path, out var r) && r is CharacterData c) return c;
            c = GD.Load<CharacterData>(path);
            if (c == null) { GD.PushError("DataCache: cannot load " + path); throw new System.InvalidOperationException("cannot load " + path); }
            Pinned[path] = c;
            return c;
        }
    }
}
