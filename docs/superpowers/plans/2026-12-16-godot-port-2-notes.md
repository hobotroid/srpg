# Plan 2 (dialog, boxes, shop, screens): decisions made during execution and notes for Plans 3–4

## Decisions made while building Plan 2
- **Data:** joshua's three `<random>` shop lines are separate again (`DialogPromptData.RandomTexts`). Prompts gained `PromptId` (-1 = none). Carl and Phil have `PortraitSize` 150×150.
- **Dialog runner:** `Accept` with an out-of-range choice, or after the dialog has finished, does nothing. A box item name is every word after "item".
- **Pointer position:** the pointer sits at (item − 38, −6) in box coordinates, as on master, so on boxes at the left screen edge only its fingertip shows. That is master's geometry, kept on purpose. So are the first "hp" label being clipped at the character box's top, and the overlapping boxes.
- **Font:** pixChicago at 10 px has 19 px lines, taller than in Flash, so menus look a bit roomier than in 2012.
- **Boxes:** an opened box gets its own open-sprite texture, because all boxes share one atlas region. Opened boxes are remembered in `Game.OpenedBoxes`, keyed `"<map>:<node name>"`. This is not saved to disk.
- **Interactions:**
  - `UiDirector` ignores interactions and P while a screen is open.
  - An NPC with shop stock opens the shop, replacing master's check for the name "joshua".
  - Returning to a box selects its first item again, as on master.
- **Input:**
  - A screen acts only on a key that was pressed while that screen was open, so a direction held while pressing X can't move the new screen's selection.
  - `Game.OpenScreen` cancels any pending unlock.
  - Only `Game.UnlockInput()` releases the lock. `Game.LockInput()` locks and cancels any pending unlock.

## Carry into Plan 3 (combat)
- **Taking the input lock:** a handler of `Game.EncounterRequested` must, **inside its callback**, either call `Game.OpenScreen` (combat screen) or call `Game.LockInput()` and later `UnlockInput()`. With no handler, the map simply gets its input back, which is how it works now.
- **There is no screen stack:** `OpenScreen` replaces and frees the current screen. Combat messages and item and target lists must be boxes inside the combat screen. Don't open a `DialogBox` over it, because that would destroy it.
- **Hooks Plan 3 likely needs:** a `Screen.InputEnabled` gate (ignore keys during animations), and a virtual `OnClosed` called by `CloseScreen` and when one screen replaces another.
- **Combat must not use `Game.ChangeMap`** (Plan 1 note).
- **UiBar:** at value 0 the right cap sits at x −7, outside the bar (master's formula); clamp it for combat. Changing `Max` now redraws without animating.
- **Horizontal and column boxes only scroll vertically.** Add horizontal scrolling if a combat menu row can overflow.
- **Before adding more screens,** fold the duplicated label-measuring code and the three identical `Close()` helpers into `UiGraphics.TextSize` and `Screen.CloseIfCurrent`.
- **Runtime HP/MP** live in `PartyState.Hp`/`Mp`. Never change `CharacterData` at runtime.

## Small cleanups left (deferred minors from reviews)
- **Missing tests:**
  - DialogRunner: a non-first or absent initial prompt; `prompt` with -1 or a missing id; an unknown choice id.
  - MenuNav: Horizontal and Free layouts, column Left/Right, and shrinking the item list.
- **Data handling:**
  - `"money -5"` parses to a negative amount; reject it.
  - `ItemCatalog` gives no warning when it finds no items, and its lookups are linear.
  - `EquipmentSlots` repeats the "L. Hand" literal instead of using `LeftHand`.
- **UI kit:**
  - A box's scroll-back-to-top only happens when item 0 is selected.
  - `AddText` after menu items overlaps them (it's an ordering contract).
  - The UiBar cap regions are duplicated in the scene.
  - `BoxObject` (World) depends on `Ui.UiGraphics`.
  - An equip row's size goes stale after its text changes.
- **Smoke tests:**
  - UiSmoke cases depend on running in order (BoxStaysOpenAcrossMaps needs BoxMoney first).
  - The equipment test's restore isn't in a `finally`.
  - UiShots doesn't use its `Fail` helper everywhere.
  - VerifyData counts item files with System.IO.
