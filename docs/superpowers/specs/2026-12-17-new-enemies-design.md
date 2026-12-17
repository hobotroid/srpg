# New enemies — design

Status: approved in conversation ("sounds good"), with two additions: all bosses on a test map, and every
encounter startable from the debug menu.

## Intent

Start filling the game with its real cast, in the art style it should have. Six creatures already drawn in
`assets/tileset.png` become fightable enemies, each with its own animation. The user tests them in the
exported debug build.

## The six

Names: where the 2012 data already names a creature, that name is used (the user's instruction). Flitch and
Moon Pig had no data, so they take the user's names.

| Tileset art (48-px grid: col, row) | Id / name in game | Kind | Animation |
|---|---|---|---|
| TV-head turtle, (6,10) 144×96 | `tvrtle` / **TVrtle** (exists) | regular | Attack "broadcast blast": its TV screen flares and lights a cone in front of it (to the right, towards the party). |
| Yellow bird, (0,10) 96×96; purple bird, (6,12) 96×96 | `chickitten` / **Chickitten** (exists, yellow); new `chickitten_purple` / **Chickitten** | regular | Idle: hops in place. |
| Hot-dog dogs, (8,12) and (9,12) 48×96 each | `dogs` / **Weener Weeners** (exists) | regular | Idle: alternates flaccid / erect (the two existing frames). |
| Nude slumped man, (0,12) 240×192 | `maymum` / **Maymum Bebek** (exists, Type boss) | boss | Idle: slowly, relaxed, raises his right hand and gestures at the party, then lowers it. |
| Floating saw-crotch man, (10,12) 288×240 | new `flitch` / **Flitch** | boss | Idle: floats (gentle bob). Attack: crotch saw spins, and he swipes with an arm. |
| Many-legged pig, (9,7) 192×96 | new `moon_pig` / **Moon Pig** | boss | Idle: scuttles rapidly back and forth, its little legs busily moving. |

Exact rects are the builder's to confirm against the sheet; the grid positions above come from a labelled
view of the sheet.

## Goals

- Each creature fights correctly as an enemy: appears, animates, attacks, takes hits, dies (master's death
  slide works on any frame).
- The animations above, drawn as new frames.
- Regular enemies show up in random fights on the overworld (mode7).
- Bosses are reachable in normal play, and all of them are on one test map.
- The debug menu starts any of these fights directly.

## Non-goals

- Balancing. *(My call.)* Where the 2012 data has stats (TVrtle, Chickitten, Weener Weeners, Maymum
  Bebek's HP 5000), they stay, as the names do. New entries get placeholders: the purple Chickitten copies
  the yellow one; Flitch and Moon Pig get roughly the File Ghost's attack with HP 400–800, Level 6–9.
  Tuning comes later.
- New combat mechanics (status effects, area attacks). The broadcast blast and saw are visuals on a normal
  attack.
- Overworld walking animations for the bosses. On maps they stand still (their idle can play).
- Restyling the creatures' existing art.

## Anti-goals

- Changing how existing fights look or play (the File Ghost, the townsman, the party).
- New frames that clearly clash with the original pixel art (smeared, blurry, off-palette). Every new frame
  is shown to the user as a preview sheet before it goes into the game.

## Art

- New frames are drawn by a generator script (`tools/art/`, Python + PIL, like the row-1 restyle), from the
  existing art: re-posed parts, offset copies, added effects. Rerunnable, so frames can be tweaked.
- They go into the sheet's empty cells: fully transparent and not referenced by any frame resource, map or
  UI tile. If space runs out, the sheet grows taller (new rows at the bottom); existing cells never move
  (every map and frame resource addresses them by position). New regions clip (filter_clip), like the rest.
- Within one animation every frame has the same canvas size, anchored top-left like the existing frames,
  so hops, bobs and scuttles are drawn as offsets inside that canvas and don't jitter. The character's
  Width/Height (used for layout, the hit "pow" and the death slide) stay the size of the creature itself.
- Painted creatures (Maymum, Flitch) are the hardest; new limbs are drawn to match as closely as practical.
- **The user's call, on timing:** once the frames are generated, the work stops and the user previews them
  (each animation's frames side by side, plus animated GIFs) before anything is added to the game. Frames
  they dislike are redrawn (the generator is rerunnable) until they approve; only then does the game
  wiring start.
- Idle motion (hops, bobbing, scuttling) is drawn into the frames on a larger canvas where needed, so
  combat code stays frame-driven.

## Combat

- **Idle:** the `combat` animation loops (it already plays on combat views); new idles are multi-frame
  `combat` animations with their own speeds.
- **Attack:** *(my call)* the enemy still steps forward as now. Then, if its frames have an `attack`
  animation, that plays once at its own frame speed in place of the weapon swing, and the hit lands when it
  ends (as the hit lands after the weapon swing now); then back to `combat` and the step back. Enemies
  without one are unchanged. Pace's instant mode skips it like every other animation.
- The TVrtle's light cone and Flitch's swipe may draw beyond the enemy's normal box; that is fine.
- A boss fights alone. Fight layout must fit the largest boss (Flitch, 288×240) on the enemy side at 4:3
  without overlapping the party or the bottom panel; if today's placement doesn't, the builder adjusts
  enemy placement for large enemies (checked at 4:3 and 16:9). The TVrtle's cone and Flitch's swipe may
  overlap the gap between the sides; they must not cover the party panel.

## Where they appear

- **Random fights on mode7:** the map currently has one fixed group (3 File Ghosts). *(My call.)* It gets
  a list of possible groups, picked with equal odds per fight: the existing ghost group, plus about five
  groups of 1–3 regular enemies, mixed (for example 2 TVrtles; a yellow and a purple Chickitten; Weener
  Weeners and a Chickitten). The pick draws from the fight's random source, not the step counter's, so
  encounter timing is unchanged. Other maps keep their single group; both shapes are supported (a map
  with no list uses its single group).
- **Bosses in the world:** Maymum Bebek in dungeon2; Flitch and Moon Pig on the moon. Each is a visible
  character; talking to them (accept) opens a short line and starts the fight, like the townsman. Beaten,
  they stay gone (the existing defeated-NPC record, which is keyed by map and NPC, so beating a boss on the
  test map doesn't remove it from its real map).
- *(My call.)* On maps a boss is drawn with its combat art at full size, standing still (its idle may
  play), with a collision box at its base sized so it blocks without filling the room.
- **Test map:** the existing `test` map gets all three bosses standing in a row near the arrival point,
  same behaviour, so the user can walk from one to the next. Defeated ones stay gone until a new game.

## Debug menu

- A "Fight…" item (after the random-fights switch) opens a list:
  - every enemy alone (all six, plus the File Ghost and townsman);
  - every random group defined on any map (named by map and members).
  Accept starts that fight at once (the pixelate plays as usual). Cancel goes back to the menu.
- *(My call.)* Fights from the menu have no map character behind them, so winning one never marks a boss
  defeated. The group list is gathered by loading each map's encounter data in the debug build.
- Two entries can share a name (the two Chickittens), so list entries show the id too.
- Works in debug builds only, like the rest of the menu.

## Checks

- Data: every new enemy loads, has `combat` frames (and `attack` where specified), clips its sheet regions
  (filter_clip), and its rects fall on drawn pixels.
- Combat: an enemy with an `attack` animation plays it on attack and returns to `combat`; one without
  still uses the weapon swing. Each of the six can be fought to a win with the debug menu's "Win now".
- Encounters: mode7 picks among its groups; the pick follows the encounter random source.
- Debug menu: "Fight…" lists every enemy and every map group, and each entry starts that fight.
- Maps: the test map and the boss maps hold the bosses, each starting its fight.
- Screenshots: each enemy idle and attacking, at 16:9, for the user to judge.

## Left to the builder

- Exact frame counts, timings and canvas sizes for each animation.
- The data shape for map encounter groups.
- How the "Fight…" list is laid out inside the debug screen (sub-list in the maps box, or its own box).
- The bosses' one-line dialogs (placeholders in the game's tone are fine).
- Where exactly on dungeon2, the moon and the test map they stand.
