"""Ordres classiques : arrêter, tenir position, file d'ordres (Maj + clic droit)."""
from __future__ import annotations

import numpy as np

from app.sim import MAX_QUEUE, REG_LINE, TICK_RATE, Settings, World
from tests.test_sim import DT, _only_regiments


def _world():
    w = World(Settings(monsters=0))
    _only_regiments(w, [0])
    assert w.reg_state[0] == REG_LINE and w.reg_owner[0] == 0
    return w


def _run(w, seconds):
    for _ in range(int(seconds * TICK_RATE)):
        w.step(DT)


def test_stop_halts_the_march_where_the_regiment_is():
    w = _world()
    x0 = float(w.reg_cx[0])
    w.order_line(0, [0], 3000, 1500, 3000, 1500)
    _run(w, 1.5)
    assert w.reg_moving[0] and w.reg_cx[0] > x0 + 10
    assert w.order_stop(0, [0]) == [0]
    cx = float(w.reg_cx[0])
    assert not w.reg_moving[0]
    _run(w, 2)
    assert abs(w.reg_cx[0] - cx) < 1e-6 and not w.reg_moving[0]


def test_stop_ignores_other_commanders_regiments():
    w = _world()
    w = World(Settings(monsters=0))
    other = int(np.flatnonzero((w.reg_owner == 1) & (w.reg_state == REG_LINE))[0])
    assert w.order_stop(0, [other]) == []


def test_hold_sets_flag_and_next_order_clears_it():
    w = _world()
    assert w.order_stop(0, [0], hold=True) == [0]
    assert w.reg_hold[0]
    w.order_line(0, [0], 1500, 1500, 1500, 1500)
    assert not w.reg_hold[0]


def test_queued_orders_are_followed_one_after_the_other():
    w = _world()
    w.order_line(0, [0], 1400, 1500, 1400, 1500)
    first = (float(w.reg_tx[0]), float(w.reg_ty[0]))
    w.order_line(0, [0], 1400, 1900, 1400, 1900, queue=True)
    assert (float(w.reg_tx[0]), float(w.reg_ty[0])) == first       # l'objectif en cours n'a pas changé
    assert len(w.reg_queue[0]) == 1
    second = w.reg_queue[0][0][:2]
    for _ in range(60 * TICK_RATE):
        w.step(DT)
        if not w.reg_moving[0] and not w.reg_queue[0]:
            break
    assert not w.reg_moving[0]
    assert abs(w.reg_cx[0] - second[0]) < 1 and abs(w.reg_cy[0] - second[1]) < 1


def test_queue_on_an_idle_regiment_obeys_at_once_and_a_plain_order_replaces_the_queue():
    w = _world()
    w.order_line(0, [0], 1400, 1500, 1400, 1500, queue=True)
    assert w.reg_moving[0] and not w.reg_queue[0]
    w.order_line(0, [0], 1500, 1500, 1500, 1500, queue=True)
    assert len(w.reg_queue[0]) == 1
    w.order_line(0, [0], 1600, 1600, 1600, 1600)                  # sans Maj : tout est remplacé
    assert not w.reg_queue[0]


def test_queue_is_bounded_and_stop_empties_it():
    w = _world()
    w.order_line(0, [0], 2000, 1500, 2000, 1500)
    for i in range(MAX_QUEUE + 4):
        w.order_line(0, [0], 2000, 1500 + 10 * i, 2000, 1500 + 10 * i, queue=True)
    assert len(w.reg_queue[0]) == MAX_QUEUE
    w.order_stop(0, [0])
    assert not w.reg_queue[0]
