# Combat Debug Menu Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pressing D while choosing actions in a fight opens a Debug box. It has a stats panel and the commands Win now, Lose now, Heal party, Kill enemy and Hurt enemy.

**Architecture:**
- The state changes are pure functions in `Core/Combat/CombatDebug.cs`, tested with xUnit. A new `Battle.Settle()` recomputes the outcome after HP is changed directly.
- `CombatScreen` adds two boxes, `debug` and `debugstats`, and handles `debug_overlay` in `OnPress`.
- A finished outcome goes through the existing `_onFinished` callback, so the win and loss paths are the real ones.

**Tech Stack:** Godot 4.8 .NET, C# (net10.0), xUnit.

**Spec:** `docs/superpowers/specs/2026-12-17-combat-debug-menu-design.md`

## Global Constraints
- Debug builds only. Use the existing `DebugKeys.DebugBuild`, which smokes can override with `DebugKeys.ForceDebugBuild`.
- The menu opens only while choosing: `InputEnabled && !Playing`.
- Normal fight behaviour must not change. Every existing CombatSmoke case must still pass.
- Each command logs one line through `DebugLog.Write`, beginning `"Combat debug: "`.
- A debug win or loss must call the same `_onFinished(outcome)` as a played turn.
- Commands:
  - build: `dotnet build Saganrpg.csproj` with 0 warnings;
  - unit tests: `dotnet test tests`;
  - smokes: `$GODOT --headless --path . res://tools/<Name>.tscn` must print `VERIFY OK`, where `$GODOT` = `D:/dev/Godot_v4.8-stable_mono_win64/Godot_v4.8-stable_mono_win64_console.exe`;
  - git needs `-c safe.directory=*`.

## Review Focus
1. **D during playback:** pressing D while a turn plays does nothing, and does nothing once the turn ends either (the key acts on release only while input is enabled).
2. **Healing a dead member:** after Heal party the member is enabled in the party box, and the turn doesn't start until they have also planned.
3. **Killing the last enemy:** this wins immediately, even with the party mid-plan.
4. **Killing an already-targeted enemy:** a member who planned to attack it still gets a sensible turn (Battle retargets dead targets).
5. **Release builds:** D in a fight is ignored, and no box opens.

---

### Task 1: Core debug operations

**Files:**
- Create: `Core/Combat/CombatDebug.cs`
- Modify: `Core/Combat/Battle.cs` (add `Settle`)
- Test: `tests/Combat/CombatDebugTests.cs`

**Interfaces:**
- `Battle.Settle()`: if `Outcome == Ongoing`, sets it to `Lost` when every party member is dead, otherwise to `Won` when every enemy is dead. These are the same rules as the end of `ExecuteTurn`, which should call `Settle()` instead of repeating them.
- `static class CombatDebug` in `Saganrpg.Core.Combat`:
  - `void Win(Battle b)`: every enemy's `Hp = 0`, then `Settle`.
  - `void Lose(Battle b)`: every party member's `Hp = 0`, then `Settle`.
  - `void HealParty(Battle b)`: every member's `Hp = MaxHp`, `Mp = MaxMp`.
  - `void Kill(Battle b, Combatant enemy)`: `Hp = 0`, then `Settle`.
  - `void Hurt(Combatant enemy)`: `Hp = 1`.
  - `IReadOnlyList<string> StatsLines(Battle b)`: party then enemies, one line each, in exactly this format:
    `$"{c.Name}  HP {Math.Max(0, c.Hp)}/{c.MaxHp}  MP {c.Mp}/{c.MaxMp}  STR {c.Str}  DEX {c.Dex}"`, followed by `$"  INV {c.InvulnerableTurns}"` when `c.Invulnerable`, then `"  DEAD"` when `c.IsDead`.

- [ ] **Step 1: Write the failing tests.** Build battles with the `BattleTests` helpers (copy `Member`/`Ghost`/`MakeBattle`).
  - `WinEndsWon`: two ghosts; after `Win`, both have `Hp == 0` and `Outcome == Won`.
  - `LoseEndsLost`: after `Lose`, `Outcome == Lost`.
  - `KillLastEnemyWins`: two ghosts; after `Kill(g0)`, the outcome is `Ongoing`; after `Kill(g1)`, it is `Won`.
  - `HealRevivesAndRefills`: Carl at hp 0 and mp 0; after `HealParty`, he has `Hp == 100`, `Mp == 10`, `!IsDead`, and Carl is in `b.Choosers`.
  - `HurtLeavesOne`: `Hurt(g)` leaves `Hp == 1` and `Outcome == Ongoing`.
  - `StatsLinesFormat`:
    - Carl hp 80 gives `"Carl  HP 80/100  MP 10/10  STR 8  DEX 10"`;
    - a ghost with `InvulnerableTurns = 2` gives `"File Ghost  HP 200/200  MP 0/0  STR 8  DEX 10  INV 2"`;
    - a ghost at hp −5 gives `"File Ghost  HP 0/200  MP 0/0  STR 8  DEX 10  DEAD"`;
    - the order is party first, then enemies.
  - `SettleAfterTurnUnchanged`: the existing `BattleTests` still pass, which covers `ExecuteTurn` now calling `Settle`.
