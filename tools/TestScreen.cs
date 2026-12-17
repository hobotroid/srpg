#nullable enable
using Godot;
using Saganrpg.Core.Ui;
using Saganrpg.Ui;

namespace Saganrpg.Tools
{
    /// <summary>A bare screen for kit checks and demo shots: boxes are added from outside.</summary>
    public partial class TestScreen : Screen
    {
        public MenuBox Add(string name, Rect2I rect, MenuLayout layout, int columns = 0) => AddBox(name, rect, layout, columns);
        public void Switch(string name) => SwitchBox(name);
        public int OpenedCount { get; private set; }
        public override void OnOpened() => OpenedCount++;
    }
}
