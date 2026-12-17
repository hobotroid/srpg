# Widescreen and full-resolution drawing: design

## Why
The game is fixed at 640×480. Today it draws every frame at that size and blows it up by a whole number (2×, 3×), with black bars all round. On a 1920×1080 monitor that's a 1280×960 picture in a black frame. On a 1366×768 laptop it can't reach 2×, so you get a small box. Text, menu boxes and the Mode 7 flight view all look chunky. The user wants the game to fill any screen shape, widescreen included, and look clean on a modern monitor.

## Goals
- The game fills a window or screen of any size and shape. On 16:9 it shows more of the world sideways.
- It always shows 480 art pixels top to bottom, as in 2012, so pixel art keeps the same size relative to the screen height on every monitor.
- Drawing happens at the window's real resolution: pixel art stays blocky and crisp, while text, menu boxes and the Mode 7 view are sharp.
- 4:3 looks like today, except sharper.

## Non-goals
- New or higher-resolution art.
- A settings menu for resolution. The window is simply resizable, and F still toggles fullscreen.
- Portrait or very tall windows. They should still work (see Design), but nobody will tune for them.

## Anti-goals
- **The art changes size depending on the monitor** (a 4K screen showing a quarter of the overworld at once). That's approach 2, which was rejected.
- **Stretched or squashed art,** or a blurry, smoothed-out look on the pixel art.
- **4:3 gets worse.** At 640×480 the game must look and behave exactly as now, and every existing check scene must pass unchanged.
- **Menus or dialogs stretched across a wide screen** so they're hard to read.

## Approaches
1. **Fixed height, wider view.** *Chosen by the user.* The base size stays 640×480, and Godot's "expand" aspect makes the logical view wider (or taller) to match the window: 853×480 on 16:9, about 1120×480 on 21:9. The game draws at full resolution through Godot's `canvas_items` stretch mode.
2. **Fixed pixel size, the view grows with the screen.** Each art pixel is a whole number of screen pixels, so bigger monitors see more world. Rejected: how much you see depends on the monitor, and every layout has to work at any size.
3. **One fixed 16:9 size (854×480), with bars on every other shape.** Rejected: it's the opposite of "any resolution".

## Design

### Rendering (project settings)
- **Base size:** stays 640×480. Stretch mode becomes `canvas_items`, aspect `expand`, and scale mode `fractional`, so the picture fills the window instead of stopping at a whole-number factor.
- **Pixel art:** texture filtering stays nearest, so the art stays crisp.
  - At a scale that isn't a whole number (1080/480 = 2.25×), some art pixels are one screen pixel wider than others. That's accepted: it's the cost of filling the screen.
  - Snap 2D transforms to pixels, so scrolling doesn't shimmer.
- **Window:** opens at 1280×720 and can be resized. F toggles fullscreen, as now.
- **The logical view size** (640×480 at 4:3, 853×480 at 16:9, and so on) is read from the viewport wherever code needs it. It's no longer hard-coded as 640×480. It changes whenever the window is resized, and everything follows: the camera, the screens and the flight view.

### Map and camera
- The camera follows the leader across the full logical view width. On 16:9 you see about a third more of the map sideways.
- **Small maps are handled per axis:**
  - if a map is narrower than the view, it's centred horizontally with black on both sides;
  - if it's shorter than the view, it's centred vertically;
  - on an axis where the map is bigger, the camera follows the leader and stops at the map edge, as now.
- This replaces the 2012 rule "scroll only if the map is bigger than the view in both directions" (my call). At 640×480 it gives the same result for every map except the castle (480×480), which moves from the top-left corner to the centre.
- The debug free camera (numpad) is clamped to the same view.

### Menus and dialogs
- Dialogs, the P menu, the character, equipment and shop screens, and the debug overlay keep their 2012 layout. They sit in a 640×480 frame centred in the view, over the visible map. On 16:9 there's map on both sides of them.

### Fights
The fight screen uses the full width:
- **Background:** the 640×480 background is scaled to cover the view, keeping its proportions and cropping top and bottom as needed, and centred.
- **Enemies** keep their distance from the left edge of the view, and **the party** keeps its distance from the right edge.
- **The party panel and its popups** (actions, Science, Things, targets) stay at their 2012 size and are centred horizontally at the bottom.
- **The debug menu** is centred at the top.

### Game over
The black fill covers the whole view, and the box is centred.

### Mode 7 flight
- The 3D view renders at the window's full resolution, so the flight view is sharp. It uses the logical view's shape: wider on widescreen.
- The vertical field of view stays 60°, so a wider screen shows more sideways and the horizon and shadow stay where they were vertically.
- The sky fills the whole view.

### Checks
- **4:3:** all existing headless check scenes keep running at 640×480 and must pass unchanged. This is the proof that 4:3 didn't change.
- **Widescreen checks:** new cases set the view to 16:9 (853×480) and check:
  - the camera shows the wider area and stops at the map edges;
  - small maps are centred;
  - the fight layout follows the rules above;
  - menus are centred;
  - the flight view and sky fill the view;
  - a window resize while each screen is open re-lays it out.
- **The camera unit test** `SmallMap_NeverScrolls` (in `tests/CameraMathTests.cs`) is rewritten for the per-axis rule (my call). No real map has that shape, and only the castle changes at 640×480.
- **Screenshots:** UiShots adds 16:9 versions of the map, a dialog, a fight and flight, plus one in a 21:9 shape. Someone looks at them.

## Left to the builder
- How the view size reaches each screen: a signal on resize, re-layout on open, or anchors, whichever is cleanest.
- The exact project-setting names.
- How the checks set a 16:9 view while headless.
