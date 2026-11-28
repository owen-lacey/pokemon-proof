"""Tests for the random-Pokémon generator in src/perfect_pokemon.py.

Builds its own database from data/raw in a temporary folder (about 10 s).

    .venv/bin/python -m pytest tests/test_perfect_pokemon.py
"""
import sys
from pathlib import Path

import duckdb
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import build_roster  # noqa: E402
import load_raw  # noqa: E402
import perfect_pokemon as pp  # noqa: E402
import simulate as sim  # noqa: E402


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    c = duckdb.connect(str(tmp_path_factory.mktemp("db") / "test.duckdb"))
    load_raw.load_all(c)
    build_roster.build(c)
    return c


@pytest.fixture(scope="module")
def search(con, tmp_path_factory):
    return pp.Search(con, battles=5, h2h=10, max_turns=100, seed=1,
                     out=tmp_path_factory.mktemp("out"))


def test_base_stats_add_up_and_stay_in_range():
    rng = np.random.default_rng(0)
    for _ in range(2000):
        stats = pp.random_base_stats(rng, 406)
        assert len(stats) == 6 and sum(stats) == 406
        assert min(stats) >= 1 and max(stats) <= 255


def test_stat_budget_is_the_roster_average(search):
    assert search.total == 406


def test_level50_stats_and_wonder_guard():
    base = dict(zip(pp.STATS, [100, 100, 100, 100, 100, 6]))
    assert pp.level50(base, "levitate") == {"hp": 175, "atk": 120, "def": 120,
                                            "spa": 120, "spd": 120, "spe": 26}
    assert pp.level50(base, "wonder-guard")["hp"] == 1


def test_move_pool_is_usable_damaging_moves(search):
    assert len(search.moves) > 300
    for m in search.moves.values():
        kind = sim.KIND[m["row"][5]]
        assert kind > 0 and m["row"][0] is not None   # damaging, has a power


def test_candidate_is_random_but_reproducible(search):
    make = lambda: pp.random_candidate(np.random.default_rng([1, 7]), 7,
                                       search.move_ids, search.total)
    a, b = make(), make()
    assert a == b
    assert 1 <= len(a["types"]) <= 2 and len(set(a["types"])) == len(a["types"])
    assert len(set(a["moves"])) == 4 and a["ability"] in pp.AB.MODELLED


def test_imposter_is_never_drawn(search):
    rng = np.random.default_rng(5)
    drawn = {pp.random_candidate(rng, i, search.move_ids, search.total)["ability"]
             for i in range(3000)}
    assert "imposter" not in drawn
    assert len(drawn) > 100                          # the rest of the pool is still used


def test_candidate_rows_battle_real_pokemon(search):
    cand = pp.random_candidate(np.random.default_rng(3), 1, search.move_ids, search.total)
    rows = pp.candidate_rows(search.E, search.C, [cand], search.moves)
    E2 = pp.with_rows(search.E, rows)
    me = search.n
    assert E2["hp"][me] == pp.level50(cand["base"], cand["ability"])["hp"]
    assert all(E2["mv_kind"][me] > 0)
    w, l, d = sim.simulate_chunk(np.random.default_rng(0), E2, search.C,
                                 np.full(50, me), np.arange(50), 4, 100)
    assert ((w + l + d) == 4).all()


def test_search_crowns_and_logs(search):
    search.step()                                   # first candidate is champion
    assert search.state["champion"]["number"] == 1
    assert (search.out / "champions.log").read_text().count("is champion #1") == 1
    for _ in range(3):
        search.step()
    lines = (search.out / "candidates.csv").read_text().splitlines()
    assert len(lines) == 1 + 4                      # header + 4 candidates
    assert search.state["next_candidate"] == 5
