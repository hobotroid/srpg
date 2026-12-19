namespace Saganrpg.Tools
{
    /// <summary>Every map scene under res://maps, for the check scenes.</summary>
    public static class MapList
    {
        public static readonly string[] Names = { "plane2", "mode7", "moon", "airplane", "castle", "dungeon", "dungeon2", "test", "ship", "overworld" };

        /// <summary>Maps no portal leads to yet, reached only from the debug menu: the new overworld (a pre-rendered world area),
        /// until it is joined to the game.</summary>
        public static readonly string[] DebugOnly = { "overworld" };
    }
}
