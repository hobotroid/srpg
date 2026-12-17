#nullable enable
using Godot;

namespace Saganrpg.Data
{
    [GlobalClass]
    public partial class CharacterData : Resource
    {
        [Export] public string Id { get; set; } = "";
        [Export] public string FullName { get; set; } = "";
        [Export] public string Type { get; set; } = "";
        [Export] public int Width { get; set; }
        [Export] public int Height { get; set; }
        [Export] public int Hp { get; set; }
        [Export] public int Mp { get; set; }
        [Export] public int Dex { get; set; }
        [Export] public int Str { get; set; }
        [Export] public int Speed { get; set; }
        [Export] public int Level { get; set; }
        [Export] public int HeadY { get; set; }
        /// <summary>-1 = none.</summary>
        [Export] public int PortraitIndex { get; set; } = -1;
        /// <summary>Zero = none.</summary>
        [Export] public Vector2I PortraitSize { get; set; }
        [Export] public Rect2I Collision { get; set; }
        [Export] public bool HasCollision { get; set; }
        [Export] public SpriteFrames? Frames { get; set; }
        /// <summary>Blink/alternate label -> the label it replaces (e.g. leftblink -> leftstill).</summary>
        [Export] public Godot.Collections.Dictionary<string, string> FrameReplacements { get; set; } = new();
        /// <summary>Label -> how many ticks that frame is shown (the source's frame "speed", e.g. a blink); only labels that have one.</summary>
        [Export] public Godot.Collections.Dictionary<string, int> FrameTicks { get; set; } = new();
        [Export] public Godot.Collections.Array<SpellData> Spells { get; set; } = new();
        [Export] public DialogData? Dialog { get; set; }
        [Export] public Godot.Collections.Array<ConditionRule> Conditions { get; set; } = new();
    }
}
