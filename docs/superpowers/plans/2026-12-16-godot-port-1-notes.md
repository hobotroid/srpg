# Plan 1 (foundation): decisions made during execution and notes for Plans 2–4

## Decisions made while building Plan 1
- **.NET:** the game targets net10.0 (Godot 4.8 ships only that) with `RollForward=Major`, because only .NET 6/7/8/9/11 runtimes are installed. Exported builds may want the .NET 10 runtime installed.
- **Folder:** resource classes live in `godot/DataTypes/`, not `godot/Data/`. Windows treats `Data` and the generated `data/` as the same folder.
- **Character data rules:**
  - A character entry is skipped only if it has no `<full_name>`, no `<collision>` and no `<frames>`. Collision-only props (seats, trolley, boxman) are kept, with FullName = id.
  - `FrameDef.Replace` holds the raw `replace` attribute (the blink/alternate frame). `CharacterData.FrameReplacements` maps blink label → replaced label. `CharacterData.FrameTicks` holds blink durations.
- **Animation speed:** walk animation FPS = Speed×30/24 per character, because master advanced one frame per 24px walked.
- **Tilesets:** there are two, `tileset_24grid.tres` and `tileset_48grid.tres`. Large tiles align top-left to their cell.
- **Map import:**
  - Untyped tile objects with no width/height in the TMX are skipped, as master skipped them. That removes a door prop on plane2 and 21 sprites on airplane; re-add them in the editor if wanted.
  - airplane's exact-duplicate objects are dropped.
  - The mode7 airship uses master's hard-coded sprite 136.
- **Movement and collision:**
  - The collision probe is one speed-step ahead (master checked a full tile ahead).
  - When a step hits several things, priority is Portal, then interactables (Npc/Box/Airship/Movable), then Solid.
- **Arrival:** you arrive on the first free side of the matching return portal (below, above, right, left). `test` has no PlayerStart, so you arrive at its first portal.
- **New entrances:** mode7→castle (the castle tile), mode7→dungeon (the black hole), mode7→airplane (invisible grass right of the airship), airplane→mode7 (cabin door), castle→test (tree grove), dungeon↔dungeon2 (ladder).
- **Faithful to the original:** plane2's cabin walls don't block you, because the original map has none.
- **Clear colour:** black, as master used.
- **Input lock:** `Game.UnlockInput()` defers the unlock to the next tick, and an accept key-up only counts if its key-down happened while unlocked. Always call `UnlockInput()`; never set `InputLocked = false` directly.
- **One-time tools:** ConvertData and ImportMaps skip existing files unless run with `-- --force`. The generated scenes and resources are now the source of truth.

## Carry into Plans 2–4
- **Persistent per-map state.** `ChangeMap` re-instantiates the scene, so boxes reopen and the trolley and airship positions reset. Add a store in `Game`, keyed by map + node path.
- **Combat must not go through `ChangeMap`.** Hide or suspend the map instead.
- **Don't change `CharacterData` at runtime.** It's a shared cached resource. Keep HP, MP and status in runtime state, and give every character Fists there.
- **Game-over** needs a `Game.ResetParty()`. `EnsurePartyActors` currently builds the party actors only once.
- **"None" values:** `Action == ""` and `PromptId`/`Duration`/`PortraitIndex == -1` both mean none.
- **Boxes:** a box's quantity defaults to 1, which matches master.
- **Editor previews:** NpcSpawn, Portal, PlayerStart and Solid draw nothing in the editor; consider adding `[Tool]` previews. `NpcSpawn.Spawned` points at the runtime character.
- **Map polish:** the mode7→airplane portal has no sprite. Leaving dungeon2 lands you at mode7's PlayerStart.
- **Portals:** master only fired a portal when no tiles were above it. That's deliberately not ported.
- **Debug overlay (Plan 4):** use `CollisionWorld.All()` for the collision view.

## Small cleanups left (deferred minors from reviews)
- **Missing tests:**
  - TMX: unsupported encoding, default gid-object size, multiline properties.
  - VerifyData: region sizes, FPS, collision and HP aren't checked.
  - MoveRules: only Down is tested.
  - Camera: no case where the map is larger in one dimension only, or equal to the view.
  - FollowTrail: the short-trail case.
- **Hardening:**
  - `TmxTileset.Columns` doesn't guard against a tile width of 0.
  - A missing character id becomes "" silently.
  - Bad `choiceIds` throw a raw FormatException.
  - `FollowTrail` doesn't validate its spacing, and uses an O(n) `RemoveAt` once full.
- **Tidy-ups:**
  - Duplicated cell-bucketing loop in WalkSmoke.
  - Reachability reloads maps just to read portal ids.
  - The "right" arrival offset uses the character's width.
  - An NpcSpawn with no Character is skipped silently.
  - An unused `using`.
  - ConvertData never deletes stale `.tres` files.
  - A vacuous assertion in the airplane prop smoke check.
