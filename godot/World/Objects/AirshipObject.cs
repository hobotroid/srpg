using Saganrpg.Core.World;

namespace Saganrpg.World.Objects
{
    /// <summary>The overworld airship; using it starts Mode 7.</summary>
    public partial class AirshipObject : MapObject
    {
        public override BlockerKind? Blocker => BlockerKind.Airship;
    }
}
