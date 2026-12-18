using Godot;

namespace Saganrpg.Data
{
    /// <summary>One set of enemies a map's random encounter can pick, in order.</summary>
    [GlobalClass]
    public partial class EncounterGroup : Resource
    {
        [Export] public Godot.Collections.Array<CharacterData> Members { get; set; } = new();
    }
}
