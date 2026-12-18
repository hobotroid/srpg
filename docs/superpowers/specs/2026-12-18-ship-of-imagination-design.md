# The Ship of the Imagination — design

## Intent

Saganrpg's hero is Carl, and his spell is "Millions and Millions!". The game's Sagan theme gets a signature place: the
Ship of the Imagination from the 1980 series *Cosmos*. In the show, Sagan travels the universe in it. It looks like a
dandelion seed: a ball of fine filaments on a stalk. Inside is a dim bridge with a curved, glowing console and a great
window onto space.

The player earns the ship. It stands on the moon, infested and dark. Three ATOMIC ENERGY DISCS power it up: two are
carried by the moon's bosses, and one is hidden. Once it is powered, it is the player's ship and flies them between the
moon and the overworld.

## What the player sees and does

1. **On the moon** a large dandelion-seed ship stands on the surface. Walking into the door at its base takes you
   inside.
2. **The bridge** is a dim, rounded room. A curved console stands in front of a huge window, with stars drifting slowly
   past it. Until the ship is powered:
   - the console is dark;
   - random fights happen as you walk around the bridge.
3. **The console, before power-up.** Using it says how many discs it still needs, for example:
   - "The console is dark. It needs 3 ATOMIC ENERGY DISCS."
   - "It needs 1 more ATOMIC ENERGY DISC."
4. **The discs.** There are three, and each can be had once:
   - **Flitch:** beating him on the moon gives you one: "Flitch dropped an ATOMIC ENERGY DISC!" The game already
     removes a beaten boss from the map, so his disc can't be collected twice.
   - **The Moon Pig:** gives the second the same way.
   - **The hidden disc:** lies far out on the moon, away from the bosses, with a faint glint. Walk up to it and press X:
     "You found an ATOMIC ENERGY DISC!"

   Discs are an inventory item and stack ("ATOMIC ENERGY DISC ×2").
5. **Power-up.** Using the console with all three discs plays a short scene: the discs slot in, the bridge lights come
   up, the console lights, and a message reads: "The Ship of the Imagination hums to life. It's yours." The discs are
   used up. From then on:
   - there are no random fights aboard;
   - the console opens a menu: "Where to?", then Rest, then Leave.
6. **"Where to?"** offers one place: whichever of the moon and the overworld the ship is not at.
   - Choosing it plays a short star-streak transition, and you are still aboard. The ship has landed at the other place.
   - Walking out of the door now puts you beside the ship there.
   - On the overworld the ship stands at a fixed landing spot. From there, "Where to?" offers "The moon".
7. **Rest** works like the airship's: everyone is restored, with "You rest aboard the ship. Everyone feels better."
8. **Debug menu:**
   - the ship is in the Maps list;
   - a "Power the ship" choice gives the after-power-up state without collecting discs, so it can be tested quickly.

## Goals

- The ship is a place of its own, with a moon entrance, the bridge, three discs, the power-up and two-way travel.
- It looks like it belongs in the game:
  - **Tiles** are drawn in the style of the moon and airplane tiles: soft, smooth shading, muted colours, clean rounded
    shapes and quiet texture.
  - **Big pieces** are drawn with the detail and shading of the bosses (Flitch, Maymum, the Moon Pig), with dark
    outlines. That means the ship's outside, the console and the disc.
- Art is previewed and approved before it goes into the game, like the enemy frames were.

## Non-goals

- **Saving.** The game has no save system yet. The discs, the powered ship and where it stands last until you quit,
  like beaten bosses and opened boxes do today.
- **More destinations.** "Where to?" is built as a menu so places can be added later, but it holds one place for now.
- **New enemies.** Fights aboard use creatures the game already has.
- Music, and story beyond the lines above.

## Anti-goals

- Art that looks pasted in from another game or style.
- Copying anything from *Cosmos*. The ship and its bridge are new drawings inspired by the show's design. All text is
  the game's own, with no quotes from the series.
- A way to get the ship's state stuck or broken, for example:
  - the ship landed somewhere you can't reach it;
  - the discs lost before power-up;
  - the console offering travel before power-up;
  - two ships at once.

## Constraints

- **Stack:** Godot 4.8 .NET with C#. Game rules go in `Core/` as plain C# with xUnit tests, as the rest of the game
  does.
  - The build has 0 warnings.
  - The 128 unit tests and the 8 check scenes keep passing.
  - A debug build is exported to `build/windows` when it's done.
- **Where the art goes**, following the rule from the tileset split:
  - The bridge's floor and wall *tiles* go in `assets/tileset.png`. They are appended below its current 816×2352 and
    added to the 48-px TileSet.
  - The big pieces are their own image files: the ship's outside, the console (dark and lit), the window's starfield
    and the disc.
- **Game state:**
  - The ship's state lives on `Game`, like `AirshipSpot` and `DefeatedNpcs`: whether it is powered, and where it stands
    (moon or overworld).
  - `NewGame` resets it.
- **Inventory:** discs are an item like the others in `data/items`.

## Approaches

1. **The bridge is a map of its own, like the airplane.** On the moon, the ship is a big object with a door. The game
   remembers the discs and the ship's state the way it remembers beaten bosses, opened boxes and where the airship is.
   The bridge gets its own random fights, which power-up switches off. **Chosen.**
2. **The bridge as a room on the moon map.** Rejected:
   - the moon's map and rules would carry into the ship;
   - switching fights off for one room needs rules the game doesn't have.
