# Mode 7 with Height Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** In Mode 7 flight, everything on the map stands up at its real height and follows the live map. Look A
(things face you) is the default, and look C (crossed cutouts) is one key away in debug builds.

**Architecture:**
- **Pure rules in `Core/World`, with xUnit tests:** tall-tile grouping, the obstacle and bump rule in `FlightModel`,
  the "in the way" test, and the look enum.
- **A new Godot node, `World/StandingThings.cs`, inside the flight screen's 3D world.** It builds one
  `StandingThing` per tall tile group and per visible map object. Each thing has pivots of `Sprite3D`s and a shadow.
  It syncs them every tick, and it supplies the obstacles.
- **`World/TallTileScan.cs`** reads the tileset's `tall` mark from a map's layers. It also lifts tall tiles off the
  copy that becomes the ground picture.

**Tech Stack:** Godot 4.8 .NET, C# (net10.0), xUnit; headless smoke scenes under `tools/`.

**Spec:** `docs/superpowers/specs/2026-12-18-mode7-height-design.md`

## Global Constraints

### Scale and art

- **Scale:** one map pixel is one 3D unit. Map x is 3D X, map y is 3D Z, and up is +Y. This is today's ground.
- **Tile size** is 48. The tileset is `maps/tileset_48grid.tres`, source 1 (`assets/tileset.png`).

### Tall tiles

- **The mark:** a TileSet custom data layer named `tall`, type bool (`custom_data_layer_0/name = "tall"`,
  `custom_data_layer_0/type = 1`), false by default.
- **Marked true on source 1, by atlas coordinates:**
  - (2,0);
  - (16,0) and (16,1);
  - every (x,y) with x from 6 to 10 and y from 23 to 28.

  These are the only marks.
- **The big tree's trunk:** `maps/mode7.tscn` gains one cell on the "above ground" layer: cell (20,6) gets source 1,
  atlas (8,28), alternative 0. The cell format is 12 bytes: int16 x, int16 y, uint16 source, uint16 atlas x,
  uint16 atlas y, uint16 alternative, after a uint16 version 0.
- **Grouping:** tall tiles in neighbouring cells are one thing when (cell b − cell a) == (atlas b − atlas a) for a
  right or down neighbour. Tall tiles in the same cell, on any layers, are one thing.
- **The ground:** tall tiles are erased from every layer of the ground picture. A cell they were lifted from that is
  left with no tile in any layer gets the most common atlas tile of the map's first TileMapLayer child, from source 1.
  Cells that never had a tall tile are left alone.

### Standing things

- **Where they stand:** each thing's base is the bottom-centre of its picture on the map.
  - **Tile group:** x = (MinCellX + MaxCellX + 1) × 24, y = (MaxCellY + 1) × 48. Width = columns × 48 and height =
    rows × 48.
  - **Object:** the bottom-centre of its sprite's drawn rect, in map px. The ship's is (1128, 912), 336×432.
- **What stands:** any child of the map's `Actors` that is a visible Node2D with a visible Sprite2D or
  AnimatedSprite2D child, unless it is a `MapObject` whose `LiesFlat` is true. "Visible" means `.Visible` on the actor
  and on the sprite.
- **Shadows:** every standing thing gets a soft dark oval on the ground, except a `MapObject` whose `HasOwnShadow` is
  true (the ship).
- **Look A, "face you":** each frame, every pivot's rotation is (0, atan2(cam.X − base.X, cam.Z − base.Z), 0). Things
  never tilt.
- **Look C, "crossed":**
  - Tile groups and objects whose `Crosses` is true (the ship) get three pivots, at rotation.y 0, π/3 and 2π/3. These
    never turn.
  - Everything else faces you as in A.

### The switch

- **`Game.FlightLook`,** default `FlightLook.FaceYou`. `NewGame` doesn't change it.
- **Release builds:** flight always uses FaceYou, whatever `Game.FlightLook` holds.
- **Input action `flight_look`**, bound to L, physical keycode 76. It only does something while flying, in debug
  builds (`DebugKeys.DebugBuild`).
- **The debug menu's maps box, item 1:** `"Flight look: face you"` / `"Flight look: crossed"`. "Fight..." moves to
  item 2.

### See-through

- **Alpha 0.35** while `FlightSight.InTheWay(...)` is true for a thing, otherwise 1.

