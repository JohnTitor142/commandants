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
    w = sim.World(sim.Settings(waves=0, factions=(faction,) + ("royaume",) * (sim.OWNERS - 1)))
    if w.barracks_of(0, kind) < 0:                           # pas dans l'armée de départ : on lui bâtit sa caserne
        x, y, _, _ = w.barracks[w._slot(0, kind)]
        w._add_building(sim.BARRACKS, 0, x, y, kind, done=True)
    w.gold[0] = 10_000.0
    before = _regiments(w, kind)
    assert w.recruit(0, kind)
    for _ in range(int(40 * sim.TICK_RATE)):
        w.step(1.0 / sim.TICK_RATE)
    assert _regiments(w, kind) >= before + 1                 # (l'IA du commandant 0 peut en acheter aussi)
    assert w.gold[0] < 10_000.0


def test_recruit_message_accepts_every_roster_type():
    """Le message `recruit` du navigateur passe la validation pour tous les types de toutes les factions
    (la borne était restée à 11 : les clics sur les casernes des factions récentes étaient ignorés sans bruit)."""
    from app.models import RecruitMsg, client_msg
    for f in sim.FACTIONS.values():
        for k in f["roster"]:
            assert isinstance(client_msg.validate_python({"t": "recruit", "kind": int(k)}), RecruitMsg)


@pytest.mark.parametrize("faction", NEW)
def test_start_army_and_ai_posts_use_the_roster(faction):
    f = sim.FACTIONS[faction]
    assert set(f["start"]) <= set(f["roster"])
    assert set(f["reserve"]) <= set(f["roster"]) and f["guard"] in f["roster"]
    assert len(f["start"]) == 6 and len(f["roster"]) == sim.ROSTER_MAX
