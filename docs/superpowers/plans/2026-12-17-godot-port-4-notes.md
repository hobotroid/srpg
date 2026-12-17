# Plan 4 (Mode 7, random encounters, debug tools): decisions made during execution, and what's next

## Your decisions, recorded in the design doc
- **Recovery:** the airship offers Fly / Rest / Leave. Rest restores every member to full HP and MP, dead ones included. The dialog is `data/dialogs/airship.tres`.
- **Random encounters:**
  - master's timing: after 100–199 ticks of a held arrow, walking into a wall included;
  - only on maps whose `EncounterParty` is set: `mode7`, `dungeon` and `dungeon2`, each with 3 × File Ghost. Edit the field on a map scene's root node to change where fights happen.
- **Flying** is keyboard only:
  - Up/Down fly forward and back, Left/Right turn;
  - PageUp/PageDown change altitude (100–400);
  - X lands.

## Calls made during execution
- **Mode 7 camera** (replaces the plan's numbers, which hid the sky and then the shadow):
  - FOV 60, pitch fixed at 20° below horizontal along the heading;
  - placed (200 + altitude) px behind the airship and altitude + 40 px high;
  - the horizon sits about 18% down from the top, and the airship and its shadow are always in view.

  These are tuning numbers, in `World/FlightScreen.cs`.
- **Blocked landing:** the shadow turns red through a red copy of its texture, because the 2012 shadow tile is pure black and can't be tinted. X does nothing while it's red.
- **Landing places the party** centred below the airship, facing down. You can only leave flight by landing.
- **Past the map edge** is black ground. It shows as a band below the horizon near the edges, like the 2012 black fill.
- **Data resources are pinned for the life of the game** (`DataTypes/DataCache.cs`, `World/ItemCatalog.cs`).
  - **Why:** a Godot .NET engine hazard. When nothing holds a C# data resource, the garbage collector can free its C# side while Godot still caches it, and the next load crashes with `gchandle.is_released`.
  - **What's pinned:** every resource in `data/characters`, `data/dialogs` and `data/spells`, loaded at startup, plus all items.
  - **Rule for new code:** add new kinds of data resources to `DataCache.PinnedDirs`.
- **The debug overlay is a screen**, so it can't open over combat, a dialog or flight.
  - D opens it; Z closes it, or pick a map to warp there.
  - C toggles the collision view; 1–9 hide or show map layers and 0 shows all; numpad 4/6/8/5 pan the camera.
  - All of these work only in debug builds and only while you're free to walk. The 2012 Space key (it did nothing) was dropped.
- **Game messages** go through `DebugLog.Write`, which prints them and also keeps the last 200 lines for the overlay.

## Small cleanups left (deferred minors from reviews)
- **Flight model:**
  - landing rounds halves to even, not half-up (a 1 px difference at most);
  - `Math.Clamp` would throw on a map under 48 px (none exist);
  - the heading angle isn't wrapped (harmless).
- **Missing test cases:**
  - left turns, forward+back together, east/west clamps, an airship-only out-of-bounds landing;
  - feet-blocked landing only for a box and the edge, though the rule is generic;
  - the follow-trail reset after landing;
  - Leave keeping MP or a dead member unchanged;
  - "the headless placeholder ground is never cached", which was only checked by reading.
- **Encounters:** a fight request that's declined still resets the counter (harmless).
- **Input:** `NewGame()` doesn't release a bare `LockInput()` taken with no screen open; there's no such caller.
- **Tool code:** UiShots borrows `FlightSmoke.CastleRock` (tool-to-tool coupling).
- **Flight ground:** the copy of the map used for it isn't activated, so a map `BackgroundPath` wouldn't appear in it. mode7 has none.
- **Debug tools:**
  - the pan clamp uses `FlightScreen.ViewSize`;
  - `CollisionView.DrawnRects` re-enumerates instead of counting in `_Draw`;
  - `DebugLog.Lines` exposes the live list;
  - `ForceDebugBuild` is `bool?`.
- **Data pinning:**
  - `DataCache` isn't thread-safe;
  - nested sub-resources (conditions, dialog lines, item frames) are kept alive only through their pinned parents.
- **`PlayerController`** builds its action names from strings every tick (small GC churn).
- **Process:** most tasks wrote their tests alongside the code, with no failing run recorded first.

## What's left beyond the faithful port
The port now matches the design's "done" list. The design left these out on purpose:
- a working shop economy;
- music and sound;
- the pixelated transition into combat;
- saving and loading;
- new story, maps and characters.
