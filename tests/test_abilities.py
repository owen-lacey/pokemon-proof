"""Tests for the battle simulator's ability rules, using real Pokémon.

Builds a fresh database from data/raw in a temporary folder (about 10 s),
so it never touches data/pokemon.duckdb.

    .venv/bin/python -m pytest tests
"""
import sys
from pathlib import Path

import duckdb
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import build_roster  # noqa: E402
import load_raw  # noqa: E402
import simulate as sim  # noqa: E402
from abilities import ATK, SPA, SPE  # noqa: E402


@pytest.fixture(scope="session")
def con(tmp_path_factory):
    c = duckdb.connect(str(tmp_path_factory.mktemp("db") / "test.duckdb"))
    load_raw.load_all(c)
    build_roster.build(c)
    return c


@pytest.fixture(scope="session")
def best4(con):
    return sim.load(con)


def setup(data, a, b, n=1, seed=0, enter=True):
    """Battles between (name, ability) a on side 0 and b on side 1."""
    E, C = data
    ia, ib = sim.entrant_index(E, *a), sim.entrant_index(E, *b)
    battles = sim.Battles(E, C, np.full(n, ia), np.full(n, ib), np.random.default_rng(seed))
    if enter:
        battles.enter()
    battles.choose_moves()
    return battles


def terms(battles, side, slot):
    one = lambda v: np.array([v])
    return battles.terms(one(side), one(1 - side), one(0), one(slot))


def find_slot(data, name, ability, pred):
    """First move slot of an entrant whose properties satisfy pred(E, i, k)."""
    E, C = data
    i = sim.entrant_index(E, name, ability)
    for k in range(4):
        if E["mv_kind"][i, k] > 0 and pred(E, C, i, k):
            return k
    raise AssertionError(f"{name} has no move matching the test's condition")


def of_type(type_name):
    def pred(E, C, i, k):
        return E["mv_type"][i, k] == _TYPES[type_name]
    return pred


_TYPES = {}  # type name -> type-chart column, filled by the fixture below


@pytest.fixture(scope="session", autouse=True)
def _type_names(con):
    _TYPES.update({n: i for i, (n,) in enumerate(
        con.execute("SELECT identifier FROM types ORDER BY id").fetchall())})


# ----------------------------------------------------------------------
# Basics
# ----------------------------------------------------------------------
def test_stage_multipliers():
    assert list(sim.stage_mult(np.array([-6, -2, -1, 0, 1, 2, 6]))) == pytest.approx(
        [2 / 8, 2 / 4, 2 / 3, 1, 1.5, 2, 4])


# ----------------------------------------------------------------------
# Attacking abilities
# ----------------------------------------------------------------------
def test_huge_power_doubles_attack(best4):
    k = find_slot(best4, "azumarill", "huge-power", lambda E, C, i, k: E["mv_phys"][i, k])
    huge = terms(setup(best4, ("azumarill", "huge-power"), ("snorlax", "immunity")), 0, k)
    fat = terms(setup(best4, ("azumarill", "thick-fat"), ("snorlax", "immunity")), 0, k)
    assert huge["A"][0] == pytest.approx(2 * fat["A"][0])


def test_technician_boosts_weak_moves(best4):
    k = find_slot(best4, "scizor", "technician", lambda E, C, i, k: E["mv_power"][i, k] <= 60)
    tech = terms(setup(best4, ("scizor", "technician"), ("snorlax", "immunity")), 0, k)
    plain = terms(setup(best4, ("scizor", "light-metal"), ("snorlax", "immunity")), 0, k)
    assert tech["power"][0] == np.floor(plain["power"][0] * 1.5)


def test_adaptability_same_type_bonus(best4):
    k = find_slot(best4, "porygon-z", "adaptability", of_type("normal"))
    ada = terms(setup(best4, ("porygon-z", "adaptability"), ("snorlax", "immunity")), 0, k)
    dl = terms(setup(best4, ("porygon-z", "download"), ("snorlax", "immunity")), 0, k)
    assert ada["stab"][0] == 2.0 and dl["stab"][0] == 1.5


def test_scrappy_hits_ghosts(best4):
    k = find_slot(best4, "kangaskhan", "scrappy", of_type("normal"))
    scrappy = terms(setup(best4, ("kangaskhan", "scrappy"), ("gengar", None)), 0, k)
    plain = terms(setup(best4, ("kangaskhan", "early-bird"), ("gengar", None)), 0, k)
    assert scrappy["eff"][0] == 1.0 and plain["eff"][0] == 0.0


