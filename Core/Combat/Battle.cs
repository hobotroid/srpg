#nullable enable
using System;
using System.Collections.Generic;
using System.Linq;

namespace Saganrpg.Core.Combat
{
    public enum BattleOutcome { Ongoing, Won, Lost }

    /// <summary>Plans a turn, resolves it at once and returns the events (master's Turn.as with the spec's fixes).</summary>
    public sealed class Battle
    {
        private readonly IDictionary<int, int> _inventory;
        private readonly IReadOnlyDictionary<int, ItemInfo> _items;
        private readonly IRandom _rng;
        private readonly Dictionary<Combatant, PlannedAction> _plans = new Dictionary<Combatant, PlannedAction>();

        public Battle(IReadOnlyList<Combatant> party, IReadOnlyList<Combatant> enemies,
            IDictionary<int, int> inventory, IReadOnlyDictionary<int, ItemInfo> items, IRandom rng)
        {
            Party = party;
            Enemies = enemies;
            _inventory = inventory;
            _items = items;
            _rng = rng;
        }

        public IReadOnlyList<Combatant> Party { get; }
        public IReadOnlyList<Combatant> Enemies { get; }
        public BattleOutcome Outcome { get; private set; } = BattleOutcome.Ongoing;
        public int TurnNumber { get; private set; }

        /// <summary>Living party members, in slot order.</summary>
        public IReadOnlyList<Combatant> Choosers => Party.Where(c => !c.IsDead).ToList();

        public void BeginTurn()
        {
            _plans.Clear();
            TurnNumber++;
            var livingParty = Choosers;
            if (livingParty.Count == 0) return;
            foreach (var enemy in Enemies)
            {
                if (enemy.IsDead) continue;
                var target = livingParty[_rng.Index(livingParty.Count)];
                _plans[enemy] = new AttackAction(enemy, target);
            }
        }

        public void Plan(PlannedAction a)
        {
            if (!Party.Contains(a.Source)) throw new ArgumentException("Only party members can be planned.", nameof(a));
            _plans[a.Source] = a;
        }

        public PlannedAction? PlannedFor(Combatant member) => _plans.TryGetValue(member, out var a) ? a : null;

        public bool AllPlanned => Choosers.All(c => _plans.ContainsKey(c));

        /// <summary>Inventory items with an effect, less those other members already planned to use.
        /// <paramref name="replanning"/>'s own plan is ignored, so a member re-choosing still sees its item.</summary>
        public IReadOnlyList<(ItemInfo Item, int Available)> UsableItems(Combatant? replanning = null)
        {
            var result = new List<(ItemInfo, int)>();
            foreach (var entry in _inventory.OrderBy(e => e.Key))
            {
                if (!_items.TryGetValue(entry.Key, out var item) || string.IsNullOrEmpty(item.Effect)) continue;
                int planned = Party.Count(m => m != replanning && _plans.TryGetValue(m, out var p) && p is ItemAction ia && ia.Item.Id == item.Id);
                int available = entry.Value - planned;
                if (available > 0) result.Add((item, available));
            }
            return result;
        }

        public IReadOnlyList<TurnEvent> ExecuteTurn()
        {
            if (!AllPlanned || Outcome != BattleOutcome.Ongoing)
                throw new InvalidOperationException("The turn is not fully planned, or the battle is over.");

            var events = new List<TurnEvent>();
            foreach (var action in ShufflePlans()) Resolve(action, events);

            EndOfTurn(Enemies, events);
            EndOfTurn(Party, events);

            Settle();
            return events;
        }

        /// <summary>Ends an ongoing battle if a side is wiped out: Lost when the whole party is dead, else Won when every
        /// enemy is. Run after each turn, and after HP is changed directly (the combat debug menu).</summary>
        public void Settle()
        {
            if (Outcome != BattleOutcome.Ongoing) return;
            if (Party.All(c => c.IsDead)) Outcome = BattleOutcome.Lost;
            else if (Enemies.All(c => c.IsDead)) Outcome = BattleOutcome.Won;
        }

