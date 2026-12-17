#nullable enable
namespace Saganrpg.Core.Combat
{
    /// <summary>What happened in a resolved turn, in order, for the screen to play back.</summary>
    public abstract record TurnEvent;

    public sealed record ActionStarted(Combatant Source, PlannedAction Action) : TurnEvent;

    /// <summary>TargetHp is the target's HP once this attack has landed (events are resolved before playback, so the
    /// combatant's live Hp is already the end-of-turn value).</summary>
    public sealed record AttackResolved(Combatant Source, Combatant Target, AttackResult Result, int TargetHp) : TurnEvent;

    /// <summary>A spell or an item took effect. Change is the actual signed HP change; TargetHp is the target's HP after
    /// it and SourceMp the caster's MP after paying (unchanged for items and condition spells).</summary>
    public sealed record EffectResolved(Combatant Source, Combatant Target, string Name, int Change, bool Blocked,
        int TargetHp, int SourceMp) : TurnEvent;

    public sealed record Died(Combatant Who) : TurnEvent;

    public sealed record ActionFinished(Combatant Source) : TurnEvent;

    public sealed record ConditionFired(Combatant Who, ConditionInfo Rule) : TurnEvent;

    public sealed record FrameChanged(Combatant Who, string Frame) : TurnEvent;
}
