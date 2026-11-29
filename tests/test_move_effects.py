"""Tests for moves that change stats, use a different stat, or inflict a
random status, using real Pokémon.

    .venv/bin/python -m pytest tests
"""
import numpy as np
import pytest

import simulate as sim
from abilities import ATK, BRN, DEF, FRZ, NONE, PAR, SPA, SPD
from conftest import find_slot, setup


@pytest.fixture(scope="session")
def move_ids(con):
    return dict(con.execute("SELECT move, move_id FROM move_info").fetchall())


def knows(move_ids, move):
    return lambda E, C, i, k: E["mv_id"][i, k] == move_ids[move]


def use(b, slot, n):
    """Side 0 uses move `slot` on side 1 in all n battles."""
    b.S["slot"][0] = slot
    b.act(np.zeros(n, dtype=int), np.ones(n, dtype=int), np.arange(n), np.zeros(n, dtype=bool))


def with_moves(con, sets):
    """Simulator data where only these entrants know moves: {(name, ability): [move, ...]}."""
    rows = " UNION ALL ".join(
        f"SELECT e.entrant_id, {k + 1} AS slot, mi.move_id FROM entrant e, move_info mi "
        f"WHERE e.name = '{name}' AND e.ability = '{ability}' AND mi.move = '{move}'"
        for (name, ability), moves in sets.items() for k, move in enumerate(moves))
    return sim.load(con, rows)


def test_draco_meteor_lowers_sp_atk_by_two(con):
    n = 200
    data = with_moves(con, {("goodra", "sap-sipper"): ["draco-meteor"]})
    b = setup(data, ("goodra", "sap-sipper"), ("blissey", "natural-cure"), n=n)
    use(b, 0, n)
    landed = b.S["hp"][1] < b.S["maxhp"][1]
    assert 0 < landed.sum() < n                        # 90% accurate
    assert (b.S["st"][SPA, 0] == np.where(landed, -2, 0)).all()


def test_contrary_reverses_the_drop(best4, move_ids):
    n = 50
    b = setup(best4, ("serperior", "contrary"), ("blissey", "natural-cure"), n=n)
    use(b, find_slot(best4, "serperior", "contrary", knows(move_ids, "leaf-storm")), n)
    landed = b.S["hp"][1] < b.S["maxhp"][1]
    assert landed.any()
    assert (b.S["st"][SPA, 0] == np.where(landed, 2, 0)).all()


def test_close_combat_lowers_def_and_sp_def(best4, move_ids):
    b = setup(best4, ("hitmonlee", "limber"), ("blissey", "natural-cure"))
    use(b, find_slot(best4, "hitmonlee", "limber", knows(move_ids, "close-combat")), 1)
    assert b.S["st"][:, 0, 0].tolist() == [0, -1, 0, -1, 0]


def test_draco_meteor_user_switches_to_a_better_move(con):
    # Against Blastoise, Draco Meteor beats Dragon Claw; at -2 Sp. Atk it doesn't.
    n = 200
    data = with_moves(con, {("goodra", "sap-sipper"): ["draco-meteor", "dragon-claw"]})
    b = setup(data, ("goodra", "sap-sipper"), ("blastoise", "torrent"), n=n)
    assert (b.S["slot"][0] == 0).all()
    b.turn()
    dropped = b.S["st"][SPA, 0] == -2
    assert 0 < dropped.sum() < n
    b.turn()                                           # chooses at the start of the turn
    assert (b.S["slot"][0] == np.where(dropped, 1, 0)).all()


def expected(b, slot):
    one = lambda v: np.array([v])
    return b.expected(one(0), one(1), one(0), one(slot))[0]


def test_foul_play_uses_the_targets_attack(best4, move_ids):
    b = setup(best4, ("hypno", "insomnia"), ("blissey", "natural-cure"))
    k = find_slot(best4, "hypno", "insomnia", knows(move_ids, "foul-play"))
    base = expected(b, k)
    b.S["st"][ATK, 0, 0] = 2                           # the user's Attack doesn't matter
    assert expected(b, k) == base
    b.S["st"][ATK, 0, 0] = 0
    b.S["st"][ATK, 1, 0] = 2                           # the target's does
    assert expected(b, k) > 1.8 * base


def test_body_press_uses_the_users_defence(best4, move_ids):
    b = setup(best4, ("skarmory", "keen-eye"), ("blissey", "natural-cure"))
    k = find_slot(best4, "skarmory", "keen-eye", knows(move_ids, "body-press"))
    base = expected(b, k)
    b.S["st"][ATK, 0, 0] = 2
    assert expected(b, k) == base
    b.S["st"][ATK, 0, 0] = 0
    b.S["st"][DEF, 0, 0] = 2
    assert expected(b, k) > 1.8 * base


def test_psyshock_hits_defence(best4, move_ids):
    b = setup(best4, ("flittle", "frisk"), ("blissey", "natural-cure"))
    k = find_slot(best4, "flittle", "frisk", knows(move_ids, "psyshock"))
    base = expected(b, k)
    b.S["st"][SPD, 1, 0] = 2
    assert expected(b, k) == base
    b.S["st"][SPD, 1, 0] = 0
    b.S["st"][DEF, 1, 0] = 2
    assert expected(b, k) < 0.6 * base


def test_tri_attack_burns_paralyses_or_freezes(best4, move_ids):
    n = 3000
    b = setup(best4, ("magnezone", "sturdy"), ("blissey", "natural-cure"), n=n)
    use(b, find_slot(best4, "magnezone", "sturdy", knows(move_ids, "tri-attack")), n)
    got = b.S["status"][1]
    counts = {code: (got == code).sum() for code in np.unique(got)}
    assert set(counts) == {NONE, BRN, PAR, FRZ}
    assert all(counts[c] > 100 for c in (BRN, PAR, FRZ))   # 20% of hits, a third each
