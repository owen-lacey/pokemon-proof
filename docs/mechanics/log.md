# Directory Update Log

## 2026-11-28
* **Creation**: Wrote the mechanics reference as seven pages: type effectiveness, STAB, type traits, damage formula, stats, moves, abilities.
* **Update**: Added the Gen 1–4 damage formulas, read from the Smogon damage calculator's source.
* **Update**: Converted the pages into an OKF v0.3 bundle with one concept per idea. Every concept is unverified until a collaborator adds a `verified` entry.
* **Decision**: Legendary exclusion settled on option 2: Ultra Beasts and Paradox Pokémon are excluded along with the flagged legendaries and mythicals.
* **Update**: Moved the exclusion list to `data/excluded-species.csv` and applied it to the battle simulator's roster (931 → 900 Pokémon).
* **Decision**: Movesets draw on every learn method. The battle roster's `best4` moveset now picks from all moves a Pokémon learns in its chosen game (level-up at any level, egg, tutor, TM), not just level-up moves by level 50. See [learnsets](moves/learnsets.md).
* **Update**: The battle simulator models status conditions from damaging moves' secondary effects and from rampage moves (Outrage, Thrash, Petal Dance, Raging Fury), which now score 5/6 when choosing moves. See [status conditions](moves/status-conditions.md).
* **Decision**: Each entrant (Pokémon x ability) gets its own `best4` moveset, scored with its ability by the simulator's own damage terms: Skill Link counts 5 hits, Technician boosts moves of 60 power or less, Pixilate and the other -ate abilities turn Normal moves into their type, and so on. Abilities that depend on the foe, HP or turn order (Blaze, Analytic, Guts...) are left out of the score. See `write_movesets` in `src/build_roster.py`.
* **Update**: Damaging moves' stat changes are modelled (Draco Meteor, Close Combat, Icy Wind...), and the simulator re-chooses its move each turn when stages or statuses change. Foul Play, Body Press and Psyshock use the right stats, and Tri Attack and Dire Claw pick a random status. See [stat-changing moves](moves/stat-changing-moves.md).
