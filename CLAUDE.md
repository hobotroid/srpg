# Saganrpg: notes for Claude

Saganrpg is a small top-down JRPG. Its author, the user, wrote it in Flash/AS3 in 2012. In December 2026 it was
ported to Godot 4.8 .NET (C#), and they are now developing it further. This file says how to work on it.
[docs/STATUS.md](docs/STATUS.md) says where things stand and what is open. Read both before you start.

## How the user works

- **They play the exported build, not the editor.** After any change they can test by playing (gameplay, visuals,
  audio, UI), run `sh tools/export.sh` without being asked. It writes a debug build to `build/windows/Saganrpg.exe`
  and checks that it starts. Then tell them it's ready. It's a debug build so the debug keys work.
  - The user looks for the build in the main checkout. From a worktree, pass its path:
    `sh tools/export.sh D:/dev/saganrpg/build/windows/Saganrpg.exe` on the original machine.
- **New art waits for their approval.** Show every new sprite, tile, object or background before it goes into the
  game, and don't move on until they approve it.
  - Send small samples as soon as each is ready, with Carl in the picture for scale.
  - Take corrections before making a whole set.
  - In a plan, put a hard stop after each art step.
  - When they say they're away ("do as much as you possibly can without feedback"), keep going instead. Answer open
    questions yourself and keep every choice easy to roll back: new files beside the old ones, nothing merged.
- **Features start with a design.** First a brainstorm, then a design doc in `docs/superpowers/specs/`, then a plan
  in `docs/superpowers/plans/` (the superpowers skills). They choose how a plan runs, usually "Subagent-driven".
- **Branches and pushing.** Work on a branch, in a worktree, unless they ask you to commit something straight to
  `master` (as they did for these docs).
  - Merge into `master` only when they say so ("Merge into master"), then make a build.
  - Push only when they ask, each time. The repo is public: <https://github.com/hobotroid/srpg>.
- **Game windows go on their second monitor.** Pass `--position 3200,360` to Godot or `Saganrpg.exe`, before any
  `--` arguments. That centres the 1280×720 window on the monitor to the right. Headless runs need nothing.
- **No ActionScript in master.** The 2012 original is on the `as3` branch and a 2013 FlashPunk rewrite is on
  `flashpunk`. Never merge either into master. `as3` is the reference whenever something should match the original.
- **Names:** where the game's data already names something, keep that name.

## Art

The art matters most to the user. What they have asked for and approved so far:

- **Models:** the moon and airplane tiles, and the bosses (Flitch, Maymum, the Moon Pig).
  - Tiles are "minimal, pastel, understated": pale fills, one slightly darker shade for detail, and soft outlines in
    the same hue. They should be "slightly less pastel" than the first overworld samples were.
  - Characters and bosses have black outlines and three-tone cel shading, lit from the upper left.
  - The user called rows 11 and down of `assets/tileset.png` "ultimately the art style the game should be in (except
    for the big tree at the bottom)". Row 1 (grass, forest and water) was redrawn to match.
- **"Simplistic art style, but complex in construction":** simple detail, in tiles and pieces that combine into large,
  complex areas. Final Fantasy VI is the model for how maps are put together, not for how they look.
- **There is no zoomed-out world map.** Every map is drawn at the characters' scale, the huge overworld included.
  - One 48 px tile is about one character: Carl is 48 px tall.
  - One screen is about 17.8 × 10 tiles (853 × 480 px).
  - A bridge is one or two screens wide, and a mountain is a climb of about 8 × 8 screens.
  - Never draw a mountain, volcano or bridge as a single tile.
- **Terrain looks organic, not blocky.**
  - Cliffs run on diagonals, with chipped or rounded corners, broken rims, cracked faces and rubble at their feet.
  - Rivers bend, and bare ground gets scattered detail.
  - One light from the upper left, with cast shadows falling to the lower right.
  - Every region gets a tall landmark that reads from the airship's Mode 7 view.
  - Vary things: nothing uniform or predictable.
