"""Tests for the roster and movesets built by src/build_roster.py."""

FLAGS = ["escalating_hits", "always_crit", "costs_half_hp", "rampage",
         "is_contact", "is_defrost", "has_secondary"]


def test_move_flags_are_never_null(con):
    # Newer moves have no effect_id; a NULL flag silently drops them from best4.
    nulls = con.execute(
        f"SELECT count(*) FROM move_info WHERE {' OR '.join(f'{c} IS NULL' for c in FLAGS)}"
    ).fetchone()[0]
    assert nulls == 0


def best4(con, name, ability):
    """An entrant's moves, strongest first."""
    return [m for (m,) in con.execute(
        "SELECT mi.move FROM moveset ms JOIN entrant e USING (entrant_id) "
        "JOIN move_info mi USING (move_id) WHERE e.name = ? AND e.ability = ? "
        "ORDER BY ms.slot", [name, ability]).fetchall()]


def test_moves_without_effect_id_can_be_picked(con):
    for ability in ("swift-swim", "adaptability", "mold-breaker"):
        assert "wave-crash" in best4(con, "basculegion-male", ability)


def test_skill_link_picks_multi_hit_moves(con):
    multi = {m for (m,) in con.execute(
        "SELECT move FROM move_info WHERE min_hits = 2 AND max_hits = 5").fetchall()}
    assert multi & set(best4(con, "cloyster", "skill-link"))
    assert not multi & set(best4(con, "cloyster", "shell-armor"))


def test_technician_picks_a_weak_move(con):
    power = dict(con.execute("SELECT move, power FROM move_info").fetchall())
    assert min(power[m] for m in best4(con, "scizor", "technician")) <= 60
    assert min(power[m] for m in best4(con, "scizor", "swarm")) > 60


def test_pixilate_leads_with_hyper_voice(con):
    # Pixilate makes Hyper Voice a 108-power Fairy move with the same-type bonus.
    assert best4(con, "sylveon", "pixilate")[0] == "hyper-voice"
    assert best4(con, "sylveon", "cute-charm")[0] != "hyper-voice"


def test_truant_picks_a_recharge_move(con):
    # Slaking loafs on the recharge turn anyway, so Giga Impact costs it nothing.
    assert best4(con, "slaking", "truant")[0] == "giga-impact"
