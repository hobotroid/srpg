# Landmark and flora kit: index

Source: `src/landmarks.py`, `src/flora.py` (numpy + Pillow). Run `python -I landmarks.py` / `python -I flora.py`
from `src/` to rewrite the sheets. Every function returns a `sprite.Sprite`. `great_dish()` is the exception: it
returns a dict of Sprites.

## Conventions (both modules)

- **Anchor** `(ax, ay)`: the ground point under the object's front-centre. Images are cropped to their pixels, and the
  anchor always stays inside the image. Rail tiles are the exception: they are whole 48 x 48 tiles, anchor (24, 47).
- **foot** `(w, d)`: the tiles it blocks, centred on the anchor, running `d` tiles north. `(0, 0)` means it blocks
  nothing (smoke, tumbleweeds, reeds, flat litter, the dish platform).
- **shadow**: `shear` = upright (the renderer shears the silhouette); `box` = blocky buildings (the footprint swept by
  `height`); `flat` = lies on the ground, no shadow. No ground shadow is baked into any image.
- **height** (px above the ground) feeds the shadow and the Mode 7 billboard.
- Colours are pre-tone (`sprite.sheet()` / `ow.tone()` is the final pass). The light comes from the upper left.
- **Caching**: every function in both modules is `lru_cache`d. The same arguments return the same Sprite object,
  so treat it as read-only. Plant sprites take 1-4 ms the first time. Landmarks take up to 0.96 s (the castle);
  every other landmark is under 0.3 s.
- `catalog()` in each module returns name -> list of example Sprites (landmarks: 22 families, 55 sprites; flora:
  37 families, 149 sprites).

## Landmarks (`landmarks.py`)

