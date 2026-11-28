"""Round-robin level-50 battle simulation: every entrant vs every other.

An entrant is one Pokémon with one of its abilities, so Azumarill enters
once with Huge Power, once with Thick Fat and once with Sap Sipper.

Each Pokémon knows the 'best4' moveset: its four strongest damaging
level-up moves by level 50 (see src/build_roster.sql).

Reads the tables built by src/build_roster.py and writes
  * table battle_results      (rule, entrant_a, entrant_b, a_wins, b_wins, draws)
  * table entrant_leaderboard (one row per entrant)
  * table leaderboard         (one row per Pokémon: its best ability)
  * data/results/leaderboard_best4.csv and leaderboard_best4_by_ability.csv
    (latest run), plus timestamped copies in data/results/history/

    .venv/bin/python src/simulate.py --battles 50

Battle rules (1 vs 1, no switching):
  * At the start, each side picks the move with the highest expected
    damage against this opponent, taking both Pokémon's abilities into
    account, and uses it every turn. Status moves are never used, so a
    Pokémon with no damaging move just stands there.
  * Turn order: move priority, then Speed (with stat changes), ties random.
  * Damage: the main-series formula at level 50 with stat stages, critical
    hits, the random 85-100% roll, same-type bonus, type effectiveness and
    the abilities in src/abilities.py, recalculated every turn.
  * Move effects: accuracy, multiple hits, drain and recoil, two-turn moves
    (charge, then hit), Hyper Beam-style recharge, raised crit ratios.
  * Not modelled: held items, status conditions, stat changes caused by
    moves (only abilities change stats), weather/terrain, PP, flinching.
  * A battle still running after --max-turns turns is a draw, as is a
    double knock-out (e.g. from recoil).
"""
import argparse
import shutil
import time
from datetime import datetime
from pathlib import Path

import duckdb
import numpy as np

import abilities as AB
from abilities import ATK, DEF, SPA, SPD, SPE, FLAG

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "pokemon.duckdb"
OUT = ROOT / "data" / "results"
HISTORY = OUT / "history"        # timestamped copy of every run
RULE = "best4"                   # the moveset rule (the only one now)

LEVEL = 50
LEVEL_FACTOR = (2 * LEVEL) // 5 + 2  # 22
KIND = {"no_damage": 0, "unusable": 0, "normal": 1, "charge": 2, "recharge": 3}
CHARGE, RECHARGE = 2, 3
CRIT_P = np.array([1 / 24, 1 / 8, 1 / 2, 1.0])
MOVE_FLAG_COLUMNS = {  # FLAG name -> move_info column
    "contact": "is_contact", "punch": "is_punch", "bite": "is_bite",
    "pulse": "is_pulse", "sound": "is_sound", "slicing": "is_slicing",
    "wind": "is_wind", "ballistic": "is_ballistic", "secondary": "has_secondary",
}


def stage_mult(stage):
    """Stat stage -> multiplier: +1 = x1.5, +2 = x2, -1 = x2/3, ..."""
    return (2 + np.maximum(stage, 0)) / (2 + np.maximum(-stage, 0))


def base_damage(power, attack, defense):
    """Main-series damage formula before modifiers, at level 50."""
    return np.floor(np.floor(LEVEL_FACTOR * power * np.floor(attack) / np.floor(defense)) / 50) + 2


