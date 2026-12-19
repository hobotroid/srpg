# Mode 7 with height: design

## Intent

What the user said:

- When flying in Mode 7, they can't see the Ship of the Imagination parked on the map.
- "The mode7 version of any map should be an active version of the current map and everything that's on it."
- "If there are objects on the map that have height, they should have height in mode7 as well." They want some
  height in Mode 7 instead of everything being flat.

They were shown three looks, as mock-ups made from the real overworld and art:

- **A.** The pictures stand up and turn to face you.
- **B.** Pop-up cutouts, fixed and facing south.
- **C.** Crossed cutouts: three copies in a fixed star.

They chose **A**, "but make it easy to try C as well after". The mock-ups are in the scratchpad
(`.../scratchpad/m7/mode7_ideas.png`), and the throwaway Godot script that made them is
`.../scratchpad/m7/proj/m7mock.gd`.

How flight works today (`World/FlightScreen.cs`):

- At takeoff it draws a picture of the map's tile layers, with every object hidden, and lays it on a flat ground plane.
- The airship and its shadow are the only sprites.
- So the ship, the people and the chests never appear. The trees, the castle and the big tree are painted flat.

## Goals

- **Everything on the map appears in flight, where it really is.** This covers:
  - the Ship of the Imagination, only when it is parked on this map;
  - the people;
  - the chests, open or closed as they are on the map;
  - the tall parts of the landscape: the trees, the castle and the big tree.
- **Things with height stand up at their real size.** One map pixel is one unit in flight, the same scale as today's
  ground. The ship stands 432 px tall, the big tree 288, the castle 96, and a small tree, a person or a chest 48.
- **Look A** is what the player gets. **Look C** is one key away while flying, in debug builds, so the two can be
  compared.
- **It works for any map you can fly over.** Nothing in the code is specific to the overworld: it reads the map's tile
  marks and its objects.
- **The flight follows the live map.** Standing things follow their objects every frame, so anything that changes
  on the map shows up in flight. That includes a box opened, or someone who walks later.

## Non-goals

- Real 3D models. For example, the ship built as an actual 3D dandelion.
- Hills and valleys in the ground itself.
- Making people walk. Nobody moves on the map today, because NPC "wander" was never written. The flight simply
  follows them if they ever do.
- Flying from maps other than the overworld. Only the overworld has the airship. Marking other maps' tall tiles
  waits until one becomes flyable.
- Look B.
- Any change to landing (the red shadow, the no-landing zone, where the party is put down).

## Anti-goals

These would make it a failure even if it technically works:

- a standing thing floating above the ground or sinking into it;
- a tall thing shown twice, once standing and once still painted on the ground;
- bare black holes in the ground where a tall thing used to be painted;
- losing sight of the airship behind something tall for more than a moment;
- a change to how flying feels anywhere you aren't near a tall thing.

## What the player sees

### The ground

- **Flat tiles stay on the ground.** This is the map's tiles as today: floor, water, cave mouths.
- **Tall tiles are left off the ground,** because they stand up instead.
- **No holes:** a ground cell left with nothing under a lifted tall tile gets the map's most common floor tile. On the
  overworld that's grass. In the original map there is no floor under the trees or the castle.
- The ground picture is still made once per map and cached, as today, since the tiles never change.

### Standing things

Each one is drawn upright, with its picture's bottom edge on the ground at the line where it stands on the map. It has
a soft dark oval shadow on the ground under it, like the mock-ups.

- **Tall tile groups:** the trees, the castle and the big tree.
  - The picture is the group's cells from every tile layer, drawn together.
  - It stands on the bottom edge of the group's lowest row.
  - Its height is rows × 48.
- **Map objects that have a picture,** drawn as the map shows them right now.
  - **The rule:** any object in the map's Actors that is visible and has a visible picture. That is a Sprite2D, or a
    character's current animation frame. It's a rule, not a list, so other maps' props, pickups and movables stand up
    too.
  - **Lying flat:** an object type whose picture lies flat on the floor can say so and stays on the ground. The only
    one today is the bridge's floor display, and it is not on a flyable map.
  - **On the overworld** this means:
    - the ship (`ship_outside.png`);
    - chests (closed or open);
    - people.
  - **Where it stands:** on the bottom edge of its picture as drawn on the map.
    - For the ship that is the picture's bottom row, where its feet are: map y = top + 432, not its sort line at 358.
    - The ship's picture already has a shadow painted at its feet, so it gets no extra oval.
- **Not shown:**
  - invisible markers: portals, the player start, NPC spawn points;
  - the party, who are in the airship;
  - the parked airship, because it is the one flying.

  Today's airship sprite and its shadow are unchanged.

### Look A: face you (the default)

Every standing thing turns about its upright axis to face the camera. It never tilts. This is Godot's fixed-Y
billboard.

### Look C: crossed

- **Tall tile groups and the ship** are three copies of their picture crossed at 0°, 60° and 120° around their
  upright centre line. The copies are fixed in the world.
- **People and chests** still face you, as in A. They are flat-fronted, and crossing them looks wrong.

### The switch (debug builds only)

- **While flying,** the **L** key flips between A and C at once.
- **The debug menu** gets a line "Flight look: face you" / "Flight look: crossed", which flips it too. It sits in the
  maps box, next to "Random fights".
- The choice lasts until the game quits.
- **Release builds** always use A, and L does nothing.

