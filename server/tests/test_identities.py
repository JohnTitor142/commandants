"""Identités de faction (17/12/2026, docs/UNITES.md § 4 bis) : rage des orcs, tir parthe et flancs des steppes, tortue
et discipline de l'Empire. (La relève des morts-vivants est dans test_undead.py.)"""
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


# ------------------------------------------------------------------ orcs : rage
@pytest.fixture
def orcs():
    return _world("orcs")


def test_rage_morale_factor_holds_high_then_breaks_low(orcs):
    w = orcs
    g = _reg(w, sim.GRUNT)
    s = _reg(w, sim.SWORD, owner=1)                       # un régiment du Royaume : pas de rage
    w.reg_morale[g] = 90.0
    assert w._morale_factor()[g] == pytest.approx(sim.RAGE_STEADY)
    assert w._morale_factor()[s] == pytest.approx(1.0)
    w.reg_morale[g] = sim.RAGE_HOLD * 100.0 - 1.0
    assert w._morale_factor()[g] == pytest.approx(sim.RAGE_BREAK)


def test_rage_deaths_cost_less_while_morale_is_high(orcs):
    w = orcs
    g = _reg(w, sim.GRUNT)
    w.step(DT)

    def drop(start):
        w.reg_morale[g] = start
        ids = np.flatnonzero(w.alive & (w.reg == g))[:2]
        w.hp[ids] = 0.0
        w.step(DT)
        return start - float(w.reg_morale[g])

    high, low = drop(90.0), drop(30.0)
    assert low > 3.5 * high                                  # x 2 contre x 0,5 (au bruit de la régénération près)


def test_rage_each_kill_gives_morale_to_the_killers(orcs):
    w = orcs
    g = _reg(w, sim.GRUNT)
    w.step(DT)
    w.reg_morale[g] = 50.0
    soldiers = np.flatnonzero(w.alive & (w.reg == g))
    rats = []
    for i in soldiers[:3]:                                    # des rats mourants au contact des brutes
        m = w._spawn(1, sim.RAT, float(w.x[i]) + math.cos(w.reg_face[g]) * 10,
                     float(w.y[i]) + math.sin(w.reg_face[g]) * 10)
        w.hp[m] = 0.01
        rats.append(m)
    w.step(DT)
    killed = int((~w.alive[rats]).sum())
    assert killed >= 1
    assert float(w.reg_morale[g]) >= 50.0 + killed * sim.RAGE_PER_KILL - 0.01
    w.reg_morale[g] = 99.5                                    # jamais au-delà du maximum
    m = w._spawn(1, sim.RAT, float(w.x[soldiers[0]]) + 10, float(w.y[soldiers[0]]))
    w.hp[m] = 0.01
    w.step(DT)
    assert float(w.reg_morale[g]) <= 100.0


# ------------------------------------------------------------------ steppes : tir parthe, flancs
@pytest.fixture
def steppes():
    return _world("steppes")


def _monster_in_front(w, r, dist, kind=sim.ORC):
    x, y = _front(w, r, dist)
    m = w._spawn(1, kind, x, y)
    w.hp[m] = 1e9                                            # il ne meurt pas pendant le test
    return m


def test_horse_archers_fall_back_when_the_horde_comes_close(steppes):
    w = steppes
    h = _reg(w, sim.HORSEARCHER)
    w.step(DT)
    cx, cy, face = float(w.reg_cx[h]), float(w.reg_cy[h]), float(w.reg_face[h])
    _monster_in_front(w, h, 60)
    for _ in range(20):
        w.step(DT)
    back = -((w.reg_cx[h] - cx) * math.cos(face) + (w.reg_cy[h] - cy) * math.sin(face))
    assert back > 10                                         # il a reculé...
    assert float(w.reg_face[h]) == pytest.approx(face)       # ... sans se retourner
    assert not w.reg_moving[h] and w.reg_kite_t[h] < 1.0


