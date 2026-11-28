"""Best Pokémon per generation, best4 movesets.

For each generation N, every Pokémon introduced in generations 1 to N
battles every other one (src/simulate.py rules, once per ability it can
have), and only those introduced in generation N are ranked, each by its
best ability. A Pokémon sits out when it evolves into a Pokémon in the
same pool with the same types, e.g. Wartortle once Blastoise is in: the
evolution is a stronger copy of it.

Writes best-by-gen.csv (top 10 per generation) to $POST_LAB_OUT.
Needs data/pokemon.duckdb (src/load_raw.py, then src/build_roster.py).

    .venv/bin/python src/best_by_gen.py
"""
import os
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

import simulate as sim

BATTLES, MAX_TURNS, SEED, TOP = 50, 100, 50, 10
COLS = ["gen", "pool", "rank", "name", "best_ability", "type1", "type2", "introduced",
        "win_rate", "opponents_beaten"]

POOL_SQL = """
SELECT r.pokemon_id FROM roster r
WHERE r.generation_id <= $gen AND NOT EXISTS (
    SELECT 1 FROM roster c JOIN pokemon_species s ON s.id = c.species_id
    WHERE s.evolves_from_species_id = r.species_id AND c.generation_id <= $gen
      AND ((c.type1_id = r.type1_id AND c.type2_id IS NOT DISTINCT FROM r.type2_id)
        OR (c.type1_id = r.type2_id AND c.type2_id = r.type1_id)))
"""

ENTRANTS_SQL = """
SELECT e.entrant_id, e.pokemon_id, e.name, e.ability AS best_ability,
       r.type1, r.type2, r.generation_id AS introduced
FROM entrant e JOIN roster r USING (pokemon_id) ORDER BY e.entrant_id
"""


def pool(con, gen):
    return {p for (p,) in con.execute(POOL_SQL, {"gen": gen}).fetchall()}


def load(con):
    """Entrant arrays for the simulator, plus the same entrants as a DataFrame."""
    E, consts = sim.load(con)
    entrants = con.execute(ENTRANTS_SQL).df()
    assert (entrants["entrant_id"].to_numpy() == E["entrant_id"]).all()  # same order
    return E, consts, entrants


def battle_pool(entrants, in_pool, E, consts):
    """Round robin among the entrants where `in_pool` is True.

    Returns one row per Pokémon: its best ability's results, as in
    src/simulate.py's leaderboard.
    """
    ii, jj, a, b, _ = sim.round_robin(sim.subset(E, in_pool), consts, BATTLES, MAX_TURNS, SEED)
    n = in_pool.sum()
    out = entrants[in_pool].copy()
    out["wins"] = np.bincount(ii, a, n) + np.bincount(jj, b, n)
    out["win_rate"] = (out["wins"] / ((n - 1) * BATTLES)).round(4)
    out["opponents_beaten"] = (np.bincount(ii, a > b, n) + np.bincount(jj, b > a, n)).astype(int)
    out = out.sort_values(["wins", "entrant_id"], ascending=[False, True], kind="stable")
    return out.drop_duplicates("pokemon_id")


def rank_by_gen(con, entrants, E, consts):
    """Top TOP Pokémon of each generation, battling everything from gens 1 to N."""
    tables = []
    for gen in sorted(entrants["introduced"].unique().tolist()):
        members = pool(con, gen)
        in_pool = entrants["pokemon_id"].isin(members).to_numpy()
        results = battle_pool(entrants, in_pool, E, consts)
        ranked = results[results["introduced"] == gen].copy()  # only this gen's Pokémon can win
        ranked["rank"] = ranked["wins"].rank(method="min", ascending=False).astype(int)
        ranked = ranked.sort_values(["rank", "name"])
        ranked.insert(0, "gen", gen)
        ranked.insert(1, "pool", len(members))
        tables.append(ranked[ranked["rank"] <= TOP])
        best = ranked.iloc[0]
        print(f"gen {gen}: {len(ranked)} contenders vs a pool of {len(members)} "
              f"({in_pool.sum()} with abilities), best {best['name']} "
              f"({best['best_ability']}, {best['win_rate']:.1%})")
    return pd.concat(tables)


def main() -> None:
    con = duckdb.connect(str(sim.DB), read_only=True)
    E, consts, entrants = load(con)

    # self-check of the evolution rule
    names = dict(zip(entrants["pokemon_id"], entrants["name"]))
    gen1, gen2 = ({names[p] for p in pool(con, g)} for g in (1, 2))
    assert "blastoise" in gen1 and "wartortle" not in gen1 and "squirtle" not in gen1
    assert "charmeleon" in gen1  # evolves into Charizard, which adds Flying
    assert "golbat" in gen1 and "golbat" not in gen2  # Crobat arrives in gen 2

    path = Path(os.environ["POST_LAB_OUT"]) / "best-by-gen.csv"
    rank_by_gen(con, entrants, E, consts)[COLS].to_csv(path, index=False)


if __name__ == "__main__":
    main()
