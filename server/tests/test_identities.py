"""Identités de faction (17/12/2026, docs/UNITES.md § 4 bis) : tortue de l'Empire. (Relève des morts-vivants :
test_undead.py ; fureur des orcs : test_orcs.py ; steppes : test_steppes.py ; l'alignement est devenu les liens du
Royaume : test_royaume.py.)"""
import math

import numpy as np
import pytest

from app import sim
from app.content.formations import LINE, TESTUDO

DT = 1.0 / sim.TICK_RATE


def _world(faction):
    """Commandant 0 dans `faction`, tenu par un joueur (l'IA ne lui donne aucun ordre), sans horde."""
    w = sim.World(sim.Settings(monsters=0, factions=(faction,) + ("royaume",) * (sim.OWNERS - 1)))
    assert w.claim_commander("joueur") == 0
    return w


def _reg(w, kind, owner=0, nth=0):
    r = np.flatnonzero((w.reg_kind == kind) & (w.reg_owner == owner) & (w.reg_state == sim.REG_LINE))
    assert len(r) > nth, f"pas de régiment {kind} en ligne"
    return int(r[nth])


def _front(w, r, dist):
    """Point à `dist` px devant le 1er rang du régiment r."""
    f = float(w.reg_face[r])
    return float(w.reg_cx[r]) + math.cos(f) * dist, float(w.reg_cy[r]) + math.sin(f) * dist


# ------------------------------------------------------------------ empire : tortue
@pytest.fixture
def empire():
    return _world("empire")


def test_testudo_is_allowed_to_imperial_heavy_infantry_only(empire):
    w = empire
    leg = _reg(w, sim.LEGIONARY)
    assert TESTUDO in w.allowed_forms(leg)
    assert TESTUDO not in w.allowed_forms(_reg(w, sim.BALLISTA))
    assert TESTUDO not in w.allowed_forms(_reg(w, sim.SWORD, owner=1))
    assert w.set_formation(0, [leg], TESTUDO) == [leg]
    assert w.reg_form[leg] == TESTUDO


def test_testudo_blocks_frontal_shots_and_softens_blows(empire):
    w = empire
    leg = _reg(w, sim.LEGIONARY)
    w.step(DT)
    t = int(np.flatnonzero(w.alive & (w.reg == leg))[0])
    f = float(w.reg_face[leg])
    front = w._spawn(1, sim.SPITTER, float(w.x[t]) + math.cos(f) * 120, float(w.y[t]) + math.sin(f) * 120)
    rear = w._spawn(1, sim.SPITTER, float(w.x[t]) - math.cos(f) * 120, float(w.y[t]) - math.sin(f) * 120)
    orc = w._spawn(1, sim.ORC, float(w.x[t]) + math.cos(f) * 20, float(w.y[t]) + math.sin(f) * 20)
    ms, ts = np.array([front, rear, orc]), np.array([t, t, t])
    assert np.allclose(w._guard_mult(ms, ts), 1.0)           # en ligne : rien ne change
    w.reg_form[leg] = TESTUDO
    assert np.allclose(w._guard_mult(ms, ts), [0.0, 0.5, 0.6])
    w.reg_form[leg] = LINE


def test_testudo_soldier_takes_no_damage_from_a_spitter_in_front(empire):
    w = empire
    leg = _reg(w, sim.LEGIONARY)
    w.set_formation(0, [leg], TESTUDO)
    w.step(DT)
    t = int(np.flatnonzero(w.alive & (w.reg == leg))[0])
    f = float(w.reg_face[leg])
    m = w._spawn(1, sim.SPITTER, float(w.x[t]) + math.cos(f) * 100, float(w.y[t]) + math.sin(f) * 100)
    w.hp[m] = 1e9
    hp = w.hp[np.flatnonzero(w.alive & (w.reg == leg))].sum()
    for _ in range(10):
        w.step(DT)
    assert w.hp[np.flatnonzero(w.alive & (w.reg == leg))].sum() == pytest.approx(hp)
