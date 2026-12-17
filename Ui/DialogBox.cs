#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Saganrpg.Core.Dialog;
using Saganrpg.Core.Ui;
using Saganrpg.Data;
using Saganrpg.World;

namespace Saganrpg.Ui
{
    /// <summary>Master's prompt/choice dialog: one box at the bottom of the screen with the prompt text and its
    /// choices. X advances (the selected choice, or the prompt's own action); Z does nothing. When the
    /// conversation ends the box closes itself and reports the outcome.</summary>
    public partial class DialogBox : Screen
    {
        /// <summary>Master's (20, stageHeight − 200, width − 40, 125).</summary>
        public static readonly Rect2I BoxRect = new(20, 280, 600, 125);

        DialogRunner _runner = null!;
        Action<DialogOutcome> _onFinished = null!;
        MenuBox _box = null!;
        bool _opened, _finishPending, _done;

        public string Text => _runner.Text;
        public IReadOnlyList<string> Choices => _runner.Choices;

        /// <param name="randomBelow">Picks a random text: returns [0, n). Default: Godot's RNG.</param>
        public static DialogBox Create(DialogScript script, Action<DialogOutcome> onFinished, Func<int, int>? randomBelow = null)
        {
            var d = new DialogBox { Name = "DialogBox" };
            d._runner = new DialogRunner(script, randomBelow ?? (n => (int)(GD.Randi() % (uint)n)));
            d._onFinished = onFinished;
            d._box = d.AddBox("dialog", BoxRect, MenuLayout.Vertical);
            d._box.DefaultAccept = () => d.Advance(0);
            d._runner.Start();
            d.ShowPrompt();
            return d;
        }

        /// <summary>The Core script for a dialog resource.</summary>
        public static DialogScript ScriptFrom(DialogData data) => new(
            data.Prompts.Select(p => new DialogPrompt(p.Id, p.Type, p.Text, p.RandomTexts.ToArray(), p.ChoiceIds.ToArray(), p.Action, p.PromptId)).ToList(),
            data.Choices.Select(c => new DialogChoice(c.Id, c.Text, c.PromptId)).ToList());

        void ShowPrompt()
        {
            if (_runner.IsFinished) { Finish(); return; }
            _box.Clear();
            _box.AddText(_runner.Text);
            for (int i = 0; i < _runner.Choices.Count; i++)
            {
                int choice = i;
                _box.AddMenuText(_runner.Choices[i], () => Advance(choice));
            }
            SwitchBox("dialog");
        }

        void Advance(int choice)
        {
            if (_runner.IsFinished) return;
            _runner.Accept(choice);
            ShowPrompt();
        }

        public override void OnOpened()
        {
            _opened = true;
            if (_finishPending) Finish(); // a script that ended before it was shown (e.g. no prompts)
        }

        void Finish()
        {
            if (_done) return;
            if (!_opened) { _finishPending = true; return; }
            _done = true;
            if (Game.Instance?.CurrentScreen == this) Game.Instance.CloseScreen();
            _onFinished(_runner.Outcome ?? new DialogOutcome.End());
        }
    }
}
