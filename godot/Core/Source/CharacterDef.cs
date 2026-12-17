#nullable enable
using System.Collections.Generic;

namespace Saganrpg.Core.Source
{
    public sealed record FrameDef(int Index, string Label, string DefaultLabel, int? Speed, string? Replace);

    public sealed record ChoiceDef(int Id, string Type, string Text, string Action, int? PromptId);

    public sealed record PromptDef(int Id, string Type, string Text, IReadOnlyList<int> ChoiceIds, string? Action,
        IReadOnlyList<string> RandomTexts, int? PromptId);

    public sealed record DialogDef(IReadOnlyList<PromptDef> Prompts, IReadOnlyList<ChoiceDef> Choices);

    public sealed record ConditionActionDef(string Type, string Value, int? Duration);

    public sealed record ConditionDef(string Stat, string Comparison, string Value, IReadOnlyList<ConditionActionDef> Actions);

    public sealed record CharacterDef(
        string Id, string FullName, string Type, int Width, int Height,
        int Hp, int Mp, int Dex, int Str, int Speed, int Level, int HeadY,
        int? PortraitIndex, int? PortraitWidth, int? PortraitHeight, RectI? Collision,
        IReadOnlyList<FrameDef> Frames, IReadOnlyList<string> Spells,
        DialogDef? Dialog, IReadOnlyList<ConditionDef> Conditions);
}
