# Where things stand (19 December 2026)

Everything below is merged into `master` and pushed. The design doc and plan for each piece are in
`docs/superpowers/`.

## Done

**The faithful port of the 2012 game** is finished: Plans 1 to 4 of
[the port's design](superpowers/specs/2026-12-16-godot-port-design.md). They cover:
- walking the maps, with dialog, boxes, items and the shop screen;
- the menu screens;
- combat;
- the Mode 7 airship flight;
- random encounters;
- the debug overlay.

**Added since:**
- **Widescreen at any resolution.** The game always shows 480 art pixels from top to bottom, drawn at the window's
  full resolution, so a wider window shows more of the map. Menus and dialogs stay in a centred 640 × 480 frame.
- **Debug tools.** These are the D menu, a debug menu in fights, the collision view, layer switches and a free camera.
  Map exits are marked, and random fights can be switched off.
- **Music and the fight transition.** `assets/audio/gypsy.mp3` plays; it starts off and M switches it. Fights begin
  with a pixelated transition.
- **Fixes.** The crash on quit is fixed, and so are the lines that bled into sprites cut from the sheets.
- **Six creatures from the tileset fight with their own animations,** idles for all and attacks for TVrtle and
  Flitch:
  - TVrtle;
  - the yellow and purple Chickittens;
  - Weener Weeners;
  - the bosses Maymum Bebek, Flitch and the Moon Pig.

  The bosses stand on `dungeon2`, the moon and the `test` map. The D menu's `Fight…` starts any of them.
- **Character art** has moved out of the tileset into `assets/characters/`.
- **Tileset row 1** (grass, forest and water) is redrawn in the style of rows 11 and down.
- **The Ship of the Imagination**, after *Cosmos*:
  - It stands on the moon. Its long bridge is dark and blue, with random fights, until it is powered.
  - Three ATOMIC ENERGY DISCS power it: Flitch and the Moon Pig each drop one, and one lies hidden on the moon.
  - Once it's powered, the console offers "Where to?" (the moon or the overworld), Rest and Leave.
- **Mode 7 with height.**
  - Flight shows the map with everything on it. Tall tiles and objects, the parked Ship of the Imagination among
    them, stand up as cards.
  - The airship bumps into things taller than it is flying, and things in the way turn see-through.
  - The default look, "face you", is look A. The crossed look C can be tried through the debug switch.
  - The airship takes off and lands.
  - Landing is allowed right next to the ship.
- **The new overworld** is the overnight world prototype (`docs/art/world/`) put into the game, from the
  write-up's option (a).
  - Its size is 20 × 20 screens (17088 × 9600 px), with Lumen, Cosmopolis, Halcyon, Sabaa, Hoarfrost, Elmwood,
    Cinder and Mire, the climb, the volcano and more.
  - `tools/art/world_export.py` writes it to `assets/world/world/`, and `maps/overworld.tscn` shows it.
  - Get there with D, then `overworld`. You start on Lumen's plaza with the airship beside you.
  - Raised land, the D menu's last item, lifts the ground by the height map in flight. D opens the menu in flight
    too. It is off by default.

## Open

- **The new overworld awaits the user's verdict.** Screenshots of six regions (flat and raised) and six towns on foot
  were sent. The world session is waiting for the user's OK before polishing anything. Known rough spots:
  - with raised land, cliffs facing east or west show vertical bands;
  - from the air, the ground right under the airship looks a little soft;
  - doors don't open, and there are no NPCs or random fights there yet;
  - no portal leads there: only the debug menu does;
  - it adds about 60 MB of art to the repo.
- **The world write-up's other questions** ([WORLD.md](art/world/WORLD.md), "Questions for you"):
  - keep Mode 7 flat, or make raised land the normal look;
  - which of the game's existing places the new world should hold, and where the player starts (for now Lumen, at
    the foot of the climb);
  - which placeholder names to keep.

  Its "known weak spots" list says what the prototype still lacks, such as hand-placed towns, interiors, roads,
  rivers and lava.
- **"Where to?" has one destination.** The user asked for one place for now: whichever of the moon and the
  overworld the ship isn't at.
- **Left out of the port on purpose, and not done yet:**
  - a working shop economy (the user said to leave the shop as it is for now);
  - saving and loading;
  - new story, maps and characters.
- **Cleanups put off:** each plan's `*-notes.md` lists small ones under "Small cleanups left".

## Branches

`git branch --no-merged master` lists only `as3` (the 2012 Flash original) and `flashpunk` (a 2013 rewrite), which
stay out of master. Any other local branches and worktrees are left over from finished work.
