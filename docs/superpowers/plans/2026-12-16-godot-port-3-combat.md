# Saganrpg Godot Port — Plan 3: Combat Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fighting works. Choosing "Let's do this." with the townsman, or pressing R (debug builds) for 3 × File Ghost, opens master's side-view battle:
- Each party member picks Attack / Science / Things / Pass and a target.
- The turn plays out with master's animations.
- A win shows master's two lines and returns to the map, with the townsman gone.
- A loss shows a game-over screen that starts a new game on the plane.

**Architecture:**
- The rules live in `godot/Core/Combat/` as pure C# with xUnit tests:
  - formulas, conditions and random rolls;
  - a `Battle` that plans a turn, resolves it at once and returns a list of `TurnEvent`s.
- `godot/Combat/` holds the Godot side:
  - `CombatScreen` is one `Screen` holding the sprites, the bottom party panel and every combat menu. It plays the event list back with tweens.
  - `CombatDirector` (a node in `Main.tscn`) starts fights and handles the outcome.
- Pacing goes through one helper, `Pace`, which tests switch to instant or manual mode.

**Tech Stack:** Godot 4.8 .NET (C#, net10.0 with RollForward=Major), xUnit for Core tests, headless tool scenes for runtime checks.

**Spec:** `docs/superpowers/specs/2026-12-16-godot-port-design.md`. Read "Combat", "Input", "Master bugs not to replicate" and the Decisions on combat balance, enemy turns, items, combat end and condition rules. Also read both notes docs: `docs/superpowers/plans/2026-12-16-godot-port-1-notes.md` and `…-2-notes.md` ("Carry into Plan 3").

**This is plan 3 of 4.** Plan 4 is Mode 7, random encounters and the debug overlay. This plan wires only the debug R key, so File Ghost fights can be played before Plan 4.

## Global Constraints

**Repo and tools** (unchanged from Plan 2)
- Work on branch `godot-port-3` (made from `master`, which contains Plans 1–2 and this plan) in the existing worktree `D:\dev\saganrpg\.claude\worktrees\godot-port`. Never touch the main folder `D:\dev\saganrpg`.
- Every git command needs `-c safe.directory=*`.
- `$GODOT` = `D:\dev\Godot_v4.8-stable_mono_win64\Godot_v4.8-stable_mono_win64_console.exe`.
- Build with `dotnet build godot/Saganrpg.csproj` (0 warnings). Test with `dotnet test godot-tests`.
- Run a tool scene with `$GODOT --headless --path godot res://tools/<Name>.tscn`; it prints `VERIFY OK` and exits 0. Keep VerifyData, ImportSmoke, WalkSmoke, UiSmoke and the new CombatSmoke green after every task.
- C# only, namespace root `Saganrpg`. `godot/Core/**` has no Godot types; namespace `Saganrpg.Core.Combat` for this plan's Core code.
- Commit the `.uid` file of every new script.
- Original repo files (`src/`, `maps/`, XML) are read-only. The generated maps and `godot/data/**` are the source of truth. Edit `.tres` files directly; never re-run ImportMaps or ConvertData.

**Runtime state**
- Never change a `CharacterData`/`ItemData` resource at runtime. Combat state lives in Core `Combatant`s. Party HP, MP and inventory are written back to `PartyState` when a fight ends. Items leave `PartyState.Inventory` as they are used.
- Release the input lock only through `Game.UnlockInput()`. Open combat synchronously with `Game.OpenScreen` inside the `EncounterRequested` callback (Plan 2 notes).
- There is no screen stack. Every combat menu is a box inside `CombatScreen`. The win dialog and the game-over screen replace `CombatScreen` through `Game.OpenScreen`; they are never opened over it.
- Combat never calls `Game.ChangeMap`. The map stays loaded and hidden under the opaque combat screen.

**Master's numbers** (`CharacterCombat.as`, `Spell.as`, `Utils.as`). Port these exactly:
- **`Range(low, high)`** = `floor(low + r × (high − low) + 0.5)` with r in [0,1), as master's `Math.round`.
- **`Index(count)`** = `floor(r × count)`.
- **Weapon bonus** is 10 for everyone.
- **Hit:** `Range(1, 20) < (dex + 10) − (target.dex + 10) + 10`.
- **Damage:** `Range(str + 10, 2 × (str + 10))`, rolled only on a hit.
- **Spell effects:** `damage` subtracts Amount; `full_heal` sets HP to max. The caster pays `MpCost`.
- **Turn order:** all planned actions, enemies first then party in slot order, are shuffled with master's `randomizeArray`: repeatedly take the remaining action at `Index(remaining)`.
- **HP** clamps at 0 and at max. HP 0 is dead.

**My calls** (the spec leaves these open; recorded in the notes doc at the end):
- **Bomb** becomes a usable "Things" item: `damage` 50, used up when used. Every other item has no effect.
- **On a miss** the target doesn't flash or shake. Master showed the hit effect even on a miss.
- **After a win,** dead party members come back with 1 HP. Nothing in the game can revive them otherwise.
- **The defeated townsman** is removed from the map and stays gone, like opened boxes (not saved to disk).
- **Spells the caster can't afford** are disabled in the Science list. Spells cast by a condition rule cost no MP (the File Ghost has 0 MP).
- **One targeting mode for Attack, Science and Things:**
  - a "targets" box lists the names on one side, with dead names disabled;
  - Up/Down move;
  - Left/Right switch between enemies and party;
  - X confirms, Z goes back to the previous box.
  - Damage starts on the enemy side, healing on the party side. On master only Attack had the list.

**Look** (master's `Encounter.as` and `EncounterEntity.as`; 640×480):
- **Background:**
  - `res://assets/gfx/plane-fight-background.png` stretched to 640×480.
  - Character sprites at scale 1, showing their `combat` animation.
- **Enemies** have x = 50. Each enemy's y is `slot × height` within its column, and the column is centred vertically: y0 = 240 − columnHeight / 2.
- **Party:** the same rule with x = 640 − 50 − 48.
- **Party panel:** box (10, 345, 620, 128), `MenuLayout.Free`. One item per member. Member i's item sits at x = 290 + 105 i + 45 − headWidth / 2 + 5, y = 0 (box coordinates).
  - **Head:** the first frame of the `combat` animation, cropped to its opaque bounds, then to its top `HeadY` rows, and scaled to fit 90×90 keeping aspect.
  - **Bars:** HP `UiBar` at (9, 90), SP `UiBar` at (0, 100), red `#ff0000` and blue `#0000ff`, label "".
- **Menu boxes:** actions (20, 352, 92, 114), science and targets (122, 352, 117, 115), things (60, 280, 500, 100).
- **Target pointer:** 48-px tile 68 (48×96) at the target sprite's (x, y − 96 − 5).
- **Party selector:**
  - 48-px tiles 350, 351, 352, 353, 354, 355, 337, 336, 335, 334, 333, each 48×96, cycling every 60 ms;
  - drawn at the selected member's (x, y + 7);
  - behind the member for frames 6–10, in front for frames 0–5;
  - visible while a member or target is being chosen.
- **Animations:**
  - action move: ±50 px in 0.5 s, expo in-out (enemies move right, party left); back the same way;
  - weapon swing: the weapon's item frames, 100 ms each, drawn at (−origin + offset);
  - hit: 48-px tile 340 centred on the target for 300 ms, with a shake of up to 4 px;
  - enemy death: the sprite's even and odd pixel rows slide apart over 8 s and fade over 1 s, while a ghost (48-px tiles 330–332, 48×96, 100 ms each) rises and fades; the death is "done" after 1.5 s;
  - party death: the `dead` animation;
  - bars tween over 1 s (UiBar already does this).

## Review Focus

1. **A fight that ends partway through a turn.**
   - Actions whose source died, or that have no living target left, are skipped, and the turn still finishes.
   - Using an item never hangs the turn (master hung here).
   - Pinned by `BattleTests.DeadSource_Skips`, `NoLivingTarget_Skips` and `EnemiesAllDie_PartyActionsAfterSkip` (Task 2), and `CombatSmoke.BombFromThings` (Task 4).
2. **Dead party members.**
   - They can't be chosen, enemies never target them, and the turn starts once every *living* member has planned. Master waited for all members.
   - A party wipe ends in the game-over screen, never a stuck menu.
   - Pinned by `BattleTests.EnemiesTargetRandomLivingMember` and `AllPlanned_CountsLivingOnly` (Task 2), and `CombatSmoke.PartyWipeGameOver` (Task 5).
3. **Keys pressed while a turn plays.** X, Z and arrows do nothing and aren't queued; control comes back when playback ends. Pinned by `CombatSmoke.KeysIgnoredWhileTurnPlays` (Task 4).
4. **Two members picking the last Bomb.**
   - Once one member has planned it, the other's Things list doesn't offer it.
   - It is consumed only when used, so a member who dies before acting keeps it.
   - Pinned by `BattleTests.UsableItems_ExcludePlanned` and `Item_NotConsumedWhenSourceDiesFirst` (Task 2).
5. **Back on the map after a win.**
   - Input unlocks only after the last win line closes, and that X doesn't start a new conversation.
   - The townsman is gone, and still gone after leaving and re-entering mode7.
   - R does nothing while any screen is open.
   - Pinned by `CombatSmoke.TownsmanWin` and `DebugKeyIgnoredOnScreens` (Task 5).

---

### Task 1: Core combat rules

**Files:**
- Create: `godot/Core/Combat/Random.cs`, `godot/Core/Combat/Combatant.cs`, `godot/Core/Combat/CombatRules.cs`
- Test: `godot-tests/Combat/ScriptedRandom.cs`, `godot-tests/Combat/CombatRulesTests.cs`

**Interfaces:**
- Produces:
  - `interface IRandom { int Range(int low, int high); int Index(int count); }`
  - `sealed class MasterRandom(Func<double> next) : IRandom`, plus a parameterless ctor using `System.Random.Shared.NextDouble`.
  - `enum Side { Party, Enemy }`
  - `sealed record SpellInfo(string Name, string Effect, int Amount, int MpCost)`
  - `sealed record ItemInfo(int Id, string Name, string Effect, int Amount)`. A weapon is an `ItemInfo` too; `Effect == ""` means none.
  - `sealed record ConditionActionInfo(string Type, string Value, int Duration)`
  - `sealed record ConditionInfo(string Stat, string Comparison, string Value, IReadOnlyList<ConditionActionInfo> Actions)`
  - **`sealed class Combatant`:**
    - init properties: `Id`, `Name`, `Side`, `Slot`, `MaxHp`, `MaxMp`, `Dex`, `Str`, `Weapon`, `Spells`, `Conditions`;
    - mutable: `Hp`, `Mp`, `InvulnerableTurns`, `Frame` (default `"combat"`), `FrameTurns`, and `HashSet<int> FiredConditions` (indices into `Conditions`);
    - `bool IsDead => Hp <= 0`, `bool Invulnerable => InvulnerableTurns > 0`.
  - `sealed record AttackResult(bool Hit, int Damage, bool Blocked)`
  - **`static class CombatRules`:**
    - `const int WeaponBonus = 10`
    - `AttackResult Attack(Combatant attacker, Combatant target, IRandom rng)`
    - `(int Change, bool Blocked) ApplyEffect(string effect, int amount, Combatant target)`. `Change` is the signed HP change; unknown effect → (0, false).
    - `bool CanCast(Combatant c, SpellInfo s)`
    - `bool ConditionHolds(ConditionInfo rule, Combatant self)`
    - `int? ParseOffset(string expr, int tileSize)`

- [ ] **Step 1: Write the failing tests.** `ScriptedRandom(params int[] values)` returns the queued values in order. It asserts each value is within `[low, high]` for `Range` and `< count` for `Index`, and throws when the queue is empty. `AssertDone()` fails if any value is left. `CombatRulesTests`:
  - `MasterRandom_RoundsLikeFlash`: `next` returns 0.0, 0.026, 0.027, 0.999. `Range(1,20)` gives 1, 1, 2, 20. With `next` = 0.999, `Index(3)` gives 2.
  - `Attack_HitsBelowHitCalc`: dex 10 str 8 vs dex 10, Hp 100; rolls 9, 25 → `(true, 25, false)`, target Hp 75.
  - `Attack_MissesAtHitCalc`: roll 10 → `(false, 0, false)`. No damage roll is made (`AssertDone`).
  - `Attack_DexAgainstDex40Misses`: target dex 40, roll 1 → miss.
  - `Attack_DamageRangeUsesStrPlusBonus`: str 8 → the second roll is asked for `Range(18, 36)`. `ScriptedRandom` records its last bounds; assert them.
  - `Attack_InvulnerableBlocks`: `InvulnerableTurns` 2, rolls 1, 30 → `(true, 0, true)`, Hp unchanged.
  - `Attack_ClampsAtZero`: Hp 5, damage 30 → Hp 0, `IsDead`.
  - `Effect_Damage500`, `Effect_FullHeal` (Hp 40/200 → 200, Change +160), `Effect_DamageBlockedWhileInvulnerable`, `Effect_Unknown_NoChange`.
  - `Condition_HpLte20Percent`: MaxHp 200; Hp 40 → true, Hp 41 → false. `Condition_Comparisons`: lte, gte, lt, gt, eq, neq against "50". `Condition_UnknownStatOrComparison_False`. `Condition_PercentUsesIntegerMath`: MaxHp 99, "20%" → threshold 19.
  - `CanCast_NeedsMp`: Mp 10 / cost 10 → true; Mp 9 → false.
  - `ParseOffset`: "0"→0, "7"→7, "-3"→-3, "map.tileWidth/4"→12, "map.tileHeight/2"→24, "map.tileWidth"→48, "x/0"→null, "nonsense"→null (tile size 48).
- [ ] **Step 2:** Run `dotnet test godot-tests --filter CombatRulesTests`. Expected: FAIL (types not defined).
- [ ] **Step 3: Implement** the types above. Use master's formulas from Global Constraints.
  - **Conditions:** `Stat` "hp" only. A `Value` ending in "%" means `MaxHp * N / 100` with integer division; otherwise it is an absolute number.
  - **Comparisons:** lte, gte, lt, gt, eq, neq. Anything else is false.
  - **`ParseOffset`** accepts an integer, or `map.tileWidth` / `map.tileHeight`, optionally `/N`.
- [ ] **Step 4:** Run `dotnet test godot-tests`. Expected: all pass (75 earlier + new).
- [ ] **Step 5:** Commit "Core combat rules: master's rolls, attacks, effects and conditions".

### Task 2: Core battle turns

**Files:**
- Create: `godot/Core/Combat/Battle.cs`, `godot/Core/Combat/PlannedAction.cs`, `godot/Core/Combat/TurnEvent.cs`
- Test: `godot-tests/Combat/BattleTests.cs`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - **Planned actions:**
    - `abstract record PlannedAction(Combatant Source)`
    - `AttackAction(Source, Combatant Target)`
    - `SpellAction(Source, SpellInfo Spell, Combatant Target)`
    - `ItemAction(Source, ItemInfo Item, Combatant Target)`
    - `PassAction(Source)`
  - **Turn events:**
    - `abstract record TurnEvent`
    - `ActionStarted(Combatant Source, PlannedAction Action)`
    - `AttackResolved(Combatant Source, Combatant Target, AttackResult Result)`
    - `EffectResolved(Combatant Source, Combatant Target, string Name, int Change, bool Blocked)`, for a spell or an item
    - `Died(Combatant Who)`
    - `ActionFinished(Combatant Source)`
    - `ConditionFired(Combatant Who, ConditionInfo Rule)`
    - `FrameChanged(Combatant Who, string Frame)`
  - `enum BattleOutcome { Ongoing, Won, Lost }`
  - **`sealed class Battle(IReadOnlyList<Combatant> party, IReadOnlyList<Combatant> enemies, IDictionary<int,int> inventory, IReadOnlyDictionary<int, ItemInfo> items, IRandom rng)`:**
    - properties `Party`, `Enemies`, `Outcome`, `TurnNumber`;
    - `void BeginTurn()`;
    - `IReadOnlyList<Combatant> Choosers` (living party members, slot order);
    - `void Plan(PlannedAction a)`, which replaces that member's plan;
    - `PlannedAction? PlannedFor(Combatant member)`;
    - `bool AllPlanned`;
    - `IReadOnlyList<(ItemInfo Item, int Available)> UsableItems()`;
    - `IReadOnlyList<TurnEvent> ExecuteTurn()`.

**Rules** (master's `Turn.as` and `CombatAction*.as`, with the spec's fixes):
- **`BeginTurn`:**
  - clears every plan and increments `TurnNumber`;
  - each living enemy plans `AttackAction` with its weapon against `livingParty[rng.Index(livingParty.Count)]`, in slot order.
- **`UsableItems`:**
  - inventory entries whose item has a non-empty Effect;
  - each entry's `count − (party plans using that item)` must be above 0;
  - ordered by item id.
- **`ExecuteTurn`:**
  - throws `InvalidOperationException` unless `AllPlanned` and `Outcome == Ongoing`;
  - shuffles the plans per Global Constraints;
  - for each action:
    - **skipped** (no events) if the source is dead or the action is Pass;
    - **retargeting:** if the target is dead, the first living combatant on the target's side takes its place; with none, the action is skipped;
    - **skipped** if it is a spell the source can no longer afford, or an item whose inventory count is 0;
    - **otherwise** it emits `ActionStarted`, then the result (`AttackResolved`, or `EffectResolved` after paying the MP or taking the item out of the inventory, removing the key at 0), then `Died` for a target this action killed, then `ActionFinished`.
- **End of turn**, for each living combatant (enemies, then party):
  1. If `InvulnerableTurns > 0`, decrement it.
  2. If `FrameTurns > 0`, decrement it; when it reaches 0, set `Frame = "combat"` and emit `FrameChanged`.
  3. Then each rule not yet in `FiredConditions` that holds fires: add it, emit `ConditionFired`, then run its actions in order:
     - `change_state` with value `invulnerable` → `InvulnerableTurns = Duration`;
     - `change_frame` → `Frame = Value`, `FrameTurns = Duration`, emit `FrameChanged`;
     - `cast_spell` → that spell (case-insensitive name) from the combatant's own `Spells` hits itself, with no MP cost, emitting `EffectResolved`;
     - unknown types are ignored.
- **Outcome:** Lost if every party member is dead, else Won if every enemy is dead, else Ongoing.

- [ ] **Step 1: Write the failing tests.** Build party/enemy fixtures in the test file: Carl, Phil (Hp 100, dex 10, str 8) and a File Ghost (MaxHp 200, Full Heal spell, the hp ≤ 20% rule with its three actions). Use `ScriptedRandom` everywhere and `AssertDone` at the end of each test.
  - `EnemiesTargetRandomLivingMember`: Carl dead; `BeginTurn` consumes `Index(1)` → the ghost targets Phil. With both alive, `Index` 1 → Phil.
  - `AllPlanned_CountsLivingOnly`: Carl dead; plan Phil → `AllPlanned`.
  - `Plan_ReplacesEarlierPlan`.
  - `ShuffleOrder_IsMastersRandomizeArray`: plans [ghost, Carl, Phil]; Index rolls 2, 0, 0 → `ActionStarted` order Phil, ghost, Carl.
  - `AttackEvents_InOrder`: `ActionStarted`, `AttackResolved`, `ActionFinished`; and with a kill, `Died` comes before `ActionFinished`.
  - `DeadSource_Skips`, `DeadTarget_RetargetsFirstLivingOnSameSide`, `NoLivingTarget_Skips`, `Pass_EmitsNothing`.
  - `TwoKills_TwoDiedEvents` (the fix for "only the last target").
  - `EnemiesAllDie_PartyActionsAfterSkip`: Carl's Millions kills the only ghost first; Phil's attack emits nothing; Outcome Won.
  - `Lost_WhenAllPartyDead` and `Lost_BeatsWon` (a party member's damage spell on the last ally, in the same turn the last enemy dies).
  - `Execute_ThrowsWhenNotAllPlanned` and `Execute_ThrowsAfterOutcome`.
  - `Spell_PaysMp`; `Spell_SkippedWhenUnaffordableAtExecution` (plan the spell, then set the caster's Mp below the cost before `ExecuteTurn`: no events for it, Mp unchanged).
  - `UsableItems_ExcludeNoEffectAndPlanned`: inventory {Bomb 1, Nunchucks 1}; only the Bomb is offered; after Carl plans it, the list is empty.
  - `Item_ConsumedOnUse` (inventory key removed) and `Item_NotConsumedWhenSourceDiesFirst`.
  - `Condition_FiresOnceAtEndOfTurn`:
    - the ghost ends a turn at Hp 40;
    - events end with `ConditionFired`, `FrameChanged("invulnerable")`, `EffectResolved(ghost, ghost, "Full Heal", +160, false)`;
    - Hp is 200, `InvulnerableTurns` 2.
  - `Invulnerable_LastsTwoTurns`:
    - turns 2 and 3: attacks that hit are `Blocked`;
    - end of turn 3: `FrameChanged("combat")`;
    - turn 4: hits land;
    - at Hp ≤ 40 again the rule does not fire.
- [ ] **Step 2:** Run `dotnet test godot-tests --filter BattleTests`. Expected: FAIL.
- [ ] **Step 3: Implement** `Battle`, the actions and the events, following the rules above.
- [ ] **Step 4:** Run `dotnet test godot-tests`. Expected: all pass.
- [ ] **Step 5:** Commit "Core battle: turn planning, master's shuffled turn order, conditions and outcome".

### Task 3: Item effects, combat setup and game hooks

**Files:**
- Modify: `godot/DataTypes/ItemData.cs`, `godot/data/items/bomb.tres`, `godot/tools/VerifyData.cs`
- Create: `godot/Combat/CombatSetup.cs`
- Modify: `godot/World/Game.cs`, `godot/World/GameMap.cs`, `godot/World/PlayerController.cs`, `godot/tools/WalkSmoke.cs`
- Create: `godot/tools/CombatSmoke.cs`, `godot/tools/CombatSmoke.tscn`

**Interfaces:**
- Consumes: Tasks 1–2; `PartyState`, `ItemCatalog`, `DataPaths`.
- Produces:
  - `ItemData.Effect` (string, "" = none) and `ItemData.Amount` (int).
  - **`static class CombatSetup`** (namespace `Saganrpg.Combat`):
    - `Combatant FromMember(CharacterData c, PartyState party, int slot)`: Hp and Mp from `party.Hp`/`party.Mp`; weapon = the `L. Hand` item, or Fists;
    - `Combatant FromEnemy(CharacterData c, int slot)`: full Hp and Mp; weapon Fists;
    - `ItemInfo Info(ItemData i)`;
    - `IReadOnlyDictionary<int, ItemInfo> Items()` (from `ItemCatalog.All`);
    - `ItemData WeaponData(Combatant c)`, for the swing frames;
    - `void WriteBack(Battle b, PartyState party)`, which copies party Hp and Mp.
  - **`Game`:**
    - `HashSet<string> DefeatedNpcs` and `static string NpcKey(string map, NpcSpawn s)` ("map:nodeName");
    - `IRandom CombatRandom { get; set; }` (default `new MasterRandom()`);
    - `[Signal] DebugEncounterRequested()`;
    - `void NewGame()`: closes any screen, sets `Party = PartyState.Boot()`, clears `OpenedBoxes` and `DefeatedNpcs`, rebuilds the party actors from the new party, and changes to `plane2` at its start.
  - **`GameMap`:**
    - `Activate` frees a defeated `NpcSpawn` before registering blockers, so it has no blocker and no character;
    - `void RemoveNpc(NpcSpawn s)` does the same on an active map: removes its blocker handle, frees `Spawned` and the spawn.
  - **`PlayerController`:** in debug builds (`OS.IsDebugBuild()`), `debug_encounter` (R) is armed on press only while input is free, and its release emits `DebugEncounterRequested`. Same pattern as `MenuPressed`/`MenuReleased`, with public `DebugEncounterPressed()`/`DebugEncounterReleased()` test hooks.

- [ ] **Step 1: Write the failing checks.**
  - **VerifyData:** every item's Effect and every spell's Effect is "", `damage` or `full_heal`. Bomb is `CombatUsable`, `damage`, 50.
  - **WalkSmoke:**
    - `DefeatedNpcNotSpawned`: add `mode7:Npc_townsman` to `DefeatedNpcs`, change to mode7 → no `Npc_townsman`, and nothing blocks the leader at its old rect.
    - `RemoveNpcOnLiveMap`.
    - `NewGameResets`: change Hp and inventory, add an opened box → `NewGame` → plane2, boot party, empty sets.
    - `DebugKeyRequestsEncounter`, plus `DebugKeyNotWhileLocked`.
  - **New CombatSmoke tool scene** (same harness style as UiSmoke: instantiate `Main`, simulated ticks), case `SetupFromParty`:
    - Carl: Hp 100, Mp 50, weapon Nunchucks, 2 spells;
    - a File Ghost enemy: Hp 200, weapon Fists, 1 condition;
    - `Items()` contains the Bomb with effect `damage`;
    - `WriteBack` copies Hp.
- [ ] **Step 2:** Run VerifyData, WalkSmoke and CombatSmoke. Expected: FAIL.
- [ ] **Step 3: Implement.** Edit `bomb.tres` directly (add `CombatUsable = true`, `Effect = "damage"`, `Amount = 50`).
- [ ] **Step 4:** Build, run `dotnet test` and all five tool scenes. Expected: all green.
- [ ] **Step 5:** Commit "Item effects, combat setup, defeated NPCs, new game and the debug encounter key".

### Task 4: The combat screen

**Files:**
- Modify: `godot/Ui/Screen.cs`: add `public bool InputEnabled { get; set; } = true`, which `Press` checks first, and `protected virtual bool OnPress(StringName action) => false`, which `Press` calls before the box handling (true = handled).
- Create: `godot/Combat/Pace.cs`, `godot/Combat/CombatantView.cs`, `godot/Combat/CombatScreen.cs`
- Modify: `godot/tools/CombatSmoke.cs`, `godot/tools/UiShots.cs`

**Interfaces:**
- Consumes: Tasks 1–3, the UI kit (`Screen`, `MenuBox`, `UiBar`, `UiGraphics`).
- Produces:
  - **`static class Pace`:**
    - `enum Mode { Normal, Instant, Manual }` and `static Mode Current`;
    - `static void After(Node owner, double seconds, Action then)`: a scene-tree timer in Normal, immediate in Instant, queued in Manual;
    - `static bool Flush()`: runs the queued callbacks, including ones they queue, and returns whether any ran;
    - every tween in combat goes through a Pace helper, so Instant and Manual snap to final values.
  - **`partial class CombatantView : Node2D`:** `Create(CharacterData, ItemData weapon, Combatant c)`, `MoveToAction(Action)`, `ReturnToPosition(Action)`, `ShowAttack(Action)`, `ShowHit(Action)`, `ShowDeath(Action)`, `ShowDead()`, `PlayFrame(string label)`.
  - **`partial class CombatScreen : Screen`:**
    - `static CombatScreen Create(Battle battle, IReadOnlyList<CharacterData> partyData, IReadOnlyList<CharacterData> enemyData, Action<BattleOutcome> onFinished)`;
    - read-only views for tests: `CombatantView ViewOf(Combatant)`, `Vector2 PointerPosition`, `bool PointerVisible`, `bool SelectorVisible`, `UiBar HpBar(int slot)`, `UiBar SpBar(int slot)`, `bool Playing`;
    - box names `party`, `actions`, `science`, `things`, `targets`.

**Behaviour** (positions and timings in Global Constraints "Look"):
- **`OnOpened`:** calls `battle.BeginTurn()`, switches to `party` and selects the first living member. Dead members' items are disabled.
- **`party` box:** X on a member → `actions` box with Attack, Science, Things, Pass.
  - Science is disabled if the member has no spells.
  - Things is disabled if `UsableItems()` is empty.
  - Z in `actions` → back to `party`.
- **Attack** → targets mode with Attack.
- **Science** → `science` box listing the member's spells, each disabled unless `CanCast`. X → targets mode with that spell. Z → `actions`.
- **Things** → `things` box listing `UsableItems()` as `ItemLabels.Inventory(name, available)`. X → targets mode with that item. Z → `actions`.
- **Pass** → plans `PassAction` straight away.
- **Targets mode:**
  - the `targets` box lists one side's names in slot order, dead names disabled;
  - the pointer follows the selection;
  - `OnPress` turns move_left/move_right into a side switch;
  - X plans the action; Z returns to the box that opened targets mode.
- **After a plan:**
  - if `AllPlanned`: `InputEnabled = false` and the turn plays;
  - otherwise: back to `party`, with the next unplanned living member after this one selected (wrapping).
- **Playing a turn:** play `ExecuteTurn()`'s events in order, each starting when the previous finishes.

  | Event | What plays |
  |---|---|
  | ActionStarted | MoveToAction |
  | AttackResolved | ShowAttack, then, if hit, the target's ShowHit; then set that side's bars |
  | EffectResolved | the target's ShowHit if Change < 0 and not blocked; then set bars |
  | Died | enemy: ShowDeath; party: ShowDead |
  | ActionFinished | ReturnToPosition |
  | FrameChanged | PlayFrame |
  | ConditionFired | `GD.Print` only |

  Then:
  - **Ongoing:** `BeginTurn`, `InputEnabled = true`, back to `party` with the first living member selected.
  - **Otherwise:** call `onFinished(outcome)`. The screen doesn't close itself.

- [ ] **Step 1: Write the failing CombatSmoke cases.** Run with `Pace.Current = Instant` unless the case says otherwise. Each case builds a `Battle` from `CombatSetup` (Carl, Phil vs. the townsman, or 3 ghosts) with a `ScriptedRandom`-style tool random, and opens the screen with `Game.OpenScreen`.
  - `Layout`:
    - townsman view at (50, 216), Carl at (542, 192), Phil at (542, 240);
    - 3 ghosts at x 50, y 96 / 192 / 288;
    - party box rect (10, 345, 620, 128);
    - Carl's head item x = 290 + 45 − headWidth/2 + 5, head size within 90×90;
    - HP bar positions (9, 90), SP bar (0, 100).
  - `MenuFlow`:
    - X on Carl → `actions` with rect (20, 352, 92, 114) and labels [Attack, Science, Things, Pass];
    - Things is disabled when the inventory has no Bomb;
    - Science → `science` (122, 352, 117, 115) with Carl's two spells;
    - Z → `actions`; Z → `party`.
  - `TargetMode`:
    - Attack → `targets` lists ["Townsman"], pointer at (50, 216 − 101);
    - move_right → party names, pointer at Carl;
    - move_left → back to the enemy side;
    - Z → `actions`.
  - `FullTurn`: Carl attacks, Phil passes; the scripted rolls give a hit for 20 and the townsman misses. After playback:
    - townsman Hp 80;
    - `Playing` false;
    - `party` current with Carl selected;
    - Carl's HP bar Value 100.
  - `BombFromThings`: inventory with Bomb 1; Carl uses Things → Bomb on the townsman. The turn completes, townsman Hp 50, and the inventory has no Bomb.
  - `KeysIgnoredWhileTurnPlays` (`Pace.Manual`):
    - after the last plan, `InputEnabled` is false and `Playing` is true;
    - `Press("accept")`, `Press("move_down")` and `Press("cancel")` change nothing (current box, selections);
    - loop `Pace.Flush()` until false; then `InputEnabled` is true.
  - `ConditionChangesFrame`:
    - a ghost Combatant built with Hp 30; both members pass;
    - after playback the ghost view's sprite animation is `invulnerable` and Hp is 200.
  - `DeadMemberDisabled`: Carl at Hp 0 → his party item is disabled, and Phil is selected on open.
  - **UiShots:** add a `combat` shot: 3 ghosts, the party panel, and Carl's actions box open.
- [ ] **Step 2:** Run CombatSmoke. Expected: FAIL.
- [ ] **Step 3: Implement** Pace, CombatantView, CombatScreen and the Screen hooks.
- [ ] **Step 4:** Build, run `dotnet test`, all five tool scenes, and UiShots to `.superpowers/…/shots`. Look at the combat shot: sprites, panel and boxes as on master.
- [ ] **Step 5:** Commit "Combat screen: master's battle layout, menus, targeting and turn playback".

### Task 5: Encounters end to end

**Files:**
- Create: `godot/Combat/CombatDirector.cs`, `godot/Combat/GameOverScreen.cs`
- Modify: `godot/World/Main.tscn` (add a `CombatDirector` node), `godot/tools/CombatSmoke.cs`, `godot/tools/UiSmoke.cs`

**Interfaces:**
- Consumes: everything above; `DialogBox.Create`, `DialogScript`, `DialogPrompt`.
- Produces:
  - **`partial class CombatDirector : Node`:**
    - `EncounterRequested(spawn)` → `Begin([spawn.Character], spawn)`;
    - `DebugEncounterRequested` → `Begin(3 × file ghost, null)`;
    - `public void Begin(IReadOnlyList<CharacterData> enemies, NpcSpawn? source)` builds the Battle (`Game.CombatRandom`, `Party.Inventory`, `CombatSetup.Items()`) and calls `Game.OpenScreen(CombatScreen.Create(...))` synchronously.
  - **`partial class GameOverScreen : Screen`:**
    - black full-screen background;
    - box (220, 200, 200, 80) with text "Game over." and one item "Try again";
    - X calls `Game.NewGame()`;
    - Z does nothing.

**Outcomes:**
- **Won:**
  1. `WriteBack`.
  2. Every party member at Hp 0 gets Hp 1.
  3. If there is a source: add `NpcKey` to `DefeatedNpcs` and call `CurrentMap.RemoveNpc(source)`.
  4. Open a `DialogBox` with master's script: prompt 1 (initial) "You've done it!", action `prompt` → 2; prompt 2 "You got stuff!", action `end`. Its close unlocks the map as every dialog does.
- **Lost:** open `GameOverScreen`.

- [ ] **Step 1: Write the failing cases.**
  - **UiSmoke:** free Main's `CombatDirector` right after instantiating Main, so its existing encounter cases keep testing the dialog-to-signal contract alone.
  - **CombatSmoke** (Instant pacing; these cases use Main's real director):
  - `TownsmanWin`:
    - talk to the townsman, choose "Let's do this.", X on "Agreed." → the current screen is a CombatScreen with one enemy;
    - Carl: Science → "Millions and Millions!" → the townsman; Phil: Pass;
    - → DialogBox "You've done it!" → X → "You got stuff!" → X → no screen;
    - after one tick: input is unlocked, Carl's Mp is 40, `Npc_townsman` is gone and `DefeatedNpcs` has it;
    - the X that closed the dialog triggers no interaction;
    - change to plane2 and back to mode7 → still gone.
    - This works with any random: 500 damage kills the townsman, and his best hit (36) can't kill anyone.
  - `DebugKeyStartsGhostFight`: R press and release on the map → a CombatScreen with three enemies named "File Ghost".
  - `DebugKeyIgnoredOnScreens`: with a dialog open, R does nothing.
  - `PartyWipeGameOver`:
    - set Carl's and Phil's Hp to 1 and `Game.CombatRandom` to a tool `LowRandom` (Range → low, Index → 0);
    - R; both Pass → GameOverScreen;
    - X → plane2, Carl's Hp 100, the boot inventory, and `DefeatedNpcs` empty.
  - `DeadMemberRevivedAfterWin`: Phil at Hp 0 when the fight starts; win as in `TownsmanWin` → Phil's Hp is 1.
- [ ] **Step 2:** Run CombatSmoke and UiSmoke. Expected: the new cases FAIL and the old ones PASS.
- [ ] **Step 3: Implement** the director, the game-over screen and the Main.tscn node.
- [ ] **Step 4:** Build, run `dotnet test`, and all five tool scenes (all `VERIFY OK`).
- [ ] **Step 5:** Commit "Encounters: townsman and debug fights, win dialog, game over and new game".

## Plan-level done

- The checks pass:
  - build with 0 warnings;
  - `dotnet test` all green;
  - VerifyData, ImportSmoke, WalkSmoke, UiSmoke and CombatSmoke print `VERIFY OK`;
  - git status is clean.
- The UiShots combat screenshot looks like master's battle.
- The user can press F5 and:
  - fight the townsman and win;
  - press R to fight three File Ghosts using Attack, Science, Things (Bomb) and Pass;
  - see a ghost turn invulnerable and heal once at low HP;
  - lose a fight to reach the game-over screen.
- A notes doc `docs/superpowers/plans/2026-12-16-godot-port-3-notes.md` records the calls above, execution rulings and the carry-overs for Plan 4.