# ----------------------------------------------------------------------
# Loading: one row per entrant (Pokémon + ability)
# ----------------------------------------------------------------------
def load(con, rule=RULE):
    ent = con.execute(
        """SELECT e.entrant_id, e.pokemon_id, e.name, e.ability,
                  r.type1_id, coalesce(r.type2_id, -1) AS type2_id,
                  r.hp, r.atk, r.def, r.spa, r.spd, r.spe,
                  coalesce(af.atk, r.atk) AS alt_atk, coalesce(af.def, r.def) AS alt_def,
                  coalesce(af.spa, r.spa) AS alt_spa, coalesce(af.spd, r.spd) AS alt_spd,
                  coalesce(af.spe, r.spe) AS alt_spe
           FROM entrant e
           JOIN roster r USING (pokemon_id)
           LEFT JOIN alt_form_stats af USING (pokemon_id)
           ORDER BY e.entrant_id"""
    ).fetchnumpy()
    n = len(ent["entrant_id"])

    types = con.execute("SELECT id, identifier FROM types ORDER BY id").fetchall()
    tpos = {tid: i for i, (tid, _) in enumerate(types)}
    tname = {name: i for i, (_, name) in enumerate(types)}
    none = len(types)  # "no second type": x1 against everything
    chart = np.ones((none + 1, none + 1))
    for a, d, m in con.execute("SELECT * FROM type_chart").fetchall():
        chart[tpos[a], tpos[d]] = m

    E = {
        "entrant_id": ent["entrant_id"], "pokemon_id": ent["pokemon_id"],
        "name": np.asarray(ent["name"], dtype=object),
        "ability": np.asarray(ent["ability"], dtype=object),
        "t1": np.array([tpos[int(t)] for t in ent["type1_id"]]),
        "t2": np.array([tpos.get(int(t), none) for t in ent["type2_id"]]),
    }
    for s in ("hp", "atk", "def", "spa", "spd", "spe"):
        E[s] = ent[s].astype(np.int64)
    for s in ("atk", "def", "spa", "spd", "spe"):
        E["alt_" + s] = ent["alt_" + s].astype(np.int64)

    shape = (n, 4)
    E.update({
        "mv_power": np.zeros(shape, dtype=np.int64), "mv_acc": np.zeros(shape, dtype=np.int64),
        "mv_prio": np.zeros(shape, dtype=np.int64), "mv_phys": np.zeros(shape, dtype=bool),
        "mv_type": np.full(shape, none), "mv_kind": np.zeros(shape, dtype=np.int64),
        "mv_min_hits": np.ones(shape, dtype=np.int64), "mv_max_hits": np.ones(shape, dtype=np.int64),
        "mv_hit_mult": np.ones(shape), "mv_esc": np.zeros(shape, dtype=bool),
        "mv_drain": np.zeros(shape, dtype=np.int64), "mv_crit_stage": np.zeros(shape, dtype=np.int64),
        "mv_always_crit": np.zeros(shape, dtype=bool),
        "mv_flag": np.zeros(shape + (len(AB.FLAGS),), dtype=bool),
    })
    rows_of = {}
    for i, p in enumerate(E["pokemon_id"]):
        rows_of.setdefault(int(p), []).append(i)
    moves = con.execute(
        f"""SELECT ms.pokemon_id, ms.slot, {MOVE_COLUMNS}
            FROM moveset ms JOIN move_info mi USING (move_id)
            WHERE ms.rule = ?""",
        [rule],
    ).fetchall()
    for p, slot, *move in moves:
        for i in rows_of.get(int(p), []):
            set_move(E, i, slot - 1, move, tpos)

    E.update(AB.ability_arrays(E["ability"], tname, none + 1))
    consts = {"chart": chart, "NORMAL": tname["normal"], "FIGHTING": tname["fighting"],
              "FLYING": tname["flying"], "GHOST": tname["ghost"], "WATER": tname["water"],
              "tpos": tpos, "tname": tname, "n_types": none + 1}
    return E, consts


# move_info columns that set_move() reads, in order
MOVE_COLUMNS = ", ".join(
    ["mi.power", "mi.accuracy", "mi.priority", "mi.damage_class", "mi.type_id", "mi.kind",
     "mi.costs_half_hp", "mi.min_hits", "mi.max_hits", "mi.hit_mult", "mi.escalating_hits",
     "mi.drain", "mi.crit_stage", "mi.always_crit"]
    + [f"mi.{c}" for c in MOVE_FLAG_COLUMNS.values()])


def set_move(E, i, k, move, tpos):
    """Fill move slot k of entrant row i from a move_info row (MOVE_COLUMNS order)."""
    (power, acc, prio, dclass, mtype, kind, half_hp,
     mn, mx, hm, esc, drain, crit_stage, always_crit) = move[:14]
    # Moves that cost the user half its HP are never chosen: spamming
    # them would knock the user out in two turns.
    kc = 0 if half_hp else KIND[kind]
    E["mv_kind"][i, k] = kc
    if kc == 0:
        return
    E["mv_power"][i, k], E["mv_acc"][i, k], E["mv_prio"][i, k] = power, acc, prio
    E["mv_phys"][i, k] = dclass == "physical"
    E["mv_type"][i, k] = tpos[mtype]
    E["mv_min_hits"][i, k], E["mv_max_hits"][i, k] = mn, mx
    E["mv_hit_mult"][i, k], E["mv_esc"][i, k] = hm, esc
    E["mv_drain"][i, k], E["mv_crit_stage"][i, k] = drain, crit_stage
    E["mv_always_crit"][i, k] = always_crit
    for flag, val in zip(MOVE_FLAG_COLUMNS, move[14:]):
        E["mv_flag"][i, k, FLAG[flag]] = bool(val)
    E["mv_flag"][i, k, FLAG["recoil"]] = drain < 0


# ----------------------------------------------------------------------
# One batch of battles. State arrays have shape (2, n): side 0 and side 1.
# ----------------------------------------------------------------------
def roll_hits(rng, mn, mx):
    """Number of hits. 2-5 hit moves: 2 (35%), 3 (35%), 4 (15%), 5 (15%)."""
    u = rng.random(len(mn))
    two_to_five = np.select([u < 0.35, u < 0.70, u < 0.85], [2, 3, 4], 5)
    return np.where((mn == 2) & (mx == 5), two_to_five, mx)


