# Split the Tileset Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move every character's frames and both portraits out of `assets/tileset.png` into per-character files under `assets/characters/`, then trim the tileset back to 816×2352 and clear the cells only characters used. Nothing may look different in the game.

**Architecture:**
- Two Python steps rewrite the art and data.
- The frame generator `tools/art/enemy_frames.py` changes its target. It reads committed source crops and writes the seven new creatures' sheets.
- A one-off `tools/art/split_characters.py` moves the other five characters and the portraits, then trims and clears the tileset.
- A check script compares every drawn frame against the pre-split commit.
- On the C# side, `CharacterData` gains a `Portrait` texture in place of a tile index.

**Tech Stack:** Python 3 + PIL + numpy (tools/art); Godot 4.8 .NET, C# net10.0; xUnit (`tests/`); headless check scenes in `tools/`.

**Spec:** `docs/superpowers/specs/2026-12-18-split-tileset-design.md`

## Global Constraints

- Characters and their files:
  - The 12 frame files are `data/frames/<stem>.tres`:
    - carl, phillip_lasko, townsman, joshua;
    - file_ghost, tvrtle, chickitten, chickitten_purple, dogs;
    - maymum, flitch, moon_pig.
  - Each gets `assets/characters/<stem>.png`.
  - The portraits are `assets/characters/carl_portrait.png` (today tile 774, rect (432,2160,150,150)) and `assets/characters/phillip_lasko_portrait.png` (tile 778, rect (624,2160,150,150)).
- Nothing changes on screen: every frame of every animation, and both portraits, draw the same pixels as at the pre-split commit `afea3bf`. Animation names, frame order, durations, speeds, loop flags and frame canvas sizes are unchanged.
- Sheet layout:
  - Character sheets are packed left to right in rows, at most 1024 px wide, in order of first use.
  - Identical rects (same source pixels) are stored once.
  - A rect keeps its full size, including transparent margins.
  - Every AtlasTexture keeps `filter_clip = true`.
- The tileset ends 816×2352. A cell is "used" if any of these touches it:
  - a map TileMapLayer (source 1 of `maps/tileset_48grid.tres` / `tileset_24grid.tres`);
  - an AtlasTexture region over `tileset.png` in any `.tscn` or `.tres` other than `data/frames/*` and the two portraits;
  - a 48-px tile index in code or data: `UiGraphics.PointerFrames` and `BarCapTile`, `CombatScreen.PointerTile` and `SelectorTiles`, `CombatantView.HitTile` and `GhostTiles` (each 48×96), `BoxObject.ClosedTile`/`OpenTile`, `FlightScreen.AirshipRegion`/`ShadowRegion`, and every `Index` (with its `Size`) in `data/items/*.tres`.

  Used cells stay byte-identical. Unused cells that character art covered become fully transparent (0,0,0,0). All other cells are unchanged.
- New PNGs import with Godot's defaults (lossless, no mipmaps), the same as `tileset.png.import`. Commit their `.import` files.
- Commands: `GODOT=D:/dev/Godot_v4.8-stable_mono_win64/Godot_v4.8-stable_mono_win64_console.exe`.
  - Import: `$GODOT --headless --path . --import`.
  - Build: `dotnet build Saganrpg.csproj`, with 0 warnings.
  - Unit tests: `dotnet test tests`.
  - Check scene: `$GODOT --headless --path . res://tools/<Name>.tscn`, which prints `VERIFY OK` and no `FAIL`. The 8 scenes are VerifyData, ImportSmoke, WalkSmoke, UiSmoke, CombatSmoke, FlightSmoke, DebugSmoke and ShutdownSmoke.
  - Known noise: CombatSmoke's 4 expected ERRORs, UiSmoke's bad-data warning, and the intermittent music-stream leak pair at exit.

## Review Focus

