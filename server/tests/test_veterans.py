"""Expérience des régiments (content/veterans.py) : gagnée au combat, diluée par les nouveaux venus, perdue en
déroute."""
from __future__ import annotations

import numpy as np
import pytest

from app import sim
from app.content import veterans as vet
from app.sim import REG_LINE, SPEAR
from tests.test_survivors import _home, _lose, _reg, _run, _world


def test_levels_and_progress():
    assert [int(vet.level(x)) for x in (0, 79, 80, 220, 480, 900, 1e6)] == [1, 1, 2, 3, 4, 5, 5]
    assert vet.progress(0) == 0 and vet.progress(150) == 50 and vet.progress(9999) == 100


def test_kills_give_experience_to_the_regiment_not_to_the_hero():
    w = _world()
    r = _reg(w, 0, SPEAR)
    a = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == r))[:2]
    hero = np.flatnonzero(w.alive & (w.team == 0) & (w.reg == w.hero_reg[0]))[:1]
    foe = w._spawn(1, 5, 100.0, 100.0)
    target = np.full(sim.CAP, -1)
    atk = np.r_[a, hero]
    target[atk] = foe
    dead = np.zeros(sim.CAP, dtype=bool)
    dead[foe] = True
    w._share_gold(atk, target, dead)
    assert w.reg_xp[r] == pytest.approx(sim.XP_BY_KIND[5] * 2 / 3) and w.reg_xp[w.hero_reg[0]] == 0


def test_bonuses_and_announcement():
    w = _world()
    r, other = _reg(w, 0, SPEAR), _reg(w, 1, SPEAR)
    w.step(0.05)
    calm = float(w.f_morale[r])                                      # (lien du Royaume compris)
    w.reg_xp[r] = 1500
    w.step(0.05)
    assert w.reg_lvl[r] == 5 and w.reg_lvl[other] == 1
    assert (0, {"t": "level", "reg": r, "kind": SPEAR, "level": 5}) in w.private_out
    assert w.f_atk[r] == pytest.approx(1.16) and w.f_taken[r] == pytest.approx(0.88)
    assert w.f_morale[r] == pytest.approx(0.8 * calm) and w.f_atk[other] == 1
    assert w.game_state()["levels"] == {r: [5, 100]}


def test_newcomers_dilute_it_and_the_preview_is_right():
    w = _world()
    r = _home(w, _lose(w, _reg(w, 0, SPEAR), 20))
    w.reg_xp[r] = 1500
    w.depot[0, SPEAR] = 20
    assert w.refill_state(0)[r] == [20, 0, 4]                         # niveau 5 -> 4
    w.refill(0, [r])
    _run(w, 4)
    assert w.reg_alive[r] == 40 and w.reg_xp[r] == pytest.approx(750) and w.reg_lvl[r] == 4


def test_losses_keep_it_but_a_new_regiment_starts_from_zero():
    w = _world()
    r = _reg(w, 0, SPEAR)
    w.reg_xp[r] = 800
    _lose(w, r, 30)
    _run(w, 0.2)
    assert w.reg_xp[r] == 800
    owner = int(w.reg_owner[r])
    w.alive[w.alive & (w.team == 0) & (w.reg == r)] = False
    _run(w, 0.1)
    assert w.reg_state[r] != REG_LINE
    again = w._new_regiment(owner, SPEAR, w.bx, w.by, 0.0)
    assert again == r and w.reg_xp[r] == 0 and w.reg_lvl[r] == 1


def test_a_wave_held_near_the_enemy_counts_even_without_kills():
    w = _world()
    r, far = _reg(w, 0, SPEAR), _reg(w, 3, SPEAR)
    w.s.waves, w.wave, w.phase, w.wave_left = 20, 3, sim.PHASE_WAVE, 0
    w.reg_met[r] = True
    w._update_waves(0.05, 0)
    assert w.reg_xp[r] == vet.wave_xp(3) and w.reg_xp[far] == 0 and not w.reg_met.any()
