using Godot;

namespace Saganrpg.Data
{
    [GlobalClass]
    public partial class ItemFrameData : Resource
    {
        [Export] public int Index { get; set; }
        [Export] public string Label { get; set; } = "";
        [Export] public Vector2I Origin { get; set; }
        [Export] public Vector2I Size { get; set; }
        [Export] public string OffsetX { get; set; } = "0";
        [Export] public string OffsetY { get; set; } = "0";
        [Export] public bool Hide { get; set; }
    }
}
