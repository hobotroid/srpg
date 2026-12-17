#nullable enable
using System.Collections.Generic;
using Godot;

namespace Saganrpg.Data
{
    /// <summary>Pins data resources for the life of the process. A script-backed Resource (CharacterData, ItemData)
    /// whose only managed reference is dropped can have its C# wrapper collected while the engine's resource cache
    /// still holds it; the next GD.Load of it then returns null or dies with "gchandle.is_released". Load game
    /// data through here (or ItemCatalog) so the wrapper is never dropped.</summary>
    public static class DataCache
    {
        static readonly Dictionary<string, CharacterData> Characters = new();

        public static CharacterData Character(string id)
        {
            if (Characters.TryGetValue(id, out var c)) return c;
            var path = DataPaths.Character(id);
            c = GD.Load<CharacterData>(path);
            if (c == null) { GD.PushError("DataCache: cannot load " + path); throw new System.InvalidOperationException("cannot load " + path); }
            return Characters[id] = c;
        }
    }
}
