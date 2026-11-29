"""Search for the "perfect" Pokémon by generating random new ones.

Each candidate is a brand-new Pokémon, completely random:
  * Types: one or two (a coin flip), picked at random from the 18.
  * Base stats: the average base-stat total of the real roster (406),
    split at random over the six stats. Every split is equally likely;
    each stat is between 1 and 255. Level-50 stats then follow the same
    formula as the real Pokémon (IVs 31, EVs 0, neutral nature).
  * Moves: four different damaging moves, picked at random from those the
    simulator can use and that real Pokémon can learn in the main games.
  * Ability: one of the abilities the simulator models (src/abilities.py),
    except those in EXCLUDED_ABILITIES. A candidate with Wonder Guard gets
    exactly 1 HP, like Shedinja. Imposter is excluded: it turns the
    candidate into a copy of each opponent, so only its HP would matter
    and the search would just look for the most HP.

Each candidate battles every real entrant (2,259: every Pokémon with each
of its abilities) `--battles` times, giving a win rate on the same scale as
the main leaderboard, and battles the current champion `--h2h` times. It
becomes champion if it wins more of those head-to-head battles than it
loses AND has a higher win rate against the real entrants. The first
candidate starts as champion. Battle rules are exactly src/simulate.py's.

Writes to data/results/perfect_pokemon/:
  champions.log   one readable line per new champion, written as it happens
  champions.csv   the same, as a table
  candidates.csv  every candidate tried, with its results
  state.json      the run so far; a stopped run carries on from here

    .venv/bin/python src/perfect_pokemon.py                  # until stopped (Ctrl-C)
    .venv/bin/python src/perfect_pokemon.py --minutes 60
    .venv/bin/python src/perfect_pokemon.py --candidates 20  # quick test

Needs data/pokemon.duckdb (notebooks/battles.ipynb or src/build_roster.py),
opened read-only. DuckDB lets only one process open the file while another
has it open for writing, so close the notebook's kernel first or point
--db at a copy.
"""
import argparse
import csv
import json
import time
from datetime import datetime
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

import abilities as AB
import simulate as sim

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "results" / "perfect_pokemon"
LEADERBOARD = ROOT / "data" / "results" / "leaderboard_best4.csv"

STATS = ["hp", "atk", "def", "spa", "spd", "spe"]
STAT_LABELS = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"]
MAX_BASE_STAT = 255
TYPES = ["normal", "fire", "water", "electric", "grass", "ice", "fighting", "poison", "ground",
         "flying", "psychic", "bug", "rock", "ghost", "dragon", "dark", "steel", "fairy"]
EXCLUDED_ABILITIES = {"imposter"}
ABILITY_POOL = [a for a in AB.MODELLED if a not in EXCLUDED_ABILITIES]

MOVE_POOL_SQL = f"""
SELECT mi.move, {sim.MOVE_COLUMNS}
FROM move_info mi
WHERE mi.kind IN ('normal', 'charge', 'recharge')
  AND NOT mi.costs_half_hp
  AND mi.move_id IN (SELECT pm.move_id FROM pokemon_moves pm
                     JOIN game_choice g USING (version_group_id)
                     WHERE g.is_main_series)
ORDER BY mi.move_id
"""


# ----------------------------------------------------------------------
# Making a random Pokémon
# ----------------------------------------------------------------------
def random_base_stats(rng, total):
    """Split `total` over six stats, every split equally likely, each 1..255."""
    while True:
        cuts = np.sort(rng.choice(total - 1, 5, replace=False)) + 1
        stats = np.diff(np.concatenate([[0], cuts, [total]]))
        if stats.max() <= MAX_BASE_STAT:
            return [int(s) for s in stats]


def random_candidate(rng, number, move_ids, total, ability_pool=None):
    n_types = 1 if rng.random() < 0.5 else 2
    return {
        "number": number,
        "types": [str(t) for t in rng.choice(TYPES, n_types, replace=False)],
        "base": dict(zip(STATS, random_base_stats(rng, total))),
        "moves": [int(m) for m in rng.choice(move_ids, 4, replace=False)],
        "ability": str(rng.choice(ABILITY_POOL if ability_pool is None else ability_pool)),
    }


