#nullable enable
using System;
using System.Collections.Generic;
using Godot;
using Saganrpg.Core.Ui;
using Saganrpg.Core.World;
using Saganrpg.World;

namespace Saganrpg.Ui
{
    /// <summary>The powered ship console's menu: the prompt with Where to? / Rest / Leave, and the Where to? submenu with
    /// the other place and Back. Drawn in the dialog's box. Choosing something closes the menu and reports it.
    /// Cancel (Z) leaves from the first menu and goes back from the second.</summary>
    public partial class ConsoleMenu : Screen
    {
        public enum Choice { Leave, Rest, Travel }

        MenuBox _box = null!;
        Action<Choice> _onChosen = null!;
        ShipPlace _at;

        /// <summary>The text above the choices.</summary>
        public string Prompt { get; private set; } = "";
        /// <summary>The choices now shown.</summary>
        public IReadOnlyList<string> Choices => _box.ItemLabels;

        /// <param name="at">Where the ship is now; the submenu offers the other place.</param>
        public static ConsoleMenu Create(ShipPlace at, Action<Choice> onChosen)
        {
            var m = new ConsoleMenu { Name = "ConsoleMenu", _at = at, _onChosen = onChosen };
            m._box = m.AddBox("console", DialogBox.BoxRect, MenuLayout.Vertical);
            m.ShowMain();
            return m;
        }

        void ShowMain()
        {
            Show(ShipRules.ConsolePrompt, () => Close(Choice.Leave),
                (ShipRules.WhereToLabel, ShowWhere),
                (ShipRules.RestLabel, () => Close(Choice.Rest)),
                (ShipRules.LeaveLabel, () => Close(Choice.Leave)));
        }

        void ShowWhere()
        {
            Show(ShipRules.WhereToLabel, ShowMain,
                (ShipRules.LabelOf(ShipRules.Other(_at)), () => Close(Choice.Travel)),
                (ShipRules.BackLabel, ShowMain));
        }

        void Show(string prompt, Action onCancel, params (string Label, Action Then)[] items)
        {
            Prompt = prompt;
            _box.Clear();
            _box.AddText(prompt);
            _box.DefaultCancel = onCancel;
            foreach (var (label, then) in items) _box.AddMenuText(label, then, onCancel);
            SwitchBox("console");
        }

        void Close(Choice choice)
        {
            if (Game.Instance?.CurrentScreen == this) Game.Instance.CloseScreen();
            _onChosen(choice);
        }
    }
}