### Seeing the airship

A standing thing between the camera and the airship turns see-through (about 35% opaque) while it is in the way, so
the airship is never hidden. The camera trails a few hundred pixels behind, so this happens whenever you fly close past
the big tree or the ship.

### Bumping into tall things

- **The airship can't fly into a standing thing that reaches higher than the airship's bottom.**
  - The airship's altitude is the centre of its 48 px sprite, so its bottom is altitude − 24.
  - A thing blocks when altitude − 24 < its height.
- **The tick's move is refused whole**, like a step into a wall on the walking map: no sliding along the thing.
  - The same tick's turning, climbing and descending still happen.
- **Each standing thing's footprint** is a circle at the middle of its base, with a radius of half its picture width.
  - It turns to face you, so it takes the same room from every side.
  - For the big tree that means its canopy's width: you can't fly under a canopy in this look.
  - The airship's footprint is a circle of radius 24, its half-size.
- **A move is refused only if it brings the airship deeper into a footprint.** So an airship that takes off
  overlapping one can always fly out.
- **Descending is refused onto a thing:** you can't descend onto a thing that would then reach the airship; you climb
  out freely.
- **In practice,** with the altitude between 100 and 400:
  - only the big tree (288, blocking below altitude 312), the ship (432, always) and the castle (96, blocking below
    altitude 120) can be bumped;
  - you always fly around the ship;
  - people, chests and small trees are all lower than the airship can fly.

## How a tile is known to be tall

- **The tile mark.** The tileset (`maps/tileset_48grid.tres`, source 1) gets a per-tile custom data value `tall` (bool),
  false by default.
- **Tiles marked now** (atlas coordinates on `assets/tileset.png`):
  - the small tree (2,0);
  - the castle (16,0) and (16,1);
  - the big tree, all 30 tiles from (6,23) to (10,28).

  These are every tall tile the overworld uses. A tile used on a later flyable map gets marked then.
- **Which layers.** Tall tiles are lifted from every tile layer, "Over Player" included: that layer holds the big
  tree's canopy and the castle's top.
- **One thing or several.** Tall tiles in neighbouring cells form one thing when they sit in the same arrangement as in
  the tileset. That means the cell to the right holds the next tile to the right in the tileset, and the cell below
  holds the tile below.
  - The layers don't matter. Tall tiles in one cell, on different layers, always belong to the same thing.
  - The big tree's 5×6 tiles are one thing, and so are the castle's two.
  - A row of the same tree tile is seven separate trees.
- **The picture** draws the thing's tall tiles in layer order. Non-tall tiles in those cells stay on the ground.
- **The fill.** A ground cell is filled only if no flat tile is left on it in any layer. The fill is the most common
  tile on the map's first tile layer (its floor layer), counted per map.
- **The big tree's trunk.** On the overworld map, one tile of the trunk was never placed: (8,28) at cell (20,6), where
  grass shows. It gets placed, on the "above ground" layer. This also completes the trunk on the walking map, which
  is clearly what the art intended.

## Approaches

- **A. Stand up and face you.** Picked.
  - Things always look like their map art and never go paper-thin, and it needs no new art.
  - The catch: big things turn with you as you circle them.
- **B. Pop-up cutouts (fixed, facing south).** Rejected: side-on they go paper-thin, as the ship and tree did in the
  mock-up.
- **C. Crossed cutouts.** Kept behind the switch to try.
  - Things look solid from every side without turning.
  - Up close the crossing shows: the ship gets six legs.
- **D. Real 3D models.** Not now: it needs new art for everything.
- **Hills and valleys.** Later, if wanted. It works with any look.

## Calls I made (for the user to check)

1. **Bumping.** The airship can't fly into things taller than it is flying, using round footprints of half the
   picture's width, and it can always fly out of one it starts in. (The user saw this proposed and didn't object.)
2. **The switch** is the L key while flying plus a debug-menu line. It's in debug builds only and lasts until the game
   quits. Release builds use A.
3. **The big tree's missing trunk tile** is placed on the overworld map, which shows on the walking map too.
4. **Only the overworld's tall tiles are marked now.**
5. **See-through:** standing things between the camera and the airship turn see-through.
6. **Shadows:** a soft dark oval under every standing thing, except the ship, which has its own painted shadow.
7. **In look C,** people and chests still face you.
8. **What stands up:** any visible object with a picture stands up, unless its type lies flat. The ship stands on its
   picture's bottom row.
9. **Bump details:** a thing blocks when the airship's bottom is lower than its top. The tick's move is refused whole,
   with no sliding. You can't fly under the big tree's canopy.

## Left to the builder

- **How the code is split.** Keep the pure rules in `Core` with xUnit tests: the grouping of tall tiles, and the bump
  rule (in or next to `FlightModel`). Put the Godot side in or beside `FlightScreen`.
- **How each object's current picture is read:** a Sprite2D child, or a MapCharacter's current frame.
- **The shadow's exact size and darkness**, and the exact see-through amount.
- **Tests:**
  - xUnit for the rules.
  - FlightSmoke, headless, for what stands where and in which look, the switch, and bumping. Pictures are blank
    headless, so check the nodes and their positions, not the pixels.
  - UiShots, windowed on the second monitor (`--position 3200,360`), for shots of A and C from the mock-ups' three
    viewpoints.