def level50(base, ability):
    """Level-50 stats, IVs 31, EVs 0, neutral nature (as in build_roster.sql)."""
    stats = {s: ((2 * base[s] + 31) * 50) // 100 + 5 for s in STATS}
    stats["hp"] = 1 if ability == "wonder-guard" else ((2 * base["hp"] + 31) * 50) // 100 + 60
    return stats


def candidate_rows(E, consts, cands, moves):
    """Entrant rows for generated Pokémon, in the simulator's format."""
    m = len(cands)
    none = consts["n_types"] - 1
    rows = {key: np.zeros((m,) + arr.shape[1:], dtype=arr.dtype) for key, arr in E.items()}
    rows.update(sim.empty_moves(m, none))
    for i, c in enumerate(cands):
        rows["entrant_id"][i] = -c["number"]
        rows["pokemon_id"][i] = -c["number"]
        rows["name"][i] = f"candidate-{c['number']}"
        rows["ability"][i] = c["ability"]
        rows["t1"][i] = consts["tname"][c["types"][0]]
        rows["t2"][i] = consts["tname"][c["types"][1]] if len(c["types"]) > 1 else none
        for s, v in level50(c["base"], c["ability"]).items():
            rows[s][i] = v
            if s != "hp":
                rows["alt_" + s][i] = v      # no alternate forms
    rows["stats"] = np.stack([rows[s] for s in AB.STATS], axis=1)
    rows["alt_stats"] = np.stack([rows["alt_" + s] for s in AB.STATS], axis=1)
    picks = [(i, k, moves[move_id]["row"]) for i, c in enumerate(cands)
             for k, move_id in enumerate(c["moves"])]
    i, k, mv = zip(*picks)
    sim.set_moves(rows, np.array(i), np.array(k), pd.DataFrame(list(mv)), consts["tpos"])
    ab = AB.ability_arrays(rows["ability"], consts["tname"], consts["n_types"])
    for key, arr in ab.items():
        rows[key] = arr
    assert set(rows) == set(E)
    return rows


def with_rows(E, rows):
    return {k: np.concatenate([E[k], rows[k]]) for k in E}


# ----------------------------------------------------------------------
# Describing candidates
# ----------------------------------------------------------------------
def describe(c, moves):
    stats = " / ".join(f"{label} {c['base'][s]}" for s, label in zip(STATS, STAT_LABELS))
    move_names = ", ".join(moves[m]["name"] for m in c["moves"])
    return (f"{'/'.join(c['types'])}, ability {c['ability']}, base stats {stats}, "
            f"moves {move_names}")


def real_rank(win_rate, real_rates):
    """Where this win rate would sit on the real Pokémon leaderboard."""
    if real_rates is None:
        return None
    return int((real_rates > win_rate).sum()) + 1


# ----------------------------------------------------------------------
# The search
# ----------------------------------------------------------------------
class Search:
    def __init__(self, con, battles, h2h, max_turns, seed, out):
        self.battles, self.h2h, self.max_turns = battles, h2h, max_turns
        self.out = out
        out.mkdir(parents=True, exist_ok=True)
        self.E, self.C = sim.load(con)
        self.n = len(self.E["entrant_id"])
        self.total = round(con.execute(
            "SELECT avg(b_hp + b_atk + b_def + b_spa + b_spd + b_spe) FROM roster").fetchone()[0])
        pool = con.execute(MOVE_POOL_SQL).df()
        self.moves = {int(row["move_id"]): {"name": row["move"], "row": row}
                      for _, row in pool.iterrows()}
        self.move_ids = np.array(sorted(self.moves))
        self.real_rates = None
        if LEADERBOARD.exists():
            with open(LEADERBOARD, newline="") as f:
                self.real_rates = np.array([float(r["win_rate"]) for r in csv.DictReader(f)])

        self.state_path = out / "state.json"
        if self.state_path.exists():
            self.state = json.loads(self.state_path.read_text())
            print(f"carrying on from candidate {self.state['next_candidate']:,} "
                  f"(seed {self.state['seed']})")
        else:
            self.state = {"seed": seed, "next_candidate": 1, "champion": None,
                          "champions": 0, "started": now()}

    def fight_field(self, E2, idx, rng):
        """Win rate of entrant row idx against every real entrant."""
        field = np.arange(self.n)
        a, b, d = sim.simulate_chunk(rng, E2, self.C, np.full(self.n, idx), field,
                                     self.battles, self.max_turns)
        return a.sum() / (self.n * self.battles), int((a > b).sum())

    def step(self):
        number = self.state["next_candidate"]
        seed = self.state["seed"]
        cand = random_candidate(np.random.default_rng([seed, number]), number,
                                self.move_ids, self.total)
        battle_rng = np.random.default_rng([seed, number, 1])
        champ = self.state["champion"]

        cands = [cand] if champ is None else [champ, cand]
        E2 = with_rows(self.E, candidate_rows(self.E, self.C, cands, self.moves))
        me = self.n + len(cands) - 1
        rate, beaten = self.fight_field(E2, me, battle_rng)

        record = None
        if champ is None:
            crowned = True
        else:
            w, l, d = sim.simulate_chunk(battle_rng, E2, self.C, np.array([me]),
                                         np.array([self.n]), self.h2h, self.max_turns)
            record = (int(w[0]), int(l[0]), int(d[0]))
            crowned = record[0] > record[1] and rate > champ["field_win_rate"]

        self.log_candidate(cand, rate, beaten, record, crowned)
        if crowned:
            self.crown(cand, rate, beaten, record, champ)
        self.state["next_candidate"] = number + 1
        self.state["updated"] = now()
        self.state_path.write_text(json.dumps(self.state, indent=1))
        return crowned

    def log_candidate(self, c, rate, beaten, record, crowned):
        path = self.out / "candidates.csv"
        new = not path.exists()
        with open(path, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["candidate", "types", "ability", *STATS, "moves", "field_win_rate",
                            "opponents_beaten", "vs_champion_w_l_d", "became_champion"])
            w.writerow([c["number"], "/".join(c["types"]), c["ability"],
                        *[c["base"][s] for s in STATS],
                        "; ".join(self.moves[m]["name"] for m in c["moves"]),
                        round(rate, 4), beaten,
                        "-".join(map(str, record)) if record else "", crowned])

    def crown(self, c, rate, beaten, record, old):
        rank = real_rank(rate, self.real_rates)
        self.state["champion"] = {**c, "field_win_rate": rate, "opponents_beaten": beaten,
                                  "crowned": now()}
        self.state["champions"] += 1

        if old is None:
            how = "first champion"
        else:
            how = (f"beat champion #{old['number']:,} {record[0]}-{record[1]}"
                   f"{f' ({record[2]} draws)' if record[2] else ''} and beat its "
                   f"{old['field_win_rate']:.1%} against the real Pokémon")
        rank_text = f", would rank #{rank} on the real leaderboard" if rank else ""
        line = (f"{now()}  candidate #{c['number']:,} is champion #{self.state['champions']}: "
                f"{describe(c, self.moves)}. Wins {rate:.1%} against the {self.n:,} real "
                f"entrants (beats {beaten:,} of them){rank_text}; {how}.")
        with open(self.out / "champions.log", "a") as f:
            f.write(line + "\n")
        print(line, flush=True)

        path = self.out / "champions.csv"
        new = not path.exists()
        with open(path, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["champion", "candidate", "crowned", "types", "ability", *STATS,
                            "stat_total", "moves", "field_win_rate", "opponents_beaten",
                            "real_leaderboard_rank", "previous_champion", "vs_previous_w_l_d"])
            w.writerow([self.state["champions"], c["number"], now(), "/".join(c["types"]),
                        c["ability"], *[c["base"][s] for s in STATS], sum(c["base"].values()),
                        "; ".join(self.moves[m]["name"] for m in c["moves"]), round(rate, 4),
                        beaten, rank or "", old["number"] if old else "",
                        "-".join(map(str, record)) if record else ""])


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--candidates", type=int, help="stop after this many candidates")
    ap.add_argument("--minutes", type=float, help="stop after this many minutes")
    ap.add_argument("--battles", type=int, default=50, help="battles against each real entrant")
    ap.add_argument("--h2h", type=int, default=100, help="battles against the champion")
    ap.add_argument("--max-turns", type=int, default=100)
    ap.add_argument("--seed", type=int, default=int(time.time()),
                    help="random seed for a new run (a resumed run keeps its own)")
    ap.add_argument("--db", type=Path, default=sim.DB)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--report-every", type=int, default=100,
                    help="print a progress line every N candidates")
    args = ap.parse_args()

    try:
        con = duckdb.connect(str(args.db), read_only=True)
    except duckdb.IOException as e:
        raise SystemExit(f"can't open {args.db}: {e}\nIf the battles notebook is running, "
                         "close its kernel or pass --db with a copy of the database.")
    search = Search(con, args.battles, args.h2h, args.max_turns, args.seed, args.out)
    print(f"{search.n:,} real entrants, {len(search.moves)} moves in the pool, "
          f"base-stat total {search.total}; logging champions to "
          f"{args.out / 'champions.log'}", flush=True)

    t0, done = time.time(), 0
    try:
        while True:
            search.step()
            done += 1
            if done % args.report_every == 0:
                ch = search.state["champion"]
                print(f"{now()}  {done:,} candidates this run "
                      f"({done / (time.time() - t0):.1f}/s); champion #{ch['number']:,} "
                      f"{'/'.join(ch['types'])} {ch['ability']} {ch['field_win_rate']:.1%}",
                      flush=True)
            if args.candidates and done >= args.candidates:
                break
            if args.minutes and time.time() - t0 >= args.minutes * 60:
                break
    except KeyboardInterrupt:
        print("stopped; state saved, run again to carry on")
    ch = search.state["champion"]
    print(f"{done:,} candidates in {time.time() - t0:.0f}s. Champion: candidate "
          f"#{ch['number']:,}, {describe(ch, search.moves)}, {ch['field_win_rate']:.1%}")


if __name__ == "__main__":
    main()
