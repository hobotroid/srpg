#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;

namespace Saganrpg.Core.World
{
    /// <summary>Where a flight is: rising off its spot, flying, sinking onto a spot, or down (time to show the map).</summary>
    public enum FlightPhase { TakingOff, Flying, Landing, Landed }

    /// <summary>Airship position, heading and altitude for the Mode 7 flight, in map pixels.</summary>
    public sealed class FlightModel
    {
        /// <summary>Ticks (30 a second) to rise from the ground to <see cref="MinAltitude"/>, and to sink to the ground.</summary>
        public const int TakeOffTicks = 30, LandTicks = 30;
        public const float Speed = 10;
        public const float TurnRate = MathF.PI / 60;
        public const float Climb = 10;
        public const float MinAltitude = 100;
        public const float MaxAltitude = 400;
        public const int Half = 24;

        private readonly int _mapWidth;
        private readonly int _mapHeight;

        public float X { get; private set; }
        public float Y { get; private set; }
        /// <summary>Radians; 0 is map north (-y), turning right is clockwise.</summary>
        public float Heading { get; private set; }
        public float Altitude { get; private set; } = MinAltitude;
        public FlightPhase Phase { get; private set; } = FlightPhase.Flying;
        int _phaseTick;
        float _landFrom;

        public FlightModel(float x, float y, int mapWidth, int mapHeight, float heading = 0, float altitude = MinAltitude)
        {
            X = x;
            Y = y;
            _mapWidth = mapWidth;
            _mapHeight = mapHeight;
            Heading = heading;
            Altitude = Math.Clamp(altitude, MinAltitude, MaxAltitude);
        }

        /// <summary>An airship sitting on the ground at (x, y), about to take off: altitude 0, <see cref="FlightPhase.TakingOff"/>.</summary>
        public static FlightModel OnTheGround(float x, float y, int mapWidth, int mapHeight, float heading = 0)
        {
            var m = new FlightModel(x, y, mapWidth, mapHeight, heading) { Phase = FlightPhase.TakingOff };
            m.Altitude = 0;
            return m;
        }

        /// <summary>Starts sinking onto the spot below; only while flying. True if it started.</summary>
        public bool StartLanding()
        {
            if (Phase != FlightPhase.Flying) return false;
            Phase = FlightPhase.Landing;
            _phaseTick = 0;
            _landFrom = Altitude;
            return true;
        }

        /// <summary>One tick of taking off (eased in and out) or landing (slowing near the ground); keys do nothing.</summary>
        void TickHop()
        {
            if (Phase == FlightPhase.Landed) return;
            _phaseTick++;
            if (Phase == FlightPhase.TakingOff)
            {
                float p = Math.Min(1f, _phaseTick / (float)TakeOffTicks);
                Altitude = MinAltitude * p * p * (3 - 2 * p);
                if (_phaseTick >= TakeOffTicks) { Altitude = MinAltitude; Phase = FlightPhase.Flying; }
            }
            else
            {
                float q = 1 - Math.Min(1f, _phaseTick / (float)LandTicks);
                Altitude = _landFrom * q * q;
                if (_phaseTick >= LandTicks) { Altitude = 0; Phase = FlightPhase.Landed; }
            }
        }

        /// <summary>Taking off or landing: see <see cref="TickHop"/>. Flying: turn, climb (refused when it would drop onto a tall thing), then move. The move is refused whole when it ends within the airship radius of an
        /// obstacle that reaches the airship and is closer to it than before; turning and climbing still apply.</summary>
        public void Tick(bool forward, bool back, bool left, bool right, bool up, bool down,
            IReadOnlyList<FlightObstacle>? obstacles = null)
        {
            if (Phase != FlightPhase.Flying) { TickHop(); return; }
            if (left) Heading -= TurnRate;
            if (right) Heading += TurnRate;

            float old = Altitude;
            if (up) Altitude += Climb;
            if (down) Altitude -= Climb;
            Altitude = Math.Clamp(Altitude, MinAltitude, MaxAltitude);
            // Never descend onto a thing: keep the old altitude when it cleared an obstacle the new one would reach.
            if (obstacles != null && Altitude != old)
                foreach (var o in obstacles)
                {
                    if (o.ReachesAirship(old) || !o.ReachesAirship(Altitude)) continue;
                    float d = MathF.Sqrt((X - o.X) * (X - o.X) + (Y - o.Y) * (Y - o.Y));
                    if (d < o.Radius + Half) { Altitude = old; break; }
                }

            float dir = (forward ? 1 : 0) - (back ? 1 : 0);
            float nx = Math.Clamp(X + MathF.Sin(Heading) * Speed * dir, Half, _mapWidth - Half);
            float ny = Math.Clamp(Y - MathF.Cos(Heading) * Speed * dir, Half, _mapHeight - Half);
            if (obstacles != null)
                foreach (var o in obstacles)
                {
                    if (!o.ReachesAirship(Altitude)) continue;
                    float reach = o.Radius + Half;
                    float newDist = MathF.Sqrt((nx - o.X) * (nx - o.X) + (ny - o.Y) * (ny - o.Y));
                    float oldDist = MathF.Sqrt((X - o.X) * (X - o.X) + (Y - o.Y) * (Y - o.Y));
                    if (newDist < reach && newDist < oldDist) return;
                }
            X = nx;
            Y = ny;
        }

        /// <summary>The 48x48 airship footprint, top-left at the rounded centre minus 24.</summary>
        public RectI AirshipRect =>
            new RectI((int)MathF.Round(X) - Half, (int)MathF.Round(Y) - Half, Half * 2, Half * 2);

        /// <summary>
        /// Leader top-left that puts the leader's feet rect just under the airship, centred horizontally
        /// (x = airship.X + 24 - leaderWidth/2, y = airship.Bottom - feetLocal.Y).
        /// </summary>
        public static (int X, int Y) LeaderTopLeft(RectI airship, RectI feetLocal, int leaderWidth) =>
            (airship.X + Half - leaderWidth / 2, airship.Y + airship.H - feetLocal.Y);

        /// <summary>True when the airship and the leader's feet rect are inside the map, hit no blocker and keep clear of
        /// <paramref name="noLanding"/> (ground the airship may never land on, if any).</summary>
        public bool CanLand(CollisionWorld world, RectI feetLocal, int leaderWidth, IReadOnlyList<RectI>? noLanding = null)
        {
            var ship = AirshipRect;
            var (lx, ly) = LeaderTopLeft(ship, feetLocal, leaderWidth);
            var feet = feetLocal.Offset(lx, ly);
            if (noLanding != null)
                foreach (var zone in noLanding)
                    if (zone.Intersects(ship) || zone.Intersects(feet)) return false;
            return Inside(ship) && Inside(feet) && !world.Hits(ship).Any() && !world.Hits(feet).Any();
        }

        private bool Inside(RectI r) => r.X >= 0 && r.Y >= 0 && r.X + r.W <= _mapWidth && r.Y + r.H <= _mapHeight;
    }
}
