#nullable enable
namespace Saganrpg.Core.World
{
    public static class CameraMath
    {
        public static (int X, int Y) Scroll(int focusX, int focusY, int mapW, int mapH,
            int viewW = 640, int viewH = 480)
        {
            // Each axis is decided on its own: where the map is no bigger than the view it is centred
            // (a negative offset), otherwise the camera follows the focus, clamped to the map.
            // This replaces master's rule, which scrolled only when the map exceeded the view on both axes.
            return (Axis(focusX, mapW, viewW), Axis(focusY, mapH, viewH));
        }

        private static int Axis(int focus, int map, int view) =>
            map <= view ? -((view - map) / 2) : System.Math.Clamp(focus - view / 2, 0, map - view);
    }
}