class Battles:
    def __init__(self, E, consts, a, b, rng):
        self.E, self.C, self.rng = E, consts, rng
        imp = E["imposter"]
        # Imposter: fight as a copy of the foe (everything except HP).
        prof_a = np.where(imp[a] & ~imp[b], b, a)
        prof_b = np.where(imp[b] & ~imp[a], a, b)
        n = len(a)
        hp = np.stack([E["hp"][a], E["hp"][b]])
        prof = np.stack([prof_a, prof_b])
        self.S = {
            "e": np.stack([a, b]), "prof": prof,
            "hp": hp, "maxhp": hp.copy(),
            "st": np.zeros((5, 2, n), dtype=np.int64),
            "slot": np.zeros((2, n), dtype=np.int64),
            "has": np.zeros((2, n), dtype=bool),
            "charging": np.zeros((2, n), dtype=bool),
            "recharging": np.zeros((2, n), dtype=bool),
            "loaf": np.zeros((2, n), dtype=bool),
            "disguise": E["disguise"][prof].copy(),
            "ice_face": E["ice_face"][prof].copy(),
        }

    # -- helpers -------------------------------------------------------
    def keep(self, mask):
        self.S = {k: v[..., mask] for k, v in self.S.items()}

    def stat(self, s, cols, which):
        E, S = self.E, self.S
        p = S["prof"][s, cols]
        use_alt = E["stance_change"][p] | (
            E["schooling"][p] & (S["hp"][s, cols] * 4 > S["maxhp"][s, cols]))
        return np.where(use_alt, E["alt_" + which][p], E[which][p])

    def move_type(self, p, slot):
        E, C = self.E, self.C
        mtype = E["mv_type"][p, slot]
        to_ate = (E["ate_type"][p] >= 0) & (mtype == C["NORMAL"])
        mtype = np.where(to_ate, E["ate_type"][p], mtype)
        mtype = np.where(E["normalize"][p], C["NORMAL"], mtype)
        sound = E["mv_flag"][p, slot, FLAG["sound"]]
        mtype = np.where(E["liquid_voice"][p] & sound, C["WATER"], mtype)
        return mtype, to_ate | E["normalize"][p]

    def priority(self, s, cols):
        E, S = self.E, self.S
        p, slot = S["prof"][s, cols], S["slot"][s, cols]
        mtype, _ = self.move_type(p, slot)
        prio = E["mv_prio"][p, slot].copy()
        prio += E["gale_wings"][p] & (mtype == self.C["FLYING"]) & (S["hp"][s, cols] == S["maxhp"][s, cols])
        prio += 3 * (E["triage"][p] & (E["mv_drain"][p, slot] > 0))
        return np.where(S["has"][s, cols], prio, 0)

    def speed(self, s, cols):
        return self.stat(s, cols, "spe") * stage_mult(self.S["st"][SPE, s, cols])

    def change_stage(self, side, cols, stat, delta, by_foe):
        """Change one stat stage for (side, battle) pairs, applying abilities."""
        if len(cols) == 0:
            return
        E, S = self.E, self.S
        p = S["prof"][side, cols]
        delta = np.broadcast_to(np.asarray(delta), cols.shape)
        d = delta * np.where(E["simple"][p], 2, 1) * np.where(E["contrary"][p], -1, 1)
        defiant = competitive = None
        if by_foe:
            drop = d < 0
            blocked = drop & (E["clear_body"][p] | ((stat == ATK) & E["hyper_cutter"][p]))
            mirror = drop & ~blocked & E["mirror_armor"][p]
            if mirror.any():
                self.change_stage(1 - side[mirror], cols[mirror], stat, delta[mirror], False)
            d = np.where(blocked | mirror, 0, d)
            defiant = (d < 0) & E["defiant"][p]
            competitive = (d < 0) & E["competitive"][p]
        S["st"][stat, side, cols] = np.clip(S["st"][stat, side, cols] + d, -6, 6)
        if by_foe:
            self.change_stage(side[defiant], cols[defiant], ATK, 2, False)
            self.change_stage(side[competitive], cols[competitive], SPA, 2, False)

    # -- damage --------------------------------------------------------
    def terms(self, s, o, cols, slot, moving_second=None):
        """Everything needed to compute damage of `slot` from s onto o."""
        E, S, C = self.E, self.S, self.C
        m = len(cols)
        pa, pd = S["prof"][s, cols], S["prof"][o, cols]
        dab = ~E["mold_breaker"][pa]          # defender's ability applies
        phys = E["mv_phys"][pa, slot]
        flags = E["mv_flag"][pa, slot].copy()  # (m, n_flags)
        flags[:, FLAG["contact"]] &= ~E["long_reach"][pa]
        rows = np.arange(m)
        has_flag = lambda code: flags[rows, code]
        mtype, ate_boost = self.move_type(pa, slot)

        listed = E["mv_power"][pa, slot]
        power = listed * np.where(ate_boost, 1.2, 1.0)
        power *= np.where(E["technician"][pa] & (listed <= 60), 1.5, 1.0)
        power *= np.where(E["type_power_type"][pa] == mtype, E["type_power_mult"][pa], 1.0)
        hp_a, max_a = S["hp"][s, cols], S["maxhp"][s, cols]
        power *= np.where((E["pinch_type"][pa] == mtype) & (hp_a * 3 <= max_a), 1.5, 1.0)
        power *= np.where(has_flag(E["flag_power_flag"][pa]), E["flag_power_mult"][pa], 1.0)
        if moving_second is not None:
            power *= np.where(E["analytic"][pa] & moving_second, 1.3, 1.0)
        power = np.floor(power)

        a_raw = np.where(phys, self.stat(s, cols, "atk"), self.stat(s, cols, "spa")).astype(float)
        d_raw = np.where(phys, self.stat(o, cols, "def"), self.stat(o, cols, "spd")).astype(float)
        a_raw *= np.where(phys, E["atk_mult"][pa], 1.0)
        a_raw *= np.where(E["defeatist"][pa] & (hp_a * 2 <= max_a), 0.5, 1.0)
        a_stage = S["st"][np.where(phys, ATK, SPA), s, cols]
        d_stage = S["st"][np.where(phys, DEF, SPD), o, cols]
        a_stage = np.where(E["unaware"][pd] & dab, 0, a_stage)
        d_stage = np.where(E["unaware"][pa], 0, d_stage)

        own_type = (mtype == E["t1"][pa]) | (mtype == E["t2"][pa]) | E["stab_all"][pa]
        stab = np.where(own_type, E["stab_mult"][pa], 1.0)

        dt1, dt2 = E["t1"][pd], E["t2"][pd]
        f1, f2 = C["chart"][mtype, dt1], C["chart"][mtype, dt2]
        scrappy = E["scrappy"][pa] & ((mtype == C["NORMAL"]) | (mtype == C["FIGHTING"]))
        f1 = np.where(scrappy & (dt1 == C["GHOST"]), 1.0, f1)
        f2 = np.where(scrappy & (dt2 == C["GHOST"]), 1.0, f2)
        eff = f1 * f2

        prio = E["mv_prio"][pa, slot] + (
            E["gale_wings"][pa] & (mtype == C["FLYING"]) & (hp_a == max_a)) + 3 * (
            E["triage"][pa] & (E["mv_drain"][pa, slot] > 0))
        immune = dab & (
            (E["immune_type"][pd] == mtype)
            | has_flag(E["immune_flag"][pd])
            | (E["wonder_guard"][pd] & (eff <= 1))
            | (E["priority_block"][pd] & (prio > 0)))
        eff_total = np.where(immune, 0.0, eff)

        mult = np.where(E["tinted_lens"][pa] & (eff > 0) & (eff < 1), 2.0, 1.0)
        mult *= np.where(E["neuroforce"][pa] & (eff > 1), 1.25, 1.0)
        taken = E["taken_type"][pd, mtype].copy()
        taken *= np.where(has_flag(E["taken_flag"][pd]), E["taken_flag_mult"][pd], 1.0)
        taken *= np.where(E["taken_class"][pd] == np.where(phys, 1, 2), E["taken_class_mult"][pd], 1.0)
        taken *= np.where(E["filter"][pd] & (eff > 1), 0.75, 1.0)
        taken *= np.where(E["multiscale"][pd] & (S["hp"][o, cols] == S["maxhp"][o, cols]), 0.5, 1.0)
        mult *= np.where(dab, taken, 1.0)

        acc = E["mv_acc"][pa, slot]
        p_hit = acc / 100 * E["acc_mult"][pa] * np.where(phys, E["phys_acc_mult"][pa], 1.0)
        never_miss = (acc > 100) | E["no_guard"][pa] | E["no_guard"][pd]
        p_hit = np.where(never_miss, 1.0, np.minimum(p_hit, 1.0))

        cstage = np.minimum(E["mv_crit_stage"][pa, slot] + E["super_luck"][pa], 3)
        cstage = np.where(E["mv_always_crit"][pa, slot], 3, cstage)
        crit_p = np.where(dab & E["crit_immune"][pd], 0.0, CRIT_P[cstage])

        mn, mx = E["mv_min_hits"][pa, slot], E["mv_max_hits"][pa, slot]
        link = E["skill_link"][pa] & (mx == 5)
        return {
            "pa": pa, "pd": pd, "dab": dab, "phys": phys, "mtype": mtype,
            "contact": flags[:, FLAG["contact"]],
            "power": power, "stab": stab, "eff": eff_total, "mult": mult,
            "A": a_raw * stage_mult(a_stage), "D": d_raw * stage_mult(d_stage),
            "A_crit": a_raw * stage_mult(np.maximum(a_stage, 0)),
            "D_crit": d_raw * stage_mult(np.minimum(d_stage, 0)),
            "p_hit": p_hit, "crit_p": crit_p,
            "crit_mult": np.where(E["sniper"][pa], 2.25, 1.5),
            "min_hits": np.where(link, 5, mn), "max_hits": mx,
            "hit_mean": np.where(link, 5.0, E["mv_hit_mult"][pa, slot]),
            "kind": E["mv_kind"][pa, slot], "esc": E["mv_esc"][pa, slot],
            "drain": E["mv_drain"][pa, slot],
        }

    def expected(self, s, o, cols, slot):
        """Expected damage per turn of `slot` (used to choose a move)."""
        t = self.terms(s, o, cols, slot)
        normal = base_damage(t["power"], t["A"], t["D"])
        crit = base_damage(t["power"], t["A_crit"], t["D_crit"]) * t["crit_mult"]
        per_hit = ((1 - t["crit_p"]) * normal + t["crit_p"] * crit) * 0.925 * t["stab"] * t["eff"] * t["mult"]
        slow = np.where((t["kind"] == CHARGE) | (t["kind"] == RECHARGE), 0.5, 1.0)
        return per_hit * t["hit_mean"] * t["p_hit"] * slow * (t["kind"] > 0)

    def choose_moves(self):
        n = self.S["hp"].shape[1]
        cols = np.arange(n)
        for s in (0, 1):
            side = np.full(n, s)
            exp = np.stack([self.expected(side, 1 - side, cols, np.full(n, k)) for k in range(4)])
            self.S["slot"][s] = exp.argmax(axis=0)
            self.S["has"][s] = exp.max(axis=0) > 0

    def enter(self):
        """Abilities that act when the battle starts: Intimidate, Download."""
        E, S = self.E, self.S
        n = S["hp"].shape[1]
        cols = np.arange(n)
        for s in (0, 1):
            o = 1 - s
            p, po = S["prof"][s], S["prof"][o]
            intim = E["intimidate"][p] & ~E["imposter"][S["e"][s]]
            hit = intim & ~E["intimidate_immune"][po] & ~E["guard_dog"][po]
            self.change_stage(np.full(hit.sum(), o), cols[hit], ATK, -1, True)
            gd = intim & E["guard_dog"][po]
            self.change_stage(np.full(gd.sum(), o), cols[gd], ATK, 1, False)
            rat = intim & E["rattled"][po]
            self.change_stage(np.full(rat.sum(), o), cols[rat], SPE, 1, False)
        for s in (0, 1):
            o = 1 - s
            dl = E["download"][S["prof"][s]]
            side_o = np.full(n, o)
            foe_def = self.stat(side_o, cols, "def") * stage_mult(S["st"][DEF, o])
            foe_spd = self.stat(side_o, cols, "spd") * stage_mult(S["st"][SPD, o])
            up_atk = dl & (foe_def < foe_spd)
            up_spa = dl & ~(foe_def < foe_spd)
            self.change_stage(np.full(up_atk.sum(), s), cols[up_atk], ATK, 1, False)
            self.change_stage(np.full(up_spa.sum(), s), cols[up_spa], SPA, 1, False)

    def act(self, s, o, cols, moving_second):
        """Side s uses its move on side o in battles `cols` (parallel arrays)."""
        if len(cols) == 0:
            return
        E, S, rng = self.E, self.S, self.rng
        pa = S["prof"][s, cols]
        slot = S["slot"][s, cols]
        can = S["has"][s, cols].copy()

        rec = S["recharging"][s, cols]
        S["recharging"][s[rec], cols[rec]] = False
        can &= ~rec

        truant = E["truant"][pa]
        loafing = truant & S["loaf"][s, cols]
        S["loaf"][s[truant], cols[truant]] = ~S["loaf"][s[truant], cols[truant]]
        can &= ~loafing

        kind = E["mv_kind"][pa, slot]
        charging = S["charging"][s, cols]
        is_charge = can & (kind == CHARGE)
        start = is_charge & ~charging
        S["charging"][s[start], cols[start]] = True
        release = is_charge & charging
        S["charging"][s[release], cols[release]] = False
        fires = can & ~start
        if not fires.any():
            return

        s, o, cols, slot = s[fires], o[fires], cols[fires], slot[fires]
        moving_second = moving_second[fires]
        m = len(cols)
        t = self.terms(s, o, cols, slot, moving_second)
        crit = rng.random(m) < t["crit_p"]
        dmg = np.where(crit,
                       np.floor(base_damage(t["power"], t["A_crit"], t["D_crit"]) * t["crit_mult"]),
                       base_damage(t["power"], t["A"], t["D"]))
        dmg = np.floor(dmg * rng.integers(85, 101, m) / 100)
        dmg = np.floor(dmg * t["stab"])
        dmg = np.floor(dmg * t["eff"] * t["mult"])
        dmg = np.where((t["eff"] > 0) & (dmg == 0), 1, dmg).astype(np.int64)
        landed = (rng.random(m) < t["p_hit"]) & (t["eff"] > 0)

        hits = roll_hits(rng, t["min_hits"], t["max_hits"])
        total = np.where(t["esc"], dmg * 6, dmg * hits)      # Triple Kick: 1x+2x+3x

        pd, dab = t["pd"], t["dab"]
        disguise = landed & dab & S["disguise"][o, cols]
        ice = landed & dab & S["ice_face"][o, cols] & t["phys"] & ~disguise
        total = np.where(disguise | ice, total - dmg, total)  # first hit absorbed
        S["disguise"][o[disguise], cols[disguise]] = False
        S["ice_face"][o[ice], cols[ice]] = False

        before = S["hp"][o, cols]
        max_d = S["maxhp"][o, cols]
        sturdy = (landed & dab & E["sturdy"][pd] & (before == max_d)
                  & (hits == 1) & ~t["esc"] & (total >= before))
        total = np.where(sturdy, before - 1, total)
        total = np.where(landed, total, 0)
        dealt = np.minimum(total, before)
        after = np.maximum(before - dealt - np.where(disguise, max_d // 8, 0), 0)
        S["hp"][o, cols] = after
        fainted = after <= 0

        # attacker: drain, recoil, and the defender's contact punishments
        drain = t["drain"]
        heal = np.where(drain > 0, dealt * drain // 100, 0)
        recoil = np.where((drain < 0) & (dealt > 0) & ~E["no_recoil"][t["pa"]],
                          np.maximum(1, dealt * -drain // 100), 0)
        contact = landed & t["contact"]
        max_a = S["maxhp"][s, cols]
        punish = (np.where(contact & E["rough_skin"][pd], max_a // 8, 0)
                  + np.where(contact & fainted & E["aftermath"][pd], max_a // 4, 0)
                  + np.where(landed & fainted & E["innards_out"][pd], before, 0))
        punish = np.where(E["magic_guard"][t["pa"]], 0, punish)
        S["hp"][s, cols] = np.minimum(max_a, S["hp"][s, cols] + heal) - recoil - punish

        # defender's reactions to being hit
        alive = landed & ~fainted & (dealt > 0)
        delta = E["on_hit_delta"][pd]
        trig = alive & E["on_hit_types"][pd, t["mtype"]] & (~E["on_hit_physical"][pd] | t["phys"])
        half = alive & (before * 2 > max_d) & (after * 2 <= max_d)
        half_delta = E["half_hp_delta"][pd]
        for stat in range(5):
            sel = trig & (delta[:, stat] != 0)
            self.change_stage(o[sel], cols[sel], stat, delta[sel, stat], False)
            sel = half & (half_delta[:, stat] != 0)
            self.change_stage(o[sel], cols[sel], stat, half_delta[sel, stat], False)
        anger = alive & crit & E["anger_point"][pd]
        S["st"][ATK, o[anger], cols[anger]] = 6
        slow = alive & (E["cotton_down"][pd] | (contact & E["gooey"][pd]))
        self.change_stage(s[slow], cols[slow], SPE, -1, True)

        rest = landed & (t["kind"] == RECHARGE) & ~fainted
        S["recharging"][s[rest], cols[rest]] = True

    def turn(self):
        E, S, rng = self.E, self.S, self.rng
        n = S["hp"].shape[1]
        cols = np.arange(n)
        zero, one = np.zeros(n, dtype=np.int64), np.ones(n, dtype=np.int64)
        pr0, pr1 = self.priority(zero, cols), self.priority(one, cols)
        sp0, sp1 = self.speed(zero, cols), self.speed(one, cols)
        p0, p1 = S["prof"]
        qd0 = E["quick_draw"][p0] & (rng.random(n) < 0.3)
        qd1 = E["quick_draw"][p1] & (rng.random(n) < 0.3)
        st0, st1 = E["stall"][p0], E["stall"][p1]
        coin = rng.random(n) < 0.5
        tie = np.where(qd0 != qd1, qd0,
              np.where(st0 != st1, st1,
              np.where(sp0 != sp1, sp0 > sp1, coin)))
        first = np.where((pr0 > pr1) | ((pr0 == pr1) & tie), 0, 1)

        self.act(first, 1 - first, cols, np.zeros(n, dtype=bool))
        alive = (S["hp"][0] > 0) & (S["hp"][1] > 0)
        self.act((1 - first)[alive], first[alive], cols[alive], np.ones(alive.sum(), dtype=bool))

        alive = (S["hp"][0] > 0) & (S["hp"][1] > 0)
        for s in (0, 1):
            boost = alive & E["speed_boost"][S["prof"][s]]
            self.change_stage(np.full(boost.sum(), s), cols[boost], SPE, 1, False)


def simulate_chunk(rng, E, consts, ii, jj, battles, max_turns):
    """Battle entrant pairs (ii[p], jj[p]) `battles` times each."""
    n_pairs = len(ii)
    sim = Battles(E, consts, ii, jj, rng)
    sim.enter()            # deterministic, so done once per pairing
    sim.choose_moves()
    sim.S = {k: np.repeat(v, battles, axis=-1) for k, v in sim.S.items()}
    pair = np.repeat(np.arange(n_pairs), battles)

    a_wins = np.zeros(n_pairs, dtype=np.int64)
    b_wins = np.zeros(n_pairs, dtype=np.int64)
    draws = np.zeros(n_pairs, dtype=np.int64)

    stuck = ~sim.S["has"][0] & ~sim.S["has"][1]   # neither can do damage
    np.add.at(draws, pair[stuck], 1)
    sim.keep(~stuck)
    pair = pair[~stuck]

    for _ in range(max_turns):
        if len(pair) == 0:
            break
        sim.turn()
        down0, down1 = sim.S["hp"][0] <= 0, sim.S["hp"][1] <= 0
        np.add.at(a_wins, pair[~down0 & down1], 1)
        np.add.at(b_wins, pair[down0 & ~down1], 1)
        np.add.at(draws, pair[down0 & down1], 1)
        alive = ~(down0 | down1)
        sim.keep(alive)
        pair = pair[alive]

    np.add.at(draws, pair, 1)  # hit the turn limit
    return a_wins, b_wins, draws


PROGRESS_FORMAT = "{desc}: {percentage:3.0f}%|{bar}| {postfix} [{elapsed}<{remaining}, {rate_fmt}]"


def run(con, battles, max_turns, seed, chunk_battles=1_000_000, progress=None):
    """Simulate every pairing and store the results in battle_results.

    `progress` is an optional progress-bar factory such as tqdm. The bar
    shows the exact number of battles simulated so far out of the total
    (e.g. "12,000,000 / 131,045,250 battles"), plus battles per second and
    time remaining. It advances after each chunk of about a million battles.
    """
    E, consts = load(con)
    ii, jj, a_wins, b_wins, draws = round_robin(E, consts, battles, max_turns, seed,
                                                chunk_battles, progress)

    cols = [r[0] for r in con.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = 'battle_results'"
    ).fetchall()]
    if cols and "entrant_a" not in cols:      # results from before abilities
        con.execute("DROP TABLE battle_results")
    con.execute("CREATE TABLE IF NOT EXISTS battle_results (rule VARCHAR, entrant_a BIGINT, "
                "entrant_b BIGINT, a_wins BIGINT, b_wins BIGINT, draws BIGINT)")
    con.execute("DELETE FROM battle_results")  # also clears old 'last4' results
    results = {"entrant_a": E["entrant_id"][ii], "entrant_b": E["entrant_id"][jj],
               "a_wins": a_wins, "b_wins": b_wins, "draws": draws}
    con.register("results_np", results)
    con.execute("INSERT INTO battle_results SELECT ?, * FROM results_np", [RULE])
    con.unregister("results_np")


def subset(E, mask):
    """The entrants where `mask` is True, with every per-entrant array cut to match."""
    return {k: v[mask] for k, v in E.items()}


def round_robin(E, consts, battles, max_turns, seed, chunk_battles=1_000_000, progress=None):
    """Battle every pair of entrants in E `battles` times.

    Returns (ii, jj, a_wins, b_wins, draws): pair p is entrant ii[p] vs
    jj[p], as row positions in E.
    """
    n = len(E["entrant_id"])
    ii, jj = np.triu_indices(n, k=1)
    rng = np.random.default_rng(seed)
    total = len(ii) * battles

    a_wins = np.zeros(len(ii), dtype=np.int64)
    b_wins, draws = a_wins.copy(), a_wins.copy()
    step = max(1, chunk_battles // battles)
    t0 = time.time()
    bar = None
    if progress:
        bar = progress(total=total, desc="battles simulated", unit=" battles",
                       unit_scale=True, smoothing=0.1, bar_format=PROGRESS_FORMAT)
        bar.set_postfix_str(f"0 / {total:,} battles", refresh=True)
    try:
        for start in range(0, len(ii), step):
            sl = slice(start, start + step)
            a_wins[sl], b_wins[sl], draws[sl] = simulate_chunk(
                rng, E, consts, ii[sl], jj[sl], battles, max_turns)
            if bar is not None:
                done = len(ii[sl]) * battles
                bar.set_postfix_str(f"{bar.n + done:,} / {total:,} battles", refresh=False)
                bar.update(done)
    finally:
        if bar is not None:
            bar.close()
    print(f"{n:,} entrants, {len(ii):,} pairings x {battles} battles "
          f"= {total:,} battles simulated in {time.time() - t0:.0f}s")
    return ii, jj, a_wins, b_wins, draws


LEADERBOARD_SQL = """
CREATE OR REPLACE TABLE entrant_leaderboard AS
WITH per_side AS (
    SELECT rule, entrant_a AS entrant_id, a_wins AS wins, b_wins AS losses, draws,
           a_wins > b_wins AS matchup_won FROM battle_results
    UNION ALL
    SELECT rule, entrant_b, b_wins, a_wins, draws, b_wins > a_wins FROM battle_results
),
totals AS (
    SELECT rule, entrant_id,
           sum(wins) AS wins, sum(losses) AS losses, sum(draws) AS draws,
           count(*) FILTER (WHERE matchup_won) AS opponents_beaten,
           count(*) AS opponents
    FROM per_side GROUP BY ALL
)
SELECT t.rule,
       rank() OVER (PARTITION BY t.rule ORDER BY t.wins DESC) AS rank,
       e.entrant_id, e.pokemon_id, e.name, e.ability, e.is_hidden,
       r.type1, r.type2, r.game, r.hp, r.atk, r.def, r.spa, r.spd, r.spe,
       t.wins, t.losses, t.draws,
       round(t.wins / (t.wins + t.losses + t.draws), 4) AS win_rate,
       t.opponents_beaten, t.opponents
FROM totals t
JOIN entrant e USING (entrant_id)
JOIN roster r USING (pokemon_id);

CREATE OR REPLACE TABLE leaderboard AS
WITH best AS (
    SELECT *, row_number() OVER (PARTITION BY rule, pokemon_id ORDER BY wins DESC, entrant_id) AS k,
           string_agg(ability || ' ' || win_rate, ', ' ORDER BY wins DESC)
               OVER (PARTITION BY rule, pokemon_id) AS all_abilities
    FROM entrant_leaderboard
)
SELECT rule,
       rank() OVER (PARTITION BY rule ORDER BY wins DESC) AS rank,
       name, ability AS best_ability, type1, type2, game,
       hp, atk, def, spa, spd, spe,
       wins, losses, draws, win_rate, opponents_beaten, opponents,
       all_abilities
FROM best WHERE k = 1;
"""


def write_leaderboards(con):
    """Rebuild the leaderboard tables and export two CSVs.

    Each CSV is written twice: as data/results/leaderboard_best4.csv (the
    latest run, always at the same path) and as a timestamped copy in
    data/results/history/ (e.g. leaderboard_best4_2026-11-28_1830.csv) so
    runs can be compared over time. All files from one call share a stamp.
    """
    con.execute(LEADERBOARD_SQL)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    HISTORY.mkdir(parents=True, exist_ok=True)
    paths = []
    for rule in [RULE]:
        exports = {
            f"leaderboard_{rule}":
                f"SELECT * EXCLUDE rule FROM leaderboard WHERE rule = '{rule}' "
                f"ORDER BY rank, name",
            f"leaderboard_{rule}_by_ability":
                f"SELECT * EXCLUDE (rule, entrant_id, pokemon_id) FROM entrant_leaderboard "
                f"WHERE rule = '{rule}' ORDER BY rank, name, ability",
        }
        for name, query in exports.items():
            latest = OUT / f"{name}.csv"
            dated = HISTORY / f"{name}_{stamp}.csv"
            con.execute(f"COPY ({query}) TO '{latest}' (HEADER)")
            shutil.copyfile(latest, dated)
            paths += [latest, dated]
    return paths


def entrant_index(E, name, ability=None):
    """Row of the entrant for a Pokémon name, optionally with a given ability."""
    rows = np.nonzero(E["name"] == name)[0]
    if len(rows) == 0:
        raise KeyError(f"no Pokémon called {name!r} in the roster")
    if ability is None:
        return int(rows[0])
    match = [r for r in rows if E["ability"][r] == ability]
    if not match:
        raise KeyError(f"{name} can't have {ability!r}; it has {list(E['ability'][rows])}")
    return int(match[0])


def duel(con, name_a, name_b, battles=200, max_turns=100, seed=0,
         ability_a=None, ability_b=None):
    """Battle two Pokémon and return (a_wins, b_wins, draws).

    Abilities default to each Pokémon's first listed ability.
    """
    E, consts = load(con)
    a = entrant_index(E, name_a, ability_a)
    b = entrant_index(E, name_b, ability_b)
    aw, bw, d = simulate_chunk(np.random.default_rng(seed), E, consts,
                               np.array([a]), np.array([b]), battles, max_turns)
    return int(aw[0]), int(bw[0]), int(d[0])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--battles", type=int, default=50, help="battles per pairing")
    ap.add_argument("--max-turns", type=int, default=100)
    ap.add_argument("--seed", type=int, default=50)
    args = ap.parse_args()

    con = duckdb.connect(str(DB))
    run(con, args.battles, args.max_turns, args.seed)
    for path in write_leaderboards(con):
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
