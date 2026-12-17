# Saganrpg Godot Port — Plan 2: Dialog, Boxes, Shop and Screens Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On the walkable world from Plan 1, you can talk to NPCs through master's prompt/choice dialog boxes, open treasure boxes (gift cards or items, and they stay open), browse Joshua's shop, and press P for the character screen and its equipment screen. Everything looks and behaves like master, with master's crashes and dead ends fixed.

**Architecture:**
- The rules live in `godot/Core/Ui/` and `godot/Core/Dialog/` as pure C# with xUnit tests: menu navigation, the dialog state machine and box loot parsing.
- A small UI kit in `godot/Ui/` rebuilds master's `Screen`: rounded blue boxes, an animated pointer, menus in vertical/horizontal/column layouts, and key-up input.
- Each screen (dialog, shop, character, equipment) is a `Screen` subclass. Screens are hosted on a `CanvasLayer` in `Main.tscn` and opened through `Game`.
- A `UiDirector` node turns `Game.InteractRequested` and the menu key into screens. Box and loot state lives in `Game`, so it survives map changes.

**Tech Stack:** Godot 4.8 .NET (C#, net10.0 with RollForward=Major), xUnit for Core tests, headless tool scenes for runtime checks.

**Spec:** `docs/superpowers/specs/2026-12-16-godot-port-design.md`. Read "Dialog and shop", "On the map" and "Input". Also read the notes from Plan 1: `docs/superpowers/plans/2026-12-16-godot-port-1-notes.md`.

**This is plan 2 of 4.** Plan 3 (combat) handles `Game.EncounterRequested` and reuses `UiBar` and the UI kit. Plan 4 is Mode 7, random encounters and debug.

## Global Constraints

**Repo and tools**
- Work on a new branch `godot-port-2` made from `godot-port`, in a git worktree. `godot-port` is `master` (which contains Plan 1) plus this plan. Do not switch the main folder `D:\dev\saganrpg`: it is a detached checkout with uncommitted build output.
- Every git command needs `-c safe.directory=*`.
- `$GODOT` = `D:\dev\Godot_v4.8-stable_mono_win64\Godot_v4.8-stable_mono_win64_console.exe`.
- Build with `dotnet build godot/Saganrpg.csproj` (0 warnings). Test with `dotnet test godot-tests`.
- Run a tool scene with `$GODOT --headless --path godot res://tools/<Name>.tscn`. It prints `VERIFY OK` and exits 0 on success.
- C# only, namespace root `Saganrpg`. Core (`godot/Core/**`) has no Godot types: it is compiled into the xUnit project by link.
- Original repo files (`src/`, `maps/`, `characters.xml`, `items.xml`, …) are read-only.

**Generated content**
- The generated scenes (`godot/maps/*.tscn`) and resources (`godot/data/**`) are the source of truth. Never re-run `ImportMaps`.
- `ConvertData` only runs with `-- --force`. Afterwards revert every regenerated file whose only change is id churn.

**Runtime state**
- Never change a `CharacterData`/`ItemData` resource at runtime: they are shared cached instances. Runtime state lives in `PartyState` / `Game`.
- In data, `Action == ""` and `PromptId`/`PortraitIndex == -1` mean "none".
- Release the input lock only through `Game.UnlockInput()`. Never set `InputLocked = false` directly.

**Display and look**
- 640×480 viewport, Nearest filtering, integer scaling (already set in Plan 1).
- UI text is the `pixChicago.ttf` font at 10 px, white, with a 1 px black drop shadow offset (1,1) and no blur, matching master's `Global.makeText`. Disabled menu text is at 50% alpha.
- Boxes are colour `#5fa7cd` with rounded corners (master's `Screen.DEFAULT_BOX_COLOR`). Content is inset 10 px and clipped.
- Sprite indices are 0-based into `assets/tileset.png` (48 px tiles, 17 per row) or `assets/tileset24.png` (24 px tiles, 34 per row), exactly as master's `copyPixels((i % cols) * size, (i / cols) * size)`:
  - pointer frames: 48-px tiles 323, 324, 325, 324, cycling every 160 ms;
  - box closed / open: 48-px tiles 56 / 57;
  - UI bar caps: 24-px tile 7;
  - portraits and item icons: 48-px index from data.

**Input on screens (master's `GameInputScreen`)**
- Every screen key fires on key **release**.
- Arrows navigate the current box by its layout:
  - vertical: Up/Down;
  - horizontal: Left/Right;
  - columns(n): Up/Down ±n, Left/Right ±1;
  - free: Left/Up −1, Right/Down +1.
- X (`accept`) runs the selected item's accept action, or the box's default accept if it has no items.
- Z (`cancel`) runs the selected item's cancel action, or the box's default cancel. Pressing a key that has no action does nothing; it must never crash (master crashed here).
- Only one screen is active at a time. The map ignores input while a screen is open.

## Review Focus

1. **The X that closes a screen must not reopen it.** Releasing X on the last dialog line closes the dialog. The same release must not also count as a fresh interaction with the NPC still in front of the leader; the same goes for P and the character screen. Pinned by `UiSmoke.CloseDoesNotRetrigger` (Task 4) and `UiSmoke.MenuKeyDoesNotRetrigger` (Task 5).
2. **Boxes stay looted.** Loot a box, leave the map and come back: the box is still open, and interacting gives nothing (no gift-card farming). Pinned by `UiSmoke.BoxStaysOpenAcrossMaps` (Task 4).
3. **Empty or unusual menus.** Examples:
   - the equipment screen's inventory with nothing in it;
   - a shop with no stock;
   - a box whose contents are empty, malformed or name an unknown item.
   Each does nothing sensible, with a `GD.PushWarning` where data is wrong, and never throws or soft-locks input. Pinned by `MenuNavTests.Empty_*` / `AllDisabled_*` (Task 2), `LootTests.Malformed_*` (Task 2), `UiSmoke.EmptyInventoryEquip` (Task 5) and `UiSmoke.BadBoxContents` (Task 4).
4. **Long content.** Joshua's longest random line is wider than the dialog box, so text wraps inside the box (master overflowed it). A list longer than its box scrolls so the selected item is always fully visible. Pinned by `UiSmoke.DialogTextWraps` (Task 4) and `UiSmoke.MenuScrollsToSelection` (Task 3).
5. **Choosing a choice whose prompt doesn't exist, or a prompt with an unknown action.** The dialog ends cleanly, with no crash or hang. Pinned by `DialogRunnerTests.MissingPrompt_Ends` and `UnknownAction_ReportsAction` (Task 2).

---

### Task 1: Data fixes, item catalog and party runtime state

**Files:**
- Modify: `godot/Core/Source/CharacterDef.cs`, `godot/Core/Source/SourceData.cs`
- Modify: `godot/DataTypes/DialogPromptData.cs`, `godot/DataTypes/CharacterData.cs`, `godot/tools/ConvertData.cs`, `godot/tools/VerifyData.cs`
- Regenerate: `godot/data/characters/*.tres` (keep only the intended diffs)
- Create: `godot/World/ItemCatalog.cs`, `godot/Core/Ui/ItemLabels.cs`
- Modify: `godot/World/PartyState.cs`
- Test: `godot-tests/SourceDataTests.cs` (extend), `godot-tests/ItemLabelsTests.cs`

**Interfaces:**
- Consumes: `SourceData.LoadCharacters`, `PromptDef`, `DialogPromptData`, `PartyState` (Plan 1).
- Produces:
  - **Prompt data:**
    - `PromptDef(int Id, string Type, string Text, IReadOnlyList<int> ChoiceIds, string? Action, IReadOnlyList<string> RandomTexts, int? PromptId)`. `Text` is the prompt's own text with `<random>` children excluded, trimmed. `RandomTexts` holds each `<random>` child's text, trimmed, in order.
    - `DialogPromptData`: `[Export] string[] RandomTexts` (default empty) and `[Export] int PromptId` (default -1).
  - **Portraits:** `CharacterDef` gains `PortraitWidth`/`PortraitHeight` (`int?`). `CharacterData` gains `[Export] Vector2I PortraitSize` (zero = none).
  - **Item catalog:** `public static class ItemCatalog { IReadOnlyList<ItemData> All; ItemData? ById(int id); ItemData? ByName(string name); }`, in `Saganrpg.World`.
    - Loads every resource under `res://data/items/` once, using `ResourceLoader.ListDirectory` so it works in exported builds.
    - `ByName` ignores case.
  - **Labels:** `public static class ItemLabels { string Inventory(string name, int quantity); }`. Returns `name` when quantity ≤ 1, otherwise `$"{name} x{quantity}"` (master's EquipmentScreen).
  - **PartyState additions:**
    - `public static readonly string[] EquipmentSlots = { "L. Hand", "R. Hand", "Arms", "Torso", "Legs", "Head", "Neck" }` (master's `Character.slots` order).
    - `Dictionary<string,int> Hp`, `Mp` keyed by character id, both set to the data's max for every member at `Boot()`.
    - `int? EquippedItem(string characterId, string slot)`.
    - `void AddMember(CharacterData c)`, used by `Boot()`.

- [ ] **Step 1: Write failing tests.** Add these to `SourceDataTests` against the real `characters.xml`:
  - `Joshua_InitialPrompt_HasThreeRandomTexts`: joshua's prompt 1 has `RandomTexts.Count == 3`; `RandomTexts[0] == "I'm so proud of my stock. Here, take a look."`; `Text == ""`.
  - `Townsman_Prompt_HasNoRandomTexts`: prompt 1 has `Text == "I intend to murder you."` and `RandomTexts` empty.
  - `Carl_PortraitSize_Is150`: portrait index 774, width 150, height 150.

  Add `ItemLabelsTests`: `Inventory("Bomb", 1) == "Bomb"`, `Inventory("Chip", 5) == "Chip x5"`, `Inventory("Chip", 0) == "Chip"`.
- [ ] **Step 2: Run** `dotnet test godot-tests`. Expected: the new tests fail to compile or fail.
- [ ] **Step 3: Implement the parser and type changes** listed under Interfaces. In `ConvertData`, copy `RandomTexts`, `PromptId` (null → -1) and `PortraitSize` into the resources.
- [ ] **Step 4: Regenerate the data.**
  1. Run `dotnet test godot-tests` (all pass), then `dotnet build godot/Saganrpg.csproj`.
  2. Run `$GODOT --headless --path godot res://tools/ConvertData.tscn -- --force`.
  3. Inspect `git -c safe.directory=* diff --stat godot/data`. Keep only diffs that add `RandomTexts` (joshua), `PromptId` and `PortraitSize` values, and that change joshua's prompt 1 `Text`. Revert pure id churn with `git checkout -- <file>`.
- [ ] **Step 5: Extend VerifyData.** It should assert:
  - joshua's `Dialog.Prompts[0].RandomTexts.Length == 3`;
  - carl's `PortraitSize == (150,150)`;
  - `ItemCatalog.ByName("chip")?.Name == "Chip"`;
  - `ItemCatalog.ById(1)?.Name == "Rare Shoes"`;
  - `ItemCatalog.All.Count` equals the number of `.tres` files under `godot/data/items`.
- [ ] **Step 6: Implement the `PartyState` additions and `ItemCatalog`.** Run VerifyData and WalkSmoke. Expected: `VERIFY OK` for both.
- [ ] **Step 7: Commit** with message "Keep random dialog lines and portrait sizes; add item catalog and party HP/MP".

---

### Task 2: Core rules: menu navigation, dialog runner, box loot

**Files:**
- Create: `godot/Core/Ui/MenuNav.cs`, `godot/Core/Dialog/DialogScript.cs`, `godot/Core/Dialog/DialogRunner.cs`, `godot/Core/Dialog/Loot.cs`
- Test: `godot-tests/MenuNavTests.cs`, `godot-tests/DialogRunnerTests.cs`, `godot-tests/LootTests.cs`

**Interfaces:**
- Produces (namespace `Saganrpg.Core.Ui` / `Saganrpg.Core.Dialog`):
  - **Menu navigation:**
    - `public enum MenuLayout { Vertical, Horizontal, Columns, Free }`
    - `public sealed class MenuNav { MenuNav(MenuLayout layout, int columns = 0); void SetItems(IReadOnlyList<bool> enabled); int Count; int Selected; bool SelectFirstEnabled(); bool Move(Direction d); bool Step(int offset); }`
    - `Move` maps a direction to an offset by layout, as in Global Constraints. Directions that don't apply to the layout return false.
  - **Dialog script:**
    - `public sealed record DialogPrompt(int Id, string Type, string Text, IReadOnlyList<string> RandomTexts, IReadOnlyList<int> ChoiceIds, string Action, int PromptId)`
    - `public sealed record DialogChoice(int Id, string Text, int PromptId)`
    - `public sealed class DialogScript { DialogScript(IReadOnlyList<DialogPrompt> prompts, IReadOnlyList<DialogChoice> choices); static DialogScript Message(string text); }`
  - **Dialog runner:**
    - `public abstract record DialogOutcome { sealed record End; sealed record Encounter; sealed record Action(string Name); }`
    - `public sealed class DialogRunner { DialogRunner(DialogScript s, Func<int,int> randomBelow); void Start(); string Text; IReadOnlyList<string> Choices; bool IsFinished; DialogOutcome? Outcome; void Accept(int choiceIndex = 0); }`
  - **Loot:**
    - `public abstract record Loot { sealed record Money(int Amount); sealed record Item(string Name, int Quantity); sealed record Nothing(string Reason); }`
    - `public static class LootParser { static Loot Parse(string contents, int quantity, Func<int,int,int> randRangeInclusive); }`

**Rules (from master):**
- **`MenuNav.Step(offset)`.** With no items, or no enabled items, it returns false and `Selected` is unchanged. Otherwise:
  1. Set `n = Selected + offset`.
  2. If `n > Count-1`, set `n = offset - 1`. If `n < 0`, set `n = Count + offset`. These are master's wrap formulas. Clamp the result into `[0, Count-1]`.
  3. While item `n` is disabled, step one place in the direction of `offset`, wrapping around the ends.
- **`SelectFirstEnabled`** picks the lowest enabled index. It returns false when there is none.
- **`DialogRunner.Start`** shows the first prompt whose `Type == "initial"`, or the first prompt if none is. With no prompts the runner is finished with `End`.
- **Showing a prompt.** `Text` is a uniformly random entry of `RandomTexts` (`randomBelow(count)`) when there are any, else `Text`. `Choices` lists the texts of the choices in `ChoiceIds` order, skipping ids that don't exist.
- **`Accept(i)` on a prompt with choices** goes to the prompt whose id is `choice[i].PromptId`. If there is no such prompt, the runner finishes with `End`.
- **`Accept()` on a prompt without choices:**
  - `Action == "prompt"` with `PromptId >= 0` goes to that prompt; a missing prompt finishes with `End`.
  - `"encounter"` finishes with `Encounter`.
  - `""` or `"end"` finishes with `End`.
  - Anything else (e.g. `"loot"`) finishes with `Action(name)`.

  **Deviation (my call):** master fired `encounter` and `loot` the moment the prompt appeared, so "Agreed." and "Cruel. Very cruel of you." were never readable. Here they fire on X after the line is shown.
- **`DialogScript.Message(text)`** is one initial prompt with no choices and no action.
- **`LootParser.Parse`:**
  - `"money random"` gives `Money(randRange(1, 8))` (master's `getRandomMoney`).
  - `"money <n>"` gives `Money(n)`.
  - `"item <name>"` gives `Item(name, max(quantity, 1))`. **Deviation:** master ignored quantity and always added 1.
  - Anything else (empty, unknown keyword, non-numeric amount, missing name) gives `Nothing(reason)`.

- [ ] **Step 1: Write the MenuNavTests.**

  | Test | Setup | Action | Expected |
  |---|---|---|---|
  | `Vertical_DownFromLast_WrapsToFirst` | 4 enabled, Selected 3 | `Move(Down)` | Selected 0 |
  | `Vertical_UpFromFirst_WrapsToLast` | 4 enabled, Selected 0 | `Move(Up)` | Selected 3 |
  | `Columns3_DownPastEnd_UsesMasterWrap` | 7 enabled, Selected 5 | `Move(Down)` | Selected 2 |
  | `Columns3_UpPastStart_UsesMasterWrap` | 7 enabled, Selected 1 | `Move(Up)` | Selected 4 |
  | `Disabled_IsSkipped` | `[T,F,T]`, Selected 0 | `Move(Down)` | Selected 2 |
  | `Vertical_LeftRight_DoNothing` | — | `Move(Left)` | returns false, Selected unchanged |
  | `Empty_MoveReturnsFalse` | no items | `Move` | returns false |
  | `AllDisabled_SelectFirstEnabledReturnsFalse` | all disabled | `SelectFirstEnabled()` | returns false |

- [ ] **Step 2: Write the DialogRunnerTests.** They use a script built in the test that mirrors the townsman and boxman data, with `randomBelow = n => n - 1`.

  | Test | Path | Expected |
  |---|---|---|
  | `Start_ShowsInitialPromptAndChoices` | Start | text "I intend to murder you.", choices ["Don't.", "Let's do this."] |
  | `ChooseLetsDoThis_ThenAccept_Encounter` | Start, `Accept(1)` | text "Agreed.", not finished |
  | (same test, continued) | `Accept()` | `Outcome is Encounter` |
  | `ChooseDont_ThenAccept_End` | Start, `Accept(0)`, `Accept()` | text "Alright." after the first `Accept`, then `Outcome is End` |
  | `LootPrompt_ReportsAction` | the boxman path | `Outcome == Action("loot")` |
  | `RandomTexts_PicksByRandomBelow` | prompt with 3 random texts | `Text` is the third one |
  | `MissingPrompt_Ends` | a choice with PromptId 99 | `Outcome is End` |
  | `UnknownAction_ReportsAction` | action "dance" | `Action("dance")` |
  | `PromptAction_FollowsPromptId` | action "prompt", PromptId 2 | shows prompt 2 |
  | `Message_AcceptEnds` | `DialogScript.Message("x")` | text "x", no choices, `Accept()` gives `End` |
  | `NoPrompts_FinishedOnStart` | empty script | `IsFinished` and `End` |

- [ ] **Step 3: Write the LootTests.**

  | Test | Input | Expected |
  |---|---|---|
  | `MoneyRandom_UsesOneToEight` | "money random" | `randRange` called with (1, 8); result `Money` of its return |
  | `MoneyFixed` | "money 5" | `Money(5)` |
  | `Item_UsesQuantity` | "item chip", qty 5 | `Item("chip", 5)` |
  | `Item_ZeroQuantityMeansOne` | "item chip", qty 0 | `Item("chip", 1)` |
  | `Malformed_Empty` | "" | `Nothing` |
  | `Malformed_UnknownKeyword` | "gold 5" | `Nothing` |
  | `Malformed_BadAmount` | "money lots" | `Nothing` |
  | `Malformed_MissingName` | "item" | `Nothing` |

- [ ] **Step 4: Run** `dotnet test godot-tests`. Expected: the new tests fail.
- [ ] **Step 5: Implement `MenuNav`, `DialogScript`, `DialogRunner` and `LootParser`** per the Rules.
- [ ] **Step 6: Run** `dotnet test godot-tests`. Expected: all pass.
- [ ] **Step 7: Commit** with message "Core rules for menus, dialogs and box loot".

---

### Task 3: UI kit: boxes, pointer, screens, UI bar

**Files:**
- Create: `godot/Ui/UiGraphics.cs`, `godot/Ui/ui_theme.tres`, `godot/Ui/MenuBox.cs`, `godot/Ui/Screen.cs`, `godot/Ui/UiBar.cs`, `godot/Ui/UiBar.tscn`
- Modify: the font import settings `godot/assets/fonts/pixChicago.ttf.import` and `chicago_normal.ttf.import` (antialiasing off, hinting none, subpixel positioning off)
- Modify: `godot/World/Game.cs`, `godot/World/Main.tscn`
- Create: `godot/tools/UiSmoke.cs`, `godot/tools/UiSmoke.tscn`, `godot/tools/UiShots.cs`, `godot/tools/UiShots.tscn`

**Interfaces:**
- Consumes: `MenuNav` (Task 2), `Game.InputLocked`/`UnlockInput`/`EndTick` (Plan 1).
- Produces:
  - **Graphics helpers:** `public static class UiGraphics { AtlasTexture Tile48(int index, Vector2I? size = null); AtlasTexture Tile24(int index); }`. Regions use master's index→pixel formula; `size` defaults to one tile.
  - **`MenuBox : Control`** (Saganrpg.Ui):
    - `static MenuBox Create(Rect2I rect, MenuLayout layout, int columns = 0)`
    - `void AddText(string text)`
    - `void AddMenuText(string label, Action? onAccept = null, Action? onCancel = null, bool enabled = true)`
    - `void AddMenuItem(Control item, Action? onAccept = null, Action? onCancel = null, bool enabled = true)`
    - `void Clear()`
    - `Action? DefaultAccept`, `DefaultCancel`
    - `int SelectedIndex`
    - `bool Select(int index)`, `bool Move(Direction d)`
    - `void Accept()`, `void Cancel()`
    - `IReadOnlyList<string> ItemLabels` (the text of each menu text item; empty string for non-text items)
    - `string BodyText` (the joined static text)
    - `bool PointerVisible`
    - `Vector2 ScrollOffset`
    - `Rect2 SelectedItemRectInView` (for tests)
  - **`Screen : Control`** (abstract):
    - `protected MenuBox AddBox(string name, Rect2I rect, MenuLayout layout, int columns = 0)`
    - `protected void SwitchBox(string name)`: makes the box current, selects its first enabled item, and shows the pointer only there and only if it has items.
    - `MenuBox? CurrentBox`, `MenuBox Box(string name)`
    - `public void Press(StringName action)`: the test hook. `_UnhandledInput` calls it on the release of `move_*`, `accept` or `cancel` while this screen is `Game.CurrentScreen`, and marks the event handled.
    - `public virtual void OnOpened()`
  - **Game additions:**
    - `public Control? ScreenHost { get; set; }`
    - `public Screen? CurrentScreen { get; }`
    - `public void OpenScreen(Screen s)`: frees any current screen, adds `s` to `ScreenHost`, sets `InputLocked = true` and calls `s.OnOpened()`.
    - `public void CloseScreen()`: frees the current screen and calls `UnlockInput()`.
    - `[Signal] ScreenChanged(Node? screen)`.
  - **`UiBar : Control`:**
    - `[Export] Color FillColor`, `[Export] string Label`, `int Max`, `int Value`
    - `void SetValue(int v, bool animate = true)`
    - `float FillFraction`, for tests: it ends at `floor(v/max*100)/100`.
  - **Main.tscn:** a `UiLayer` (CanvasLayer, layer 10) with a full-rect `ScreenHost` Control (mouse filter ignore). `Main._Ready` sets `Game.ScreenHost`.

**Look (master's `Screen.addBox` / `addMenuText` / `UIBar`):**
- **Box and pointer:**
  - The box is a rounded rect of `#5fa7cd`. Use a `StyleBoxFlat` with corner radius 10 and anti-aliasing off. If the screenshot shows smoothed corners, instead blit 8×8 quarters of 24-px tile 6 tinted to the box colour into each corner, as master did.
  - Content area is the rect inset by 10, clipped (`ClipContents`), scrolled by `ScrollOffset`.
  - The pointer is 48×48. It sits over the box at (selected.x − 38, selected.y − scroll.y − 6) in content coordinates, offset by the content inset. It animates per the Global Constraints.
- **Vertical layout:**
  - Static text starts at (0,0), autowrapped to the content width. **Deviation:** master didn't wrap.
  - The first menu text goes at x 20 when the box has static text (else x 0), and y = Σ(text height + 20).
  - Each following menu text sits directly below the previous one (y = prev.y + prev.height).
  - Non-text menu items sit at x 0, y = prev.y + prev.height + 10.
- **Horizontal layout:** x = prev.x + prev.width + 10, y = 0.
- **Columns(n) layout:** x = (index % n) × contentWidth / n, y = (index / n) × itemHeight.
- **Scrolling:** after a selection change, scroll the least distance that makes the selected item fully visible. **Deviation:** master's up-scroll rule could leave the item hidden.
- **`UiBar`:**
  - Size 88×8 with a flat `FillColor` fill.
  - Left cap: the first 7 px of 24-px tile 7. Right cap: its last 7 px, at x = ceil(fraction × 88 − 7).
  - On value change, the fill width and right cap tween over 1 s with cubic ease-out.
  - The label is in the `chicago_normal.ttf` font at 8 px, black, at (−5,−6).

- [ ] **Step 1: Start `UiSmoke`.** Use the same `Fail`/`Check`/`VERIFY OK` pattern as `WalkSmoke`. It instantiates `Main.tscn`, disables PlayerController physics and drives screens via `Press`. Add three checks that build a small `TestScreen` inside the smoke file:
  - `MenuScrollsToSelection`: a vertical box 100 px tall with 30 menu texts. `Select(29)`; then `SelectedItemRectInView` lies within the content rect. `Select(0)`; then `ScrollOffset.Y == 0`.
  - `EmptyBoxIsSafe`: a box with no items. Press accept, cancel and down. Expected: no exception, the default actions (if set) run once, `PointerVisible == false`.
  - `OpenCloseLocksInput`: `OpenScreen` gives `InputLocked`. `CloseScreen()` then one `SimulateTick(null)` gives `!InputLocked` and `CurrentScreen == null`.
- [ ] **Step 2: Run UiSmoke.** Expected: it fails to compile or fails.
- [ ] **Step 3: Build the UI kit:** `UiGraphics`, the theme, `MenuBox`, `Screen`, `UiBar`, the Game screen API and the `Main.tscn` UI layer, per Interfaces and Look. The theme sets the default font to pixChicago 10 with the shadow, and is assigned as the `ScreenHost` theme.
- [ ] **Step 4: Run** UiSmoke and WalkSmoke. Expected: `VERIFY OK` for both.
- [ ] **Step 5: Add `UiShots`.** It's a non-headless tool scene. It takes `-- --out <dir>`, opens a demo `TestScreen` with a vertical box (text plus 3 choices), a 3-column box and a `UiBar` at 60%. It waits 1.2 s and saves the viewport to `<dir>/kit.png`, then quits.
  - Run it with `$GODOT --path godot res://tools/UiShots.tscn -- --out <scratch dir>` (not headless).
  - Look at `kit.png`: crisp pixel font, rounded blue boxes, pointer left of the first choice, bar with end caps.
  - Report anything that doesn't match the Look section.
- [ ] **Step 6: Commit** with message "UI kit: menu boxes, pointer, screens and UI bar".

---

### Task 4: Dialogs, boxes and NPC interactions

**Files:**
- Create: `godot/Ui/DialogBox.cs`, `godot/Ui/UiDirector.cs`
- Modify:
  - `godot/World/Game.cs` (encounter signal, opened boxes);
  - `godot/World/GameMap.cs` (apply box state on `Activate`);
  - `godot/World/Objects/BoxObject.cs` (open state and sprite);
  - `godot/World/Main.tscn` (add `UiDirector`);
  - `godot/tools/WalkSmoke.cs` (close screens its interaction case opens);
  - `godot/tools/UiSmoke.cs`, `godot/tools/UiShots.cs`.

**Interfaces:**
- Consumes:
  - from Task 2: `DialogRunner`, `DialogScript`, `LootParser`;
  - from Task 1: `ItemCatalog`, `ItemLabels`, `PartyState`;
  - from Task 3: `Screen`/`MenuBox`;
  - from Plan 1: `Game.InteractRequested`, `NpcSpawn.Character`/`ShopItemIds`, `BoxObject.Contents`/`Quantity`.
- Produces:
  - **`DialogBox : Screen`:**
    - `static DialogBox Create(DialogScript script, Action<DialogOutcome> onFinished)`
    - `static DialogScript ScriptFrom(DialogData data)`: maps resources to Core records.
    - `string Text`, `IReadOnlyList<string> Choices`
    - Layout: one vertical box "dialog" at (20, 280, 600, 125), which is master's (20, stageHeight − 200, width − 40, 125).
    - X with choices runs `Accept(selected)`; X without choices runs `Accept()`. When the runner finishes, the box calls `Game.CloseScreen()` and then `onFinished(outcome)`. Z does nothing.
  - **Game additions:**
    - `[Signal] EncounterRequested(NpcSpawn source)`
    - `public HashSet<string> OpenedBoxes` (keys `"<mapName>:<box node name>"`)
    - `public static string BoxKey(string map, BoxObject box)`
  - **`BoxObject` additions:** `bool Opened { get; }` and `void SetOpened()`, which switches its `Sprite` child's region to 48-px tile 57 (closed is 56). The blocker stays.
  - **`UiDirector : Node`** in `Main.tscn`, with these exports:
    - `[Export] CharacterData? BoxDialogSource`, set to `res://data/characters/boxman.tres`;
    - `[Export] string MoneyMessage = "You found {0} gift cards!"`;
    - `[Export] string ItemMessage = "You found {0}!"`.

    It handles `InteractRequested` like this:
    - **`NpcSpawn` with `ShopItemIds.Count > 0`:** opens the `ShopScreen` (Task 5; until then, log it). This is data-driven, replacing master's `npc.name == "joshua"` check. Same effect: Joshua's shop opens with no dialog first.
    - **`NpcSpawn` whose `Character.Dialog` is set:** opens a `DialogBox`. If the outcome is `Encounter`, it emits `EncounterRequested(spawn)` and logs `Encounter requested: <id>`. Plan 3 connects it.
    - **`BoxObject`, not opened:** opens a `DialogBox` from `BoxDialogSource.Dialog`. If the outcome is `Action("loot")`:
      - mark it opened (`SetOpened` and add to `OpenedBoxes`);
      - `Money` adds to `Party.GiftCards` and shows `MoneyMessage`;
      - `Item` is looked up with `ItemCatalog.ByName`, adds `Quantity` and shows `ItemMessage` with `ItemLabels.Inventory(item.Name, qty)`;
      - `Nothing`, or an unknown item, calls `GD.PushWarning` with the map, box and reason. The box still opens and no message is shown.
    - **`BoxObject` already opened:** nothing (master's DEAD_BOX).
    - **Airship and anything else:** nothing (Plan 4).
  - **`GameMap.Activate`** calls `SetOpened()` on every `BoxObject` whose key is in `Game.OpenedBoxes`.

- [ ] **Step 1: Add the failing UiSmoke cases.** Each one drives the dialog via `Game.EmitSignal(InteractRequested, target)` and `CurrentScreen.Press(...)`, and finishes with `!InputLocked` after one `SimulateTick(null)`. All run on `mode7` (`ChangeMap("mode7")`).

  | Case | Steps | Expected |
  |---|---|---|
  | `TownsmanFight` | interact `Npc_townsman` | text "I intend to murder you.", choices ["Don't.", "Let's do this."] |
  | | press `move_down`, `accept` | "Agreed." |
  | | press `accept` | screen closed, `EncounterRequested` fired once with the townsman spawn |
  | `TownsmanDecline` | "Don't." → "Alright." → accept | closed, no encounter |
  | `BoxMoney` (`Box`, "money random") | interact | boxman's text "I may have something for you, but its retrieval would mean the end of my life." |
  | | accept "Give it to me." | "Cruel. Very cruel of you." |
  | | accept | text matches `You found (\d+) gift cards!` with 1 ≤ N ≤ 8, `GiftCards` grew by N, `Opened`, sprite region is tile 57 |
  | | accept | closed |
  | `BoxDecline` (`Box_2`) | "That price is too high." → "Thank you." → accept | closed, box not opened, inventory unchanged |
  | `BoxItemQuantity` (`Box_3`, "item chip" ×5) | loot it | Chip count +5, message "You found Chip x5!" |
  | `BoxStaysOpenAcrossMaps` | after `BoxMoney`, `ChangeMap("moon")`, `ChangeMap("mode7")` | `Box` is `Opened` with sprite tile 57; interacting opens no screen; `GiftCards` unchanged |
  | `BadBoxContents` | add a `BoxObject` named `BadBox` with `Contents = "item nonexistent"` to the current map's `Actors`, interact, loot | a warning, box opened, the screen closes on the loot accept with no message shown, input unlocks |
  | `DialogTextWraps` | open a `DialogBox` on joshua's dialog with a random pick of index 2 (inject `randomBelow`; give `DialogBox.Create` an optional `Func<int,int>`) | the dialog box's body label height > one line and its width ≤ the content width |
  | `CloseDoesNotRetrigger` | open a dialog via `_player.AcceptPressed(); _player.AcceptReleased()` with the leader against the townsman (reuse WalkSmoke's way of standing next to an NPC, or set `_lastBlocked` through a walk into it). Walk through to "Alright.", then in the same tick press `accept` on the screen and call `_player.AcceptPressed(); _player.AcceptReleased(); SimulateTick(null)` | `CurrentScreen == null` and no new screen opened |

- [ ] **Step 2: Run UiSmoke.** Expected: the new cases fail.
- [ ] **Step 3: Implement** `DialogBox`, the `Game` additions, the `BoxObject` open state, `GameMap.Activate` box restore and `UiDirector` per Interfaces. Update WalkSmoke's existing `Interaction` case so it closes any screen the interaction opened (`Game.CloseScreen()` plus one tick) before the next case.
- [ ] **Step 4: Run** UiSmoke, WalkSmoke, VerifyData and ImportSmoke, plus `dotnet test godot-tests`. Expected: all `VERIFY OK` / pass.
- [ ] **Step 5: Extend UiShots** with `dialog-townsman.png` (the initial prompt with choices) and `box-message.png` ("You found … gift cards!"). Run UiShots and look at both images: the box sits at the bottom of the screen, the text is crisp, the choices are indented with the pointer beside the selected one.
- [ ] **Step 6: Commit** with message "Dialog boxes, NPC conversations and treasure boxes".

---

### Task 5: Shop, character and equipment screens

**Files:**
- Create: `godot/Ui/ShopScreen.cs`, `godot/Ui/CharacterScreen.cs`, `godot/Ui/EquipmentScreen.cs`
- Modify:
  - `godot/Ui/UiDirector.cs` (shop, menu key);
  - `godot/World/Game.cs` (`MenuRequested` signal);
  - `godot/World/PlayerController.cs` (menu key on release, armed like accept);
  - `godot/tools/UiSmoke.cs`, `godot/tools/UiShots.cs`.

**Interfaces:**
- Consumes: `Screen`/`MenuBox`/`UiBar` (Task 3), `ItemCatalog`/`ItemLabels`/`PartyState` (Task 1), `UiDirector` (Task 4).
- Produces:
  - `[Signal] Game.MenuRequested()`. `PlayerController` emits it when `menu` (P) is released after being pressed while input was free. Add the hooks `MenuPressed()`/`MenuReleased()`, mirroring `AcceptPressed`/`AcceptReleased`. `UiDirector` opens a `CharacterScreen` on it.
  - `ShopScreen.Create(IReadOnlyList<ItemData> stock)`, `CharacterScreen.Create(PartyState party)` and `EquipmentScreen.Create(PartyState party)`, each a `Screen`.

**Screens:** master's rects and flow; fixes are marked.
- **ShopScreen:**
  - Boxes:
    - `items` (10,10,410,440), vertical. Each item is a menu item: a 48×48 icon from `IconSmall` (no icon when -1, keep the 48 px space) plus `Name.ToUpperInvariant()`, centred vertically on the icon.
    - `type` (390,30,100,100), vertical: `BUY`, `SELL`, `EXIT`.
  - Starts in `type`.
    - BUY switches to `items`. SELL does nothing. EXIT, or Z in `type`, closes the shop.
    - In `items`, X does nothing and Z goes back to `type`. **Fix:** master crashed on both.
  - Stock is the spawn's `ShopItemIds` through `ItemCatalog.ById`. Unknown ids are skipped with a warning.
- **CharacterScreen:**
  - Boxes:
    - `characters` (10,10,410,440), vertical. One menu item per party member: the portrait at `PortraitSize` from 48-px index `PortraitIndex`, or a red `#ff0000` 125×125 rect if none.
    - Right of the portrait, at x = portrait width + 10: an HP `UiBar` (label "hp", colour `#ff0000`) at y 0, and an SP `UiBar` (label "sp", colour `#0000ff`) 2 px below the HP bar's full height. Bars use `PartyState.Hp/Mp` over the data's max.
    - **Fix:** master's SP colour `0x0000fff` was a typo. Bar colours are exported so they're editable.
    - `menu` (390,30,200,215), vertical: `EQUIPMENT`, `SCIENCE`, `ITEM`, `EXIT`.
  - Starts in `menu`.
    - X on EQUIPMENT, SCIENCE or ITEM switches to `characters`. X on EXIT, or Z on any menu entry, closes the screen.
    - In `characters`, Z goes back to `menu`. X opens `EquipmentScreen` (replacing this screen) when the menu selection is EQUIPMENT. Otherwise X does nothing (master).
- **EquipmentScreen:**
  - Boxes:
    - `characters` (10,10,620,40), horizontal: each member's `FullName`.
    - `equip` (10,60,620,150), columns 2. One item per `PartyState.EquipmentSlots` entry, showing `"<slot>: "` followed by the item name in grey `#888888`, or `Nothing`.
    - `inventory` (10,220,620,250), columns 3: `ItemLabels.Inventory(name, count)` for each inventory entry in insertion order.
  - Starts in `characters`, with `equip` showing the leader's slots.
    - **`characters`:** X selects that member, refreshes `equip` to their slots and switches to `equip`. Z closes the screen (back to the map, as on master).
    - **`equip`:** X remembers the slot and switches to `inventory`. Z goes back to `characters`.
    - **`inventory`:** X equips that item into the remembered slot for the selected member (`PartyState.Equip`; the item stays in the inventory, as on master), updates the slot's text and goes back to `equip`. Z goes back to `equip`.
    - **Fixes:** master always showed `characters[0]`'s slots, and passed no slot name, so equipping wrote to an "undefined" slot. With an empty inventory, X does nothing and Z goes back.

- [ ] **Step 1: Add the failing UiSmoke cases.**

  | Case | Steps | Expected |
  |---|---|---|
  | `JoshuaShop` | interact `Npc_joshua` | `ShopScreen` open, `type` box current with items ["BUY", "SELL", "EXIT"], `items` labels contain "RARE SHOES" and "STANDARD SWORD" |
  | | accept BUY | `items` is current |
  | | cancel | `type` is current |
  | | down twice, accept | screen closed |
  | `CharacterScreenFlow` | `MenuPressed(); MenuReleased()` | `CharacterScreen` open with 2 character items and menu ["EQUIPMENT", "SCIENCE", "ITEM", "EXIT"] |
  | | accept | `characters` is current |
  | | cancel | back to `menu` |
  | | accept, down (Phil), accept | `EquipmentScreen` open |
  | `EquipBombOnPhilsHead` | in EquipmentScreen: right (Phil), accept; move to the `Head` slot (index 5), accept; select `Bomb`, accept | `Party.EquippedItem("phillip lasko", "Head") == ItemCatalog.ByName("Bomb").Id`, slot text "Head: Bomb", `equip` is current |
  | | cancel, cancel | screen closed, input unlocked after a tick |
  | `EmptyInventoryEquip` | clear `Party.Inventory` (restore it afterwards), open EquipmentScreen, accept member, accept slot, accept in empty `inventory` | nothing equipped, no exception |
  | | cancel | `equip` is current |
  | `MenuKeyDoesNotRetrigger` | close the CharacterScreen with an accept on EXIT, then in the same tick `MenuPressed` while locked, `MenuReleased`, `SimulateTick(null)` | no screen open |

- [ ] **Step 2: Run UiSmoke.** Expected: the new cases fail.
- [ ] **Step 3: Implement** the three screens, `MenuRequested`, the PlayerController menu hooks and the `UiDirector` wiring per Interfaces.
- [ ] **Step 4: Run** UiSmoke, WalkSmoke, VerifyData and ImportSmoke, plus `dotnet test godot-tests`. Expected: all pass.
- [ ] **Step 5: Extend UiShots** with `shop.png` (BUY selected, items box visible), `character.png` (portraits with full hp/sp bars) and `equipment.png` (Phil selected, slots and inventory).
  - Run it and look at all three images. The overlapping boxes match master's rects (the menu box overlaps the characters box on the character screen, as in 2012), and portraits are 150×150.
  - Then play it once for real: `$GODOT --path godot`, press F5. Walk to the townsman, Joshua and a box on the overworld, press P, and equip something. Report anything that feels off.
- [ ] **Step 6: Commit** with message "Shop, character and equipment screens".

---

## Plan-level done

These all pass:
- `dotnet test godot-tests`;
- `VerifyData`, `ImportSmoke`, `WalkSmoke` and `UiSmoke`.

In the game:
- the townsman's dialog offers a fight (which requests an encounter, for Plan 3) or a polite exit;
- boxes give gift cards or items once and stay open across map changes;
- Joshua's shop lists his stock;
- P opens the character screen, and equipment can be changed per character;
- no screen key crashes or traps input.

Dialog lines, the box dialog, shop stock, portraits and the box messages are all editable in the Godot editor.