### Bumping

- **The obstacle:** each visible standing thing is `FlightObstacle(base.X, base.Y, width / 2, height)`.
- **When it blocks:** altitude − 24 < Height.
- **The airship's radius** is 24 (`FlightModel.Half`).
- **What happens:** the tick's move is refused whole when its new position is within Radius + 24 of a blocking
  obstacle and closer to it than before. Turning and climbing in that tick still apply.

### Running things

- **Every visible Godot window** gets `--position 3200,360`, before any `--` arguments.
- **Never run Godot in the main folder** `D:\dev\saganrpg`, only in this worktree. Its editor state makes headless
  runs re-save `World/PlayerController.cs`.
- **Godot:** `GODOT=D:/dev/Godot_v4.8-stable_mono_win64/Godot_v4.8-stable_mono_win64_console.exe`
- **Build:** `dotnet build Saganrpg.csproj` (0 warnings).
- **Tests:** `dotnet test tests`.
- **The 9 scenes,** each run as `$GODOT --headless --path . res://tools/<Name>.tscn`, must print `VERIFY OK`:
  VerifyData, ImportSmoke, WalkSmoke, UiSmoke, CombatSmoke, FlightSmoke, DebugSmoke, ShutdownSmoke, ShipSmoke.
  Known noise: CombatSmoke's 4 expected ERRORs, UiSmoke's bad-data warning, and the occasional music-stream leak pair
  at exit.
- **Git:**
  - Use `git -c safe.directory='*'` and stage by path. Never use bare `git stash`.
  - Never stage `export_presets.cfg` or `docs/art/widescreen/`.
  - Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Flying around the big tree and the ship, low, from every direction.** The airship stops at the edge and can
   always turn away and leave. It never gets stuck, jitters, or slides inside.
2. **Things close to the camera.** When you fly close past the ship or the big tree, it turns see-through and doesn't
   flicker. When the camera trails through a thing's spot, nothing fills the screen for more than a moment.
3. **Moving the ship, then flying.** Power the ship and send it to the moon, then fly: no ship stands on the overworld,
   and the cached ground has no hole where it was. Bring it back: it stands again.
4. **Flipping the look many times mid-flight.** The pivot and shadow counts stay the same as a fresh build of that
   look. No duplicate shadows, no leftover nodes.
5. **Layered tiles in one picture.** The castle's two tiles, and the big tree's layers, show in map layer order with
   no shimmer as the camera turns.

---

### Task 1: The rules in Core

**Files:**
- Create: `Core/World/TallTiles.cs`
- Create: `Core/World/FlightObstacle.cs`
- Create: `Core/World/FlightSight.cs`
- Create: `Core/World/FlightLook.cs`
- Modify: `Core/World/FlightModel.cs`
- Test: `tests/TallTilesTests.cs`
- Test: `tests/FlightModelTests.cs` (add cases)
- Test: `tests/FlightSightTests.cs`

**Interfaces:**
- **Consumes:** nothing new.
- **Produces:**
  - `public readonly record struct TileEntry(int CellX, int CellY, int Layer, int AtlasX, int AtlasY)`
  - `public sealed class TallGroup`, with:
    - `IReadOnlyList<TileEntry> Tiles`, sorted by Layer, then CellY, then CellX;
    - `int MinCellX, MinCellY, MaxCellX, MaxCellY`;
    - `float BaseCentreX(int tile)`, `int BaseY(int tile)`, `int Width(int tile)` and `int Height(int tile)`.
  - `public static class TallTiles`, with:
    - `IReadOnlyList<TallGroup> Group(IEnumerable<TileEntry> tall)`, ordered by BaseY, then MinCellX;
    - `(int AtlasX, int AtlasY)? MostCommon(IEnumerable<(int AtlasX, int AtlasY)> tiles)`. Ties go to the first seen;
      empty gives null.
  - `public readonly record struct FlightObstacle(float X, float Y, float Radius, float Height)`, with
    `bool ReachesAirship(float altitude)`, which is altitude − FlightModel.Half < Height.
  - `public static class FlightSight`, with
    `bool InTheWay(float camX, float camY, float shipX, float shipY, float altitude, FlightObstacle o)`. It is true
    when `o.ReachesAirship(altitude)` and the circle (o.X, o.Y, o.Radius) comes within its radius of the ground segment
    from the camera to the airship.
  - `public enum FlightLook { FaceYou, Crossed }`
  - `FlightModel`:
    - the constructor gains optional `float heading = 0, float altitude = MinAltitude`, with the altitude clamped;
    - `Tick` gains an optional last parameter `IReadOnlyList<FlightObstacle>? obstacles = null`.

