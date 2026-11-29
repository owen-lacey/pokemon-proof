---
type: cell
x: 8020
y: -233
w: 760
h: 200
command: .venv/bin/python analysis/leaderboard.py
---
The best Pokémon at level 50: the top of the battle leaderboard from notebooks/battles.ipynb. Every Pokémon (no legendaries, mythicals, Ultra Beasts or Paradox Pokémon) entered once per ability and battled every other entrant 50 times with its best-4 moveset, drawn from every move it can learn (level-up, egg, tutor, TM); it is ranked by its best ability. The x axis starts at 80% to separate the top 20. Full table: data/results/leaderboard_best4.csv.
