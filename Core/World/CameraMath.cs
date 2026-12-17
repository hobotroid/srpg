#nullable enable
namespace Saganrpg.Core.World
{
    public static class CameraMath
    {
        public static (int X, int Y) Scroll(int focusX, int focusY, int mapW, int mapH,
            int viewW = 640, int viewH = 480)
        {
            // Master's updateScroll only scrolled when the map exceeded the view in both dimensions.
            if (mapW <= viewW || mapH <= viewH) return (0, 0);
            int x = System.Math.Clamp(focusX - viewW / 2, 0, mapW - viewW);
            int y = System.Math.Clamp(focusY - viewH / 2, 0, mapH - viewH);
            return (x, y);
        }
    }
}
