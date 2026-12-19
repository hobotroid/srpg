# Overnight world pass (2026-12-18/19): progress notes

The user went to bed after asking for: organic cliffs (no 90-degree blockiness, rubble, broken bits, variation),
the three approved climb fixes (rock layers in tall faces, a bending river with straight falls, scattered detail),
and an autonomous first pass at a ~20 x 20 screen world (about 356 x 200 tiles) with every biome, towns with full
JRPG contents, Mode 7 landmarks, shadows and simple lighting. No check-ins; plans auto-approved; keep choices easy
to roll back. Nothing goes into the game repo (this folder is untracked); no merge, no push. (The folder was
committed on 19 December, without the big renders, pickles and viewer tiles: see `.gitignore`.)

## Files
- `research.md` - the biome/terrain/town/landmark research (subagent, mostly from memory; web was thin).
- `ref/` - approved style references (copies of the earlier renders, the game tileset).
- `src/ow.py`, `src/mtn.py`, `src/bridge.py` - the approved kits (copied from the scratchpad; unchanged).
- `src/sprite.py` - the Sprite contract: anchor, footprint, height, shadow kind; shared light (upper left,
  shadows fall lower right, SV = (0.45, 0.22) px per px of height); contact sheets.
- `src/town.py` (agent A), `src/landmarks.py` + `src/flora.py` (agent B) - kits, sheets in `out/kit/`.
- `src/terra.py` - the organic terrain renderer (see below).
- `src/climb2.py` - the climb rebuilt on terra (world space), with the three fixes.
- `src/world.py` - the world layout; `src/views.py` - overview, crops, viewer, Mode 7 postcards.

## terra.py design
- The layout is a WORLD-space cell level map (levels = 48 px of wall height). Rendering projects it obliquely:
  screen y = world y - 48 * level. Old screen-space layouts (the climb) convert by moving each top cell south by
  its level; face cells vanish (walls have no footprint).
- Organic contours: per pixel, the level is the weighted top-quantile of the 4 nearest cell centres
  (smoothstep-bilinear weights) against a threshold 0.5 - noise. Nested levels stay nested and coincident walls
  stay coincident; jogs become S-curves/diagonals; noise breaks rims. A `calm` mask turns noise off (passages).
- Projection per column: f(y) = y - H(y); g = running min from the south; screen pixel s takes the most southern
  world row with g <= s. Wall pixel iff f(src) < s; depth below rim dw = s - f(src).
- Walls: tone by the contour's facing vs the light (SW faces light, S mid, SE dark), strata at constant height,
  cracks, ledges with tufts, rim overhang (grass/snow/rock lip), foot line, AO below, rubble decals.
- Heightfield cast shadows (light from the upper left, direction (2,1) per 4.5 px of height), sprite shadows from
  the Sprite meta, a z-buffer by world y so terrain in front hides sprites.
- Waterfalls wherever water sits on a rim; foam at feet.

## Status
- [x] research, references, sprite contract, agents launched (town; landmarks + flora) - both kits done, sheets in
  `out/kit/` (`town_index.md`, `land_index.md`)
- [x] terra.py renderer + test scene (`src/test_terra.py` -> `out/test_terra*.png`)
- [x] climb2 (organic climb with the 3 fixes) -> `out/climb2/` (climb.py and its old renders untouched)
- [x] new ground textures (`src/ground.py`: wheat, crops, plowed, cobble, flags, cracked, mud, tundra, wet sand,
  dunes) -> `out/kit/ground_new.png`
- [x] lava falls in terra (lava on a rim pours down the wall like water)
- [x] world terrain (`src/world_terrain.py` -> `out/world/terrain_map.png`): coasts, regions, levels
- [x] world layout (`src/world.py` -> `out/world/world.pkl`, `plan.png`): the climb pasted in at columns 110-245,
  rows 0-79; rivers, lakes, canyon, lava flows; 8 towns from the town kit on organic levelled sites; the capital's
  wall; piers; landmarks; roads by A* with stairs and plank bridges; fields with fences; biome planting
- [x] full render (`python -I world.py` -> `out/world/world_full.png`, 17088 x 9600; `run_all.sh` also renders
  `world_ground.png`, the same without standing sprites, for Mode 7). v1 reviewed -> organic coast warp, seam
  blend beside the climb, Hoarfrost moved, autumn mix, per-level water paint (no false falls on banks) = v3;
  v3 reviewed -> one rock/snow style for highlands, range and climb (no seam), highlands up to level 16 like the
  climb, dune rings fixed, wandering narrower lava, the mine by Cinder, Mire enlarged, wobbly paint edges = v4;
  v4 reviewed -> the climb's edges blend by moving each level's boundary row across a 16-column band (terraces
  meet on diagonals; the old level-by-level blend made east/west steps, drawn as straight vertical cuts), the
  valley floor's sides wobble, the desert's west edge meanders more with a steppe strip in front, autumn in soft
  patches (no orange worms or rings), Chankillo's ridge tapered, no 1-cell specks in noisy paints = v5;
  v5 reviewed -> a hoodoo moved off the mine's water tower = v6 (final)
- [x] views (`src/views.py`): `overview.png` / `overview_labeled.png`, 33 game-size `screens/`, the WebP tile pyramid
  + `viewer.html`, 12 Mode 7 postcards flat + relief with contact sheets. Relief = a world-space height map from the
  render's per-pixel level, ray-marched; east/west/north sides borrow the south face's rock at the same depth.
  (`viewer.html` needs a normal browser or http; the app's browser pane needs the `world-viewer` preview in
  `D:\dev\saganrpg\.claude\launch.json`.) Earlier crops and extra logs are in `out/world/old/`.
- [x] write-up for the morning: `WORLD.md` (what is where, how it's made, rollback, weak spots, questions)

## Resume notes
- Everything runs from `src` with `python -I`. `world.py --plan` builds and pickles without rendering (~80 s).
- Crops: `python -I render_terra.py ../out/world/world.pkl out.png X0 Y0 X1 Y1 --chunk=1024 --workers=6`
  (screen px; a cell at level k sits at screen y = (row - k) * 48).
- Town names (placeholders): Lumen (farm, start, below the climb), Cosmopolis (capital, castle, walls), Halcyon
  (port, library, lighthouse), Sabaa (desert oasis), Hoarfrost (snow), Elmwood (forest), Cinder (mining), Mire
  (swamp stilts).
