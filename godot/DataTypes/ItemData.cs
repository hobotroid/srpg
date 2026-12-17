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
        [Export] public Godot.Collections.Array<ItemFrameData> Frames { get; set; } = new();
    }
}
