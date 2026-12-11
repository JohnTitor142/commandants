"""Registre des types d'unités (content/units.py) : cohérence, et valeurs identiques à celles d'avant le refactor H0."""
import numpy as np

from app import sim
from app.content import units


def test_registry_is_valid():
    assert units.validate() == []


def test_kind_numbers_are_frozen():
    """Les numéros de types circulent dans le protocole : ils ne doivent jamais changer."""
    ids = [u.id for u in units.UNITS]
    assert ids[:12] == ["sword", "spear", "archer", "mage", "rat", "goblin", "orc", "bat",
                        "knight", "warden", "axe", "gun"]
    picked = [ids[k] for k in (sim.SWORD, sim.RAT, sim.BAT, sim.KNIGHT, sim.GUN)]
    assert picked == ["sword", "rat", "bat", "knight", "gun"]
    assert units.MONSTER_KINDS == (sim.RAT, sim.GOBLIN, sim.ORC, sim.BAT)


def test_tables_match_the_values_before_the_refactor():
    """H0 ne change aucun comportement : les tableaux reconstruits valent les anciennes constantes de sim.py."""
    assert np.array_equal(sim.KIND_STATS, np.array([
        [70.0, 100.0, 14.0, 22.0, 0], [65.0, 110.0, 11.0, 30.0, 0], [70.0, 60.0, 7.0, 180.0, 0],
        [60.0, 50.0, 5.0, 150.0, 0], [95.0, 18.0, 4.0, 18.0, 0], [75.0, 45.0, 7.0, 20.0, 0],
        [55.0, 180.0, 16.0, 26.0, 0], [90.0, 30.0, 5.0, 18.0, 1], [115.0, 130.0, 10.0, 24.0, 0],
        [45.0, 230.0, 7.0, 24.0, 0], [62.0, 95.0, 22.0, 22.0, 0], [55.0, 70.0, 10.0, 210.0, 0]]))
    assert sim.REG_COST.tolist() == [200, 200, 250, 300, 0, 0, 0, 0, 350, 250, 250, 300]
    assert sim.GOLD_BY_KIND.tolist() == [0, 0, 0, 0, 1, 2, 5, 2, 0, 0, 0, 0]
    assert sim.BASE_DMG.tolist() == [0, 0, 0, 0, 1, 2, 5, 2, 0, 0, 0, 0]
    assert sim.SHOT_PERIOD.tolist() == [0, 0, 1.2, 1.5, 0, 0, 0, 0, 0, 0, 0, 2.2]
    assert sim.KIND_CHARGE.tolist() == [3.0] * 8 + [5.0, 3.0, 3.0, 3.0]
    assert sim.MORALE_TAKEN.tolist() == [1.0] * 9 + [0.5, 1.0, 1.0]
    bonus = np.ones((12, 12))
    bonus[sim.SPEAR, sim.ORC], bonus[sim.GUN, sim.ORC], bonus[sim.AXE, sim.ORC] = 1.5, 2.0, 1.3
    assert np.array_equal(sim.BONUS, bonus)


def test_ranged_role_matches_reach():
    """La simulation reconnaît un tireur à sa portée (>= 60 px) : le rôle déclaré doit dire la même chose."""
    for k, u in enumerate(units.UNITS):
        assert (u.role == "ranged") == (sim.KIND_STATS[k, sim.REACH] >= 60), u.id
