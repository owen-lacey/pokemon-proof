---
type: cell
x: 4020
y: -233
w: 760
h: 200
command: .venv/bin/python src/stats_only.py
---
Stats-only battles: movesets removed so only stats, types and abilities decide. Each Pokémon knows a physical and a special move for each of its types (80 power, 100% accurate, no effects or contact/punch/bite-style flags) and uses whichever hits the opponent hardest. Everything else follows src/simulate.py's rules, abilities included: each Pokémon enters once per ability and is ranked by its best one. 50 battles per pairing. ranking.csv is every Pokémon vs every other, with best4_rank and best4_ability (the full-moveset result) for comparison. best-by-gen.csv repeats the best-per-generation ranking under these rules. compare.csv sets each generation's winner beside the best-by-gen cell's (read from its output, so rerun that cell first if the battle rules change).
