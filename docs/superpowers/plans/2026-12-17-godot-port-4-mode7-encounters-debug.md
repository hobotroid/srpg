# Saganrpg Godot Port — Plan 4: Mode 7, Random Encounters, Debug Tools Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The port reaches the design's "done":
- Walking on the overworld and in the dungeons brings random File Ghost fights.
- The airship on the ground offers Fly / Rest / Leave. Rest heals everyone. Fly opens a keyboard-steered Mode 7 view, and X lands the airship at that spot.
- Debug builds get an overlay with a log, a status line and a map-warp menu, a collision view, map-layer toggles and a free camera.

**Architecture:**
- Pure C# in `Core/World/`, with xUnit tests:
  - `EncounterCounter` (master's 100–199 tick rule);
  - `FlightModel` (airship position, heading and altitude; the landing rule).
- `Game` holds the new run state: the encounter counter, where the airship is parked, and the debug toggles. `NewGame()` resets all of it.
- **Flight** is one `Screen`, `FlightScreen`. Its own 3D world sits in a `SubViewport`:
  - the ground is the current map's tile layers, rendered once to a texture;
  - the airship and its shadow are `Sprite3D`s.

  Being a screen, it gets the existing input model: map input locked, no menus, no encounters.
- **The debug overlay** is a `Screen` as well, so it can't open over combat, dialog or flight. The other debug keys live in a `DebugKeys` node that only acts while map input is free.

**Tech Stack:** Godot 4.8 .NET (C#, net10.0 with RollForward=Major), xUnit for Core tests, headless tool scenes for runtime checks.

**Spec:** `docs/superpowers/specs/2026-12-16-godot-port-design.md`. Read the "Repo layout" note at the top, and the Decisions on random encounters, recovery, Mode 7, input and debug tools. Also read `docs/superpowers/plans/2026-12-16-godot-port-3-notes.md` ("Carry into Plan 4"). The 2012 code is on the `as3` branch: `git show as3:src/Awesome.as`, `as3:src/com/lasko/Game.as` (`startMode7`, `endMode7`, `checkRandomEncounter`), `as3:src/com/lasko/input/GameInputMapScreen.as`.

**This is plan 4 of 4.**

## Global Constraints

**Repo and tools** (new layout)
- Work on branch `godot-port-4`, made from `master` and holding this plan, in the worktree `D:\dev\saganrpg\.claude\worktrees\godot-port`.
- Never touch the main folder `D:\dev\saganrpg`. It has `master` checked out.
- Every git command needs `-c safe.directory=*`.
- The Godot project is the repo root:
  - build with `dotnet build Saganrpg.csproj` (0 warnings);
  - test with `dotnet test tests`;
  - `$GODOT` = `D:\dev\Godot_v4.8-stable_mono_win64\Godot_v4.8-stable_mono_win64_console.exe`.
- **Tool scenes:**
  - Run one with `$GODOT --headless --path . res://tools/<Name>.tscn`. It prints `VERIFY OK` and exits 0.
  - Keep VerifyData, ImportSmoke, WalkSmoke, UiSmoke and CombatSmoke green after every task, plus the new FlightSmoke (Task 3) and DebugSmoke (Task 5).
  - Each tool scene calls `Pace.Reset()` and restores `Game.CombatRandom` and `Game.EncounterRandom` after the cases that change them.
  - Each one exits 0 even if it prints intentional `ERROR` lines.
- C# only, namespace root `Saganrpg`.
  - `Core/**` has no Godot types; this plan's Core code goes in `Saganrpg.Core.World`.
  - Commit the `.uid` file of every new script.
- Content stays editable in the editor:
  - the airship dialog is a `DialogData` resource;
  - a map's random-encounter enemies are an exported field on the map.

**Runtime state and input** (from the Plan 2 and Plan 3 notes)
- Release the input lock only through `Game.UnlockInput()`. Open a screen synchronously inside the callback that asks for it (a dialog outcome, a signal handler).
- Never change a `CharacterData`, `ItemData` or `DialogData` resource at runtime.
- **`Game.NewGame()` resets everything this plan adds:**
  - the encounter counter, to a fresh draw;
  - the airship back to its spot in `mode7.tscn`;
  - the collision view off;
  - the free camera off.

  Map-layer visibility resets by itself when the map reloads.
- **Debug input** works in debug builds only (`OS.IsDebugBuild()`):
  - only while map input is free (`!Game.InputLocked` and `Game.CurrentScreen == null`);
  - with the armed pattern from `PlayerController` (a release acts only if its press began while input was free).

**Exact values**
- **Encounter counter** (master `checkRandomEncounter`):
  - threshold = `100 + Index(100)`, i.e. 100–199;
  - one count per physics tick in which an arrow is held, map input is free and the map has an encounter party; walking into a wall counts;
  - when the count reaches the threshold, the fight starts: the counter goes back to 0 and a new threshold is drawn.
- **Encounter maps:** set `EncounterParty` = `[file_ghost, file_ghost, file_ghost]` (the `data/characters/file_ghost.tres` resource) on `mode7`, `dungeon` and `dungeon2`. It stays empty on `plane2`, `moon`, `castle`, `airplane` and `test`.
- **Flight** (map pixels, 30 physics ticks/s):

  | Value | Setting |
  |---|---|
  | Forward/back speed | 10 px/tick (`Awesome.as`: 5 units with the ground at scale 0.5) |
  | Turn rate | 3°/tick, π/60 rad |
  | Altitude | start 100, step 10 px/tick, min 100 (`Awesome.as`: 50 units), max 400 |
  | Heading | 0 = map north (−y); Right turns clockwise; forward = (sin h, −cos h) |
  | Airship centre | clamped to [24, W−24] × [24, H−24], where W × H is the map's `PixelSize` |

- **Airship and shadow tiles:** in `res://assets/tileset.png`, the airship is region (0, 384, 48, 48) (master tile 136) and the shadow is region (0, 432, 48, 48) (tile 153).
- **Mode 7 camera:**
  - perspective, FOV 45° (Sandy's `CameraMode7` default);
  - placed 200 px behind the airship along its heading and 120 px above it, looking at the airship;
  - near 1, far 10000.
- **Landing:**
  - Airship rect = 48×48 with its top-left at `(round(x) − 24, round(y) − 24)`.
  - The leader's feet rect is placed so its top edge is the airship's bottom edge, and centred on it horizontally. In leader top-left terms: `x = airship.X + 24 − leaderWidth/2`, `y = airship.Bottom − feetLocal.Y`.
  - Landing is allowed only when both rects lie fully inside the map and hit no blocker in the map's `CollisionWorld`. The airship's and the leader's own blockers are removed while flying.
- **Debug keys:**

  | Key | What it does |
  |---|---|
  | D | open the overlay (`debug_overlay`) |
  | C | collision view on/off (`debug_collision`) |
  | 1–9 | toggle the visibility of the current map's n-th `TileMapLayer`, in child order, skipping the `Actors` node (`debug_layer_1`…`debug_layer_9`) |
  | 0 | show every layer (`debug_layer_0`) |
  | numpad 4 / 6 / 8 / 5 | pan the camera 5 px/tick left / right / up / down, clamped to the map (`debug_pan_left/right/up/down`) |
  | R | unchanged (Plan 3) |

  Rename `debug_draw` to `debug_overlay` and remove the unused `debug_step`. The 2012 Space key did nothing.

## Review Focus

1. **An arrow still held when a fight or a dialog ends:** it must not count while input is locked or a screen is open. After a win, the next fight is a fresh 100–199 count away, never immediate.
2. **Landing on a bad spot** (a solid tile, an NPC, a box, a portal, the map edge, or the leader's feet landing on any of those): nothing happens, the shadow turns red, and you keep flying.
3. **The airship moved by a landing:**
   - it stays there after leaving `mode7` and coming back;
   - `NewGame()` puts it back on its original spot;
   - talking to it again works at the new spot.
4. **Debug keys and the overlay** while combat, a dialog or flight is open, or input is locked: nothing happens.
5. **Rest with a dead member (HP 0):** they come back with full HP, and everyone's MP is full.

Each of these has a named case in the owning task's tool scene.

---

### Task 1: Core encounter counter and flight model

**Files:**
- Create: `Core/World/EncounterCounter.cs`, `Core/World/FlightModel.cs`
- Test: `tests/EncounterCounterTests.cs`, `tests/FlightModelTests.cs`

**Interfaces:**
- Consumes:
  - `Saganrpg.Core.Combat.IRandom` (`Index(int count)`);
  - `Saganrpg.Core.World.CollisionWorld` (`Hits(RectI)`);
  - `Saganrpg.Core.RectI`.
- Produces:
  - `sealed class EncounterCounter(IRandom random)`, with members:
    - `int Count`;
    - `int Threshold`;
    - `bool Tick()`: counts one; returns true and redraws when `Count` reaches `Threshold`;
    - `void Reset()`: count 0, fresh threshold.
  - `sealed class FlightModel(float x, float y, int mapWidth, int mapHeight)`, with:
    - properties `X`, `Y`, `Heading` (radians) and `Altitude`;
    - constants `Speed = 10`, `TurnRate = MathF.PI / 60`, `Climb = 10`, `MinAltitude = 100`, `MaxAltitude = 400`, `Half = 24`;
    - `void Tick(bool forward, bool back, bool left, bool right, bool up, bool down)`;
    - `RectI AirshipRect`;
    - `static (int X, int Y) LeaderTopLeft(RectI airship, RectI feetLocal, int leaderWidth)`;
    - `bool CanLand(CollisionWorld world, RectI feetLocal, int leaderWidth)`.

- [ ] **Step 1: Write the failing tests**
  - `EncounterCounterTests`, using `ScriptedRandom` from `tests/Combat` (it queues the `Index` results):
    - `ThresholdIs100PlusIndex`: `ScriptedRandom(0)` → 100; `ScriptedRandom(99)` → 199; `new MasterRandom(() => 0.999)` → 199. The counter asks for `Index(100)`.
    - `FiresOnTheThresholdTick`: threshold 100: ticks 1–99 return false, tick 100 returns true, then `Count == 0` and a new threshold has been drawn;
    - `ResetDrawsAgain`.
  - `FlightModelTests`:
    - `StartsAtMinAltitudeFacingNorth`;
    - `ForwardMovesNorthAtSpeed`: (500, 500) → (500, 490);
    - `RightTurnsClockwise`: 30 right ticks = 90°, then forward moves +x by 10;
    - `BackMovesAgainstHeading`;
    - `AltitudeClampsTo100And400`;
    - `CentreClampsInsideMap`: in a 2400 map, pushing north from y = 30 stops at 24;
    - `AirshipRectRounds`: (100.4, 200.6) → RectI(76, 177, 48, 48);
    - `LeaderTopLeftPutsFeetUnderAirship`: airship (76, 177, 48, 48), feet local (6, 25, 36, 15), width 48 → (76, 200);
    - `CanLandOnClearGround`;
    - `CannotLandOnABlocker`, one case each: a solid under the airship; a box under the leader's feet;
    - `CannotLandPastTheMapEdge`: feet rect below the map bottom.

- [ ] **Step 2: Run them and watch them fail.** Run `dotnet test tests --filter "EncounterCounter|FlightModel"`. Expected: build errors for the missing types.
- [ ] **Step 3: Implement both classes** to the interfaces and the Exact values above. Keep them pure C#: `MathF`, no Godot.
- [ ] **Step 4: Run all tests.** Run `dotnet test tests`; all pass.
- [ ] **Step 5: Commit** with the message "Core: encounter counter and flight model".

### Task 2: Random encounters

**Files:**
- Modify:
  - `World/GameMap.cs`: `[Export] Godot.Collections.Array<CharacterData> EncounterParty`.
  - `maps/mode7.tscn`, `maps/dungeon.tscn`, `maps/dungeon2.tscn`.
  - `World/Game.cs`:
    - `IRandom EncounterRandom`;
    - `EncounterCounter Encounters`, rebuilt from `EncounterRandom` in `_Ready` and in `NewGame`;
    - a `[Signal] RandomEncounterRequested` with no arguments.
  - `World/PlayerController.cs`: counting in `Tick`.
  - `Combat/CombatDirector.cs`: handles the new signal.
- Test: `tools/CombatSmoke.cs`, new cases.

**Interfaces:**
- Consumes: `EncounterCounter` (Task 1); `CombatDirector.Begin(IReadOnlyList<CharacterData>, NpcSpawn?)` (Plan 3).
- Produces: `Game.RandomEncounterRequested`; `Game.Encounters`; `Game.EncounterRandom`; `GameMap.EncounterParty`.

- [ ] **Step 1: Write the CombatSmoke cases.**
  - Script the threshold by setting `Game.EncounterRandom` to a `TestRandoms` scripted random, then calling `NewGame()` or `Encounters.Reset()`. Walk with `PlayerController.SimulateTick(Direction.Up)`.
  - **Cases:**
    - `WalkingStartsAFight`: on `mode7`, threshold 100: tick 99 leaves no screen, tick 100 has a `CombatScreen` open with 3 File Ghosts. Assert with `Begin`'s own observable state, as `TownsmanWin` does.
    - `WallWalkingCounts`: the leader pressed against a solid still triggers on tick 100.
    - `NoCountOnQuietMaps`: on `plane2`, 300 held ticks open nothing and `Encounters.Count` stays 0.
    - `NoCountWhileLocked`:
      - with a dialog open, held ticks leave `Count` unchanged;
      - after the dialog closes, the same held arrow counts from where it was.
    - `CounterResetsAfterAFight`:
      - win the fight at `Pace` Instant;
      - the next fight needs a full new threshold of ticks;
      - the leader doesn't move on the tick that started the fight.
    - `NewGameResetsTheCounter`.
- [ ] **Step 2: Run CombatSmoke and watch the new cases fail.**
- [ ] **Step 3: Implement.**
  - **In `PlayerController.Tick`**, before stepping, count when all of these hold:
    - a direction is held;
    - `!Game.InputLocked`;
    - `Game.CurrentScreen == null`;
    - `map.EncounterParty.Count > 0`.

    If `Encounters.Tick()` fires: stop the leader, emit `RandomEncounterRequested`, and return without stepping that tick.
  - **`CombatDirector`** answers the signal synchronously: `Begin(map.EncounterParty, null)`, logging with `GD.Print` (Task 5 swaps it for `DebugLog`).
  - **Map data:** set `EncounterParty` in the three map scenes, as Exact values says.
- [ ] **Step 4: Run all checks.** Build, `dotnet test tests`, and all five tool scenes print VERIFY OK.
- [ ] **Step 5: Commit** with the message "Random encounters on the overworld and in the dungeons".

### Task 3: The airship on the ground — Fly / Rest / Leave

**Files:**
- Create:
  - `data/dialogs/airship.tres` (`DialogData`);
  - `tools/FlightSmoke.{cs,tscn}`.
- Modify:
  - `Ui/UiDirector.cs`:
    - `[Export] DialogData? AirshipDialog`, set in `World/Main.tscn`;
    - the airship case in `OnInteract`;
    - the outcomes `rest` and `fly`.
  - `World/PartyState.cs`: `void RestoreAll()`, which sets `Hp[id] = data.Hp` and `Mp[id] = data.Mp` for every member.
  - `World/Game.cs`:
    - `(string Map, Vector2I TopLeft)? AirshipSpot`, cleared by `NewGame`;
    - `[Signal] FlightRequested(AirshipObject airship)`.
  - `World/GameMap.cs`: in `Activate`, an `AirshipObject` takes `Game.AirshipSpot`'s position when the map matches, before its blocker is registered.

**Interfaces:**
- Produces:
  - `Game.AirshipSpot`;
  - `Game.FlightRequested`. Task 4 handles it by opening the flight screen; until then nothing handles it and the map gets its input back.
  - `PartyState.RestoreAll()`.

- [ ] **Step 1: Write the airship dialog data.** Use the townsman's prompt/choice layout:
  - **Prompt 1** (initial): "The airship hums, ready to go." Choices: 1 "Fly" → prompt 2; 2 "Rest" → prompt 3; 3 "Leave" → prompt 4.
  - **Prompt 2:** "Hold on tight!", Action `fly`.
  - **Prompt 3:** "You rest aboard the airship. Everyone feels better.", Action `rest`.
  - **Prompt 4:** "Maybe later.", Action `end`.
- [ ] **Step 2: Write the FlightSmoke cases** (this task's half of the scene).
  - Reach the airship as `TownsmanWin` reaches the Box: walk into it, then press X.
  - **Cases:**
    - `AirshipOffersThreeChoices`;
    - `RestHealsEveryone`: Carl at HP 3 / MP 0 and Phil at HP 0 → both full after Rest;
    - `LeaveDoesNothing`;
    - `FlyAsksForFlight`: `FlightRequested` fires once, with the airship;
    - `AirshipSpotIsUsedOnLoad`: set `AirshipSpot` to ("mode7", (960, 960)), change to `plane2` and back, and the airship node and its blocker are at (960, 960);
    - `NewGameForgetsTheSpot`.
- [ ] **Step 3: Run FlightSmoke and watch it fail.**
- [ ] **Step 4: Implement.**
  - Add `AirshipObject` to `UiDirector.OnInteract`, opening `DialogBox.Create(DialogBox.ScriptFrom(AirshipDialog), …)`.
  - On the outcome `rest`, call `RestoreAll()`.
  - On `fly`, emit `FlightRequested` synchronously, as `Talk` does for encounters.
- [ ] **Step 5: Run all checks.** Build, tests, all six tool scenes green.
- [ ] **Step 6: Commit** with the message "Airship: rest heals the party; fly hook; airship spot survives map changes".

### Task 4: Mode 7 flight and landing

**Files:**
- Create: `World/FlightScreen.cs` (a `Screen`), and `World/FlightDirector.cs`, a node in `World/Main.tscn` that answers `FlightRequested`.
- Modify:
  - `tools/FlightSmoke.cs`: flight cases;
  - `tools/UiShots.cs`: the `flight.png` and `flight-blocked.png` shots.

**Interfaces:**
- Consumes:
  - `FlightModel` (Task 1);
  - `Game.FlightRequested` and `Game.AirshipSpot` (Task 3);
  - `Game.OpenScreen` / `CloseScreen` / `PlaceParty` / `MapHost`.
- Produces:
  - `FlightScreen.Create(AirshipObject airship)`;
  - test hooks:
    - `FlightScreen.SimulateTick(bool forward, bool back, bool left, bool right, bool up, bool down)`;
    - `FlightScreen.Model` (the `FlightModel`);
    - `bool FlightScreen.LandingBlocked`.

- [ ] **Step 1: Write the FlightSmoke cases.**
  - `FlyOpensTheFlightScreen`:
    - after Fly, `CurrentScreen` is a `FlightScreen`;
    - `MapHost` is hidden;
    - the airship node, its blocker and the leader's blocker are gone from the collision world;
    - `InputLocked` is true.
  - `SteeringMovesTheModel`: 30 right ticks, then 10 forward ticks, move +x by 100.
  - `LandingOnClearGround`:
    - X on an open grass spot closes the screen;
    - the airship node and its blocker are at the new rect;
    - `AirshipSpot` = ("mode7", that rect's top-left);
    - the leader's feet are just under it, facing Down, and followers are on the leader (`FollowTrail.Reset`);
    - `MapHost` is visible; input is free after `EndTick`.
  - `BlockedLandingKeepsFlying`, for each of the spots in Review Focus 2:
    - X leaves the screen open;
    - `LandingBlocked` is true and the shadow's modulate is red (`Colors.Red`);
    - moving to clear ground makes `LandingBlocked` false again.
  - `AirshipStaysWhereItLanded`: land, go through the moon portal and back, and the airship is at the landed rect. Talking to it again offers the three choices.
  - `NoEncountersWhileFlying`: on `mode7` with threshold 100, 200 flight ticks with Up held leave `Encounters.Count` at 0.
  - `KeyHeldFromTheDialogDoesNotLand`: the X that chose "Hold on tight!" doesn't land on its release. That's the `Screen._pressed` rule; assert it.
- [ ] **Step 2: Run FlightSmoke and watch the new cases fail.**
- [ ] **Step 3: Implement `FlightScreen`.**
  - **Opening** (`OnOpened`):
    - hide `MapHost` and the party actors;
    - remove the airship's and the leader's blockers;
    - hide the airship node;
    - build the 3D view.
  - **Ground texture:**
    - instance the current map's scene (`res://maps/<MapName>.tscn`) into a 2D `SubViewport` of size `PixelSize`, with `Actors` hidden and `RenderTargetUpdateMode.Once`;
    - after `RenderingServer.FramePostDraw`, copy `GetTexture().GetImage()` into an `ImageTexture` with mipmaps generated, then free the capture viewport;
    - if the image is null or empty (headless dummy renderer), use a 1×1 placeholder and log it. Tests never depend on the pixels.
  - **3D world:**
    - a `SubViewportContainer` (640×480, stretch) holding a `SubViewport` with its own `World3D` and transparent background;
    - behind it, a `TextureRect` showing `res://assets/gfx/blue_sky_with_clouds.jpg`;
    - the ground is a `PlaneMesh` of size W × H centred at (W/2, 0, H/2): unshaded material, texture filter `NearestWithMipmaps`;
    - under it, a black unshaded plane 3W × 3H at y = −1, so past the map edge is dark ground, not sky.

    World axes: X = map x, Z = map y, Y = altitude.
  - **Airship** `Sprite3D`: billboard, pixel size 1, nearest filter, at (x, altitude, y).
  - **Shadow** `Sprite3D`: flat (axis Y, no billboard) at (x, 0.5, y), modulate white normally and `Colors.Red` while `LandingBlocked`.
  - **Camera:** as in Exact values.
  - **Ticks:** in `_PhysicsProcess`, while `Game.CurrentScreen == this && InputEnabled`:
    - poll `move_up/down/left/right` and `fly_up/fly_down`;
    - call `Model.Tick`;
    - update the nodes;
    - recompute `LandingBlocked = !Model.CanLand(...)` against the map's `CollisionWorld`.
  - **Landing:** in `OnPress("accept")`, if `!LandingBlocked`:
    - set `Game.AirshipSpot`;
    - move the airship node to the rect, re-add its blocker and show it;
    - show the party, re-add the leader's blocker, and `PlaceParty(LeaderTopLeft, Down)`;
    - show `MapHost`, then `CloseScreen()`.

    Cancel and the other keys do nothing; you can only leave flight by landing.
  - **`FlightDirector`** opens `FlightScreen.Create(airship)` synchronously in its `FlightRequested` handler.
- [ ] **Step 4: Add the UiShots shots** (windowed; view the PNGs):
  - `flight.png`: just after takeoff from the airship's spot, after 20 forward ticks;
  - `flight-blocked.png`: hovering over the castle rock (a solid cell), with a red shadow.
- [ ] **Step 5: Run all checks.** Build, tests, all six tool scenes green, UiShots VERIFY OK.
- [ ] **Step 6: Commit** with the message "Mode 7: fly the airship with the keyboard and land it".

### Task 5: Debug tools

**Files:**
- Create:
  - `World/DebugLog.cs`;
  - `World/DebugKeys.cs` (a node in `Main.tscn`);
  - `World/CollisionView.cs` (a `Node2D` in `Main.tscn` under `MapHost`, `ZIndex` 100);
  - `Ui/DebugScreen.cs`;
  - `tools/DebugSmoke.{cs,tscn}`.
- Modify:
  - `project.godot`: the actions in Exact values;
  - `World/Game.cs`: `bool DebugShowCollision`, cleared by `NewGame`;
  - `World/PlayerController.cs`: `void PanCamera(int dx, int dy)` and `bool CameraFree`. Moving the leader or a map change clears it;
  - the game code's `GD.Print` calls (in `World/`, `Ui/` and `Combat/`, not `tools/`) → `DebugLog.Write`;
  - `tools/UiShots.cs`: the `debug.png` shot.

**Interfaces:**
- Produces:
  - `static class DebugLog`, with members:
    - `Write(string)`: `GD.Print` plus a 200-line ring buffer;
    - `IReadOnlyList<string> Lines`;
    - `Clear()`.
  - `DebugScreen.Create()`;
  - test hooks:
    - `DebugKeys.Pressed(StringName)` and `DebugKeys.Released(StringName)`;
    - `DebugKeys.ForceDebugBuild` (bool, tests only). It defaults to `OS.IsDebugBuild()`.

- [ ] **Step 1: Write the DebugSmoke cases.**
  - `DOpensTheOverlay`: D opens a `DebugScreen`; Z closes it, and input is free after `EndTick`.
  - `OverlayShowsLogAndStatus`:
    - the log box shows the last 12 `DebugLog.Lines`;
    - the status line reads `map <name>  pos <x>,<y>  encounter <Count>/<Threshold>  locked <bool>`.
  - `WarpListsEveryMap`:
    - the warp box lists every `res://maps/*.tscn`, scanned at runtime with `DirAccess` and sorted by name;
    - choosing `castle` closes the overlay and changes the map to `castle` at its default arrival.
  - `CTogglesCollisionView`: `CollisionView` draws only while `DebugShowCollision` is on. Assert through a `DrawnRects` count hook. Colors:

    | Kind | Color |
    |---|---|
    | Solid | red |
    | Portal | blue |
    | Movable | yellow |
    | Npc | magenta |
    | Airship | cyan |
    | Box | green |

    All 50% alpha.
  - `NumberKeysToggleLayers`:
    - on `mode7`, 2 hides the second `TileMapLayer`, and 2 again shows it;
    - 0 shows all;
    - 9 on a map with fewer layers does nothing.
  - `NumpadPansTheCamera`:
    - 10 ticks of numpad 6 move the camera offset 50 px right, clamped at the map edge;
    - one arrow step re-centres it on the leader.
  - `DebugKeysIgnoredWhileBusy`, for each of: a dialog open, combat open, flight open, input locked. D, C, 1 and numpad 6 change nothing.
  - `NotInReleaseBuilds`: with `ForceDebugBuild = false`, none of the keys acts.
  - `NewGameClearsDebugState`.
- [ ] **Step 2: Run DebugSmoke and watch it fail.**
- [ ] **Step 3: Implement.**
  - **`DebugScreen`** uses master's `MenuBox` kit:
    - a "maps" box (vertical, the current box);
    - a text box for the log and the status line.

    Z closes it; X on a map closes it, then calls `ChangeMap(name)`.
  - **`DebugKeys`** reads the actions in `_PhysicsProcess` with the armed pattern. The pan keys act every tick while held.
- [ ] **Step 4: Add the UiShots `debug.png` shot** (overlay open on `mode7`, collision view on behind it). View the PNG.
- [ ] **Step 5: Run all checks.** Build, tests, all seven tool scenes green, UiShots VERIFY OK.
- [ ] **Step 6: Commit** with the message "Debug tools: overlay with log, status and map warp; collision view; layer toggles; free camera".

## After the last task

- A notes doc `docs/superpowers/plans/2026-12-17-godot-port-4-notes.md` records the execution rulings, the deferred minors, and what's left beyond the faithful port.
- **The hands-on F5 pass is the user's:**
  - walk the overworld until a fight;
  - rest at the airship;
  - fly, hover over a blocked spot (the shadow turns red and X does nothing), land on open ground;
  - D → warp to `dungeon2`, C, 1–9, numpad.
