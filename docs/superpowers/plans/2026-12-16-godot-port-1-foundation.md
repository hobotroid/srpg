# Saganrpg Godot Port — Plan 1: Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Godot 4.8 C# project where every original map is imported and walkable: start on the plane with Carl and Phil (Phil following), collide with walls and props, push the drinks trolley, go through the plane's door to the overworld, and travel between all maps through portals. All characters, items and spells exist as editor-editable resources.

**Architecture:** Pure C# logic (TMX/XML parsing, collision, camera, following) lives in `godot/Core/` with no Godot dependencies and is unit-tested with xUnit from a separate test project. Two one-time headless "tool scenes" convert the original XML data into `.tres` resources and the `.tmx` maps into `.tscn` scenes; after that, the generated files are the source of truth. A thin Godot runtime layer (`godot/World/`) renders maps with `TileMapLayer`, moves characters at a fixed 30 ticks/second like the original, and changes maps.

**Tech Stack:** Godot 4.8 .NET (C#), the .NET SDK the Godot 4.8 template targets, xUnit for Core tests.

**Spec:** `docs/superpowers/specs/2026-12-16-godot-port-design.md` (read it first; the "Facts about the source" section is the reference for every behaviour here).

**This is plan 1 of 4.** Later plans: (2) dialog, boxes, shop, character/equipment screens; (3) combat; (4) Mode 7, random encounters, debug overlay. This plan leaves explicit hooks for them (`Game.InteractRequested`).

## Global Constraints

- Work on branch `godot-port` (made from `master`, already contains the spec). Execute in a git worktree for that branch (superpowers:using-git-worktrees) — do **not** switch the main folder `D:\dev\saganrpg`, which is a detached checkout with uncommitted build output the user hasn't agreed to discard.
- Every git command in this repo needs `-c safe.directory=*` (Windows ownership mismatch), e.g. `git -c safe.directory=* status`.
- Godot binary: `D:\dev\Godot_v4.8-stable_mono_win64\Godot_v4.8-stable_mono_win64_console.exe` (call it `$GODOT` below). Headless build: `$GODOT --headless --path godot --build-solutions --quit`.
- Language: C# only for game code. Namespace root `Saganrpg`.
- Original files in the repo (`src/`, `maps/`, `gfx/`, `characters.xml`, `items.xml`, `*.ttf`, …) are read-only. Copy, never move or edit.
- Display: base viewport 640×480, `stretch/mode = "viewport"`, `stretch/scale_mode = "integer"`, default texture filter Nearest.
- Physics/logic tick: `physics/common/physics_ticks_per_second = 30` (the original ran its loop at 30 fps; speeds are pixels per tick).
- Data values come from `master`'s `characters.xml` / `items.xml` / `src/Spell.as`, with exactly these overrides: Carl `str` 200 → 8; Townsman `dex` 40 → 10.
- Input map actions and keys: `move_up/down/left/right` = arrows; `accept` = X; `cancel` = Z; `menu` = P; `fullscreen` = F; `fly_up` = PageUp; `fly_down` = PageDown; `debug_encounter` = R; `debug_collision` = C; `debug_draw` = D; `debug_step` = Space.

## Review Focus

1. **Map smaller than the screen** (e.g. `castle`, `dungeon2`): camera must not scroll and must not show garbage outside the map; the original only scrolled when the map was larger than 640×480 in both dimensions — pinned by `CameraMathTests.SmallMap_NeverScrolls` (Task 4).
2. **Walking into a portal from any direction, and arriving on the other side**, without instantly bouncing back through the return portal — pinned by `PortalSmoke` arrival-offset check (Task 7).
3. **Holding two arrow keys at once**: the original moved in one direction at a time (last-pressed wins); diagonal motion must not appear — pinned by `PlayerInputTests.TwoKeys_LastPressedWins` (Task 4).
4. **Followers on map change**: Phil must arrive with the leader, not walk across from his old coordinates — pinned by `FollowTrailTests.Reset_PlacesFollowersOnLeader` (Task 4) and the smoke check in Task 7.
5. **48px tiles placed on a 24px map** (`plane2`, `mode7`): must render top-left aligned to their cell, exactly as the original's `copyPixels` at `(x*24, y*24)` — pinned by `ImportSmoke.LargeTileAlignment` (Task 5).

---

### Task 1: Project scaffold and test project

**Files:**
- Create: `godot/project.godot`, `godot/Saganrpg.csproj`, `godot/Saganrpg.sln`, `godot/.gitignore`, `godot/icon.svg` (any placeholder)
- Create: `godot-tests/Saganrpg.Core.Tests.csproj`, `godot-tests/SanityTests.cs`
- Create: `godot/Core/Direction.cs`

**Interfaces:**
- Produces: `namespace Saganrpg.Core { public enum Direction { Up, Down, Left, Right } }`; the build/test commands every later task uses.

- [ ] **Step 1: Create the Godot project.** `project.godot` with `config/name="Saganrpg"`, `config/features=PackedStringArray("4.8", "C#")`, the display, stretch, texture-filter and physics-tick settings from Global Constraints, `dotnet/project/assembly_name="Saganrpg"`, and the full input map from Global Constraints. Then generate the C# project: `$GODOT --headless --path godot --build-solutions --quit`. If Godot doesn't emit a `.csproj`, write one by hand with `<Project Sdk="Godot.NET.Sdk/4.8.0">` and the TargetFramework Godot 4.8 documents.
- [ ] **Step 2: Check the .NET target builds.** Run `dotnet build godot/Saganrpg.csproj`. Expected: `Build succeeded`. SDKs 7, 9 and 11 are installed; if the target framework's targeting pack or runtime is missing, stop and report which one to install — don't change Godot's target.
- [ ] **Step 3: `godot/.gitignore`** ignores `.godot/`, `bin/`, `obj/`, `*.user`.
- [ ] **Step 4: Create the xUnit project** `godot-tests/Saganrpg.Core.Tests.csproj` (same TargetFramework as the game; packages `xunit`, `xunit.runner.visualstudio`, `Microsoft.NET.Test.Sdk`), compiling Core sources by link: `<Compile Include="../godot/Core/**/*.cs" LinkBase="Core" />`. It must not reference GodotSharp. Add `SanityTests.Direction_HasFourValues` asserting `Enum.GetValues<Direction>().Length == 4`.
- [ ] **Step 5: Run** `dotnet test godot-tests`. Expected: 1 passed.
- [ ] **Step 6: Open-in-editor check.** `$GODOT --headless --path godot --quit` exits 0, with no errors in the output.
- [ ] **Step 7: Commit** `godot/` and `godot-tests/` (excluding ignored output): `git -c safe.directory=* commit -m "Scaffold Godot C# project and Core test project"`.

---

### Task 2: TMX parser (Core)

**Files:**
- Create: `godot/Core/Tmx/TmxMap.cs`, `godot/Core/Tmx/TmxParser.cs`, `godot/Core/RectI.cs`
- Test: `godot-tests/TmxParserTests.cs`

**Interfaces:**
- Produces:
  - `public readonly record struct RectI(int X, int Y, int W, int H) { public bool Intersects(RectI o); public RectI Offset(int dx, int dy); }` (edge-touching rects do **not** intersect)
  - `public sealed record TmxTileset(string Name, int FirstGid, int TileWidth, int TileHeight, string ImageSource, int ImageWidth, int ImageHeight)` with `int Columns => ImageWidth / TileWidth`
  - `public sealed record TmxLayer(string Name, int Width, int Height, int[] Gids, IReadOnlyDictionary<string,string> Properties, int Order)` — `Gids` is row-major, `0` = empty
  - `public sealed record TmxObject(string? Name, string? Type, int Gid, int X, int Y, int Width, int Height, IReadOnlyDictionary<string,string> Properties)`
  - `public sealed record TmxObjectGroup(string Name, IReadOnlyList<TmxObject> Objects, int Order)`
  - `public sealed record TmxMap(int Width, int Height, int TileWidth, int TileHeight, IReadOnlyList<TmxTileset> Tilesets, IReadOnlyList<TmxLayer> Layers, IReadOnlyList<TmxObjectGroup> ObjectGroups, IReadOnlyDictionary<string,string> Properties)` with `TmxTileset? TilesetForGid(int gid)` (the tileset with the greatest `FirstGid <= gid`)
  - `public static class TmxParser { public static TmxMap Parse(string xml); }`

`Order` is the element's position among all `<layer>`/`<objectgroup>` siblings (draw order). Map `Width/Height/TileWidth/TileHeight` come from the `<map>` attributes, not the `Floor` layer (spec: size from the map, not `Floor`). Supports only uncompressed `<data><tile gid=…/>` (all real maps use it); throw `NotSupportedException` on `encoding`/`compression`.

- [ ] **Step 1: Write failing tests** (they read the real files via a helper `Repo.Path("maps/plane2.tmx")` that walks up from the test binary to the folder containing `characters.xml`):
  - `Plane2_Header`: Width 80, Height 100, TileWidth 24; Tilesets = [(`tileset24`, FirstGid 1, 24×24, `tileset24.png`, 816×2352), (`tileset48`, FirstGid 3333, 48×48, `tileset.png`, 816×2352)]; layer names in order include `Sky`, `Wings`, `Floor`, `Over Player`; there's an object group `Player Layer`.
  - `Plane2_Door`: an object with Type `door`, Gid 3794, X 624, Y 552, W 48, H 48.
  - `Plane2_TilesetForGid`: gid 3794 → `tileset48`; gid 2 → `tileset24`.
  - `Mode7_Portal`: an object with Type `portal` and `Properties["destination"] == "moon"`; an `npc` object with `Properties["party"] == "joshua"` and `Properties["items"] == "1,2"`.
  - `Moon_SingleTileset`: one tileset, FirstGid 1, TileWidth 48.
  - `Test_NoTileset`: parses; `Tilesets` is empty.
  - `AllRealMaps_Parse`: each of `plane2, mode7, moon, airplane, castle, dungeon, dungeon2, test` parses and every layer has `Gids.Length == Width*Height`.
  - `RectI_EdgeTouch_NoIntersect`: `new RectI(0,0,10,10).Intersects(new RectI(10,0,5,5))` is false; overlapping by 1px is true.
- [ ] **Step 2: Run** `dotnet test godot-tests --filter TmxParserTests` → FAIL (types missing).
- [ ] **Step 3: Implement** `RectI`, the records and `TmxParser.Parse` with `System.Xml.Linq`. Object width/height default to 0 when absent; for gid objects with no size use the tileset tile size.
- [ ] **Step 4: Run** the filter again → all PASS.
- [ ] **Step 5: Commit** "Add TMX parser".

---

### Task 3: Original data parsers and overrides (Core)

**Files:**
- Create: `godot/Core/Source/CharacterDef.cs`, `godot/Core/Source/ItemDef.cs`, `godot/Core/Source/SpellDef.cs`, `godot/Core/Source/SourceData.cs`
- Test: `godot-tests/SourceDataTests.cs`

**Interfaces:**
- Produces (plain records, no Godot types):
  - `CharacterDef(string Id, string FullName, string Type, int Width, int Height, int Hp, int Mp, int Dex, int Str, int Speed, int Level, int HeadY, int? PortraitIndex, RectI? Collision, IReadOnlyList<FrameDef> Frames, IReadOnlyList<string> Spells, DialogDef? Dialog, IReadOnlyList<ConditionDef> Conditions)`
  - `FrameDef(int Index, string Label, string DefaultLabel, int? Speed)`
  - `DialogDef(IReadOnlyList<PromptDef> Prompts, IReadOnlyList<ChoiceDef> Choices)`; `PromptDef(int Id, string Type, string Text, IReadOnlyList<int> ChoiceIds, string? Action)`; `ChoiceDef(int Id, string Type, string Text, string Action, int? PromptId)`
  - `ConditionDef(string Stat, string Comparison, string Value, IReadOnlyList<ConditionActionDef> Actions)`; `ConditionActionDef(string Type, string Value, int? Duration)`
  - `ItemDef(int Id, string Name, int? IconSmall, int? IconBig, bool CombatUsable, IReadOnlyList<ItemFrameDef> Frames)`; `ItemFrameDef(int Index, string Label, int OriginX, int OriginY, int Width, int Height, string OffsetX, string OffsetY, bool Hide)` (offsets stay strings like `map.tileWidth/4`; Plan 3 interprets them)
  - `SpellDef(string Name, string Effect, int Amount, int MpCost)` with `Effect` ∈ {`damage`, `full_heal`}
  - `public static class SourceData { IReadOnlyList<CharacterDef> LoadCharacters(string xml); IReadOnlyList<ItemDef> LoadItems(string xml); IReadOnlyList<SpellDef> Spells { get; } }`

Rules `LoadCharacters` applies: skip stub entries that have no `<full_name>` (drops the second `phillip lasko` and the `dad cat` stub); apply the two overrides from Global Constraints. Missing numeric fields default to 0 (Speed defaults to 5, the AS3 default). `LoadItems` appends `Fists` (CombatUsable true, no frames), `Bomb` and `Chip` (placeholders, CombatUsable false), giving them ids after the highest existing id. `Spells` is the table from master's `src/Spell.as`: "Millions and Millions!" damage 500, "Full Heal" full_heal, both MpCost 10 — confirm the numbers by reading `git -c safe.directory=* show master:src/Spell.as` before writing the test.

- [ ] **Step 1: Write failing tests** against the real `characters.xml` / `items.xml`:
  - `Carl`: FullName "Carl", Type "primary", Hp 100, Dex 10, Str **8**, Mp 50, Speed 3, PortraitIndex 774, Collision (15,45,16,3), first frame (42, "downstill", "downstill"), Spells ["Millions and Millions!", "Full Heal"].
  - `Phil_NoDuplicate`: exactly one character with Id "phillip lasko", and its Dex is 10, Str 8, Mp 40.
  - `Townsman`: Dex **10**, Speed 1, Collision (17,35,17,13), Dialog has prompt 1 "I intend to murder you." with ChoiceIds [1,2], choice 2 Action "prompt" PromptId 3, prompt 3 Action "encounter".
  - `FileGhost_Condition`: one condition: Stat "hp", Comparison "lte", Value "20%", actions [(change_state, invulnerable, 2), (change_frame, invulnerable, 2), (cast_spell, Full Heal, null)].
  - `Items`: Nunchucks has 3 frames labelled "swing" (first: 341, origin 30,85, 96×96, offset "map.tileWidth/4"); Pistol has 1 frame "shoot" with Hide true; Fists, Bomb and Chip exist; ids are unique.
  - `Spells`: the two spells with the values above.
- [ ] **Step 2: Run** `dotnet test godot-tests --filter SourceDataTests` → FAIL.
- [ ] **Step 3: Implement** the records and `SourceData` with `System.Xml.Linq`.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** "Parse original character, item and spell data".

---

### Task 4: World rules (Core): collision, movement, camera, following, input

**Files:**
- Create: `godot/Core/World/CollisionWorld.cs`, `godot/Core/World/MoveRules.cs`, `godot/Core/World/CameraMath.cs`, `godot/Core/World/FollowTrail.cs`, `godot/Core/World/DirectionalInput.cs`
- Test: `godot-tests/CollisionWorldTests.cs`, `MoveRulesTests.cs`, `CameraMathTests.cs`, `FollowTrailTests.cs`, `PlayerInputTests.cs`

**Interfaces:**
- Produces:
  - `public enum BlockerKind { Solid, Portal, Movable, Npc, Airship, Box }`
  - `public sealed class CollisionWorld { int Add(RectI rect, BlockerKind kind, object? tag); void Move(int handle, RectI rect); void Remove(int handle); IEnumerable<(int Handle, RectI Rect, BlockerKind Kind, object? Tag)> Hits(RectI probe); }`
  - `public readonly record struct MoveResult(int X, int Y, bool Moved, (BlockerKind Kind, object? Tag)? Blocker)`
  - `public static class MoveRules { MoveResult TryStep(CollisionWorld world, int x, int y, RectI feet, Direction dir, int speed, int? ignoreHandle = null); }` — `feet` is relative to the character's top-left. The probe is the feet rect at the position after one step of `speed` px. On a hit, don't move; return the first hit, prioritising Portal over the other kinds. Out-of-map is the caller's job (the map adds Solid border rects).
  - `public static class CameraMath { (int X, int Y) Scroll(int focusX, int focusY, int mapW, int mapH, int viewW = 640, int viewH = 480); }` — centre on the focus, clamp to `[0, map-view]`; if the map is not larger than the view in **both** dimensions, return (0,0) (master's `updateScroll`).
  - `public sealed class FollowTrail { FollowTrail(int spacingTicks = 8); void Record(int x, int y, Direction facing, bool moving); (int X, int Y, Direction Facing, bool Moving) Follower(int index); void Reset(int x, int y, Direction facing); }` — follower `i` (0-based) replays the leader's state `(i+1)*spacingTicks` recorded steps back. It records only on ticks where the leader actually moved, so followers bunch up and stop when the leader stops.
  - `public sealed class DirectionalInput { void Press(Direction d); void Release(Direction d); Direction? Current { get; } }` — last-pressed held direction wins; releasing it falls back to the most recent still-held one.

Deviation from master (recorded per the spec's "don't replicate bugs" anti-goal): master's `canMove` probed a full tile ahead, so characters stopped a tile short of walls. Probe one `speed` step instead.

- [ ] **Step 1: Write failing tests:**
  - `CollisionWorldTests`: Add/Hits/Move/Remove round-trip; edge-touch isn't a hit.
  - `MoveRulesTests.BlockedBySolid`: Carl's feet (15,45,16,3) at (0,0), wall at (0,51,48,10), step Down speed 3 → Moved false, Blocker Solid. `.FreeStep`: no blockers → (0,3), Moved true. `.PortalWins`: a Solid and a Portal both overlap → Blocker.Kind Portal. `.IgnoreSelf`: the character's own handle is ignored.
  - `CameraMathTests.Centres`: map 1920×2400, focus (1000,1000) → (680,760). `.ClampsLow`: focus (10,10) → (0,0). `.ClampsHigh`: focus (1910,2390) → (1280,1920). `.SmallMap_NeverScrolls`: map 960×400, focus (900,300) → (0,0).
  - `FollowTrailTests.Lags`: spacing 2, record 5 moving steps x=1..5 → Follower(0) is x=3. `.StopsWithLeader`: non-moving records don't advance the trail. `.Reset_PlacesFollowersOnLeader`: after Reset(100,200,Down), Follower(0) == (100,200,Down,false).
  - `PlayerInputTests.TwoKeys_LastPressedWins`: press Up, press Right → Right; release Right → Up; release Up → null.
- [ ] **Step 2: Run** `dotnet test godot-tests` → new tests FAIL.
- [ ] **Step 3: Implement** the five classes.
- [ ] **Step 4: Run** → all PASS.
- [ ] **Step 5: Commit** "Add Core world rules: collision, movement, camera, following, input".

---

### Task 5: Assets, data resources and the conversion tool

**Files:**
- Create: `godot/assets/` (copies), `godot/Data/CharacterData.cs`, `ItemData.cs`, `ItemFrameData.cs`, `SpellData.cs`, `DialogData.cs`, `DialogPromptData.cs`, `DialogChoiceData.cs`, `ConditionRule.cs`, `ConditionActionData.cs`
- Create: `godot/tools/ConvertData.tscn`, `godot/tools/ConvertData.cs`, `godot/tools/ToolPaths.cs`
- Create (generated, committed): `godot/data/characters/*.tres`, `godot/data/items/*.tres`, `godot/data/spells/*.tres`, `godot/data/frames/*.tres`
- Create: `godot/tools/VerifyData.tscn`, `godot/tools/VerifyData.cs`

**Interfaces:**
- Consumes: `SourceData`, `CharacterDef`, `ItemDef`, `SpellDef` (Task 3).
- Produces (all `[GlobalClass] public partial class X : Resource`, namespace `Saganrpg.Data`, every field `[Export]`):
  - `CharacterData`: `string Id, FullName, Type; int Width, Height, Hp, Mp, Dex, Str, Speed, Level, HeadY; int PortraitIndex (-1 = none); Rect2I Collision; bool HasCollision; SpriteFrames Frames; Godot.Collections.Array<SpellData> Spells; DialogData? Dialog; Godot.Collections.Array<ConditionRule> Conditions`
  - `ItemData`: `int Id; string Name; int IconSmall, IconBig (-1 none); bool CombatUsable; Godot.Collections.Array<ItemFrameData> Frames`
  - `ItemFrameData`: `int Index; string Label; Vector2I Origin, Size; string OffsetX, OffsetY; bool Hide`
  - `SpellData`: `string Name, Effect; int Amount, MpCost`
  - `DialogData { Array<DialogPromptData> Prompts; Array<DialogChoiceData> Choices }`, `DialogPromptData { int Id; string Type, Text, Action; int[] ChoiceIds }`, `DialogChoiceData { int Id; string Type, Text, Action; int PromptId (-1 none) }`
  - `ConditionRule { string Stat, Comparison, Value; Array<ConditionActionData> Actions }`, `ConditionActionData { string Type, Value; int Duration (-1 none) }`
  - `static class DataPaths { string Character(string id) => $"res://data/characters/{Slug(id)}.tres"; string Item(string name); string Spell(string name); string Slug(string s) }` (lowercase; spaces and punctuation → `_`) — in `godot/Data/DataPaths.cs`
  - The `SpriteFrames` for a character has one animation per frame label, made of `AtlasTexture`s cut from `res://assets/tileset.png` (48px cells, 17 columns: region `((i%17)*48, (i/17)*48, 48, 48)`). Animation speed 7.5 FPS, looping. Frames from a character whose `Width`/`Height` is 96 or 144 use a region of that size starting at the same cell. Confirm how master advances frames (`changeFrameEvent` callers in `Character.as`) and adjust the FPS to match if it differs.

- [ ] **Step 1: Copy assets** (from the `godot-port` worktree root): `maps/tileset.png`, `maps/tileset24.png` → `godot/assets/`; every file in `gfx/` that is `.png`/`.jpg`/`.gif` → `godot/assets/gfx/`; the five `.ttf` fonts → `godot/assets/fonts/`.
- [ ] **Step 2: Write the Resource classes** and `DataPaths`, then build (`dotnet build godot/Saganrpg.csproj`) → succeeds.
- [ ] **Step 3: Write `VerifyData`** (scene + script, `_Ready` runs the checks, prints `VERIFY OK` or each failure, then `GetTree().Quit(failures == 0 ? 0 : 1)`). Checks: `carl.tres` Str 8, Speed 3, Frames has animations `downstill, downwalk, upstill, upwalk, leftstill, leftwalk, rightstill, rightwalk, combat, dead`, `downwalk` has 4 frames; `townsman.tres` Dex 10 and Dialog prompt 3 Action "encounter"; `file_ghost.tres` has 1 ConditionRule with 3 actions; items `nunchucks`, `pistol`, `fists`, `bomb`, `chip` load; spells `millions_and_millions_` (Slug of the name) Amount 500.
- [ ] **Step 4: Run it before conversion:** `$GODOT --headless --path godot res://tools/VerifyData.tscn` → exits 1 (resources missing).
- [ ] **Step 5: Write `ConvertData`**: reads `../characters.xml` and `../items.xml` relative to the project directory (`ProjectSettings.GlobalizePath("res://")` + `..`), builds the resources with `SourceData`, saves them with `ResourceSaver.Save`, prints a count summary, and quits 0. Spells referenced by name resolve to the saved `SpellData`. SpriteFrames are saved as separate `data/frames/<slug>.tres` and referenced (not embedded).
- [ ] **Step 6: Run** `$GODOT --headless --path godot res://tools/ConvertData.tscn` and then `VerifyData` → `VERIFY OK`, exit 0.
- [ ] **Step 7: Commit** assets, Data classes, tools and generated `data/` — "Convert original data to Godot resources".

---

### Task 6: Map import tool

**Files:**
- Create: `godot/tools/ImportMaps.tscn`, `godot/tools/ImportMaps.cs`, `godot/tools/ExtraPortals.cs`
- Create: `godot/World/GameMap.cs`, `godot/World/Objects/MapObject.cs`, `Portal.cs`, `PlayerStart.cs`, `Solid.cs`, `Movable.cs`, `NpcSpawn.cs`, `BoxObject.cs`, `AirshipObject.cs`, `Prop.cs`
- Create (generated, committed): `godot/maps/tileset.tres`, `godot/maps/<name>.tscn` for the 8 maps
- Create: `godot/tools/ImportSmoke.tscn`, `godot/tools/ImportSmoke.cs`

**Interfaces:**
- Consumes: `TmxParser`/`TmxMap` (Task 2), `DataPaths`/`CharacterData` (Task 5).
- Produces:
  - Shared TileSet `res://maps/tileset.tres`: atlas source **0** = `tileset24.png` (24×24), source **1** = `tileset.png` (48×48), with every grid cell created as a tile. Tile `(source, atlasCoords)` for gid `g` in tileset `t`: `local = g - t.FirstGid`, coords `(local % columns, local / columns)`; source 0 if `t.TileWidth == 24`, else 1.
  - `GameMap : Node2D` (scene root), with `[Export] string MapName; [Export] Vector2I PixelSize; [Export] string BackgroundPath` (empty = none), and `[Export] Godot.Collections.Array<string> CollidableLayers`. Children, in TMX draw order: one `TileMapLayer` per `<layer>` (node name = layer name; `TileSet` = shared; `TileSize` = map tile size); at the position of the first object group named `player layer` (case-insensitive) — or, if none, right after the last layer whose name contains `player` or `floor`, else last — a `Node2D` named `Actors` with `YSortEnabled = true`. Layers after `Actors` draw above characters.
  - Each TMX object becomes a child of `Actors` (so it y-sorts with characters), positioned at `(object.X, object.Y)` as **top-left**, as master did (master used `@x/@y` directly):
    - `portal` → `Portal { [Export] string Id; [Export] string Destination; [Export] Vector2I Size; [Export] string ArrivalId }` — `Id` defaults to `"to_" + Destination` (unique per map; suffix `_2`, `_3` on clashes), `ArrivalId` defaults to `"to_" + <this map's name>` so it lands next to the return portal when one exists, else at PlayerStart
    - `door` → `Portal` too, with a `Sprite2D` of its gid tile. Plane2's door gets `Destination = "mode7"`.
    - `start` → `PlayerStart { [Export] string Id = "start" }`
    - `wall` → `Solid { [Export] Vector2I Size }`
    - `npc`/`enemy` → `NpcSpawn { [Export] CharacterData Character; [Export] string Movement; [Export] int ChaseRange; [Export] Godot.Collections.Array<int> ShopItemIds }`. `party` maps to a character id. Skip the object if that id has no CharacterData (`rasputin`) and print a warning.
    - `box` → `BoxObject { [Export] string Contents; [Export] int Quantity }` with its gid sprite
    - `airship` → `AirshipObject` with its gid sprite
    - `plane_trolly` → `Movable` with its gid sprite
    - type = a character id (`plane_seat`, `airplane_seat`, `plane_seats2`, …) or untyped gid object → `Prop { [Export] bool Collidable }` with its gid sprite; collidable if the character has a collision box (box offset from top-left) or the object has `collidable=1`
    - `path`, `grave`, `enemy` without a `party` → skipped with a warning (commented out on master)
  - `abstract partial class MapObject : Node2D { [Export] Vector2I Size; virtual BlockerKind? Blocker { get; } virtual RectI BlockerRect { get; } }` — runtime blocker registration happens in Task 7.
  - `ExtraPortals.All`: `IReadOnlyList<(string Map, string Destination, int X, int Y, int W, int H, string Id)>` — portals added at import so re-importing keeps them (filled in Task 8; empty here).
  - The sprite for a gid object is a `Sprite2D` with `Centered = false`, an `AtlasTexture` cut from the right sheet, at local (0,0).
  - Large tiles: a 48px tile on a 24px map must cover pixels `[x*24, x*24+48) × [y*24, y*24+48)` for cell `(x,y)` (master drew it top-left at the cell). Set the 48px tiles' `TextureOrigin` so that's true for 24px maps. If one TileSet can't serve both 24px and 48px maps with different origins, generate `tileset_24grid.tres` and `tileset_48grid.tres` instead.
  - Map property `background` → `BackgroundPath = "res://assets/" + value` (e.g. `res://assets/gfx/blue_sky_with_clouds.jpg`).
  - Collidable layers (`collidable` = `1`) are listed in `CollidableLayers`. Collision is per-layer, per the spec: every non-empty cell of those layers blocks, as a rect of the **map** tile size.
- [ ] **Step 1: Write `ImportSmoke`** (same pattern as VerifyData). Checks:
  - All 8 `res://maps/<name>.tscn` load and instantiate as `GameMap`.
  - `plane2`: `PixelSize` (1920,2400); has a `Portal` with Destination `mode7`; has exactly one `PlayerStart`; `Actors` sits after `Floor` and before `Over Player`.
  - `mode7`: has a Portal to `moon` and an `NpcSpawn` whose Character.Id is `joshua` with ShopItemIds [1,2]; no NpcSpawn for `rasputin`.
  - `moon`, `castle`, `dungeon`, `dungeon2`: each has at least one Portal.
  - `airplane`: BackgroundPath ends with `blue_sky_with_clouds.jpg`.
  - **`LargeTileAlignment`:** in `plane2`, take a cell holding a 48px tile, call `TileMapLayer.MapToLocal` plus the tile's texture origin, and assert the drawn rect's top-left is `(x*24, y*24)` and its size 48×48.
- [ ] **Step 2: Run** `$GODOT --headless --path godot res://tools/ImportSmoke.tscn` → exit 1.
- [ ] **Step 3: Implement** the object classes, `GameMap` (fields only for now) and `ImportMaps` (reads `../maps/<name>.tmx`, builds the TileSet once, builds each scene, `PackedScene.Pack(root)` with every child's `Owner` set to root, `ResourceSaver.Save`). Map list: `plane2, mode7, moon, airplane, castle, dungeon, dungeon2, test`. `test.tmx` has no tileset: treat its gids as the 48px sheet at FirstGid 1.
- [ ] **Step 4: Run** `$GODOT --headless --path godot res://tools/ImportMaps.tscn`, then `ImportSmoke` → `VERIFY OK`.
- [ ] **Step 5: Visual check.** Open `godot/maps/plane2.tscn` and `mode7.tscn` in the editor (`$GODOT --path godot -e`, or `Godot_v4.8-stable_mono_win64.exe`). Screenshot them, and compare against the original running in Ruffle or `bin/Saganrpg.swf` if available, or else check that the layers look coherent: plane interior on the sky, wings under the cabin, seats in rows. Fix the layer order or alignment if not.
- [ ] **Step 6: Commit** "Import all Tiled maps into Godot scenes".

---

### Task 7: Walkable world runtime

**Files:**
- Create: `godot/World/Game.cs` (autoload `Game`), `godot/World/Main.tscn`, `godot/World/Main.cs`, `godot/World/MapCharacter.cs`, `godot/World/MapCharacter.tscn`, `godot/World/PlayerController.cs`, `godot/World/PartyState.cs`
- Modify: `godot/World/GameMap.cs`, `godot/World/Objects/*.cs`, `godot/project.godot` (main scene, autoload)
- Create: `godot/tools/WalkSmoke.tscn`, `godot/tools/WalkSmoke.cs`

**Interfaces:**
- Consumes: Core world rules (Task 4), data resources (Task 5), map scenes and object classes (Task 6).
- Produces:
  - `PartyState`: `Godot.Collections.Array<CharacterData> Members`; `Dictionary<string, Dictionary<string,int>>` equipment by character id and slot (`"L. Hand"` → item id); `Dictionary<int,int> Inventory` (item id → count); `int GiftCards`. Boot state from the spec: members [carl, phillip lasko]; inventory Bomb ×1, Nunchucks ×1; Carl L. Hand = Nunchucks, Phil L. Hand = Pistol.
  - `Game` (autoload, `Node`): `PartyState Party`; `GameMap? CurrentMap`; `void ChangeMap(string mapName, string? arrivalId = null)`; `[Signal] delegate void InteractRequestedEventHandler(MapObject target)`; `[Signal] delegate void MapChangedEventHandler(string mapName)`; `bool InputLocked` (later plans set it during dialog and combat).
  - `GameMap` runtime API: `CollisionWorld Collision`; `void Activate()` — registers blockers for collidable layer cells, the map border (four Solid rects just outside `PixelSize`) and every `MapObject.Blocker`; spawns a `MapCharacter` per `NpcSpawn` into `Actors`; adds the background `Sprite2D` at z −100 if set; `Vector2I ArrivalPoint(string? arrivalId)` — PlayerStart if `arrivalId` is null, else the Portal whose `Id == arrivalId` (falling back to PlayerStart if there's none), its position pushed out one character height on the side facing away from the portal (so you don't bounce straight back).
  - `MapCharacter : Node2D` — `CharacterData Data`; `Direction Facing`; `bool Moving`; `int CollisionHandle`; `AnimatedSprite2D`; `MoveResult Step(Direction dir)` (one tick via `MoveRules.TryStep` with `Data.Speed` and `Data.Collision`, updates its own blocker rect, sets animation `<dir>walk`); `void Stop()` (animation `<dir>still`). It uses the same walk/still animation names as the data.
  - `PlayerController : Node` — in `_PhysicsProcess` feeds `DirectionalInput` from `move_*` actions, steps the leader, records `FollowTrail`, positions followers from the trail (followers have no blocker and ignore collision), and drives the `Camera2D` with `CameraMath.Scroll` (camera offset = scroll, `AnchorMode = FixedTopLeft`). On a Portal blocker → `Game.ChangeMap(portal.Destination, portal.ArrivalId)`. On a Movable blocker → if the movable's rect shifted one **map tile** in the move direction is free, move it there (it slides over 8 ticks) — master's `startMove`. The `accept` action (on key **release**, like master) while the last-blocked object is Npc/Box/Airship → emit `InteractRequested(target)`, and for now `GD.Print` it.
  - `Main.tscn`: `Main` (Node) → `MapHost` (Node2D), `Camera2D`, `PlayerController`. `Main._Ready` calls `Game.ChangeMap("plane2")`. `ChangeMap` frees the old map, instantiates `res://maps/<name>.tscn` under `MapHost`, calls `Activate()`, places the leader at `ArrivalPoint`, calls `FollowTrail.Reset` so followers appear on the leader, and emits `MapChanged`. The `fullscreen` action toggles `DisplayServer` window mode.
- [ ] **Step 1: Write `WalkSmoke`** (headless; drives `PlayerController` by calling a test hook `PlayerController.SimulateTick(Direction? held)` instead of real input). Checks:
  - After boot: CurrentMap `plane2`; leader at the PlayerStart; 2 party characters exist in `Actors`.
  - Step Down 200 ticks: the leader's y increases, then stops changing (hits something) — never leaves `[0, PixelSize)`.
  - **Follower lag:** after 40 ticks of walking, Phil's position equals the leader's position from 8 moving ticks earlier.
  - **Door:** teleport the leader to just above plane2's door and step Down until `MapChanged` fires → CurrentMap `mode7`, and Phil is within 1px of the leader.
  - **PortalSmoke:** for every Portal in every map, place the leader adjacent to it, walk into it, assert the map changed to `Destination`, then simulate 30 idle ticks and assert the map didn't change again (no bounce-back).
  - **Small map camera:** on `castle`, after walking, the camera offset is (0,0).
  - **Trolley:** on `plane2`, walking into the `Movable` moves it exactly one map tile (24px) in that direction, after 8 ticks.
- [ ] **Step 2: Run** `$GODOT --headless --path godot res://tools/WalkSmoke.tscn` → exit 1.
- [ ] **Step 3: Implement** `PartyState`, `Game`, `GameMap.Activate`/`ArrivalPoint`, `MapCharacter`, `PlayerController`, `Main`, and set `Main.tscn` as the main scene and `Game` as an autoload in `project.godot`.
- [ ] **Step 4: Run** `WalkSmoke` → `VERIFY OK`; `dotnet test godot-tests` still green.
- [ ] **Step 5: Manual play check.** Run the game (`Godot_v4.8-stable_mono_win64.exe --path godot`). Walk around the plane with the arrows. Phil should follow, nothing should be diagonal, the camera should scroll and stop at the edges, and the door should lead to the overworld. Pressing X facing Joshua should print the interaction. Take screenshots.
- [ ] **Step 6: Commit** "Walkable maps with party following, portals and pushable trolley".

---

### Task 8: Wire up the unreachable maps

**Files:**
- Modify: `godot/tools/ExtraPortals.cs`; regenerate `godot/maps/*.tscn`
- Modify: `godot/tools/WalkSmoke.cs`

**Interfaces:**
- Consumes: `ExtraPortals.All` (Task 6), `PortalSmoke` (Task 7).

Per the spec: keep every existing portal; plane door → `mode7` (already done); add entrances on `mode7` to `castle`, `dungeon` and `airplane` at plausible spots; add `dungeon` → `dungeon2` and `castle` → `test`. With the default `Id`/`ArrivalId` scheme from Task 6 (`to_<destination>` / `to_<source>`), a new portal and its return portal find each other automatically. Set them by hand only where a map has two portals to the same destination.

- [ ] **Step 1: Choose spots.** Open `mode7` in the editor and find three walkable, reachable spots that look like entrances: a building or castle tile for `castle`, a cave or dark tile for `dungeon`, and somewhere near the airship or an open field for `airplane`. In `dungeon`, find a dead end for → `dungeon2`. In `castle`, find an interior spot for → `test`. Record the coordinates and the reason for each in a comment in `ExtraPortals.cs`. Add return portals where a destination lacks one (`airplane` → `mode7`, `dungeon2` → `dungeon`, `test` → `castle` already exists).
- [ ] **Step 2: Extend `WalkSmoke`** with `Reachability`: a BFS over portal links starting from `plane2` reaches all 8 maps.
- [ ] **Step 3: Run** `WalkSmoke` → `Reachability` FAILs.
- [ ] **Step 4: Fill in `ExtraPortals.All`**, rerun `ImportMaps`, then `ImportSmoke` and `WalkSmoke` → `VERIFY OK`.
- [ ] **Step 5: Manual check:** walk from the plane to each map and back. Each new entrance should be reachable on foot (not inside walls), and arrival shouldn't bounce back.
- [ ] **Step 6: Commit** "Connect every imported map to the world".

---

## Plan-level done

`dotnet test godot-tests`, `VerifyData`, `ImportSmoke` and `WalkSmoke` all pass. Pressing Play starts on the plane with Carl and Phil following. Every map is reachable from the plane through portals. Characters, items, spells and maps open and edit in the Godot editor.