- **Original work only.** Draw from your own geometry; never trace or paste in pictures from elsewhere. The Ship of
  the Imagination is "inspired by" *Cosmos*. The repo is public, so reference pictures stay out of commits.
- **New art is code.** Python scripts draw it, using numpy and Pillow; run them with `python -I`.
  - The game's art scripts are in `tools/art/`; the new overworld's are in `docs/art/world/src/`.
  - Each script's docstring says what it writes.
  - Previews and mock-ups go in `docs/art/`, which Godot ignores.

## The code

| Where | What |
|-------|------|
| `World/Main.tscn` | The main scene. The game boots into `plane2`, the airplane (`Main.BootMap`). |
| `World/Game.cs` | The `Game` autoload: the party, flags, items, the current map and screen, the debug switches. |
| `Core/` | Plain C# with no Godot types: combat, dialog, movement and collision, encounters, the flight model. New rules go here, with tests. |
| `tests/` | xUnit tests for `Core/`. They compile `Core/**` directly. |
| `DataTypes/`, `data/` | The `Resource` classes and their `.tres` files: characters, dialogs, items, spells, sprite frames. |
| `maps/` | One `.tscn` per map: a `GameMap` with TileMapLayers over `assets/tileset.png` (48 px tiles) and objects from `World/Objects/`. `tools/MapList.cs` lists them. |
| `World/`, `Ui/`, `Combat/` | The Godot side. `World/` has maps, actors and the Mode 7 flight (`FlightScreen`), `Ui/` the menus and screens, and `Combat/` the battle screen. |
| `tools/` | The check and screenshot scenes, `check.sh`, `export.sh`, and the art scripts in `tools/art/`. |
| `assets/` | Art, fonts and music. `assets/world/` holds the exported new overworld. |
| `docs/` | Design docs, plans and their notes, art previews, and the world prototype. |

Some maps need explaining:
- `mode7` is the original overworld, named after its flight.
- `overworld` is the new pre-rendered world: a `WorldArea` over `assets/world/world/`. So far only the debug menu
  goes there.
- `test` holds the bosses, for testing fights.

Exports leave out `docs/`, `tests/`, `tools/` and `build/`, as set in `export_presets.cfg`.

Match the style of the file you're in:
- Namespaces follow the folders, such as `Saganrpg.World` and `Saganrpg.Core.Combat`.
- Every type and member has a plain-English `/// <summary>`.
- Braces go on their own lines, with four-space indents.

Commit messages are one short line, often "Area: what changed", for example "Flight: the airship takes off from its
spot". End them with the co-author trailer your harness asks for.

## Build and check

You need Godot 4.8 **.NET**, using its `_console` build on the command line, and the .NET SDK 10 or newer. The art
scripts also need Python 3 with numpy and Pillow. `tools/check.sh` and `tools/export.sh` look for Godot in this
order:
1. the `GODOT` environment variable;
2. the original machine's copy in `D:/dev/Godot_v4.8-stable_mono_win64/`;
3. `godot` on the PATH.

```sh
sh tools/check.sh       # everything: build, unit tests, import, every check scene, the shutdown loop
sh tools/export.sh      # the debug build the user plays: build/windows/Saganrpg.exe
```

In a new checkout or worktree, start with `sh tools/check.sh`. It also does the first import, which every Godot
scene needs. On a machine other than the original one, set `GODOT` and install the export templates (see
"Gotchas"). The other gotchas come from the original machine and may not apply.

The pieces, to run one at a time:

```sh
dotnet build Saganrpg.csproj
dotnet test tests                                  # 167 tests on 19 December 2026
"$GODOT" --headless --path . --import              # once in a new checkout or worktree, before any scene
"$GODOT" --headless --path . res://tools/WalkSmoke.tscn
```

