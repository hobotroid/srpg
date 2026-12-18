# Split the tileset: characters get their own sprite files

## Intent

`assets/tileset.png` mixes map tiles with character art: party members, NPCs, enemies, bosses and the two
portraits. The user wants the tileset to hold only real tiles, with each character's art in its own file. A
character can then be edited without touching the tile sheet, and the sheet can be edited as tiles.

## Goals

- One sprite sheet per character, `assets/characters/<id>.png`, for the 12 characters with frame files:
  - party: carl, phillip_lasko
  - NPCs: townsman, joshua
  - enemies: file_ghost, tvrtle, chickitten, chickitten_purple, dogs
  - bosses: maymum, flitch, moon_pig

  The file stem is the frame file's stem (`data/frames/<stem>.tres`).
- Portraits move out too: `assets/characters/<stem>_portrait.png` for Carl and Phillip, the two characters
  with one. Today each portrait is tile 774 (Carl) or 778 (Phillip), a 150×150 picture.
- The tileset goes back to its original 816×2352 size (the 49 rows from before the new enemies). In those
  rows, every cell that only character art used is cleared to fully transparent. Cells that a map, the UI or
  the code still uses stay exactly as they are.
- The frame generator (`tools/art/enemy_frames.py`) writes each creature's frames into that creature's file
  instead of the tileset. Rerunning it still changes nothing.

## Non-goals

- New art, or any change to how anything looks. Every frame and portrait shows the same pixels in the game as
  now.
- Moving other art that is picked by tile number: weapon swings, the menu pointer, the hit "pow", the
  death-ghost tiles, the box, the airship and its shadow, and the props placed on maps (plane seats and the like).
  These stay in the tileset.
- The 24-px sheet (`tileset24.png`).

## Anti-goals

- Any visible change in the game: on maps, in combat, in menus or on the character screen.
- Clearing a cell that something still draws. For example, the dungeon walls in rows 6–7 are also covered by
  old 2012 "standard" frames of Maymum, the File Ghost and the Chickitten. The walls stay in the tileset, and
  those characters get their own copy.

## Approaches

1. **Per-character PNGs, regions repacked (chosen).** Each character's distinct frames are packed into its own
   sheet. Its frame `.tres` keeps AtlasTexture regions, pointing at the new file. Animations, speeds, loops and
   canvas sizes are unchanged.
2. *One PNG per frame.* This is simplest to edit one frame at a time, but Flitch alone has 31 frames, so it
   would mean hundreds of small files. Rejected.
3. *A single "characters.png" sheet.* This separates tiles from characters, but not one character from another,
   which is the point of the request. Rejected.

## Decisions (builder's calls, marked)

- *(My call.)* Packing: a character's distinct frame rects in order of first use, in rows packed left to right,
  with the sheet no wider than 1024 px. Identical rects are stored once. Each rect keeps its full size,
  including transparent margins, so no frame's canvas changes.
- *(My call.)* A portrait gets its own file rather than a corner of the character's sheet, so it can be edited
  on its own. `CharacterData` gains `[Export] Texture2D? Portrait`, which replaces `PortraitIndex` and
  `PortraitSize`. The character screen uses the texture's own size. "No portrait" (the red placeholder) stays
  for characters without one.
- *(My call.)* The two unused 2012 files `assets/gfx/carl-portrait.png` and `lasko-portrait.png` are left
  alone. They are not the in-game portraits; those are taken from the tileset's pixels.
- *(My call.)* The splitting is a one-off script, `tools/art/split_characters.py`. It reads the current sheet
  and frame files, writes the per-character sheets, rewrites the frame and character `.tres` files, and trims and
  clears the tileset. After it has run, `enemy_frames.py` owns the seven new creatures' sheets. The older five
  characters' files are plain art from then on.
- *(My call.)* A cell counts as "still used" if a map layer paints it, a `.tscn` AtlasTexture region
  covers it (map props), a tile index in code or data names it, or the tile list in
  `Ui/UiGraphics.cs` names it. Tile indices are found in `UiGraphics`, `CombatScreen`, `CombatantView`,
  `BoxObject`, `FlightScreen`, and weapon `Index` values in `data/items`. A cell used by nothing, and covered
  by a character's frame or portrait, is cleared.

## Checks

- Pixel identity: for every animation frame of the 12 characters and the 2 portraits, the texture the game draws
  matches, pixel for pixel, the image the same frame drew from the old tileset. This is checked by a script
  against the pre-split commit, and by VerifyData in Godot.
- The tileset is 816×2352. Every cell that is still used is byte-identical to before. Every cleared cell was
  covered by character art and is used by nothing else.
- Every map renders identically before and after (`tools/art/render_map.py`).
- Running `enemy_frames.py` twice in a row gives no change.
- Build with 0 warnings, the unit tests, all 8 check scenes, and UiShots with the character screen and combat
  shots looked at. Then a fresh debug build.
