"""Round-robin level-50 battle simulation: every Pokémon vs every other.

Reads the roster and movesets built by src/build_roster.py and writes
  * table battle_results (rule, pokemon_a, pokemon_b, a_wins, b_wins, draws)
  * table leaderboard     (one row per rule x Pokémon)
  * data/results/leaderboard_<rule>.csv

    .venv/bin/python src/simulate.py --rule both --battles 50

Battle rules (core damage model, 1 vs 1, no switching):
  * Each turn both Pokémon use the move with the highest expected damage
    against this opponent. Status moves are never used, so a Pokémon with
    no damaging move just stands there.
  * Turn order: higher move priority first, then higher Speed, ties random.
  * Damage: the main-series formula (Gen 5 onwards) at level 50 with
    critical hits (x1.5), the random 85-100% roll, same-type bonus (x1.5)
    and type effectiveness. Accuracy is rolled every use.
  * Modelled move effects: multiple hits, drain and recoil, two-turn
    moves (charge, then hit), Hyper Beam-style recharge, raised
    critical-hit ratios.
  * Not modelled: abilities, held items, status conditions, stat changes,
    weather/terrain, PP, and secondary effects such as flinching.
  * A battle still running after --max-turns turns is a draw, as is a
    double knock-out (e.g. from recoil).
"""
import argparse
import time
from pathlib import Path

import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "pokemon.duckdb"
OUT = ROOT / "data" / "results"

LEVEL = 50
LEVEL_FACTOR = (2 * LEVEL) // 5 + 2  # 22
KIND = {"no_damage": 0, "unusable": 0, "normal": 1, "charge": 2, "recharge": 3}
CHARGE, RECHARGE = 2, 3


# ----------------------------------------------------------------------
# Loading
# ----------------------------------------------------------------------
def load(con, rule):
    r = con.execute(
        "SELECT pokemon_id, name, type1_id, coalesce(type2_id, -1) AS type2_id, "
        "hp, atk, def, spa, spd, spe FROM roster ORDER BY pokemon_id"
    ).fetchnumpy()
    pid = r["pokemon_id"]
    n = len(pid)
    pos = {int(p): i for i, p in enumerate(pid)}

    type_ids = [t for (t,) in con.execute("SELECT id FROM types ORDER BY id").fetchall()]
    tpos = {t: i for i, t in enumerate(type_ids)}
    none = len(type_ids)  # "no second type": multiplier 1 against everything
    chart = np.ones((none + 1, none + 1))
    for a, d, m in con.execute("SELECT * FROM type_chart").fetchall():
        chart[tpos[a], tpos[d]] = m

    t1 = np.array([tpos[int(t)] for t in r["type1_id"]])
    t2 = np.array([tpos.get(int(t), none) for t in r["type2_id"]])

    shape = (n, 4)
    mv = {
        "power": np.zeros(shape), "acc": np.zeros(shape, dtype=np.int64),
        "prio": np.zeros(shape, dtype=np.int64), "phys": np.zeros(shape, dtype=bool),
        "type": np.full(shape, none), "kind": np.zeros(shape, dtype=np.int64),
        "min_hits": np.ones(shape, dtype=np.int64), "max_hits": np.ones(shape, dtype=np.int64),
        "hit_mult": np.ones(shape), "esc": np.zeros(shape, dtype=bool),
        "drain": np.zeros(shape, dtype=np.int64), "crit_p": np.zeros(shape),
    }
    rows = con.execute(
        """SELECT ms.pokemon_id, ms.slot, mi.power, mi.accuracy, mi.priority,
                  mi.damage_class, mi.type_id, mi.kind, mi.costs_half_hp,
                  mi.min_hits, mi.max_hits, mi.hit_mult, mi.escalating_hits,
                  mi.drain, mi.crit_stage, mi.always_crit
           FROM moveset ms JOIN move_info mi USING (move_id)
           WHERE ms.rule = ?""",
        [rule],
    ).fetchall()
    for (p, slot, power, acc, prio, dclass, mtype, kind, half_hp,
         mn, mx, hm, esc, drain, crit_stage, always_crit) in rows:
        i, k = pos[p], slot - 1
        # Moves that cost the user half its HP are never chosen: spamming
        # them would knock the user out in two turns.
        kc = 0 if half_hp else KIND[kind]
        mv["kind"][i, k] = kc
        if kc == 0:
            continue
        mv["power"][i, k] = power
        mv["acc"][i, k] = acc
        mv["prio"][i, k] = prio
        mv["phys"][i, k] = dclass == "physical"
        mv["type"][i, k] = tpos[mtype]
        mv["min_hits"][i, k], mv["max_hits"][i, k] = mn, mx
        mv["hit_mult"][i, k], mv["esc"][i, k] = hm, esc
        mv["drain"][i, k] = drain
        stage = 3 if always_crit else min(crit_stage, 3)
        mv["crit_p"][i, k] = [1 / 24, 1 / 8, 1 / 2, 1.0][stage]

    stats = {s: r[s].astype(np.int64) for s in ("hp", "atk", "def", "spa", "spd", "spe")}
    return pid, r["name"], stats, t1, t2, chart, mv


