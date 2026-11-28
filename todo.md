# To do

Items from the adversarial review of the Dragonite #1 result (2026-11-28).

## 1. Model status conditions in the battle sim

- `src/simulate.py` doesn't model status conditions. Outrage and Thrash work as 120-power moves with no drawback, so the confusion they cause never happens.
- Dragonite's lead depends on this: with Dragon Claw in place of Outrage, its win rate falls from 95.4% to 91.6%. Annihilape (#2) benefits from Thrash in the same way.
- Moves that cause status may need to change how the `best4` moveset is picked in `src/build_roster.sql`, which currently scores moves on power, accuracy, hits, same-type bonus and attacking stat only.

## 2. Use every learnable move, not just level-up moves by level 50

- `best4` currently picks from moves learned by level-up up to level 50. Include TMs, egg moves and tutor moves.
- Why: Garchomp gets only Dragon Claw and Bulldoze. Giving it Outrage and Earthquake raises its win rate from 92.4% to 97.2%. Also, only 62 of 900 Pokémon have an Ice move in their moveset, against 360 that can learn one, so Dragonite's 4× Ice weakness is rarely tested.

## 5. The stats-only and full-moveset rankings disagree

- Stats-only (board cell `st8k3v6p`) ranks Garchomp #1 and Dragonite #4. Full movesets rank Dragonite #1.
- Per the project method, the disagreement is a finding to write up, not a tie to break.
