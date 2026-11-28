---
type: cell
x: 3220
y: -233
w: 760
h: 200
command: node analysis/type-gap.js
---
Type strength on paper vs in practice. For each type combination a non-legendary Pokémon has (144), compares its type-only round-robin win % (cell dr2v8n5c) with the win rate of its best Pokémon, with that Pokémon's best ability, in the battle sim (data/results/leaderboard_best4.csv). Both are percentiles among the 144; gap = Pokémon percentile − type percentile. Negative gap: strong typing, no strong Pokémon yet. Positive gap: weak typing carried by strong Pokémon. Chart: hover for details, pick a type to highlight and label every combination containing it, raise the minimum Pokémon count to hide thin combinations. Circle area = number of Pokémon. Quadrants split at the 50th percentile: Buffed (weak typing, strong Pokémon), Nerfed (strong typing, weak Pokémon). Caveat: a combination with many Pokémon gets more chances at a strong one, so single types lean positive.
