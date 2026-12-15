"""Factions ajoutées le 15/12/2026 (orcs, morts-vivants, empire, steppes) : chaque type du catalogue se recrute."""
import pytest

from app import sim

NEW = ("orcs", "undead", "empire", "steppes")
CASES = [(f, k) for f in NEW for k in sim.FACTIONS[f]["roster"]]


def _regiments(w, kind):
    """Nombre de régiments existants de ce type chez le commandant 0."""
    return int(((w.reg_kind == kind) & (w.reg_owner == 0) & (w.reg_state != sim.REG_EMPTY)).sum())


@pytest.mark.parametrize("faction,kind", CASES)
def test_every_roster_type_can_be_recruited(faction, kind):
    """Un régiment commandé sort de sa caserne : son type apparaît chez le commandant (un type par monde)."""
    w = sim.World(sim.Settings(waves=0))
    w.faction[0] = faction
    w.gold[0] = 10_000.0
    before = _regiments(w, kind)
    assert w.recruit(0, kind)
    for _ in range(int(40 * sim.TICK_RATE)):
        w.step(1.0 / sim.TICK_RATE)
    assert _regiments(w, kind) >= before + 1                 # (l'IA du commandant 0 peut en acheter aussi)
    assert w.gold[0] < 10_000.0


@pytest.mark.parametrize("faction", NEW)
def test_start_army_and_ai_posts_use_the_roster(faction):
    f = sim.FACTIONS[faction]
    assert set(f["start"]) <= set(f["roster"])
    assert set(f["reserve"]) <= set(f["roster"]) and f["guard"] in f["roster"]
    assert len(f["start"]) == 6 and len(f["roster"]) == sim.ROSTER_MAX
