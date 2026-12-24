"""Survivants : ils complètent d'abord les régiments de leur type (S3.3) ; un mixte garde la compétence d'un type qui y
domine (S3.4) ; docs/PLAN.md § 10."""
from __future__ import annotations

import numpy as np
import pytest

from app import sim
from app.sim import ARCHER, REG_LINE, REG_ROUT, REG_SIZE, SPEAR, SWORD, TICK_RATE, Settings, World
from tests.test_sim import DT


def _world():
    w = World(Settings(monsters=0))
    w.humans.update({o: "J" for o in range(4)})
    w.gold[:] = 100
    return w


def _reg(w, owner, kind, nth=0):
    return int(np.flatnonzero((w.reg_owner == owner) & (w.reg_kind == kind) & (w.reg_state == REG_LINE))[nth])


def _lose(w, r, n):
    men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))[-n:]
    w.alive[men] = False
    w.reg_alive[r] -= n
    return r


def _run(w, seconds):
    for _ in range(round(seconds * TICK_RATE)):
        w.step(DT)


def test_survivors_fill_their_own_kind_for_free():
    w = _world()
    r, whole = _lose(w, _reg(w, 0, ARCHER), 12), _reg(w, 0, SPEAR)
    w.depot[0, ARCHER], w.depot[0, SPEAR], w.depot[1, ARCHER] = 9, 7, 0
    gold = float(w.gold[0])
    _run(w, 3)
    assert w.reg_alive[r] == w.reg_cap[r] - 3 and w.reg_alive[whole] == w.reg_cap[whole]
    assert w.depot[0, ARCHER] == 0 and w.depot[0, SPEAR] == 7        # rien à combler : ils attendent « Reformer »
    assert w.gold[0] == pytest.approx(gold)
    assert (0, {"t": "recall", "kind": ARCHER, "n": 9}) in w.private_out


def test_the_weakest_regiment_comes_first_and_far_or_wavering_ones_are_left_alone(monkeypatch):
    monkeypatch.setattr(sim, "WAVER_TIME", 6.0)
    w = _world()
    a, b = _reg(w, 0, SPEAR), _reg(w, 1, SPEAR)
    w.reg_owner[b] = 0
    _lose(w, a, 5)
    _lose(w, b, 20)
    w.depot[0, SPEAR] = 10
    w._recall_survivors()
    assert len(w.reg_todo[b]) == 10 and not w.reg_todo[a]
    w.depot[0, SPEAR] = 10
    w.reg_waver[a] = 3
    w._recall_survivors()
    assert not w.reg_todo[a]
    w.reg_waver[a] = 0
    w.reg_cx[a] = w.bx + sim.RECALL_R + 50
    w._recall_survivors()
    assert not w.reg_todo[a] and w.depot[0, SPEAR] == 10


def test_they_gather_while_others_are_still_running():
    w = _world()
    r = _lose(w, _reg(w, 0, SPEAR), 12)
    other = _reg(w, 0, ARCHER)
    w.reg_state[other] = REG_ROUT
    w.depot[0, SPEAR] = 3
    w._recall_survivors()
    assert not w.reg_todo[r]
    w.depot[0, SPEAR] = 5
    w._recall_survivors()
    assert len(w.reg_todo[r]) == 5


def test_free_men_go_back_to_the_depot_not_into_gold():
    w = _world()
    r = _lose(w, _reg(w, 0, SPEAR), 12)
    w.depot[0, SPEAR] = 12
    w._recall_survivors()
    gold = float(w.gold[0])
    w.reg_morale[r] = -5                                              # débandade avant leur départ
    w._refund_todo(r)
    assert w.depot[0, SPEAR] == 12 and w.gold[0] == gold and not w.reg_todo[r]
    w.gold[0] = 1000                                                  # des renforts payés, eux, sont remboursés
    w.depot[0] = 0
    assert w.reinforce(0, [r]) == 12
    paid = 1000 - float(w.gold[0])
    w._refund_todo(r)
    assert paid > 0 and w.gold[0] == pytest.approx(1000) and w.depot[0].sum() == 0


@pytest.mark.parametrize("spears, swords, keeps", [(24, 16, True), (23, 17, False)])
def test_a_mixed_regiment_keeps_the_ability_of_a_60_percent_kind(spears, swords, keeps):
    w = _world()
    w.depot[0, SPEAR], w.depot[0, SWORD] = spears, swords
    assert w.form(0)
    r = int(w.forming[0])
    _run(w, 5)
    assert w.reg_state[r] == REG_LINE and w.reg_mixed[r] and w.reg_alive[r] == REG_SIZE
    assert w.use_ability(0, [r], 0) == int(keeps)
    assert w.player_state(0)["cores"] == ({r: SPEAR} if keeps else {})
    assert w.reg_max_morale[r] == sim.MIXED_MORALE                    # il reste un mixte pour tout le reste
    _run(w, 0.1)
    men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))
    boosted = (w.u_atk[men] != 1) | (w.u_taken[men] != 1) | (w.u_speed[men] != 1)
    assert boosted.all() if keeps else not boosted.any()             # tous ses soldats en profitent, épéistes compris
