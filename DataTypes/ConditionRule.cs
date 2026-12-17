using Godot;

namespace Saganrpg.Data
{
    [GlobalClass]
    public partial class ConditionRule : Resource
    {
        [Export] public string Stat { get; set; } = "";
        [Export] public string Comparison { get; set; } = "";
        [Export] public string Value { get; set; } = "";
        [Export] public Godot.Collections.Array<ConditionActionData> Actions { get; set; } = new();
    }
}
