#nullable enable
using System.Collections.Generic;

namespace Saganrpg.Core.Dialog
{
    public sealed record DialogPrompt(int Id, string Type, string Text, IReadOnlyList<string> RandomTexts,
        IReadOnlyList<int> ChoiceIds, string Action, int PromptId);

    public sealed record DialogChoice(int Id, string Text, int PromptId);

    public sealed class DialogScript
    {
        public IReadOnlyList<DialogPrompt> Prompts { get; }
        public IReadOnlyList<DialogChoice> Choices { get; }

        public DialogScript(IReadOnlyList<DialogPrompt> prompts, IReadOnlyList<DialogChoice> choices)
        {
            Prompts = prompts;
            Choices = choices;
        }

        public static DialogScript Message(string text) => new DialogScript(
            new[] { new DialogPrompt(1, "initial", text, new string[0], new int[0], "", -1) },
            new DialogChoice[0]);
    }
}
