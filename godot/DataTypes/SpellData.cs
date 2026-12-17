using Godot;

namespace Saganrpg.Data
{
    [GlobalClass]
    public partial class SpellData : Resource
    {
        [Export] public string Name { get; set; } = "";
        /// <summary>"damage" or "full_heal".</summary>
        [Export] public string Effect { get; set; } = "";
        [Export] public int Amount { get; set; }
        [Export] public int MpCost { get; set; }
    }
}
