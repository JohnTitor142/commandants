"""Pilotes « bon joueur » (tools/pilots.py) : limites d'un humain, ligne rangée, retrait et retour, quatre factions."""
import math

import numpy as np
import pytest

from app import sim
from tools import pilots


def world(faction):
    return sim.World(sim.Settings(monsters=4000, waves=20, map="grand-carrefour", factions=(faction, *pilots.ALLIES)))


@pytest.mark.parametrize("faction", list(pilots.PILOTS))
def test_line_is_drawn_up_facing_the_attack(faction):
    w = world(faction)
    p = pilots.PILOTS[faction](w, 0)
    for _ in range(10 * sim.TICK_RATE):
        before = p.orders
        p.step()
        assert p.orders - before <= pilots.ORDERS                 # pas plus vite qu'un joueur
        w.step(1 / sim.TICK_RATE)
    assert p.orders > 0 and not p.todo
    r = p.army()
    assert (w.reg_owner[r] == 0).all()
    spots = np.stack([w.home_x[r], w.home_y[r]], axis=1)
    gap = np.hypot(*(spots[:, None] - spots[None]).transpose(2, 0, 1)) + 1e9 * np.eye(len(r))
    assert gap.min() > 25                                         # personne sur la place d'un autre


def test_shaken_regiment_rests_at_the_castle_then_returns():
    w = world("royaume")
    p = pilots.Royaume(w, 0)
    r = int(p.army()[0])
    w._update_waves = lambda *a: None
    w.phase = sim.PHASE_WAVE
    home = float(w.home_x[r]), float(w.home_y[r])
    w.reg_morale[r] = 20.0
    p.step()
    assert r in p.away and w.reg_away[r]
    assert math.hypot(w.reg_tx[r] - w.bx, w.reg_ty[r] - w.by) == pytest.approx(pilots.REST_R, abs=5)
    for _ in range(60 * sim.TICK_RATE):
        w.reg_morale[r] = max(w.reg_morale[r], 90.0)
        w.step(1 / sim.TICK_RATE)
        p.step()
    assert r not in p.away and not w.reg_away[r]
    assert math.hypot(w.reg_cx[r] - home[0], w.reg_cy[r] - home[1]) < 30
