"""Tests for the battle simulator's status conditions, using real Pokémon.

    .venv/bin/python -m pytest tests
"""
import numpy as np
import pytest

from abilities import BRN, NONE, PAR, PSN, status_bits
from conftest import find_slot, setup


def attack(b, n):
    """Side 0 uses its move on side 1 in all n battles; side 1 is healed after."""
    b.act(np.zeros(n, dtype=int), np.ones(n, dtype=int), np.arange(n), np.zeros(n, dtype=bool))
    b.S["hp"][1] = b.S["maxhp"][1]


def rampage_battles(data, ability, n=200):
    b = setup(data, ("lickitung", ability), ("blissey", "natural-cure"), n=n)
    b.S["slot"][0] = find_slot(data, "lickitung", ability, lambda E, C, i, k: E["mv_rampage"][i, k])
    return b


def test_rampage_ends_in_confusion(best4):
    n = 200
    b = rampage_battles(best4, "cloud-nine", n)
    attack(b, n)
    assert (b.S["confused"][0] == 0).all()             # rampage lasts 2-3 turns
    attack(b, n)
    ended = b.S["rampage"][0] == 0
    assert 0 < ended.sum() < n
    assert (b.S["confused"][0][ended] > 0).all() and (b.S["confused"][0][~ended] == 0).all()
    attack(b, n)
    assert (b.S["confused"][0] > 0).all()


def test_own_tempo_blocks_rampage_confusion(best4):
    n = 200
    b = rampage_battles(best4, "own-tempo", n)
    for _ in range(3):
        attack(b, n)
    assert (b.S["confused"][0] == 0).all()


def test_burn_halves_physical_damage_except_with_guts(best4):
    def burned_over_healthy(ability):
        b = setup(best4, ("machamp", ability), ("snorlax", "immunity"))
        side, foe, col = np.array([0]), np.array([1]), np.array([0])
        k = np.array([find_slot(best4, "machamp", ability, lambda E, C, i, k: E["mv_phys"][i, k])])
        healthy = b.expected(side, foe, col, k)[0]
        b.S["status"][0, 0] = BRN
        return b.expected(side, foe, col, k)[0] / healthy

    assert burned_over_healthy("no-guard") == pytest.approx(0.5)
    assert burned_over_healthy("guts") > 1.4           # Attack x1.5, no halving


def test_fire_types_cant_be_burned(best4):
    def burn(target):
        b = setup(best4, ("blissey", "natural-cure"), target)
        b.inflict(np.array([1]), np.array([0]), np.array([BRN]), np.array([True]))
        return b.S["status"][1, 0]

    assert burn(("charizard", "blaze")) == NONE
    assert burn(("snorlax", "immunity")) == BRN


def test_paralysis_halves_speed(best4):
    b = setup(best4, ("garchomp", "sand-veil"), ("blissey", "natural-cure"))
    side, col = np.array([0]), np.array([0])
    healthy = b.speed(side, col)[0]
    b.S["status"][0, 0] = PAR
    assert b.speed(side, col)[0] == pytest.approx(healthy / 2)


def test_sheer_force_means_no_secondary_effect(best4):
    def poisoned(ability, n=1000):
        b = setup(best4, ("toucannon", ability), ("blissey", "natural-cure"), n=n)
        b.S["slot"][0] = find_slot(best4, "toucannon", ability,
                                   lambda E, C, i, k: E["mv_ailment"][i, k] == status_bits({PSN}))
        attack(b, n)
        return (b.S["status"][1] == PSN).sum()

    assert poisoned("keen-eye") > 100                  # Gunk Shot: 30% of 80% hits
    assert poisoned("sheer-force") == 0


def test_magic_guard_skips_residual_damage(best4):
    for status in (BRN, PSN):
        guard = setup(best4, ("clefable", "magic-guard"), ("blissey", "natural-cure"))
        plain = setup(best4, ("clefable", "unaware"), ("blissey", "natural-cure"))
        for b in (guard, plain):
            b.S["status"][0, 0] = status
            b.end_of_turn(np.array([0]))
        maxhp = guard.S["maxhp"][0, 0]
        assert guard.S["hp"][0, 0] == maxhp
        assert plain.S["hp"][0, 0] == maxhp - maxhp // (16 if status == BRN else 8)
