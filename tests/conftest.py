"""Shared fixtures and helpers: a fresh database built from data/raw in a
temporary folder (about 10 s), so tests never touch data/pokemon.duckdb.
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


def same_move(data, name, ability_a, ability_b, pred):
    """Slots of one move that two entrants of a Pokémon both know, the first
    in ability_a's moveset satisfying pred(E, C, i, k). Each entrant has its
    own moveset, so the same move can sit in a different slot."""
    E, C = data
    i, j = sim.entrant_index(E, name, ability_a), sim.entrant_index(E, name, ability_b)
    for k in range(4):
        if E["mv_kind"][i, k] > 0 and pred(E, C, i, k):
            match = np.flatnonzero(E["mv_id"][j] == E["mv_id"][i, k])
            if len(match):
                return k, int(match[0])
    raise AssertionError(f"{name}'s {ability_a} and {ability_b} share no move matching the test's condition")


def of_type(type_name):
    def pred(E, C, i, k):
        return E["mv_type"][i, k] == _TYPES[type_name]
    return pred


_TYPES = {}  # type name -> type-chart column, filled by the fixture below


@pytest.fixture(scope="session", autouse=True)
def _type_names(con):
    _TYPES.update({n: i for i, (n,) in enumerate(
        con.execute("SELECT identifier FROM types ORDER BY id").fetchall())})
