using Godot;

namespace Saganrpg.Data
{
    [GlobalClass]
    public partial class DialogPromptData : Resource
    {
        [Export] public int Id { get; set; }
        [Export] public string Type { get; set; } = "";
        [Export] public string Text { get; set; } = "";
        [Export] public string Action { get; set; } = "";
        [Export] public int[] ChoiceIds { get; set; } = System.Array.Empty<int>();
        [Export] public string[] RandomTexts { get; set; } = System.Array.Empty<string>();
        /// <summary>-1 = none.</summary>
        [Export] public int PromptId { get; set; } = -1;
    }
}
