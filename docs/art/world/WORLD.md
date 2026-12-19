# The world, first pass (overnight, 18 to 19 December 2026)

Everything here is art prototyping, made overnight without commits. Godot ignores this folder.

**Since then (19 December, morning):** the world went into the game by option (a) below: `tools/art/world_export.py`
exports it, and the game's Mode 7 has raised land as a debug option. This folder is now in git: the sources, this
write-up and the main pictures. The big renders, the pickles and the viewer's tiles are left out (see `.gitignore`);
remake them as in "How to run it". The rest of this page describes the overnight pass as it was.

## Look at these first

1. **`out/world/viewer.html`**: the whole map at full resolution. Drag to pan, wheel to zoom, click a name in the
   list to jump there at 1:1. **G** shows the 20 x 20 screen grid, **L** hides the names, **1** goes to 1:1.
   Open it in Edge or Chrome straight from the folder. In the Claude app's own browser pane it needs a local server:
   start the preview called `world-viewer` (it serves this folder at http://localhost:8765/viewer.html). Its tiles
   are not in git: in a fresh checkout, make them first (see "How to run it").
2. **`out/world/overview_labeled.png`**: the whole world at 1/8 scale with names and the screen grid (columns
   1 to 20, rows A to T). `overview.png` is the same without labels.
3. **`out/world/postcards/sheet_relief.png`** and **`sheet_flat.png`**: views from the airship, made with the
   game's own flight camera (60 degree field of view, 20 degree pitch, behind and above the ship).
   - "flat" is how the game's Mode 7 draws today: a flat ground picture with standing things as billboards.
   - "relief" is a concept: the same picture lifted by the level map, so cliffs, mesas, the climb and the
     volcano really stand up. It is a render, not game code.
   - Each postcard is also saved on its own, at 1.5 times the game's 853 x 480 view (about 1280 x 720).
4. **`out/world/screens/*.png`**: game-size screens (853 x 480, shown at 1.5x like the game window) of every town
   and landmark.
5. **`out/climb2/`**: the climb redone with the three fixes you approved, on the new organic renderer.
   `montage.png` and the `crop_*.png` files show the details.
6. **`out/kit/`**: the sprite kits: towns (`town_*.png`, `town_index.md`), landmarks and plants (`land_*.png`,
   `flora_*.png`, `land_index.md`), and the new ground textures (`ground_new.png`).

## What is in the world

The world is 356 x 214 cells of 48 px. The render covers 17,088 x 9,600 px, which is 20 x 20 game screens. Screen
references below are grid squares as in `overview_labeled.png` (column 1 to 20, row A to T).

| Area | What is there (grid squares) |
|---|---|
| **North: the climb** | your 8-screen climb, now organic: the trailhead (I9), the gorge, the falls and the stone bridge, the observatory on the summit (A10) |
| **North-west: the snow highlands** | terraces rising to the same height as the climb; Hoarfrost (B5) beside the frozen lake (A4); pine forest, tundra, the river falling south in steps |
| **North-east: the rock range** | bare rock, scree and snow peaks (B17); the forested foothills fade into the desert |
| **West: the chalk coast** | white sea cliffs (H2), the old watchtower (G2), the lighthouse (K2), the Library (L4), Halcyon the port (M3), a shipwreck and the ruined library (O3), the Caracol observatory (O4), the standing stones on their own island (P1), the great dish in a sinkhole (R3), karst (S2) |
| **Centre: the green heartland** | Lumen, the start (J10), fields and windmill hill (L8, L9), Mirror Lake (O9), the obelisk (M12), forests with autumn patches, Elmwood (R5) by the world tree (Q6), the river delta and Mire on stilts (S10, T9) |
| **East: the desert plateau** | the escarpment, mesas and buttes; the Very Large Array (J17), the thirteen towers of Chankillo on their ridge (K15), Sabaa the oasis town (L17), the canyon river (L19), a crashed rocket (J19), dunes (M18), the meteor crater (O19), the golden record on a mesa only the airship can reach (F18) |
| **South-east: fire** | Cosmopolis the capital (P13), a ruined tower (O15), Cinder the mining town (Q15) and its mine (P16), the ash wasteland (R15), the volcano with three lava flows (Q17), the rocket gantry on the coast (S19) |

### How the regions connect (from `research.md`)

- **Mountains are the spine.** The climb (your approved 8-screen climb, now organic) sits in the middle of the
  north. The snow highlands rise to the same height on its west, and a rock range on its east. All three now share
  one rock-and-snow scheme, so there is no seam where they meet.
- **Rivers run from the mountains to the sea.** The main river falls out of the climb's gorge, passes Lumen, fills
  Mirror Lake and ends in a swampy delta at Mire. A second river leaves the frozen lake by Hoarfrost and comes down
  the highland terraces in falls. A canyon river cuts through the desert to the east coast.
- **Rain shadow.** The desert lies east, in the lee of the rock range, on a plateau with an escarpment edge and a
  strip of dry steppe in front of it.
- **Snow only touches mountains, pines and tundra,** never the desert.
- **The volcano has an ash and wasteland apron** that fades into the desert. Lava runs down its terraces in three
  flows and pours over each ledge.
- **Coasts:** beaches where the land is low, chalk sea cliffs on the high west coast, islets and sea stacks offshore,
  a delta and swamp at the river mouth.
- **Odd places to find:** a meteor crater in the dunes, a great dish in a karst sinkhole, a ring of standing stones
  on an island, the world tree in a forest clearing, a mesa only the airship can reach (the golden record).

### Towns

All eight are built from the town kit, on ground levelled into an organic patch rather than a square. Each has
streets, a plaza with a well, fountain, statue or lantern, market stalls, a notice board, lamps and a signpost at
the gate. The names are placeholders.

| Town | Kind | What is there |
|---|---|---|
| Lumen | farm village, the start | inn, item shop, church, barn, houses; fields, fences, scarecrows, sunflowers, a plank bridge |
| Cosmopolis | the capital | castle on a crag, crenellated wall with a gatehouse and side gates, weapon, armor and magic shops, inn, tavern, church, library, an orrery |
| Halcyon | port | piers at the ends of its streets with boats, nets and fish racks; a blue-dome chapel, warehouses; the Library north of town, the lighthouse on the headland |
| Sabaa | desert oasis | the oasis pool with palms, domed temple, bazaar stalls, flagstone plaza |
| Hoarfrost | snow village | on the high snow plateau by the frozen lake; a log church and lodges, a snowman by the road |
| Elmwood | forest village | in a clearing near the world tree |
| Cinder | mining town | on the wasteland edge; a mine beside it with a headframe, water tower and ore carts on rails |
| Mire | swamp village | stilt houses in the delta marsh |

Roads join every town. They were found by a path search that prefers flat ground, so they wind round hills. Where
a road climbs a south-facing cliff it gets stairs, and where it crosses a river it gets a plank bridge.

### Things that stand up for the airship (Mode 7)

The castle and its wall, the lighthouse, windmills, the Very Large Array (dishes along a railway), the thirteen
towers of Chankillo on their ridge, the great dish's towers, the rocket gantry, the world tree, the Caracol
observatory, ruined towers, hoodoos, mesas and buttes, sea stacks, the volcano's smoke plume, the mine's headframe,
and the forests. In the relief postcards the cliffs, the climb and the volcano stand up too.

### Shadow and light

The light comes from the upper left, the same for everything. Cliffs cast shadows down the slope, walls are shaded
by which way they face, ground at the foot of a wall gets a soft dark band, and every tree, building and landmark
casts a shadow shaped by its height. A final colour pass keeps it slightly less pastel, as you asked.

## How it is made (and why)

- **Per-pixel, not tile by tile.** Your note was "the blocks are too square". A tile set can only make the corners
  its tiles have, so I wrote a renderer (`src/terra.py`) that draws the cliffs per pixel from a map of cell levels.
  Contours wander, corners are cut on the diagonal, rims break, and rubble collects at the foot of walls. The
  layout is still a grid of cells (one level per cell), so it can be edited like a tile map.
- **It can become tiles later.** Every pixel depends only on the nearby cells and a fixed noise, so the output can
  be cut into 48 px tiles (each tile is a function of its neighbourhood) or imported as big pre-rendered pictures.
  That choice is yours (see the questions below).
- **The map is laid out in world space.** Levels are heights, 48 px of wall each. The picture is the oblique view:
  a cell at level k is drawn 48 x k px higher. The same level map drives the relief postcards.
- **Sprites follow one contract** (`src/sprite.py`): an anchor on the ground at the front centre, a footprint,
  a height and a shadow kind. That is what lets the same sprites be drawn on the map and as Mode 7 billboards.

## How to run it

From `docs/art/world/src`, with Python 3, numpy and Pillow, always `python -I`:

- `python -I world.py --plan` builds the layout and writes `out/world/world.pkl` and `plan.png` (about 80 s).
- `python -I world.py` builds and renders the whole map (about 6 minutes on 8 processes).
- `sh ../out/world/run_all.sh` does that and also renders the ground-only picture for the postcards.
- `python -I views.py` makes the overview, screens, viewer tiles and postcards (`views.py postcards` for one part).
- `python -I render_terra.py ../out/world/world.pkl out.png X0 Y0 X1 Y1` renders any rectangle (screen px).

## Rolling back

- The approved climb (`src/climb.py`) and its renders are untouched. The organic climb is separate (`src/climb2.py`,
  `out/climb2/`).
- The first versions of the world layout are kept as `out/world/world_terrain_v1.py.bak` and `world_v1.py.bak`.
- To drop the whole night's work, delete everything in `docs/art/world/` except `ref/` and the files copied in from
  earlier sessions (`src/ow.py`, `mtn.py`, `bridge.py`, `climb.py`, `climb_layout.py`, `climb_views.py`). Outside
  that folder there is one more file, `.claude/launch.json`, which only holds the `world-viewer` preview for the
  app's browser pane: delete it too.

## Not done, and known weak spots

- **The game's Mode 7 is still flat.** (Since 19 December the game can raise the land, as a debug option: see the
  note at the top.) Today it lays the map picture on a flat plane, so cliffs and the climb
  become paintings on the ground (`sheet_flat.png`). The relief postcards are made outside the game: a height map
  from the level map, ray-marched per pixel. Doing that in Godot is real work (a height-mapped ground mesh or a
  shader). Also, the map art only draws cliff faces that face south (it is a 3/4 view), so in relief the east,
  west and north sides borrow the rock of the south face. That is fine from most angles, not all.
