using Godot;
using Saganrpg.Core.World;

namespace Saganrpg.World.Objects
{
    /// <summary>Walking into it changes map. Doors are portals with a sprite child.</summary>
    public partial class Portal : MapObject
    {
        /// <summary>Unique per map; other maps' portals arrive here via ArrivalId.</summary>
        [Export] public string Id { get; set; } = "";
        [Export] public string Destination { get; set; } = "";
        /// <summary>Id of the portal (or PlayerStart) on the destination map to arrive at; falls back to PlayerStart.</summary>
        [Export] public string ArrivalId { get; set; } = "";

        public override BlockerKind? Blocker => BlockerKind.Portal;
    }
}
