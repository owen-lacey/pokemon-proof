"""Build the level-50 roster and each entrant's moveset in data/pokemon.duckdb.

Requires the raw tables (run src/load_raw.py first).

    .venv/bin/python src/build_roster.py
"""
from pathlib import Path

import duckdb
import numpy as np

import simulate as sim

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "pokemon.duckdb"
SQL = Path(__file__).with_name("build_roster.sql")
EXCLUDED = ROOT / "data" / "excluded-species.csv"  # Ultra Beasts and Paradox Pokémon


# Every move an entrant could pick: damaging moves the simulator can use.
CANDIDATES = """
SELECT e.entrant_id, l.move_id,
       row_number() OVER (PARTITION BY e.entrant_id ORDER BY l.move_id) AS slot
FROM entrant e
JOIN learnset l USING (pokemon_id)
JOIN move_info mi USING (move_id)
WHERE mi.kind IN ('normal', 'charge', 'recharge')
  AND NOT mi.costs_half_hp       -- the simulator never uses these
"""

# Type variety: each extra move of a type the entrant already has scores half
# as much again (x1, x0.5, x0.25, ...). The simulator always uses the
# strongest move against each foe, so a second move of the same type is
# rarely used; a move of a new type can be used whenever it hits harder.
# Ranking by score x 0.5^(rank within its type - 1) picks the same four as
# choosing one move at a time and penalising repeats. (`rule` is kept so
# result files stay named leaderboard_best4*.csv.)
BEST4 = """
CREATE OR REPLACE TABLE moveset AS
SELECT 'best4' AS rule, entrant_id, slot, move_id FROM (
    SELECT entrant_id, move_id,
           row_number() OVER (PARTITION BY entrant_id
                              ORDER BY score * pow(0.5, type_rank - 1) DESC, move_id) AS slot
    FROM (SELECT *, row_number() OVER (PARTITION BY entrant_id, type
                                       ORDER BY score DESC, move_id) AS type_rank
          FROM scored)
)
WHERE slot <= 4
"""


def write_movesets(con) -> None:
    """'best4': each entrant's four strongest moves, scored with its own ability.

    Score = expected damage per turn against a neutral foe: power x attacking
    stat x same-type bonus x accuracy x hits x critical hits x the share of
    turns it attacks on, all as simulate.attack_terms applies them (Skill
    Link, Technician, the -ate abilities, Huge Power, No Guard...). Abilities
    that depend on the foe, HP or turn order are left out: Blaze, Torrent,
    Overgrow, Swarm, Analytic, Defeatist, Guts, Tinted Lens, Neuroforce,
    Scrappy, Mold Breaker, Download.
    """
    E, C = sim.load(con, CANDIDATES)
    i, k = np.nonzero(E["mv_kind"] > 0)
    t = sim.attack_terms(E, C, i, k)
    # Stance Change and Schooling fight in their alternate form while attacking.
    alt = (E["stance_change"] | E["schooling"])[i]
    a_stat = t["atk_stat"]
    attack = np.where(alt, E["alt_stats"][i, a_stat], E["stats"][i, a_stat]).astype(float)
    # Foul Play uses the foe's Attack, unknown here: the roster's mean level-50 Attack.
    mean_atk = con.execute("SELECT avg(atk) FROM roster").fetchone()[0]
    attack = np.where(t["atk_foe"], mean_atk, attack) * np.where(a_stat == sim.ATK, E["atk_mult"][i], 1.0)
    # Lowering its own attacking stat (Draco Meteor; Simple doubles, Contrary
    # makes it a raise): the mean stat multiplier over 3 uses in a row, e.g.
    # -2 Sp. Atk: (1 + 1/2 + 1/3)/3.
    own = E["mv_stat_delta"][i, k, a_stat] * np.where(E["mv_stat_foe"][i, k] | t["atk_foe"], 0, 1)
    own = own * np.where(E["simple"][i], 2, 1) * np.where(E["contrary"][i], -1, 1)
    worn = np.mean([sim.stage_mult(np.clip(u * own, -6, 6)) for u in range(3)], axis=0)
    crit = 1 + t["crit_p"] * (t["crit_mult"] - 1)
    score = (np.floor(t["power"]) * attack * t["stab"] * t["p_hit"] * t["hit_mean"]
             * crit * t["turn_share"] * np.where(own < 0, worn, 1.0))
    con.register("scored", {"entrant_id": E["entrant_id"][i], "move_id": E["mv_id"][i, k],
                            "type": t["mtype"], "score": score})
    con.execute(BEST4)
    con.unregister("scored")


def build(con, progress=None) -> None:
    """Create game_choice, move_info, roster, learnset, entrant, type_chart, moveset.

    `progress` optionally wraps the list of SQL statements (e.g. tqdm) so
    each table shows up as a step.
    """
    con.execute("CREATE OR REPLACE TABLE excluded_species AS "
                "SELECT * FROM read_csv(?, header=true)", [str(EXCLUDED)])
    statements = con.extract_statements(SQL.read_text())
    for stmt in (progress(statements, desc="building tables", unit="table")
                 if progress else statements):
        con.execute(stmt)
    write_movesets(con)


def main() -> None:
    con = duckdb.connect(str(DB))
    build(con)
    n, main_series = con.execute(
        "SELECT count(*), count(*) FILTER (WHERE g.is_main_series) "
        "FROM roster r JOIN game_choice g USING (version_group_id)"
    ).fetchone()
    print(f"roster: {n} Pokémon ({n - main_series} using a spin-off moveset)")
    print(con.sql("SELECT game, count(*) AS pokemon FROM roster GROUP BY 1 ORDER BY 2 DESC"))


if __name__ == "__main__":
    main()
