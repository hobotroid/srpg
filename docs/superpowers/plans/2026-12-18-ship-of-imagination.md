# The Ship of the Imagination Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the Ship of the Imagination: a dandelion-seed ship standing on the moon, with a bridge map. You power it
up with three ATOMIC ENERGY DISCS (Flitch and the Moon Pig drop one each, and one lies hidden on the moon). Once
powered, it is yours, the fights aboard stop, and it flies you between the moon and the overworld.

**Architecture:**
- **Rules:** the ship's rules are plain C# in `Core/World/ShipRules.cs`: disc counts, the console's text and the other
  place.
- **State:** the ship's state lives on `Game` beside `AirshipSpot`, `DefeatedNpcs` and `OpenedBoxes`.
- **Objects:** new map objects (the ship outside, the console and the disc pickup) follow the existing `MapObject`
  pattern. The door is a `Portal` that follows the ship.
- **The bridge:** `maps/ship.tscn` has its own random fights, gated by the powered flag.
- **Art:** a script draws all the new art. The user approves it before any of it goes into the game.

**Tech Stack:** Godot 4.8 .NET, C# net10.0. xUnit (`tests/`) and headless check scenes (`tools/`). Python 3 with PIL
and numpy for the art (`tools/art/`).

**Spec:** `docs/superpowers/specs/2026-12-18-ship-of-imagination-design.md`

## Global Constraints

- **Names:**
  - The map is `ship` (`maps/ship.tscn`, `MapName = "ship"`).
  - The item is `data/items/atomic_energy_disc.tres`, with `Id = 8` and `Name = "ATOMIC ENERGY DISC"`.
  - The overworld map is `mode7`.
  - The ship's places are `ShipPlace.Moon` (map `moon`, label `The moon`) and `ShipPlace.Overworld` (map `mode7`, label
    `The overworld`). The ship starts at `Moon`.
- **Exact text** (all in `ShipRules`):
  - **Dark console:**
    - 0 discs held: `The console is dark. It needs 3 ATOMIC ENERGY DISCS.`
    - 1 disc held: `The console is dark. It needs 2 more ATOMIC ENERGY DISCS.`
    - 2 discs held: `The console is dark. It needs 1 more ATOMIC ENERGY DISC.`
  - **Boss drop:** `<FullName> dropped an ATOMIC ENERGY DISC!`, giving `Flitch dropped an ATOMIC ENERGY DISC!` and
    `Moon Pig dropped an ATOMIC ENERGY DISC!`
  - **Hidden disc:** `You found an ATOMIC ENERGY DISC!`
  - **Power-up:** `The Ship of the Imagination hums to life. It's yours.`
  - **Powered console:** the prompt is `The console glows softly.`, with the choices `Where to?`, `Rest` and `Leave`.
  - **"Where to?" submenu:** the prompt is `Where to?`, with the choices `<label of the other place>` and `Back`.
  - **Rest:** `You rest aboard the ship. Everyone feels better.`
  - **After travel:** `The ship touches down on the moon.` or `The ship touches down in the overworld.`
- **Rules:**
  - Power-up needs 3 discs and removes exactly 3.
  - Fights aboard happen only while the ship is unpowered.
  - Each boss gives one disc, once, and only for a win against that map NPC. Debug fights give none.
  - The hidden disc can be taken once.
  - After travel you stay aboard. The bridge door leads to the map the ship is at.
  - `NewGame` resets all of the ship's state: unpowered, at the moon, no pickups taken.
  - The ship's state is not saved to disk.
- **Art:**
  - **Tiles** follow the moon and airplane tiles in `assets/tileset.png`: soft, smooth shading, muted colours, clean
    rounded shapes and quiet texture. The moon ground is at y=816–912, and the airplane interior from y=1104.
  - **Big pieces** (the ship outside, the console and the disc) follow the bosses in `assets/characters/flitch.png`,
    `maymum.png` and `moon_pig.png`: detailed shading and dark outlines.
  - **Nothing is copied from *Cosmos*.** The art is original drawing inspired by the ship's design: a ball of fine
    filaments on a stalk, and a dim bridge with a curved, glowing console and a great window. All text is the game's
    own.
- **Art files:**
  - Bridge floor and wall tiles are appended to `assets/tileset.png` from y=2352 down, in 48-px rows. Its first 2352
    rows stay byte-identical.
  - Big pieces are their own files under `assets/objects/` and `assets/backgrounds/`.
  - Lossless import, no mipmaps, like `tileset.png.import`.
