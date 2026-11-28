---
type: cell
x: 7220
y: -233
w: 760
h: 200
command: .venv/bin/python analysis/ability_impact.py
---
How much the ability matters. For each Pokémon with more than one ability: its win rate with its best and its worst ability (chart: the 20 biggest gaps). abilities.csv: how much better a Pokémon does with each ability than with its others, averaged over the Pokémon that can have it. Reads data/results/leaderboard_best4_by_ability.csv, so run notebooks/battles.ipynb first.
