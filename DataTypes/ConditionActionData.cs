using Godot;

namespace Saganrpg.Data
{
    [GlobalClass]
    public partial class ConditionActionData : Resource
    {
        [Export] public string Type { get; set; } = "";
        [Export] public string Value { get; set; } = "";
        [Export] public int Duration { get; set; } = -1;
    }
}