def test_pixilate_turns_normal_moves_fairy(best4):
    k = find_slot(best4, "sylveon", "pixilate", of_type("normal"))
    t = terms(setup(best4, ("sylveon", "pixilate"), ("snorlax", "immunity")), 0, k)
    E, _ = best4
    listed = E["mv_power"][sim.entrant_index(E, "sylveon", "pixilate"), k]
    assert t["mtype"][0] == _TYPES["fairy"]
    assert t["stab"][0] == 1.5                       # Sylveon is Fairy type
    assert t["power"][0] == np.floor(listed * 1.2)


def test_no_guard_never_misses(best4):
    k = find_slot(best4, "machamp", "no-guard", lambda E, C, i, k: E["mv_acc"][i, k] < 100)
    ng = terms(setup(best4, ("machamp", "no-guard"), ("snorlax", "immunity")), 0, k)
    guts = terms(setup(best4, ("machamp", "guts"), ("snorlax", "immunity")), 0, k)
    assert ng["p_hit"][0] == 1.0 and guts["p_hit"][0] < 1.0


def test_mold_breaker_ignores_levitate(best4):
    k = find_slot(best4, "excadrill", "mold-breaker", of_type("ground"))
    mb = terms(setup(best4, ("excadrill", "mold-breaker"), ("bronzong", "levitate")), 0, k)
    plain = terms(setup(best4, ("excadrill", "sand-rush"), ("bronzong", "levitate")), 0, k)
    assert mb["eff"][0] > 0 and plain["eff"][0] == 0


# ----------------------------------------------------------------------
# Defending abilities
# ----------------------------------------------------------------------
def test_levitate_blocks_ground(best4):
    k = find_slot(best4, "garchomp", "sand-veil", of_type("ground"))
    lev = terms(setup(best4, ("garchomp", "sand-veil"), ("bronzong", "levitate")), 0, k)
    heat = terms(setup(best4, ("garchomp", "sand-veil"), ("bronzong", "heatproof")), 0, k)
    assert lev["eff"][0] == 0 and heat["eff"][0] == 2.0


def test_wonder_guard_only_super_effective(best4):
    water = find_slot(best4, "blastoise", "torrent", of_type("water"))
    fire = find_slot(best4, "charizard", "blaze", of_type("fire"))
    blocked = terms(setup(best4, ("blastoise", "torrent"), ("shedinja", None)), 0, water)
    burned = terms(setup(best4, ("charizard", "blaze"), ("shedinja", None)), 0, fire)
    assert blocked["eff"][0] == 0 and burned["eff"][0] == 2.0


def test_thick_fat_halves_fire(best4):
    k = find_slot(best4, "charizard", "blaze", of_type("fire"))
    fat = terms(setup(best4, ("charizard", "blaze"), ("snorlax", "thick-fat")), 0, k)
    plain = terms(setup(best4, ("charizard", "blaze"), ("snorlax", "immunity")), 0, k)
    assert fat["mult"][0] == 0.5 and plain["mult"][0] == 1.0


def test_multiscale_only_at_full_hp(best4):
    b = setup(best4, ("garchomp", "sand-veil"), ("dragonite", "multiscale"))
    k = b.S["slot"][0, 0]
    assert terms(b, 0, k)["mult"][0] == 0.5
    b.S["hp"][1, 0] -= 1
    assert terms(b, 0, k)["mult"][0] == 1.0


def test_sturdy_survives_a_knockout_hit(best4):
    n = 3000
    sturdy = setup(best4, ("blastoise", "torrent"), ("sudowoodo", "sturdy"), n=n, seed=1)
    head = setup(best4, ("blastoise", "torrent"), ("sudowoodo", "rock-head"), n=n, seed=1)
    for b in (sturdy, head):
        b.act(np.zeros(n, dtype=int), np.ones(n, dtype=int), np.arange(n), np.zeros(n, dtype=bool))
    assert (head.S["hp"][1] == 0).sum() > n * 0.3     # Hydro Pump usually knocks it out
    assert (sturdy.S["hp"][1] >= 1).all()             # ...but never through Sturdy