# ----------------------------------------------------------------------
# Move choice: for every attacker/defender pair, the best move
# ----------------------------------------------------------------------
def choose_moves(stats, t1, t2, chart, mv):
    phys = mv["phys"]                                            # (N,4)
    att = np.where(phys, stats["atk"][:, None], stats["spa"][:, None])
    dfn = np.where(phys[:, None, :], stats["def"][None, :, None],
                   stats["spd"][None, :, None])                  # (N,N,4)
    power = mv["power"].astype(np.int64)[:, None, :]
    base = (LEVEL_FACTOR * power * att[:, None, :] // dfn) // 50 + 2

    mt = mv["type"][:, None, :]
    eff = chart[mt, t1[None, :, None]] * chart[mt, t2[None, :, None]]
    stab = np.where((mv["type"] == t1[:, None]) | (mv["type"] == t2[:, None]), 1.5, 1.0)
    stab = np.broadcast_to(stab[:, None, :], eff.shape)

    usable = mv["kind"] > 0
    slow = np.where(np.isin(mv["kind"], (CHARGE, RECHARGE)), 0.5, 1.0)
    per_move = (np.minimum(mv["acc"], 100) / 100 * mv["hit_mult"]
                * (1 + 0.5 * mv["crit_p"]) * slow * usable)      # (N,4)
    expected = base * 0.925 * stab * eff * per_move[:, None, :]  # 0.925 = mean roll

    best = expected.argmax(axis=2)                               # (N,N)
    has = np.take_along_axis(expected, best[..., None], 2)[..., 0] > 0

    def pick(a):  # a: (N,N,4) or (N,4) -> (N,N) value of chosen move
        if a.ndim == 2:
            a = np.broadcast_to(a[:, None, :], best.shape + (4,))
        return np.take_along_axis(a, best[..., None], 2)[..., 0]

    return {
        "has": has,
        "base": pick(base), "stab": pick(stab), "eff": pick(eff),
        "acc": pick(mv["acc"]), "prio": np.where(has, pick(mv["prio"]), 0),
        "kind": pick(mv["kind"]), "min_hits": pick(mv["min_hits"]),
        "max_hits": pick(mv["max_hits"]), "esc": pick(mv["esc"]),
        "drain": pick(mv["drain"]), "crit_p": pick(mv["crit_p"]),
    }


# ----------------------------------------------------------------------
# Simulation
# ----------------------------------------------------------------------
def roll_hits(rng, mn, mx):
    """Number of hits. 2-5 hit moves: 2 (35%), 3 (35%), 4 (15%), 5 (15%)."""
    u = rng.random(len(mn))
    two_to_five = np.select([u < 0.35, u < 0.70, u < 0.85], [2, 3, 4], 5)
    return np.where((mn == 2) & (mx == 5), two_to_five, mx)


def act(rng, S, s, o, cols):
    """Side s attacks side o in battles `cols` (s, o, cols are parallel arrays)."""
    m = len(cols)
    if m == 0:
        return
    g = lambda key: S[key][s, cols]  # attacker's chosen-move property

    can = g("has").copy()
    rec = S["recharging"][s, cols]
    S["recharging"][s[rec], cols[rec]] = False
    can &= ~rec

    charging = S["charging"][s, cols]
    is_charge = can & (g("kind") == CHARGE)
    start = is_charge & ~charging
    S["charging"][s[start], cols[start]] = True
    S["charging"][s[is_charge & charging], cols[is_charge & charging]] = False
    fires = can & ~start

    hit = fires & (rng.integers(0, 100, m) < g("acc"))
    dmg = g("base").copy()
    crit = rng.random(m) < g("crit_p")
    dmg = np.where(crit, dmg * 3 // 2, dmg)
    dmg = dmg * rng.integers(85, 101, m) // 100
    dmg = np.floor(dmg * g("stab")).astype(np.int64)
    eff = g("eff")
    dmg = np.floor(dmg * eff).astype(np.int64)
    dmg = np.where((eff > 0) & (dmg == 0), 1, dmg)

    hits = roll_hits(rng, g("min_hits"), g("max_hits"))
    total = np.where(g("esc"), dmg * 6, dmg * hits)   # Triple Kick: 1x+2x+3x
    total = np.where(hit, total, 0)

    before = S["hp"][o, cols]
    dealt = np.minimum(total, before)
    S["hp"][o, cols] = before - dealt

    drain = g("drain")
    heal = np.where(drain > 0, dealt * drain // 100, 0)
    recoil = np.where((drain < 0) & (dealt > 0), np.maximum(1, dealt * -drain // 100), 0)
    S["hp"][s, cols] = np.minimum(S["maxhp"][s, cols], S["hp"][s, cols] + heal) - recoil

    needs_rest = hit & (g("kind") == RECHARGE) & (S["hp"][o, cols] > 0)
    S["recharging"][s[needs_rest], cols[needs_rest]] = True


def simulate_chunk(rng, ii, jj, choice, stats, battles, max_turns):
    """Battle pairs (ii[p], jj[p]) `battles` times each. Returns per-pair counts."""
    n_pairs = len(ii)
    a = np.repeat(ii, battles)
    b = np.repeat(jj, battles)
    pair = np.repeat(np.arange(n_pairs), battles)

    S = {}
    for key, arr in choice.items():
        S[key] = np.stack([arr[a, b], arr[b, a]])          # side 0 = a, side 1 = b
    S["hp"] = np.stack([stats["hp"][a], stats["hp"][b]])
    S["maxhp"] = S["hp"].copy()
    S["spe"] = np.stack([stats["spe"][a], stats["spe"][b]])
    S["charging"] = np.zeros_like(S["has"])
    S["recharging"] = np.zeros_like(S["has"])

    a_wins = np.zeros(n_pairs, dtype=np.int64)
    b_wins = np.zeros(n_pairs, dtype=np.int64)
    draws = np.zeros(n_pairs, dtype=np.int64)

    # neither side can do damage: draw without simulating
    stuck = ~S["has"][0] & ~S["has"][1]
    np.add.at(draws, pair[stuck], 1)
    keep = ~stuck
    S = {k: v[:, keep] for k, v in S.items()}
    pair = pair[keep]

    for _ in range(max_turns):
        n = len(pair)
        if n == 0:
            break
        p0, p1 = S["prio"]
        e0, e1 = S["spe"]
        coin = rng.random(n) < 0.5
        a_first = (p0 > p1) | ((p0 == p1) & ((e0 > e1) | ((e0 == e1) & coin)))
        first = np.where(a_first, 0, 1)
        cols = np.arange(n)

        act(rng, S, first, 1 - first, cols)
        alive = (S["hp"][0] > 0) & (S["hp"][1] > 0)
        act(rng, S, (1 - first)[alive], first[alive], cols[alive])

        down0, down1 = S["hp"][0] <= 0, S["hp"][1] <= 0
        np.add.at(a_wins, pair[~down0 & down1], 1)
        np.add.at(b_wins, pair[down0 & ~down1], 1)
        np.add.at(draws, pair[down0 & down1], 1)
        keep = ~(down0 | down1)
        S = {k: v[:, keep] for k, v in S.items()}
        pair = pair[keep]

    np.add.at(draws, pair, 1)  # hit the turn limit
    return a_wins, b_wins, draws


def round_robin(choice, stats, battles, max_turns, seed, chunk_battles=1_000_000,
                progress=None, desc="battles"):
    """Battle every pair of Pokémon `battles` times.

    Returns (ii, jj, a_wins, b_wins, draws): pair p is Pokémon ii[p] vs jj[p],
    as positions in `stats`.
    """
    ii, jj = np.triu_indices(len(stats["hp"]), k=1)
    rng = np.random.default_rng(seed)
    a_wins = np.zeros(len(ii), dtype=np.int64)
    b_wins, draws = a_wins.copy(), a_wins.copy()
    step = max(1, chunk_battles // battles)
    bar = (progress(total=len(ii) * battles, desc=desc, unit=" battles",
                    unit_scale=True, smoothing=0.1) if progress else None)
    try:
        for start in range(0, len(ii), step):
            sl = slice(start, start + step)
            a_wins[sl], b_wins[sl], draws[sl] = simulate_chunk(
                rng, ii[sl], jj[sl], choice, stats, battles, max_turns)
            if bar is not None:
                bar.update(len(ii[sl]) * battles)
    finally:
        if bar is not None:
            bar.close()
    return ii, jj, a_wins, b_wins, draws


def run_rule(con, rule, battles, max_turns, seed, chunk_battles=1_000_000, progress=None):
    """Simulate every pairing for one move rule and store it in battle_results.

    `progress` is an optional progress-bar factory such as tqdm. It is
    called as progress(total=<battles>, desc=..., unit=...) and the bar is
    advanced by the number of battles in each finished chunk, so it shows
    battles done, battles per second and time remaining.
    """
    pid, names, stats, t1, t2, chart, mv = load(con, rule)
    choice = choose_moves(stats, t1, t2, chart, mv)
    t0 = time.time()
    ii, jj, a_wins, b_wins, draws = round_robin(
        choice, stats, battles, max_turns, seed, chunk_battles, progress, desc=f"{rule} battles")
    print(f"[{rule}] {len(ii):,} pairings x {battles} battles "
          f"= {len(ii) * battles:,} battles in {time.time() - t0:.0f}s")

    con.execute("CREATE TABLE IF NOT EXISTS battle_results (rule VARCHAR, pokemon_a BIGINT, "
                "pokemon_b BIGINT, a_wins BIGINT, b_wins BIGINT, draws BIGINT)")
    con.execute("DELETE FROM battle_results WHERE rule = ?", [rule])
    results = {"pokemon_a": pid[ii], "pokemon_b": pid[jj],
               "a_wins": a_wins, "b_wins": b_wins, "draws": draws}
    con.register("results_np", results)
    con.execute("INSERT INTO battle_results SELECT ?, * FROM results_np", [rule])
    con.unregister("results_np")


LEADERBOARD_SQL = """
CREATE OR REPLACE TABLE leaderboard AS
WITH per_side AS (
    SELECT rule, pokemon_a AS pokemon_id, a_wins AS wins, b_wins AS losses, draws,
           a_wins > b_wins AS matchup_won FROM battle_results
    UNION ALL
    SELECT rule, pokemon_b, b_wins, a_wins, draws, b_wins > a_wins FROM battle_results
),
totals AS (
    SELECT rule, pokemon_id,
           sum(wins) AS wins, sum(losses) AS losses, sum(draws) AS draws,
           count(*) FILTER (WHERE matchup_won) AS opponents_beaten,
           count(*) AS opponents
    FROM per_side GROUP BY ALL
)
SELECT t.rule,
       rank() OVER (PARTITION BY t.rule ORDER BY t.wins DESC) AS rank,
       r.name, r.type1, r.type2, r.game,
       r.hp, r.atk, r.def, r.spa, r.spd, r.spe,
       t.wins, t.losses, t.draws,
       round(t.wins / (t.wins + t.losses + t.draws), 4) AS win_rate,
       t.opponents_beaten, t.opponents
FROM totals t JOIN roster r USING (pokemon_id)
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rule", choices=["last4", "best4", "both"], default="both")
    ap.add_argument("--battles", type=int, default=50, help="battles per pairing")
    ap.add_argument("--max-turns", type=int, default=100)
    ap.add_argument("--seed", type=int, default=50)
    args = ap.parse_args()

    con = duckdb.connect(str(DB))
    rules = ["last4", "best4"] if args.rule == "both" else [args.rule]
    for i, rule in enumerate(rules):
        run_rule(con, rule, args.battles, args.max_turns, args.seed + i)
    for path in write_leaderboards(con, rules):
        print(f"wrote {path.relative_to(ROOT)}")


def write_leaderboards(con, rules):
    """Rebuild the leaderboard table and export one CSV per rule."""
    con.execute(LEADERBOARD_SQL)
    OUT.mkdir(parents=True, exist_ok=True)
    paths = []
    for rule in rules:
        path = OUT / f"leaderboard_{rule}.csv"
        con.execute(f"COPY (SELECT * EXCLUDE rule FROM leaderboard WHERE rule = '{rule}' "
                    f"ORDER BY rank, name) TO '{path}' (HEADER)")
        paths.append(path)
    return paths


def duel(con, rule, name_a, name_b, battles=200, max_turns=100, seed=0):
    """Battle two Pokémon (by PokéAPI name) and return (a_wins, b_wins, draws)."""
    pid, names, stats, t1, t2, chart, mv = load(con, rule)
    choice = choose_moves(stats, t1, t2, chart, mv)
    pos = {str(n): i for i, n in enumerate(names)}
    a, b, d = simulate_chunk(np.random.default_rng(seed), np.array([pos[name_a]]),
                             np.array([pos[name_b]]), choice, stats, battles, max_turns)
    return int(a[0]), int(b[0]), int(d[0])


if __name__ == "__main__":
    main()