3. **The ship as a vehicle like the airship, boarded from the overworld.** Rejected: the ship has to stand on the moon
   and be earned there first.

## Decided together

- Random fights aboard until the ship is powered.
- Three ATOMIC ENERGY DISCS: Flitch and the Moon Pig each carry one, and one is hidden on the moon.
- Power-up stops the fights, and the ship is yours.
- A "Where to?" menu with one option: the place the ship isn't. The ship moves between the moon and the overworld.
- Art in the style of the moon and airplane tiles and the bosses.

## My calls (Claude's)

- The discs are used up at power-up.
- The console also offers Rest, like the airship.
- After travelling you stay aboard, and the door leads out to the new place.
- Fights aboard use the existing creatures. The final mix is the builder's call, drawn from the groups the overworld
  already uses.
- The debug menu gets a "Power the ship" choice.
- The hidden disc glints, so it can be found on a map this large.
- The ship doesn't appear in the airship's flight view over the overworld. It only shows on the walkable map.
- The window's stars drift slowly. Travel uses a short star-streak transition of its own, not the combat transition.

## Left to the builder

- Exactly where on the moon the ship stands, where on the overworld it lands, and where the hidden disc lies. Show
  each in a preview shot.
- The bridge's layout and size.
- How the power-up scene is timed.
- How the discs are drawn and animated.
- How the art is generated: a script, like `tools/art/enemy_frames.py`.

## Checks

- **Unit tests for the rules:**
  - how many discs the console still needs;
  - power-up only with three discs, and it uses them up;
  - the destination is always the other place;
  - fights aboard stop once the ship is powered.
- **Check scenes:**
  - beating Flitch or the Moon Pig gives one disc, once;
  - the hidden disc can be taken once;
  - the console's text at 0, 1, 2 and 3 discs;
  - power-up stops encounters aboard;
  - travel moves the ship, and the door leads to the right map;
  - `NewGame` resets everything;
  - the debug "Power the ship" choice works.
- **UiShots:**
  - the ship on the moon and on the overworld;
  - the bridge dark and powered;
  - the console menu;
  - the disc on the ground;
  - the disc message.
- The full build, tests and check scenes, then a debug build.

---

## Revision 1: the *Cosmos* bridge (2026-12-18)

### Intent
The user wants the bridge to look like the bridge of the Ship of the Imagination in *Cosmos*. In their words: "try to
replicate it exactly. or as close as you can. and remember to use our existing art style". They sent four photos of
the set. They also want the ship big: "extend the ship so it is longer and scrolls back ... we want this ship to be
big". This replaces the bridge's look and layout. What the bridge does (fights, discs, console, travel, door) stays
as it is.

### What the player sees (approved as a mock-up; drawn by `tools/art/bridge_art.py`)
- **A long, tall hall**, 15 tiles wide. From the door you see the galaxy pentagon and the hall running north. The
  console and the screen are about a screen further on, and the camera scrolls to them.
- **The far wall (north).** A deep, pale, bevelled surround holds a big viewscreen. The screen is a wide, irregular
  hexagon. Above it are an arch, a crossbeam, and ribs that converge on the apex.
- **The side walls.** They are splayed so their inner faces show. Bowed ribs, one every 2 tiles, lean toward the
  screen, cables hang in the panels between them, and a low bench runs along the foot.
- **The floor.** Pale and faceted, with seams converging on the console and a pool of light around it.
- **The console.** One angular desk with a dark hexagonal top, coloured lamps and a teal display. The white
  high-backed chair stands just south of it on a round base, facing the screen. Desk and chair are one object and
  both block. Bumping either one is "using the console", with the same texts and behaviour as before.
- **The pentagon.** A black pentagon floor display with a low pale rim, near the door, holding a spiral galaxy.
  Carl can walk over it; it is drawn under the actors.
- **The door.** In the south wall, under the pentagon's point.
- **Lighting.** Unpowered, the bridge is the dim **blue** set: the console and pentagon are dark, and the screen
  shows faint drifting stars. Powered, it is the **warm** set (peach and salmon): the console's lamps blink, the
  pentagon's galaxy twinkles, and the screen shows the spiral galaxy. The cool lit set from the mock-up is not used.

### Approaches
- **Tiles cut from the room drawn whole (chosen).** This is how the old bridge was made, and every other map is
  tiles. The user can edit the map in Godot, and the lighting swap stays a tile-index swap.
- **One painted picture per lighting, with collision tiles on top.** This is simpler to cut. But the bridge would be
  the only map that isn't tiles, and it couldn't be edited in Godot.
- **Repaint the old layout.** Rejected: it can't get close to the show's hall.

### Decisions
- **Decided with the user:** replicate the show as closely as the top-down view allows; the existing art style; the
  long hall; blue when powered down; the warm set when powered.
- **My calls, stated with the mock-up and not objected to:**
  - the spiral galaxy on the lit screen;
  - the pentagon is walkable;
  - the door in the south wall.
- **Builder's calls:**
  - the exact tile count and tileset rows;
  - how the map's tile data is generated;
  - how the screen picture is layered behind the transparent glass;
  - whether the galaxy fades in during the power-up.

### What it replaces
- The old bridge tiles in tileset rows 49–52, and the old curved console art.
- `tools/art/ship_art.py` stops drawing the bridge and the console. `tools/art/bridge_art.py` draws them now, so
  rerunning either script never undoes the other.
- Tileset rows 0–2351 stay byte-identical.
