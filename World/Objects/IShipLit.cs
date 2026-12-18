namespace Saganrpg.World.Objects
{
    /// <summary>A bridge object whose picture follows the ship's power. <see cref="GameMap.ApplyShipLighting"/> calls
    /// <see cref="Refresh"/> on every one of them, so powering up is one call.</summary>
    public interface IShipLit
    {
        /// <summary>Shows the dark or the lit picture to match <see cref="Game.ShipPowered"/>.</summary>
        void Refresh();
    }
}