- **The art gate (the user's standing rule):** every piece of new art is shown to the user, and nothing that puts it
  into the game starts until they approve it. The gate is the last step of Task 2. Tasks 3–5 start only after the
  ledger records the approval.
- **Commands:** `GODOT=D:/dev/Godot_v4.8-stable_mono_win64/Godot_v4.8-stable_mono_win64_console.exe`.
  - Import: `$GODOT --headless --path . --import`.
  - Build: `dotnet build Saganrpg.csproj`, with 0 warnings.
  - Unit tests: `dotnet test tests`.
  - Check scenes: `$GODOT --headless --path . res://tools/<Name>.tscn`, each printing `VERIFY OK` and no `FAIL`. They
    are VerifyData, ImportSmoke, WalkSmoke, UiSmoke, CombatSmoke, FlightSmoke, DebugSmoke and ShutdownSmoke, plus the
    new ShipSmoke.
  - Known noise: CombatSmoke's 4 expected ERRORs, UiSmoke's bad-data warning, and the intermittent music-stream leak
    pair at exit.

## Review Focus

1. **The door leaves you somewhere you can walk away from.** On both the moon and the overworld, arriving through the
   ship's door must put the party on open ground, not boxed in. Pinned in Task 3: ShipSmoke
   `DoorArrivalsCanWalkAway`.
2. **The airship never ends up on top of the ship.** If the airship was parked on the overworld landing spot before
   the ship flies there, the two would overlap. The landing spot must be one where the airship can never land, whether
   or not the ship is there. Pinned in Task 3: FlightSmoke `AirshipCannotLandOnShipSpot`.
3. **Extra discs.**
   - A 4th disc, for example from debug, leaves 1 after power-up.
   - The powered console never asks for discs again.
   - A debug fight against Flitch gives no disc.

   Pinned in Task 1 (`DebugFightGivesNoDisc`) and Task 4 (`PowerUpTakesExactlyThree`).
4. **NewGame after travelling** puts the ship back on the moon, unpowered and with no discs. The hidden disc and both
   bosses are back too. Pinned in Task 4: ShipSmoke `NewGameResetsTheShip`.
5. **No random fight starts while the console menu, the power-up scene or the star streak is running.** Pinned in
   Task 4: ShipSmoke `NoFightDuringConsoleOrStreak`.

---

### Task 1: The ship's rules, its state, and the boss discs

**Files:**
- Create:
  - `Core/World/ShipRules.cs`
  - `tests/ShipRulesTests.cs`
  - `data/items/atomic_energy_disc.tres`
  - `tools/ShipSmoke.cs`, `tools/ShipSmoke.tscn` (copy an existing smoke scene's shape)
- Modify:
  - `World/Game.cs`
  - `World/PartyState.cs` (add `RemoveItem` if it is missing)
  - `World/Objects/NpcSpawn.cs`
  - `Combat/CombatDirector.cs`
  - `maps/moon.tscn` (set `DropsDisc = true` on `Npc_flitch` and `Npc_moon_pig`)

**Interfaces:**
- Produces, in `Saganrpg.Core.World`:
  - `public enum ShipPlace { Moon, Overworld }`
  - `public static class ShipRules`, holding:
    - `const int DiscsNeeded = 3`
    - `const string DiscItemName = "ATOMIC ENERGY DISC"`
    - `static int Missing(int held)`
    - `static bool CanPowerUp(bool powered, int held)`
    - `static string DarkConsoleText(int held)`
    - `static ShipPlace Other(ShipPlace at)`
    - `static string MapOf(ShipPlace at)`
    - `static string LabelOf(ShipPlace at)`
    - `static bool FightsAboard(bool powered)`
    - `static string DropMessage(string fullName)`
    - `static string LandedText(ShipPlace at)`
    - a `const string` for each other exact text in the Global Constraints: `PickupText`, `PowerUpText`,
      `ConsolePrompt`, `WhereToLabel`, `RestLabel`, `LeaveLabel`, `BackLabel` and `RestText`.
- Produces on `Game`:
  - `bool ShipPowered`
  - `ShipPlace ShipAt` (default `Moon`)
  - `HashSet<string> TakenPickups`
  - `int DiscsHeld`, the party's count of item 8.

  `NewGame` resets all of them.
- Produces on `NpcSpawn`: `[Export] public bool DropsDisc`. A won map-NPC fight against a spawn with `DropsDisc` adds
  one disc to the party and shows `DropMessage(FullName)` after the win dialog.

- [ ] **Step 1: Write the failing tests.**
  - **xUnit** `ShipRulesTests`:
    - `Missing(0..4)` gives 3, 2, 1, 0, 0.
    - `CanPowerUp(false, 2/3/4)` gives false, true, true, and `CanPowerUp(true, 3)` gives false.
    - `DarkConsoleText(0/1/2)` gives the three exact strings.
    - `Other` swaps the two places.
    - `MapOf` gives `moon` and `mode7`; `LabelOf` gives `The moon` and `The overworld`.
    - `FightsAboard(false)` is true and `FightsAboard(true)` is false.
    - `DropMessage("Flitch")` gives the exact string.
  - **ShipSmoke:**
    - `BossesDropOneDiscEach`: win a map fight against the moon's Flitch, then against the Moon Pig, using the same
      path CombatSmoke uses for map-NPC wins. `DiscsHeld` goes 0, then 1, then 2, and each drop message shows once.
    - `DebugFightGivesNoDisc`: a `RequestDebugFight` win against Flitch leaves `DiscsHeld` at 0.
    - `NewGameClearsShipState`: set the powered flag, `ShipAt = Overworld`, a taken pickup and two discs, then call
      `NewGame`. Everything is back to the defaults.

  Run them and watch them fail: the build fails, then the stubs fail on behaviour.
- [ ] **Step 2: Implement the interfaces above.**
  - The disc item has `CombatUsable = false`, no effect and `IconSmall = -1`.
  - The drop message is shown as a message dialog after the win dialog closes. It does not replace the win dialog.
- [ ] **Step 3: Run the checks.**
  - `dotnet test tests` passes.
  - Import, then run ShipSmoke, CombatSmoke and VerifyData. Each prints `VERIFY OK`, and VerifyData's item checks
    accept item 8.
- [ ] **Step 4: Commit** with the message "Ship rules, ship state and the bosses' discs".

### Task 2: Draw the ship's art, and get the user's approval

**Files:**
- Create:
  - `tools/art/ship_art.py`
  - `assets/objects/ship_outside.png`
  - `assets/objects/ship_console.png`
  - `assets/objects/atomic_disc.png`
  - `assets/objects/star_streak.png`
  - `assets/backgrounds/ship_stars.png`
  - previews in `docs/art/ship/`
- Modify: `assets/tileset.png`, adding bridge tiles from y=2352.

**Interfaces:**
- Produces, frame sizes per file. Frames are laid out left to right, and the script prints each file's frame size and
  count; Tasks 3–4 read them from that output and the report.
  - **`ship_outside.png`:** the dandelion-seed ship standing on the ground, with a door at its base. Its feet sit on the
    bottom row. It is 240–384 px wide and at most 432 px tall. It has 1 frame, or 2–4 if the filaments shimmer.
  - **`ship_console.png`:** the curved console. Frame 0 is dark, and frames 1–N are lit, with 2–4 glow frames. It is a
    whole number of 48-px cells wide.
  - **`atomic_disc.png`:** a 48×48 disc lying on the ground. Frame 0 is still, and frames 1–N are a faint glint, 4–8
    frames.
  - **`star_streak.png`:** 6–10 frames of stars streaking outward, sized for a 640×480 overlay. It is used for the
    travel transition.
  - **`ship_stars.png`:** a seamlessly tileable starfield, at least 480×480, seen through the bridge window.
  - **Bridge tiles in the tileset:**
    - floor;
    - walls, with corners and edges for a rounded room;
    - the great window, whose glass is fully transparent so the starfield shows through;
    - the door;
    - a "dim" look and a "lit" look if the lighting is baked into tiles. Otherwise the lighting is a modulate in Task 3,
      and the builder says which.

    The script prints the tile index of each.
- The script is rerunnable. It asserts that the tileset's first 2352 rows are unchanged, and a second run changes
  nothing.

- [ ] **Step 1: Draw the art.**
  - Study the style references named in the Global Constraints by cropping and viewing them before drawing anything.
  - Then write `ship_art.py` and run it.
- [ ] **Step 2: Write the previews to `docs/art/ship/`.**
  - Each piece at 1× and 3×, with animations as frame strips plus an animated GIF.
  - `bridge_dark.png` and `bridge_lit.png`: a mock-up of the bridge assembled from the tiles, with the console and the
    window showing the starfield.
  - `ship_on_moon.png` and `ship_on_overworld.png`: the ship outside, standing on moon ground tiles and on the
    overworld's grass tiles, with the party sprite beside it for scale.
  - `disc_on_moon.png`: the disc on moon ground.
- [ ] **Step 3: Check the tileset and the rerun.** Running `python tools/art/check_split.py` still passes, since the
  used cells are unchanged. Rerunning `ship_art.py` changes nothing (`git status`).
- [ ] **Step 4: Commit** with the message "Ship art, for approval".
- [ ] **Step 5: STOP for the user's approval.** The controller shows every preview to the user and waits. Each round of
  feedback goes back to this task's implementer, who redraws, regenerates and commits. The task is complete only when
  the user approves the art, and the ledger records it as `Task 2: art approved by the user`. Nothing from Task 3 on
  starts before that.

### Task 3: The ship on the moon and the overworld, and the bridge map

**Files:**
- Create:
  - `World/Objects/ShipObject.cs`
  - `maps/ship.tscn`
- Modify:
  - `maps/tileset_48grid.tres`, adding the bridge tiles to the atlas source
  - `World/Objects/Portal.cs`
  - `World/GameMap.cs`
  - `World/PlayerController.cs`
  - `World/FlightScreen.cs`, or the landing check
  - `maps/moon.tscn`, `maps/mode7.tscn`
  - `tools/ShipSmoke.cs`, `tools/FlightSmoke.cs`

**Interfaces:**
- **`ShipObject : MapObject`:** has `[Export] ShipPlace Place`. It shows `ship_outside.png`, and its blocker is the
  body, as a Solid rect that leaves the door free. `GameMap.Activate` detaches it when `Game.ShipAt != Place`.
- **`Portal`:**
  - Gains `[Export] bool ShipDoor` and `public (string Map, string? Arrival) Target()`.
  - On `moon` and `mode7`, a ship-door portal has `Id = "ship_door"` and leads to `ship` with arrival `door`.
    `Activate` detaches it when the ship isn't at that map.
  - On `ship`, the door portal has `Id = "door"`, and `Target()` returns `(ShipRules.MapOf(Game.ShipAt), "ship_door")`.
  - `PlayerController` uses `Target()` for every portal.
- **`GameMap`:**
  - Gains `[Export] bool IsShipBridge` and `bool RandomFightsActive()`. The latter is true when
    `EncounterGroupsOrSingle()` is non-empty and not (`IsShipBridge && Game.ShipPowered`).
  - `PlayerController`'s encounter tick uses `RandomFightsActive()`. The debug Fight… list still lists the ship's groups.
- **`maps/ship.tscn`:**
  - The bridge built from the new tiles.
  - The window starfield drifting slowly, a few px per second, behind the transparent glass.
  - A dim look while unpowered and a lit look when powered.
  - A `ConsoleSpot` Node2D where Task 4 puts the console.
  - The door portal.
  - `EncounterGroups` taken from groups the overworld already uses.
- **Overworld landing spot:** the airship can never land on its rect, whether or not the ship is there.

- [ ] **Step 1: Write the failing checks.**
  - **ShipSmoke:**
    - `ShipStandsWhereItIs`: the ShipObject and the door are present on `moon` only when `ShipAt = Moon`, and on
      `mode7` only when `ShipAt = Overworld`.
    - `DoorsLeadBothWays`: moon door to bridge, and bridge door to moon. Set `ShipAt = Overworld`, and the bridge door
      leads to mode7, whose door leads back.
    - `DoorArrivalsCanWalkAway`: after each arrival, the leader walks 3 tiles away in at least one direction.
    - `FightsAboardUntilPowered`: `RandomFightsActive()` is true on the bridge while unpowered and false when powered.
      It stays false on moon.
  - **FlightSmoke:** `AirshipCannotLandOnShipSpot`, with `CanLand` false over the overworld landing spot both with and
    without the ship there.

  Run them and watch them fail.
- [ ] **Step 2: Implement.** Place the ship on the moon in open ground not far from the overworld portal, and the
  overworld landing spot in open, reachable ground. List both positions in the report.
- [ ] **Step 3: Run the checks.** Import, then run ShipSmoke, FlightSmoke, WalkSmoke and VerifyData, each printing
  `VERIFY OK`. Then build and run the unit tests.
- [ ] **Step 4: Commit** with the message "The ship on the moon and overworld, and its bridge".

### Task 4: The hidden disc and the console

**Files:**
- Create:
  - `World/Objects/PickupObject.cs`
  - `World/Objects/ConsoleObject.cs`
  - `World/StarStreakTransition.cs`
- Modify:
  - `Core/World/CollisionWorld.cs`: add `Console` and `Pickup` to `BlockerKind`.
  - `World/PlayerController.cs`: interact with `Console` and `Pickup` like `Npc`, `Box` and `Airship`.
  - `Ui/UiDirector.cs`
  - `World/GameMap.cs`
  - `maps/moon.tscn`, `maps/ship.tscn`
  - `tools/ShipSmoke.cs`

**Interfaces:**
- **`PickupObject : MapObject`:** shows `atomic_disc.png` with its glint animation. Its kind is `Pickup`. Using it
  adds one disc, adds `Game.PickupKey(map, pickup)` to `TakenPickups`, shows `PickupText` and removes it from the map.
  `Activate` detaches taken pickups. Place it far out on the moon, away from both bosses, on reachable ground, and list
  its position in the report.
- **`ConsoleObject : MapObject`:** has kind `Console` and is placed at the bridge's `ConsoleSpot`. It shows frame 0
  while unpowered and the lit frames when powered. Using it:
  - **Unpowered with fewer than 3 discs:** a message with `DarkConsoleText(DiscsHeld)`.
  - **Unpowered with 3 or more discs:** the power-up scene, about 2–3 s with input locked. The discs slot in, the bridge
    turns from dim to lit, and the console lights. Then it shows `PowerUpText`, removes 3 discs and sets
    `ShipPowered = true`.
  - **Powered:** the `ConsolePrompt` menu with `Where to?`, `Rest` and `Leave`.
    - `Where to?` opens a submenu with `LabelOf(Other(ShipAt))` and `Back`. Choosing the place plays the star streak
      with input locked, sets `ShipAt = Other(ShipAt)` and then shows `LandedText(ShipAt)`. The party stays on the
      bridge.
    - `Rest` calls `Party.RestoreAll()` and shows `RestText`.

- [ ] **Step 1: Write the failing checks** in ShipSmoke:
  - `HiddenDiscTakenOnce`
  - `ConsoleTextByDiscCount`, for 0, 1 and 2 discs
  - `PowerUpTakesExactlyThree`: start with 4 discs, end with 1. The ship is powered, and using the console again shows
    the menu.
  - `TravelMovesTheShip`: from the moon to the overworld and back. `ShipAt` flips each time, the menu label is the
    other place, and the door target follows.
  - `RestRestores`
  - `NoFightDuringConsoleOrStreak`: while the menu, the scene or the streak is open, walking ticks emit no
    `RandomEncounterRequested`.
  - `NewGameResetsTheShip`: power the ship, travel to the overworld and take the hidden disc, then call `NewGame`. The
    ship is on the moon and unpowered, the pickup is back, both bosses are back and there are no discs.

  Run them and watch them fail.
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Run the checks.** Import, then run ShipSmoke, UiSmoke, WalkSmoke and CombatSmoke, each printing
  `VERIFY OK`. Then build and run the unit tests.
- [ ] **Step 4: Commit** with the message "The hidden disc and the ship's console".

### Task 5: Debug menu, shots, full checks, build

**Files:** modify `Ui/DebugScreen.cs`, `tools/DebugSmoke.cs` and `tools/UiShots.cs`.

**Interfaces:**
- **The debug Maps list:**
  - It includes `ship`. If `MapNames()` doesn't pick up new maps by itself, add it.
  - The list gains a `Power the ship` choice, which sets `ShipPowered = true` and logs it. Once the ship is powered it
    reads `Ship powered`.

- [ ] **Step 1: Write the failing check.** DebugSmoke `PowerTheShipChoice`: `ship` is in the map list, and the choice
  powers the ship. Run it and watch it fail. Then implement.
- [ ] **Step 2: Add UiShots:**
  - `ship-on-moon` and `ship-on-overworld`;
  - `bridge-dark` and `bridge-lit`;
  - `console-menu` and `console-where-to`;
  - `disc-on-moon`;
  - `disc-found`;
  - `boss-drop`;
  - `star-streak`, a mid-transition frame.

  Run `$GODOT --path . res://tools/UiShots.tscn -- --out <scratch>/shots-ship` and view each new shot. Every
  pre-existing shot should be unchanged against the same run at the base commit, apart from known run-to-run noise.
  The exception is shots of the moon and the overworld, which now show the ship.
- [ ] **Step 3: Run the full checks.** The build has 0 warnings, `dotnet test tests` passes, and all 9 check scenes
  print `VERIFY OK`.
- [ ] **Step 4: Commit and export.** Commit, then export the debug build to `D:/dev/saganrpg/build/windows`:
  - Copy `D:/dev/saganrpg/export_presets.cfg` into the worktree for the export, and delete the copy afterwards.
  - Pass the absolute export path.
  - Don't stop a running `Saganrpg.exe`.
  - Smoke-run it with `--quit-after 300 --log-file`. Expected: exit 0 and no errors in the log.
