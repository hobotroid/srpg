# Combat debug menu: design

## Why
Fights are slow to get through while testing other things, and what happens inside them is hard to see. Enemy HP isn't drawn anywhere, so you can't tell how much an attack did or when an enemy's condition (such as a low-HP heal) should fire. The walking debug menu (D) can't help here: the game shows one screen at a time and the fight is a screen, so D does nothing during a fight.

## Goals
- Open a debug menu during a fight, while choosing actions.
- See every fighter's numbers.
- End a fight, heal the party, or set up an enemy for a last hit, all with a key or two.

## Non-goals
- Tuning: setting arbitrary HP, stats or damage values. That's a later step if wanted.
- Debug actions while a turn plays out.

## Anti-goals
- Any change to how a normal fight plays.
- Any way to reach the menu in a release build.
- A debug win or loss that skips what a real one does: a beaten NPC must vanish, the win dialog must show, and the party's HP must be written back.

## Approaches
1. **A Debug box inside the fight screen**, like the Attack / Science / Things boxes. *Chosen.* It fits the one-screen rule and reuses the menu-box code and input handling.
2. **Let the walking debug screen open over the fight.** This breaks the one-screen-at-a-time rule that input locking relies on, and it would need a stacked-screens mechanism.
3. **Hotkeys with no menu** (for example, W wins). Fast, but there's nowhere to show the stats, and it's easy to trigger by accident.

## Design
- **Opening:** D (the `debug_overlay` action) opens the Debug box, but only in debug builds and only while choosing actions, not while a turn plays out. Z closes it and returns to the box and selection you were on.
- **Stats panel** beside the box: one line per fighter, party first and then enemies, with name, HP/max, MP/max, strength, dexterity, invulnerable turns (if any) and whether it's dead.
- **Commands:**
  - **Win now:** every enemy goes to 0 HP, then the normal win happens.
  - **Lose now:** every member goes to 0 HP, then the normal game over.
  - **Heal party:** every member gets full HP and MP. Dead members come back and can be chosen again.
  - **Kill enemy…:** pick a living enemy; it goes to 0 HP and plays its death. Killing the last one wins.
  - **Hurt enemy…:** pick a living enemy; it goes to 1 HP.
- **Logging:** every command writes a `Combat debug:` line to the debug log.

## Left to the builder
The box sizes and positions within the fight screen, and how the enemy pick list is shown (inside the Debug box is fine).