- **Nothing is in the game, and there is no tile set yet.** The renderer draws per pixel; that is how the corners
  stopped being square. How it gets into Godot is open (question 1 below). (Since then it is in
  the game, by option (a): see the note at the top.)
- **Cliffs facing east or west** are drawn edge-on in a 3/4 view, so a long one shows as a clean vertical line. I
  kept those short with meanders and diagonals, but a few remain: the Chankillo ridge, bits of the desert edge.
- **Rock faces** still read a little like stacked blocks in places, mostly the lilac grassy rock.
- **Towns are laid out by script.** Streets run in rows with buildings along their north side and a plaza in the
  middle. Each town has the full set (inn, shops, church, houses, market, well, signpost, lamps), but the layout is
  regular; the capital and the start village deserve hand placement. There are no interiors yet; every building
  has its door marked for later.
- **Roads come from a path search.** Some take odd detours, and stairs appear wherever a road climbs a cliff, even
  a short one.
- **Rivers are smooth curves.** The climb's river bends only a little across its ledges.
- **The lava flows** read as a chain of stepped orange pools down the volcano's terraces more than as running
  streams, most of all in the overview.
- **Walkability is only checked by the roads**, which join every town. Some places are airship-only on purpose (the
  record mesa); others may be by accident.
- **All names are placeholders.**

## Questions for you

1. **How should this get into the game?** My recommendation is (a). (Answered: it went in by (a).)
   - (a) Keep the level map and sprite lists as the editable source. The game loads pre-rendered ground in chunks,
     makes collision from the level map, and places the sprites as real objects, so they sort with the player and
     become Mode 7 billboards.
   - (b) Cut a tile set from the renderer. This is closer to how the maps work today, but organic edges need a lot
     of tile variants.
   - (c) Use this only as a design reference and build the world by hand from tiles.
2. **Mode 7:** keep the flat ground for now, or try the relief look in Godot? I'd settle the map pipeline first.
3. **The world:** which places the game already has should it hold (the airplane, the towns of the current
   overworld), and where does the player start? I put a start village, Lumen, at the foot of the climb.
4. **Names:** keep any of the placeholders?
