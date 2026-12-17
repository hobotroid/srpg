#nullable enable
using Godot;

namespace Saganrpg.World
{
    /// <summary>Root of an imported map scene. Children: TileMapLayers in draw order, with an
    /// "Actors" Node2D (y-sorted) at the player-layer position; layers after Actors draw above characters.</summary>
    public partial class GameMap : Node2D
    {
        public const string ActorsNodeName = "Actors";

        [Export] public string MapName { get; set; } = "";
        [Export] public Vector2I PixelSize { get; set; }
        /// <summary>res:// path of a backdrop image drawn behind the map; empty = none.</summary>
        [Export] public string BackgroundPath { get; set; } = "";
        /// <summary>Names of tile layers whose every non-empty cell blocks (a map-tile-sized rect).</summary>
        [Export] public Godot.Collections.Array<string> CollidableLayers { get; set; } = new();

        public Node2D? Actors => GetNodeOrNull<Node2D>(ActorsNodeName);
    }
}
