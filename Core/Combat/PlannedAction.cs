#nullable enable
namespace Saganrpg.Core.Combat
{
    public abstract record PlannedAction(Combatant Source);

    public sealed record AttackAction(Combatant Source, Combatant Target) : PlannedAction(Source);

    public sealed record SpellAction(Combatant Source, SpellInfo Spell, Combatant Target) : PlannedAction(Source);

    public sealed record ItemAction(Combatant Source, ItemInfo Item, Combatant Target) : PlannedAction(Source);

    public sealed record PassAction(Combatant Source) : PlannedAction(Source);
}
