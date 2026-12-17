# Saganrpg → Godot port: design

## Intent

Saganrpg is a 2D tile-based RPG Matt wrote in ActionScript 3 (Flex/AIR) around
2011–2012. Flash is dead, and he wants to **pick the game back up and keep
developing it**. This port moves it to Godot so that future work happens in a
modern engine with an editor (maps, UI, data and animation edited visually
rather than hand-rolled in code).

The first milestone is a **faithful port** of the game as it stood on the
`master` branch in November 2012, minus debug hacks, with half-finished pieces
completed just enough to be playable. New features come after, as separate work.

> **Repo layout since Dec 17 2026.** After Plan 3, the repo became Godot-only:
> - the Godot project sits at the repo root, with the xUnit tests in `tests/`;
> - the AS3 game (the Nov 2012 `master`, plus its old builds under `builds/`) lives on the `as3` branch;
> - the one-time importers and the TMX/XML parsers were removed.
>
> In this doc, read `godot/X` as `X`, `godot-tests` as `tests`, and the AS3 paths (`src/`, `maps/*.tmx`, the XML files) as paths on `as3`.

## Goals

- The Nov 2012 game, playable in Godot: walk the maps, talk to NPCs, open boxes,
  use portals and doors, browse the shop, manage equipment, fight turn-based
  encounters, fly the airship.
- All original content carried over: maps, tilesets, sprites, portraits, fonts,
  characters, items, spells and dialog.
- Content lives in Godot-native, editor-friendly forms, so continuing development
  means using Godot's editors, not parsing XML or hand-editing data in code.
- Code organised so it's easy to keep building on (clear scenes per screen /
  system), not a line-by-line transliteration of `Game.as`.

## Non-goals (for this milestone)

- New story, maps, characters or mechanics.
- Music and sound (music loading was commented out in 2012).
- The pixelation transition into combat (commented out in 2012).
- A working shop economy (prices, buy/sell, spending gift cards) — see Decisions.
- Mobile builds. Web export is nice-to-have, not required.
- Porting the third-party AS3 libraries (FlashPunk, Sandy3D, GreenSock, D.eval,
  as3zlib, wumedia, nochump, adobe utils). Godot replaces all of them.
- The unfinished FlashPunk/Ogmo conversion on the `flashpunk` branch.

## Anti-goals

- Losing or altering the original project. The AS3 source, assets and git
  history stay intact, on the `as3` branch and in history.
- Content locked inside code. If a character, item, spell, dialog line or map
  object can only be changed by editing C#, that's a failure.
- A reinterpretation that feels different: same 640×480 view, same pixel art at
  native size, same layering of player vs. map layers, same combat layout and
  menus, same keys.
- Replicating 2012 bugs (listed below) in the name of faithfulness.

## The reference version

- **`master`, tip `798571f` (17 Nov 2012).** Read it with
  `git -c safe.directory=* show master:<path>` (the repo needs that flag
  because of a Windows ownership mismatch).
- The working folder was checked out at `043c3d0` (May 2012) when this was
  written; `saganrpg/` and `saganrpg.rar` are a 2011 snapshot. Both are older —
  reference only.
- `f711465` (Apr 2012) has the last pre-refactor `src/Encounter.as`; useful
  where master is still incomplete (condition checks, item use).
- The `flashpunk` branch (to Jan 2013) has `DoorMapObject.as` — a reference for
  how doors were meant to work.

## Facts about the source (as of `master`)

**App shell**
- `src/Main.mxml` is an AIR `WindowedApplication`, 640×480, title "SRPG". It
  embeds the map/character/item XML, runs `GameGraphics.init()`,
  `GameInput.init()`, `Fonts.init()`, and opens a docked **DebugWindow**
  (Output log tab + Input tab). Game loop: `src/com/lasko/Game.as`, 30 fps timer.
- FlashPunk was added as a library (`src/net/flashpunk/`) but nothing uses it.

**Boot**
- Loads `plane2`. Creates Carl and Phillip Lasko (Phil set to follow Carl; a
  Townsman following Phil is created but not added). Party gets Bomb and
  Nunchucks; Carl equips Nunchucks, Phil equips Pistol (both "L. Hand"). Every
  character also gets "Fists". No forced encounter (commented out on master).

**Graphics**
- `maps/tileset24.png` (24px, 34 per row) and `maps/tileset.png` (48px, 17 per
  row), embedded via `GameGraphics.as`. Character sprites, pointers, combat
  selectors, item frames and portraits are indices into the 48px sheet; UI
  bar end caps are tile 7 of the 24px sheet. `tileset24.png` changed on master
  — use master's copy.