- [ ] **Step 2:** Run `dotnet test tests --filter CombatDebugTests`. Expected: build failure (`CombatDebug` not defined).
- [ ] **Step 3:** Implement `Settle` and `CombatDebug` as specified.
- [ ] **Step 4:** Run `dotnet test tests`. Expected: all pass (107 + 6).
- [ ] **Step 5:** Commit: `Core: combat debug operations and Battle.Settle`.

### Task 2: The Debug box in the fight screen

**Files:**
- Modify: `Ui/Screen.cs`, `Combat/CombatScreen.cs`, `tools/CombatSmoke.cs`, `tools/UiShots.cs`

**Interfaces:**
- Consumes the `CombatDebug` operations and `Battle.Settle()` from Task 1.
- `Screen.KeyActions` gains `"debug_overlay"`. This lets screens see D through `OnPress`; `Press` ignores it for boxes.
- `CombatScreen`:
  - boxes named `"debug"` (Rect2I(10, 10, 150, 140), vertical) and `"debugstats"` (Rect2I(170, 10, 460, 140), vertical, text only), both hidden at creation;
  - `public bool DebugOpen` (true while the `debug` box is visible).

- [ ] **Step 1: Write the failing CombatSmoke cases.** Each sets `DebugKeys.ForceDebugBuild = true`, and restores it to null in the `Run` wrapper. Press D with `s.Press("debug_overlay")`.
  - `DebugOpensWhileChoosing`:
    - D opens it: `DebugOpen`, current box is `debug`, its labels are exactly `"Win now", "Lose now", "Heal party", "Kill enemy", "Hurt enemy"`, and the `debugstats` box text has one line per fighter, party first.
    - Z closes it: `!DebugOpen`, both boxes are hidden, and the current box and selected index are what they were before D. Check this from the party box and again from the targets box, where the pointer is still shown.
  - `DebugIgnoredWhilePlaying`: in `Pace.Mode.Manual`, plan both members so the turn starts; D gives `!DebugOpen`. Flush the turn; still `!DebugOpen`.
  - `DebugIgnoredInRelease`: with `ForceDebugBuild = false`, D gives `!DebugOpen`.
  - `DebugWinRemovesNpc`: start the real townsman fight (`StartTownsmanFight`), D, Win now. The win dialog is current, the NPC is in `DefeatedNpcs`, and the log ends with `"Combat debug: Win now"`.
  - `DebugLoseIsGameOver`: D, Lose now gives `CurrentScreen is GameOverScreen`.
  - `DebugHealRevives`: open with Carl at 0 HP (use the existing `Open(..., (party, _) => party[0].Hp = 0)` hook). D, Heal party, then Z. Carl is enabled in the party box, the HP and SP bars show full, and Carl's view animation is `"combat"`.
  - `DebugKillAndHurt`: three ghosts.
    - Kill enemy opens a list of the three living enemy names, with Z back to the commands. Killing ghost 0 gives `Hp == 0`, and the next Kill list has 2 names.
    - Hurt enemy on the first entry gives that ghost `Hp == 1`.
    - Killing the remaining two wins: the dialog is current.
- [ ] **Step 2:** Run the CombatSmoke scene. Expected: the new cases FAIL (no debug box).
- [ ] **Step 3: Implement.**
  - **Opening and closing:** `OnPress("debug_overlay")` opens the box when `DebugKeys.DebugBuild && InputEnabled && !Playing`. It remembers the current box name and selection, shows `debug` and `debugstats`, fills both, and calls `SyncIndicators`. Z (the debug box's `DefaultCancel`) hides both and restores the saved box and selection.
  - **Kill and Hurt:** both refill `debug` with the living enemies' names. Z returns to the commands.
  - **Refresh after every command:**
    - refresh the stats lines;
    - run `SyncBarsToBattle()`;
    - re-enable the party box items for living members;
    - revived members get `PlayFrame("combat")`;
    - a killed enemy gets `ShowDeath(() => { })`;
    - on Lose, party views get `ShowDead()`.
  - **Finishing:** if `_battle.Outcome != Ongoing`, hide the debug boxes, set `InputEnabled = false`, and call `_onFinished(_battle.Outcome)`.
  - **Logging:** each command calls `DebugLog.Write`, with lines such as `"Combat debug: Win now"` or `"Combat debug: Kill File Ghost"`.
- [ ] **Step 4:** Run the build, `dotnet test tests`, and all seven headless scenes. Expected: 0 warnings, and every scene prints `VERIFY OK`.
- [ ] **Step 5:** Add a UiShots shot, `combat-debug.png`: the 3-ghost fight with the Debug box open. Run UiShots and look at the image. Both boxes should be readable and not off-screen.
- [ ] **Step 6:** Commit: `Combat debug menu: stats panel, win, lose, heal, kill, hurt`.
