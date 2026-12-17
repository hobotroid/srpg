#nullable enable
namespace Saganrpg.Core.Source
{
    /// <summary>Effect is "damage" or "full_heal".</summary>
    public sealed record SpellDef(string Name, string Effect, int Amount, int MpCost);
}