- **What counts as a pass:** a check scene passes when it exits 0 and prints `VERIFY OK`.
  - `check.sh` runs `VerifyData` and every `tools/*Smoke.tscn`, so a new check only needs a name like that.
  - `ShutdownSmoke` can only fail by crashing, so `check.sh` runs it three times, both plain and with `-- --late`.
- **Screenshots:** headless, every texture is blank, so the check scenes test nodes and positions, not pixels. For
  pixels, `UiShots` and `WorldShots` save screenshots. They need a window:
  `"$GODOT" --position 3200,360 --path . res://tools/UiShots.tscn -- --out <dir>`.
- **When to run them:** run `check.sh` before you say work is done and before every merge, and say what ran.

## Playing and debugging

On foot:
- arrow keys walk;
- X talks and confirms, Z goes back;
- P opens the menu;
- F toggles fullscreen and M the music, which starts off.

X at the airship offers Fly, Rest and Leave. In flight:
- Up and Down go forward and back, and Left and Right turn;
- Page Up and Page Down climb and sink;
- X lands, wherever the shadow isn't red.

Debug builds (the editor, and `tools/export.sh` builds) add:
- **D** opens the debug menu, in flight too. It switches random fights, the flight look and raised land, starts any
  fight (`Fight…`), warps to any map, and powers the Ship of the Imagination.
- **D in a fight** opens the combat debug menu instead, while you choose actions. It shows every fighter's numbers
  and can end the fight, heal the party or set up a last hit.
- **C** shows collision.
- **1** to **9** toggle a map's layers, and **0** shows them all.
- **Numpad 4, 6, 8 and 5** pan a free camera.
- **R** starts a random fight.
- **L** switches the flight look while flying.
- Map exits show as faint marks.

## Gotchas

- **Git and "dubious ownership".** Inside the Claude app on the original Windows machine, git refuses the repo
  ("detected dubious ownership") unless each command has `-c safe.directory='*'`.
- **`.import` noise.**
  - The cause: that machine's git has `core.autocrlf=true`, and Godot's import rewrites `.import` files with LF line
    endings. Afterwards git lists hundreds of them as modified, although their content is unchanged.
  - So run Godot (imports, check scenes, exports) in a worktree, not the main checkout.
  - To clear it, first check that each flagged file's `git hash-object` equals its blob in `git ls-files -s`. Then
    `git checkout --` those files.
- **Pushing from that machine.** `origin` uses SSH, and the machine has no SSH key. The GitHub CLI is logged in, so
  push over HTTPS without changing the remote:
  `git -c credential.helper= -c 'credential.helper=!gh auth git-credential' -c remote.origin.pushurl=https://github.com/hobotroid/srpg.git push origin master`
- **Export templates.** Exporting needs Godot's 4.8 .NET export templates.
  - On the original machine, Claude installed them from inside the Claude app. So they may be only in the app's own
    copy of `%APPDATA%\Godot\export_templates\`.
  - A Godot or Claude started outside the app may not see them. If so, install the templates from Godot's editor
    (Editor > Manage Export Templates).
- **On quitting, Godot prints `ERROR: 1 resources still in use at exit`** in most runs. This is an older warning;
  judge runs by their exit codes.
- **The world prototype's big files are not in git:** its renders, pickles and viewer tiles. Remake them as
  `docs/art/world/WORLD.md` says under "How to run it" before you run `tools/art/world_export.py`.

## Read more

- `docs/STATUS.md`: what is done, what is open, and what was left for later.
- `docs/superpowers/specs/`: a design doc per feature, with the user's decisions.
- `docs/superpowers/plans/`: the plans, and in `*-notes.md`, the calls made while building and the cleanups put off.
- `docs/art/world/WORLD.md`: the overnight world prototype. It covers what is in it, how it is made, its weak spots
  and its open questions.
- `docs/art/world/research.md`: how JRPG overworlds join their biomes, lay out towns and place landmarks.

Keep this file and `docs/STATUS.md` up to date when the way of working or the state of the game changes.
