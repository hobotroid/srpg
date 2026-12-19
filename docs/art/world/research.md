# Overworld Research: Biomes, Terrain Construction, Navigation, Towns, Landmarks

Scope: a ~340 x 200 tile (48 px) close-up overworld, 3/4 top-down, walkable and flyable in a Mode 7 airship view.

## Sourcing note (read first)

Web access was poor. Many sites returned 403 (rpgamer.com, rpgmaker.net), and searches returned little real analysis of biome layout or cliff construction. Sourced claims are tagged **[src]**. Everything else is **[own]**, meaning my own knowledge of these games and of pixel-art practice. Treat [own] claims as informed recollection, not citation, and spot-check specifics (exact tile counts, town counts) before relying on them.

Sources actually read or surfaced:
- Tilting at Pixels, "Final Fantasy Maps Through the Ages (SNES)": https://tiltingatpixels.com/post/Final-Fantasy-Maps-Through-the-Ages-SNES/
- RPG Maker forum threads on town design (search snippets only; pages blocked): https://rpgmaker.net/forums/topics/14733, /15704, /24780, /20795
- AV Club, "Final Fantasy Is about Towns" (snippet only): https://www.avclub.com/final-fantasy-is-about-towns
- itch.io tileset devlogs on cliff autotile corners (Project Alme, Matt Walkden, Rafael Matos) and a Godot forum thread on diagonal cliffs: https://forum.godotengine.org/t/autotile-of-tilesets-similar-to-stardew-valley-or-evocreo/99693
- StrategyWiki FF5 shops (snippet).

---

## 1. Biome adjacency and transitions

### Findings from sources
- **[src]** FF4 builds its world from recognisable real-world geography, which gives instant landmarks. The Tilting at Pixels author argues that simplified, hand-crafted terrain gives clearer navigational cues than raw realism. FF6 added a minimap to aid navigation on its more Mode-7-heavy map. Takeaway: abstraction beats realism, and big Mode 7 maps want a navigation aid. Consider a toggleable minimap for the airship.
- **[src]** Cliff-tileset authors agree that a cliff set needs edges, outer corners, inner corners, and "double"/opposite corners. Missing opposite-corner tiles is the commonest autotile failure.

### The geographic logic to follow [own]
Players read a map as "believable" if a few physical rules hold. You only need these, applied loosely:

1. **Mountains are the spine; water flows away from them.** Draw the highest range first. Rivers start at its foot (or as a waterfall from a gorge) and run to the nearest coast. Rivers never fork downstream except at deltas, and they join, not split.
2. **Rain shadow.** Wet biome (forest, swamp, farmland) on the windward side of a range, dry biome (steppe, desert, badlands) on the lee side. One mountain range that cleanly separates green from desert is the single most legible, convincing biome border in fantasy maps. FF6's World of Balance has this feel: a verdant western/northern landmass, with the arid desert region (Figaro/Doma/Narshe-adjacent) split off by terrain features. [own, approximate]
3. **Latitude/altitude for snow.** Snow goes at the far end of the map (north in most games) and on mountain peaks. A snow biome should touch mountains first, then taiga/pine forest, then grass. Never snow directly next to desert.
4. **Heat sources.** Volcano plus an ash/wasteland apron (dark grey, dead trees, lava cracks) that fades into badlands, then scrub. The apron is oval and downwind.
5. **Coasts.** Beach strip (1 to 2 tiles) where land is flat; sea cliffs where land is high. Rivers meet the sea in a delta or estuary with marsh/swamp either side. Swamps sit in low flat land near river mouths or lakes.
6. **Desert edge.** Grass to dry grass/scrub (yellowed, sparse bushes) to sand to dunes, with a rocky or oasis feature deep inside. Badlands/canyons (layered red rock, gorges) sit between desert and mountains.

