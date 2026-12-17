# Plan 3 (combat): decisions made during execution and notes for Plan 4

## Calls that differ from the spec or from master
- **Bomb is a usable "Things" item:** `damage` 50, used up when used. The spec called it a placeholder that wasn't selectable. Without this change no item could be used in combat. To undo it, clear `Effect` in `data/items/bomb.tres`.
- **On a miss,** the target doesn't flash or shake (master showed the hit effect anyway). A *blocked* attack, against an invulnerable target, still flashes: it hit.
- **After a win,** dead party members come back with 1 HP. Nothing else revives them.
- **A beaten townsman** is removed from the map and stays gone. This lives in `Game.DefeatedNpcs`, keyed by the map where the fight started, and is not saved to disk.
- **Spells:**
  - A spell you can't afford is disabled.
  - Science is disabled when no spell is affordable.
  - A spell cast by a condition rule costs no MP.
- **One targeting mode for Attack, Science and Things:**
  - a name list for one side; Up/Down choose, Left/Right switch side, X confirms, Z goes back;
  - damage starts on the enemy side, healing on the party side.
- **The party panel is white,** as in master's `color:0xffffff`. Z from the actions box keeps the same member selected.
- **The selector and target pointer are 48×48 tiles,** as on master. The plan said 48×96, which drew the red box from the tile below.
- **Win lines over the map:** the win lines replace the combat screen, so they show over the map, not over the battle. There is no screen stack.
- **No lose-before-win test:** "Lost before Won" stays in the outcome code. A turn can't kill the last enemy and the last party member together (every action has one target), so there is no test for it.

## How it fits together
- **Core (`godot/Core/Combat`):**
  - master's rolls (`MasterRandom`), `CombatRules`, and a `Battle` that plans a turn, resolves it at once and returns `TurnEvent`s;
  - events carry the HP and MP after each change, so bars move per hit.
- **`CombatScreen`** plays events through `Pace`: Normal, or for tests Instant or Manual. `Pace` is static; tests must call `Pace.Reset()`. A failure during playback is logged and ends the turn, so input always comes back.
- **`CombatDirector`** (in `Main.tscn`):
  - starts fights synchronously, from `EncounterRequested` and debug R;
  - writes HP and MP back to `PartyState` after a win;
  - opens the win dialog, or `GameOverScreen` (whose "Try again" calls `Game.NewGame()`).
- **Items** leave `PartyState.Inventory` as they are used, during the fight.

## Carry into Plan 4 (Mode 7, random encounters, debug overlay)
- **Attrition:**
  - HP and MP never recover; master didn't either.
  - Carl has five casts in total, and a win only revives the dead at 1 HP.
  - Random encounters every 100–200 frames of walking will end in a wipe loop. Decide on recovery (heal after a win, an inn, MP regen) or tune the rate, as an explicit call in the plan.
- **Random encounters:**
  - call `CombatDirector.Begin(3 × file ghost, null)` synchronously from the walking tick;
  - don't count steps while `InputLocked` or a screen is open;
  - reset the counter when a fight starts. A held arrow resumes walking straight after the win dialog.
- **Debug overlay:**
  - must not warp, start a new game or close screens while a `CombatScreen` is open: HP and MP wouldn't be written back, and Normal pace timers could fire on a screen queued for deletion;
  - if it has to, abort through the director and add an `IsQueuedForDeletion` check to `Pace`.
- **`Game.NewGame()`** must also reset any new Plan 4 state: the encounter counter, the airship/Mode 7 state, and the overlay toggles.
- **Mode 7:** keep the opaque combat and game-over screens above the 3D view. Combat never calls `ChangeMap`.
- **Formations:** more than five 96-px enemies overflow 480 px and run under the party panel. Cap the formation height.
- **Plan 2 carry-overs still open:**
  - fold the duplicated `Close()` helpers into `Screen.CloseIfCurrent`;
  - fold label measuring into `UiGraphics.TextSize`;
  - horizontal scrolling for boxes.

## Small cleanups left (deferred minors from reviews)
- **Tests:**
  - `ParseOffset` with a divisor of 0 and with a negative divisor;
  - an enemy that dies mid-turn skipping its end-of-turn condition;
  - a dead member's bar ending at 0;
  - carried values for blocked and retargeted actions;
  - `NewGameResets` doesn't assert the old actors were freed;
  - CombatSmoke's "WriteBack adds no enemies" check is convoluted.
- **`Battle.Plan`** doesn't check item stock; the UI filters and execution guards it.
- **Z from targets** returns to the first spell or item, not the one chosen.
- **The ghost-death `SpriteFrames`** is a process-wide static.
- **The outcome switch** in `CombatDirector` has no default branch.
