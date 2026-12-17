#nullable enable
using Godot;

namespace Saganrpg.World
{
    /// <summary>Main scene: hosts the current map, the camera, the player controller and the screen layer; boots on the plane.</summary>
    public partial class Main : Node
    {
        public const string BootMap = "plane2";

        public override void _Ready()
        {
            var game = Game.Instance!;
            game.MapHost = GetNode("MapHost");
            game.ScreenHost = GetNode<Control>("UiLayer/ScreenHost");
            game.ChangeMap(BootMap);
        }

        public override void _UnhandledInput(InputEvent e)
        {
            // Master's action keys fire on key-up.
            if (e.IsActionReleased("toggle_music")) { Game.Instance?.ToggleMusic(); return; }
            if (!e.IsActionReleased("fullscreen")) return;
            var mode = DisplayServer.WindowGetMode();
            DisplayServer.WindowSetMode(mode == DisplayServer.WindowMode.Fullscreen || mode == DisplayServer.WindowMode.ExclusiveFullscreen
                ? DisplayServer.WindowMode.Windowed
                : DisplayServer.WindowMode.Fullscreen);
        }
    }
}
