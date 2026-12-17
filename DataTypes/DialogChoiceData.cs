using Godot;

namespace Saganrpg.Data
{
    [GlobalClass]
    public partial class DialogChoiceData : Resource
    {
        [Export] public int Id { get; set; }
        [Export] public string Type { get; set; } = "";
        [Export] public string Text { get; set; } = "";
        [Export] public string Action { get; set; } = "";
        [Export] public int PromptId { get; set; } = -1;
    }
}
