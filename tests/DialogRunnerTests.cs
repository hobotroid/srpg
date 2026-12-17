using System.Collections.Generic;
using Saganrpg.Core.Dialog;
using Xunit;

namespace Saganrpg.Core.Tests
{
    public class DialogRunnerTests
    {
        private static readonly string[] NoTexts = new string[0];

        private static DialogPrompt Pr(int id, string type, string text, int[] choices, string action, int promptId = -1)
            => new DialogPrompt(id, type, text, NoTexts, choices, action, promptId);

        private static DialogRunner Run(DialogScript s)
        {
            var r = new DialogRunner(s, n => n - 1);
            r.Start();
            return r;
        }

        private static DialogScript Townsman() => new DialogScript(
            new List<DialogPrompt>
            {
                Pr(1, "initial", "I intend to murder you.", new[] { 1, 2 }, ""),
                Pr(2, "", "Alright.", new int[0], "end"),
                Pr(3, "", "Agreed.", new int[0], "encounter"),
            },
            new List<DialogChoice>
            {
                new DialogChoice(1, "Don't.", 2),
                new DialogChoice(2, "Let's do this.", 3),
            });

        private static DialogScript Boxman() => new DialogScript(
            new List<DialogPrompt>
            {
                Pr(1, "initial", "I may have something for you, but its retrieval would mean the end of my life.", new[] { 1, 2 }, ""),
                Pr(2, "", "Cruel. Very cruel of you.", new int[0], "loot"),
                Pr(3, "", "Thank you.", new int[0], "end"),
            },
            new List<DialogChoice>
            {
                new DialogChoice(1, "Give it to me.", 2),
                new DialogChoice(2, "That price is too high.", 3),
            });

        [Fact]
        public void Start_ShowsInitialPromptAndChoices()
        {
            var r = Run(Townsman());
            Assert.Equal("I intend to murder you.", r.Text);
            Assert.Equal(new[] { "Don't.", "Let's do this." }, r.Choices);
            Assert.False(r.IsFinished);
        }

        [Fact]
        public void ChooseLetsDoThis_ThenAccept_Encounter()
        {
            var r = Run(Townsman());
            r.Accept(1);
            Assert.Equal("Agreed.", r.Text);
            Assert.False(r.IsFinished);
            r.Accept();
            Assert.IsType<DialogOutcome.Encounter>(r.Outcome);
        }

        [Fact]
        public void ChooseDont_ThenAccept_End()
        {
            var r = Run(Townsman());
            r.Accept(0);
            Assert.Equal("Alright.", r.Text);
            Assert.False(r.IsFinished);
            r.Accept();
            Assert.IsType<DialogOutcome.End>(r.Outcome);
        }

        [Fact]
        public void LootPrompt_ReportsAction()
        {
            var r = Run(Boxman());
            r.Accept(0);
            Assert.Equal("Cruel. Very cruel of you.", r.Text);
            r.Accept();
            Assert.Equal(new DialogOutcome.Action("loot"), r.Outcome);
        }

        [Fact]
        public void RandomTexts_PicksByRandomBelow()
        {
            var s = new DialogScript(new[]
            {
                new DialogPrompt(1, "initial", "x", new[] { "a", "b", "c" }, new int[0], "", -1),
            }, new DialogChoice[0]);
            Assert.Equal("c", Run(s).Text);
        }

        [Fact]
        public void MissingPrompt_Ends()
        {
            var s = new DialogScript(new[] { Pr(1, "initial", "q", new[] { 1 }, "") },
                new[] { new DialogChoice(1, "go", 99) });
            var r = Run(s);
            r.Accept(0);
            Assert.True(r.IsFinished);
            Assert.IsType<DialogOutcome.End>(r.Outcome);
        }

        [Fact]
        public void UnknownAction_ReportsAction()
        {
            var r = Run(new DialogScript(new[] { Pr(1, "initial", "q", new int[0], "dance") }, new DialogChoice[0]));
            r.Accept();
            Assert.Equal(new DialogOutcome.Action("dance"), r.Outcome);
        }

        [Fact]
        public void PromptAction_FollowsPromptId()
        {
            var r = Run(new DialogScript(new[]
            {
                Pr(1, "initial", "one", new int[0], "prompt", 2),
                Pr(2, "", "two", new int[0], "end"),
            }, new DialogChoice[0]));
            r.Accept();
            Assert.Equal("two", r.Text);
            Assert.False(r.IsFinished);
        }

        [Fact]
        public void Message_AcceptEnds()
        {
            var r = Run(DialogScript.Message("x"));
            Assert.Equal("x", r.Text);
            Assert.Empty(r.Choices);
            r.Accept();
            Assert.IsType<DialogOutcome.End>(r.Outcome);
        }

        [Fact]
        public void NoPrompts_FinishedOnStart()
        {
            var r = Run(new DialogScript(new DialogPrompt[0], new DialogChoice[0]));
            Assert.True(r.IsFinished);
            Assert.IsType<DialogOutcome.End>(r.Outcome);
        }
    }
}
