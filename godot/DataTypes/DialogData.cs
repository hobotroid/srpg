using Godot;

namespace Saganrpg.Data
{
    [GlobalClass]
    public partial class DialogData : Resource
    {
        [Export] public Godot.Collections.Array<DialogPromptData> Prompts { get; set; } = new();
        [Export] public Godot.Collections.Array<DialogChoiceData> Choices { get; set; } = new();
    }
}