| function | foot (w, d) | height | shadow | image w x h | notes |
|---|---|---|---|---|---|
| `castle()` | 9 x 6 | 130 | box | 445 x 537 | `door=4` (gate in the middle column). Coral pennants, slate cones. Walls fill the footprint, so the box shadow only falls outside it. |
| `lighthouse()` | 2 x 2 | 340 | shear | 100 x 375 | Pharos tiers, amber lamp with rays, gilded figure. Coast headlands. |
| `windmill(v)` | 2 x 2 | 200 | shear | ~180 x 250 | Even v: stone tower mill. Odd v: timber smock mill on brick with a stage, two sails furled. Teal cap. v also turns the sails. |
| `radio_dish(v)` | 2 x 2 | 165 | shear | ~110 x 170 | 0: tilted south-west; 1: near the zenith; 2: facing away (back truss). Red beacon on the subreflector. Small 3D point renderer. Line them up beside `rail()`. |
| `rail(v)` | 1 x 1 | 0 | flat | 48 x 48 | 0: east-west, 1: north-south, 2: junction (east-west with a spur north), 3: buffer stop. Whole tiles. |
| `great_dish()` | see below | | | | Dict, back to front: `bowl`, `tower_n`, `platform`, `tower_w`, `tower_e`. |
| - `bowl` | 10 x 7 | 0 | flat | 480 x 317 | Mesh dish in a jungle sinkhole ring. `offset (0, 0)`. |
| - `tower_n/w/e` | 1 x 1 each | 292 | shear | 30 x 309 | Concrete, orange aviation bands, beacon. Offsets `(0, -312)`, `(-196, -79)`, `(196, -79)`. |
| - `platform` | 0 x 0 | 178 | shear | 396 x 450 | Triangular truss, azimuth arm, gregorian dome, cables to the tower tops. Offset `(0, -158)`; its anchor is the ground under the dish's centre. |
| `rocket()` | 3 x 3 | 360 | shear | 149 x 463 | White 3-stage rocket on its mount and pad, rust-red lattice gantry with swing arms and hammerhead crane. |
| `rocket_wreck()` | 2 x 2 | 140 | shear | 198 x 163 | Leaning, faded stage half buried in a dune. Desert. |
| `standing_stone(v)` | 1 x 1 | 75-108 | shear | ~35-50 wide | 0: tall, 1: squat, 2: leaning (v >= 3 reuses the shapes with new seeds). Lichen. For a ring, see below. |
| `trilithon(v)` | 3 x 1 | 128 | shear | 127 x 133 | Two uprights + lintel. The middle tile is a walkable gap (leave it open in the collision map). |
| `chankillo_tower(v)` | 1 x 1 | 65-90 | shear | ~50-65 wide | Squat tapering adobe tower: paved top, notched parapet, ochre frieze, a stair up one side. v = 0..12 for the 13. |
| `caracol()` | 6 x 5 | 220 | box | 280 x 366 | Two paved platforms with stairs, round tower with a jade frieze, dome, top chamber. `door=2` (the stair is centred; columns 2-3). |
| `library(ruined=False)` | 8 x 4 | 170 (ruin 110) | box | 393 x 308 / 384 x 227 | Three steps, eight columns, lapis frieze and tympanum with a gold sun, terracotta gable. Ruin: no roof, snapped columns, fallen drums, ivy, broken walls. `door=4` (bronze doors centred, columns 3-4). |
| `golden_record()` | 2 x 1 | 200 | shear | 152 x 202 | Gold disc on edge in a stone cradle, pulsar-map label, brass plaque. |
| `world_tree()` | 2 x 2 (trunk) | 400 | shear | 287 x 396 | Crown about 5 x 4 tiles overhangs; pink blossom. Only the trunk blocks, so Carl can walk under the crown's edge. |
| `ruined_tower(v)` | 3 x 3 | 240 | shear | ~120 x 300 | Even v: round, slanting jagged break showing the inside. Odd v: square, one corner left standing. Ivy, rubble. |
| `hoodoo(v)` | 1 x 1 (v1: 2 x 1) | 120-300 | shear | 55-90 wide | MESA palette, banded, caprocked. 0: 300 px needle; 1: twin; 2: 120 px toadstool; 3: balanced rock. |
| `sea_stack(v)` | 1 x 1 / 2 x 2 | 112-196 | shear | 98-162 wide | Rock pillar with a grassy top, gull streaks, a foam ring at its foot (anchor = the waterline). 0: needle; 1: table; 2: arch. Place on water. |
| `smoke_plume(v)` | 0 x 0 | 0 | flat | up to 200 x 373 | Anchor = the crater (put it on the volcano's crater). 0: tall column; 1: wind-bent; 2: wisp. Top puffs semi-transparent. |
| `meteorite()` | 2 x 2 | 70 | shear | 146 x 89 | Iron lump with iridescent glints in a crater ring. |
| `orrery()` | 2 x 2 | 150 | shear | 152 x 188 | Brass orrery on a pedestal: gold sun, five planets on tracks, Saturn ringed. |
| `obelisk()` | 2 x 2 | 205 | shear | 80 x 237 | Stepped base, gilded pyramidion, bronze plaque at eye level. |

Every landmark has its own accent: castle coral pennants, lighthouse amber lamp, windmill teal cap, VLA red beacon,
Arecibo orange tower bands, rocket rust-red gantry, caracol jade frieze, library lapis and terracotta, record gold,
world tree pink blossom, orrery planets, obelisk gold tip.

### Placement notes

- **great_dish()**: I departed from "sharing one anchor" on purpose. Each part's anchor is its own ground point, so
  its shear shadow and its depth sort come out right. Place each part at `(x + dx, y + dy)` with
  `(dx, dy) = part.extra['offset']`, where `(x, y)` is the dish's anchor (the bowl's front-centre). Draw the bowl as
  ground, before shadows, so the towers' and the platform's shadows fall onto it. `landmarks.compose(great_dish(),
  path)` shows the assembly (land_3.png).
- **Stone ring**: about 10-14 `standing_stone(v)` with mixed v on a circle of radius ~4-5 tiles. Put one or two
  `trilithon()` on the ring's axis.
- **Chankillo**: `chankillo_tower(0..12)` in a row along a ridge crest, one tower every ~1.5 tiles, roughly
  north-south.
- **VLA**: `radio_dish(v)` every 3-4 tiles along a straight `rail(0)` or `rail(1)` line, with `rail(2)` where a spur
  reaches a dish pad.
- **Shear shadows and flat bases**: the rocket's pad and the meteorite's crater ring are part of their sprites, so
  they cast a slight sheared shadow wedge to the east. It blends into the gantry's or rock's own shadow.