- Pixel fonts: `prstart.ttf`, `prstartk.ttf`, `pixChicago.ttf`,
  `chicago_normal.ttf`, `manaspc.ttf`.

**Maps** (Tiled `.tmx`, uncompressed XML; unchanged on master)
- `plane2` and `mode7` use two tilesets (gid 1 = 24px, gid 3333 = 48px);
  `airplane`, `castle`, `dungeon`, `dungeon2`, `moon` use one 48px tileset at
  gid 1; `test.tmx` has none. Leftovers (`Copy of …`, `map.tmx`) are ignored.
- Master embeds only `plane2` and `mode7`, and `Map.as` sizes maps from a
  `Floor` layer — so on master **only those two load**; the mode7→moon portal
  would crash.
- Connections: `mode7` (overworld: airship, Joshua, Townsman, boxes) ↔ `moon`;
  `castle`, `dungeon`, `dungeon2` → `mode7`; `test` → `castle`. Nothing leads
  into castle/dungeons/test/airplane. `plane2` has a `door` object that master
  never handles.
- Tile layers draw in order; player layers interleave characters; "Over Player"
  layers draw on top. Collision is a **per-layer** `collidable` property plus a
  per-object property. Map property `background` sets a backdrop image
  (`airplane`: `gfx/blue_sky_with_clouds.jpg`).
- Object types handled in `src/Map.as`: `start`, `portal` (`destination`),
  `npc` (`party`, `items` for shops, `movement`, `chase_range`), `box`
  (`contents`, `quantity`), `wall`, `airship`, `plane_trolly`, and any object
  whose `type` is a character id (e.g. `plane_seat`) placed as that character.
  `path`, `grave` commented out.

**Data**
- `characters.xml`: party, townspeople, enemies — stats, frame lists per
  animation label, collision box, portrait, spells, dialog trees, condition
  rules. Master stats: Carl dex 10, str **200** (testing value), mp 50; Phil
  dex 10, str 8, mp 40; Townsman dex **40**; File Ghost 200 HP, dex 10, str 11,
  spell Full Heal, condition HP ≤ 20%.
- `items.xml`: icons, weapon swing/shoot frames with origins/offsets. "Fists"
  is defined in `Item.as` (combat-usable, no animation frames).
- Spells (`Spell.as`): "Millions and Millions!" does **500** damage; Full Heal
  sets HP to max; flat MP cost 10.
- Dangling: `mode7.tmx` has a chasing `type="enemy"` object, `party="rasputin"`
  (no such character); a box holds `item chip` (undefined); Bomb is undefined;
  `phillip lasko` is defined twice (second a stub).

**Dialog and shop**
- Prompt/choice trees; choices `prompt`, `end`, or `encounter`. The NPC named
  `joshua` opens `ShopScreen`, which lists items; buying just opens the list,
  SELL does nothing, items have no prices. Boxes give gift cards (1–8) or
  items, with "You found …" messages; gift cards are never spent.

**Combat** (`src/com/lasko/encounter/`)
- Side view: enemies left, party right, background
  `gfx/plane-fight-background.png`. Bottom panel: cropped party heads with
  HP/SP `UIBar`s (88×8 flat fill + end caps from 24px tile 7, tweened over 1 s,
  cubic easing).
- Menu per party member: **Attack / Science / Things / Pass**, then target
  selection with animated selectors.
- Turn (`Turn.as`): every enemy gets a weapon action that always targets party
  slot 0 (Carl); all party and enemy actions are **shuffled** into one order
  ("until initiative is implemented").
- Attack: hit if `randRange(1,20) < (dex+10) - (target.dex+10) + 10`; damage
  `randRange(str+10, 2*(str+10))`. Weapon animation, hit shake, bar update,
  death + death animation when HP hits 0.
- Science (spells): implemented — deducts MP, applies effect, shake, death.
- Things (items): `CombatActionItem.executeChild` is **empty** and never calls
  back (choosing an item hangs the turn).
- Pass: does nothing.
- End: win detection → "You've done it!" → "You got stuff!" → back to the map.
  **No lose detection.** Condition rules exist (`Turn.endCheck`,
  `CombatCondition`) but are **never called**; only `change_frame` was ever
  implemented.

**On the map**
- Movement on arrows; random-encounter counter ticks once per frame of
  held movement and resets to 100–200, but the trigger is **commented out** —
  only the debug `R` key forces one (3 × File Ghost).
