#nullable enable
using System;
using System.Collections.Generic;

namespace Saganrpg.Core.Dialog
{
    public abstract record DialogOutcome
    {
        private DialogOutcome() { }
        public sealed record End : DialogOutcome;
        public sealed record Encounter : DialogOutcome;
        public sealed record Action(string Name) : DialogOutcome;
    }

    public sealed class DialogRunner
    {
        private readonly DialogScript _script;
        private readonly Func<int, int> _randomBelow;
        private DialogPrompt? _current;
        private List<DialogChoice> _currentChoices = new List<DialogChoice>();

        public DialogRunner(DialogScript s, Func<int, int> randomBelow)
        {
            _script = s;
            _randomBelow = randomBelow;
        }

        public string Text { get; private set; } = "";
        public IReadOnlyList<string> Choices { get; private set; } = new string[0];
        public bool IsFinished { get; private set; }
        public DialogOutcome? Outcome { get; private set; }

        public void Start()
        {
            IsFinished = false;
            Outcome = null;
            if (_script.Prompts.Count == 0) { Finish(new DialogOutcome.End()); return; }
            DialogPrompt first = _script.Prompts[0];
            foreach (var p in _script.Prompts)
            {
                if (p.Type == "initial") { first = p; break; }
            }
            Show(first);
        }

        public void Accept(int choiceIndex = 0)
        {
            if (IsFinished || _current == null) return;
            if (_currentChoices.Count > 0)
            {
                if (choiceIndex < 0 || choiceIndex >= _currentChoices.Count) return;
                GoTo(_currentChoices[choiceIndex].PromptId);
                return;
            }
            switch (_current.Action)
            {
                case "prompt":
                    if (_current.PromptId >= 0) GoTo(_current.PromptId);
                    else Finish(new DialogOutcome.End());
                    break;
                case "encounter": Finish(new DialogOutcome.Encounter()); break;
                case "":
                case "end": Finish(new DialogOutcome.End()); break;
                default: Finish(new DialogOutcome.Action(_current.Action)); break;
            }
        }

        private void GoTo(int promptId)
        {
            foreach (var p in _script.Prompts)
            {
                if (p.Id == promptId) { Show(p); return; }
            }
            Finish(new DialogOutcome.End());
        }

        private void Show(DialogPrompt p)
        {
            _current = p;
            Text = p.RandomTexts.Count > 0 ? p.RandomTexts[_randomBelow(p.RandomTexts.Count)] : p.Text;
            _currentChoices = new List<DialogChoice>();
            foreach (int id in p.ChoiceIds)
            {
                foreach (var c in _script.Choices)
                {
                    if (c.Id == id) { _currentChoices.Add(c); break; }
                }
            }
            var texts = new List<string>();
            foreach (var c in _currentChoices) texts.Add(c.Text);
            Choices = texts;
        }

        private void Finish(DialogOutcome o)
        {
            IsFinished = true;
            Outcome = o;
        }
    }
}