1. **A cell shared by a map and a character's frame** must survive. Example: the dungeon walls (cells (0,6), (0,7), (1,7), (2,7), (4,6) and (4,7)), which old "standard" frames of maymum, file_ghost and chickitten cover. Pinned in Task 3: the check script's used-cell compare, plus the dungeon and dungeon2 render compare.
2. **Art that code picks by tile number** must still draw: the menu pointer, the combat selector, the hit "pow", the death ghosts, boxes, weapon swings and the airship and its shadow. Pinned in Task 3: the used-cell list comes from those constants, and Task 4's UiShots runs cover combat, flight and menus.
3. **A character with no portrait** (the townsman, Joshua) still gets the red placeholder, and Carl's and Phillip's portraits still show at 150×150. Pinned in Task 1.
4. **Rerunning the generator after the split** needs none of the tileset art it used to read and changes nothing. Pinned in Task 2, and again in Task 3 after the tileset is cleared.
5. **An enemy's death effect** (`CombatantView.ShowDeath` reads the frame's image) works on the new per-character textures. Pinned in Task 4: CombatSmoke's existing win cases, plus a look at `combat-win.png`.

---

### Task 1: Portraits become their own textures, and the pixel check

**Files:**
- Create: `tools/art/check_split.py`, `assets/characters/carl_portrait.png`, `assets/characters/phillip_lasko_portrait.png` (+ `.import`)
- Modify:
  - `DataTypes/CharacterData.cs`: replace `PortraitIndex` and `PortraitSize` with `[Export] public Texture2D? Portrait { get; set; }`.
  - `Ui/CharacterScreen.cs`
  - `data/characters/carl.tres`, `phillip_lasko.tres`
  - `tools/VerifyData.cs`
- Test: `tools/VerifyData.cs`, `tools/UiSmoke.cs`

**Interfaces:**
- Produces `python tools/art/check_split.py [BASE=afea3bf]`. For each `data/frames/*.tres` animation frame and each character's portrait, it renders the image the game draws: the atlas region, clipped, on the frame's canvas. It does this at BASE (the files read with `git show`) and in the working tree, and compares them. It prints `frames identical: N/N, portraits identical: 2/2` and exits non-zero on any difference. Task 3 extends it with the tileset checks.

- [ ] **Step 1:** Add the checks.
  - VerifyData `PortraitsAreTextures`:
    - Carl's and Phillip's `Portrait` is a texture of size (150,150).
    - Its pixels equal the tileset's rect at BASE. Compare with `Image` against the committed PNG.
    - Townsman and Joshua have `Portrait == null`.
  - UiSmoke: the character screen's `Portrait` node is a TextureRect of 150×150 for Carl, and a red ColorRect of 125×125 for a character without a portrait.

  Build, run them, and watch them fail. The build will fail to compile, so fail on behaviour against a stub property that returns null.
- [ ] **Step 2:** Write `check_split.py`'s portrait and frame comparison. Cut the two portrait PNGs from the tileset rects above. Switch the C# property and `CharacterScreen` to use `Portrait`, sized from the texture. Point the two character `.tres` files at the PNGs with an ext_resource. Remove `PortraitIndex` and `PortraitSize` everywhere, including the VerifyData line that checks `PortraitSize`.
- [ ] **Step 3:** Import. Run `python tools/art/check_split.py`. Expected: `frames identical: N/N` (N = every frame of every animation in the 12 frame files) and `portraits identical: 2/2`. Run VerifyData and UiSmoke. Expected: `VERIFY OK`.
- [ ] **Step 4:** Commit with the message "Portraits are their own textures".

### Task 2: The generator writes each creature's own sheet

**Files:**
- Create:
  - `tools/art/sources/<stem>.png` for tvrtle, chickitten, chickitten_purple, dogs, maymum, flitch, moon_pig. Each is the exact crop of the source still the generator reads today, at BASE.
  - `assets/characters/<stem>.png` (+ `.import`) for the same seven.
- Modify: `tools/art/enemy_frames.py`, and the seven `data/frames/<stem>.tres`.

**Interfaces:**
- The generator no longer opens `assets/tileset.png`. It reads its sources from `tools/art/sources/`.
- For each of the seven, it writes `assets/characters/<stem>.png`, packed per the Global Constraints:
  - The frames of animations it does not draw (`standard`, `dead`, and any other) come first, copied from wherever their regions point when it runs. On the first run that is the tileset; afterwards it is the creature's own sheet.
  - Then come the frames of `combat` and `attack`.
