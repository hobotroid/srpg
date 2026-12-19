# Saganrpg

A small top-down RPG, first written in Flash/AS3 in 2012 and now ported to Godot.

The original ActionScript version lives on the `as3` branch, and the 2013 FlashPunk rewrite on `flashpunk`.

## Running it

1. Install Godot 4.8 **.NET** and the .NET SDK (10 or newer).
2. Open this folder in Godot and import `project.godot`.
3. Press F5.

Controls: arrow keys to move, X to talk or confirm, Z to go back, P for the menu, F for fullscreen.

The window is resizable, and F toggles fullscreen. The game always shows 480 art pixels from top to bottom, drawn at
the window's full resolution, so a wider screen shows more of the world (853 pixels across at 16:9). Menus and
dialogs stay in a centred 640×480 frame.

## Layout

| Folder | What's in it |
|--------|--------------|
| `Core/` | Plain C# game rules: combat, dialog, movement. It doesn't depend on Godot. |
| `World/`, `Ui/`, `Combat/` | The Godot side: maps and actors, menus and screens, and the battle screen. |
| `maps/`, `data/`, `assets/` | Map scenes, character/item/spell resources, graphics and fonts. |
| `tools/` | Headless check scenes, each of which prints `VERIFY OK` on success. |
| `tests/` | xUnit tests for `Core/`. |
| `docs/` | The port's design and plans. |

## Checks

Run the unit tests:

```
dotnet test tests
```

Run the check scenes. `$GODOT` is the console build of Godot, such as `Godot_v4.8-stable_mono_win64_console.exe`:

```
dotnet build Saganrpg.csproj
$GODOT --headless --path . res://tools/VerifyData.tscn
```

The other check scenes are `ImportSmoke`, `WalkSmoke`, `UiSmoke`, `CombatSmoke`, `FlightSmoke`, `DebugSmoke`, `ShipSmoke` and `WorldSmoke`. `ShutdownSmoke` checks that quitting doesn't crash: it can only fail by the process dying, so run it in a loop and check every exit code is 0 (also with `-- --late`). `UiShots` saves screenshots (`-- --out <dir>`) and needs a window, so run it without `--headless`. `WorldShots` does the same for the new overworld, walking and flying (flat and with raised land).
