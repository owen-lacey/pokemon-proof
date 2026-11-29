"""Round-robin level-50 battle simulation: every entrant vs every other.

An entrant is one Pokémon with one of its abilities, so Azumarill enters
once with Huge Power, once with Thick Fat and once with Sap Sipper.

Each entrant knows its own 'best4' moveset: the four strongest damaging
moves it can learn, by any method, scored with its ability (see
write_movesets in src/build_roster.py).

Reads the tables built by src/build_roster.py and writes
  * table battle_results      (rule, entrant_a, entrant_b, a_wins, b_wins, draws)
  * table entrant_leaderboard (one row per entrant)
  * table leaderboard         (one row per Pokémon: its best ability)
  * data/results/leaderboard_best4.csv and leaderboard_best4_by_ability.csv
    (latest run), plus timestamped copies in data/results/history/

    .venv/bin/python src/simulate.py --battles 50

Battle rules (1 vs 1, no switching):
  * Each turn, each side picks the move with the highest expected damage
    against this opponent right now, taking both Pokémon's abilities, stat
    stages and statuses into account (so after Draco Meteor it may switch
    to another move). A side that is charging, recharging or mid-rampage
    keeps its move. Status moves are never used, so a Pokémon with no
    damaging move just stands there.
  * Turn order: move priority, then Speed (with stat changes), ties random.
  * Damage: the main-series formula at level 50 with stat stages, critical
    hits, the random 85-100% roll, same-type bonus, type effectiveness and
    the abilities in src/abilities.py, recalculated every turn.
  * Move effects: accuracy, multiple hits, drain and recoil, two-turn moves
    (charge, then hit), Hyper Beam-style recharge, raised crit ratios.
  * Stat changes from damaging moves (docs/mechanics/moves/stat-changing-moves.md):
    the user's once the hit lands (Draco Meteor, Close Combat, Flame Charge),
    the foe's once it lands and the foe survives (Icy Wind, Crunch's 20%).
    Serene Grace doubles the chance; Sheer Force removes the foe's drops and
    the user's raises; Shield Dust blocks the foe's; Clear Body, Contrary,
    Simple, Defiant, Competitive and Mirror Armor apply.
  * Foul Play uses the target's Attack and its stages, Body Press the
    user's Defence and its stages; Psyshock, Psystrike and Secret Sword hit
    Defence.
  * Status conditions (docs/mechanics/moves/status-conditions.md), from
    damaging moves' secondary effects and rampage moves only:
      - A secondary effect needs the hit to land and the target to survive.
        A Pokémon with a status can't get another; confusion can come on top.
      - Burn: physical damage halved, 1/16 max HP lost each turn.
      - Paralysis: Speed halved, 25% chance to lose each turn.
      - Poison: 1/8 max HP a turn. Bad poison: n/16, n rising by 1 a turn.
      - Sleep: 1-3 turns lost, then it wakes and moves.
      - Freeze: 20% chance to thaw each turn; a defrost move (Scald, Flare
        Blitz...) thaws the user.
      - Confusion: 2-5 turns, the last spent snapping out; each turn before
        that, a 1/3 chance to hit itself (40 power, typeless, physical).
      - Thrash, Petal Dance, Outrage, Raging Fury: 2-3 turns, then the user
        is confused. A missed or lost turn ends the rampage early, without
        confusion. They score 5/6 when choosing moves (move_info.turn_share).
      - Tri Attack (burn, paralysis or freeze) and Dire Claw (poison,
        paralysis or sleep) pick one of their statuses at random.
      - Type and ability immunities are in src/abilities.py.
  * Not modelled: held items, status moves, weather/terrain, PP, flinching,
    accuracy and evasion changes, Mold Breaker ignoring Clear Body or
    Contrary on a move's stat drop.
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
from abilities import ATK, DEF, SPA, SPD, SPE, FLAG, NONE, PAR, SLP, FRZ, BRN, PSN, TOX, CONFUSION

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
AILMENT = {"paralysis": PAR, "sleep": SLP, "freeze": FRZ, "burn": BRN,
           "poison": PSN, "bad-poison": TOX, "confusion": CONFUSION}
STAT = {name: i for i, name in enumerate(AB.STATS)}  # 'atk' -> ATK ...
MOVE_FLAG_COLUMNS = {  # FLAG name -> move_info column
    "contact": "is_contact", "punch": "is_punch", "bite": "is_bite",
    "pulse": "is_pulse", "sound": "is_sound", "slicing": "is_slicing",
    "wind": "is_wind", "ballistic": "is_ballistic", "secondary": "has_secondary",
    "defrost": "is_defrost",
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
def load(con, moves=f"SELECT entrant_id, slot, move_id FROM moveset WHERE rule = '{RULE}'"):
    """Entrant arrays for the simulator, plus constants (the type chart...).

    `moves` is SQL giving (entrant_id, slot, move_id) rows: the battle
    moveset by default. The moveset scorer in build_roster.py passes every
    move each entrant could pick instead.
    """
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
    E["stats"] = np.stack([E[s] for s in AB.STATS], axis=1)            # (n, 5), ATK..SPE
    E["alt_stats"] = np.stack([E["alt_" + s] for s in AB.STATS], axis=1)

    mv = con.execute(
        f"""SELECT m.entrant_id, m.slot, {MOVE_COLUMNS}
            FROM ({moves}) m JOIN move_info mi USING (move_id)"""
    ).df()
    i = np.searchsorted(E["entrant_id"], mv["entrant_id"].to_numpy())
    k = mv["slot"].to_numpy() - 1
    E.update(empty_moves(n, none, max(4, k.max() + 1)))  # the battle always has 4 slots
    set_moves(E, i, k, mv, tpos)

    E.update(AB.ability_arrays(E["ability"], tname, none + 1))
    consts = {"chart": chart, "NORMAL": tname["normal"], "FIGHTING": tname["fighting"],
              "FLYING": tname["flying"], "GHOST": tname["ghost"], "WATER": tname["water"],
              "tpos": tpos, "tname": tname, "n_types": none + 1,
              "type_status_immune": AB.type_status_immunity(tname, none + 1)}
    return E, consts


# move_info columns that set_moves() reads
MOVE_COLUMNS = ", ".join(
    ["mi.move_id", "mi.power", "mi.accuracy", "mi.priority", "mi.damage_class", "mi.type_id",
     "mi.kind", "mi.min_hits", "mi.max_hits", "mi.hit_mult", "mi.escalating_hits", "mi.drain",
     "mi.crit_stage", "mi.always_crit", "mi.turn_share", "mi.ailments", "mi.ailment_chance",
     "mi.rampage", "mi.stat_target",
     "coalesce(mi.stat_changes, [0, 0, 0, 0, 0]) AS stat_changes", "mi.stat_chance",
     "mi.attack_stat", "mi.attack_stat_of_target", "mi.defense_stat"]
    + [f"mi.{c}" for c in MOVE_FLAG_COLUMNS.values()])


def empty_moves(n, none, width=4):
    """Move arrays for n entrants with `width` empty slots (kind 0, never used)."""
    shape = (n, width)
    return {
        "mv_id": np.zeros(shape, dtype=np.int64),
        "mv_power": np.zeros(shape, dtype=np.int64), "mv_acc": np.zeros(shape, dtype=np.int64),
        "mv_prio": np.zeros(shape, dtype=np.int64), "mv_phys": np.zeros(shape, dtype=bool),
        "mv_type": np.full(shape, none), "mv_kind": np.zeros(shape, dtype=np.int64),
        "mv_min_hits": np.ones(shape, dtype=np.int64), "mv_max_hits": np.ones(shape, dtype=np.int64),
        "mv_hit_mult": np.ones(shape), "mv_esc": np.zeros(shape, dtype=bool),
        "mv_drain": np.zeros(shape, dtype=np.int64), "mv_crit_stage": np.zeros(shape, dtype=np.int64),
        "mv_always_crit": np.zeros(shape, dtype=bool), "mv_turn_share": np.zeros(shape),
        "mv_ailment": np.zeros(shape, dtype=np.int64), "mv_ailment_p": np.zeros(shape),
        "mv_rampage": np.zeros(shape, dtype=bool),
        "mv_stat_delta": np.zeros(shape + (5,), dtype=np.int64),     # stages, ATK..SPE
        "mv_stat_foe": np.zeros(shape, dtype=bool), "mv_stat_p": np.zeros(shape),
        "mv_atk_stat": np.full(shape, ATK), "mv_atk_foe": np.zeros(shape, dtype=bool),
        "mv_def_stat": np.full(shape, DEF),
        "mv_flag": np.zeros(shape + (len(AB.FLAGS),), dtype=bool),
    }


def set_moves(E, i, k, mv, tpos):
    """Fill move slot k[j] of entrant row i[j] from row j of `mv` (MOVE_COLUMNS)."""
    for key, col in [("mv_id", "move_id"), ("mv_power", "power"), ("mv_acc", "accuracy"),
                     ("mv_prio", "priority"), ("mv_min_hits", "min_hits"),
                     ("mv_max_hits", "max_hits"), ("mv_hit_mult", "hit_mult"),
                     ("mv_esc", "escalating_hits"), ("mv_drain", "drain"),
                     ("mv_crit_stage", "crit_stage"), ("mv_always_crit", "always_crit"),
                     ("mv_turn_share", "turn_share"), ("mv_rampage", "rampage")]:
        E[key][i, k] = mv[col].to_numpy()
    E["mv_kind"][i, k] = mv["kind"].map(KIND).to_numpy()
    E["mv_phys"][i, k] = (mv["damage_class"] == "physical").to_numpy()
    E["mv_type"][i, k] = mv["type_id"].map(tpos).to_numpy()
    E["mv_ailment"][i, k] = mv["ailments"].map(lambda xs: AB.status_bits(AILMENT[x] for x in xs))
    E["mv_stat_delta"][i, k] = np.stack(mv["stat_changes"].to_list()).reshape(-1, 5)
    E["mv_stat_foe"][i, k] = (mv["stat_target"] == "foe").to_numpy()
    E["mv_stat_p"][i, k] = mv["stat_chance"].to_numpy() / 100
    E["mv_atk_stat"][i, k] = mv["attack_stat"].map(STAT).to_numpy()
    E["mv_atk_foe"][i, k] = mv["attack_stat_of_target"].to_numpy()
    E["mv_def_stat"][i, k] = mv["defense_stat"].map(STAT).to_numpy()
    E["mv_ailment_p"][i, k] = mv["ailment_chance"].to_numpy() / 100
    for flag, col in MOVE_FLAG_COLUMNS.items():
        E["mv_flag"][i, k, FLAG[flag]] = mv[col].to_numpy()
    E["mv_flag"][i, k, FLAG["recoil"]] = (mv["drain"] < 0).to_numpy()


# ----------------------------------------------------------------------
# One batch of battles. State arrays have shape (2, n): side 0 and side 1.
# ----------------------------------------------------------------------
def roll_hits(rng, mn, mx):
    """Number of hits. 2-5 hit moves: 2 (35%), 3 (35%), 4 (15%), 5 (15%)."""
    u = rng.random(len(mn))
    two_to_five = np.select([u < 0.35, u < 0.70, u < 0.85], [2, 3, 4], 5)
    return np.where((mn == 2) & (mx == 5), two_to_five, mx)


def pick_status(rng, statuses):
    """One status code per bitmask, uniformly among the codes it holds."""
    bits = (statuses[:, None] >> np.arange(CONFUSION + 1)) & 1
    r = rng.integers(0, np.maximum(bits.sum(axis=1), 1))
    return (np.cumsum(bits, axis=1) > r[:, None]).argmax(axis=1)


def move_type(E, C, p, slot):
    """The type a move hits as after the user's ability, and whether it gets the x1.2 for it."""
    mtype = E["mv_type"][p, slot]
    to_ate = (E["ate_type"][p] >= 0) & (mtype == C["NORMAL"])
    mtype = np.where(to_ate, E["ate_type"][p], mtype)
    mtype = np.where(E["normalize"][p], C["NORMAL"], mtype)
    sound = E["mv_flag"][p, slot, FLAG["sound"]]
    mtype = np.where(E["liquid_voice"][p] & sound, C["WATER"], mtype)
    return mtype, to_ate | E["normalize"][p]