def test_disguise_absorbs_first_hit(best4):
    n = 500
    b = setup(best4, ("garchomp", "sand-veil"), ("mimikyu-disguised", "disguise"), n=n)
    maxhp = b.S["maxhp"][1, 0]
    b.act(np.zeros(n, dtype=int), np.ones(n, dtype=int), np.arange(n), np.zeros(n, dtype=bool))
    hit = ~b.S["disguise"][1]
    assert hit.any()
    assert (b.S["hp"][1][hit] == maxhp - maxhp // 8).all()
    assert (b.S["hp"][1][~hit] == maxhp).all()


def test_rough_skin_hurts_contact_attackers(best4):
    n = 500
    b = setup(best4, ("gyarados", "moxie"), ("garchomp", "rough-skin"), n=n, enter=False)
    E, _ = best4
    gy = sim.entrant_index(E, "gyarados", "moxie")
    assert E["mv_flag"][gy, b.S["slot"][0, 0], sim.FLAG["contact"]]
    maxhp = b.S["maxhp"][0, 0]
    before = b.S["hp"][1].copy()
    b.act(np.zeros(n, dtype=int), np.ones(n, dtype=int), np.arange(n), np.zeros(n, dtype=bool))
    landed = b.S["hp"][1] < before
    assert (b.S["hp"][0][landed] == maxhp - maxhp // 8).all()
    assert (b.S["hp"][0][~landed] == maxhp).all()


# ----------------------------------------------------------------------
# Turn order and stat changes
# ----------------------------------------------------------------------
def test_truant_attacks_every_other_turn(best4):
    n = 300
    b = setup(best4, ("slaking", "truant"), ("blissey", "natural-cure"), n=n)
    cols = np.arange(n)
    for turn in range(1, 7):
        before = b.S["hp"][1].copy()
        b.act(np.zeros(n, dtype=int), np.ones(n, dtype=int), cols, np.zeros(n, dtype=bool))
        lost = before - b.S["hp"][1]
        if turn % 2 == 0:
            assert (lost == 0).all(), f"Slaking attacked on turn {turn}"
        else:
            assert (lost > 0).any()
        b.S["hp"][1] = b.S["maxhp"][1]              # keep Blissey standing


@pytest.mark.parametrize("target, expected", [
    (("garchomp", "sand-veil"), -1),
    (("metagross", "clear-body"), 0),
    (("kangaskhan", "inner-focus"), 0),
    (("kingambit", "defiant"), 1),                   # -1, then +2
    (("bibarel", "simple"), -2),
    (("malamar", "contrary"), 1),
])
def test_intimidate(best4, target, expected):
    b = setup(best4, ("gyarados", "intimidate"), target)
    assert b.S["st"][ATK, 1, 0] == expected


def test_download_raises_attack_or_sp_atk(best4):
    # Blissey: Defense 30 << Sp. Def 155, so Download raises Attack
    b = setup(best4, ("porygon-z", "download"), ("blissey", "natural-cure"))
    assert b.S["st"][ATK, 0, 0] == 1 and b.S["st"][SPA, 0, 0] == 0


def test_speed_boost_each_turn(best4):
    b = setup(best4, ("ninjask", "speed-boost"), ("blissey", "natural-cure"), n=50)
    b.turn()
    alive = b.S["hp"][0] > 0
    assert (b.S["st"][SPE, 0][alive] == 1).all()


# ----------------------------------------------------------------------
# Copying and form changes
# ----------------------------------------------------------------------
def test_imposter_copies_everything_but_hp(best4):
    E, _ = best4
    b = setup(best4, ("ditto", "imposter"), ("garchomp", "sand-veil"))
    assert b.S["prof"][0, 0] == sim.entrant_index(E, "garchomp", "sand-veil")
    assert b.S["hp"][0, 0] == E["hp"][sim.entrant_index(E, "ditto", "imposter")]
    assert b.S["has"][0, 0] and b.S["slot"][0, 0] == b.S["slot"][1, 0]


def test_stance_change_uses_blade_forme(best4):
    b = setup(best4, ("aegislash-shield", "stance-change"), ("snorlax", "immunity"))
    assert b.stat(np.array([0]), np.array([0]), "atk")[0] == 160


def test_schooling_depends_on_hp(best4):
    E, _ = best4
    b = setup(best4, ("wishiwashi-solo", "schooling"), ("snorlax", "immunity"))
    i = sim.entrant_index(E, "wishiwashi-solo", "schooling")
    side, col = np.array([0]), np.array([0])
    assert b.stat(side, col, "atk")[0] == E["alt_atk"][i] > E["atk"][i]
    b.S["hp"][0, 0] = b.S["maxhp"][0, 0] // 4
    assert b.stat(side, col, "atk")[0] == E["atk"][i]


# ----------------------------------------------------------------------
# Whole battles
# ----------------------------------------------------------------------
def test_results_add_up_and_sides_are_fair(best4):
    E, C = best4
    rng = np.random.default_rng(0)
    n = len(E["entrant_id"])
    a = rng.integers(0, n, 3000)
    b = (a + rng.integers(1, n, 3000)) % n
    w1, l1, d1 = sim.simulate_chunk(np.random.default_rng(1), E, C, a, b, 10, 100)
    w2, l2, d2 = sim.simulate_chunk(np.random.default_rng(2), E, C, b, a, 10, 100)
    assert ((w1 + l1 + d1) == 10).all()
    # swapping sides gives the same totals, within noise
    assert abs(w1.sum() - l2.sum()) < 0.03 * w1.sum()
