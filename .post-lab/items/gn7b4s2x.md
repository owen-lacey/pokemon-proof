---
type: cell
x: 2420
y: -233
w: 760
h: 200
command: .venv/bin/python src/best_by_gen.py
---
Best Pokémon per generation (best4 movesets from every move each Pokémon can learn, level 50, src/simulate.py battle rules). For each generation N, every Pokémon introduced in generations 1 to N battles every other one 50 times, once per ability it can have, and only the Pokémon introduced in generation N are ranked, each by its best ability (best_ability). `pool` counts Pokémon, not Pokémon × ability entrants. A Pokémon sits out when it evolves into one in the same pool with the same types (Wartortle once Blastoise exists). Movesets, stats and the type chart are the latest games', not that generation's. Same exclusions as elsewhere: legendaries, mythicals, Ultra Beasts, Paradox Pokémon. Needs data/pokemon.duckdb built first (see notebooks/battles.ipynb).
