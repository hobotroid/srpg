#nullable enable
using System;

namespace Saganrpg.Core.World
{
    /// <summary>Whether a standing thing hides the airship from the Mode 7 camera.</summary>
    public static class FlightSight
    {
        /// <summary>True when the obstacle reaches the airship's altitude and its ground circle comes within its radius of
        /// the ground segment from the camera to the airship.</summary>
        public static bool InTheWay(float camX, float camY, float shipX, float shipY, float altitude, FlightObstacle o)
        {
            if (!o.ReachesAirship(altitude)) return false;
            float dx = shipX - camX, dy = shipY - camY;
            float len2 = dx * dx + dy * dy;
            float t = len2 <= 0 ? 0 : Math.Clamp(((o.X - camX) * dx + (o.Y - camY) * dy) / len2, 0f, 1f);
            float px = camX + dx * t - o.X, py = camY + dy * t - o.Y;
            return px * px + py * py <= o.Radius * o.Radius;
        }
    }
}
