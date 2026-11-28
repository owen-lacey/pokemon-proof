"""Best Pokémon per generation, best4 movesets.

For each generation N, every Pokémon introduced in generations 1 to N
battles every other one (src/simulate.py rules), and only those introduced
in generation N are ranked. A Pokémon sits out when
it evolves into a Pokémon in the same pool with the same types, e.g.
Wartortle once Blastoise is in: the evolution is a stronger copy of it.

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

RULE, BATTLES, MAX_TURNS, SEED, TOP = "best4", 50, 100, 50, 10

POOL_SQL = """
SELECT r.pokemon_id FROM roster r
WHERE r.generation_id <= $gen AND NOT EXISTS (
    SELECT 1 FROM roster c JOIN pokemon_species s ON s.id = c.species_id
    WHERE s.evolves_from_species_id = r.species_id AND c.generation_id <= $gen
      AND ((c.type1_id = r.type1_id AND c.type2_id IS NOT DISTINCT FROM r.type2_id)
        OR (c.type1_id = r.type2_id AND c.type2_id = r.type1_id)))
"""


def pool(con, gen):
    return {p for (p,) in con.execute(POOL_SQL, {"gen": gen}).fetchall()}


def battle_pool(roster, in_pool, stats, t1, t2, chart, mv):
    """Round robin among the Pokémon where `in_pool` is True; returns their results."""
    stats = {k: v[in_pool] for k, v in stats.items()}
    mv = {k: v[in_pool] for k, v in mv.items()}
    choice = sim.choose_moves(stats, t1[in_pool], t2[in_pool], chart, mv)
    ii, jj, a, b, _ = sim.round_robin(choice, stats, BATTLES, MAX_TURNS, SEED)
    n = in_pool.sum()
    out = roster[in_pool].copy()
    out["wins"] = np.bincount(ii, a, n) + np.bincount(jj, b, n)
    out["win_rate"] = (out["wins"] / ((n - 1) * BATTLES)).round(4)
    out["opponents_beaten"] = np.bincount(ii, a > b, n) + np.bincount(jj, b > a, n)
    return out


def main() -> None:
    con = duckdb.connect(str(sim.DB), read_only=True)
    pid, _, stats, t1, t2, chart, mv = sim.load(con, RULE)
    roster = con.execute("SELECT pokemon_id, name, type1, type2, generation_id AS introduced "
                         "FROM roster ORDER BY pokemon_id").df()
    assert (roster["pokemon_id"].to_numpy() == pid).all()  # same order as sim.load

    # self-check of the evolution rule
    names = dict(zip(roster["pokemon_id"], roster["name"]))
    gen1, gen2 = ({names[p] for p in pool(con, g)} for g in (1, 2))
    assert "blastoise" in gen1 and "wartortle" not in gen1 and "squirtle" not in gen1
    assert "charmeleon" in gen1  # evolves into Charizard, which adds Flying
    assert "golbat" in gen1 and "golbat" not in gen2  # Crobat arrives in gen 2

    tables = []
    for gen in sorted(roster["introduced"].unique().tolist()):
        in_pool = roster["pokemon_id"].isin(pool(con, gen)).to_numpy()
        results = battle_pool(roster, in_pool, stats, t1, t2, chart, mv)
        ranked = results[results["introduced"] == gen].copy()  # only this gen's Pokémon can win
        ranked["rank"] = ranked["wins"].rank(method="min", ascending=False).astype(int)
        ranked = ranked.sort_values(["rank", "name"])
        ranked.insert(0, "gen", gen)
        ranked.insert(1, "pool", in_pool.sum())
        tables.append(ranked[ranked["rank"] <= TOP])
        best = ranked.iloc[0]
        print(f"gen {gen}: {len(ranked)} contenders vs a pool of {in_pool.sum()}, "
              f"best {best['name']} ({best['win_rate']:.1%})")

    cols = ["gen", "pool", "rank", "name", "type1", "type2", "introduced",
            "win_rate", "opponents_beaten"]
    path = Path(os.environ["POST_LAB_OUT"]) / "best-by-gen.csv"
    pd.concat(tables)[cols].to_csv(path, index=False)


if __name__ == "__main__":
    main()
