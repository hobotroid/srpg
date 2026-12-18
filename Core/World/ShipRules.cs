namespace Saganrpg.Core.World
{
    /// <summary>Where the Ship of the Imagination can be.</summary>
    public enum ShipPlace { Moon, Overworld }

    /// <summary>The ship's rules and exact texts: how many discs it needs, what the console says, where it can go.</summary>
    public static class ShipRules
    {
        public const int DiscsNeeded = 3;
        public const int DiscItemId = 8;
        public const string DiscItemName = "ATOMIC ENERGY DISC";

        public const string PickupText = "You found an ATOMIC ENERGY DISC!";
        public const string PowerUpText = "The Ship of the Imagination hums to life. It's yours.";
        public const string ConsolePrompt = "The console glows softly.";
        public const string WhereToLabel = "Where to?";
        public const string RestLabel = "Rest";
        public const string LeaveLabel = "Leave";
        public const string BackLabel = "Back";
        public const string RestText = "You rest aboard the ship. Everyone feels better.";

        /// <summary>How many more discs the console needs.</summary>
        public static int Missing(int held) => held >= DiscsNeeded ? 0 : DiscsNeeded - (held < 0 ? 0 : held);

        public static bool CanPowerUp(bool powered, int held) => !powered && held >= DiscsNeeded;

        public static string DarkConsoleText(int held) => Missing(held) switch
        {
            1 => "The console is dark. It needs 1 more ATOMIC ENERGY DISC.",
            2 => "The console is dark. It needs 2 more ATOMIC ENERGY DISCS.",
            _ => "The console is dark. It needs 3 ATOMIC ENERGY DISCS.",
        };

        public static ShipPlace Other(ShipPlace at) => at == ShipPlace.Moon ? ShipPlace.Overworld : ShipPlace.Moon;

        public static string MapOf(ShipPlace at) => at == ShipPlace.Moon ? "moon" : "mode7";

        public static string LabelOf(ShipPlace at) => at == ShipPlace.Moon ? "The moon" : "The overworld";

        /// <summary>Random fights aboard happen only while the ship is unpowered.</summary>
        public static bool FightsAboard(bool powered) => !powered;

        public static string DropMessage(string fullName) => $"{fullName} dropped an ATOMIC ENERGY DISC!";

        public static string LandedText(ShipPlace at) => at == ShipPlace.Moon
            ? "The ship touches down on the moon."
            : "The ship touches down in the overworld.";
    }
}
