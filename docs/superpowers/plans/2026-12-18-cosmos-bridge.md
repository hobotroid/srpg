# The Cosmos Bridge Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the ship's bridge with the approved long hall modelled on the *Cosmos* set. The hall has:
- a hexagonal viewscreen;
- ribbed walls and a faceted floor;
- a console desk with a chair;
- a galaxy pentagon in the floor;
- a door in the south wall.

It is blue when unpowered and warm when powered.

**Architecture:**
- **The art.** A new art script, `tools/art/bridge_art.py`, takes over the bridge from `ship_art.py`. It cuts the
  approved room into dim/lit tile pairs and writes them into the tileset, along with the bridge's object sprites, the
  screen picture and a layout file.
- **The map.** `maps/ship.tscn` is rebuilt from that layout.
- **Lighting.** `GameMap.ApplyShipLighting()` stays the single place that lights the bridge. It now also lights the
  console, the floor display and the screen.

**Tech Stack:** Godot 4.8 .NET, C# net10.0. Headless check scenes (`tools/`). Python 3 with PIL and numpy for the
art (`tools/art/`).

**Spec:** `docs/superpowers/specs/2026-12-18-ship-of-imagination-design.md`, section "Revision 1: the *Cosmos*
bridge". The rest of that spec, and the earlier plan `docs/superpowers/plans/2026-12-18-ship-of-imagination.md`,
still hold for everything the bridge *does*.

## Global Constraints

- **Approved art only.** The user approved the long-hall mock-up drawn by
  `C:/Users/hobot/AppData/Local/Temp/claude/s/349974824849/scratchpad/bridge2/bridge_mock.py`:
  - Powered is the **warm** set (`bridge_lit_warm.png`). Unpowered is the **dark** set (`bridge_dark.png`). The cool
    set is not used.
  - Port the drawing as it is. The game's bridge must reassemble those two renders pixel for pixel; Carl is not part
    of the room.
  - No new drawing.
- **Tileset.** `assets/tileset.png` stays 816 px wide. Rows 0–2351 (y < 2352) stay byte-identical.
  - The bridge's dim set starts at atlas row 49 (y 2352).
  - Its lit twins sit `R` rows later: lit index = dim index + `R*17`. `R` is the rows per set, from the number of
    unique (dim, lit) tile pairs.
  - The old bridge tiles (rows 49–52) are overwritten.
