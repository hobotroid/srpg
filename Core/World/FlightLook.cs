#nullable enable
namespace Saganrpg.Core.World
{
    /// <summary>How standing things are drawn in Mode 7 flight.</summary>
    public enum FlightLook
    {
        /// <summary>Every thing turns to face the camera.</summary>
        FaceYou,
        /// <summary>Tall tiles and flagged objects are drawn as three crossed cutouts that never turn.</summary>
        Crossed,
    }
}