- Phil's follow state is set, but only party leaders are drawn, so **Phil
  never appears on the map**.
- Mode 7: `startMode7` renders the map to a bitmap and opens `Awesome.as`
  (Sandy3D test; arrows + PageUp/PageDown). Airship/shadow sprites built but
  unused; `endMode7` never called — you can't land.
- Character screen (P): EQUIPMENT / SCIENCE / ITEM / EXIT; SCIENCE and ITEM
  only open the character list.

**Input** (`src/com/lasko/input/GameInput*.as`) — one active context at a
time (map, screen/menu, encounter). Action keys fire on key-up; arrows polled.
- Arrows: move / menu navigation. **X** accept, **Z** cancel/back, **P**
  character screen, **F** fullscreen.
- Combat targeting: Up/Down cycle targets, Left/Right switch enemy/ally side,
  X confirm, Z back.
- Debug: **R** force encounter, **C** collision view, **D** debug draw, **0–9**
  toggle layers, **Numpad 4/6/8/5** scroll, **Space** step.

**Master bugs not to replicate**
- `Encounter.STATE_EXECUTING_TURN == STATE_CHOOSING_TARGET` (both 0).
- `CombatActionSpell`'s constructor is misnamed `CombatActionWeapon`.
- Death/turn-finish checks only look at the last target of multi-target
  actions.
- Enemies stop attacking once party slot 0 is dead.

## Approaches considered

| Approach | Trade-off |
|---|---|
| Haxe + OpenFL | Near line-for-line port (Flash API clone). Keeps the hand-rolled engine; niche language and community. |
| Phaser + TypeScript | Mainstream, browser-native, reads Tiled maps. Logic carries over, rendering/UI rewritten; still a code-only workflow. |
| **Godot (chosen)** | Full editor for maps, UI, data and animation; strong 2D and easy 3D for Mode 7; desktop + web export. Least original code survives — a rebuild using the old game as the blueprint. |

Matt picked **Godot** because he wants to keep developing the game and would
rather work in an engine with an editor than keep hand-writing the engine. He
picked **C#** over GDScript (closer to AS3; he accepted the weaker web-export
story), and **faithful port of `master`** over a looser rebuild.

## Decisions