- **The hall.** 15 × 22 tiles (720 × 1056 px):
  - **Screen glass:** x 242–476, y 118–238 (cols 5–9, rows 2–4). It is transparent in the tiles.
  - **Console object:** 144×96 at (288, 288). Its blockers are the desk's (x 290–430, y 333–350, as wide as its top) and the chair's
    (x 348–372, y 349–374, reaching up to the desk's foot). Closed the chair gap and covered the desk's overhang (final review).
  - **Pentagon (floor display) object:** 144×144 at (288, 874). Walkable, and drawn under the actors.
  - **Door:** col 7, row 21 (x 336–384).
  - **Walkable floor:** cols 3–11, rows 6–20.
  - **Collidable:** the side bands (cols 0–2 and 12–14), the far wall (rows 0–5), and row 21 except the door.
- **The screen's picture.**
  - Unpowered, it shows the drifting starfield (`assets/backgrounds/ship_stars.png`, as today) at about 55%
    brightness.
  - Powered, it shows the spiral galaxy (`assets/backgrounds/ship_galaxy.png`), as in the warm render.
- **Objects.**
  - `assets/objects/ship_console.png` is 5 frames of 144×96: frame 0 dark, frames 1–4 lit warm. The lamps blink and
    the display runs.
  - `assets/objects/ship_floor_display.png` is 5 frames of 144×144: frame 0 dark, frames 1–4 lit warm. The galaxy
    twinkles.
- **Unchanged behaviour:**
  - all texts;
  - fights aboard until powered;
  - three discs to power up;
  - the menu (Where to?, Rest, Leave);
  - travel and the star streak;
  - the door follows the ship;
  - `NewGame` resets everything;
  - the debug "Power the ship" choice.
- **Visible game windows** use `--position 3200,360` (the user's second monitor). Headless runs need nothing.

## Review Focus

1. **Every bridge cell swaps both ways.** No dim tile is left after powering up, and none is lit while unpowered.
   After `NewGame` from a powered ship, the bridge is dim again, the galaxy is hidden and the floor display is dark.
2. **Carl can walk from the door to the console and back.**
   - He can't walk into the side walls, the bench, the screen wall or the near wall beside the door.
   - The pentagon doesn't block.
   - Bumping the desk or the chair uses the console.
3. **Draw order.**
   - Carl crossing the pentagon is drawn over it.
   - Carl north of the desk is drawn behind the console.
   - Carl south of the chair is drawn in front of it.
4. **The camera.**
   - From the door, the console is off-screen.
   - Walking north scrolls it into view.
   - In a 640-wide window, the room scrolls sideways without showing anything outside the map.
5. **The art scripts don't undo each other.** Running `ship_art.py` and `bridge_art.py`, in either order, writes the
   same files.

---

### Task 1: The bridge art into the game's files

**Files:**
- Create:
  - `tools/art/bridge_art.py`, ported from the scratchpad `bridge_mock.py`'s long version (warm and dark only, with
    no cool set, `--short` mode or mock-only outputs);
  - `tools/art/bridge_layout.json`;
  - `assets/objects/ship_floor_display.png`;
  - `assets/backgrounds/ship_galaxy.png`.
- Modify:
  - `tools/art/ship_art.py`: remove the bridge tiles and the console, so it no longer writes `assets/tileset.png` or
    `ship_console.png`;
  - `assets/tileset.png`;
  - `assets/objects/ship_console.png`;
  - `maps/tileset_48grid.tres`: atlas tiles for every new bridge cell;
  - `docs/art/ship/` previews: replace `bridge_dark*`, `bridge_lit*`, `bridge_tiles*` and `ship_console*`.
- Possibly modify `tools/art/check_split.py` and `tools/VerifyData.cs`, only if their tileset-size rule needs it.

**Interfaces — Produces:** `tools/art/bridge_layout.json`. Task 2 reads it, so it must hold:
- `size_tiles` [15, 22];
- `dim_row` 49;
- `rows_per_set` R;
- `floor` and `collidable`: lists of [col, row, atlas_x, atlas_y], with dim atlas coords;
- `door` [7, 21];
- `console` {pos [288, 288], frame [144, 96], blockers [[x, y, w, h], ...] relative to pos};
- `floor_display` {pos [288, 874], frame [144, 144]};
- `screen_picture` {pos [x, y], size [w, h]};
- `player_start` [x, y], just north of the door, on free floor.

- [ ] **Step 1: Write the self-checks first.** `bridge_art.py --check` asserts:
  - (a) the dim and lit rooms reassembled from the cut tiles equal the drawn dark and warm rooms pixel for pixel;
  - (b) the tileset rows y < 2352 hash to the value they had before this task;
  - (c) every (dim, lit) pair is one slot (dim at index i, lit at i + R*17);
  - (d) a second run writes identical bytes.

  Run it against the untouched tileset: it fails, because the bridge isn't written yet.
- [ ] **Step 2: Implement.**
  - Port the drawing from the scratchpad script.
  - Cut both rooms on the 48 grid and dedupe by pair.
  - Write the tileset rows, the objects, the galaxy, the layout and the previews.
  - Trim `ship_art.py`.
  - Add the atlas tiles to `tileset_48grid.tres`.
- [ ] **Step 3: Verify.**
  - `python tools/art/bridge_art.py --check`: all pass.
  - `python tools/art/ship_art.py`, then `bridge_art.py`, then `ship_art.py` again: `git status` shows no change
    after the last run.
  - `python tools/art/check_split.py`: passes.
  - `$GODOT --headless --path . --import`
  - `dotnet build Saganrpg.csproj`: 0 warnings.
  - `res://tools/VerifyData.tscn` and `res://tools/ImportSmoke.tscn`: `VERIFY OK`.
  - Read the previews and confirm they match the approved renders.
  - The ship map is rebuilt in Task 2, so ShipSmoke's bridge checks are not expected to pass until then.
- [ ] **Step 4: Commit:** "Bridge art: the Cosmos hall's tiles, console, floor display and screen".

### Task 2: The long bridge in the game

**Files:**
- Create:
  - `tools/art/bridge_map.py`: writes `maps/ship.tscn`'s `PixelSize` and the `Floor`/`Collidable`
    `tile_map_data` from the layout, and is rerunnable. Godot's format: a uint16 version 0, then 12 bytes per cell:
    int16 col, int16 row, uint16 source (1), uint16 atlas x, uint16 atlas y, uint16 alternative (0).
  - `World/Objects/FloorDisplay.cs`: a `MapObject` with no blocker, drawn under the actors.
  - `World/Objects/IShipLit.cs`: `interface IShipLit { void Refresh(); }`.
- Modify:
  - `maps/ship.tscn`: rebuild the layers; move `Portal_door` (Id `door`, `ShipDoor = true`) to the door cell; move
    `PlayerStart` and `Console`; add a `FloorDisplay` node and a `ScreenPicture` marker (Node2D at the picture's
    top-left).
  - `World/GameMap.cs`:
    - `DimRows` and `LitRowOffset` = R.
    - `ApplyShipLighting()` also calls `Refresh()` on every `IShipLit` in `Actors`.
    - It shows the galaxy sprite at `ScreenPicture` only when powered; it sits behind the tiles, in front of the
      stars.
    - It sets the starfield's modulate to about 0.55 when unpowered and 1 when powered.
  - `World/Objects/ConsoleObject.cs`: 144×96 frames; implements `IShipLit`; blocks both the desk and the chair (one
    union rect, or the desk plus a second `Solid` for the chair; bumping either must use the console); the
    power-up's discs slot into the new desk top.
  - `Ui/UiDirector.cs` and `Ui/DebugScreen.cs`: call only `ApplyShipLighting()`, and drop the separate console
    `Refresh()`.
  - `tools/ShipSmoke.cs`.
  - `tools/WalkSmoke.cs`, if it pins bridge positions.

**Interfaces — Consumes:**
- `tools/art/bridge_layout.json` (Task 1);
- the existing `GameMap.ApplyShipLighting()`, `ConsoleObject.Refresh()` and `CameraMath`.

- [ ] **Step 1: Write the failing ShipSmoke cases.**
  - `BridgeLightingFollowsPower`: rewrite with the row range from `GameMap`'s constants. Every source-1 cell on the
    bridge is in the dim range when unpowered and the lit range when powered, and there are at least 300 such cells.
  - `ScreenAndFloorFollowPower`:
    - The galaxy sprite is visible only when powered.
    - The floor display plays its dark frame when unpowered and its lit frames when powered.
    - The starfield's modulate is below 0.7 when unpowered.
    - After `NewGame` from powered, all three are dark again.
  - `LongHallWalk`: from the door arrival, holding Up reaches the console's blocker within 400 ticks, and the blocked
    object is the console.
  - `CameraAtTheDoor`, using `CameraMath`: at the door arrival the view excludes the console's rect; at the console
    it includes the screen picture's rect; at a 640 width the view stays inside the map.
  - Update `ConsoleSortsByItsBase` and `DoorArrivalsCanWalkAway` to the new layout. The door is in the south wall,
    so the arrival is north of it.
  - Add `PentagonIsWalkedOver`: the leader stands on the floor display's centre (free), and its sort puts it under
    the leader.

  Run ShipSmoke: the new cases FAIL.
- [ ] **Step 2: Implement.** Generate the map, add `FloorDisplay` and `IShipLit`, and make the `GameMap`, console,
  `UiDirector` and `DebugScreen` changes.
- [ ] **Step 3: Verify.**
  - `dotnet build`: 0 warnings.
  - `dotnet test tests`: all pass.
  - ShipSmoke, WalkSmoke, DebugSmoke, VerifyData and ImportSmoke: `VERIFY OK`.
- [ ] **Step 4: Commit:** "The long Cosmos bridge: map, floor display, screen picture, console".

### Task 3: Shots, all checks, build

**Files:**
- Modify `tools/UiShots.cs`:
  - Keep `bridge-dark`, `bridge-lit` and `console-menu`, with the new art.
  - Add `bridge-door-dark` and `bridge-door-lit`: Carl at the door, looking up the hall.
  - Add `bridge-console-lit`: Carl at the console, with the screen in view.

- [ ] **Step 1:** Add the shots. Run UiShots windowed with `--position 3200,360`. Read each new shot.
- [ ] **Step 2:** Compare every pre-existing shot with the plan's base commit (48f7505), extracted to the scratchpad
  and run the same way. Only bridge, console and power-up shots may differ, apart from the known run-to-run noise
  (debug, dialog-townsman, shop, kit, tvrtle-attack, equipment, box-message, enemy-flitch-idle).
- [ ] **Step 3:** Run all 9 check scenes (`VERIFY OK`), `dotnet test tests` and `dotnet build` (0 warnings).
- [ ] **Step 4:** Export the debug build to `D:/dev/saganrpg/build/windows` (the usual steps, with
  `export_presets.cfg` copied in and removed after). Smoke-run it with `--position 3200,360`; expect exit 0 and no
  errors.
- [ ] **Step 5: Commit:** "Bridge shots".
