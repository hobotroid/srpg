#nullable enable
using Godot;
using Saganrpg.Core.Ui;
using Saganrpg.Ui;
using Saganrpg.World;

namespace Saganrpg.Combat
{
    /// <summary>Shown after a party wipe: a black screen filling the view, with "Game over." and one item, "Try again",
    /// which starts a new game. Z does nothing.</summary>
    public partial class GameOverScreen : Screen
    {
        public static readonly Rect2I BoxRect = new(220, 200, 200, 80);

        public static GameOverScreen Create()
        {
            var s = new GameOverScreen { Name = "GameOverScreen" };
            s.AddChild(new ColorRect { Name = "Background", Color = Colors.Black, MouseFilter = MouseFilterEnum.Ignore, Size = CombatScreen.ScreenSize });
            var box = s.AddBox("gameover", BoxRect, MenuLayout.Vertical);
            box.AddText("Game over.");
            box.AddMenuText("Try again", () => Game.Instance!.NewGame());
            s.SwitchBox("gameover");
            return s;
        }

        protected override bool FullView => true;

        /// <summary>The black background fills the view; the box keeps its place in the centred 640x480 frame.</summary>
        protected override void LayOut(Vector2 view)
        {
            GetNode<ColorRect>("Background").Size = view;
            Box("gameover").Position = BoxRect.Position + FrameOffset;
        }
    }
}
