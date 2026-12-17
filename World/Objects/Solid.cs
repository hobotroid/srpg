using Saganrpg.Core.World;

namespace Saganrpg.World.Objects
{
    /// <summary>Invisible wall (Tiled type "wall").</summary>
    public partial class Solid : MapObject
    {
        public override BlockerKind? Blocker => BlockerKind.Solid;
    }
}
