#nullable enable
namespace Saganrpg.Core.Combat
{
    /// <summary>What happened in a resolved turn, in order, for the screen to play back.</summary>
    public abstract record TurnEvent;

    public sealed record ActionStarted(Combatant Source, PlannedAction Action) : TurnEvent;

    public sealed record AttackResolved(Combatant Source, Combatant Target, AttackResult Result) : TurnEvent;

    /// <summary>A spell or an item took effect. Change is the actual signed HP change.</summary>
    public sealed record EffectResolved(Combatant Source, Combatant Target, string Name, int Change, bool Blocked) : TurnEvent;

    public sealed record Died(Combatant Who) : TurnEvent;

    public sealed record ActionFinished(Combatant Source) : TurnEvent;

    public sealed record ConditionFired(Combatant Who, ConditionInfo Rule) : TurnEvent;

    public sealed record FrameChanged(Combatant Who, string Frame) : TurnEvent;
}
