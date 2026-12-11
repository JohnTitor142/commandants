"""Statistiques des héros (étape H3) : base + croissance par niveau, résolveur de modificateurs (ordre, retrait par
source, plusieurs sources), données du héros « socle » et courbe d'XP."""
from __future__ import annotations

from itertools import pairwise

import pytest

from app.content.heroes import MAX_LEVEL, SOCLE, XP_LEVELS, level_for
from app.content.stats import Modifiers, Stat, Stats, resolve
from app.content.units import DPS, HERO_KIND, HP, KIND_STATS, REACH, SPEED, UNITS, XP_BY_KIND, validate


def test_base_value_grows_linearly_with_the_level_and_a_missing_stat_is_zero():
    st = Stats({Stat.HP: (900, 60), Stat.MOVE_SPEED: 95})
    assert st.base(Stat.HP, 1) == 900 and st.base(Stat.HP, 2) == 960 and st.base(Stat.HP, 21) == 2100
    assert st.base(Stat.MOVE_SPEED, 1) == st.base(Stat.MOVE_SPEED, 21) == 95
    assert st.base(Stat.MANA, 7) == 0 and Stat.MANA not in st and Stat.HP in st


def test_final_value_is_base_plus_flat_bonuses_times_multipliers_in_any_order():
    a, b = Modifiers(), Modifiers()
    a.add("talent", Stat.ATTACK, flat=10)
    a.add("sort", Stat.ATTACK, mult=1.5)
    a.add("objet", Stat.ATTACK, flat=5, mult=2.0)
    b.add("objet", Stat.ATTACK, flat=5, mult=2.0)          # même modificateurs, autre ordre
    b.add("sort", Stat.ATTACK, mult=1.5)
    b.add("talent", Stat.ATTACK, flat=10)
    assert a.apply(Stat.ATTACK, 30) == b.apply(Stat.ATTACK, 30) == pytest.approx((30 + 10 + 5) * 1.5 * 2.0)
    assert a.apply(Stat.ARMOR, 10) == 10                    # une autre statistique n'est pas touchée


def test_remove_takes_away_every_modifier_of_a_source_and_only_those():
    m = Modifiers()
    m.add("aura", Stat.ARMOR, flat=5)
    m.add("aura", Stat.ATTACK, mult=1.2)
    m.add("talent", Stat.ARMOR, flat=3)
    assert m.sources() == ["aura", "talent"]
    assert m.remove("aura") == 2 and m.remove("aura") == 0
    assert m.apply(Stat.ARMOR, 10) == 13 and m.apply(Stat.ATTACK, 30) == 30
    m.clear()
    assert m.apply(Stat.ARMOR, 10) == 10
    with pytest.raises(ValueError):
        m.add("", Stat.HP, flat=1)


def test_resolve_gives_every_stat_at_the_level():
    m = Modifiers()
    m.add("x", Stat.HP, flat=100, mult=1.1)
    out = resolve(SOCLE.stats, 10, m)
    assert set(out) == set(Stat)
    assert out[Stat.HP] == pytest.approx((900 + 9 * 60 + 100) * 1.1)
    assert out[Stat.ATTACK] == pytest.approx(30 + 9 * 2.5) and out[Stat.ARMOR] == pytest.approx(10 + 9 * 1.5)


def test_the_socle_hero_matches_the_hero_unit_type_at_level_1():
    u = UNITS[HERO_KIND]
    st = SOCLE.stats
    assert st.base(Stat.HP, 1) == u.hp == KIND_STATS[HERO_KIND, HP]
    assert st.base(Stat.ATTACK, 1) == u.dps == KIND_STATS[HERO_KIND, DPS]
    assert st.base(Stat.MOVE_SPEED, 1) == u.speed == KIND_STATS[HERO_KIND, SPEED]
    assert st.base(Stat.RANGE, 1) == u.reach == KIND_STATS[HERO_KIND, REACH]
    assert (st.growth(Stat.HP), st.growth(Stat.ATTACK), st.growth(Stat.ARMOR), st.growth(Stat.HP_REGEN)) == (
        60, 2.5, 1.5, pytest.approx(0.3))


def test_monster_xp_defaults_to_its_gold_and_only_monsters_give_xp():
    assert validate() == []
    for k, u in enumerate(UNITS):
        assert XP_BY_KIND[k] == (u.gold if u.role == "monster" else 0)


def test_xp_curve_is_locked_21_levels_strictly_increasing():
    """Courbe calibrée le 12/12/2026 (docs/HEROES_DESIGN.md § 7) : la changer = refaire le calibrage."""
    assert len(XP_LEVELS) == MAX_LEVEL == 21 and XP_LEVELS[0] == 0
    assert all(b > a for a, b in pairwise(XP_LEVELS))
    assert XP_LEVELS[-1] == XP_LEVEL_21
    assert level_for(0) == 1 and level_for(XP_LEVELS[1] - 0.01) == 1 and level_for(XP_LEVELS[1]) == 2
    assert level_for(XP_LEVELS[-1] - 0.01) == 20 and level_for(XP_LEVELS[-1]) == 21 and level_for(1e9) == 21


XP_LEVEL_21 = 10880   # XP cumulée du niveau 21 (calibrage du 12/12/2026)