        /// <summary>Master's randomizeArray: repeatedly take the remaining action at Index(remaining).</summary>
        private List<PlannedAction> ShufflePlans()
        {
            var remaining = Enemies.Concat(Party)
                .Where(c => _plans.ContainsKey(c))
                .Select(c => _plans[c])
                .ToList();
            var ordered = new List<PlannedAction>();
            while (remaining.Count > 0)
            {
                int i = _rng.Index(remaining.Count);
                ordered.Add(remaining[i]);
                remaining.RemoveAt(i);
            }
            return ordered;
        }

        private void Resolve(PlannedAction action, List<TurnEvent> events)
        {
            var source = action.Source;
            if (source.IsDead || action is PassAction) return;

            Combatant? target = action switch
            {
                AttackAction a => a.Target,
                SpellAction s => s.Target,
                ItemAction i => i.Target,
                _ => null,
            };
            if (target == null) return;

            if (target.IsDead)
            {
                var side = target.Side == Side.Party ? Party : Enemies;
                target = side.FirstOrDefault(c => !c.IsDead);
                if (target == null) return;
            }

            if (action is SpellAction sp && !CombatRules.CanCast(source, sp.Spell)) return;
            if (action is ItemAction ia && (!_inventory.TryGetValue(ia.Item.Id, out int count) || count <= 0)) return;

            bool aliveBefore = !target.IsDead;
            events.Add(new ActionStarted(source, action));

            switch (action)
            {
                case AttackAction:
                {
                    var result = CombatRules.Attack(source, target, _rng);
                    events.Add(new AttackResolved(source, target, result, target.Hp));
                    break;
                }
                case SpellAction s:
                {
                    source.Mp -= s.Spell.MpCost;
                    var (change, blocked) = CombatRules.ApplyEffect(s.Spell.Effect, s.Spell.Amount, target);
                    events.Add(new EffectResolved(source, target, s.Spell.Name, change, blocked, target.Hp, source.Mp));
                    break;
                }
                case ItemAction i:
                {
                    if (--_inventory[i.Item.Id] <= 0) _inventory.Remove(i.Item.Id);
                    var (change, blocked) = CombatRules.ApplyEffect(i.Item.Effect, i.Item.Amount, target);
                    events.Add(new EffectResolved(source, target, i.Item.Name, change, blocked, target.Hp, source.Mp));
                    break;
                }
            }

            if (aliveBefore && target.IsDead) events.Add(new Died(target));
            events.Add(new ActionFinished(source));
        }

        private static void EndOfTurn(IReadOnlyList<Combatant> side, List<TurnEvent> events)
        {
            foreach (var c in side)
            {
                if (c.IsDead) continue;

                if (c.InvulnerableTurns > 0) c.InvulnerableTurns--;
                if (c.FrameTurns > 0 && --c.FrameTurns == 0)
                {
                    c.Frame = "combat";
                    events.Add(new FrameChanged(c, "combat"));
                }

                for (int i = 0; i < c.Conditions.Count; i++)
                {
                    var rule = c.Conditions[i];
                    if (c.FiredConditions.Contains(i) || !CombatRules.ConditionHolds(rule, c)) continue;
                    c.FiredConditions.Add(i);
                    events.Add(new ConditionFired(c, rule));
                    foreach (var act in rule.Actions) RunConditionAction(c, act, events);
                }
            }
        }

        private static void RunConditionAction(Combatant c, ConditionActionInfo act, List<TurnEvent> events)
        {
            switch (act.Type)
            {
                case "change_state" when act.Value == "invulnerable":
                    c.InvulnerableTurns = act.Duration;
                    break;
                case "change_frame":
                    c.Frame = act.Value;
                    c.FrameTurns = act.Duration;
                    events.Add(new FrameChanged(c, act.Value));
                    break;
                case "cast_spell":
                    var spell = c.Spells.FirstOrDefault(s => string.Equals(s.Name, act.Value, StringComparison.OrdinalIgnoreCase));
                    if (spell == null) break;
                    var (change, blocked) = CombatRules.ApplyEffect(spell.Effect, spell.Amount, c);
                    events.Add(new EffectResolved(c, c, spell.Name, change, blocked, c.Hp, c.Mp));
                    break;
            }
        }
    }
}
