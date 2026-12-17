# Widescreen Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The game fills a window of any size and shape.
- It draws at full resolution, always shows 480 art pixels top to bottom, and is wider on widescreen.
- At 640×480 it looks and behaves exactly as now.

**Architecture:**
- **Rendering:** Godot's `canvas_items` stretch with `expand` aspect over a 640×480 base. The logical view becomes 853⅓×480 on 16:9.
- **View size:** `Game.ViewSize` (the root viewport's visible rect) and a `Game.ViewSizeChanged` event carry the view size.
  - The camera uses it through `CameraMath.Scroll`.
  - `Screen` lays every screen out from it, on open and on every change.
- **Menus:** they keep a centred 640×480 frame.
- **Full-view screens:** combat, game over and flight override `FullView` and lay themselves out.
- **Headless runs:** forced to 640×480, so every existing check runs at 4:3 unchanged.

**Tech Stack:** Godot 4.8 .NET, C# (net10.0), xUnit.

**Spec:** `docs/superpowers/specs/2026-12-17-widescreen-design.md`

## Global Constraints
- **Base size:** 640×480 (`viewport_width/height` unchanged). Project settings:
  - `window/stretch/mode="canvas_items"`, `window/stretch/aspect="expand"`, `window/stretch/scale_mode="fractional"`;
  - `window/size/window_width_override=1280`, `window/size/window_height_override=720`;
  - `rendering/2d/snap/snap_2d_transforms_to_pixel=true`.

  Texture filtering stays nearest (it already is).
- **4:3 unchanged:**
  - At a 640×480 view every existing check scene passes with no edit to its existing assertions. The only exception is the xUnit `SmallMap_NeverScrolls`, rewritten in Task 1.
  - Headless runs start with a 64×64 window, which `expand` turns into a 640×640 view. So `Game._Ready` sets `GetTree().Root.Size = new Vector2I(640, 480)` when `DisplayServer.GetName() == "headless"`.
- **Measured facts** (Godot 4.8, headless, `canvas_items` + `expand`):
  - setting `GetTree().Root.Size = new Vector2I(1920, 1080)` makes `GetVisibleRect().Size` = (853.33, 480), and 2560×1080 makes it (1137.8, 480);
  - the change is synchronous, and `Root.SizeChanged` fires during the assignment.

  Checks set widescreen this way: 16:9 = Root.Size (1920, 1080), 21:9 = (2560, 1080). They always restore (640, 480) afterwards.
- **Pixel-aligned layout:** frame offsets use `Mathf.Floor`.
- **Commands:**
  - build: `dotnet build Saganrpg.csproj` with 0 warnings;
  - unit tests: `dotnet test tests`;
  - headless scenes: `$GODOT --headless --path . res://tools/<Name>.tscn` must print `VERIFY OK` and exit 0. That's VerifyData, ImportSmoke, WalkSmoke, UiSmoke, CombatSmoke, FlightSmoke, DebugSmoke and ShutdownSmoke;
  - UiShots runs windowed: `$GODOT --path . res://tools/UiShots.tscn -- --out <dir>`;
  - `$GODOT` = `D:/dev/Godot_v4.8-stable_mono_win64/Godot_v4.8-stable_mono_win64_console.exe`;
  - git needs `-c safe.directory=*`.
- **Event safety:** a C# event subscription from a node is removed in that node's `_ExitTree`. Overrides of `_ExitTree` call `base._ExitTree()`.

## Review Focus
1. **Resizing while a screen is open:** a dialog, a menu, a fight in the middle of a turn's animation, or flight. Each re-lays itself out at once, and a fight's animations aren't thrown off. Owner: Tasks 3–5, each with a "resize while open" case.
2. **Windows taller than 4:3** (for example 640×640, which is what headless gives before the fix). The view becomes taller than 480 and everything centres vertically. Nothing breaks, though nobody tunes for it. Owner: Task 3, with a 640×640 case.
3. **Fullscreen toggle (F):** it is just a window resize, so the same path. No separate code. A review point only.
4. **The debug free camera at widescreen and on small maps:** it clamps to the real view, and doesn't pan on an axis where the map is centred. Owner: Task 2.
5. **A map narrower than the view on one axis only:** dungeon (960×720) at 21:9 (1137 wide) is centred sideways and scrolls up and down. Owner: Tasks 1 and 2.

---

### Task 1: Camera rule per axis

**Files:** Modify `Core/World/CameraMath.cs`, `tests/CameraMathTests.cs`.

**Interfaces:** `CameraMath.Scroll(int focusX, int focusY, int mapW, int mapH, int viewW = 640, int viewH = 480)`. The signature is unchanged; the result is the camera offset (the view's top-left in map pixels).
- On an axis where the map is no bigger than the view, the offset is `-((view - map) / 2)` (C# integer division): the map is centred.
- Otherwise the offset is `Clamp(focus - view / 2, 0, map - view)`.

- [ ] **Step 1: Tests.** Keep `Centres`, `ClampsLow` and `ClampsHigh`. Replace `SmallMap_NeverScrolls` with:
  - `NarrowOnOneAxis`: `Scroll(900, 300, 960, 400)` == (320, −40)
  - `CastleCentred`: `Scroll(240, 240, 480, 480)` == (−80, 0)
  - `WideView`: `Scroll(1000, 1000, 1920, 2400, 853, 480)` == (574, 760)
  - `DungeonAtUltrawide`: `Scroll(480, 360, 960, 720, 1137, 480)` == (−88, 120)
- [ ] **Step 2:** Run `dotnet test tests --filter CameraMathTests`. Expected: the 4 new tests FAIL.
- [ ] **Step 3:** Implement the rule. Update the doc comment: it replaces master's rule of scrolling only when the map is bigger than the view on both axes.
- [ ] **Step 4:** Run `dotnet test tests`. Expected: all pass.
- [ ] **Step 5:** Commit: `Camera: centre a map on any axis where it's smaller than the view`.

### Task 2: View size, project settings and the map camera

**Files:**
- Modify: `project.godot`, `World/Game.cs`, `World/PlayerController.cs`, `tools/WalkSmoke.cs`.

**Interfaces:**
- `Game.BaseView`: `public static readonly Vector2I BaseView = new(640, 480)`.
- `Game.ViewSize`: `public Vector2 ViewSize`, the root viewport's `GetVisibleRect().Size` (exact floats). It is updated from `GetViewport().SizeChanged`, which `Game` subscribes to in `_Ready`.
- `Game.ViewSizeChanged`: `public event Action<Vector2>? ViewSizeChanged`, raised after `ViewSize` changes.
- `PlayerController`:
  - camera following uses `CameraMath.Scroll(..., viewW: Mathf.CeilToInt(ViewSize.X), viewH: Mathf.CeilToInt(ViewSize.Y))`;
  - it re-runs `UpdateCamera` on `ViewSizeChanged`, unless `CameraFree`, in which case it re-clamps the pan;
  - `PanCamera` clamps to `[0, map − view]` on axes where the map is bigger than the view, and stays at the centred value on the others;
  - it no longer uses `FlightScreen.ViewSize`.

- [ ] **Step 1: WalkSmoke cases.** Each sets `Root.Size` and restores (640, 480) in a `finally`.
  - `ViewIs43WhenHeadless`: `Game.ViewSize == (640, 480)`.
  - `WideCameraShowsMore`: on mode7, leader placed at map centre, 16:9. Camera offset == `CameraMath.Scroll(centre…, 2400, 2400, 854, 480)` and `ViewSize.X` ≈ 853.33.
  - `CameraStopsAtWideEdges`: leader at the far right of mode7, 16:9. Offset X == 2400 − 854.
  - `CastleCentred`: change to castle at 4:3, offset == (−80, 0). At 16:9 the X offset == −((854 − 480) / 2).
  - `DungeonCentredSidewaysAtUltrawide`: dungeon at 21:9. The X offset is negative and centred. Walk down 20 ticks and the Y offset grows.
  - `ResizeMovesCamera`: on mode7, set 16:9 with no step taken. The offset is already the 16:9 value.
  - `PanClampsToWideView`: debug pan right far past the edge at 16:9. Offset X == 2400 − 854. On castle at 16:9 a pan leaves X at the centred value.
- [ ] **Step 2:** Run WalkSmoke. Expected: the new cases FAIL.
- [ ] **Step 3:** Implement:
  - the project settings (Global Constraints);
  - `Game.BaseView`, `ViewSize` and `ViewSizeChanged`, plus the headless 640×480 line at the top of `Game._Ready`;
  - the `PlayerController` changes.
- [ ] **Step 4:** Build, run `dotnet test tests`, and run every headless scene. Expected: all VERIFY OK, with the existing cases unchanged.
- [ ] **Step 5:** Commit: `Widescreen: full-resolution canvas, view size from the window, camera follows the real view`.

### Task 3: Screens lay out from the view size

**Files:**
- Modify: `Ui/Screen.cs`, `Combat/GameOverScreen.cs`, `tools/UiSmoke.cs`, and the `_ExitTree` overrides of the `Screen` subclasses, so they call base.

**Interfaces:** in `Screen`:
- `protected virtual bool FullView => false;`
- `protected virtual void LayOut(Vector2 view) { }`
- `public Vector2 FrameOffset { get; private set; }` = `((view − BaseView) / 2).Floor()`, applied with `Mathf.Floor` per component.
- `void ApplyLayout()` runs in `_EnterTree` (before `OnOpened`) and on every `Game.ViewSizeChanged`, which `Screen` subscribes to in `_EnterTree` and removes in `_ExitTree`.
  - **Not FullView:** `Position = FrameOffset`, `Size = BaseView`. Every box keeps its 2012 rect inside that frame.
  - **FullView:** `Position = 0`, `Size = view`.
  - Then `LayOut(view)` is called.

  The constructor's full-rect anchors are replaced by top-left anchors, because the layout sets Position and Size itself.
- **`GameOverScreen`:** `FullView = true`. `LayOut` sizes the black background to `view` and puts the box at `BoxRect.Position + FrameOffset`.

- [ ] **Step 1: UiSmoke cases** (restore 640×480 after each):
  - `MenusCentredWhenWide`: at 16:9, open a dialog, then the P menu, then the character, equipment and shop screens, and the debug overlay (with `DebugKeys.ForceDebugBuild = true`). Each screen has `Position == (106, 0)`, which is floor((853.33 − 640) / 2), and `Size == (640, 480)`. Each one's first box keeps its 2012 local `Position`.
  - `ResizeRecentresOpenScreen`: open a dialog at 4:3 (Position (0, 0)), then switch to 16:9 (Position (106, 0)), then back (Position (0, 0)).
  - `TallViewCentresVertically`: Root.Size (640, 640) gives a dialog at (0, 80).
  - `GameOverFillsView`: GameOverScreen at 16:9. The background is 853.33×480 and the box is at (220 + 106, 200).
- [ ] **Step 2:** Run UiSmoke. Expected: the new cases FAIL.
- [ ] **Step 3:** Implement as specified.
- [ ] **Step 4:** Run the build and every headless scene. Expected: all VERIFY OK.
- [ ] **Step 5:** Commit: `Widescreen: menus and dialogs centred, game over fills the view`.

### Task 4: The fight screen uses the full width

**Files:** Modify `Combat/CombatScreen.cs`, `tools/CombatSmoke.cs`.

**Interfaces:** `CombatScreen` has `FullView = true`. `LayOut(view)`, with F = `FrameOffset`:
- **Background:** covers the view, keeping its proportions. Scale `k = max(view.X / 640, view.Y / 480)`, size = (640k, 480k), position = `((view − size) / 2)`.
- **Stage:** `_stage.Position = (0, F.Y)`.
- **Sides:** party views move under a new `Node2D` named `PartySide`, a child of the stage, at `Position = (Mathf.Floor(view.X) − 640, 0)`. Enemy views stay directly on the stage.
  - Views keep their 2012 local positions, so `ViewOf(c).Position` and the animations are unchanged.
- **Boxes:** every box (party, actions, science, things, targets, debug, debugstats) is at its 2012 rect `Position + F`.
- **Pointer:** placed from a new `Vector2 ScreenPosOf(Combatant c)` = stage position + side position + view `Home`.
- `SyncIndicators` runs after layout.

- [ ] **Step 1: CombatSmoke cases:**
  - `WideFightLayout`: 3 ghosts at 16:9.
    - the enemies' screen X == 50;
    - Carl's `ScreenPosOf().X` == floor(853.33) − 640 + 542;
    - the party box Position == (10 + 106, 345);
    - the background covers the view (size ≥ view on both axes and centred);
    - the pointer over ghost 0 in the targets box is at `ScreenPosOf(ghost0) − (0, 53)`.
  - `ResizeMidTurn`: Pace Manual. Plan both members, start the turn, set 16:9, then flush the turn. The turn ends normally (`!Playing && InputEnabled`), Carl's view is back at its `Home`, and the party box is at (116, 345).
  - `FightAt43Unchanged`: the existing `Layout` case already covers 4:3. Confirm it passes untouched.
- [ ] **Step 2:** Run CombatSmoke. Expected: the new cases FAIL.
- [ ] **Step 3:** Implement as specified.
- [ ] **Step 4:** Run the build and every headless scene. Expected: all VERIFY OK.
- [ ] **Step 5:** Commit: `Widescreen: fights span the full width, panel centred`.

### Task 5: Sharp, wide Mode 7, and screenshots

**Files:** Modify `World/FlightScreen.cs`, `tools/FlightSmoke.cs`, `tools/UiShots.cs`, `README.md`.

**Interfaces:** `FlightScreen` has `FullView = true`, and `FlightScreen.ViewSize` is removed. `LayOut(view)`:
- **Sky:** `Size = view`, `StretchMode = KeepAspectCovered`.
- **3D view:** the `SubViewport` named `Viewport` gets `Size = GetTree().Root.Size`, the window's real pixels.
  - It is shown by a `TextureRect` named `View` with `Size = view`, `Texture = viewport.GetTexture()`, `ExpandMode = IgnoreSize` and `StretchMode = Scale`.
  - This replaces the `SubViewportContainer`. The SubViewport stays a child of the screen, with `RenderTargetUpdateMode = Always` so it renders without a container.
- The Camera3D keeps its 60° vertical FOV, with keep-height aspect (Godot's default).

- [ ] **Step 1: FlightSmoke cases:**
  - `FlightFillsWideView`: at 16:9 the Sky and View are 853.33×480, and the Viewport is 1920×1080.
  - `ResizeWhileFlying`: take off at 4:3 (Viewport 640×480), set 16:9, and the sizes follow. Land, and the landing still works.
  - Existing cases that reference the old container node are updated only where they named it. Record that as a ruling.
- [ ] **Step 2:** Run FlightSmoke. Expected: the new cases FAIL.
- [ ] **Step 3:** Implement as specified.
- [ ] **Step 4: UiShots.**
  - At start, set Root.Size (640, 480), so every existing shot stays 4:3.
  - Add shots at Root.Size (1706, 960), which is 16:9 at 2×: `wide-map.png` (mode7), `wide-dialog.png`, `wide-combat.png` (3 ghosts, actions open) and `wide-flight.png`.
  - Add one at (2240, 960), 21:9: `ultrawide-dungeon.png`.
  - Run UiShots and look at every new image:
    - nothing stretched or squashed;
    - text and boxes sharp;
    - the flight view sharp and wide;
    - small maps centred.
- [ ] **Step 5:** README: under Controls or Running, note that the window is resizable, F toggles fullscreen, and wider screens show more of the world.
- [ ] **Step 6:** Run the build, `dotnet test tests`, every headless scene and UiShots. Expected: all OK.
- [ ] **Step 7:** Commit: `Widescreen: sharp full-width Mode 7; widescreen screenshots`.
