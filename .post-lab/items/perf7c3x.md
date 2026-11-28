---
type: cell
x: 9620
y: -233
w: 760
h: 200
command: .venv/bin/python analysis/perfect_pokemon_board.py
---
Perfect-Pokémon search (src/perfect_pokemon.py). Random new Pokémon: one or two random types, the roster's average base-stat total (406) split randomly over the six stats, four random damaging moves and a random modelled ability (Wonder Guard means 1 HP). Each one battles all 2,259 real entrants 50 times and the current champion 100 times; it takes the title by beating the champion head-to-head AND having a higher win rate against the real Pokémon. The chart tracks each champion's win rate; champions.csv lists them, newest first. Imposter is excluded: it copies each opponent, so only its HP mattered. Champion #7 was an Imposter and was withdrawn, so the numbers skip from 6 to 8. Full log: data/results/perfect_pokemon/champions.log.