def attack_terms(E, C, pa, slot):
    """What the attacker's own ability does to move `slot`, before the foe,
    HP or turn order come in. Battles.terms builds on it, and build_roster
    scores moves with it, so movesets are picked by the battle's own rules."""
    phys = E["mv_phys"][pa, slot]
    flags = E["mv_flag"][pa, slot].copy()  # (m, n_flags)
    flags[:, FLAG["contact"]] &= ~E["long_reach"][pa]
    has_flag = lambda code: flags[np.arange(len(pa)), code]
    mtype, ate_boost = move_type(E, C, pa, slot)

    listed = E["mv_power"][pa, slot]
    power = listed * np.where(ate_boost, 1.2, 1.0)
    power *= np.where(E["technician"][pa] & (listed <= 60), 1.5, 1.0)
    power *= np.where(E["type_power_type"][pa] == mtype, E["type_power_mult"][pa], 1.0)
    power *= np.where(has_flag(E["flag_power_flag"][pa]), E["flag_power_mult"][pa], 1.0)

    own_type = (mtype == E["t1"][pa]) | (mtype == E["t2"][pa]) | E["stab_all"][pa]

    acc = E["mv_acc"][pa, slot]
    p_hit = acc / 100 * E["acc_mult"][pa] * np.where(phys, E["phys_acc_mult"][pa], 1.0)
    p_hit = np.where((acc > 100) | E["no_guard"][pa], 1.0, np.minimum(p_hit, 1.0))

    cstage = np.minimum(E["mv_crit_stage"][pa, slot] + E["super_luck"][pa], 3)
    cstage = np.where(E["mv_always_crit"][pa, slot], 3, cstage)

    mn, mx = E["mv_min_hits"][pa, slot], E["mv_max_hits"][pa, slot]
    link = E["skill_link"][pa] & (mx == 5)
    kind = E["mv_kind"][pa, slot]
    # Truant loafs on the recharge turn anyway, so recharge moves cost it nothing.
    turn_share = np.where(E["truant"][pa] & (kind == RECHARGE), 1.0, E["mv_turn_share"][pa, slot])
    return {
        "phys": phys, "flags": flags, "mtype": mtype, "power": power,
        "stab": np.where(own_type, E["stab_mult"][pa], 1.0),
        "p_hit": p_hit, "crit_p": CRIT_P[cstage],
        "crit_mult": np.where(E["sniper"][pa], 2.25, 1.5),
        "min_hits": np.where(link, 5, mn), "max_hits": mx,
        "hit_mean": np.where(link, 5.0, E["mv_hit_mult"][pa, slot]),
        "kind": kind, "turn_share": turn_share,
        # Foul Play: the target's Attack; Body Press: the user's Defence;
        # Psyshock: hits Defence.
        "atk_stat": E["mv_atk_stat"][pa, slot], "atk_foe": E["mv_atk_foe"][pa, slot],
        "def_stat": E["mv_def_stat"][pa, slot],
    }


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
            "status": np.full((2, n), NONE, dtype=np.int64),   # NONE, PAR, ... TOX
            "sleep": np.zeros((2, n), dtype=np.int64),         # sleep counter
            "toxic": np.zeros((2, n), dtype=np.int64),         # bad poison: n in n/16
            "confused": np.zeros((2, n), dtype=np.int64),      # confusion counter
            "rampage": np.zeros((2, n), dtype=np.int64),       # rampage turns left
            # Move choice: redone when stages or statuses differ from the last look.
            "stale": np.ones((2, n), dtype=bool),
            "st_seen": np.zeros((5, 2, n), dtype=np.int64),
            "status_seen": np.full((2, n), NONE, dtype=np.int64),
        }

    # -- helpers -------------------------------------------------------
    def keep(self, mask):
        self.S = {k: v[..., mask] for k, v in self.S.items()}

    def stat(self, s, cols, which):
        """Level-50 stat `which` (ATK..SPE, scalar or per battle), before stages."""
        E, S = self.E, self.S
        p = S["prof"][s, cols]
        use_alt = E["stance_change"][p] | (
            E["schooling"][p] & (S["hp"][s, cols] * 4 > S["maxhp"][s, cols]))
        return np.where(use_alt, E["alt_stats"][p, which], E["stats"][p, which])

    def priority(self, s, cols):
        E, S = self.E, self.S
        p, slot = S["prof"][s, cols], S["slot"][s, cols]
        mtype, _ = move_type(E, self.C, p, slot)
        prio = E["mv_prio"][p, slot].copy()
        prio += E["gale_wings"][p] & (mtype == self.C["FLYING"]) & (S["hp"][s, cols] == S["maxhp"][s, cols])
        prio += 3 * (E["triage"][p] & (E["mv_drain"][p, slot] > 0))
        return np.where(S["has"][s, cols], prio, 0)

    def speed(self, s, cols):
        E, S = self.E, self.S
        status = S["status"][s, cols]
        quick_feet = (E["status_boost"][S["prof"][s, cols]] == SPE) & (status != NONE)
        mult = np.where(quick_feet, 1.5, np.where(status == PAR, 0.5, 1.0))
        return self.stat(s, cols, SPE) * stage_mult(S["st"][SPE, s, cols]) * mult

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
        at = attack_terms(E, C, pa, slot)
        phys, flags, mtype = at["phys"], at["flags"], at["mtype"]
        rows = np.arange(m)
        has_flag = lambda code: flags[rows, code]

        hp_a, max_a = S["hp"][s, cols], S["maxhp"][s, cols]
        power = at["power"] * np.where((E["pinch_type"][pa] == mtype) & (hp_a * 3 <= max_a), 1.5, 1.0)
        if moving_second is not None:
            power *= np.where(E["analytic"][pa] & moving_second, 1.3, 1.0)
        power = np.floor(power)

        a_stat, d_stat = at["atk_stat"], at["def_stat"]
        a_side = np.where(at["atk_foe"], o, s)        # Foul Play: the target's Attack
        a_raw = self.stat(a_side, cols, a_stat).astype(float)
        d_raw = self.stat(o, cols, d_stat).astype(float)
        # The user's Attack boosts and cuts apply to whichever Attack the move uses.
        a_raw *= np.where(a_stat == ATK, E["atk_mult"][pa], 1.0)
        a_raw *= np.where(E["defeatist"][pa] & (hp_a * 2 <= max_a) & (a_stat != DEF), 0.5, 1.0)
        st_a, st_d = S["status"][s, cols], S["status"][o, cols]
        boost_a, boost_d = E["status_boost"][pa], E["status_boost"][pd]
        a_raw *= np.where((a_stat == ATK) & (st_a != NONE) & (boost_a == ATK), 1.5, 1.0)      # Guts
        d_raw *= np.where(dab & (d_stat == DEF) & (st_d != NONE) & (boost_d == DEF), 1.5, 1.0)  # Marvel Scale
        a_stage = S["st"][a_stat, a_side, cols]
        d_stage = S["st"][d_stat, o, cols]
        # Unaware ignores the other Pokémon's stages, never its own (Foul Play into Unaware).
        a_stage = np.where(E["unaware"][pd] & dab & ~at["atk_foe"], 0, a_stage)
        d_stage = np.where(E["unaware"][pa], 0, d_stage)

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
        mult *= np.where(phys & (st_a == BRN) & (boost_a != ATK), 0.5, 1.0)          # burn

        return {
            **at,
            "pa": pa, "pd": pd, "dab": dab,
            "contact": flags[:, FLAG["contact"]],
            "power": power, "eff": eff_total, "mult": mult,
            "A": a_raw * stage_mult(a_stage), "D": d_raw * stage_mult(d_stage),
            "A_crit": a_raw * stage_mult(np.maximum(a_stage, 0)),
            "D_crit": d_raw * stage_mult(np.minimum(d_stage, 0)),
            "p_hit": np.where(E["no_guard"][pd], 1.0, at["p_hit"]),
            "crit_p": np.where(dab & E["crit_immune"][pd], 0.0, at["crit_p"]),
            "esc": E["mv_esc"][pa, slot], "drain": E["mv_drain"][pa, slot],
        }

    def expected(self, s, o, cols, slot):
        """Expected damage per turn of `slot` (used to choose a move)."""
        t = self.terms(s, o, cols, slot)
        normal = base_damage(t["power"], t["A"], t["D"])
        crit = base_damage(t["power"], t["A_crit"], t["D_crit"]) * t["crit_mult"]
        per_hit = ((1 - t["crit_p"]) * normal + t["crit_p"] * crit) * 0.925 * t["stab"] * t["eff"] * t["mult"]
        return per_hit * t["hit_mean"] * t["p_hit"] * t["turn_share"] * (t["kind"] > 0)

    def choose_moves(self):
        """Each side picks its move with the highest expected damage now.

        Runs every turn, so after Draco Meteor a Pokémon can switch to a
        better move. Only battles whose stat stages or statuses changed
        since the last choice are redone (the rest would pick the same
        move). A side that is charging, recharging or mid-rampage keeps its
        move until it is free.
        """
        S = self.S
        changed = (S["st"] != S["st_seen"]).any(axis=(0, 1)) | (S["status"] != S["status_seen"]).any(axis=0)
        S["stale"] |= changed
        S["st_seen"][...] = S["st"]
        S["status_seen"][...] = S["status"]
        for s in (0, 1):
            locked = S["charging"][s] | S["recharging"][s] | (S["rampage"][s] > 0)
            cols = np.flatnonzero(S["stale"][s] & ~locked)
            S["stale"][s, cols] = False
            side = np.full(len(cols), s)
            exp = np.stack([self.expected(side, 1 - side, cols, np.full(len(cols), k))
                            for k in range(4)])
            S["slot"][s, cols] = exp.argmax(axis=0)
            S["has"][s, cols] = exp.max(axis=0) > 0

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
            foe_def = self.stat(side_o, cols, DEF) * stage_mult(S["st"][DEF, o])
            foe_spd = self.stat(side_o, cols, SPD) * stage_mult(S["st"][SPD, o])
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

        idx = np.flatnonzero(can)
        can[idx] = self.can_move(s[idx], cols[idx], pa[idx], slot[idx])
        lost = S["has"][s, cols] & ~can          # a lost turn ends a rampage
        S["rampage"][s[lost], cols[lost]] = 0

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
        self.apply_secondary(o, cols, t, slot, alive)
        self.apply_stat_changes(s, o, cols, t, slot, landed, alive)
        self.rampage_step(s, cols, E["mv_rampage"][t["pa"], slot], landed)
        anger = alive & crit & E["anger_point"][pd]
        S["st"][ATK, o[anger], cols[anger]] = 6
        slow = alive & (E["cotton_down"][pd] | (contact & E["gooey"][pd]))
        self.change_stage(s[slow], cols[slow], SPE, -1, True)

        rest = landed & (t["kind"] == RECHARGE) & ~fainted
        S["recharging"][s[rest], cols[rest]] = True

    # -- status conditions ---------------------------------------------
    def can_move(self, s, cols, pa, slot):
        """Sleep, freeze, confusion, then paralysis: which movers act this turn."""
        E, S, rng = self.E, self.S, self.rng
        m = len(cols)
        status = S["status"][s, cols]
        asleep = status == SLP
        S["sleep"][s, cols] -= np.where(asleep, 1 + E["early_bird"][pa], 0)
        woke = asleep & (S["sleep"][s, cols] <= 0)
        frozen = status == FRZ
        thaw = frozen & ((rng.random(m) < 0.2) | E["mv_flag"][pa, slot, FLAG["defrost"]])
        S["status"][s[woke | thaw], cols[woke | thaw]] = NONE
        can = ~(asleep & ~woke) & ~(frozen & ~thaw)

        conf = can & (S["confused"][s, cols] > 0)
        S["confused"][s[conf], cols[conf]] -= 1                 # at 0 it snaps out and moves
        self_hit = conf & (S["confused"][s, cols] > 0) & (rng.random(m) < 1 / 3)
        self.hurt_self(s[self_hit], cols[self_hit])
        para = (status == PAR) & (rng.random(m) < 0.25)
        return can & ~self_hit & ~para

    def hurt_self(self, s, cols):
        """Confusion: a 40-power typeless physical hit on itself."""
        E, S = self.E, self.S
        p = S["prof"][s, cols]
        A = self.stat(s, cols, ATK) * E["atk_mult"][p] * stage_mult(S["st"][ATK, s, cols])
        D = self.stat(s, cols, DEF) * stage_mult(S["st"][DEF, s, cols])
        roll = self.rng.integers(85, 101, len(cols))
        S["hp"][s, cols] -= np.floor(base_damage(40, A, D) * roll / 100).astype(np.int64)

    def inflict(self, side, cols, code, dab):
        """Give status `code` (or CONFUSION) where the Pokémon can get it.

        `dab` is False where the attacker's Mold Breaker ignores immunity abilities.
        """
        E, S, C, rng = self.E, self.S, self.C, self.rng
        p = S["prof"][side, cols]
        immune = (C["type_status_immune"][E["t1"][p]] | C["type_status_immune"][E["t2"][p]]
                  | np.where(dab, E["status_immune"][p], 0))
        free = ((immune >> code) & 1) == 0
        conf = free & (code == CONFUSION) & (S["confused"][side, cols] == 0)
        S["confused"][side[conf], cols[conf]] = rng.integers(2, 6, conf.sum())
        new = free & (code != CONFUSION) & (S["status"][side, cols] == NONE)
        side, cols, code = side[new], cols[new], code[new]
        S["status"][side, cols] = code
        S["sleep"][side, cols] = rng.integers(2, 5, len(cols))  # 1-3 turns lost
        S["toxic"][side, cols] = 0

    def apply_secondary(self, o, cols, t, slot, hit):
        """The attacker's move may give the target a status or confusion,
        picked at random when the move has several (Tri Attack)."""
        E = self.E
        pa, pd, dab = t["pa"], t["pd"], t["dab"]
        statuses = E["mv_ailment"][pa, slot]                 # bitmask of status codes
        chance = E["mv_ailment_p"][pa, slot] * np.where(E["serene_grace"][pa], 2, 1)
        blocked = E["sheer_force"][pa] | (dab & E["shield_dust"][pd])
        go = hit & (statuses != 0) & ~blocked & (self.rng.random(len(cols)) < chance)
        self.inflict(o[go], cols[go], pick_status(self.rng, statuses[go]), dab[go])

    def apply_stat_changes(self, s, o, cols, t, slot, landed, alive):
        """The move's stat changes: the user's once it lands (Draco Meteor),
        the foe's once it lands and the foe survives (Icy Wind). Sheer Force
        stops the foe's and the user's raises; Shield Dust stops the foe's."""
        E = self.E
        pa, pd, dab = t["pa"], t["pd"], t["dab"]
        delta = E["mv_stat_delta"][pa, slot]                   # (m, 5)
        on_foe = E["mv_stat_foe"][pa, slot]
        secondary = on_foe | (delta > 0).any(axis=1)
        blocked = (E["sheer_force"][pa] & secondary) | (on_foe & dab & E["shield_dust"][pd])
        chance = E["mv_stat_p"][pa, slot] * np.where(E["serene_grace"][pa], 2, 1)
        go = np.where(on_foe, alive, landed) & ~blocked & (self.rng.random(len(cols)) < chance)
        for foe in (False, True):
            target = o if foe else s
            for stat in range(5):
                sel = go & (on_foe == foe) & (delta[:, stat] != 0)
                self.change_stage(target[sel], cols[sel], stat, delta[sel, stat], foe)

    def rampage_step(self, s, cols, rampage, landed):
        """Rampage moves: 2-3 turns, then confusion; a miss ends it without."""
        S = self.S
        start = rampage & (S["rampage"][s, cols] == 0)
        S["rampage"][s[start], cols[start]] = self.rng.integers(2, 4, start.sum())
        S["rampage"][s[rampage & ~landed], cols[rampage & ~landed]] = 0
        hit = rampage & landed
        S["rampage"][s[hit], cols[hit]] -= 1
        done = hit & (S["rampage"][s, cols] == 0)
        self.inflict(s[done], cols[done], np.full(done.sum(), CONFUSION), np.ones(done.sum(), dtype=bool))

    def end_of_turn(self, cols):
        """Shed Skin, then burn and poison damage (Poison Heal heals instead)."""
        E, S = self.E, self.S
        for s in (0, 1):
            p = S["prof"][s, cols]
            shed = E["shed_skin"][p] & (self.rng.random(len(cols)) < 0.3)
            S["status"][s, cols] = np.where(shed, NONE, S["status"][s, cols])
            status, maxhp = S["status"][s, cols], S["maxhp"][s, cols]
            S["toxic"][s, cols] += status == TOX
            sixteenth, eighth = np.maximum(1, maxhp // 16), np.maximum(1, maxhp // 8)
            loss = np.select([status == BRN, status == PSN, status == TOX],
                             [sixteenth, eighth, sixteenth * np.minimum(S["toxic"][s, cols], 15)], 0)
            loss = np.where(E["magic_guard"][p], 0, loss)
            loss = np.where(E["poison_heal"][p] & ((status == PSN) | (status == TOX)), -eighth, loss)
            S["hp"][s, cols] = np.minimum(maxhp, S["hp"][s, cols] - loss)

    def turn(self):
        E, S, rng = self.E, self.S, self.rng
        n = S["hp"].shape[1]
        cols = np.arange(n)
        zero, one = np.zeros(n, dtype=np.int64), np.ones(n, dtype=np.int64)
        self.choose_moves()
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
        self.end_of_turn(cols[alive])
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