- [ ] **Step 1: Write the failing tests.**

  `tests/TallTilesTests.cs`:
  - `BigTreeBlockIsOneGroup`:
    - Input: 29 tall entries over cells (18..22, 1..6) with atlas (6+dx, 23+dy). Cell (20,6) is left out. The bottom
      row is on layer 1 and the rest on layer 3.
    - Assert one group: Min (18,1), Max (22,6), `BaseY(48)==336`, `Width(48)==240`, `Height(48)==288` and
      `BaseCentreX(48)==984`.
  - `RowOfSameTileIsSeparateTrees`: cells (5..11, 1) are all atlas (2,0). Assert 7 groups, each 48×48 with
    `BaseY==96`. The first `BaseCentreX==264`.
  - `CastleAcrossLayersIsOneGroup`: (9,2) on layer 3 is atlas (16,0), and (9,3) on layer 2 is atlas (16,1). Assert one
    group: `Height==96`, `BaseY==192`, `BaseCentreX==456`.
  - `SameCellTwoLayersIsOneGroup`: (4,4) on layer 1 is atlas (0,0), and (4,4) on layer 2 is atlas (9,9). Assert one
    group.
  - `OutOfArrangementNeighboursSplit`: (0,0) is atlas (6,23) and (1,0) is atlas (3,3). Assert 2 groups.
  - `MostCommonTakesTheMajority`: five (1,0) and two (2,0) give (1,0). Empty gives null.

  `tests/FlightModelTests.cs` additions. The model is at (500,600) on a 2400 map, and the obstacle is
  `new FlightObstacle(500, 400, 100, 432)`:
  - `TallObstacleStopsTheMove`: 20 forward ticks with the obstacle. Assert Y == 530, because the 8th tick would reach a
    distance of 120 < 124.
  - `LowObstacleIsFlownOver`: the same with Height 48. After 20 forward ticks Y == 400.
  - `BlockingUsesTheAirshipBottom`: Height 290.
    - Constructed at altitude 310: blocked, Y stays 530 after 20 ticks.
    - Constructed at altitude 320: not blocked, Y == 400.
  - `BlockedTickStillTurnsAndClimbs`: after Y reaches 530, a tick with forward, right and up. Assert X and Y are
    unchanged, Heading == TurnRate and Altitude == 110.
  - `StartingInsideCanFlyOut`: the model is at (500,450), inside the obstacle. Back moves it: Y == 460. Forward is
    refused: Y stays 460.
  - `ConstructorTakesHeadingAndAltitude`: `new FlightModel(500,500,2400,2400, MathF.PI/2, 250)` has Heading π/2 and
    Altitude 250. Altitude 999 is clamped to 400.

  `tests/FlightSightTests.cs`. The camera is at (500,800), the airship at (500,500) and the altitude 100:
  - `TallThingBetweenIsInTheWay`: an obstacle at (500,650), r 50, h 288 gives true.
  - `ThingToTheSideIsNot`: the same at (600,650) gives false.
  - `ThingBeyondTheAirshipIsNot`: the same at (500,300) gives false.
  - `LowThingIsNot`: (500,650), r 50, h 48 gives false.

- [ ] **Step 2: Run the tests and watch them fail.**

  Run: `dotnet test tests`
  Expected: build errors or FAILs for the new names only.

- [ ] **Step 3: Implement.**
  - `TallTiles.Group` uses union-find over entries: the same cell, and right or down neighbours matching the atlas
    offset.
  - `FlightModel.Tick`'s order becomes: turn, climb, then move. The move is checked against the obstacles that
    `ReachesAirship(Altitude)` with the new altitude. Refuse it only if the new distance < Radius + Half and the new
    distance < the old distance.
  - Existing behaviour with no obstacles is unchanged.

- [ ] **Step 4: Run the tests and see them pass.**

  Run: `dotnet test tests`
  Expected: all pass, 157 (141 + 16).

