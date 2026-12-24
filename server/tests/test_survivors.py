"""Survivants : sur ordre, ils complètent un régiment revenu au château ou en forment un neuf ; un mixte garde la
compétence d'un type qui y domine (S3.4) ; docs/PLAN.md § 10."""
from __future__ import annotations

import numpy as np
import pytest

from app import sim
from app.sim import ARCHER, REG_LINE, REG_SIZE, SPEAR, SWORD, TICK_RATE, Settings, World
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


def _home(w, r, d=200.0):
    """Ramène d'un coup ce régiment à `d` px du château."""
    dx, dy = w.bx - w.reg_cx[r], w.by - d - w.reg_cy[r]
    men = w.alive & (w.team == 0) & (w.reg == r)
    w.x[men] += dx
    w.y[men] += dy
    w.reg_cx[r] += dx
    w.reg_cy[r] += dy
    w.reg_tx[r], w.reg_ty[r] = w.reg_cx[r], w.reg_cy[r]
    return r


def test_survivors_never_leave_the_castle_on_their_own():
    w = _world()
    r = _home(w, _lose(w, _reg(w, 0, SPEAR), 12))
    w.depot[0, SPEAR] = 12
    _run(w, 5)
    assert w.depot[0, SPEAR] == 12 and w.reg_alive[r] == w.reg_cap[r] - 12


def test_refill_needs_a_regiment_back_at_the_castle_and_away_from_enemies():
    w = _world()
    r = _lose(w, _reg(w, 0, SPEAR), 12)
    w.reg_cy[r] = w.by - sim.REFILL_R - 50
    w.depot[0, SPEAR], w.depot[0, ARCHER] = 9, 7
    assert w.refill_state(0) == {r: [9, 1, 1]} and w.refill(0, [r]) == 0
    _home(w, r)
    foe = w._spawn(1, 4, float(w.reg_cx[r]) + 100, float(w.reg_cy[r]))
    assert w.refill_state(0)[r][1] == 2 and w.refill(0, [r]) == 0
    w.alive[foe] = False
    gold = float(w.gold[0])
    assert w.refill(1, [r]) == 0                                      # pas à ce commandant
    assert w.refill(0, [r, r]) == 9 and w.refill_state(0)[r][:2] == [9, 3]
    _run(w, 3)
    assert w.reg_alive[r] == w.reg_cap[r] - 3 and w.gold[0] == pytest.approx(gold)
    assert w.depot[0, SPEAR] == 0 and w.depot[0, ARCHER] == 7


def test_leaving_the_castle_stops_the_refill_and_nobody_is_lost():
    w = _world()
    r = _home(w, _lose(w, _reg(w, 0, SPEAR), 20))
    w.depot[0, SPEAR] = 20
    w.refill(0, [r])
    _run(w, 0.5)
    here = int(w.reg_alive[r])
    w.reg_cy[r] = w.by - sim.REFILL_R - 50
    _run(w, 0.1)
    assert here > 20 and not w.reg_todo[r] and w.depot[0, SPEAR] == 40 - w.reg_alive[r]


def test_free_men_go_back_to_the_depot_not_into_gold():
    w = _world()
    r = _home(w, _lose(w, _reg(w, 0, SPEAR), 12))
    w.depot[0, SPEAR] = 12
    w.refill(0, [r])
    gold = float(w.gold[0])
    w._refund_todo(r)
    assert w.depot[0, SPEAR] == 12 and w.gold[0] == gold and not w.reg_todo[r]
    w.gold[0] = 1000                                                  # des renforts payés, eux, sont remboursés
    w.depot[0] = 0
    assert w.reinforce(0, [r]) == 12
    assert w.refill_state(0) == {}
    paid = 1000 - float(w.gold[0])
    w._refund_todo(r)
    assert paid > 0 and w.gold[0] == pytest.approx(1000) and w.depot[0].sum() == 0


def test_the_player_chooses_which_regiment_the_survivors_form():
    w = _world()
    w.depot[0, SPEAR], w.depot[0, SWORD] = 30, 20
    st = w.form_state(0)
    assert st == {"why": 0, "opts": [[SPEAR, 40, {SPEAR: 30}, -1], [SWORD, 40, {SWORD: 20}, -1],
                                     [sim.MIXED, 40, {SWORD: 10, SPEAR: 30}, SPEAR]]}
    assert not w.form(0, ARCHER)                                      # aucun archer au dépôt
    assert w.form(0, SWORD)
    r = int(w.forming[0])
    assert w.reg_kind[r] == SWORD and not w.reg_mixed[r] and len(w.reg_todo[r]) == 20
    assert w.depot[0, SPEAR] == 30 and w.depot[0, SWORD] == 0 and w.form_state(0)["why"] == 1
    _run(w, 4)
    assert w.reg_state[r] == REG_LINE and w.form_state(0)["why"] == 2  # il attend sur la place : à déplacer d'abord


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
