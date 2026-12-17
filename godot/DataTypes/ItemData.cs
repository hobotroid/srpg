using Godot;

namespace Saganrpg.Data
{
    [GlobalClass]
    public partial class ItemData : Resource
    {
        [Export] public int Id { get; set; }
        [Export] public string Name { get; set; } = "";
        [Export] public int IconSmall { get; set; } = -1;
        [Export] public int IconBig { get; set; } = -1;
        [Export] public bool CombatUsable { get; set; }
        /// <summary>"" = none, "damage" or "full_heal" (what using the item in combat does).</summary>
        [Export] public string Effect { get; set; } = "";
        [Export] public int Amount { get; set; }
        [Export] public Godot.Collections.Array<ItemFrameData> Frames { get; set; } = new();
    }
}