Matt's:
- **Engine:** Godot 4.8 .NET, installed at
  `D:\dev\Godot_v4.8-stable_mono_win64\` (`…_console.exe` for CLI/headless).
- **Language:** C#.
- **Reference:** `master` (Nov 2012).
- **Plane exit:** the `plane2` door leads to the `mode7` overworld.
- **Maps:** import *all* real maps (`plane2`, `mode7`, `moon`, `airplane`,
  `castle`, `dungeon`, `dungeon2`, `test`) and wire them into the world as
  sensibly as possible.
- **Carl's str 200 was a testing value** — revert it.
- **Shop stays as it was** (lists items; no prices, no working buy/sell).

My calls (Matt can overturn any of these):
- **.NET:** whichever .NET the Godot 4.8 C# template targets (SDKs 7, 9, 11
  are installed).
- **Location:** new Godot project in `godot/` inside this repo, on a new
  `godot-port` branch made from `master`. Original files untouched. Godot/.NET
  build output (`.godot/`, `godot/bin`, `godot/obj`) git-ignored.
- **Maps: one-time import, then edit in Godot.** Convert each `.tmx` into a
  scene with `TileMapLayer` nodes (Tiled importer plugin such as YATI, or a
  one-off import tool — builder's choice; a GDScript editor plugin used only
  for import is fine). After import the Godot scenes are the source of truth;
  `.tmx` is archival. Map size comes from the largest layer, not `Floor`;
  `test.tmx` gets the 48px tileset. Map objects become instanced scenes
  (Portal, Door, NPC, Box, Wall, Airship, Prop, PlayerStart) with exported
  properties set in the inspector. A Door is a portal with a door sprite.
- **Wiring the maps:** keep every existing portal; plane door → `mode7`. Add
  entrance portals on `mode7` for `castle`, `dungeon` and `airplane` at
  plausible spots, a link `dungeon` → `dungeon2`, and `castle` → `test`.
  Arrival at each map's `start` object or the matching return portal.
- **Data: XML → Godot custom Resources** (C# `[GlobalClass]`: `CharacterData`,
  `ItemData`, `SpellData`, `DialogData`, `ConditionRule`), one `.tres` per
  entry, edited in the inspector; animations become `SpriteFrames` from the
  48px sheet. One-time conversion tool; XML archival afterwards. Fists becomes
  a normal item resource.
- **Condition rules** become structured data (stat, comparison, value or
  percentage → list of actions). Checked at the end of each turn, each rule
  fires **once per encounter**; all three File Ghost actions are implemented
  (invulnerable for 2 turns — blocks damage, still targetable; change frame;
  cast Full Heal).
- **Display:** 640×480 base, nearest-neighbour filtering, integer scaling.
- **Boot:** `plane2`, the master starting party, items and equipment.
- **Combat balance (minimal, so fights can go either way):** Carl str → 8 like
  Phil. Party vs File Ghost is already even on master (45% each way). Townsman
  dex 40 → 10 so the party can hit him. Keep "Millions and Millions!" at 500
  and MP cost 10 as on master. All numbers live in resources for retuning.
- **Enemy turns:** each living enemy attacks a **random living** party member
  with its equipped weapon (fixes the slot-0 bug). Action order stays
  **shuffled** each turn, as on master.
- **Items in combat ("Things"):** implemented — an item with an effect
  applies it and is consumed; items with no effect (Bomb, Chip placeholders,
  Nunchucks) aren't selectable there.
- **Combat end:** win as on master (both dialogs, back to the map). Lose
  (added): all party dead → simple game-over screen → reload `plane2`.
- **Random encounters:** turned back on with master's rule, since master had the trigger commented out:
  - a fight starts after 100–199 ticks of a held arrow, and walking into a wall counts;
  - the enemies are 3 × File Ghost.

  Encounters happen only on maps whose `EncounterParty` (an editor field on the map) is set. At the start that's `mode7`, `dungeon` and `dungeon2`. Debug `R` still forces one anywhere. *(Changed Dec 17 2026; was "a project setting, on everywhere".)*
- **Recovery (added Dec 17 2026):** HP and MP still never regenerate. Using the airship on the ground offers **Fly / Rest / Leave**:
  - Rest restores every member to full HP and MP, dead ones included.
  - The airship's dialog is a `DialogData` resource.
- **Party following:** Phil (and any other party members) visibly follow the
  leader on the map — the 2012 intent, never finished.
- **Dangling data:** placeholder Bomb and Chip items; drop the duplicate
  `phillip lasko`; leave the `rasputin` enemy object out until it has a
  character.
- **Mode 7:** a 3D scene — the map rendered to a texture on a ground plane,
  tilted perspective camera, airship sprite + shadow as billboards. Keyboard
  only (Dec 17 2026: `Awesome.as` turned with the mouse):
  - Up/Down fly forward and back, and Left/Right turn.
  - PageUp/PageDown change altitude, as `Awesome.as` did.
  - X lands.

  Landing puts the airship and the party at that spot on the map (completing `endMode7`).
- **Input:** Godot input map with master's keys: `move_*` (arrows), `accept`
  (X), `cancel` (Z), `menu` (P), `fullscreen` (F), `fly_up`/`fly_down`
  (PageUp/PageDown), and `debug_*` (R, C, D, 0–9, numpad, Space). One active
  input context at a time, as on master.
- **Debug tools (dev builds only):** an in-game overlay replacing the AIR
  DebugWindow — scrolling log for `debugOut` messages, collision view, layer
  toggles, force-encounter, and a **map-warp menu** to jump to any map.
- **Save/load:** none this milestone (2012 had none).

## Left to the builder

- Scene/node structure, autoloads, how game state and input contexts are managed.
- Tiled import route and how player-layer interleaving maps onto
  `TileMapLayer` z-ordering / y-sorting.
- Exact formulas — port from master's `CharacterCombat.as`, `Spell.as`,
  `CombatEffect.as`, `CombatCondition.as` (and `f711465` where master is
  incomplete), changing only what Decisions require.
- Exact placement of the new overworld entrances.
- UI layout — match master's screens closely with Control nodes and a theme
  built from the pixel fonts.
- Tests (e.g. gdUnit4 for C#, or xUnit on engine-independent combat logic).
- Export templates if/when exporting.

## Done looks like

From a fresh clone of `master`, opening `project.godot` in Godot 4.8
.NET, building and pressing Play starts on the plane with Carl and Phil (Phil
following). You can go through the plane's door to the overworld, reach every
imported map through portals, talk to the Townsman and fight him, open boxes,
browse Joshua's shop, equip items, get a random encounter and win or lose it
using Attack / Science / Things / Pass (File Ghost turns invulnerable and heals
itself once at low HP), board the airship, fly in Mode 7, and land. Every
character, item, spell, dialog and map is editable in the Godot editor.
