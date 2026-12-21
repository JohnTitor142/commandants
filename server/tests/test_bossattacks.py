"""Attaques de zone des boss : formes, annonce, chute différée, dégâts qui croissent avec la vague."""
from __future__ import annotations

import math

import numpy as np

from app.content import bossattacks as ba
from app.sim import HP, PHASE_WAVE, TICK_RATE, WARLORD, Settings, World

DT = 1.0 / TICK_RATE


def test_shapes_contain_the_right_points():
    xs, ys = np.array([0.0, 50.0, 150.0, 400.0]), np.zeros(4)
    assert ba.inside("circle", (100.0,), 0, 0, xs, ys).tolist() == [True, True, False, False]
    assert ba.inside("ring", (100.0, 200.0), 0, 0, xs, ys).tolist() == [False, False, True, False]   # centre sûr
    assert ba.inside("line", (0.0, 300.0, 40.0), 0, 0, xs, ys).tolist() == [True, True, True, False]
    assert ba.inside("cone", (0.0, 200.0, 0.3), 0, 0, xs, np.array([0.0, 10.0, 80.0, 0.0])).tolist() == \
        [True, True, False, False]                      # (150, 80) : hors du demi-angle
    assert not ba.inside("line", (math.pi, 300.0, 40.0), 0, 0, xs, ys)[1]    # tournée vers l'ouest : rien à l'est


def test_every_attack_gives_time_to_react_and_damage_grows_to_a_cap():
    for attacks in ba.ATTACKS.values():
        for a in attacks:
            assert a.warn >= ba.WARN_MIN and 0 < a.dmg < 1
    assert ba.damage_for(0.5, 1) == 0.5 < ba.damage_for(0.5, 40)
    assert ba.damage_for(0.5, 1000) == ba.DMG_CAP


def _fight():
    w = World(Settings(monsters=0, waves=20, lobby=False))
    w.step(DT)
    w.phase = PHASE_WAVE
    w.wave = 10
    return w, w._spawn(1, WARLORD, 400.0, 400.0)


def test_warlord_announces_then_hits_only_the_soldiers_in_the_zone():
    w, boss = _fight()
    sold = np.flatnonzero(w.alive & (w.team == 0))
    # un soldat à portée, dans l'axe de la ruée, et un autre loin
    near, far = int(sold[0]), int(sold[1])
    w.x[sold], w.y[sold] = 4500.0, 3000.0                          # tous les autres soldats : hors de portée
    w.x[near], w.y[near] = w.x[boss] + 200, w.y[boss]
    w.x[far], w.y[far] = w.x[boss] + 200, w.y[boss] + 700
    w.boss_cd[boss] = 0.0
    hp0 = w.hp.copy()
    w.fx_out.clear()
    w.step(DT)
    ann = [f for f in w.fx_out if f.get("t") == "aoe"]
    assert len(ann) == 1 and ann[0]["dur"] >= ba.WARN_MIN and ann[0]["shape"] == "line"
    assert w.hp[near] == hp0[near]                      # rien n'est tombé : c'est une annonce
    for _ in range(round((ann[0]["dur"] + 0.2) * TICK_RATE)):
        w.x[near], w.y[near] = w.x[boss] + 200, w.y[boss]     # (il resterait sinon à marcher vers sa place)
        w.x[far], w.y[far] = w.x[boss] + 200, w.y[boss] + 700
        w.step(DT)
    assert w.hp[near] < hp0[near] - 0.3 * w.ks[w.kind[near], HP]     # ruée : lourde
    assert w.hp[far] >= hp0[far] - 1e-6        # hors de la ligne : intact


def test_a_boss_without_soldier_in_reach_does_not_attack():
    w, boss = _fight()
    w.boss_cd[boss] = 0.0
    w.fx_out.clear()
    sold = np.flatnonzero(w.alive & (w.team == 0))
    w.x[sold], w.y[sold] = 4500.0, 3000.0
    w.step(DT)
    assert not [f for f in w.fx_out if f.get("t") == "aoe"]


def test_the_warlord_really_charges_along_the_announced_line():
    w, boss = _fight()
    sold = np.flatnonzero(w.alive & (w.team == 0))
    w.x[sold], w.y[sold] = 4500.0, 3000.0
    near = int(sold[0])
    w.x[near], w.y[near] = w.x[boss] + 200, w.y[boss]
    w.boss_cd[boss] = 0.0
    w.step(DT)                                           # annonce : ligne vers l'est, 560 px
    x0, y0 = float(w.x[boss]), float(w.y[boss])
    for _ in range(round(3.4 * TICK_RATE)):
        w.x[near], w.y[near] = w.x[boss] + 200, w.y[boss]
        w.step(DT)
    assert float(w.x[boss]) - x0 > 350 and abs(float(w.y[boss]) - y0) < 60     # il a foncé vers l'est
    assert not w.boss_dash                               # et la ruée est finie
