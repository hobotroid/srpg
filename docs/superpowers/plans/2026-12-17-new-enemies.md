# New Enemies Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Six tileset creatures become fightable enemies with their own animations. They appear in mode7's random fights and as bosses on maps, including the test map, and the debug menu can start any fight.

**Architecture:**
- A rerunnable Python generator draws the new frames into `assets/tileset.png`, growing the sheet downward. It writes the SpriteFrames `.tres` files and preview images.
- **Hard stop after Task 1:** the user previews the frames before any game wiring.
- Combat gains an optional per-enemy `attack` animation. Maps gain a list of random groups. Boss NPCs reuse the townsman's encounter dialog flow. The debug menu gains a "Fight…" sub-list that sends a fight request through Game to CombatDirector.

**Tech Stack:** Godot 4.8 .NET (C# net10.0), xUnit (`tests/`), headless check scenes (`tools/*.tscn` printing `VERIFY OK`), Python 3 + PIL for art.

**Spec:** `docs/superpowers/specs/2026-12-17-new-enemies-design.md`

## Global Constraints

**Commands:**
- `$GODOT` = `D:/dev/Godot_v4.8-stable_mono_win64/Godot_v4.8-stable_mono_win64_console.exe`
- build: `dotnet build Saganrpg.csproj`; the build must have 0 warnings.
- unit tests: `dotnet test tests`
- asset import: `$GODOT --headless --path . --import`
- check scene: `$GODOT --headless --path . res://tools/<Name>.tscn`, which must print `VERIFY OK` and no `FAIL`.
- git: `git -c safe.directory=*`. Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

**Work on branch `new-enemies`** in the worktree `D:/dev/saganrpg/.claude/worktrees/godot-port`.

**Names and ids:**
- Existing ids and names stay: `tvrtle` "TVrtle", `chickitten` "Chickitten", `dogs` "Weener Weeners", `maymum` "Maymum Bebek" (Type boss, HP 5000).
- New ones: `chickitten_purple` "Chickitten", `flitch` "Flitch" (boss), `moon_pig` "Moon Pig" (boss).

**Stats:**
- Existing stats stay.
- `chickitten_purple` copies `chickitten`.
- Flitch: HP 600, Level 8, Str 12, Dex 10, Speed 5.
- Moon Pig: HP 450, Level 7, Str 11, Dex 12, Speed 8.

**Tileset rules:**
- Existing pixels of `assets/tileset.png` never move or change.
- The sheet may grow taller only (width stays 816). New rows go at the bottom.
- Every new AtlasTexture has `filter_clip = true`.

**Frames:**
- Within one animation, all frames share one canvas size, anchored top-left.
- The character's `Width`/`Height` stay the creature's own size.

**No changes to existing fights:** the File Ghost, the townsman and the party fight as before.

**Bosses:** a boss fights alone.

## Review Focus

1. **An enemy with no `attack` animation** (File Ghost, Chickitten) must still swing its weapon exactly as before. This is pinned in Task 2.
2. **A map with no group list** (dungeon, dungeon2) must still fight its single `EncounterParty`. Picking a group must not consume the step counter's random rolls. Pinned in Task 4.
3. **A boss beaten on the test map** must still stand on its real map, and the reverse. Pinned in Task 5.
4. **A "Fight…" pick while a fight is already starting** (the pixelate is running) must be ignored, not stack a second fight. Winning a menu fight must remove no NPC. Pinned in Task 6.
5. **A map character whose frames have no walk/still animations** (the bosses) must show its `combat` idle rather than nothing, and must not throw when it turns to face the player. Pinned in Task 5.

---

### Task 1: Draw the frames and stop for the user's preview

**Files:**
- Create: `tools/art/enemy_frames.py` (the generator)
- Modify: `assets/tileset.png`
- Create or modify the frame files in `data/frames/`:
  - `tvrtle.tres`, `chickitten.tres`, `dogs.tres`, `maymum.tres`
  - new: `chickitten_purple.tres`, `flitch.tres`, `moon_pig.tres`
- Create previews in `docs/art/enemies/`: `<id>-<anim>.png` strips and `<id>-<anim>.gif`.

**Interfaces:**
- Produces, for each of the seven frame files:
  - a looping `combat` animation;
  - `tvrtle` and `flitch` also get a non-looping `attack` animation;
  - existing `standard`/`dead` animations are kept as they are; new files get `standard` and `dead` equal to the creature's still frame.

**Source art** (pixel rects in the sheet; confirm against the sheet, since the grid view was eyeballed):

| Creature | Rect |
|---|---|
| TVrtle | (288,480,144,96) |
| Chickitten yellow | (0,480,96,96) |
| Chickitten purple | (288,576,96,96) |
| Weener Weeners | (384,576,48,96) flaccid and (432,576,48,96) erect, side by side as today's 96-wide frame |
| Maymum | (0,576,240,192) |
| Flitch | (480,576,288,240) |
| Moon Pig | (432,336,192,96) |

**Animations to draw:**

| Id | Animation | Content |
|---|---|---|
| tvrtle | combat | its still, 1 frame |
| tvrtle | attack | about 6 frames at about 10 fps: the screen brightens, then a pale cone fans out to the right and fades. The canvas is wider than 144. |
| chickitten, chickitten_purple | combat | about 6 frames at about 8 fps: a hop, crouch → up about 10 px → land. The canvas is taller than 96, and feet rest at the same y when grounded. |
| dogs | combat | 2 frames at about 2 fps: flaccid and erect. |
| maymum | combat | about 10 frames at about 5 fps, with long holds: the right hand slowly rises into a gesture towards the party (to the right), holds, then lowers. The arm is redrawn to match the painted style. |
| flitch | combat | about 4 frames at about 6 fps: a gentle vertical bob of 3–4 px. |
| flitch | attack | about 8 frames at about 12 fps: the crotch saw spins (rotated blade frames), plus an arm swipe towards the party. |
| moon_pig | combat | about 6 frames at about 12 fps: a fast back-and-forth scuttle of about 8 px. The legs are redrawn alternating, busily moving. |

- [ ] **Step 1:** Write `tools/art/enemy_frames.py`.
  - It reads the sheet and finds empty cells: fully transparent and referenced by no region in `data/frames/*.tres`, `maps/*.tscn` or `Ui/UiGraphics.cs` tile indices. It appends rows when the empty cells run out.
  - It writes the frames, then rewrites the seven frame `.tres` files. It keeps every existing sub-resource and animation other than `combat`/`attack`, and every new AtlasTexture gets `filter_clip = true`.
  - It writes the previews.
  - Running it twice gives byte-identical output; it reuses its own rows rather than adding more.
- [ ] **Step 2:** Run it and check that existing pixels did not change:
  - Run: `python tools/art/enemy_frames.py && python tools/art/enemy_frames.py && git diff --stat`
  - Expected: a second run changes nothing.
  - Also check with a PIL compare: `old = git show HEAD:assets/tileset.png`; the new sheet cropped to the old size is pixel-identical to the old one.
- [ ] **Step 3:** Import and run the data check:
  - Run: `$GODOT --headless --path . --import`, then the `VerifyData` scene.
  - Expected: `VERIFY OK`.
- [ ] **Step 4:** Commit with the message "Enemy frames: idles and attacks for six creatures (generator + previews)".
- [ ] **Step 5: STOP.**
  - Send the user the previews in `docs/art/enemies/`: the strips and the GIFs, one per animation.
  - Wait for approval. Redraw on feedback by editing the generator, rerunning, and committing.
  - Do not start Task 2 until the user approves.

### Task 2: Enemies play an `attack` animation in place of the weapon swing

**Files:** Modify `Combat/CombatantView.cs`. Test in `tools/CombatSmoke.cs`.

**Interfaces:**
- Produces `public bool HasAttackAnimation` on CombatantView: true when the frames have an `attack` animation.

- [ ] **Step 1:** Add the CombatSmoke cases, then build, run them and watch them fail:
  - `AttackAnimationPlaysOnAttack`: a TVrtle fight. When the TVrtle attacks, the sprite's animation is `attack` before the hit, and it is `combat` again by `ReturnToPosition`. The weapon sprite never becomes visible.
  - `NoAttackAnimationStillSwings`: a File Ghost attack still shows the weapon sprite, as now.
  - `IdleLoops`: the Chickitten's `combat` animation is playing and has more than one frame.
- [ ] **Step 2:** Implement it in `ShowAttack`.
  - If `HasAttackAnimation`: play `attack` once, at its own speed. When the sprite's `animation_finished` fires, play `combat` again and call `then`. Use the hidden-timer pattern through `Pace`, so instant pace skips it: under instant pace, call `then` immediately and leave `combat` playing.
  - Otherwise, the current weapon code runs unchanged.
  - `PlayFrame` must loop `combat`. Check that the existing PlayFrame plays rather than sets a still frame.
- [ ] **Step 3:** Build and run `CombatSmoke`. Expected: `VERIFY OK`.
- [ ] **Step 4:** Commit with the message "Enemies with an attack animation play it instead of the weapon swing".

### Task 3: Character data for the new enemies, and the fit check for big bosses

**Files:**
- Create in `data/characters/`: `chickitten_purple.tres`, `flitch.tres`, `moon_pig.tres`
- Modify the existing four character files only if their frame file path changed.
- Test: `tools/VerifyData.cs`, `tools/CombatSmoke.cs`

**Interfaces:**
- Produces `DataCache.Character("flitch")`, `DataCache.Character("moon_pig")` and `DataCache.Character("chickitten_purple")`.
- Each boss file has a `Dialog` like the townsman's:
  - a prompt line with two choices, where one leads to an `"encounter"` action;
  - a `Collision` box at the base of the creature, with `HasCollision = true`.
- Maymum gets the same Dialog and Collision added.

**Boss lines:**

| Boss | Opening line | Choices |
|---|---|---|
| Maymum | "Mm. Come closer." | "Leave him be." (end) / "Fine." (encounter) |
| Flitch | "Bzzzzzzzrrrt." | "Back away." (end) / "Bring it." (encounter) |
| Moon Pig | "Skrrt skrrt skrrt." | "Shoo." (end) / "Catch it." (encounter) |

- [ ] **Step 1:** Add the VerifyData case `NewEnemiesLoad`. For each of the seven ids:
  - it loads, and its `FullName` and `Type` match the Global Constraints;
  - the `combat` animation exists, and `attack` exists for `tvrtle` and `flitch`;
  - every region clips and covers at least one non-transparent pixel;
  - the three bosses have a Dialog with an `encounter` action.

  Run it and watch it fail.
- [ ] **Step 2:** Add the CombatSmoke case `BigBossFits`.
  - Fight each boss alone at 640×480.
  - The enemy view's rect, both at home and stepped forward, stays inside x < `PartyX`. Its bottom stays at or above the bottom panel's top (`BoxRects`).

  Run it.
- [ ] **Step 3:** Write the data files, using the Global Constraints stats. If `BigBossFits` fails, change `PlaceColumn` so that an enemy column taller than the stage is clamped to the space above the panel. Keep x at `EnemyX`.
- [ ] **Step 4:** Run VerifyData and CombatSmoke. Expected: `VERIFY OK`.
- [ ] **Step 5:** Commit with the message "Data for Flitch, Moon Pig and the purple Chickitten; boss dialogs".

### Task 4: Random groups on mode7

**Files:**
- Create `DataTypes/EncounterGroup.cs`: a `[GlobalClass]` Resource with `[Export] Godot.Collections.Array<CharacterData> Members`.
- Modify:
  - `World/GameMap.cs`: add `[Export] Godot.Collections.Array<EncounterGroup> EncounterGroups`.
  - `Combat/CombatDirector.cs`: change `OnRandomEncounter`.
  - `World/PlayerController.cs`: the encounter condition.
  - `maps/mode7.tscn`
- Test: `tests/EncounterPickTests.cs`, `tools/CombatSmoke.cs`
- Create `Core/World/EncounterPick.cs`.

**Interfaces:**
- `public static int EncounterPick.Choose(int groupCount, IRandom random)` returns `random.Index(groupCount)`, and 0 when `groupCount <= 1` without drawing a roll.
- Produces `GameMap.EncounterGroupsOrSingle()`, which returns `IReadOnlyList<IReadOnlyList<CharacterData>>`:
  - `EncounterGroups` when it is non-empty;
  - otherwise `[EncounterParty]` when that is non-empty;
  - otherwise an empty list.
- The pick draws from `game.CombatRandom`, never `EncounterRandom`.

- [ ] **Step 1:** Unit tests in `tests/EncounterPickTests.cs`:
  - `OneGroupDrawsNothing`: a scripted random that throws on any draw, with count 1, returns 0.
  - `PicksByIndex`: a scripted index of 2 out of 3 returns 2.

  Run `dotnet test tests` and watch them fail.
- [ ] **Step 2:** Implement `EncounterPick`, `EncounterGroup` and `EncounterGroupsOrSingle`.
  - `OnRandomEncounter` uses the chosen group.
  - PlayerController's `map.EncounterParty.Count > 0` becomes `map.EncounterGroupsOrSingle().Count > 0`.
- [ ] **Step 3:** In `maps/mode7.tscn`, keep `EncounterParty` and add six `EncounterGroups` (sub-resources):
  - [ghost ×3]
  - [tvrtle ×2]
  - [chickitten, chickitten_purple]
  - [dogs, chickitten]
  - [tvrtle, dogs, chickitten_purple]
  - [chickitten ×3]
- [ ] **Step 4:** Add the CombatSmoke cases:
  - `Mode7PicksAGroup`: with a scripted `CombatRandom` index of 1, a forced random encounter on mode7 fights two TVrtles.
  - `SingleGroupMapsUnchanged`: dungeon's random fight is still 3 ghosts.
  - `PickLeavesStepRollsAlone`: the encounter random's draw count is the same with groups as with one group.

  Run them. Expected: `VERIFY OK`. Also run `dotnet test tests`, which must pass.
- [ ] **Step 5:** Commit with the message "mode7 picks among random groups".

### Task 5: Bosses on maps

**Files:**
- Modify the maps:
  - `maps/dungeon2.tscn`: Maymum
  - `maps/moon.tscn`: Flitch and Moon Pig
  - `maps/test.tscn`: all three in a row near `Portal_to_castle` at (144,192), on open floor
- Modify `World/MapCharacter.cs`.
- Test: `tools/WalkSmoke.cs` or `tools/CombatSmoke.cs`

**Interfaces:**
- Consumes the boss data from Task 3.
- `MapCharacter.Play(dir, walking)` falls back to playing `combat` when the frames lack the direction animation and have `combat`.

**Placement:**
- Each boss is an `NpcSpawn` node, `Npc_<id>`, with `Size` equal to its Width×Height and no Movement.
- Place each one on walkable floor clear of portals and the player start, with a free tile in front of its collision box so the player can reach it.

- [ ] **Step 1:** Add the cases:
  - `BossesStandOnTheirMaps`: dungeon2 has `Npc_maymum`; moon has `Npc_flitch` and `Npc_moon_pig`; test has all three. Each sprite is visible and playing `combat`.
  - `BossTalkStartsFight`: walk up to and accept Flitch on the test map, choose the encounter option, and a fight with exactly one enemy, Flitch, opens.
  - `DefeatIsPerMap`: win against Flitch on the test map (debug "Win now" or a scripted win), and test no longer has `Npc_flitch` while moon still does.
  - `FacingDoesNotThrow`: calling `Play(Direction.Left, true)` on a boss character keeps `combat` playing.

  Run them and watch them fail.
- [ ] **Step 2:** Make the MapCharacter fallback change and edit the three maps.
- [ ] **Step 3:** Run the smoke scene. Expected: `VERIFY OK`.
  - Also capture a UiShots image of the test map, `bosses-test-map.png`, by adding a shot to `tools/UiShots.cs`.
  - Look at it: all three bosses are visible and not overlapping walls or each other.
- [ ] **Step 4:** Commit with the message "Bosses stand on dungeon2, the moon and the test map".

### Task 6: Debug menu "Fight…" list

**Files:**
- Modify:
  - `Ui/DebugScreen.cs`
  - `World/Game.cs`: replace `DebugEncounterRequested()` with a C# `event Action<IReadOnlyList<CharacterData>>? DebugFightRequested` and `RequestDebugFight(list)`, keeping any existing callers working by passing the ghost trio.
  - `Combat/CombatDirector.cs`
- Test: `tools/DebugSmoke.cs`

**Interfaces:**
- Produces `public static List<(string Label, CharacterData[] Enemies)> DebugScreen.FightChoices()`:
  - Entries are every character with Type `random` or `boss` under `data/characters`, alone, labelled `"<FullName> (<id>)"`, sorted by label.
  - Then every group of every map, from `EncounterGroupsOrSingle()` on each loaded map scene (instantiate, read, free), labelled `"<map>: <FullName>, <FullName>…"`.

**Behaviour:**
- The maps box's second item is "Fight…". Accepting it replaces the box's items with the fight choices. Accepting a choice closes the debug screen and requests that fight. Cancel restores the original maps list.
- `CombatDirector` handles `DebugFightRequested` with `Begin(list, null)`. Its existing guard ignores the request while a transition runs or a screen is open (after the debug screen closes).

- [ ] **Step 1:** Add the DebugSmoke cases:
  - `FightListHasEveryEnemyAndGroup`: it includes "Flitch (flitch)", "Moon Pig (moon_pig)", both "Chickitten (…)" entries, and a "mode7: TVrtle, TVrtle" entry.
  - `FightChoiceStartsThatFight`: pick Moon Pig, and a fight opens with exactly Moon Pig.
  - `MenuFightRemovesNoNpc`: pick Flitch from the menu while on the test map, then win, and `Npc_flitch` is still on the map.
  - `SecondRequestWhileTransitionIgnored`: with transitions on, two requests in a row give one fight.
  - Update `WarpListsEveryMap`: the map names now start at index 2.

  Run them and watch them fail.
- [ ] **Step 2:** Implement it.
- [ ] **Step 3:** Run DebugSmoke. Expected: `VERIFY OK`.
- [ ] **Step 4:** Commit with the message "Debug menu: Fight… starts any enemy or map group".

### Task 7: Screenshots, full checks, build

**Files:** Modify `tools/UiShots.cs`: add shots `enemy-<id>-idle.png` and, for tvrtle and flitch, `enemy-<id>-attack.png`, at 16:9.

- [ ] **Step 1:** Add the shots. Run `$GODOT --path . res://tools/UiShots.tscn -- --out <scratch>/shots-enemies` and look at every enemy shot:
  - each creature is visible and not cut off;
  - the attack effects don't cover the party panel.
- [ ] **Step 2:** Run the full checks:
  - the build, with 0 warnings;
  - `dotnet test tests`, all passing;
  - all 8 check scenes, each printing `VERIFY OK`.
- [ ] **Step 3:** Commit with the message "UiShots: enemy idles and attacks".
- [ ] **Step 4:** Export the debug build to `D:/dev/saganrpg/build/windows` (clear it first with `B=/d/dev/saganrpg/build/windows; rm -rf "${B:?}"; mkdir -p $B`, then `--export-debug "Windows"`).
  - Smoke-run it with `--quit-after 300 --log-file`.
  - Expected: the run exits 0 and the log has no errors.
