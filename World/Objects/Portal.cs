#nullable enable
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
        /// <summary>A door of the Ship of the Imagination. Outside (Destination "ship") it exists only while the ship stands on
        /// this map; on the bridge (no Destination) it leads to whichever map the ship is at.</summary>
        [Export] public bool ShipDoor { get; set; }

        public override BlockerKind? Blocker => BlockerKind.Portal;

        /// <summary>Where this portal leads: the map and the arrival's portal id (as ArrivalId). The bridge's door follows the ship.</summary>
        public (string Map, string? Arrival) Target()
        {
            if (ShipDoor && Destination == "")
                return (ShipRules.MapOf(Game.Instance?.ShipAt ?? ShipPlace.Moon), "ship_door");
            return (Destination, ArrivalId);
        }
    }
}