### Adjacency table (what borders what, buffer in between) [own]
| Biome | Good neighbours | Buffer / transition |
|---|---|---|
| Grassland | everything | the universal middle; it lets you hand off to anything |
| Forest | grass, mountain foothills, swamp, snow (as pine) | grass, then scattered trees, then dense canopy |
| Farmland | grass, river, town | patchwork fields with hedges, dirt roads, scarecrows, windmills |
| Mountain | forest, snow, badlands, volcano | foothills (rocky grass, boulders), then cliffs |
| Snow | mountain, pine forest, frozen sea | pine, then snow-dusted pine, then bare snow |
| Desert | scrub, badlands, coast (dunes meet beach) | grass, dry grass, sand, dunes |
| Badlands/canyon | desert, mountain, wasteland | red rock plateaus, gorges |
| Wasteland/volcano | badlands, mountain | ash, cracked ground, dead trees |
| Swamp | river mouth, forest, coast | grass, wet grass, reeds, mud, bog |
| Beach | grass, desert, sea | thin; sand gradually mixes with grass tufts |

Rules of thumb:
- **Never border two extreme biomes directly** (snow-desert, lava-ocean) unless it is a story-driven anomaly, and then mark it as one with a magical boundary.
- **Transition width = 3 to 8 tiles, and make the edge noisy.** Use a probabilistic scatter (50/30/10 percent density bands), not a straight line. Straight biome boundaries are the "blocky" tell.
- **Use a third element to hide the border**: a river, ridge, road or cliff line can be the border so no blending is needed.
- **Anomalies make it memorable**: a patch of snow in a high valley, an oasis, a lone green plateau in a wasteland, a crater lake.

### Examples [own, from memory]
- **FF6 WoB vs WoR:** same layout, WoR restyled (withered, brown, fractured). Lesson: one geography reused with a different "paint" gives free variety and a story beat. Notably in WoR, forests and green areas persist in pockets, so the ruin reads as a transformation, not a repaint.
- **Chrono Trigger 600 AD / 1000 AD / 2300 AD:** the same coastlines are redrawn across eras; Zenan Bridge, Truce Canyon and the Guardia forest are fixed landmarks that you cross repeatedly. Lesson: a few recurring landmarks tie a world together.
- **Secret of Mana:** each region is a distinct biome, linked by the cannon travel and flammie; the world is a ring of themed regions. Lesson: strongly themed biomes with weakly realistic adjacency still work when each has a clear identity.
- **Dragon Quest series:** the ring-with-sea layout; mountains and rivers as gates; dry-land regions get lighter palettes. Lesson: simple rules, clear gates.
- **A Link to the Past:** Death Mountain sits top-left as a vertical, multi-layer climb; Lake Hylia bottom-right; desert bottom-left; swamp bottom-left-centre; forest (Lost Woods) top-left corner. The Dark World mirrors it with a twist. Lesson: major set pieces at the corners and a hub (Hyrule Castle) at the centre.
- **Link's Awakening:** a single island, 16x16 screens, each screen a distinct micro-biome (Mysterious Forest, Tal Tal Mountains, Koholint beach). Lesson: screens of ~16 x 10 tiles each with a single landmark.
- **Pokémon (Kanto/Johto/Hoenn):** routes act as linear biome transitions: Route 1 grass, Viridian Forest, Mt. Moon cave, then Route 4 rocky ledges, etc. Hoenn adds weather zones (ash route, desert with sandstorm, ocean with currents). Lesson: ledges you can hop down but not up are a cheap one-way gate and make heights feel real.
- **Golden Sun:** geographic regions joined by a gated chain (mountain, desert, sea); strong "world is a puzzle you unlock" feel.
- **Terranigma / Seiken Densetsu 3:** strongly regional, each with a distinct sprite palette; transitions often via long paths or cannon/travel.
- **Breath of Fire II:** map is a travelled series of regions with strong hand-drawn feel; towns visible as icons on a sprite-scale map. [own, low confidence]

---

## 2. Construction techniques for natural terrain from tiles

### Cliffs and autotile structure
- **[src]** Minimum autotile set for cliffs: edges, outer corners, inner corners, opposite/double corners. Several authors report needing extra "opposite corner" tiles for diagonal-adjacent cases.
- **[src]** Align horizontal striation lines across tiles so the rock face reads as a continuous strata layer.
- **[src]** A Godot thread notes the need for diagonal cliffs and cliffs that sit side by side without merging into one face (Stardew-style). Terrain/autotile in Godot 4 (TileSet terrains, "match corners and sides") handles it if the tileset includes enough variants.