def test_fall_back_stops_at_kite_max_from_the_ordered_spot(steppes):
    w = steppes
    h = _reg(w, sim.HORSEARCHER)
    w.step(DT)
    tx, ty = float(w.reg_tx[h]), float(w.reg_ty[h])
    f = float(w.reg_face[h])
    w.reg_cx[h], w.reg_cy[h] = tx - math.cos(f) * (sim.KITE_MAX - 1), ty - math.sin(f) * (sim.KITE_MAX - 1)
    before = (float(w.reg_cx[h]), float(w.reg_cy[h]))
    _monster_in_front(w, h, 60)
    for _ in range(10):
        w.step(DT)
    assert math.hypot(w.reg_cx[h] - tx, w.reg_cy[h] - ty) <= sim.KITE_MAX + 1e-6
    assert math.hypot(w.reg_cx[h] - before[0], w.reg_cy[h] - before[1]) < 2.0


def test_other_archers_hold_their_ground(steppes):
    w = steppes
    hunters = np.flatnonzero((w.reg_kind == sim.HUNTER) & (w.reg_owner == 0))
    # (pas de chasseurs au départ : un archer du Royaume, qui ne fait pas de tir parthe non plus)
    r = int(hunters[0]) if len(hunters) else _reg(w, sim.ARCHER, owner=1)
    w.step(DT)
    cx, cy = float(w.reg_cx[r]), float(w.reg_cy[r])
    _monster_in_front(w, r, 60)
    for _ in range(20):
        w.step(DT)
    assert math.hypot(w.reg_cx[r] - cx, w.reg_cy[r] - cy) < 1.0


def test_steppe_riders_hit_harder_a_monster_taken_from_the_side(steppes):
    w = steppes
    k = _reg(w, sim.KHESHIG)
    a = int(np.flatnonzero(w.alive & (w.reg == k))[0])
    m = w._spawn(1, sim.ORC, 500.0, 500.0)
    w.face[m] = 0.0                                          # le monstre regarde vers l'est
    w.x[a], w.y[a] = 520.0, 500.0                            # attaquant devant lui
    assert w._flank_bonus(np.array([a]), np.array([m]))[0] == pytest.approx(1.0)
    w.x[a], w.y[a] = 500.0, 520.0                            # sur son flanc
    assert w._flank_bonus(np.array([a]), np.array([m]))[0] == pytest.approx(1.5)
    w.x[a], w.y[a] = 480.0, 500.0                            # dans son dos
    assert w._flank_bonus(np.array([a]), np.array([m]))[0] == pytest.approx(1.5)


# ------------------------------------------------------------------ empire : tortue, discipline
@pytest.fixture
def empire():
    return _world("empire")


def test_testudo_is_allowed_to_imperial_heavy_infantry_only(empire):
    w = empire
    leg = _reg(w, sim.LEGIONARY)
    assert TESTUDO in w.allowed_forms(leg)
    assert TESTUDO not in w.allowed_forms(_reg(w, sim.AUXILIARY))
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


def test_aligned_imperial_regiments_steady_each_other(empire):
    w = empire
    a, b = _reg(w, sim.LEGIONARY), _reg(w, sim.LEGIONARY, nth=1)
    w.step(DT)
    f = 0.0
    for r in (a, b):
        w.reg_face[r] = f
    half = sim.form_extent(LINE, int(w.reg_files[a]), int(w.reg_alive[a]), sim.SPACING)[0] / 2
    w.reg_cx[a], w.reg_cy[a] = 150.0, 150.0
    w.reg_cx[b], w.reg_cy[b] = 150.0, 150.0 + 2 * half + 30          # côte à côte (face vers l'est : y = le côté)
    w._update_discipline()
    assert w.reg_disc[a] == 1 and w.reg_disc[b] == 1      # (coin de la carte : personne d'autre autour)
    assert w._morale_factor()[a] == pytest.approx(1 - sim.DISCIPLINE_LOSS)
    w.reg_cx[b] = 150.0 + 200                                          # décalé vers l'avant : plus aligné
    w._update_discipline()
    assert w.reg_disc[a] == 0
    w.reg_cx[b], w.reg_face[b] = 150.0, math.pi / 2                    # aligné mais tourné : non plus
    w._update_discipline()
    assert w.reg_disc[a] == 0
