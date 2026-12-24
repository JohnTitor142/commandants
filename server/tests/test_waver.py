"""Régiment chancelant avant la débandade (docs/PLAN.md § 10, S3.1)."""
from __future__ import annotations

import math

import numpy as np
import pytest

from app import sim
from app.sim import REG_LINE, REG_ROUT, TICK_RATE, Settings, World
from tests.test_sim import DT, _only_regiments

R, MATE = 0, 1


@pytest.fixture
def w(monkeypatch):
    monkeypatch.setattr(sim, "WAVER_TIME", 6.0)
    w = World(Settings(monsters=0))
    _only_regiments(w, [R, MATE, *w.hero_reg.tolist()])
    w.humans.update({o: "J" for o in range(4)})                                 # aucune IA : rien ne bouge tout seul
    _park(w, MATE, 900, 0)
    for r in w.hero_reg:                                      # héros loin de tout
        _hero(w, int(r), 900, 900)
    return w


def _park(w, r, dx, dy):
    """Pose le régiment r à (dx, dy) du régiment R, sans ordre."""
    ox, oy = w.reg_cx[R] + dx - w.reg_cx[r], w.reg_cy[R] + dy - w.reg_cy[r]
    men = w.alive & (w.team == 0) & (w.reg == r)
    w.x[men] += ox
    w.y[men] += oy
    w.reg_cx[r] += ox
    w.reg_cy[r] += oy
    w.reg_tx[r], w.reg_ty[r] = w.reg_cx[r], w.reg_cy[r]


def _hero(w, r, dx, dy):
    _park(w, r, dx, dy)


def _run(w, seconds):
    for _ in range(round(seconds * TICK_RATE)):
        w.step(DT)


def _msgs(w, stage):
    return [m for m in w.fx_out if m["t"] == "waver" and m["stage"] == stage]


def test_it_wavers_recoils_then_breaks(w):
    d0 = math.hypot(w.reg_cx[R] - w.bx, w.reg_cy[R] - w.by)
    w.reg_morale[R] = -5
    _run(w, 0.1)
    assert w.reg_state[R] == REG_LINE and w.reg_waver[R] > 5
    assert w.game_state()["waver"].keys() == {R}
    assert w.f_atk[R] == sim.WAVER_ATK and w.f_taken[R] == sim.WAVER_TAKEN
    _run(w, 4)
    d = math.hypot(w.reg_cx[R] - w.bx, w.reg_cy[R] - w.by)
    assert 40 < d0 - d < 70 and w.reg_state[R] == REG_LINE
    assert not w.events                                       # pas encore une déroute : ni panique, ni fil
    _run(w, 2.1)
    assert w.reg_state[R] == REG_ROUT and w.reg_waver[R] == 0 and len(w.events) == 1


def test_any_hero_nearby_saves_it_once(w):
    w.reg_morale[R] = -5
    _run(w, 2)
    _hero(w, int(w.hero_reg[2]), 60, 60)                      # le héros d'un AUTRE commandant
    _run(w, 0.1)
    assert w.reg_state[R] == REG_LINE and w.reg_waver[R] == 0 and w.reg_morale[R] >= sim.WAVER_MORALE
    assert w.waver_saves[2].tolist() == [1, 0, 0]
    assert [(m["how"], m["by"]) for m in _msgs(w, "saved")] == [("hero", 2)]
    _run(w, 0.1)
    assert w.f_atk[R] == sim.SURGE_ATK and w.f_taken[R] == sim.SURGE_TAKEN     # le sursaut
    w.reg_morale[R] = -5                                       # il retombe trop vite : plus de sursis
    _run(w, 0.1)
    assert w.reg_state[R] == REG_ROUT


def test_a_rally_saves_it(w):
    w.reg_morale[R] = -5
    _run(w, 2)
    w.rally_zone(1, float(w.reg_cx[R]), float(w.reg_cy[R]), 200, 20)
    _run(w, 0.1)
    assert w.reg_waver[R] == 0 and w.reg_state[R] == REG_LINE and _msgs(w, "saved")[0]["how"] == "rally"


@pytest.mark.parametrize("side, saved", [(1, True), (-1, False)])
def test_a_regiment_in_front_covers_it_but_not_one_behind(w, side, saved):
    f = w.reg_face[R]
    _park(w, MATE, side * 120 * math.cos(f), side * 120 * math.sin(f))
    w.reg_morale[R] = -5
    _run(w, 6.2)
    assert bool(w.reg_state[R] == REG_LINE) is saved
    assert w.waver_saves[int(w.reg_owner[MATE]), 2] == int(saved)


def test_a_wavering_regiment_covers_nobody(w):
    f = w.reg_face[R]
    _park(w, MATE, 120 * math.cos(f), 120 * math.sin(f))
    w.reg_morale[[R, MATE]] = -5
    _run(w, 6.2)
    assert (w.reg_state[[R, MATE]] == REG_ROUT).all()


def test_its_march_order_waits_until_it_is_saved(w):
    w.order_line(int(w.reg_owner[R]), [R], w.reg_cx[R] + 600, w.reg_cy[R], w.reg_cx[R] + 600, w.reg_cy[R])
    goal = float(w.reg_tx[R])
    w.reg_morale[R] = -5
    x0 = float(w.reg_cx[R])
    _run(w, 2)
    assert w.reg_moving[R] and w.reg_tx[R] == goal and abs(w.reg_cx[R] - x0) < 40
    w.reg_morale[R] = 50
    _run(w, 2)
    assert w.reg_waver[R] == 0 and w.reg_cx[R] > x0 + 20


def test_heroes_never_waver_and_the_dead_leave_no_trace(w):
    w.reg_morale[R] = -5
    _run(w, 1)
    men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == R))
    w.hp[men] = 0
    w.alive[men] = False
    _run(w, 0.2)
    assert w.reg_waver[R] == 0 and not (w.reg_waver[w.hero_reg] > 0).any()


def test_an_ai_hero_runs_to_the_rescue(w):
    owner = 3
    w.humans.pop(owner)
    h = int(w.hero_reg[owner])
    _hero(w, h, 300, 0)
    w.reg_morale[R] = -5
    _run(w, 5)
    assert w.reg_state[R] == REG_LINE and w.waver_saves[owner, 0] == 1