- [ ] **Step 5: Commit.**

  ```bash
  git -c safe.directory='*' add Core/World/TallTiles.cs Core/World/FlightObstacle.cs Core/World/FlightSight.cs Core/World/FlightLook.cs Core/World/FlightModel.cs tests/TallTilesTests.cs tests/FlightModelTests.cs tests/FlightSightTests.cs
  git -c safe.directory='*' commit -m "Mode 7 height: tall-tile grouping, obstacles, sight rules"
  ```

  Add any `.uid` files Godot creates for the new `.cs` files in the commit of the task that first runs Godot (Task 2).

---

### Task 2: Tall tiles stand up

**Files:**
- Modify: `maps/tileset_48grid.tres` (the `tall` layer and marks)
- Modify: `maps/mode7.tscn` (the trunk cell)
- Create: `World/TallTileScan.cs`
- Create: `World/StandingThings.cs`
- Modify: `World/FlightScreen.cs`
- Test: `tools/FlightSmoke.cs` (add cases)

**Interfaces:**
- **Consumes:** `TallTiles`, `TileEntry`, `TallGroup` and `FlightLook` (Task 1).
- **Produces:**
  - `public static class TallTileScan`, with:
    - `List<TileEntry> Entries(GameMap map)`: the tall cells of source 1, with Layer = the TileMapLayer child index;
    - `void LiftFromGround(GameMap map)`: erases tall cells and fills bare ones per Global Constraints.
  - `public partial class StandingThings : Node3D`, with:
    - `static StandingThings Create(GameMap map, FlightLook look)`;
    - `IReadOnlyList<StandingThing> Things`;
    - `void Sync(Vector3 camera, float shipX, float shipY, float altitude)`.
  - `public sealed class StandingThing`, with:
    - `string Label` ("tiles x,y" at the min cell, or the actor's node name);
    - `Node2D? Source` (null for tile groups);
    - `Vector2 Base`, `float Width`, `float Height`;
    - `List<Node3D> Pivots`;
    - `Sprite3D? Shadow`;
    - `bool SeeThrough`.
  - `FlightScreen.Standing` (the `StandingThings` node).

- [ ] **Step 1: Write the failing FlightSmoke cases.**

  Take off from mode7 with the existing `TakeOff` helper.
  - `TallTilesAreMarked`: source 1's `GetTileData(atlas,0).GetCustomData("tall").AsBool()` is true for every marked
    tile, and false for (1,0) grass and (14,0) water.
  - `TrunkTileIsPlaced`: mode7's "above ground" layer has `GetCellAtlasCoords((20,6)) == (8,28)`.
  - `TallTilesStandUp`: `flight.Standing.Things.Where(t => t.Source == null)`:
    - count == 16;
    - one thing with Base (984,336), Width 240 and Height 288;
    - one with Base (456,192), Height 96;
    - one with Base (264,96), Height 48;
    - each has 1 pivot at Y 0 and a Shadow.
  - `GroundHasNoTallTiles`: on a fresh `GD.Load<PackedScene>("res://maps/mode7.tscn").Instantiate<GameMap>()`, run
    `LiftFromGround`.
    - No layer has a tall cell.
    - The Floor layer has (1,0) at cells (9,2), (9,3), (5,1) and (20,3).
    - Cell (3,3) still has water (14,0) on "collidable layer", and Floor has no cell there.
  - `ThingsFaceTheCamera`: after one tick, every tile-group pivot's `Rotation.Y` equals
    `Mathf.Atan2(cam.X - base.X, cam.Z - base.Y)` within 1e-3.

- [ ] **Step 2: Run FlightSmoke and watch the new cases fail.**

  Run: `$GODOT --headless --path . res://tools/FlightSmoke.tscn`
  Expected: FAIL lines for the five new names, then VERIFY FAILED.

- [ ] **Step 3: Add the tileset layer and marks, and the trunk cell.**

  Edit the text. The tile lines go under source 1's `TileSetAtlasSource` as `X:Y/0/custom_data_0 = true`, right after
  that tile's `X:Y/0 = 0`.

- [ ] **Step 4: Implement `TallTileScan` and `StandingThings` (tile groups only).**
  - **One pivot per group,** at (Base.X, 0, Base.Y), holding one `Sprite3D` per tile:
    - the tileset texture, `RegionEnabled`, the atlas region, `PixelSize` 1, nearest filter;
    - `AlphaCut` Discard, `Billboard` disabled;
    - its local position is (cell centre x − Base.X, (MaxCellY − cellY) × 48 + 24, layer × 0.05), so later layers sit
      just in front.
  - **The shadow:** a flat `Sprite3D` (`Axis` Y) of a soft oval texture made once in code, 0.9 × Width wide, at height
    0.3.
  - **`Sync`** sets the pivots' rotation per look A.
  - **`FlightScreen`:**
    - `RenderGroundUnsafe` calls `TallTileScan.LiftFromGround(copy)` before capture;
    - `BuildView` adds `Standing = StandingThings.Create(_map, FlightLook.FaceYou)` to the viewport;
    - `Refresh` calls `Standing.Sync(Camera.Position, Model.X, Model.Y, Model.Altitude)` after placing the camera.

- [ ] **Step 5: Run the checks.**

  Run, in order:
  - `dotnet build Saganrpg.csproj`;
  - `$GODOT --headless --path . --import`;
  - the 9 scenes;
  - `dotnet test tests`.

  Expected: 0 warnings, every scene VERIFY OK, all tests pass.

- [ ] **Step 6: Commit.**

  Stage these by path:
  - `maps/tileset_48grid.tres` and `maps/mode7.tscn`;
  - `World/TallTileScan.cs` and `World/StandingThings.cs`, plus their `.uid` files;
  - `World/FlightScreen.cs` and `tools/FlightSmoke.cs`;
  - the Task 1 `.uid` files.

  Commit message: "Mode 7 height: tall tiles stand up".

---

### Task 3: Map objects stand up and follow the live map

**Files:**
- Modify: `World/Objects/MapObject.cs`
- Modify: `World/Objects/FloorDisplay.cs`
- Modify: `World/Objects/ShipObject.cs`
- Modify: `World/StandingThings.cs`
- Test: `tools/FlightSmoke.cs` (add cases)

**Interfaces:**
- **Consumes:** `StandingThings` and `StandingThing` (Task 2).
- **Produces:** on `MapObject`, `public virtual bool LiesFlat => false;`, `public virtual bool HasOwnShadow => false;`
  and `public virtual bool Crosses => false;`.
  - `FloorDisplay` overrides `LiesFlat` true.
  - `ShipObject` overrides `HasOwnShadow` and `Crosses` true.

- [ ] **Step 1: Write the failing FlightSmoke cases.**
  - `ShipStandsWhenParkedHere`:
    - With `ShipAt = Overworld`, one thing has Source a `ShipObject`, Base (1128,912), Width 336, Height 432 and
      Shadow null.
    - With `ShipAt = Moon`, there is none.
  - `PeopleAndChestsStand`, each with a Shadow:
    - Joshua at Base (648,96), Height 48;
    - the townsman at (747,515);
    - boxes at (360,192), (360,288) and (216,288).
  - `MarkersAndPartyDontStand`: no thing's Source is a `Portal`, `PlayerStart`, `NpcSpawn`, `AirshipObject` or one of
    `Game.PartyActors`.
  - `OpenedChestShowsOpen`: call `SetOpened()` on box "Box" mid-flight, then tick once. Its sprite region equals
    `UiGraphics.Tile48(BoxObject.OpenTile)`'s region.
  - `MovedThingFollows`: move the townsman node +96 in x mid-flight, then tick once. Its pivot X has grown by 96.
  - `HiddenThingHides`: set Joshua's `Visible = false`, then tick once. His pivots and shadow are hidden.
  - `FlatObjectsStayFlat`: `ChangeMap("ship")`, then `StandingThings.Create(_game.CurrentMap!, FlightLook.FaceYou)`.
    No thing's Source is a `FloorDisplay`, and the `ConsoleObject` has one. Free the node after.

- [ ] **Step 2: Run FlightSmoke and watch the new cases fail.**

  Run: `$GODOT --headless --path . res://tools/FlightSmoke.tscn`
  Expected: FAIL lines for the seven new names.

- [ ] **Step 3: Implement.**
  - **`StandingThings.Create`** adds one thing per standing actor, per Global Constraints. The picture is the sprite's
    current texture:
    - an `AtlasTexture` becomes its atlas plus `RegionEnabled` and its region;
    - a Sprite2D's own region is used;
    - an AnimatedSprite2D's texture is `SpriteFrames.GetFrameTexture(Animation, Frame)`;
    - FlipH is carried over.
  - **The drawn rect on the map** is the actor's position, plus the sprite's position, plus (centered ? −size/2 : 0),
    plus the sprite's offset.
  - **`Sync`**, for things with a Source, re-reads the picture and the rect. It hides the pivots and the shadow when
    the actor is freed or not visible.

- [ ] **Step 4: Run the checks.**

  Run: the build, the 9 scenes and `dotnet test tests`.
  Expected: 0 warnings, all VERIFY OK, all pass.

- [ ] **Step 5: Commit.**

  Stage the files above by path. Commit message: "Mode 7 height: map objects stand up and follow the map".

---

### Task 4: Bumping and seeing the airship

**Files:**
- Modify: `World/StandingThings.cs`
- Modify: `World/FlightScreen.cs`
- Test: `tools/FlightSmoke.cs` (add cases)

**Interfaces:**
- **Consumes:** `FlightObstacle`, `FlightSight` and `FlightModel.Tick(..., obstacles)` (Task 1). `StandingThings`
  (Tasks 2 and 3).
- **Produces:**
  - `StandingThings.Obstacles()`, which returns a `List<FlightObstacle>` of the visible things;
  - `public const float SeeThroughAlpha = 0.35f` on `StandingThings`;
  - `FlightScreen.TestPlace(float x, float y, float heading, float altitude)`, an overload whose old form calls it with
    0 and `MinAltitude`.

- [ ] **Step 1: Write the failing FlightSmoke cases.** Use `ShipAt = Overworld`.
  - `ShipBlocksTheAirship`: `TestPlace(1128,1200)`, then 60 forward ticks.
    - Assert the airship moved (Y < 1200).
    - Assert its distance from (1128,912) is ≥ 182.
  - `BigTreeBlocksLowNotHigh`:
    - `TestPlace(984,700)` with 60 forward ticks: the distance from (984,336) stays ≥ 134.
    - `TestPlace(984,700,0,400)` with 60 forward ticks: Y < 336.
  - `TakeoffInsideCanLeave`: `TestPlace(1128,950)`.
    - One back tick: Y grows.
    - One forward tick from there: Y is unchanged.
  - `ThingInTheWayTurnsSeeThrough`:
    - `TestPlace(984,150)` at heading 0: the big tree's `SeeThrough` is true and its sprites' `Modulate.A` is 0.35.
    - `TestPlace(1800,1800)`: false, and 1.

- [ ] **Step 2: Run FlightSmoke and watch the new cases fail.**

  Run: `$GODOT --headless --path . res://tools/FlightSmoke.tscn`
  Expected: FAIL lines for the four new names.

- [ ] **Step 3: Implement.**
  - `FlightScreen.Step` passes `Standing.Obstacles()` to `Model.Tick`.
  - In `Sync`, a thing that is in the way gets alpha 0.35, with its sprites' `AlphaCut` disabled so they blend.
  - Otherwise alpha is 1 and `AlphaCut` is Discard.

- [ ] **Step 4: Run the checks.**

  Run: the build, the 9 scenes and `dotnet test tests`.
  Expected: all green.

- [ ] **Step 5: Commit.**

  Message: "Mode 7 height: bumping, and see-through when in the way".

---

### Task 5: Look C, the switch, shots and a build

**Files:**
- Modify: `World/Game.cs` (`FlightLook`)
- Modify: `project.godot` (the `flight_look` action)
- Modify: `World/StandingThings.cs` (`SetLook`, crossed pivots)
- Modify: `World/FlightScreen.cs` (L key, `ToggleLook`)
- Modify: `Ui/DebugScreen.cs` (item 1)
- Test: `tools/FlightSmoke.cs` (add cases)
- Test: `tools/DebugSmoke.cs` (index updates, and a new case)
- Test: `tools/UiShots.cs` (6 shots)

**Interfaces:**
- **Consumes:** everything above.
- **Produces:**
  - `Game.FlightLook`;
  - `StandingThings.SetLook(FlightLook look)`;
  - `FlightScreen.ToggleLook()`;
  - `DebugScreen.FlightLookLabel(FlightLook)`.

- [ ] **Step 1: Write the failing cases.**

  FlightSmoke:
  - `CrossedLookCrossesTreesAndShip`: with `DebugKeys.ForceDebugBuild = true` and `Game.FlightLook = Crossed`, take
    off with `ShipAt = Overworld`.
    - The big tree and the ship each have 3 pivots, at rotation.y 0, π/3 and 2π/3, unchanged after 10 turning ticks.
    - Joshua and the boxes have 1 pivot, facing the camera.
    - Every thing has at most one shadow.
  - `ToggleLookFlipsAndRebuilds`: `ToggleLook()` twice.
    - `Game.FlightLook` goes Crossed, then FaceYou.
    - The pivot counts match a fresh build of each look: the tile groups and the ship have 3 in Crossed and 1 in
      FaceYou.
    - The number of `Sprite3D` under `Standing` is the same after the two toggles as before.
  - `ReleaseBuildAlwaysFacesYou`: with `ForceDebugBuild = false` and `FlightLook = Crossed`, the big tree has 1 pivot,
    and `ToggleLook()` changes nothing. Reset `ForceDebugBuild` to null after.

  DebugSmoke:
  - `FlightLookLine`: maps item 1 reads `"Flight look: face you"`. Choosing it flips `Game.FlightLook` and the label
    reads `"Flight look: crossed"`. After `NewGame()` it is still Crossed. Set it back to FaceYou at the end.
  - Update the existing "Fight..." index from 1 to 2.

- [ ] **Step 2: Run FlightSmoke and DebugSmoke and watch the new cases fail.**

  Run: `$GODOT --headless --path . res://tools/FlightSmoke.tscn`, then the same for DebugSmoke.
  Expected: FAIL lines for the new names.

- [ ] **Step 3: Implement.**
  - Add the `flight_look` action to `project.godot`, in the same format as the other actions.
  - `FlightScreen._PhysicsProcess`, while flying, in debug builds: on `Input.IsActionJustPressed("flight_look")`,
    call `ToggleLook()`.
  - `ToggleLook()` flips `Game.FlightLook` and calls `Standing.SetLook`.
  - `BuildView` uses `DebugKeys.DebugBuild ? Game.FlightLook : FlightLook.FaceYou`.
  - `DebugScreen`:
    - item 1 is the switch, which updates its own label;
    - `BackToMaps` selects 2.

- [ ] **Step 4: Add the shots to UiShots.**

  Take off from mode7 with `ShipAt = Overworld`. Save these:

  | Shot | Position | Heading | Altitude |
  |---|---|---|---|
  | `flight-a-1.png` | (1130,1250) | −0.12 | 200 |
  | `flight-a-2.png` | (1750,640) | −π/2 | 150 |
  | `flight-a-3.png` | (640,760) | −0.22 | 100 |

  Then flip the look and save `flight-c-1..3.png` from the same three spots. Put the look back to FaceYou afterwards.

- [ ] **Step 5: Run everything.**
  - The build, the import, the 9 scenes and the tests.
  - `$GODOT --position 3200,360 --path . res://tools/UiShots.tscn -- --out <scratch dir>`, which must print
    VERIFY OK.
  - Read the six flight shots and compare them with the approved mock-up sheet,
    `C:/Users/hobot/AppData/Local/Temp/claude/s/349974824849/scratchpad/m7/mode7_ideas.png`. Things should stand where
    the mock-ups show them, at the same sizes, with no black holes in the ground.

- [ ] **Step 6: Commit,** with the message "Mode 7 height: crossed look behind L, debug switch, shots".

- [ ] **Step 7: Export the debug build and smoke-run it.**
  1. Check nothing is running: `tasklist //FI "IMAGENAME eq Saganrpg.exe"`. If it is running, skip the export and
     say so.
  2. `cp D:/dev/saganrpg/export_presets.cfg .`
  3. `B=/d/dev/saganrpg/build/windows; rm -rf "${B:?}"; mkdir -p $B`
  4. `$GODOT --headless --path . --export-debug "Windows" D:/dev/saganrpg/build/windows/Saganrpg.exe`
  5. `rm export_presets.cfg`
  6. `(cd $B && timeout 60 ./Saganrpg.exe --position 3200,360 --quit-after 300 --log-file <scratch>/run.log)`

  Expected: exit 0, and 0 ERROR lines in the log.