## Flora (`flora.py`)

All flora is 1 x 1 shear unless noted. Sizes are approximate image heights; Carl is 48.

| family | signature | notes |
|---|---|---|
| broadleaf | `broadleaf(v, size, autumn=False)` | size 0/1/2: ~53/~92/~133 px tall. Three greens by v; autumn: orange, red, gold by v (leaves on the ground). `mtn.big_tree` style. |
| bush | `bush(v, size)` | size 0/1: half a tile / a tile. Odd v has berries or blossom. |
| flowers | `flowers(v)` | flat, 0 x 0. Pink, gold, white, lilac by v % 4. |
| stump, log | `stump(v)`, `log(v)` | `log` is 2 x 1, lying east-west, cut end to the east. |
| pine | `pine(v, size, snowy=False)` | size 0: ~92 px; 1: ~138 px (`mtn.big_pine` style). snowy: snow caps and drips. v varies width, tier count (size + 3 or 4) and tier offsets. |
| saguaro | `saguaro(v)` | 86-124 px, 1-3 arms (v % 3); odd v flowers. |
| barrel_cactus, shrub, tumbleweed | `barrel_cactus(v)`, `shrub(v)`, `tumbleweed(v)` | tumbleweed foot 0 x 0 (it rolls). |
| bones | `bones(v)` | flat. 0: horned skull, 1: long bones, 2: spine. |
| desert_rock | `desert_rock(v)` | MESA palette. |
| palm | `palm(v, size)` | size 0 ~113 px, 1 ~158 px; leans east (odd v) or west. |
| cypress | `cypress(v)` | ~125-150 px, buttressed with knees and Spanish moss. |
| mangrove | `mangrove(v)` | 2 x 1, prop roots in water, foam ripples. |
| reeds | `reeds(v)` | foot 0 x 0; cattails. On banks or shallows. |
| lilypads | `lilypads(v)` | flat; sits on water; even v has a flower. |
| snag | `snag(v)` | Dead trunk standing in water, ripples. |
| snowy_rock, ice_spikes, frozen_tree, snowman | `(v)` each | snowman: odd v wears a hat. |
| charred_tree, volcanic_rock, fumarole, lava_rock | `(v)` each | fumarole: steam wisp (semi-transparent top) over a sulphur crust; the wisp casts a faint sheared shadow too. lava_rock: glowing cracks. |
| ribs | `ribs(v)` | 3 x 2, 3-5 giant ribs on a buried spine; a curiosity for wastelands and deserts. |
| driftwood, shells | `(v)` | flat. |
| beach_rock | `beach_rock(v)` | wet dark lower edge, weed. |
| shipwreck | `shipwreck(v=0)` | 5 x 3, image ~250 x 160, height 110: hull in the sand, bare ribs at the stern, snapped mast with a rag. |
| fruit_tree | `fruit_tree(v)` | apples, oranges, pears by v % 3. |
| scarecrow | `scarecrow(v)` | coat colour by v % 3. |
| sunflowers | `sunflowers(v)` | 3-4 heads. |
| corn_row | `corn_row(v)` | exactly one tile wide (48 px); tile them side by side, vary v. |
| pumpkins | `pumpkins(v)` | flat. |
| rubble | `rubble(v, palette)` | palette: `rock`, `earth`, `mesa`, `snow`, `volc`. v % 5: 0 pebbles, 1 small stones, 2 pile, 3 talus fan (~1.5 tiles, foot 2 x 1), 4 boulders and chips; v >= 5 re-seeds. For cliff feet and ruins. |

## Sheets (`out/kit/`)

- land_1: castle, lighthouse.
- land_2: windmills, VLA dishes, rails.
- land_3: great dish, assembled.
- land_4: rocket, wreck, six Chankillo towers (desert).
- land_5: standing stones, trilithon.
- land_6: caracol, golden record, world tree.
- land_7: library and its ruin (sand).
- land_8: ruined towers, orrery, obelisk, meteorite.
- land_9: hoodoos (desert).
- land_10: sea stacks (water).
- land_11: smoke plumes (ash).
- flora_temperate, flora_pine, flora_desert, flora_swamp, flora_snow, flora_volcanic, flora_coast, flora_farm,
  flora_rubble.
