# Progress record

Where the analysis stands, what it has found so far, and what is still open. Last updated 2026-11-29.

The question: which Pokémon type, and which Pokémon, is objectively "best"? The plan and its five phases are in [docs/mechanics/analysis/scope-phases.md](mechanics/analysis/scope-phases.md); settled choices are in [docs/mechanics/decisions/](mechanics/decisions/).

## Status by phase

| Phase | Status | Where |
|---|---|---|
| 1. Single types | Done, both methods | Board: `rr7q2m4k` (Monte Carlo), `tm4x7r2k` (type chart), `mtxr8k2q` (matrix ranking vs Monte Carlo) |
| 2. Dual types | Monte Carlo done; matrix method not yet | Board: `dr2v8n5c` |
| 3. Stat weighting | Average stats per type measured; not yet turned into a type ranking | Board: `typs4t9w` |
| 4. Movesets by type | Covered indirectly by the battle results rolled up by type | Board: `btyp6w3n` |
| 5. Individual Pokémon | Done: full battle simulation with abilities | `notebooks/battles.ipynb`, board: `ldbd2r7v`, `gn7b4s2x`, `st8k3v6p`, `ldso3k8w`, `tg5w8h3n`, `abil5q8m` |

## What has been built

**Data.** The full PokéAPI dataset (187 CSV tables, PokéAPI commit `de6760b`, 2026-11-23) is in `data/raw/pokeapi-csv/`. `src/load_raw.py` loads it into DuckDB at `data/pokemon.duckdb` (not committed; rebuild it from the raw files).

**Roster** (`src/build_roster.sql`):
- 900 Pokémon: default forms of non-legendary, non-mythical species, minus the Ultra Beasts and Paradox Pokémon in `data/excluded-species.csv`.
- Level 50, IVs 31, EVs 0, neutral nature.
- Moves: the `best4` rule only, i.e. the four strongest damaging moves learnable by any method (level-up at any level, egg, tutor, TM) in the most recent main-series game the Pokémon is in, favouring type variety. They are picked separately for each of its abilities, counting ability effects (e.g. Technician, Skill Link, Strong Jaw). The game's "last four moves learned" rule (`last4`) was tried and dropped.
- Abilities: every Pokémon enters once per ability it can have, hidden ability included, giving 2,259 entrants. Each Pokémon is ranked by its best ability.

**Battle simulator** (`src/simulate.py`, `src/abilities.py`):
- One-on-one battles, no switching. Each side picks the move with the highest expected damage against its opponent and keeps using it.
- Modelled: the level-50 damage formula, accuracy, critical hits, the 85–100% damage roll, same-type bonus, the type chart, priority and Speed, multi-hit moves, drain and recoil, two-turn and recharge moves, and stat stages.
- 126 abilities, offensive and defensive: e.g. Truant, Huge Power, Levitate, Wonder Guard, Intimidate, Sturdy, Multiscale, Imposter.
- Every entrant battles every other 50 times: 127.5 million battles, about 17 minutes.
- 49 tests in `tests/` (`.venv/bin/python -m pytest tests`).

**Notebook.** `notebooks/battles.ipynb` runs the whole pipeline with progress bars and writes `data/results/leaderboard_best4.csv` and `leaderboard_best4_by_ability.csv`, plus timestamped copies in `data/results/history/`.

## Findings so far

**Types, on the type chart alone.**
- Monte Carlo: Steel, Ghost, Water.
- Matrix (attack and defence points from the chart): Steel, Fairy, Fire.
- The two methods agree fairly well (rank correlation 0.81). They disagree most on Dark (8th by matrix, 14th by Monte Carlo), Flying (5th vs 10th) and Fighting (13th vs 8th).
- Dual types (Monte Carlo): Flying/Steel, Flying/Ground and Ground/Fire are effectively tied at the top, then Ground/Water and Steel/Dragon.

**Types, by stats.** Dragon has the highest average stat total (454), then Steel (450) and Fighting (437). Bug is lowest (366).

**Types, by battle results.** Steel comes first: its Pokémon average a 62.3% win rate, just ahead of Dragon (62.1%). The top 5 are Steel, Dragon, Fighting, Ice, Ghost; Bug is last (41.4%). **Steel is first in all three type rankings.**

**Paper vs practice** (`tg5w8h3n`). Some type combinations are strong on the chart but have no strong Pokémon, such as Bug/Ground (only Nincada) or Fire/Ground (Camerupt). Others are weak on paper but carried by strong Pokémon: Normal (Slaking), Dragon (Haxorus), Dragon/Flying (Dragonite).

**Best Pokémon at level 50** (best ability, best-4 moves):

| Rank | Pokémon | Ability | Win rate |
|---|---|---|---|
| 1 | Archaludon | Stamina | 95.5% |
| 2 | Baxcalibur | Thermal Exchange | 93.3% |
| 3 | Dragonite | Multiscale | 92.8% |
| 4 | Garchomp | Rough Skin | 92.8% |
| 5 | Slaking | Truant | 90.2% |

- With movesets stripped out (stats, types and abilities only, `st8k3v6p`), the top 5 are Garchomp, Gyarados, Archaludon, Dragonite, Gholdengo.
- Best per generation (`gn7b4s2x`): Dragonite (1), Kingdra (2), Slaking (3), Garchomp (4), Haxorus (5), Goodra (6), Mimikyu (7), Dracovish (8), Archaludon (9). With movesets stripped out the winner changes in four generations: Porygon2 (2), Salamence (3), Noivern (6), Basculegion (8).

**Why Dragonite loses when it does.** It won most of its battles against all but 147 of 2,258 opponents. The losses come from:
- Fairy types, which are immune to its Dragon moves.
- Ice moves (4× damage).
- Steel types, which resist three of its four moves.
- Faster Dragons; Haxorus's Mold Breaker also ignores Multiscale.

Multiscale only halves the first hit, and contact punishments like Iron Barbs break it on Dragonite's own attack.

**Abilities matter.** The biggest gaps between a Pokémon's best and worst ability: Ditto (Imposter 36.1%, Limber 0%), Diggersby (Huge Power 78.7%, Cheek Pouch 52.6%), Durant (Hustle 83.5%, Truant 58.6%). On average Huge Power adds 13.7 percentage points over a Pokémon's other abilities.

## Known limitations

- **Greedy move choice.** Each turn a Pokémon uses the move with the highest expected damage now. It re-chooses when a stat stage or status changes (e.g. after Draco Meteor), but never uses a priority move to finish an opponent.
- **Not modelled:** held items, status moves (e.g. Toxic, Will-O-Wisp), weather and terrain, stat changes from status moves (e.g. Swords Dance), PP, flinching, and abilities that depend on any of these (e.g. Drizzle, Regenerator, Protosynthesis). Status conditions come only from damaging moves' secondary effects and from rampage moves (see [status conditions](mechanics/moves/status-conditions.md)).
- **Approximations:**
  - Abilities that trigger on being hit (e.g. Stamina, Rough Skin) trigger once per multi-hit move.
  - Aegislash fights in Blade Forme throughout.
  - Protean and Libero give the same-type bonus on every move without changing the user's type.

## Open next steps

- Matrix method for dual types, to compare with the dual Monte Carlo (phase 2).
- Turn the average stats per type into a stat-weighted type ranking (phase 3).
- Decide whether TM moves should be added to movesets (the brief lists them as optional).
- Check the board charts by eye: the matrix-vs-Monte-Carlo comparison and the stats heatmap haven't been reviewed rendered.