- It rewrites each `.tres` to point every AtlasTexture at the creature's sheet.
- Its old sheet-allocation code (the cell scan, `ORIGINAL_ROWS`, the reference scan) is removed.

- [ ] **Step 1:** Run `python tools/art/check_split.py` and confirm the baseline passes. Then make the change.
- [ ] **Step 2:** Run the generator twice: `python tools/art/enemy_frames.py && python tools/art/enemy_frames.py && git status --short`. Expected: the second run changes nothing. Previews in `docs/art/enemies/` are byte-identical to BASE (the frames are the same).
- [ ] **Step 3:** Run `python tools/art/check_split.py`. Expected: every frame identical. Then import and run VerifyData. Expected: `VERIFY OK`.
- [ ] **Step 4:** Commit with the message "Enemy frames live in each creature's own sheet". The tileset is not yet trimmed; its generator rows are now unused.

### Task 3: Move the other characters, and trim and clear the tileset

**Files:**
- Create: `tools/art/split_characters.py` (one-off; keep it in the repo as the record), `assets/characters/<stem>.png` (+ `.import`) for carl, phillip_lasko, townsman, joshua and file_ghost.
- Modify: those five `data/frames/<stem>.tres`, `assets/tileset.png`, `tools/art/check_split.py`, `tools/VerifyData.cs`.

**Interfaces:**
- `split_characters.py`:
  - Packs the five characters' frames into their sheets and rewrites their `.tres`.
  - Computes the used-cell set (Global Constraints) and clears every unused cell that any character frame or portrait rect at BASE covered.
  - Crops the sheet to 816×2352.
  - Running it again changes nothing.
- `check_split.py` adds three checks:
  - the tileset is 816×2352;
  - every used cell is byte-identical to BASE;
  - every cell that changed is now fully transparent, was covered by character art at BASE, and is not used.

  It prints the counts.

- [ ] **Step 1:** Add the checks.
  - Extend `check_split.py` as above.
  - Add a VerifyData case `CharactersOwnTheirSheets`:
    - every `data/frames/*.tres` AtlasTexture's atlas is `res://assets/characters/<stem>.png`;
    - no `data/frames` or `data/characters` file references `tileset.png`;
    - `tileset.png` is 816×2352.

  Run both, and watch them fail.
- [ ] **Step 2:** Write and run `split_characters.py`. Run it twice. Expected: no change on the second run.
- [ ] **Step 3:** Run `python tools/art/check_split.py`. Expected: all frames and portraits identical, and the tileset checks pass.
  - Run `python tools/art/enemy_frames.py`. Expected: `git status` shows no change. The generator works with the cleared tileset.
  - For every map, run `python tools/art/render_map.py maps/<map>.tscn` at BASE and now. Expected: identical PNGs.
- [ ] **Step 4:** Import, then run VerifyData, CombatSmoke and UiSmoke. Expected: `VERIFY OK`. Commit with the message "Characters' art leaves the tileset; tileset back to 816x2352".

### Task 4: Shots, full checks, build

**Files:** none new.

- [ ] **Step 1:** Run UiShots: `$GODOT --path . res://tools/UiShots.tscn -- --out <scratch>/shots-split`. Compare every PNG against the same run at BASE (run UiShots on a `git archive afea3bf` copy).
  - Expected: pixel-identical, or a difference you can explain.
  - Look at `character.png`, `combat.png`, `combat-win.png`, `wide-map.png`, `flight.png` and the `enemy-*` shots.
- [ ] **Step 2:** Run the full checks:
  - the build, with 0 warnings;
  - `dotnet test tests`;
  - all 8 check scenes, each printing `VERIFY OK`.
- [ ] **Step 3:** Commit any shot or tool change. Export the debug build to `D:/dev/saganrpg/build/windows`:
  - Copy `D:/dev/saganrpg/export_presets.cfg` into the worktree for the export and delete the copy afterwards.
  - Pass the absolute export path.
  - Don't stop a running `Saganrpg.exe`.
  - Smoke-run it with `--quit-after 300 --log-file`. Expected: exit 0, and a log with no errors.
