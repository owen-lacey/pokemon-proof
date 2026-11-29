"""Stats-only battles: every Pokémon knows the same move for each of its types.

Strips movesets out of src/simulate.py so only stats, types and abilities
decide a battle. Each type a Pokémon has gives it two moves: a physical and
a special one, both POWER base power, 100% accurate, no effects or flags
(so no contact, punch, bite etc. abilities trigger). A dual type knows four.
Against each opponent it uses whichever hits hardest. Battle rules,
abilities included, are otherwise src/simulate.py's.

Writes to $POST_LAB_OUT:
  * ranking.csv      every Pokémon vs every other (by best ability), with its
                     best4 rank and best ability alongside
  * best-by-gen.csv  top 10 per generation (src/best_by_gen.py rules)
  * compare.csv      each generation's winner, full movesets vs stats only

    .venv/bin/python src/stats_only.py
"""
import os
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

import best_by_gen as bbg
import simulate as sim

POWER = 80
# the best-by-gen cell's output; rerun that cell first when the battle rules change
BEST4_BY_GEN = sim.ROOT / ".post-lab" / "outputs" / "gn7b4s2x" / "best-by-gen.csv"


def type_moves(E, none):
    """Replace E's moves. Slots: type 1 phys, type 1 special, type 2 phys, type 2 special."""
    t1, t2 = E["t1"], E["t2"]
    shape = (len(t1), 4)
    kind = np.ones(shape, dtype=np.int64)
    kind[t2 == none, 2:] = 0  # single type: no second pair
    E.update({
        "mv_power": np.where(kind > 0, POWER, 0), "mv_acc": np.full(shape, 100),
        "mv_prio": np.zeros(shape, dtype=np.int64),
        "mv_phys": np.tile([True, False, True, False], (len(t1), 1)),
        "mv_type": np.stack([t1, t1, t2, t2], axis=1), "mv_kind": kind,
        "mv_min_hits": np.ones(shape, dtype=np.int64), "mv_max_hits": np.ones(shape, dtype=np.int64),
        "mv_hit_mult": np.ones(shape), "mv_esc": np.zeros(shape, dtype=bool),
        "mv_drain": np.zeros(shape, dtype=np.int64), "mv_crit_stage": np.zeros(shape, dtype=np.int64),
        "mv_always_crit": np.zeros(shape, dtype=bool), "mv_turn_share": np.ones(shape),
        "mv_ailment": np.zeros(shape, dtype=np.int64), "mv_ailment_p": np.zeros(shape),
        "mv_rampage": np.zeros(shape, dtype=bool),
        "mv_stat_delta": np.zeros(shape + (5,), dtype=np.int64),
        "mv_stat_foe": np.zeros(shape, dtype=bool), "mv_stat_p": np.zeros(shape),
        "mv_atk_stat": np.tile([sim.ATK, sim.SPA, sim.ATK, sim.SPA], (len(t1), 1)),
        "mv_atk_foe": np.zeros(shape, dtype=bool),
        "mv_def_stat": np.tile([sim.DEF, sim.SPD, sim.DEF, sim.SPD], (len(t1), 1)),
        "mv_flag": np.zeros_like(E["mv_flag"]),
    })


def main() -> None:
    con = duckdb.connect(str(sim.DB), read_only=True)
    E, consts, entrants = bbg.load(con)
    type_moves(E, len(consts["chart"]) - 1)
    best4 = con.execute("SELECT name, rank AS best4_rank, best_ability AS best4_ability, "
                        "hp, atk, def, spa, spd, spe, hp + atk + def + spa + spd + spe AS total "
                        "FROM leaderboard").df()
    assert len(best4) == entrants["pokemon_id"].nunique()  # leaderboard is from this roster

    out = Path(os.environ["POST_LAB_OUT"])
    ranked = bbg.battle_pool(entrants, np.ones(len(entrants), dtype=bool), E, consts)
    ranked.insert(0, "rank", ranked["wins"].rank(method="min", ascending=False).astype(int))
    ranked = ranked.sort_values(["rank", "name"]).merge(best4, on="name", validate="1:1")
    cols = ["rank", "name", "best_ability", "type1", "type2", "win_rate", "opponents_beaten",
            "best4_rank", "best4_ability", "total", "hp", "atk", "def", "spa", "spd", "spe"]
    ranked[cols].to_csv(out / "ranking.csv", index=False)
    print(f"all {len(ranked)}: best " + ", ".join(ranked["name"].head(5)))

    by_gen = bbg.rank_by_gen(con, entrants, E, consts).merge(best4, on="name", validate="1:1")
    by_gen[bbg.COLS + ["best4_rank"]].to_csv(out / "best-by-gen.csv", index=False)
    compare(by_gen).to_csv(out / "compare.csv", index=False)


def compare(by_gen):
    """Each generation's winner with full movesets (the best-by-gen cell) and stats only."""
    full = pd.read_csv(BEST4_BY_GEN)
    winner = lambda df: df[df["rank"] == 1].groupby("gen").agg(
        name=("name", " / ".join), ability=("best_ability", " / ".join),
        win_rate=("win_rate", "first"))
    both = winner(full).join(winner(by_gen), lsuffix="_full_movesets", rsuffix="_stats_only")
    both["same"] = np.where(both["name_full_movesets"] == both["name_stats_only"], "yes", "no")
    return both.reset_index()


if __name__ == "__main__":
    main()