### Breaking the square look [own]
1. **Stair-step diagonals.** Draw diagonal cliff lines as 2:1 steps (2 tiles across per 1 down). For ~45-degree angles, use dedicated diagonal tiles: a face tile where the top lip runs corner-to-corner, plus a triangular shadow. This is the biggest fix for "blocky".
2. **Rounded outer corners.** Cut the 90-degree outer corner with a one-tile chamfer or a quarter-circle lip. Inner corners get a soft concave fillet.
3. **Irregular rims.** Vary the rim line: 1 in 6 rim tiles has a notch, a bulge or an overhang. Use 3 to 5 interchangeable variants of every edge tile and choose by noise, not by pattern.
4. **Mixed cliff heights.** Let a wall be 1, 2 or 3 tiles tall along its length; stepping the face height is more organic than a uniform wall.
5. **Layered/terraced cliffs.** Two or three stacked ledges with different widths, each with its own shadow line, read as mountain; one flat wall reads as a fence.
6. **Rubble and talus.** Scatter small rocks, boulders and a darker dirt apron along the base: 1 to 2 tiles deep, denser at corners and at the foot of high faces. Add the occasional fallen slab that breaks the line of the cliff.
7. **Broken ledges.** Skip a tile of the rim to make a gap or a collapsed section; place a "slide" ramp of rubble. These are also natural gating points (jump down here, can't climb back).
8. **Overlay props across tile seams.** Place non-grid-aligned sprites (boulders, bushes, roots, grass tufts, fallen logs) on a separate decor layer with random sub-tile offsets and flips. This is the cheapest and most effective grid-hider.
9. **Alpha-blended edge decals.** Blend biome borders with irregular, hand-drawn transition tiles or overlay "blob" decals rather than tile-to-tile hard cuts.
10. **Break up flat ground** with 3 to 5 variants of each base tile (pebbles, flower, tuft, dead grass) at 10 to 20 percent density, plus large-scale tonal variation (a low-frequency lighter/darker overlay layer).

### Hiding the grid in 16-bit games [own]
- Bigger-than-tile objects: trees and rocks as multi-tile sprites, drawn over the cliff rim.
- Diagonal and curved coastlines made from many transition tiles (shore foam, shallow water).
- Sloped rivers drawn as S-curves and widths that vary 1 to 3 tiles.
- Tonal noise: slight palette variation per region.
- Mode 7 flyover adds its own smoothing and perspective.

### Water [own]
- **Rivers:** 1 to 3 tiles wide, meander in S-curves, taper at the source, widen toward the sea, 1-tile shallow ford spots, stone-bridge or wooden-bridge crossings. Add reeds and wet-dark banks.
- **Waterfalls:** 2 to 4 tile columns at a cliff step, with a mist/foam tile at the base and a splash pool. Cave openings behind them are a classic secret.
- **Shorelines:** 3 layers: deep, shallow (lighter), foam line. Beaches: wet-sand darker band, dry-sand, then dune grass. Add rocks, shells, driftwood.
- **Sea cliffs:** cliff face directly into water with white foam ring; piers and jutting stacks.

### Lighting and shadow conventions [own]
- **One light direction for the entire game.** Standard SNES convention is light from the upper-left. Shadows fall down-right.
- **Cast shadows:** trees, buildings, cliffs and towers get a darker, semi-transparent (multiply ~35 to 50 percent, cool-tinted for pastel) offset shadow to the lower-right. Cliffs: the right-facing and south-facing faces are shaded and the top lip gets a bright highlight.
- **Ambient occlusion:** a thin dark strip where cliffs meet ground, and under tree canopies.
- **Colour:** shift shadows toward blue/violet and highlights toward warm yellow, not just darken. Suits a pastel palette.
- **Simple lighting in Godot:** a second tilemap layer for baked shadows (multiplied), plus optional CanvasModulate or per-region colour grade (warm desert, cool snow). Mode 7 airship view: bake the shadow layer into the ground texture, and cast sprite shadows for tall objects as flattened dark ellipses/skews.
- **Day/night** can be a CanvasModulate gradient, with lit windows on towns at night.

---

## 3. Navigation and pacing on big field maps

From the sources: FF4's expanded, minimap-assisted views and FF6's minimap show that maps of this size need navigational aids **[src]**; clearer, simplified geography aids navigation **[src]**. The rest is [own].

### Scale and distances [own]
Your map is ~20 x 20 screens, which is enormous at character scale. Reference points:
- A screen at 48 px tiles is roughly 22 x 12 tiles on 1080p-equivalent (check your viewport). Walking across one screen takes ~8 to 10 seconds. Across the map is ~3 to 5 minutes at walk speed.
- Towns: **one town or major landmark every 3 to 5 screens** on walking routes, or every ~60 to 100 tiles. Between them, put a point of interest every 1 to 2 screens (a shrine, camp, ruin, cave, lone tree, signpost).
- Link's Awakening and Pokémon routes are roughly 1 to 3 screens between "events"; that density can be thinned to ~1 per 2 screens for a huge map.
- Keep the player's horizon filled: always have something visible at the screen edge that invites a detour.

### Landmarks visible from afar
- Tall silhouettes: towers, lone peaks, giant trees, smoking volcano, big statue.
- Use distinct colours as wayfinding (red mesa, white spire).
- Roads and rivers as leading lines pointing to a destination.
- Vary silhouette shapes: never use two identical ones within a screen of one another.

### Gating
Types, from soft to hard: [own]
- Water (needs boat/bridge/ford), mountain pass with narrow chokepoint, cave tunnel, ladder or ledge (one-way drop), locked gate or guarded checkpoint, rockfall needing an ability, desert needing equipment, storm/whirlpool needing the airship.
- **Chokepoints between regions**: one or two passes per range. A single narrow pass makes the region feel like a destination.
- Build **loops**: a circuit around a mountain range so the player returns to a hub by a different route; one-way ledges and unlockable shortcuts (a gate opened from the far side) turn the first long trek into a quick return.
- **Secret areas**: hidden grottos behind waterfalls, walls that can be "bombed", gaps in a forest wall, caves with an alternate entrance. Reward with a chest or an NPC.
- **See-but-can't-reach** areas: a plateau visible over a cliff, an island offshore, a tower across a gorge, a town on a mountain. Plants a goal for later and is the strongest driver of curiosity.
- **Airship-only areas**: mountain-ringed valleys, floating or high plateaus, islands, a peak. FF6's WoB/WoR airship (Blackjack/Falcon) opened up such places. [own]
- **Roads**: a main road network linking towns (lighter dirt/cobblestone, wider), with narrower footpaths branching to dead ends and secrets. Make the road meander a bit and follow terrain; let it bridge rivers at one clear point.

### Pacing rules [own]
- Open the map in widening stages: first ~20 percent walkable, then boat, then airship.
- Alternate: dense (forest maze, dungeon entrance) and sparse (open plains) stretches.
- Put a vista moment (a high ledge, a bridge) right after a difficult stretch.
- Give each region a "tell" (colour, music, silhouette) so the player knows where they are from a single glance.

---

## 4. JRPG town anatomy

### Standard contents
- **[src]** FF1's Cornelia: inn, item shop, weapon shop, armour shop, church, white and black magic vendors, central fountain. Services are commonly clustered near the town entrance or centre for quick restock and healing; the inn, pub and weapon shop often share a district. Open bazaars and street vendors can replace interior shops to cut workload. In FF6, weapon and armour can share a building, while item shops are always separate. Towns should reflect their surroundings and culture.
- **[own]** Full checklist: inn, item shop, weapon shop, armour shop, magic shop, church/temple/save point, elder's/mayor's house, tavern, well, fountain/plaza, docks, farms/fields, castle or manor, walls and gates, stables, blacksmith, library, school, general-store, fortune teller, pet-owner houses, hidden-room houses, secret basements, a "locked house" needing a key.

### Layout [own]
- 1 main street (road enters from one side) with a plaza in the middle (fountain, well, notice board, tree).
- Key services nearest the entrance: inn, item shop. Shops adjoin the plaza.
- Elder/castle/temple at the far end ("end of the road" focal building).
- Houses flank the sides with small yards, fences, gardens, laundry lines, barrels, crates.
- Size: 1 to 2 screens, at 48 px tiles ~ 30 x 24 tiles; capitals 3 x 2 screens.
- Winding, slightly irregular streets (not a pure grid); a few dead-end alleys with an NPC or chest.
- 8 to 15 buildings for a village, 20 to 35 for a city, with 12 to 25 NPCs.
- Entrances: an arch or gate with 2 guards; walls only in cities.
- Interiors: separate small maps with a standard counter + shopkeeper at the top.

### Regional variants [own]
- **Desert oasis:** adobe/sandstone flat roofs, palm trees, central water pool, tents/bazaar, no fences, shaded awnings, a caravan stop, camels.
- **Snow village:** stacked log cabins, steam from chimneys, firewood stacks, frozen pond, big hearth inn, snowdrifts.
- **Port:** piers, boats, crates, lighthouse, fishermen, market, warehouses, an inn with a rowdy tavern.
- **Castle town:** walls, a gate, tiered streets, castle on a hill, barracks, a market square, an arena.
- **Farming village:** windmill, barns, fields around, scarecrow, wells, hay stacks, mill, low fences.
- **Forest village:** treehouses, bridges, ladders, lanterns, mushroom/stump houses, hidden entrances.
- **Cosmos-themed:** a university town (library, observatory, planetarium), a spaceport or rocket yard town, a cave settlement of astronomers, a "pale blue dot" shrine.

---

## 5. Landmarks that read from the Mode 7 flyover

### Design rules [own]
- Upright sprites in Mode 7 show a clear silhouette against the ground plane: **tall, thin, and high-contrast** works best. A wide, low building disappears.
- Make silhouettes unique per landmark (spire, dome, ring, tilted, forked). Add a coloured accent (a lit window, beacon, aura) visible at long range.
- Add **drop shadows** as flattened dark shapes on the ground, offset in the global light direction. A shadow sells height more than anything else in Mode 7.
- Use **animation sparingly** (smoke, a beacon blink, swirling clouds, rotating dish) as a "something lives here" cue.
- Place landmarks at **sight-line nodes**: ends of rivers, tops of ridges, centres of plains, coast capes.
- Keep a clear space around each (a bare ring of ground) so it stands out.
- Spread: roughly 1 major landmark per 4 to 6 screens, 1 minor per 2.

### Generic landmark list [own]
Mountain spires with snow caps, a lone pine/world tree, volcano with smoke plume, giant statue, lighthouse, windmill, castle keep with banners, pagoda/temple tower, floating rock, ring-shaped standing stones, a crater, giant skeleton ribs, a broken bridge or aqueduct.

### Cosmos / Sagan-themed ideas [own, creative]
- **Radio telescope array** (a field of white dishes, one tilting, in a desert valley; a Very Large Array style Y-formation reads from the air).
- **Observatory dome on a peak**, with a slit and a beam of light at night.
- **Rocket on a gantry/launchpad** with exhaust plume; a derelict one half buried in dunes.
- **Voyager Golden Record monument:** a huge gold disc standing on edge in a plain.
- **Library of Alexandria:** a colonnaded coastal complex with a tall lighthouse (Pharos) beside it. Lighthouse and library together makes a great port-city silhouette.
- **Stonehenge / astronomical alignment:** circle of standing stones, with a sun-beam line through them at dusk; Mayan observatory step-pyramid (El Caracol-like).
- **Cosmic calendar** monument: a 12-segment ring.
- **Pale blue dot** shrine: one tiny bright pixel on a tall dark spire.
- **Orrery:** a giant brass planetary model in a courtyard, with rotating planets (animated).
- **Arecibo-style dish in a crater/sinkhole** with a suspended platform.
- **Space elevator / tether** rising out of the clouds; ringed tower visible everywhere (a "world axis" for navigation).
- **Impact crater with a meteorite**, a glassy desert field, a strange monolith.
- **Dandelion-seed/Pioneer plaque obelisk**, a tree with seed pods that look like stars.

---

## Actionable summary
1. Paint geography top-down from physics: mountain spine, then rivers to sea, rain-shadow desert on the lee side, snow at the far edge/altitude.
2. Always put a 3 to 8 tile noisy buffer between biomes; use a river/cliff/road as the border where possible.
3. Cliffs: add 2:1 diagonals, chamfered outer corners, 3+ variants per edge, mixed heights, rubble aprons, broken rims, and free-placed decor sprites.
4. One light direction (upper-left, shadows lower-right); cool shadows, warm highlights; bake shadows for tall objects.
5. One town or landmark every 3 to 5 screens; a minor point of interest every 1 to 2; add loops, shortcuts, see-but-can't-reach spots and airship-only valleys.
6. Towns: entrance, plaza, service cluster near entrance, elder/temple at the far end, region-specific materials.
7. Flyover landmarks: tall, thin, unique silhouettes with ground shadows and a clear ring of empty space.
