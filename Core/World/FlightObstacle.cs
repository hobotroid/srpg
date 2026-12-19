#nullable enable
namespace Saganrpg.Core.World
{
    /// <summary>A standing thing the airship can bump into: a ground circle with a height, in map pixels.</summary>
    public readonly record struct FlightObstacle(float X, float Y, float Radius, float Height)
    {
        /// <summary>True when the airship's bottom (altitude minus <see cref="FlightModel.Half"/>) is below the top.</summary>
        public bool ReachesAirship(float altitude) => altitude - FlightModel.Half < Height;
    }
}
