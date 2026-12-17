using Godot;

namespace Saganrpg.World.Objects
{
    public partial class PlayerStart : MapObject
    {
        [Export] public string Id { get; set; } = "start";
    }
}
